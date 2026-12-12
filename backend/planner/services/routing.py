"""Driving routes from an OSRM server: one request per new origin/destination pair."""

from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache

from .errors import NoRoute
from .geocoding import Location
from .http import get_json

METERS_PER_MILE = 1609.344


@dataclass(frozen=True, slots=True)
class Route:
    coordinates: list  # [[lon, lat], ...] at full resolution
    distance_miles: float
    duration_hours: float
    external_calls: int


def driving_route(origin: Location, destination: Location) -> Route:
    pair = f"{origin.lon:.4f},{origin.lat:.4f};{destination.lon:.4f},{destination.lat:.4f}"
    key = f"route:{pair}"
    if cached := cache.get(key):
        return Route(*cached, external_calls=0)

    payload = get_json(
        f"{settings.OSRM_BASE_URL}/route/v1/driving/{pair}",
        {"overview": "full", "geometries": "geojson", "steps": "false"},
    )
    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise NoRoute("No drivable route was found between those locations.")
    best = payload["routes"][0]
    found = (
        best["geometry"]["coordinates"],
        best["distance"] / METERS_PER_MILE,
        best["duration"] / 3600,
    )
    cache.set(key, found, settings.ROUTE_CACHE_SECONDS)
    return Route(*found, external_calls=1)
