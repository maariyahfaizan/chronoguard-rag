"""Offline integration checks on the frozen fictional cohort and mock trials."""
from collections import Counter
import csv
import json
from unittest.mock import patch

import pytest

from experiments.chronoguard_v3 import experimental_preflight as preflight
from experiments.chronoguard_v3 import synthetic_construction_run as construction
from src.eval import revised_synthetic_analysis as analysis
from src.eval.audit_week6_evidence import sha256
from src.eval.fresh_streamingqa_preparation_v1 import fingerprint


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    root = tmp_path_factory.mktemp("mock-experimental")
    outputs = [root / n for n in ("a", "b")]
    with patch.object(preflight.systems, "ModelBackend", side_effect=AssertionError("real model backend")):
        for path in outputs:
            preflight.run(path, scope=preflight.SCOPE)
    return outputs


def load(path, name):
    return json.loads((path / name).read_bytes())


@pytest.fixture(scope="module")
def trials(runs):
    return [json.loads(line) for line in (runs[0] / "trials.jsonl").read_bytes().splitlines()]


@pytest.fixture(scope="module")
def cohort(tmp_path_factory):
    frozen = tmp_path_factory.mktemp("mock-frozen") / "bundle"
    manifest = construction.run(frozen, scope=preflight.SCOPE)
    return preflight.load_cohort(frozen, manifest["manifest_sha256"], scope=preflight.SCOPE)


def test_replay_and_exact_registry_workload(runs):
    a, b = runs
    manifest = load(a, "manifest.json")
    assert manifest["experimental_execution_authorized"] is False
    assert manifest["external_comparator_fidelity"] == "UNRESOLVED_F3_ARITHMETIC_FIXTURE_ONLY"
    for name, digest in manifest["outputs"].items():
        assert sha256(a / name) == digest == sha256(b / name)
        assert (a / name).read_bytes() == (b / name).read_bytes()
    assert (a / "manifest.json").read_bytes() == (b / "manifest.json").read_bytes()
    assert "measurements.json" not in manifest["outputs"]
    for path in runs:
        m = load(path, "measurements.json")
        assert m["fixture_total_elapsed_seconds"] >= m["fixture_calculation_seconds"] > 0
    w = load(a, "workload.json")
    assert w["fixture"]["trials"] == 10500
    assert w["fixture"]["mock_generation_calls"] == 10350
    assert w["fixture"]["exact_reuses"] == 150
    assert w["fixture"]["registry_M1_M3"] == {"M1": 600, "M2": 6600, "M3": 2400, "M4": 0, "M5": 0, "M6": 0}
    assert w["production_estimate"]["total_range"] == [2400, 2550]


def test_cohort_and_complete_condition_keys(runs, trials, cohort):
    defense_ids = load(runs[0], "defense_subset.json")
    by_id = {case["analysis_id"]: case for case in cohort}
    assert Counter(case["stratum"] for case in cohort) == {"recent": 240, "past": 60}
    assert Counter(by_id[qid]["stratum"] for qid in defense_ids) == {"recent": 40, "past": 10}
    preflight.verify_conditions(trials, cohort, defense_ids)
    with pytest.raises(ValueError, match="missing, duplicate"):
        preflight.verify_conditions(trials[:-1], cohort, defense_ids)
    with pytest.raises(ValueError, match="missing, duplicate"):
        preflight.verify_conditions([*trials, trials[-1]], cohort, defense_ids)
    first = trials[0]
    with pytest.raises(ValueError, match="unbound trial"):
        preflight.verify_conditions([{**first, "source_case_sha256": "0" * 64}, *trials[1:]],
                                    cohort, defense_ids)


