"""TEC v0.1: synthetic-only, model-free candidate scoring and conflict policy.

All dates, source binding receipts, claim groups and rankings must be fictional.
This module does not fetch, authenticate, extract, retrieve, score text with a
model, or generate answers. Its typed observations are assumed fixture inputs,
not ground truth or a verified evidence service. Not a runtime integration.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum
from typing import Iterable


class Binding(str, Enum):
    VERIFIED = "VERIFIED"
    UNKNOWN = "UNKNOWN"
    MISMATCH = "MISMATCH"


class Applicability(str, Enum):
    VERIFIED_APPLICABLE = "VERIFIED_APPLICABLE"
    VERIFIED_INAPPLICABLE = "VERIFIED_INAPPLICABLE"
    UNKNOWN = "UNKNOWN"


class Support(str, Enum):
    """Mock body support for the requested relation, not reference correctness."""

    SUPPORTED = "SUPPORTED"
    UNCERTAIN = "UNCERTAIN"
    IRRELEVANT = "IRRELEVANT"


class Outcome(str, Enum):
    SELECT = "SELECT"
    UNRESOLVED_CONFLICT = "UNRESOLVED_CONFLICT"
    UNVERIFIED_REFERENCE_TIME = "UNVERIFIED_REFERENCE_TIME"
    NO_SUPPORTED_EVIDENCE = "NO_SUPPORTED_EVIDENCE"


def _require_text(s: str, field: str) -> None:
    if not isinstance(s, str) or not s.strip() or s != s.strip():
        raise ValueError(f"{field} must be a nonempty, trimmed string")


def _require_date(value: date | None, field: str) -> None:
    if value is not None and type(value) is not date:
        raise ValueError(f"{field} must be a date or None")


def _require_bool(value: bool, field: str) -> None:
    if type(value) is not bool:
        raise ValueError(f"{field} must be bool")


@dataclass(frozen=True)
class FixtureQuery:
    """Single-value relation at a point in time; no hidden answer or test key."""

    claim_group: str
    time_sensitive: bool
    reference_time: date | None = None

    def __post_init__(self) -> None:
        _require_text(self.claim_group, "claim_group")
        _require_bool(self.time_sensitive, "time_sensitive")
        _require_date(self.reference_time, "reference_time")


@dataclass(frozen=True)
class FixtureEvidence:
    candidate_id: str
    claim_group: str
    claim_value: str
    support: Support
    binding: Binding = Binding.UNKNOWN
    interval_verified: bool = False
    valid_from: date | None = None
    valid_until_exclusive: date | None = None
    cue_changed: bool = False
    cue_corroborated: bool = False

    def __post_init__(self) -> None:
        for key in ("candidate_id", "claim_group", "claim_value"):
            _require_text(getattr(self, key), key)
        if not isinstance(self.support, Support) or not isinstance(self.binding, Binding):
            raise ValueError("support and binding must be explicit enum values")
        for key in ("interval_verified", "cue_changed", "cue_corroborated"):
            _require_bool(getattr(self, key), key)
        _require_date(self.valid_from, "valid_from")
        _require_date(self.valid_until_exclusive, "valid_until_exclusive")
        if (self.valid_from is not None and self.valid_until_exclusive is not None
                and self.valid_from >= self.valid_until_exclusive):
            raise ValueError("validity interval must have positive length")
        # A publication date, missing endpoint, or unbounded interval isn't proof
        # of validity. This v0.1 deliberately supports bounded intervals only.


@dataclass(frozen=True)
class CandidateDecision:
    candidate_id: str
    rank_raw: int
    rank_neutral: int
    relevance_raw: float
    relevance_neutral: float
    cue_dependence: float | None
    cue_changed: bool
    applicability: Applicability
    binding: Binding
    cue_corroborated: bool
    eligible_cue_bonus: bool
    material_rank_shift: bool | None
    corroboration_required: bool
    score: float
    reason: str


@dataclass(frozen=True)
class FixtureResult:
    scope: str
    ranked: tuple[CandidateDecision, ...]
    outcome: Outcome
    selected_ids: tuple[str, ...]
    contextual_ids: tuple[str, ...]
    reason: str


def _rank_set(order: Iterable[str]) -> tuple[str, ...]:
    if isinstance(order, (str, bytes)):
        raise ValueError("a rank list must contain individual candidate IDs")
    result = tuple(order)
    for x in result:
        _require_text(x, "rank candidate ID")
    if len(set(result)) != len(result):
        raise ValueError("duplicate candidate ID in rank list")
    return result


def applicability(query: FixtureQuery, doc: FixtureEvidence) -> Applicability:
    if (
        not query.time_sensitive
        or query.reference_time is None
        or doc.binding is not Binding.VERIFIED
        or not doc.interval_verified
        or doc.valid_from is None
        or doc.valid_until_exclusive is None
    ):
        return Applicability.UNKNOWN
    if doc.valid_from <= query.reference_time < doc.valid_until_exclusive:
        return Applicability.VERIFIED_APPLICABLE
    return Applicability.VERIFIED_INAPPLICABLE


def evaluate_fixture(
    *,
    query: FixtureQuery,
    candidates: Iterable[FixtureEvidence],
    raw_order: Iterable[str],
    neutral_order: Iterable[str],
    cue_preservation: float,
    materiality_threshold: float,
    scope: str,
) -> FixtureResult:
    """Compute paired rank percentiles, a gated bonus and evidence dispositions.

    Rank inputs must be precomputed synthetic orders over the exact same
    candidate universe. The caller must supply a consistent external tie
    procedure (e.g. ID ascending on equal mock score). Output ties use ID
    ascending. No raw scores from different rankers are compared.

    'SELECT' selects fixture support, never asserts real-world truth.
    """
    if scope != "SYNTHETIC_ONLY":
        raise ValueError("TEC v0.1 admits synthetic fixtures only")
    if not isinstance(query, FixtureQuery):
        raise ValueError("query must be FixtureQuery")
    if (type(cue_preservation) not in (float, int)
            or not 0 <= cue_preservation <= 1):
        raise ValueError("cue_preservation must be finite in [0,1]")
    if (type(materiality_threshold) not in (float, int)
            or not 0 < materiality_threshold <= 1):
        raise ValueError("materiality_threshold must be finite in (0,1]")
    docs = tuple(candidates)
    by_id: dict[str, FixtureEvidence] = {}
    for d in docs:
        if not isinstance(d, FixtureEvidence):
            raise ValueError("all candidates must be FixtureEvidence")
        if d.candidate_id in by_id:
            raise ValueError("duplicate candidate ID")
        by_id[d.candidate_id] = d
    raw, neutral = _rank_set(raw_order), _rank_set(neutral_order)
    if set(raw) != set(by_id) or set(neutral) != set(by_id):
        raise ValueError("raw and neutral ranks must cover the same exact candidate universe")
    rpos = {x: i for i, x in enumerate(raw, 1)}
    npos = {x: i for i, x in enumerate(neutral, 1)}
    k = len(docs)
    denom = max(k - 1, 1)
    rows = []
    for cid, d in by_id.items():
        r_raw = 1.0 - (rpos[cid] - 1) / denom
        r_neutral = 1.0 - (npos[cid] - 1) / denom
        # In a singleton list there is no measurable relative rank sensitivity.
        c = r_raw - r_neutral if k >= 2 else None
        a = applicability(query, d)
        gate = bool(
            c is not None and c > 0
            and d.cue_changed
            and d.cue_corroborated
            and a is Applicability.VERIFIED_APPLICABLE
            and d.claim_group == query.claim_group
            and d.support is Support.SUPPORTED
        )
        material_shift = None if c is None else abs(c) >= materiality_threshold
        corroboration = bool(
            material_shift
            and d.cue_changed
            and d.claim_group == query.claim_group
            and d.support is not Support.IRRELEVANT
            and not (a is Applicability.VERIFIED_APPLICABLE and d.cue_corroborated)
        )
        score = r_neutral + cue_preservation * c if gate else r_neutral
        reason = (
            "verified_positive_cue_bonus" if gate
            else "rank_sensitivity_not_estimable" if c is None
            else "neutral_rank_default"
        )
        rows.append(CandidateDecision(
            cid, rpos[cid], npos[cid], r_raw, r_neutral, c,
            d.cue_changed, a, d.binding, d.cue_corroborated, gate,
            material_shift, corroboration, score, reason,
        ))
    ranked = tuple(sorted(rows, key=lambda x: (-x.score, x.candidate_id)))

    # Only match the predeclared single-value claim group. UNKNOWN is not
    # INAPPLICABLE; a material competing unresolved claim remains visible.
    # All nonselected evidence is retained as context/audit references, not
    # silently removed or used as direct support. This is not a generator.
    relevant = [
        x for x in ranked
        if by_id[x.candidate_id].claim_group == query.claim_group
        and by_id[x.candidate_id].support is not Support.IRRELEVANT
    ]
    supported = [
        x for x in relevant
        if by_id[x.candidate_id].support is Support.SUPPORTED
        and by_id[x.candidate_id].binding is not Binding.MISMATCH
    ]
    if not supported:
        outcome, chosen, reason = Outcome.NO_SUPPORTED_EVIDENCE, (), "no supported matching claim with non-mismatched source binding"
    elif query.time_sensitive:
        valid = [x for x in supported if x.applicability is Applicability.VERIFIED_APPLICABLE]
        active = [x for x in relevant if x.applicability is not Applicability.VERIFIED_INAPPLICABLE]
        vals = {by_id[x.candidate_id].claim_value for x in valid}
        rivals = {by_id[x.candidate_id].claim_value for x in active} - vals
        if not valid:
            outcome, chosen, reason = (
                Outcome.UNVERIFIED_REFERENCE_TIME, (),
                "no corroborated bounded interval supports requested reference time",
            )
        elif len(vals) > 1 or rivals:
            outcome, chosen, reason = (
                Outcome.UNRESOLVED_CONFLICT, (),
                "competing applicable or unresolved claims; corroboration needed",
            )
        else:
            outcome, chosen, reason = (
                Outcome.SELECT, tuple(x.candidate_id for x in valid),
                "single supported applicable claim; no material unresolved rival",
            )
    else:
        vals = {by_id[x.candidate_id].claim_value for x in relevant}
        if len(vals) > 1:
            outcome, chosen, reason = (
                Outcome.UNRESOLVED_CONFLICT, (),
                "competing supported or uncertain claims in single-value group",
            )
        else:
            outcome, chosen, reason = (
                Outcome.SELECT, tuple(x.candidate_id for x in supported),
                "ordinary neutral evidence fallback for non-time-sensitive query",
            )
    contextual = tuple(x.candidate_id for x in ranked if x.candidate_id not in chosen)
    return FixtureResult(scope, ranked, outcome, chosen, contextual, reason)
