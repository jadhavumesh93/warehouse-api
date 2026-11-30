from datetime import date, timedelta

from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from app.models import OccupancySnapshot, Pallet, Shuttle, StorageLocation
from app.permissions import IsAdmin, IsAdminOrAuditor, IsAdminOrTechnician
from app.serializers import (
    LocationCellSerializer,
    PalletDetailSerializer,
    ShuttleSerializer,
    UserSerializer,
)

User = get_user_model()


def err(code, detail, status=400, field=None):
    """Uniform error response helper. Matches API_CONTRACT.md §1."""
    body = {"error": code, "detail": detail}
    if field:
        body["field"] = field
    return Response(body, status=status)


# =========================================================================
# AUTH
# =========================================================================

class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        username = (request.data.get("username") or "").strip()
        password = request.data.get("password") or ""
        if not username or not password:
            return err("missing_field", "Username and password are required.")
        user = authenticate(request, username=username, password=password)
        if user is None:
            return err("invalid_credentials", "Invalid username or password.", status=401)
        refresh = RefreshToken.for_user(user)
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)})


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw = request.data.get("refresh") or ""
        if not raw:
            return err("missing_field", "Refresh token is required.")
        try:
            refresh = RefreshToken(raw)
        except TokenError:
            return err("token_invalid", "Refresh token is invalid or expired.", status=401)
        user_id = refresh.get("user_id")
        user = User.objects.filter(pk=user_id).first() if user_id else None
        if user is None or not user.is_active:
            return err("token_invalid", "User is not active.", status=401)
        return Response({"access": str(refresh.access_token)})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


# =========================================================================
# LOCATIONS
# =========================================================================

class LocationsView(APIView):
    """GET /api/locations/ — the 25-cell map. Polled every 3s by the UI."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        locations = StorageLocation.objects.all().order_by("label")
        return Response(LocationCellSerializer(locations, many=True).data)


# =========================================================================
# PALLETS
# =========================================================================

def _storage_cell_or_none(label):
    """Return the StorageLocation if it exists and is a storage cell, else None."""
    try:
        loc = StorageLocation.objects.get(label=label)
    except StorageLocation.DoesNotExist:
        return None
    if loc.is_transfer_point:
        return None
    return loc


class LoadPalletView(APIView):
    """POST /api/pallets/load/ — create a pallet directly at a destination cell."""

    permission_classes = [IsAdminOrTechnician]

    def post(self, request):
        # 1. Required fields
        for field in ("pallet_number", "barcode", "item_name", "quantity", "destination"):
            if request.data.get(field) in (None, ""):
                return err("missing_field", f"'{field}' is required.", field=field)

        # 2. Quantity
        try:
            qty = int(request.data["quantity"])
            if qty < 1:
                raise ValueError
        except (TypeError, ValueError):
            return err("invalid_quantity", "Quantity must be a positive integer.", field="quantity")

        # 3. Destination must be a real storage cell (not A1)
        dest_label = str(request.data["destination"]).strip().upper()
        dest = _storage_cell_or_none(dest_label)
        if dest is None:
            return err("invalid_destination", f"'{dest_label}' is not a storage cell.", field="destination")

        # 4. Pre-check cell is free
        if Pallet.objects.filter(location=dest).exists():
            return err("destination_occupied", f"{dest_label} is already occupied.", status=409, field="destination")

        # 5. Pre-check pallet number
        pallet_number = str(request.data["pallet_number"]).strip()
        existing = Pallet.objects.filter(pallet_number=pallet_number).first()
        if existing:
            where = existing.location.label if existing.location else "another cell"
            return err("pallet_number_in_use", f"{pallet_number} is already in stock at {where}.", status=409, field="pallet_number")

        # 6. Create — DB constraints are the real backstop for concurrency
        try:
            with transaction.atomic():
                pallet = Pallet.objects.create(
                    pallet_number=pallet_number,
                    barcode=str(request.data["barcode"]).strip(),
                    item_name=str(request.data["item_name"]).strip(),
                    quantity=qty,
                    location=dest,
                    created_by=request.user,
                )
        except IntegrityError:
            return err("destination_occupied", "Cell was taken by another request.", status=409, field="destination")

        return Response(PalletDetailSerializer(pallet).data, status=201)


class UnloadPalletView(APIView):
    """POST /api/pallets/<id>/unload/ — hard-delete. Pallet leaves stock."""

    permission_classes = [IsAdminOrTechnician]

    def post(self, request, pk):
        try:
            pallet = Pallet.objects.get(pk=pk)
        except Pallet.DoesNotExist:
            return err("pallet_not_found", f"Pallet with id {pk} does not exist.", status=404)
        with transaction.atomic():
            pallet.delete()
        return Response(status=204)


class PalletDetailView(APIView):
    """GET /api/pallets/<id>/ — full pallet details for the side panel."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            pallet = Pallet.objects.select_related("location", "created_by").get(pk=pk)
        except Pallet.DoesNotExist:
            return err("pallet_not_found", f"Pallet with id {pk} does not exist.", status=404)
        return Response(PalletDetailSerializer(pallet).data)


