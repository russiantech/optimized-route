"""The memory and PostGIS station lookups must be interchangeable."""

import pytest
from django.db import connection

from planner.services import stations

pytestmark = pytest.mark.django_db
TRIP = {"start": "Oklahoma City, OK", "finish": "Albuquerque, NM"}


def has_postgis() -> bool:
    return connection.vendor == "postgresql" and stations.postgis_available()


needs_postgis = pytest.mark.skipif(
    connection.vendor != "postgresql", reason="PostGIS tests need DATABASE_URL=postgres://…"
)


def plan(client, settings, backend):
    settings.STATION_BACKEND = backend
    stations.reset_cache()
    response = client.post("/api/v1/fuel-plans/", TRIP, content_type="application/json")
    assert response.status_code == 200, response.json()
    return response.json()


def test_auto_uses_memory_on_sqlite(client, maps, corridor, settings):
    maps.route_miles = 800
    body = plan(client, settings, "auto")
    assert body["meta"]["station_backend"] == ("postgis" if has_postgis() else "memory")


@needs_postgis
def test_postgis_and_memory_choose_the_same_stops(client, maps, corridor, settings):
    maps.route_miles = 800
    memory = plan(client, settings, "memory")
    spatial = plan(client, settings, "postgis")
    assert spatial["meta"]["station_backend"] == "postgis"
    assert memory["meta"]["station_backend"] == "memory"
    pick = lambda body: [(s["station"]["id"], s["gallons"], s["cost"]) for s in body["fuel_stops"]]  # noqa: E731
    assert pick(spatial) == pick(memory)
    assert spatial["summary"] == memory["summary"]
    assert spatial["meta"]["stations_in_corridor"] == memory["meta"]["stations_in_corridor"]


@needs_postgis
def test_spatial_query_prefilters_in_the_database(corridor):
    line = [[-97.5, 35.4], [-106.6, 35.1]]
    near = stations.PostGISStations().near_route(line, 10)
    assert {s["name"] for s in near} == {
        "Departure Cheap", "Departure Dear", "Mid Expensive", "Mid Cheap", "Far Along",
    }  # the Kansas bargain is hundreds of miles away


@needs_postgis
def test_postgis_near_point_reports_distance_in_miles(corridor):
    found = stations.PostGISStations().near_point(35.47, -97.51, 5)
    assert {s["name"] for s, _ in found} == {"Departure Cheap", "Departure Dear"}
    assert all(0 <= miles < 2 for _, miles in found)


@needs_postgis
def test_explicit_postgis_backend_fails_loudly_when_unavailable(settings, monkeypatch):
    monkeypatch.setattr(stations, "postgis_available", lambda: False)
    settings.STATION_BACKEND = "postgis"
    stations.reset_cache()
    with pytest.raises(RuntimeError, match="PostGIS"):
        stations.get_repository()


def test_no_data_is_a_503_not_a_client_error(client, maps, db):
    response = client.post("/api/v1/fuel-plans/", TRIP, content_type="application/json")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "data_unavailable"
    assert maps.calls == []


def test_root_redirects_to_the_api_docs(client):
    response = client.get("/")
    assert response.status_code == 302 and response["Location"] == "/api/docs/"


def test_cross_origin_requests_from_the_client_are_allowed(client, settings):
    settings.CORS_ALLOWED_ORIGINS = ["http://localhost:5173"]
    response = client.get("/api/v1/health/", HTTP_ORIGIN="http://localhost:5173")
    assert response["Access-Control-Allow-Origin"] == "http://localhost:5173"
    assert "Access-Control-Allow-Origin" not in client.get(
        "/api/v1/health/", HTTP_ORIGIN="https://evil.example"
    )
