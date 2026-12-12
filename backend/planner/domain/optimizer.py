"""Exact minimum-cost refuelling along a fixed route.

Problem
-------
Stations sit at known mile posts with known prices. Choose where to stop and how
much to buy so that the tank never runs dry or overflows, minimising

    fuel spend + stop_penalty * number_of_stops

``stop_penalty`` models the driver time and detour of pulling off the highway;
without it the cheapest plan can contain absurd half-gallon top-ups.

Key property
------------
In an optimal plan every purchase either (a) buys exactly enough to arrive at
the next stop empty, or (b) fills the tank. So the fuel level on arrival at a
station can only be zero, ``tank - distance`` from an earlier stop, or what is
left of the starting fuel. That finite state space makes dynamic programming
exact. Sorting each station's states and keeping a running minimum gives
``O(n * w * log w)`` for ``n`` stations with ``w`` stations per tank range.

Fuel is measured in miles of range internally, which keeps ``mpg`` out of the
recurrence. This module is pure Python with no Django dependency.
"""

from bisect import bisect_left, bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import accumulate

_EPS = 1e-6


@dataclass(frozen=True, slots=True)
class Candidate:
    """A station that could be used, positioned along the route."""

    key: int
    mile: float
    price: float  # USD per gallon


@dataclass(frozen=True, slots=True)
class Purchase:
    """One refuelling stop in the chosen plan."""

    key: int
    mile: float
    price: float
    gallons: float
    arrival_range_miles: float


class InfeasibleRouteError(Exception):
    """No station is reachable somewhere along the route."""

    def __init__(self, from_mile: float, next_mile: float | None):
        self.from_mile = from_mile
        self.next_mile = next_mile
        super().__init__(f"No fuel reachable after mile {from_mile:.0f}")


@dataclass(slots=True)
class _State:
    cost: float
    parent: tuple[int, float] | None = None  # (station index, arrival range)
    bought_miles: float = 0.0


def optimise(
    candidates: Sequence[Candidate],
    *,
    total_miles: float,
    range_miles: float,
    mpg: float,
    start_range_miles: float = 0.0,
    stop_penalty: float = 0.0,
) -> list[Purchase]:
    """Return the cheapest purchases, in route order.

    Raises ``InfeasibleRouteError`` when the destination cannot be reached.
    """
    if start_range_miles + _EPS >= total_miles:
        return []

    # The key breaks ties, so equal offers resolve the same way for any input order.
    stations = sorted(
        (c for c in candidates if 0 <= c.mile <= total_miles),
        key=lambda c: (c.mile, c.price, c.key),
    )
    _check_reachable(stations, total_miles, range_miles, start_range_miles)

    miles = [s.mile for s in stations] + [total_miles]
    destination = len(stations)
    # states[j] maps "range left on arrival" to the best way of achieving it.
    states: list[dict[float, _State]] = [{} for _ in miles]

    def relax(index: int, arrival: float, state: _State) -> None:
        key = round(arrival, 6)
        best = states[index].get(key)
        if best is None or state.cost < best.cost:
            states[index][key] = state

    # Reach any station within the starting fuel without buying anything.
    for j in range(bisect_right(miles, start_range_miles + _EPS)):
        relax(j, max(start_range_miles - miles[j], 0.0), _State(0.0))

    for i, station in enumerate(stations):
        if not states[i]:
            continue
        per_mile = station.price / mpg
        levels = sorted(states[i])
        # Cost of "arrive here with `level`", credited for the fuel already held.
        adjusted = [(states[i][lv].cost - per_mile * lv, lv) for lv in levels]
        prefix_best = list(accumulate(adjusted, min))

        for j in range(i + 1, bisect_right(miles, station.mile + range_miles + _EPS)):
            distance = miles[j] - station.mile

            # (a) Buy just enough to arrive empty: needs level <= distance.
            usable = bisect_right(levels, distance + _EPS)
            if usable:
                value, level = prefix_best[usable - 1]
                cost = value + per_mile * distance + stop_penalty
                relax(j, 0.0, _State(cost, (i, level), max(distance - level, 0.0)))

            # (b) Fill up: needs room in the tank. Pointless before the finish.
            room = bisect_left(levels, range_miles - _EPS)
            if room and j != destination:
                value, level = prefix_best[room - 1]
                cost = value + per_mile * range_miles + stop_penalty
                relax(
                    j,
                    max(range_miles - distance, 0.0),
                    _State(cost, (i, level), range_miles - level),
                )

    if not states[destination]:  # defensive: reachability was checked above
        raise InfeasibleRouteError(stations[-1].mile if stations else 0.0, None)
    return _rebuild(stations, states, destination, mpg)


def _check_reachable(
    stations: Sequence[Candidate], total: float, range_miles: float, start: float
) -> None:
    reach, last_mile = start, 0.0
    for station in stations:
        if station.mile > reach + _EPS:
            raise InfeasibleRouteError(last_mile, station.mile)
        reach = max(reach, station.mile + range_miles)
        last_mile = station.mile
    if total > reach + _EPS:
        raise InfeasibleRouteError(last_mile, None)


def _rebuild(
    stations: Sequence[Candidate],
    states: list[dict[float, _State]],
    destination: int,
    mpg: float,
) -> list[Purchase]:
    """Walk parent pointers back from the cheapest destination state."""
    state = min(states[destination].values(), key=lambda s: s.cost)
    purchases: list[Purchase] = []
    while state.parent is not None:
        index, level = state.parent
        station = stations[index]
        if state.bought_miles > _EPS:
            purchases.append(
                Purchase(
                    station.key, station.mile, station.price, state.bought_miles / mpg, level
                )
            )
        state = states[index][level]
    return purchases[::-1]
