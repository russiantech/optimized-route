"""Station lookups behind one small interface, with two interchangeable strategies.

``MemoryStations``  loads every station once per process and answers with NumPy.
                    Works on any database, including SQLite.
``PostGISStations`` lets PostgreSQL do the spatial filtering with a GiST index, so
                    a request only ever loads the stations near its route.

Both return the same rows, and a test asserts they produce identical plans.
GeoDjango is deliberately not used: it needs the GDAL/GEOS system libraries,
which serverless hosts such as Vercel do not provide. Plain SQL does not.
"""

import logging
import threading
from typing import Protocol

import numpy as np
from django.conf import settings
from django.db import DatabaseError, connection, connections

from planner.domain.geo import chord_to_miles, miles_to_chord, unit_vectors
from planner.domain.geo import simplify as simplify_line
from planner.models import FuelStation

logger = logging.getLogger(__name__)

FIELDS = ("id", "opis_id", "name", "address", "city", "state", "price", "latitude", "longitude")
METERS_PER_MILE = 1609.344
# The database only pre-filters; the exact corridor test is done in Python on the
# full-resolution route, so the coarse line just needs a safety margin.
_PREFILTER_TOLERANCE_DEGREES = 0.01  # about 1 km
_PREFILTER_MARGIN_MILES = 2.0

Station = dict
Line = list[list[float]]  # [[lon, lat], ...]


class StationSource(Protocol):
    name: str

    def has_data(self) -> bool: ...

    def near_point(self, lat: float, lon: float, miles: float) -> list[tuple[Station, float]]:
        """Stations inside a radius, each with its distance in miles."""

    def near_route(self, line: Line, miles: float) -> list[Station]:
        """A superset of the stations within ``miles`` of the line."""


def _rows(queryset) -> list[Station]:
    rows = list(queryset.values(*FIELDS))
    for row in rows:
        row["price"] = float(row["price"])
    return rows


class MemoryStations:
    name = "memory"

    def __init__(self) -> None:
        self.stations = _rows(FuelStation.objects.all())
        self.vectors = (
            unit_vectors(
                [s["latitude"] for s in self.stations], [s["longitude"] for s in self.stations]
            )
            if self.stations
            else np.empty((0, 3))
        )

    def has_data(self) -> bool:
        return bool(self.stations)

    def near_point(self, lat: float, lon: float, miles: float) -> list[tuple[Station, float]]:
        centre = unit_vectors([lat], [lon])[0]
        distances = chord_to_miles(np.linalg.norm(self.vectors - centre, axis=1))
        limit = chord_to_miles(miles_to_chord(miles))
        return [(self.stations[i], float(distances[i])) for i in np.flatnonzero(distances <= limit)]

    def near_route(self, line: Line, miles: float) -> list[Station]:
        return self.stations  # a KD-tree projection in the planner does the filtering


class PostGISStations:
    name = "postgis"
    _COLUMNS = ", ".join(FIELDS)

    def has_data(self) -> bool:
        return FuelStation.objects.exists()

    def near_point(self, lat: float, lon: float, miles: float) -> list[tuple[Station, float]]:
        sql = (
            f"SELECT {self._COLUMNS}, "
            "ST_Distance(location, p, false) / %(m)s FROM planner_fuelstation, "
            "LATERAL (SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography AS p) q "
            "WHERE ST_DWithin(location, p, %(r)s, false)"
        )
        params = {"m": METERS_PER_MILE, "lon": lon, "lat": lat, "r": miles * METERS_PER_MILE}
        return [(self._row(values[:-1]), values[-1]) for values in self._run(sql, params)]

    def near_route(self, line: Line, miles: float) -> list[Station]:
        coarse = simplify_line(line, _PREFILTER_TOLERANCE_DEGREES)
        wkt = "SRID=4326;LINESTRING(" + ", ".join(f"{x:.4f} {y:.4f}" for x, y in coarse) + ")"
        sql = (
            f"SELECT {self._COLUMNS} FROM planner_fuelstation "
            "WHERE ST_DWithin(location, ST_GeogFromText(%s), %s, false)"
        )
        meters = (miles + _PREFILTER_MARGIN_MILES) * METERS_PER_MILE
        return [self._row(values) for values in self._run(sql, (wkt, meters))]

    @staticmethod
    def _run(sql: str, params) -> list[tuple]:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()

    @staticmethod
    def _row(values) -> Station:
        row = dict(zip(FIELDS, values, strict=True))
        row["price"] = float(row["price"])
        return row


def postgis_available() -> bool:
    """True when this database is PostgreSQL and the migration created ``location``."""
    if connection.vendor != "postgresql":
        return False
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'planner_fuelstation' AND column_name = 'location'"
        )
        return cursor.fetchone() is not None


def _choose() -> StationSource:
    wanted = settings.STATION_BACKEND
    if wanted == "postgis" and not postgis_available():
        raise RuntimeError(
            "STATION_BACKEND=postgis needs PostgreSQL with the PostGIS extension; "
            "run `python manage.py migrate` on such a database."
        )
    if wanted == "postgis" or (wanted == "auto" and postgis_available()):
        return PostGISStations()
    return MemoryStations()


_source: StationSource | None = None
_lock = threading.Lock()


def get_repository() -> StationSource:
    global _source
    with _lock:
        if _source is None:
            source = _choose()
            if not source.has_data():
                return source  # do not cache "no data"; an import may be running
            _source = source
        return _source


def reset_cache() -> None:
    global _source
    with _lock:
        _source = None


def warm_up() -> None:
    try:
        source = get_repository()
        logger.info("Station source: %s (data loaded: %s)", source.name, source.has_data())
    except (DatabaseError, RuntimeError):
        logger.warning("Station data not ready; run migrate and load_fuel_stations.")
    finally:
        # Forked workers must open their own database connections.
        connections.close_all()