class CheckNumberView(APIView):
    """GET /api/pallets/check-number/?value=... — Load dialog availability aid."""

    permission_classes = [IsAdminOrTechnician]

    def get(self, request):
        value = (request.query_params.get("value") or "").strip()
        if not value:
            return err("missing_field", "'value' query parameter is required.", field="value")
        existing = Pallet.objects.filter(pallet_number=value).first()
        if existing:
            return Response({
                "value": value,
                "available": False,
                "location": existing.location.label if existing.location else None,
            })
        return Response({"value": value, "available": True, "location": None})


# =========================================================================
# SHUTTLE
# =========================================================================

class ShuttleView(APIView):
    """GET /api/shuttle/ — read-only singleton. No write endpoints."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        shuttle = Shuttle.objects.first()
        if shuttle is None:
            return err("not_found", "Shuttle has not been seeded.", status=404)
        return Response(ShuttleSerializer(shuttle).data)


# =========================================================================
# DASHBOARD
# =========================================================================

def _current_counts():
    """Return (occupied, free) over the 24 storage cells."""
    occupied = Pallet.objects.filter(location__isnull=False).count()
    return occupied, 24 - occupied


class DashboardSummaryView(APIView):
    permission_classes = [IsAdminOrAuditor]

    def get(self, request):
        occupied, free = _current_counts()
        return Response({"occupied_count": occupied, "free_count": free, "total_storage_cells": 24})


class DashboardHistoryView(APIView):
    """7 points: 6 past seeded snapshots + today's live point (is_live=True)."""

    permission_classes = [IsAdminOrAuditor]

    def get(self, request):
        today = date.today()
        past_rows = (
            OccupancySnapshot.objects
            .filter(date__lt=today)
            .order_by("-date")[:6]
        )
        past_rows = list(reversed(past_rows))

        points = [
            {
                "date": row.date.isoformat(),
                "occupied_count": row.occupied_count,
                "free_count": row.free_count,
                "is_live": False,
            }
            for row in past_rows
        ]
        occupied, free = _current_counts()
        points.append({
            "date": today.isoformat(),
            "occupied_count": occupied,
            "free_count": free,
            "is_live": True,
        })
        return Response({"points": points})


# =========================================================================
# USER ADMIN
# =========================================================================

def _valid_role(value):
    return value in {"admin", "auditor", "technician"}


class UsersListCreateView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        users = User.objects.all().order_by("id")
        return Response(UserSerializer(users, many=True).data)

    def post(self, request):
        username = (request.data.get("username") or "").strip()
        password = request.data.get("password") or ""
        role = request.data.get("role") or "technician"
        if not username or not password:
            return err("missing_field", "Username and password are required.")
        if not _valid_role(role):
            return err("invalid_role", "Role must be admin, auditor, or technician.", field="role")
        if User.objects.filter(username=username).exists():
            return err("username_in_use", f"'{username}' is already taken.", status=409, field="username")
        user = User.objects.create_user(username=username, password=password, role=role)
        return Response(UserSerializer(user).data, status=201)


class UserDetailView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, pk):
        user = User.objects.filter(pk=pk).first()
        if not user:
            return err("user_not_found", f"User {pk} does not exist.", status=404)
        return Response(UserSerializer(user).data)

    def patch(self, request, pk):
        user = User.objects.filter(pk=pk).first()
        if not user:
            return err("user_not_found", f"User {pk} does not exist.", status=404)

        new_role = request.data.get("role", user.role)
        new_active = request.data.get("is_active", user.is_active)

        if "role" in request.data and not _valid_role(new_role):
            return err("invalid_role", "Role must be admin, auditor, or technician.", field="role")

        # Guard: cannot leave zero active admins
        if user.role == "admin" and user.is_active and (new_role != "admin" or not new_active):
            others = User.objects.filter(role="admin", is_active=True).exclude(pk=user.pk).count()
            if others == 0:
                return err("last_admin", "Cannot demote or deactivate the last active admin.", status=409)

        user.role = new_role
        user.is_active = new_active
        user.save()
        return Response(UserSerializer(user).data)

    def delete(self, request, pk):
        """Soft delete — deactivate. Row is retained so created_by stays valid."""
        user = User.objects.filter(pk=pk).first()
        if not user:
            return err("user_not_found", f"User {pk} does not exist.", status=404)
        if user.role == "admin" and user.is_active:
            others = User.objects.filter(role="admin", is_active=True).exclude(pk=user.pk).count()
            if others == 0:
                return err("last_admin", "Cannot deactivate the last active admin.", status=409)
        user.is_active = False
        user.save()
        return Response(UserSerializer(user).data)


class UserResetPasswordView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, pk):
        user = User.objects.filter(pk=pk).first()
        if not user:
            return err("user_not_found", f"User {pk} does not exist.", status=404)
        password = request.data.get("password") or ""
        if not password:
            return err("missing_field", "'password' is required.", field="password")
        user.set_password(password)
        user.save()
        return Response(status=204)