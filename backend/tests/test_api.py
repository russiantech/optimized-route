import pytest
from django.core.management import call_command

URL = "/api/v1/fuel-plans/"
TRIP = {"start": "Oklahoma City, OK", "finish": "Albuquerque, NM"}

pytestmark = pytest.mark.django_db


def post(client, **overrides):
    return client.post(URL, {**TRIP, **overrides}, content_type="application/json")


def test_plan_has_route_stops_and_consistent_totals(client, maps, corridor):
    maps.route_miles = 800
    response = post(client)
    assert response.status_code == 200, response.json()
    body = response.json()

    assert body["route"]["distance_miles"] == 800
    assert body["route"]["geometry"]["type"] == "LineString"
    names = [stop["station"]["name"] for stop in body["fuel_stops"]]
    assert names[0] == "Departure Cheap"
    assert "Mid Cheap" in names
    assert "Off Route Bargain" not in names

    summary = body["summary"]
    assert summary["total_gallons_consumed"] == 80
    assert summary["total_gallons_purchased"] == pytest.approx(80, abs=0.05)
    assert summary["total_fuel_cost"] == pytest.approx(
        sum(stop["cost"] for stop in body["fuel_stops"]), abs=0.001
    )
    assert summary["number_of_stops"] == len(names) - 1
    assert body["meta"]["external_api_calls"] == 1
    assert len(maps.calls) == 1


def test_repeat_request_makes_no_external_call(client, maps, corridor):
    maps.route_miles = 800
    post(client)
    assert post(client).json()["meta"]["external_api_calls"] == 0
    assert len(maps.calls) == 1


def test_full_tank_short_trip_costs_nothing(client, maps, corridor):
    maps.route_miles = 300
    body = post(client, start_fuel_percent=100).json()
    assert body["fuel_stops"] == []
    assert body["summary"]["total_fuel_cost"] == 0


def test_map_link_renders_without_credentials(client, maps, corridor, settings):
    maps.route_miles = 800
    settings.API_KEY = "secret"
    body = client.post(URL, TRIP, content_type="application/json", HTTP_X_API_KEY="secret").json()
    page = client.get(body["map_url"])
    assert page.status_code == 200
    assert b"leaflet" in page.content and b"Mid Cheap" in page.content
    assert client.get(body["map_url"][:-3] + "xyz").status_code == 400


def test_api_key_is_enforced_when_configured(client, maps, corridor, settings):
    settings.API_KEY = "secret"
    response = post(client)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert maps.calls == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"start": ""},
        {"start_fuel_percent": 101},
        {"stop_penalty_usd": -1},
        {"corridor_miles": 500},
    ],
)
def test_invalid_input(client, overrides):
    response = post(client, **overrides)
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


@pytest.mark.parametrize(
    "setup, status, code",
    [
        ({"fail": True}, 503, "routing_unavailable"),
        ({"route_status": 500}, 503, "routing_unavailable"),
        ({"route_code": "NoRoute"}, 422, "no_route"),
        ({"route_miles": 2500}, 422, "no_feasible_fuel_plan"),
    ],
)
def test_upstream_and_route_failures(client, maps, corridor, setup, status, code):
    for name, value in setup.items():
        setattr(maps, name, value)
    response = post(client)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code


def test_same_start_and_finish(client, maps, corridor):
    response = post(client, finish=TRIP["start"])
    assert response.status_code == 400
    assert maps.calls == []


def test_station_listing_filters_and_paginates(client, corridor):
    body = client.get("/api/v1/fuel-stations/?state=tx&ordering=price").json()
    assert [s["name"] for s in body["results"]] == ["Mid Cheap", "Mid Expensive"]
    first = body["results"][0]["id"]
    assert client.get(f"/api/v1/fuel-stations/{first}/").json()["name"] == "Mid Cheap"
    assert client.get("/api/v1/fuel-stations/999999/").json()["error"]["code"] == "not_found"


def test_health_reflects_data_availability(client, db):
    assert client.get("/api/v1/health/").status_code == 503


def test_health_ok(client, corridor):
    assert client.get("/api/v1/health/").json() == {"status": "ok", "stations": 6}


def test_openapi_schema_and_docs_page(client):
    assert b"/api/v1/fuel-plans/" in client.get("/api/schema/").content
    assert b"swagger-ui" in client.get("/api/docs/").content


