"""Run one real plan against the live map services."""

from django.core.management.base import BaseCommand, CommandError

from planner.services.errors import PlanningError
from planner.services.planner import PlanRequest, build_plan


class Command(BaseCommand):
    help = "Plan a real trip with the configured map services and print the result."

    def add_arguments(self, parser):
        parser.add_argument("--start", default="New York, NY")
        parser.add_argument("--finish", default="Los Angeles, CA")

    def handle(self, *args, start, finish, **options):
        try:
            plan = build_plan(PlanRequest(start, finish, 0, 5, 10))
        except PlanningError as error:
            raise CommandError(f"{error.code}: {error.message}") from error
        self.stdout.write(
            f"{plan['route']['distance_miles']} miles, "
            f"{plan['meta']['external_api_calls']} external call(s), "
            f"{plan['meta']['computation_ms']} ms total"
        )
        for stop in plan["fuel_stops"]:
            station = stop["station"]
            self.stdout.write(
                f"  mile {stop['route_mile']:>7}  {station['name']}, {station['city']} "
                f"{station['state']}  {stop['gallons']} gal  ${stop['cost']:.2f}"
            )
        self.stdout.write(self.style.SUCCESS(f"Total ${plan['summary']['total_fuel_cost']:.2f}"))
