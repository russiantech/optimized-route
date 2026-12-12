"""Optimizer tests. The ground truth is an independent LP / exhaustive search."""

import itertools
import random

import numpy as np
import pytest
from scipy.optimize import linprog

from planner.domain.optimizer import Candidate, InfeasibleRouteError, optimise

RANGE, MPG = 500.0, 10.0


def run(stations, total, start=0.0, penalty=0.0, tank=RANGE):
    candidates = [Candidate(key=i, mile=m, price=p) for i, (m, p) in enumerate(stations)]
    return optimise(
        candidates,
        total_miles=total,
        range_miles=tank,
        mpg=MPG,
        start_range_miles=start,
        stop_penalty=penalty,
    )


def spend(purchases):
    return sum(p.gallons * p.price for p in purchases)


def lp_cost(stations, total, start):
    """Cheapest fuel spend when stopping at (at most) these stations, else None."""
    stations = sorted(stations)
    if not stations:
        return 0.0 if start >= total else None
    rows, limits = [], []
    checkpoints = [m for m, _ in stations] + [total]
    for k, mile in enumerate(checkpoints):
        bought_before = [1.0 if i < k else 0.0 for i in range(len(stations))]
        rows.append([-x for x in bought_before])  # never run dry on arrival
        limits.append((start - mile) / MPG)
        if k < len(stations):  # never overfill when leaving station k
            rows.append([1.0 if i <= k else 0.0 for i in range(len(stations))])
            limits.append((RANGE - start + mile) / MPG)
    result = linprog([p for _, p in stations], A_ub=rows, b_ub=limits, bounds=(0, None))
    return result.fun if result.success else None


def test_short_trip_on_a_full_tank_needs_no_purchase():
    assert run([(100, 3.0)], total=300, start=500) == []


def test_empty_tank_buys_exactly_the_trip_distance():
    purchases = run([(0, 3.0)], total=300)
    assert [(p.key, p.gallons) for p in purchases] == [(0, pytest.approx(30))]


def test_buys_just_enough_to_reach_cheaper_fuel():
    first, second = run([(0, 4.0), (200, 3.0)], total=600)
    assert first.gallons == pytest.approx(20)
    assert second.gallons == pytest.approx(40)
    assert second.arrival_range_miles == pytest.approx(0)


def test_fills_up_when_current_fuel_is_the_cheapest():
    first, second = run([(0, 3.0), (400, 4.0)], total=800)
    assert first.gallons == pytest.approx(50)
    assert second.gallons == pytest.approx(30)


def test_long_trip_never_exceeds_range():
    stations = [(m, 3 + (m % 700) / 1000) for m in range(0, 2800, 90)]
    purchases = run(stations, total=2800)
    tank, position = 0.0, 0.0
    for p in purchases:
        tank -= p.mile - position
        assert tank >= -1e-6
        tank += p.gallons * MPG
        assert tank <= RANGE + 1e-6
        position = p.mile
    assert tank >= 2800 - position - 1e-6
    assert sum(p.gallons for p in purchases) == pytest.approx(280)


def test_gap_longer_than_range_is_reported():
    with pytest.raises(InfeasibleRouteError) as error:
        run([(0, 3.0), (100, 3.0), (700, 3.0)], total=900)
    assert (error.value.from_mile, error.value.next_mile) == (100, 700)


def test_no_station_at_departure_with_empty_tank_is_infeasible():
    with pytest.raises(InfeasibleRouteError):
        run([(50, 3.0)], total=300)


def test_gap_of_exactly_the_range_is_allowed():
    assert len(run([(0, 3.0), (500, 3.0)], total=1000)) == 2


def test_stop_penalty_removes_trivial_top_ups():
    stations = [(0, 3.20), (10, 3.19), (20, 3.18), (30, 3.17)]
    assert len(run(stations, total=400)) == 4
    assert len(run(stations, total=400, penalty=5.0)) == 1


@pytest.mark.parametrize("seed", range(250))
def test_matches_linear_programme(seed):
    rng = random.Random(seed)
    total = rng.uniform(100, 1800)
    start = rng.choice([0.0, 120.0, 500.0])
    stations = [(0.0, rng.uniform(2.5, 5))] if start == 0 else []
    stations += [(rng.uniform(0, total), rng.uniform(2.5, 5)) for _ in range(rng.randint(0, 12))]
    expected = lp_cost(stations, total, start)
    if expected is None:
        with pytest.raises(InfeasibleRouteError):
            run(stations, total, start)
    else:
        assert spend(run(stations, total, start)) == pytest.approx(expected, abs=1e-5)


@pytest.mark.parametrize("seed", range(60))
def test_stop_penalty_matches_exhaustive_search(seed):
    rng = random.Random(1000 + seed)
    total = rng.uniform(200, 1500)
    start = rng.choice([0.0, 250.0])
    penalty = rng.choice([1.0, 8.0, 30.0])
    stations = [(0.0, rng.uniform(2.5, 5))]
    stations += [(rng.uniform(0, total), rng.uniform(2.5, 5)) for _ in range(rng.randint(1, 7))]
    options = [
        cost + penalty * size
        for size in range(len(stations) + 1)
        for subset in itertools.combinations(stations, size)
        if (cost := lp_cost(list(subset), total, start)) is not None
    ]
    if not options:
        with pytest.raises(InfeasibleRouteError):
            run(stations, total, start, penalty)
    else:
        purchases = run(stations, total, start, penalty)
        assert spend(purchases) + penalty * len(purchases) == pytest.approx(min(options), abs=1e-4)


def test_handles_a_dense_coast_to_coast_corridor_quickly():
    rng = np.random.default_rng(1)
    miles = rng.uniform(0, 2800, 1500)
    stations = [(0.0, 3.5)] + [(float(m), float(rng.uniform(2.7, 4.5))) for m in miles]
    assert run(stations, total=2800, penalty=3.0)


def test_equal_offers_are_resolved_the_same_way_whatever_the_input_order():
    """Two stations at the same mile and price: the lower key must always win."""
    offers = [Candidate(key=k, mile=0.0, price=3.0) for k in (7, 3, 9, 5)]
    forward = optimise(offers, total_miles=300, range_miles=RANGE, mpg=MPG)
    backward = optimise(offers[::-1], total_miles=300, range_miles=RANGE, mpg=MPG)
    assert [p.key for p in forward] == [p.key for p in backward] == [3]


# --- scale -------------------------------------------------------------------


def test_handles_a_dense_corridor_quickly():
    """1,500 candidates on a coast-to-coast route; real corridors hold 50-330.

    The prefilter in the planner is what keeps inputs this small: the optimiser is
    roughly O(n * w), so feeding it all 6,000+ stations would take many seconds.
    """
    import time

    rng = random.Random(7)
    total = 2800.0
    stations = [(0.0, 3.5)] + [(rng.uniform(0, total), rng.uniform(2.7, 4.5)) for _ in range(1500)]
    started = time.perf_counter()
    purchases = run(stations, total, 0.0, 5.0)
    assert time.perf_counter() - started < 5.0, "optimiser has become too slow"
    assert sum(p.gallons for p in purchases) == pytest.approx(total / MPG)
