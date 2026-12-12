from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from planner.ingestion import parse_rows
from planner.models import FuelStation
from planner.services import stations


class Command(BaseCommand):
    help = "Replace the station table with the contents of the fuel price CSV."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            type=Path,
            default=settings.BASE_DIR / "data" / "fuel-prices-for-be-assessment.csv",
        )

    def handle(self, *args, file: Path, verbosity: int, **options):
        with file.open(newline="", encoding="utf-8-sig") as handle:
            records, report = parse_rows(handle)
        with transaction.atomic():
            FuelStation.objects.all().delete()
            FuelStation.objects.bulk_create(
                [FuelStation(**record) for record in records], batch_size=500
            )
        stations.reset_cache()
        if verbosity:
            self.stdout.write(self.style.SUCCESS(str(report)))
