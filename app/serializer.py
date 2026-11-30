from django.contrib.auth import get_user_model
from rest_framework import serializers

from app.models import Pallet, Shuttle, StorageLocation

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "role", "is_active")


class PalletSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Pallet
        fields = ("id", "pallet_number", "item_name", "quantity")


class PalletDetailSerializer(serializers.ModelSerializer):
    location = serializers.SerializerMethodField()
    created_by = UserSerializer(read_only=True)

    class Meta:
        model = Pallet
        fields = (
            "id", "pallet_number", "barcode", "item_name", "quantity",
            "location", "created_at", "created_by",
        )

    def get_location(self, obj):
        return obj.location.label if obj.location_id else None


class LocationCellSerializer(serializers.ModelSerializer):
    occupied = serializers.SerializerMethodField()
    pallet = serializers.SerializerMethodField()

    class Meta:
        model = StorageLocation
        fields = ("label", "is_transfer_point", "occupied", "pallet")

    def get_occupied(self, obj):
        if obj.is_transfer_point:
            return False
        # OneToOne reverse: hasattr triggers the lookup and returns False
        # if no pallet exists. This is the idiomatic way for O2O.
        return hasattr(obj, "pallet")

    def get_pallet(self, obj):
        if obj.is_transfer_point:
            return None
        if not hasattr(obj, "pallet"):
            return None
        return PalletSummarySerializer(obj.pallet).data


class ShuttleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shuttle
        fields = ("identifier", "status", "battery_percentage")