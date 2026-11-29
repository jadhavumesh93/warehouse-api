from django.contrib.auth.models import AbstractUser
from django.db import models
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import Q

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        AUDITOR = "auditor", "Auditor"
        TECHNICIAN = "technician", "Technician"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.TECHNICIAN,
    )
    
    def save(self, *args, **kwargs):
        # A superuser is always an admin, regardless of the default role.
        # Keeps role and is_superuser consistent so permission checks agree.
        if self.is_superuser and self.role != self.Role.ADMIN:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"
    

class StorageLocation(models.Model):
    """A grid coordinate. A1 is the transfer point; the rest are storage cells."""

    label = models.CharField(max_length=2, unique=True)       # "A1".."E5"
    is_transfer_point = models.BooleanField(default=False)

    class Meta:
        ordering = ("label",)

    def __str__(self) -> str:
        return self.label
    
class Pallet(models.Model):
    """One product line with a quantity, occupying at most one storage cell.

    The row's existence == the pallet is in stock. Unload is a hard delete.
    """

    pallet_number = models.CharField(max_length=64, unique=True)
    barcode = models.CharField(max_length=64)
    item_name = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField()
    location = models.ForeignKey(
        StorageLocation,
        on_delete=models.PROTECT,          # never orphan a pallet by deleting its cell
        related_name="pallet",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,           # keep pallets' creator references intact
        related_name="pallets_created",
    )
    
    class Meta:
        constraints = [
            # One pallet per cell — enforced at DB level.
            models.UniqueConstraint(
                fields=["location"],
                condition=Q(location__isnull=False),
                name="unique_pallet_per_location",
            ),
            # Positive quantity, enforced at DB level.
            models.CheckConstraint(
                check=Q(quantity__gte=1),
                name="pallet_quantity_positive",
            ),
        ]
        ordering = ("pallet_number",)

    def __str__(self) -> str:
        return f"{self.pallet_number} @ {self.location_id or 'A1'}"
    
class Shuttle(models.Model):
    """Singleton row: exactly one shuttle exists."""

    class Status(models.TextChoices):
        AVAILABLE = "Available", "Available"
        MAINTENANCE = "Maintenance", "Maintenance"

    identifier = models.CharField(max_length=64, unique=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.AVAILABLE
    )
    battery_percentage = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)]
    )
    
    class Meta:
        constraints = [
            # 0..100, DB-enforced.
            models.CheckConstraint(
                check=Q(battery_percentage__gte=0)
                      & Q(battery_percentage__lte=100),
                name="shuttle_battery_range",
            ),
            # Force at most one row. pk must be 1.
            models.CheckConstraint(check=Q(pk=1), name="shuttle_singleton_pk"),
        ]

    def __str__(self) -> str:
        return f"{self.identifier} ({self.status}, {self.battery_percentage}%)"
    
class OccupancySnapshot(models.Model):
    date = models.DateField(unique=True)
    occupied_count = models.PositiveSmallIntegerField()
    free_count = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ("date",)
        constraints = [
            models.CheckConstraint(
                check=Q(occupied_count__gte=0) & Q(occupied_count__lte=24)
                      & Q(free_count__gte=0) & Q(free_count__lte=24),
                name="snapshot_counts_range",
            ),
        ]