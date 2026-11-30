from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        AUDITOR = "auditor", "Auditor"
        TECHNICIAN = "technician", "Technician"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.TECHNICIAN)

    def save(self, *args, **kwargs):
        # A superuser is always an admin; keeps role and is_superuser consistent.
        if self.is_superuser and self.role != self.Role.ADMIN:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.username} ({self.role})"


class StorageLocation(models.Model):
    """A grid coordinate. A1 is the transfer point; the other 24 are storage cells."""

    label = models.CharField(max_length=2, unique=True)  # "A1".."E5"
    is_transfer_point = models.BooleanField(default=False)

    class Meta:
        ordering = ("label",)

    def __str__(self):
        return self.label


class Pallet(models.Model):
    """One product line with a quantity, occupying at most one storage cell.

    The row's existence == the pallet is in stock. Unload is a hard delete.
    """

    pallet_number = models.CharField(max_length=64, unique=True)
    barcode = models.CharField(max_length=64)
    item_name = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField()
    location = models.OneToOneField(
        StorageLocation,
        on_delete=models.PROTECT,
        related_name="pallet",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pallets_created",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(quantity__gte=1),
                name="pallet_quantity_positive",
            ),
        ]
        ordering = ("pallet_number",)

    def __str__(self):
        return f"{self.pallet_number} @ {self.location_id or 'A1'}"


class Shuttle(models.Model):
    """Singleton row — exactly one shuttle exists (enforced by pk=1 check)."""

    class Status(models.TextChoices):
        AVAILABLE = "Available", "Available"
        MAINTENANCE = "Maintenance", "Maintenance"

    identifier = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    battery_percentage = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(battery_percentage__gte=0) & Q(battery_percentage__lte=100),
                name="shuttle_battery_range",
            ),
            models.CheckConstraint(check=Q(pk=1), name="shuttle_singleton_pk"),
        ]

    def __str__(self):
        return f"{self.identifier} ({self.status}, {self.battery_percentage}%)"


class OccupancySnapshot(models.Model):
    """End-of-day snapshot. Past days only; today is computed live."""

    date = models.DateField(unique=True)
    occupied_count = models.PositiveSmallIntegerField()
    free_count = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ("date",)