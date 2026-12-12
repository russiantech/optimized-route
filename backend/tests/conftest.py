"""Shared fixtures. No test touches the network."""

import pytest
import requests
from django.core.cache import cache

from planner.models import FuelStation
from planner.services import stations


@pytest.fixture(autouse=True)
def isolated_state(settings):
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    settings.API_KEY = ""
    cache.clear()
    stations.reset_cache()
    yield
    stations.reset_cache()


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def json(self):
        return self.payload


class FakeMapServer:
    """Stands in for OSRM and Nominatim and records every call made."""

    def __init__(self):
        self.calls = []
        self.route_miles = None
        self.route_status = 200
        self.route_code = "Ok"
        self.fail = False
        self.places = {}

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append(url)
        if self.fail:
            raise requests.ConnectionError("down")
        if "nominatim" in url:
            return FakeResponse(self.places.get(params["q"], []))
        start, end = (
            tuple(map(float, point.split(","))) for point in url.rsplit("/", 1)[1].split(";")
        )
        coords = [
            [start[0] + (end[0] - start[0]) * i / 200, start[1] + (end[1] - start[1]) * i / 200]
            for i in range(201)
        ]
        miles = self.route_miles or 69.0 * abs(end[0] - start[0]) * 0.8
        body = {
            "code": self.route_code,
            "routes": [
                {
                    "distance": miles * 1609.344,
                    "duration": miles / 55 * 3600,
                    "geometry": {"type": "LineString", "coordinates": coords},
                }
            ],
        }
        return FakeResponse(body, self.route_status)


@pytest.fixture
def maps(monkeypatch):
    server = FakeMapServer()
    monkeypatch.setattr("planner.services.http.session.get", server.get)
    return server


# Along the 35th parallel, from Oklahoma City (-97.5) towards Albuquerque (-106.6).
CORRIDOR = [
    (1, "Departure Cheap", "OK", 35.47, -97.52, "3.100"),
    (2, "Departure Dear", "OK", 35.47, -97.50, "3.900"),
    (3, "Mid Expensive", "TX", 35.35, -100.5, "3.800"),
    (4, "Mid Cheap", "TX", 35.26, -102.5, "2.800"),
    (5, "Far Along", "NM", 35.17, -104.6, "3.300"),
    (6, "Off Route Bargain", "KS", 37.7, -101.0, "1.000"),
]


@pytest.fixture
def corridor(db):
    FuelStation.objects.bulk_create(
        FuelStation(
            opis_id=i, name=name, address="I-40", city="Town", state=state,
            latitude=lat, longitude=lon, price=price, price_min=price, price_max=price,
        )
        for i, name, state, lat, lon, price in CORRIDOR
    )
