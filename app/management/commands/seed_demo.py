import os
from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError

from app.models import OccupancySnapshot, Shuttle, StorageLocation, User

REQUIRED_ENV = (
    "EVAL_ADMIN_USERNAME", "EVAL_ADMIN_PASSWORD",
    "EVAL_AUDITOR_USERNAME", "EVAL_AUDITOR_PASSWORD",
    "EVAL_TECHNICIAN_USERNAME", "EVAL_TECHNICIAN_PASSWORD",
)


class Command(BaseCommand):
    help = "Idempotently seed demo users, shuttle, 25 locations, and 6 days of history."

    def handle(self, *args, **options):
        missing = [name for name in REQUIRED_ENV if not os.environ.get(name)]
        if missing:
            raise CommandError(f"Missing required env vars: {', '.join(missing)}")

        # 1. 25 locations (A1 flagged as transfer point)
        for col in "ABCDE":
            for row in range(1, 6):
                StorageLocation.objects.get_or_create(
                    label=f"{col}{row}",
                    defaults={"is_transfer_point": (col == "A" and row == 1)},
                )

        # 2. Demo users — update_or_create so EVAL_* password changes propagate
        demo_users = [
            (os.environ["EVAL_ADMIN_USERNAME"], os.environ["EVAL_ADMIN_PASSWORD"], "admin"),
            (os.environ["EVAL_AUDITOR_USERNAME"], os.environ["EVAL_AUDITOR_PASSWORD"], "auditor"),
            (os.environ["EVAL_TECHNICIAN_USERNAME"], os.environ["EVAL_TECHNICIAN_PASSWORD"], "technician"),
        ]
        for username, password, role in demo_users:
            user, _ = User.objects.update_or_create(
                username=username,
                defaults={"role": role, "is_active": True},
            )
            user.set_password(password)
            user.save()

        # 3. Shuttle singleton (pk=1)
        Shuttle.objects.update_or_create(
            pk=1,
            defaults={
                "identifier": "SHUTTLE-01",
                "status": "Available",
                "battery_percentage": 87,
            },
        )

        # 4. Six past end-of-day snapshots — create-if-absent, never overwrite
        today = date.today()
        sample = [(11, 13), (10, 14), (13, 11), (9, 15), (12, 12), (10, 14)]
        for i, (occupied, free) in enumerate(sample, start=6):
            OccupancySnapshot.objects.get_or_create(
                date=today - timedelta(days=i),
                defaults={"occupied_count": occupied, "free_count": free},
            )

        self.stdout.write(self.style.SUCCESS("Seed complete."))