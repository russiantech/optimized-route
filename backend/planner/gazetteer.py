"""Offline lookup of US places and ZIP codes (see ``scripts/build_gazetteer.py``)."""

import csv
import gzip
from functools import lru_cache

from django.conf import settings

from planner.domain.text import normalise_place

Point = tuple[float, float]  # (latitude, longitude)


def _read(name: str):
    with gzip.open(
        settings.BASE_DIR / "data" / name, "rt", encoding="utf-8", newline=""
    ) as handle:
        yield from csv.DictReader(handle)


@lru_cache(maxsize=1)
def _places() -> dict[tuple[str, str], Point]:
    return {
        (r["name"], r["state"]): (float(r["lat"]), float(r["lon"]))
        for r in _read("us_places.csv.gz")
    }


@lru_cache(maxsize=1)
def zips() -> dict[str, tuple[str, float, float, str]]:
    return {
        r["zip"]: (r["state"], float(r["lat"]), float(r["lon"]), r["city"])
        for r in _read("us_zips.csv.gz")
    }


def find_city(city: str, state: str) -> Point | None:
    return _places().get((normalise_place(city), state.upper()))
