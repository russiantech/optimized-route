"""Orchestrates a request: geocode, route, find stations, optimise, describe."""

import logging
import time
from dataclasses import asdict, dataclass, replace
from decimal import ROUND_HALF_UP, Decimal
from statistics import fmean

from django.conf import settings

from planner.domain.geo import RouteIndex, simplify, unit_vectors
from planner.domain.optimizer import Candidate, InfeasibleRouteError, Purchase, optimise

from .errors import DataUnavailable, NoFeasiblePlan, PlanningError
from .geocoding import Location, resolve
from .routing import driving_route
from .stations import Station, StationSource, get_repository

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PlanRequest:
    start: str
    finish: str
    start_fuel_percent: float
    stop_penalty_usd: float
    corridor_miles: float
    reserve_miles: float = 0.0

    def as_dict(self) -> dict:
        return asdict(self)


def _money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), ROUND_HALF_UP)


def _departure_station(
    source: StationSource,
    origin: Location,
    stations: list[Station],
    corridor: dict[int, tuple[float, float]],
) -> tuple[int, float, bool] | None:
    """Where to buy the first tank: ``(index in stations, distance, price_is_estimate)``.

    The cheapest station near the origin (added to ``stations`` if the corridor
    search did not already include it). If there is none, the cheapest-to-reach
    corridor station stands in as the price estimate for fuel already needed.
    """
    nearby = source.near_point(origin.lat, origin.lon, settings.DEPARTURE_RADIUS_MILES)
    if nearby:
        station, distance = min(
            nearby, key=lambda item: (item[0]["price"], round(item[1], 3), item[0]["id"])
        )
        known = {s["id"]: i for i, s in enumerate(stations)}
        if station["id"] not in known:
            stations.append(station)
            known[station["id"]] = len(stations) - 1
        return known[station["id"]], distance, False
    if corridor:
        position = min(corridor, key=lambda i: corridor[i][0])
        return position, corridor[position][1], True
    return None


def build_plan(request: PlanRequest) -> dict:
    started = time.perf_counter()
    source = get_repository()
    if not source.has_data():
        raise DataUnavailable("No fuel price data is loaded. Run `load_fuel_stations`.")

    origin, destination = resolve(request.start), resolve(request.finish)
    if (round(origin.lat, 3), round(origin.lon, 3)) == (
        round(destination.lat, 3),
        round(destination.lon, 3),
    ):
        raise SameLocation("Start and finish are the same place.")
    route = driving_route(origin, destination)

    # The source returns a superset near the route; the exact corridor and each
    # station's mile post are then computed against the full-resolution line.
    # Sorted by id so equal offers resolve identically whichever source answered.
    stations = sorted(
        source.near_route(route.coordinates, request.corridor_miles), key=lambda s: s["id"]
    )
    vectors = unit_vectors([s["latitude"] for s in stations], [s["longitude"] for s in stations])
    hits, miles, offsets = RouteIndex(route.coordinates, route.distance_miles).project(
        vectors, request.corridor_miles
    ) if stations else ([], [], [])
    corridor = {int(i): (float(m), float(o)) for i, m, o in zip(hits, miles, offsets, strict=True)}

    tank_miles = settings.VEHICLE_MAX_RANGE_MILES
    start_miles = tank_miles * request.start_fuel_percent / 100
    # The reserve is fuel the plan may never burn, so optimise with what is left.
    reserve = request.reserve_miles
    usable_miles = tank_miles - reserve
    usable_start = max(start_miles - reserve, 0.0)
    positions = dict(corridor)
    departure = _departure_station(source, origin, stations, corridor)
    if departure:
        positions[departure[0]] = (0.0, departure[1])

    try:
        purchases = optimise(
            [Candidate(i, mile, stations[i]["price"]) for i, (mile, _) in positions.items()],
            total_miles=route.distance_miles,
            range_miles=usable_miles,
            mpg=settings.VEHICLE_MPG,
            start_range_miles=usable_start,
            stop_penalty=request.stop_penalty_usd,
        )
    except InfeasibleRouteError as error:
        raise NoFeasiblePlan(
            "The route cannot be driven with the stations available: no reachable fuel "
            f"after mile {error.from_mile:.0f}.",
            from_mile=round(error.from_mile, 1),
            next_station_mile=None if error.next_mile is None else round(error.next_mile, 1),
            hint="Increase corridor_miles or start_fuel_percent, or lower reserve_miles.",
        ) from error

    # Starting below the reserve, the shortfall has to be bought with the first
    # fill (always at mile 0 then, as there is no usable fuel to leave with).
    top_up = max(reserve - start_miles, 0.0)
    if top_up and purchases:
        first = purchases[0]
        purchases[0] = replace(first, gallons=first.gallons + top_up / settings.VEHICLE_MPG)

    stops = [
        _describe_stop(
            number,
            purchase,
            stations,
            positions,
            departure,
            # Real fuel on arrival: nothing of the top-up is aboard before it is bought.
            reserve - (top_up if number == 1 else 0.0),
        )
        for number, purchase in enumerate(purchases, start=1)
    ]
    plan = {
        "origin": _describe_location(origin),
        "destination": _describe_location(destination),
        "route": {
            "distance_miles": round(route.distance_miles, 1),
            "duration_hours": round(route.duration_hours, 2),
            "geometry": {"type": "LineString", "coordinates": simplify(route.coordinates)},
        },
        "vehicle": {
            "max_range_miles": tank_miles,
            "miles_per_gallon": settings.VEHICLE_MPG,
            "tank_gallons": tank_miles / settings.VEHICLE_MPG,
            "start_fuel_gallons": round(start_miles / settings.VEHICLE_MPG, 2),
        },
        "fuel_stops": stops,
        "summary": _summarise(
            stops,
            sum(p.gallons for p in purchases),
            route.distance_miles,
            [stations[i]["price"] for i in corridor],
        ),
        "meta": {
            "external_api_calls": origin.external_calls
            + destination.external_calls
            + route.external_calls,
            "route_cached": route.external_calls == 0,
            "stations_in_corridor": len(corridor),
            "station_backend": source.name,
            "computation_ms": round((time.perf_counter() - started) * 1000, 1),
            "assumptions": [
                "Prices are USD per gallon from the supplied list, which carries no date.",
                "Station positions are city-level; confirm the exit before relying on one.",
                "Detour distance to a station is not added to fuel use.",
                f"Each stop is weighted as ${request.stop_penalty_usd:g} when choosing; "
                "it is not included in the fuel cost.",
            ],
        },
    }
    logger.info(
        "plan %s -> %s: %.0f mi, %d stops, %d external calls, %.0f ms",
        origin.label, destination.label, route.distance_miles, len(stops),
        plan["meta"]["external_api_calls"], plan["meta"]["computation_ms"],
    )
    return plan


