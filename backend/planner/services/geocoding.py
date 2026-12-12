"""Resolve user input to coordinates, calling an external service only if needed.

Coordinates, ZIP codes and "City, ST" are answered offline. Anything else (such
as a street address) goes to Nominatim once and is then cached.
"""

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from django.conf import settings
from django.core.cache import cache
from scipy.spatial import cKDTree

from planner import gazetteer
from planner.domain.geo import miles_to_chord, unit_vectors
from planner.domain.us_states import US_STATES

from .errors import LocationNotFound, OutsideUSA
from .http import get_json

_COORDS = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")
_ZIP = re.compile(r"^\s*(\d{5})(?:-\d{4})?\s*$")
_STATE_NAMES = {name.lower(): code for code, name in US_STATES.items()}
# A coordinate counts as "in the USA" if a ZIP code centroid is this close.
_MAX_MILES_FROM_US_ZIP = 30


@dataclass(frozen=True, slots=True)
class Location:
    query: str
    label: str
    lat: float
    lon: float
    external_calls: int = 0


@lru_cache(maxsize=1)
def _zip_index() -> tuple[cKDTree, list[str]]:
    entries = list(gazetteer.zips().values())
    points = np.array([(lat, lon) for _, lat, lon, _ in entries])
    names = [f"{city}, {state}" for state, _, _, city in entries]
    return cKDTree(unit_vectors(points[:, 0], points[:, 1])), names


def from_coordinates(lat: float, lon: float, query: str | None = None) -> Location:
    """Name a point after the nearest US town, rejecting points outside the USA."""
    query = query or f"{lat},{lon}"
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        tree, names = _zip_index()
        distance, nearest = tree.query(
            unit_vectors([lat], [lon])[0],
            distance_upper_bound=miles_to_chord(_MAX_MILES_FROM_US_ZIP),
        )
        if np.isfinite(distance):
            return Location(query, f"Near {names[nearest]}", lat, lon)
    raise OutsideUSA(f"({query}) is not within the USA. Coordinates are read as 'lat,lon'.")


def _offline(query: str) -> Location | None:
    if match := _COORDS.match(query):
        return from_coordinates(float(match[1]), float(match[2]), query)

    if match := _ZIP.match(query):
        if entry := gazetteer.zips().get(match[1]):
            state, lat, lon, _ = entry
            return Location(query, f"ZIP {match[1]}, {state}", lat, lon)
        raise LocationNotFound(f"Unknown US ZIP code '{match[1]}'.")

    parts = [part.strip() for part in query.split(",") if part.strip()]
    if parts and parts[-1].lower() in {"usa", "us", "united states"}:
        parts.pop()
    if len(parts) == 2:
        city, state = parts
        code = state.upper() if state.upper() in US_STATES else _STATE_NAMES.get(state.lower())
        if code and (point := gazetteer.find_city(city, code)):
            return Location(query, f"{city.title()}, {code}", *point)
    return None


def resolve(query: str) -> Location:
    if location := _offline(query):
        return location

    key = "geocode:" + hashlib.sha256(" ".join(query.lower().split()).encode()).hexdigest()
    if cached := cache.get(key):
        return Location(query, *cached)

    results = get_json(
        f"{settings.NOMINATIM_BASE_URL}/search",
        {"q": query, "format": "jsonv2", "countrycodes": "us", "limit": 1},
    )
    if not results:
        raise LocationNotFound(f"Could not find '{query}' in the USA. Try 'City, ST'.")
    best = results[0]
    found = (best["display_name"], float(best["lat"]), float(best["lon"]))
    cache.set(key, found, settings.GEOCODE_CACHE_SECONDS)
    return Location(query, *found, external_calls=1)
