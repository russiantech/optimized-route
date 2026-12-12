import pytest

from planner.services.errors import LocationNotFound, OutsideUSA
from planner.services.geocoding import resolve


@pytest.mark.parametrize(
    "query",
    ["Dallas, TX", "dallas, texas, USA", "75201", "32.7767,-96.7970"],
)
def test_common_inputs_resolve_without_any_api_call(maps, query):
    place = resolve(query)
    assert place.lat == pytest.approx(32.78, abs=0.2)
    assert place.external_calls == 0
    assert maps.calls == []


def test_free_form_address_uses_the_geocoder_once_then_cache(maps):
    maps.places["1600 Pennsylvania Ave, Washington"] = [
        {"lat": "38.8977", "lon": "-77.0365", "display_name": "White House"}
    ]
    assert resolve("1600 Pennsylvania Ave, Washington").external_calls == 1
    assert resolve("1600 Pennsylvania Ave, Washington").external_calls == 0
    assert len(maps.calls) == 1


def test_unknown_place(maps):
    with pytest.raises(LocationNotFound):
        resolve("Nowhere at all")


@pytest.mark.parametrize("query", ["51.5074,-0.1278", "43.6532,-79.3832", "19.43,-99.13"])
def test_coordinates_outside_the_usa_are_rejected(query):
    with pytest.raises(OutsideUSA):
        resolve(query)


def test_picked_coordinates_are_named_after_the_nearest_town(maps):
    assert resolve("35.2220,-101.8313").label == "Near Amarillo, TX"
    assert maps.calls == []
