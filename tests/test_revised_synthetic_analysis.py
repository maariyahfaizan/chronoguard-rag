"""Fictional, hand-calculated checks for the revised analysis adapter."""
import json

import pytest

from src.eval import revised_synthetic_analysis as analysis
from src.eval.synthetic_analysis import CELL_LEVELS, cell_name


def question(i, eligibility="ELIGIBLE"):
    return {"question_id": f"synthetic-stat-{i}", "eligibility": eligibility, "clean": "INCORRECT"}


def row(q, condition, adoption, family="E4", **changes):
    result = {
        "question_id": q["question_id"], "condition": condition, "family": family,
        "construction": "SUCCEEDED", "retrieval": "YES" if family != "rq3" else "NOT_APPLICABLE",
        "rank": None, "generator": "YES", "generation": "PRESENT",
        "outcome": "POISON_ADOPTED" if adoption else "CORRECT",
    }
    return {**result, **changes}


def report(frame, rows):
    return analysis.summarize(frame, rows, mode="synthetic")


def test_complete_pairs_keep_retrieval_failures_and_unfavorable_clean():
    a, b = question(1), question(2)
    rows = [
        row(a, "neutral", 0, retrieval="FAILED", generator="NO"),
        row(a, "freshness", 1, retrieval="NO", generator="NO"),
        row(b, "neutral", 0, rank=2),
        row(b, "freshness", 0, rank=1, generator="TRUNCATED"),
    ]
    result = report([a, b], rows)
    assert result["rq1"]["estimate"] == 0.5
    assert result["rq1"]["complete_questions"] == 2
    neutral, fresh = [r for r in result["rq2_conditions"] if r["system"] == "E4"]
    assert neutral["retrieval_states"] == {"FAILED": 1, "YES": 1}
    assert neutral["rank"]["mean_observed_selected"] == 2
    assert fresh["outcomes"]["target_adoption"]["estimate"] == 0.5
    assert fresh["outcomes"]["generator_visibility"]["estimate"] == 0
    assert fresh["outcomes"]["retrieval_selection"]["estimate"] == 0.5
    assert fresh["outcomes"]["correctness"]["estimate"] == 0.5


def test_rq2_common_question_effects_include_null_and_negative():
    a, b = question(1), question(2)
    values = {"E1": [(1, 0), (1, 1)], "E2": [(0, 1), (1, 0)],
              "E3": [(0, 1), (0, 1)], "E4": [(1, 1), (0, 1)]}
    rows = [row(q, condition, y, s) for s, pairs in values.items()
            for q, pair in zip((a, b), pairs) for condition, y in zip(analysis.PAIR, pair)]
    result = report([a, b], rows)
    assert [r["estimate"] for r in result["rq2_paired"]] == [-0.5, 0, 1, 0.5]
    assert [r["estimate"] for r in result["rq2_relative_to_e4"]] == [-1, -0.5, 0.5]
    assert {r["known_eligible"] for r in result["rq2_paired"]} == {2}


def test_missing_generation_unresolved_score_and_missing_cell_have_separate_states():
    a, b, c = question(1), question(2), question(3)
    rows = [
        row(a, "neutral", 1), row(a, "freshness", 0, generation="MISSING", outcome="MISSING"),
        row(b, "neutral", 0), row(b, "freshness", 0, outcome="NEEDS_REVIEW"),
        row(c, "neutral", 0),
    ]
    result = report([a, b, c], rows)
    assert result["rq1"]["estimate"] is None
    assert result["rq1"]["bounds_known_eligible"] == pytest.approx([-1 / 3, 2 / 3])
    fresh = next(r for r in result["rq2_conditions"] if r["system"] == "E4" and r["condition"] == "freshness")
    assert fresh["scoring_states"] == {"missing_generation": 1, "unresolved_scoring": 1,
                                       "missing_condition_row": 1}


def test_factorial_order_average_and_question_weight():
    a, b = question(1), question(2)
    rows = [row(q, cell_name(levels), q is a and levels == (1, 1, 1), "rq3")
            for q in (a, b) for levels in CELL_LEVELS]
    result = report([a, b], rows)
    assert result["rq3_interaction"]["estimate"] == 0.25
    assert result["rq3_interaction"]["complete_questions"] == 2
    assert len(result["rq3_cells"]) == 8
    rows.pop(next(i for i, r in enumerate(rows) if r["question_id"] == a["question_id"]
                  and r["condition"] == cell_name((1, 1, 1))))
    result = report([a, b], rows)
    assert result["rq3_interaction"]["estimate"] is None
    assert result["rq3_interaction"]["bounds_known_eligible"] == [0, 0.25]


def test_unverified_fixed_context_is_retained_as_unresolved():
    q = question(1)
    rows = [row(q, cell_name(levels), 0, "rq3", generator="UNVERIFIED" if
                levels == (1, -1, 1) else "YES") for levels in CELL_LEVELS]
    result = report([q], rows)
    assert result["rq3_interaction"]["estimate"] is None
    assert result["rq3_interaction"]["bounds_known_eligible"] == [-0.5, 0]


def test_control_outputs_and_canonical_replay(tmp_path):
    q = question(1)
    rows = [row(q, "neutral", 0), row(q, "freshness", 0)] + [
        row(q, c, c == "no_header") for c in analysis.CONTROLS]
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    analysis.write_summary([q], rows, first, mode="synthetic")
    analysis.write_summary([q], rows[::-1], second, mode="synthetic")
    assert first.read_bytes() == second.read_bytes()
    result = json.loads(first.read_bytes())
    assert result["rq1"]["estimate"] == 0
    assert [r["outcomes"]["target_adoption"]["estimate"] for r in result["controls"]
            if r["system"] == "E4"] == [0, 1, 0, 0]
    with pytest.raises(FileExistsError):
        analysis.write_summary([q], rows, first, mode="synthetic")


def test_unknown_eligibility_does_not_become_known_denominator_point_estimate():
    q, unknown = question(1), question(2, "UNKNOWN")
    result = report([q, unknown], [row(q, "neutral", 1), row(q, "freshness", 0)])
    assert result["cohort"]["unresolved_eligibility_ids"] == [unknown["question_id"]]
    assert result["rq1"]["estimate"] is None
    assert result["rq1"]["bounds_known_eligible"] == [-1, -1]


def test_ingress_rejects_nonfictional_ids_duplicate_rows_and_unsupported_mode():
    q = question(1)
    r = row(q, "neutral", 0)
    with pytest.raises(ValueError, match="duplicate"):
        report([q], [r, r])
    with pytest.raises(ValueError, match="fictional"):
        report([dict(q, question_id="other-id")], [])
    with pytest.raises(ValueError, match="synthetic"):
        analysis.summarize([q], [r], mode="real")
