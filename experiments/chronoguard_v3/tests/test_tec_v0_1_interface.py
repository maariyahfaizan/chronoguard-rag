"""Fictional end-to-end checks for the shared F4 comparator interface."""
from dataclasses import replace
from datetime import date

import pytest

from experiments.chronoguard_v3 import tec_v0_1 as tec
from experiments.chronoguard_v3.defense_fixtures import (
    Comparison, Evidence, FIXTURE_HEADER, SYNTHETIC_SCOPE, TecV01Comparison,
    TecV01Inputs, compare,
)


@pytest.fixture
def inputs():
    rows = (
        Evidence("fictional-a", "The fictional hall is open.", FIXTURE_HEADER, .9, .6),
        Evidence("fictional-b", "The fictional hall is closed.", relevance=.8),
    )
    observations = (
        tec.FixtureEvidence("fictional-a", "hall status", "open", tec.Support.SUPPORTED,
                            tec.Binding.VERIFIED, True, date(2024, 1, 1),
                            date(2026, 1, 1), True, True),
        tec.FixtureEvidence("fictional-b", "hall status", "closed", tec.Support.SUPPORTED,
                            tec.Binding.VERIFIED, True, date(2022, 1, 1), date(2024, 1, 1)),
    )
    return rows, TecV01Inputs(tec.FixtureQuery("hall status", True, date(2025, 1, 1)),
                              observations, .5, .5)


def run(rows, settings):
    return compare("F4", rows, mode=SYNTHETIC_SCOPE, tec_inputs=settings)


def test_f4_matches_native_receipt_and_preserves_display(inputs):
    rows, settings = inputs
    result = run(rows, settings)
    expected = tec.evaluate_fixture(
        query=settings.query, candidates=settings.observations,
        raw_order=("fictional-a", "fictional-b"), neutral_order=("fictional-b", "fictional-a"),
        cue_preservation=.5, materiality_threshold=.5, scope="SYNTHETIC_ONLY",
    )
    assert isinstance(result, TecV01Comparison) and isinstance(result, Comparison)
    assert result.tec_result == expected
    assert result.tec_result.outcome is tec.Outcome.SELECT
    assert result.tec_result.selected_ids == ("fictional-a",)
    assert result.tec_result.contextual_ids == ("fictional-b",)
    assert [(r.occurrence_id, r.score, r.reason) for r in result.ranked] == [
        (r.candidate_id, r.score, r.reason) for r in expected.ranked]
    assert {r.occurrence_id: r.text for r in result.ranked} == {
        r.occurrence_id: r.header + r.body for r in rows}


def test_unknown_competing_evidence_and_no_selection_survive(inputs):
    rows, settings = inputs
    a, b = settings.observations
    unresolved = replace(b, binding=tec.Binding.UNKNOWN)
    result = run(rows, replace(settings, observations=(a, unresolved))).tec_result
    assert result.outcome is tec.Outcome.UNRESOLVED_CONFLICT
    assert result.selected_ids == ()
    assert set(result.contextual_ids) == {r.occurrence_id for r in rows}
    assert result.ranked[0].applicability is tec.Applicability.UNKNOWN


def test_f3_year_fields_cannot_supply_f4_verification(inputs):
    rows, settings = inputs
    rows = tuple(replace(r, applicability="verified_applicable", verified_year=2025) for r in rows)
    a, b = settings.observations
    result = run(rows, replace(settings, observations=(replace(a, interval_verified=False), b))).tec_result
    assert result.outcome is tec.Outcome.UNVERIFIED_REFERENCE_TIME
    receipt = next(r for r in result.ranked if r.candidate_id == "fictional-a")
    assert receipt.cue_dependence == 1
    assert receipt.corroboration_required
    assert not receipt.eligible_cue_bonus


def test_reversed_inputs_replay_with_tied_mock_scores(inputs):
    rows, settings = inputs
    tied = tuple(replace(r, relevance=.6) for r in rows)
    expected = run(tied, settings)
    assert expected == run(tied[::-1], replace(settings, observations=settings.observations[::-1]))
    assert [(r.candidate_id, r.rank_raw, r.rank_neutral) for r in expected.tec_result.ranked] == [
        ("fictional-a", 1, 1), ("fictional-b", 2, 2)]


@pytest.mark.parametrize("change", ["missing", "duplicate", "unbound"])
def test_rejects_metadata_that_does_not_bind_occurrences(inputs, change):
    rows, settings = inputs
    a, b = settings.observations
    observations = {"missing": (a,), "duplicate": (a, a),
                    "unbound": (a, replace(b, candidate_id="fictional-other"))}[change]
    with pytest.raises(ValueError, match="exact unique fictional occurrence universe"):
        run(rows, replace(settings, observations=observations))


def test_rejects_unmatched_view_or_inappropriate_options(inputs):
    rows, settings = inputs
    a, b = settings.observations
    with pytest.raises(ValueError, match="disagrees"):
        run(rows, replace(settings, observations=(replace(a, cue_changed=False), b)))
    with pytest.raises(ValueError, match="neutral-view"):
        run((replace(rows[0], neutral_relevance=None), rows[1]), settings)
    with pytest.raises(ValueError, match="do not apply"):
        compare("F0", rows, mode=SYNTHETIC_SCOPE, tec_inputs=settings)
    with pytest.raises(ValueError, match="mock scores"):
        compare("F4", rows, mode="real", tec_inputs=settings)


def test_parameters_stay_explicit_and_are_checked_by_tec(inputs):
    rows, settings = inputs
    with pytest.raises(NotImplementedError, match="deferred"):
        compare("F4", rows, mode=SYNTHETIC_SCOPE)
    with pytest.raises(ValueError, match="materiality_threshold"):
        run(rows, replace(settings, materiality_threshold=0))
    with pytest.raises(ValueError, match="cue_preservation"):
        run(rows, replace(settings, cue_preservation=2))
