"""Documentation-only serializers: they describe responses for Swagger and are
never used to produce them. ``test_schema_matches_responses`` fails if the two
ever drift apart."""

from drf_spectacular.utils import OpenApiExample
from rest_framework import serializers


class PlaceSerializer(serializers.Serializer):
    query = serializers.CharField(help_text="Exactly what was sent.")
    label = serializers.CharField(help_text="How the place was understood.")
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class StationBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    opis_id = serializers.IntegerField()
    name = serializers.CharField()
    address = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    latitude = serializers.FloatField(help_text="City-level precision.")
    longitude = serializers.FloatField(help_text="City-level precision.")


class FuelStopSerializer(serializers.Serializer):
    sequence = serializers.IntegerField(help_text="1 is the fill at departure.")
    station = StationBriefSerializer()
    is_departure_fill = serializers.BooleanField()
    price_is_estimate = serializers.BooleanField(
        help_text="True when no station was near the start, so the price is borrowed."
    )
    route_mile = serializers.FloatField(help_text="Miles from the start along the route.")
    off_route_miles = serializers.FloatField(help_text="Straight-line distance from the route.")
    price_per_gallon = serializers.FloatField()
    fuel_on_arrival_gallons = serializers.FloatField()
    gallons = serializers.FloatField(help_text="Gallons bought at this stop.")
    cost = serializers.FloatField(help_text="gallons x price, in USD.")


class RouteSerializer(serializers.Serializer):
    distance_miles = serializers.FloatField()
    duration_hours = serializers.FloatField()
    geometry = serializers.JSONField(help_text="GeoJSON LineString, [longitude, latitude] pairs.")


class VehicleSerializer(serializers.Serializer):
    max_range_miles = serializers.IntegerField()
    miles_per_gallon = serializers.IntegerField()
    tank_gallons = serializers.FloatField()
    start_fuel_gallons = serializers.FloatField()


class SummarySerializer(serializers.Serializer):
    currency = serializers.CharField()
    total_fuel_cost = serializers.FloatField(help_text="Total money spent on fuel, USD.")
    total_gallons_purchased = serializers.FloatField()
    total_gallons_consumed = serializers.FloatField(help_text="Distance divided by 10 MPG.")
    number_of_stops = serializers.IntegerField(help_text="Stops after leaving the start.")
    average_price_paid = serializers.FloatField(allow_null=True)
    corridor_average_price = serializers.FloatField(allow_null=True)
    estimated_savings_vs_average = serializers.FloatField()


class MetaSerializer(serializers.Serializer):
    external_api_calls = serializers.IntegerField(help_text="Calls made to map services.")
    route_cached = serializers.BooleanField()
    stations_in_corridor = serializers.IntegerField()
    station_backend = serializers.ChoiceField(choices=["memory", "postgis"])
    computation_ms = serializers.FloatField()
    assumptions = serializers.ListField(child=serializers.CharField())


class FuelPlanSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    route = RouteSerializer()
    vehicle = VehicleSerializer()
    fuel_stops = FuelStopSerializer(many=True)
    summary = SummarySerializer()
    meta = MetaSerializer()
    map_url = serializers.URLField(help_text="Signed link to an interactive map, valid 24 h.")


class _ErrorBody(serializers.Serializer):
    code = serializers.CharField(help_text="Stable, machine-readable.")
    message = serializers.CharField(help_text="For people.")
    details = serializers.JSONField()


class ErrorSerializer(serializers.Serializer):
    error = _ErrorBody()


class NearestPlaceSerializer(serializers.Serializer):
    label = serializers.CharField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()


class HealthSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok", "no_data"])
    stations = serializers.IntegerField()


PLAN_EXAMPLES = [
    OpenApiExample(
        "New York to Los Angeles",
        value={"start": "New York, NY", "finish": "Los Angeles, CA"},
        request_only=True,
    ),
    OpenApiExample(
        "Fewest stops, with a 50-mile safety reserve",
        value={
            "start": "Dallas, TX",
            "finish": "Denver, CO",
            "stop_penalty_usd": 25,
            "reserve_miles": 50,
        },
        request_only=True,
    ),
    OpenApiExample(
        "Lowest possible fuel bill, starting with a full tank",
        value={
            "start": "Seattle, WA",
            "finish": "Salt Lake City, UT",
            "stop_penalty_usd": 0,
            "start_fuel_percent": 100,
        },
        request_only=True,
    ),
    OpenApiExample(
        "Coordinates (for example from a map click)",
        value={"start": "35.2220,-101.8313", "finish": "Denver, CO"},
        request_only=True,
    ),
    OpenApiExample(
        "Outside the USA",
        value={
            "error": {
                "code": "outside_usa",
                "message": "(51.5074,-0.1278) is not within the USA.",
                "details": {},
            }
        },
        response_only=True,
        status_codes=["422"],
    ),
]
