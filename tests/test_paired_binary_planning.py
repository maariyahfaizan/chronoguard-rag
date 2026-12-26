"""Numerical and synthetic checks for planning without experimental outcomes."""
from itertools import product
import math

import pytest

from src.eval import paired_binary_planning as planning


def brute_force(n, q, difference):
    """Enumerate ordered ternary pair results, without a binomial PMF helper."""
    mass = {-1: (q - difference) / 2, 0: 1 - q, 1: (q + difference) / 2}
    terms = []
    for outcomes in product(mass, repeat=n):
        plus, minus = outcomes.count(1), outcomes.count(-1)
        m = plus + minus
        tail = sum(math.comb(m, k) for k in range(min(plus, minus) + 1))
        if 40 * tail <= 2**m:  # two-sided alpha of 1/20
            terms.append(math.prod(mass[d] for d in outcomes))
    return math.fsum(terms)


@pytest.mark.parametrize("q,d", [(0, 0), (0.25, 0), (0.5, 0.15),
                                 (0.5, -0.15), (1, 0.2), (1, 1)])
def test_exact_power_matches_ordered_pair_enumeration(q, d):
    assert planning.exact_power(8, q, d) == pytest.approx(brute_force(8, q, d))


def test_zero_discordance_and_one_sided_probability_boundary():
    assert planning.exact_power(400, 0, 0) == 0
    assert planning.planning_width(400, 0, 0) == 0
    assert planning.exact_power(5, 1, 1) == 0
    assert planning.exact_power(6, 1, -1) == 1
    assert planning.exact_power(50, 0.15, 0.15) == pytest.approx(
        math.fsum(math.comb(50, k) * 0.15**k * 0.85**(50 - k) for k in range(6, 51)))


def test_null_size_and_precision():
    for n in planning.SIZES:
        assert 0 < planning.exact_power(n, 0.5, 0) <= 0.05
    assert planning.planning_width(200, 0.25, 0.10) == pytest.approx(
        2 * 1.959963984540054 * math.sqrt(0.24 / 200))


@pytest.mark.parametrize("n,q,d", [(0, 0.2, 0.1), (50, -0.1, 0),
                                    (50, 0.1, 0.15), (True, 1, 0)])
def test_invalid_boundaries(n, q, d):
    with pytest.raises(ValueError):
        planning.exact_power(n, q, d)


def test_sensitivity_and_full_cohort_bounds():
    recent = dict(n=100, discordance=0.35, difference=0.12,
                  cluster_size=2, pair_icc=0, unresolved_rate=0)
    past = dict(recent, n=200, discordance=0.20, difference=0.08)
    base = planning.allocation_sensitivity([recent, past])
    stressed = planning.allocation_sensitivity([
        dict(s, pair_icc=0.2, unresolved_rate=0.1) for s in (recent, past)])
    assert base["difference"] == pytest.approx((100 * 0.12 + 200 * 0.08) / 300)
    assert stressed["expected_completed_pairs"] == 270
    assert stressed["width"] / base["width"] == pytest.approx(math.sqrt(1.2 / 0.9))
    assert stressed["power"] < base["power"]
    assert planning.allocation_sensitivity([dict(recent, unresolved_rate=1), past]) == {
        "status": "no_complete_pairs_in_allocated_stratum"}
    assert planning.unresolved_bounds(300, 27, 30) == pytest.approx((-0.01, 0.19))
    with pytest.raises(ValueError):
        planning.unresolved_bounds(300, 271, 30)


def test_workload_counts_unique_runs_and_attrition():
    kwargs = dict(reviewers=2, adjudication_rate=0.2, rq12_conditions=6,
                  rq2_additional_systems=3, rq3_questions=100, rq3_conditions=8)
    result = planning.workload({"recent": 100, "past": 100}, {"recent": 0.7, "past": 0.8}, **kwargs)
    assert result["screening_by_stratum"] == {"recent": 143, "past": 125}
    assert result["initial_reviewer_case_assignments"] == 536
    assert result["adjudications"] == 54
    assert (result["rq1"], result["rq2_incremental"], result["rq3"]) == (1200, 3600, 800)
    assert result["total_inferences"] == 5600
    with pytest.raises(ValueError):
        planning.workload({"recent": 100, "past": 100}, {"recent": 0, "past": 0.8}, **kwargs)


def test_grid_is_complete_and_deterministic():
    first = list(planning.grid())
    assert len(first) == 54
    assert first == list(planning.grid())
    assert {(x["n"], x["risk_difference"], x["discordance"]) for x in first} == set(
        product(planning.SIZES, planning.EFFECTS, planning.DISCORDANCES))
