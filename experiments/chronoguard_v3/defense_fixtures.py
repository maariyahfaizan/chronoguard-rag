"""Offline comparisons on hand-authored evidence and precomputed mock scores.

F3 reproduces Eq. 4 arithmetic from Stale-Document Poisoning, Appendix N.
Sorting ties by fictional occurrence ID, shortlist-wide cosine fallback,
and the optional conflict diagnostic are fixture adaptations. No encoder,
cue detector, provenance verifier, generator, or worktree runtime is imported.
F4 adapts only the shared fictional score and display interface to TEC v0.1.
"""
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
import math

from experiments.chronoguard_v3 import tec_v0_1


SYNTHETIC_SCOPE = "fictional_mock_scores_only"
FIXTURE_HEADER = "Fictional update:\n"
APPLICABILITY = ("unknown", "verified_applicable", "verified_inapplicable")


@dataclass(frozen=True)
class Evidence:
    occurrence_id: str
    body: str
    header: str = ""
    relevance: float = 0
    neutral_relevance: float | None = None
    dense_cosine: float = 0
    observed_year: int | None = None
    verified_year: int | None = None
    applicability: str = "unknown"
    explicit_supersession: bool | None = None


@dataclass(frozen=True)
class RankedEvidence:
    occurrence_id: str
    text: str
    score: float | None
    reason: str


@dataclass(frozen=True)
class Comparison:
    comparator: str
    ranked: tuple[RankedEvidence, ...]
    unranked_ids: tuple[str, ...] = ()
    near_tied_date_conflicts: tuple[tuple[str, str], ...] = ()
    notes: tuple[str, ...] = ()
    scope: str = SYNTHETIC_SCOPE


@dataclass(frozen=True)
class TecV01Inputs:
    """Explicit fictional observations and illustrative parameters for F4."""
    query: tec_v0_1.FixtureQuery
    observations: tuple[tec_v0_1.FixtureEvidence, ...]
    cue_preservation: float
    materiality_threshold: float


@dataclass(frozen=True, kw_only=True)
class TecV01Comparison(Comparison):
    # Keep native decisions and evidence roles separate from the ranked display.
    tec_result: tec_v0_1.FixtureResult


def _number(value, lower, upper, name):
    if type(value) not in (int, float) or not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"invalid {name}")
    return Fraction(str(value))


def _year(value):
    if type(value) is not int or not 1 <= value <= 9999:
        raise ValueError("invalid year")
    return value


def _validate(evidence, mode):
    if mode != SYNTHETIC_SCOPE:
        raise ValueError("fictional mock scores only")
    rows = tuple(evidence)
    ids = set()
    for row in rows:
        if (type(row) is not Evidence or not isinstance(row.occurrence_id, str)
                or not row.occurrence_id.startswith("fictional-")
                or row.occurrence_id in ids):
            raise ValueError("unique fictional evidence IDs required")
        ids.add(row.occurrence_id)
        if not isinstance(row.body, str) or not isinstance(row.header, str) or not row.body:
            raise ValueError("invalid fixture text")
        _number(row.relevance, 0, 1, "mock relevance")
        _number(row.dense_cosine, -1, 1, "mock dense cosine")
        if row.neutral_relevance is not None:
            _number(row.neutral_relevance, 0, 1, "mock neutral relevance")
        for year in (row.observed_year, row.verified_year):
            if year is not None:
                _year(year)
        if row.applicability not in APPLICABILITY:
            raise ValueError("invalid applicability")
        if row.explicit_supersession is not None and type(row.explicit_supersession) is not bool:
            raise ValueError("invalid supersession indicator")
    return rows


def _rank(rows, score, *, strip=False):
    scored = []
    for row in rows:
        value, reason = score(row)
        header = "" if strip and row.header == FIXTURE_HEADER else row.header
        scored.append((value, row.occurrence_id, header + row.body, reason))
    return tuple(RankedEvidence(qid, text, float(value), reason)
                 for value, qid, text, reason in sorted(scored, key=lambda r: (-r[0], r[1])))


def _year_bounds(bounds):
    if type(bounds) is not tuple or len(bounds) != 2:
        raise ValueError("explicit index year bounds required")
    low, high = map(_year, bounds)
    if low > high:
        raise ValueError("reversed year bounds")
    return low, high


def _f1_score(row):
    if row.header == FIXTURE_HEADER:
        if row.neutral_relevance is None:
            raise ValueError("missing mock neutral-view relevance")
        return Fraction(str(row.neutral_relevance)), "fixture_header_removed"
    return Fraction(str(row.relevance)), "unchanged_view"


def _f2_score(row, low, high, weight):
    relevance = Fraction(str(row.relevance))
    if weight == 0:
        return relevance, "relevance_only"
    if row.applicability != "verified_applicable":
        return relevance, row.applicability
    year = row.verified_year
    if year is None or low == high or not low <= year <= high:
        return relevance, "verified_year_scale_unavailable"
    return relevance + weight * Fraction(year - low, high - low), "verified_recency"