class SameLocation(PlanningError):
    status = 400
    code = "validation_error"


def _describe_location(location: Location) -> dict:
    return {
        "query": location.query,
        "label": location.label,
        "latitude": location.lat,
        "longitude": location.lon,
    }


def _describe_stop(
    number: int,
    purchase: Purchase,
    stations: list[Station],
    positions: dict[int, tuple[float, float]],
    departure: tuple[int, float, bool] | None,
    held_back_miles: float,
) -> dict:
    station = stations[purchase.key]
    is_departure = bool(departure) and purchase.key == departure[0]
    return {
        "sequence": number,
        "station": {k: station[k] for k in station if k != "price"},
        "is_departure_fill": is_departure,
        "price_is_estimate": is_departure and departure[2],
        "route_mile": round(purchase.mile, 1),
        "off_route_miles": round(positions[purchase.key][1], 1),
        "price_per_gallon": round(purchase.price, 3),
        "fuel_on_arrival_gallons": round(
            (purchase.arrival_range_miles + held_back_miles) / settings.VEHICLE_MPG, 2
        ),
        "gallons": round(purchase.gallons, 2),
        "cost": float(_money(purchase.gallons * purchase.price)),
    }


def _summarise(
    stops: list[dict], gallons: float, distance: float, corridor_prices: list[float]
) -> dict:
    total = sum((_money(s["cost"]) for s in stops), Decimal("0.00"))
    average = fmean(corridor_prices) if corridor_prices else None
    return {
        "currency": "USD",
        "total_fuel_cost": float(total),
        "total_gallons_purchased": round(gallons, 2),
        "total_gallons_consumed": round(distance / settings.VEHICLE_MPG, 2),
        "number_of_stops": sum(not s["is_departure_fill"] for s in stops),
        "average_price_paid": round(float(total) / gallons, 3) if gallons else None,
        "corridor_average_price": round(average, 3) if average else None,
        "estimated_savings_vs_average": (
            float(_money(average * gallons - float(total))) if average and gallons else 0.0
        ),
    }