def test_reserve_is_never_spent(client, maps, corridor):
    maps.route_miles = 800
    body = post(client, reserve_miles=100).json()
    assert all(stop["fuel_on_arrival_gallons"] >= 10 for stop in body["fuel_stops"][1:])
    positions = [stop["route_mile"] for stop in body["fuel_stops"]] + [800]
    assert max(b - a for a, b in zip(positions, positions[1:], strict=False)) <= 400
    # 80 gallons are burned and 10 more stay in the tank as the reserve.
    assert body["summary"]["total_gallons_purchased"] == pytest.approx(90, abs=0.05)


def test_price_is_estimated_when_no_station_is_near_the_start(client, maps, corridor):
    response = post(client, start="Amarillo, TX", finish="Albuquerque, NM")
    body = response.json()
    assert response.status_code == 200, body
    assert body["fuel_stops"][0]["price_is_estimate"] is True


def test_smoke_test_command(maps, corridor, capsys):
    maps.route_miles = 800
    call_command("smoke_test", start=TRIP["start"], finish=TRIP["finish"])
    assert "Total $" in capsys.readouterr().out


def test_nearest_place_names_a_map_click_without_external_calls(client, maps):
    body = client.get("/api/v1/places/nearest/?lat=35.222&lon=-101.8313").json()
    assert body["label"] == "Near Amarillo, TX"
    assert (body["latitude"], body["longitude"]) == (35.222, -101.8313)
    assert maps.calls == []


@pytest.mark.parametrize(
    "query, status, code",
    [
        ("lat=51.5&lon=-0.12", 422, "outside_usa"),
        ("lat=abc&lon=1", 400, "validation_error"),
        ("lat=95&lon=1", 400, "validation_error"),
        ("lat=35", 400, "validation_error"),
    ],
)
def test_nearest_place_errors(client, query, status, code):
    response = client.get(f"/api/v1/places/nearest/?{query}")
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)


def test_nearest_place_requires_the_api_key(client, settings):
    settings.API_KEY = "secret"
    assert client.get("/api/v1/places/nearest/?lat=35&lon=-101").status_code == 401


@pytest.mark.parametrize("start_percent", [0, 10, 60])
def test_reserve_is_physically_held_in_the_tank(client, maps, corridor, start_percent):
    """Replay the plan against a real tank instead of trusting reported levels."""
    maps.route_miles = 800
    body = post(client, reserve_miles=100, start_fuel_percent=start_percent).json()
    tank, position = start_percent / 2, 0.0  # 50 gallon tank
    for stop in body["fuel_stops"]:
        tank -= (stop["route_mile"] - position) / 10
        assert stop["fuel_on_arrival_gallons"] == pytest.approx(tank, abs=0.1)
        if stop["route_mile"] > 0:
            assert tank >= 10 - 0.1
        tank += stop["gallons"]
        assert tank <= 50 + 0.1
        position = stop["route_mile"]
    assert tank - (800 - position) / 10 >= 10 - 0.1


@pytest.mark.parametrize(
    "field", ["start_fuel_percent", "stop_penalty_usd", "corridor_miles", "reserve_miles"]
)
@pytest.mark.parametrize("value", ["nan", "inf"])
def test_non_finite_numbers_are_rejected(client, maps, corridor, field, value):
    assert post(client, **{field: value}).status_code == 400


def _fields(serializer):
    """Nested ``{name: {...}}`` for a serializer, following nested and list fields."""
    shape = {}
    for name, field in serializer().fields.items():
        inner = getattr(field, "child", field)
        shape[name] = _fields(type(inner)) if hasattr(inner, "fields") else None
    return shape


def _shape(value):
    if isinstance(value, dict):
        return {k: _shape(v) for k, v in value.items()}
    if isinstance(value, list) and value and isinstance(value[0], dict):
        return _shape(value[0])
    return None


def test_schema_matches_responses(client, maps, corridor):
    """Swagger documents exactly the keys the API really returns."""
    from planner.api.schemas import FuelPlanSerializer

    maps.route_miles = 800
    body = post(client).json()
    body["route"]["geometry"] = None  # free-form GeoJSON
    documented = _fields(FuelPlanSerializer)
    documented["route"]["geometry"] = None
    assert _shape(body) == documented