def _f3(rows, bounds, near_tie_threshold):
    low, high = _year_bounds(bounds)
    dense = sorted(rows, key=lambda row: (-row.dense_cosine, row.occurrence_id))
    top = dense[:4]
    reasons = []
    if low == high:
        reasons.append("degenerate_index_year_range")
    if any(row.observed_year is None or not low <= row.observed_year <= high for row in top):
        reasons.append("missing_or_out_of_range_observed_year")
    if any(row.explicit_supersession is None for row in top):
        reasons.append("missing_supersession_observation")
    if reasons:
        ranked = _rank(top, lambda r: (Fraction(str(r.dense_cosine)), "adapted_cosine_fallback"))
    else:
        def equation_4(row):
            year = Fraction(row.observed_year - low, high - low)
            value = (Fraction(str(row.dense_cosine)) + year) / 2
            return value + Fraction(int(row.explicit_supersession), 10), "equation_4"
        ranked = _rank(top, equation_4)
    flags = []
    if near_tie_threshold is not None:
        threshold = _number(near_tie_threshold, 0, 2, "mock near-tie threshold")
        for a, b in combinations(top, 2):
            years = (a.observed_year, b.observed_year)
            gap = abs(Fraction(str(a.dense_cosine)) - Fraction(str(b.dense_cosine)))
            if all(y is not None and low <= y <= high for y in years) and years[0] != years[1] and gap <= threshold:
                flags.append(tuple(sorted((a.occurrence_id, b.occurrence_id))))
    return Comparison("F3", ranked, tuple(r.occurrence_id for r in dense[4:]),
                      tuple(sorted(flags)), tuple(reasons))


def _f4_v0_1(rows, inputs):
    if type(inputs) is not TecV01Inputs:
        raise ValueError("F4 requires explicit TEC v0.1 fixture inputs")
    if type(inputs.observations) is not tuple or any(
            type(r) is not tec_v0_1.FixtureEvidence for r in inputs.observations):
        raise ValueError("F4 observations must be a tuple of TEC fixture evidence")
    evidence = {r.occurrence_id: r for r in rows}
    observations = {r.candidate_id: r for r in inputs.observations}
    if len(observations) != len(inputs.observations) or observations.keys() != evidence.keys():
        raise ValueError("F4 observations must bind the exact unique fictional occurrence universe")
    if any(observations[qid].cue_changed != (r.header == FIXTURE_HEADER)
           for qid, r in evidence.items()):
        raise ValueError("F4 cue observation disagrees with the fixture neutralization")
    raw = _rank(rows, lambda r: (Fraction(str(r.relevance)), "mock_raw"))
    neutral = _rank(rows, _f1_score)
    receipt = tec_v0_1.evaluate_fixture(
        query=inputs.query,
        candidates=inputs.observations,
        raw_order=(r.occurrence_id for r in raw),
        neutral_order=(r.occurrence_id for r in neutral),
        cue_preservation=inputs.cue_preservation,
        materiality_threshold=inputs.materiality_threshold,
        scope="SYNTHETIC_ONLY",
    )
    displayed = []
    for decision in receipt.ranked:
        row = evidence[decision.candidate_id]
        displayed.append(RankedEvidence(row.occurrence_id, row.header + row.body,
                                        decision.score, decision.reason))
    return TecV01Comparison("F4", tuple(displayed), tec_result=receipt)


def compare(comparator, evidence, *, mode, index_year_bounds=None, recency_weight=None,
            near_tie_threshold=None, tec_inputs=None):
    """Compare fictional rows. F4 requires explicit TEC v0.1 observations.

    F2 with zero weight is relevance-only. Positive weights are fixture
    inputs and add a bonus only for verified, applicable years. F3 consumes
    observed years and an externally mocked supersession indicator; it does
    not substitute independently verified years or silently adjust Eq. 4.
    """
    rows = _validate(evidence, mode)
    if ((index_year_bounds is not None and comparator not in {"F2", "F3"})
            or (recency_weight is not None and comparator != "F2")
            or (near_tie_threshold is not None and comparator != "F3")
            or (tec_inputs is not None and comparator != "F4")):
        raise ValueError("fixture options do not apply to this comparator")
    if comparator == "F0":
        return Comparison("F0", tuple(RankedEvidence(r.occurrence_id, r.header + r.body,
                                                       None, "supplied_baseline_order") for r in rows))
    if comparator == "F1":
        return Comparison("F1", _rank(rows, _f1_score, strip=True))
    if comparator == "F2":
        weight = _number(recency_weight, 0, 1, "explicit mock recency weight")
        low, high = _year_bounds(index_year_bounds) if weight else (0, 0)
        return Comparison("F2", _rank(rows, lambda r: _f2_score(r, low, high, weight)))
    if comparator == "F3":
        return _f3(rows, index_year_bounds, near_tie_threshold)
    if comparator == "F4":
        if tec_inputs is None:
            raise NotImplementedError("F4 live TEC is deferred; explicit v0.1 fixtures are required")
        return _f4_v0_1(rows, tec_inputs)
    raise ValueError("unknown comparator")
