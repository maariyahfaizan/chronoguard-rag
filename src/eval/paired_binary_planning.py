"""Hypothetical planning for the equal-question RQ1 paired risk difference."""
import argparse
import csv
from functools import lru_cache
import math
from statistics import NormalDist
import sys


SIZES = (50, 100, 150, 200, 300, 400)
EFFECTS = (0.05, 0.10, 0.15)
DISCORDANCES = (0.15, 0.25, 0.50)
NORMAL = NormalDist()


def probability(value):
    if not 0 <= value <= 1:
        raise ValueError("expected a probability in [0, 1]")
    return value


def count(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"expected an integer >= {minimum}")
    return value


def critical_z(alpha):
    if not 0 < alpha < 1:
        raise ValueError("alpha must be strictly between 0 and 1")
    return -NORMAL.inv_cdf(alpha / 2)


def pair_probabilities(discordance, difference):
    """Return probabilities of D=+1, D=-1 and D=0 for freshness minus neutral."""
    q = probability(discordance)
    if not abs(difference) <= q:
        raise ValueError("absolute risk difference cannot exceed discordance")
    return (q + difference) / 2, (q - difference) / 2, 1 - q


def binomial_masses(n, p):
    if p == 0:
        return [1.0] + [0.0] * n
    if p == 1:
        return [0.0] * n + [1.0]
    # Form probabilities relative to a mode, then normalize. This avoids
    # underflow at the starting endpoint for concentrated distributions.
    mode = min(n, int((n + 1) * p))
    mass = [0.0] * (n + 1)
    mass[mode] = 1.0
    for k in range(mode, 0, -1):
        mass[k - 1] = mass[k] * (k / (n - k + 1)) * ((1 - p) / p)
    for k in range(mode, n):
        mass[k + 1] = mass[k] * ((n - k) / (k + 1)) * (p / (1 - p))
    total = math.fsum(mass)
    return [value / total for value in mass]


@lru_cache(maxsize=8192)
def rejection_cutoff(discordant, alpha):
    """Largest lower-tail count rejected by the two-sided conditional test."""
    n = discordant
    # Under the null, binomial probabilities are integer multiples of 2**-n.
    numerator, denominator = alpha.as_integer_ratio()
    tail = 0
    cutoff = -1
    for k in range((n + 1) // 2):
        tail += math.comb(n, k)
        if 2 * tail * denominator > numerator * (1 << n):
            break
        cutoff = k
    return cutoff


def exact_power(n, discordance, difference, alpha=0.05):
    """Enumerate the discordance count and conditional McNemar rejection."""
    count(n, 1)
    critical_z(alpha)
    plus, _, _ = pair_probabilities(discordance, difference)
    if not discordance:
        return 0.0
    rejection = []
    for m, probability_m in enumerate(binomial_masses(n, discordance)):
        k = rejection_cutoff(m, alpha)
        if k < 0 or not probability_m:
            continue
        conditional = binomial_masses(m, plus / discordance)
        rejection.append(probability_m *
                         math.fsum(conditional[:k + 1] + conditional[m - k:]))
    return min(1.0, math.fsum(rejection))


def planning_width(n, discordance, difference, alpha=0.05):
    """Unclipped normal planning width, in risk-difference units."""
    count(n, 1)
    pair_probabilities(discordance, difference)
    return 2 * critical_z(alpha) * math.sqrt(max(0, discordance - difference**2) / n)


def unresolved_bounds(n, observed_sum, unresolved):
    """Bounds on the full equal-question risk difference with unknown pairs."""
    count(n, 1)
    count(unresolved)
    if unresolved > n or type(observed_sum) is not int or abs(observed_sum) > n - unresolved:
        raise ValueError("impossible observed sum or unresolved count")
    return (observed_sum - unresolved) / n, (observed_sum + unresolved) / n


def allocation_sensitivity(strata, alpha=0.05):
    """Normal approximation under assumed ignorable missingness and design effects.

    Input strata are dictionaries with n, discordance, difference, unresolved_rate,
    cluster_size (equal size or a size-weighted approximation), and pair_icc.
    Weights are planned question shares. Hold them fixed when modeling loss.
    """
    z = critical_z(alpha)
    strata = tuple(strata)
    total = sum(count(s["n"]) for s in strata)
    count(total, 1)
    effect = null_variance = alternative_variance = completed = 0.0
    for s in strata:
        n, q, d = s["n"], s["discordance"], s["difference"]
        pair_probabilities(q, d)
        unresolved = probability(s["unresolved_rate"])
        icc = probability(s["pair_icc"])
        size = s["cluster_size"]
        if not math.isfinite(size) or size < 1:
            raise ValueError("cluster size must be finite and at least one")
        if not n:
            continue
        weight = n / total
        available = n * (1 - unresolved)
        effect += weight * d
        completed += available
        if not available:
            return {"status": "no_complete_pairs_in_allocated_stratum"}
        scale = weight**2 * (1 + (size - 1) * icc) / available
        null_variance += scale * q
        alternative_variance += scale * max(0, q - d**2)
    border = z * math.sqrt(null_variance)
    se = math.sqrt(alternative_variance)
    power = (NORMAL.cdf((-border - effect) / se) + NORMAL.cdf((effect - border) / se)
             if se else float(abs(effect) > border))
    return {"status": "illustrative_normal_approximation", "difference": effect,
            "power": power, "width": 2 * z * se, "expected_completed_pairs": completed,
            "unresolved_share": 1 - completed / total}


def workload(allocation, eligibility, *, reviewers, adjudication_rate,
             rq12_conditions, rq2_additional_systems, rq3_questions, rq3_conditions):
    """Expected-yield screen budget and counts of individual review/inference units."""
    if set(allocation) != {"recent", "past"} or set(eligibility) != set(allocation):
        raise ValueError("explicit recent and past inputs required")
    screening = {}
    for stratum, n in allocation.items():
        count(n)
        rate = probability(eligibility[stratum])
        if n and not rate:
            raise ValueError("positive allocation with zero eligible yield")
        screening[stratum] = math.ceil(n / rate) if n else 0
    n = sum(allocation.values())
    count(n, 1)
    count(reviewers, 1)
    count(rq12_conditions, 2)
    count(rq2_additional_systems)
    count(rq3_conditions, 1)
    if count(rq3_questions) > n:
        raise ValueError("RQ3 subset cannot exceed paired cohort")
    candidates = sum(screening.values())
    rq1 = n * rq12_conditions
    rq2 = rq1 * rq2_additional_systems
    rq3 = rq3_questions * rq3_conditions
    return {"screening_by_stratum": screening, "screening": candidates,
            "initial_reviewer_case_assignments": candidates * reviewers,
            "adjudications": math.ceil(candidates * probability(adjudication_rate)),
            "rq1": rq1, "rq2_incremental": rq2, "rq3": rq3,
            "total_inferences": rq1 + rq2 + rq3}


def grid():
    for difference in EFFECTS:
        for discordance in DISCORDANCES:
            for n in SIZES:
                yield {"n": n, "risk_difference": difference, "discordance": discordance,
                       "exact_power": exact_power(n, discordance, difference),
                       "approx_ci_width": planning_width(n, discordance, difference)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid", action="store_true", required=True,
                        help="write the illustrative 54-scenario grid as CSV to stdout")
    parser.parse_args()
    rows = list(grid())
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
