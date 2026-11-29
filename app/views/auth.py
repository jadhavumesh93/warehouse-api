import time

import jwt as pyjwt
from django.contrib.auth import authenticate, get_user_model
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken

from ..serializers.auth import MeSerializer

User = get_user_model()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _body(request) -> dict:
    """request.data may not be a dict (e.g. a bare string); treat it as empty."""
    return request.data if isinstance(request.data, dict) else {}


def _classify_refresh_error(raw_token: str) -> str:
    """Best-effort split of an invalid refresh token into 'expired' vs 'invalid'.

    SimpleJWT raises the same TokenError for both cases, so we decode without
    signature verification and check the `exp` claim. If anything goes wrong,
    fall back to 'token_invalid'.
    """
    try:
        payload = pyjwt.decode(
            raw_token,
            options={"verify_signature": False},
            algorithms=[jwt_settings.ALGORITHM],
        )
        exp = payload.get("exp")
        if exp is not None and exp < time.time():
            return "token_expired"
    except Exception:
        pass
    return "token_invalid"


# ---------------------------------------------------------------------------
# POST /api/auth/login/
# ---------------------------------------------------------------------------

class LoginView(APIView):
    permission_classes = [AllowAny]
    # Skip authentication entirely so a stale/expired Authorization header can
    # never prevent a valid login attempt with body credentials.
    authentication_classes = []

    def post(self, request):
        body = _body(request)
        username = (body.get("username") or "").strip()
        password = body.get("password") or ""

        if not username or not password:
            return Response(
                {"error": "missing_field", "detail": "Username and password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Django's ModelBackend.authenticate() returns None for inactive users,
        # so deactivated accounts are indistinguishable from wrong passwords here.
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {"error": "invalid_credentials", "detail": "Invalid username or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        refresh = RefreshToken.for_user(user)
        return Response(
            {"access": str(refresh.access_token), "refresh": str(refresh)},
            status=status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# POST /api/auth/refresh/
# ---------------------------------------------------------------------------

class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        body = _body(request)
        raw = body.get("refresh") or ""

        if not raw:
            return Response(
                {"error": "missing_field", "detail": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            refresh = RefreshToken(raw)
        except TokenError:
            code = _classify_refresh_error(raw)
            detail = (
                "Refresh token has expired."
                if code == "token_expired"
                else "Refresh token is invalid."
            )
            return Response(
                {"error": code, "detail": detail},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        # The token is structurally valid. Now check the user still exists and
        # is active — this is what enforces "deactivated users cannot refresh".
        user_id = refresh.get("user_id") or refresh.get("id")
        user = User.objects.filter(pk=user_id).first() if user_id else None
        if user is None or not user.is_active:
            return Response(
                {"error": "token_invalid", "detail": "User is not active."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response(
            {"access": str(refresh.access_token)},
            status=status.HTTP_200_OK,
        )


# ---------------------------------------------------------------------------
# GET /api/auth/me/
# ---------------------------------------------------------------------------

class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(MeSerializer(request.user).data, status=status.HTTP_200_OK)