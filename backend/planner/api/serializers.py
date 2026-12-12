from django.conf import settings
from rest_framework import serializers

from planner.models import FuelStation


class PlanRequestSerializer(serializers.Serializer):
    start = serializers.CharField(
        max_length=200, help_text="'City, ST', ZIP, 'lat,lon' or a street address."
    )
    finish = serializers.CharField(max_length=200, help_text="Same formats as start.")
    start_fuel_percent = serializers.FloatField(
        min_value=0, max_value=100, default=0,
        help_text="0 (default) prices all the fuel used by the trip.",
    )
    stop_penalty_usd = serializers.FloatField(
        min_value=0, max_value=100, default=lambda: settings.DEFAULT_STOP_PENALTY_USD,
        help_text="Cost of making a stop. 0 gives the lowest possible fuel spend.",
    )
    corridor_miles = serializers.FloatField(
        min_value=1, max_value=50, default=lambda: settings.DEFAULT_CORRIDOR_MILES,
        help_text="How far from the route a station may be.",
    )
    reserve_miles = serializers.FloatField(
        min_value=0, max_value=200, default=0,
        help_text="Safety margin: range always left in the tank, bought up front if needed.",
    )


class PointSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)


class FuelStationSerializer(serializers.ModelSerializer):
    class Meta:
        model = FuelStation
        fields = [
            "id", "opis_id", "name", "address", "city", "state",
            "price", "price_min", "price_max", "latitude", "longitude",
        ]