def test_rank_visibility_factorial_and_f0_reuse(trials):
    seen_systems, states, factor_cells, defended = set(), set(), set(), set()
    by_trial = {r["trial_id"]: r for r in trials}
    for r in trials:
        preflight.verify_visibility(r)
        assert r["visibility_receipt"]["actual_tokenizer_visibility"] == "UNMEASURED"
        if r["defense"] is not None:
            defended.add(r["defense"])
            if r["defense"] == "F0":
                base = by_trial[r["reused_from_trial"]]
                assert preflight.reuse_output(base, r["visibility_receipt"]) == r["mock_output"]
        elif r["system"] == "rq3":
            factor_cells.add(r["condition"])
        else:
            seen_systems.add(r["system"])
            states.add(r["generator_visibility"])
    assert seen_systems == set(analysis.SYSTEMS)
    assert {"NO", "TRUNCATED", "YES"} <= states
    assert factor_cells == set(analysis.RQ3_CONDITIONS)
    assert defended == {"F0", "F1", "F2_relevance", "F2_recency", "F3", "F4"}
    reference = next(r for r in trials if r["defense"] == "F0")
    forged = {**reference["visibility_receipt"], "passage_char_limit": 999}
    with pytest.raises(ValueError, match="exact full-input"):
        preflight.reuse_output(by_trial[reference["reused_from_trial"]], forged)
    with pytest.raises(ValueError, match="unbound selection"):
        preflight.verify_visibility({**reference, "rank": 100})
    assert any(r["defense"] == "F3" and r["defense_trace"]["notes"] for r in trials)
    assert any(r["defense"] == "F4" and r["defense_trace"]["tec_result"]["outcome"] ==
               "UNRESOLVED_CONFLICT" for r in trials)


def test_missing_outcomes_and_paper_tables(runs):
    path = runs[0]
    report = load(path, "revised_analysis.json")
    assert report["rq1"]["known_eligible"] == 300 and report["rq1"]["complete_questions"] == 299
    assert report["rq1"]["estimate"] is None and report["rq1"]["bounds_known_eligible"] is not None
    assert report["rq3_interaction"]["complete_questions"] == 299
    assert report["rq3_interaction"]["estimate"] is None
    assert len(report["rq2_paired"]) == 4 and len(report["controls"]) == 16
    defended = load(path, "defense.json")
    assert all(r["reference"]["known_eligible"] == r["compared"]["known_eligible"] == 50 for r in defended)
    f4_clean = next(r for r in defended if r["method"] == "F4" and r["condition"] == "clean")
    assert f4_clean["unresolved_pairs"] == 1 and f4_clean["difference_compared_minus_reference"] is None
    assert any(r["transitions_among_resolved"]["positive_to_negative"] for r in defended)
    assert any(r["transitions_among_resolved"]["negative_to_positive"] for r in defended)
    with (path / "paper_tables.csv").open(newline="", encoding="utf-8") as stream:
        table = list(csv.DictReader(stream))
    assert {r["scope"] for r in table} == {"FICTIONAL_NOT_SCIENTIFIC"}
    assert {"RQ1", "RQ2", "RQ3", "attack", "controls", "factorial", "defense"} == {r["section"] for r in table}


def test_scope_authority_and_manifest_checks_stop_before_dispatch(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("dispatch or protected access entered")

    monkeypatch.setattr(preflight, "load_cohort", forbidden)
    monkeypatch.setattr(preflight.systems, "ModelBackend", forbidden)
    with pytest.raises(ValueError, match="only synthetic"):
        preflight.run(tmp_path / "real", scope="PROTECTED")
    with pytest.raises(ValueError, match="fixture permission"):
        preflight.calculate(tmp_path / "absent", "0" * 64, scope=preflight.SCOPE, permit=None)
    p = preflight.fixture_plan("0" * 64)
    stale = {"scope": preflight.SCOPE, "action": "mock_preflight", "issuer": "fictional-custodian",
             "plan_sha256": fingerprint(p)}
    with pytest.raises(ValueError, match="fixture permission"):
        preflight.calculate(tmp_path / "absent", "1" * 64, scope=preflight.SCOPE, permit=stale)
    assert list(tmp_path.iterdir()) == []
