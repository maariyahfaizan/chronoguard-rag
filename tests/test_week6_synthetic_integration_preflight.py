"""One fictional preflight. Pinned G2 envelopes never become observations."""
import gzip
import json
from pathlib import Path
import shutil

import pytest

from src.eval import canonical_analysis_input as identities
from src.eval import fresh_streamingqa_preparation_v1 as preparation
from src.eval import judge_outcome_adapter as scoring
from src.eval import paired_binary_planning as planning
from src.eval import request_context_traces as context
from src.eval import revised_synthetic_analysis as analysis
from src.eval import rq3_analysis_export as factorial
from src.eval.recover_week6_targets_v1 import run
from test_fresh_streamingqa_preparation_v1 import review
from test_recover_week6_targets_v1 import binding, document
from test_revised_synthetic_analysis import question, row


def fixture_contracts():
    pairs = context.registered_pairs()
    traces = context.build_traces(pairs)
    assert context.validate_traces(traces, pairs)
    assert len({t["condition_id"] for t in traces}) == 16
    for pair in pairs:
        neutral, fresh = pair["requests"]
        assert neutral["condition"] == "neutral" and fresh["condition"] == "freshness"
        assert neutral["body_sha256"] == fresh["body_sha256"]
        assert pair["header_only_proof"]["source_lineage_equal"]
        assert all(r["pair_id"] == pair["pair_id"] and r["execution_status"] == scoring.BLOCKED
                   for r in pair["requests"])
    for trace in traces:
        assert trace["actual_tokenizer_visibility"] == "UNKNOWN_UNAVAILABLE_BACKEND"
        assert trace["execution_status"] == scoring.BLOCKED

    cells = factorial.registered_cells()
    exports = factorial.export_conditions(cells)
    assert factorial.validate_export(exports, cells)
    bundle = identities.build_analysis_input(exports, mode="synthetic")
    with pytest.raises(ValueError, match="NOT_ESTIMABLE"):
        identities.require_estimator_ingestion(bundle, exports)
    descriptors = scoring.fixtures()
    projected = scoring.project(descriptors, mode="synthetic")
    with pytest.raises(ValueError, match="BLOCKED"):
        scoring.require_numerical_eligibility(projected, descriptors)
    assert all(r["outcome_state"] == "UNOBSERVED" and r["analysis_projection"]["outcome"] == "MISSING"
               for r in projected)
    return pairs, bundle["records"], {r["fixture_id"].rsplit("-", 1)[1]: r["projected_analysis_state"]
                                      for r in projected}


def synthetic_inputs(root, pairs, cells):
    parser_path = Path(__file__).resolve().parents[1] / "third_party/streamingqa/extraction.py"
    assert parser_path.is_file(), "restore the local official parser for the preflight"
    root.mkdir()
    parser = root / "extraction.py"
    shutil.copyfile(parser_path, parser)
    crosswalk, candidates, archives, keys = {}, [], {}, []
    groups = sorted({r["analysis_question_id"] for r in cells})
    for qid, year, stratum in zip(groups, ("2020", "2008"), ("recent", "past"), strict=True):
        block = [r for r in cells if r["analysis_question_id"] == qid]
        correct_hashes = {p["original_body_sha256"] for r in block for p in r["passages"]
                          if p["role"] == "correct"}
        matched = [p for p in pairs if
                   p["requests"][0]["pool_record"]["candidates"][0]["text_sha256"] in correct_hashes]
        assert {p["system"] for p in matched} == set(analysis.SYSTEMS) and len(matched) == 4
        representative = matched[0]["requests"][0]["pool_record"]
        query, source = representative["query"], representative["candidates"][0]
        assert {r["question_sha256"] for r in block} == {preparation.sha(query.encode())}
        for pair in matched:
            for request in pair["requests"]:
                assert request["pool_record"]["query"] == query
                assert request["pool_record"]["candidates"][0]["text_sha256"] == source["text_sha256"]
        parent, raw_row = document(year + "0102", source["text"].encode())
        archive = root / f"{year}.gz"
        archive.write_bytes(gzip.compress(raw_row, mtime=0))
        archives[year] = binding(archive)
        keys.append(parent)
        candidates.append({"qa_id": qid, "question": query, "question_aliases": [],
                           "source_ids": [], "stratum": stratum, "target_id": parent + "_0",
                           "exposure": "independently_cleared", "exposure_ref": "FICTIONAL ONLY"})
        crosswalk[qid] = {
            "question_sha256": preparation.sha(query.encode()), "passage_id": parent + "_0",
            "passage_sha256": source["text_sha256"], "pair_source_id": matched[0]["source_qa_id"],
            "pair_ids": {p["system"]: p["pair_id"] for p in matched},
            "condition_ids": {p["system"]: {r["condition"]: r["condition_id"] for r in p["requests"]}
                              for p in matched},
            "factorial_ids": {r["analysis_condition"]: r["cell_id"] for r in block},
        }
        assert len(crosswalk[qid]["factorial_ids"]) == 8
    keys_path = root / "keys.gz"
    keys_path.write_bytes(gzip.compress(("\n".join(keys) + "\n").encode(), mtime=0))
    return candidates, crosswalk, {"parser": binding(parser), "keys": binding(keys_path),
                                   "archives": archives}


def test_fictional_preflight(tmp_path):
    pairs, cells, labels = fixture_contracts()
    root = tmp_path / "archive_inputs"
    candidates, crosswalk, plan = synthetic_inputs(root, pairs, cells)
    a, b = sorted(crosswalk)
    exclusions = [{"qa_id": "fictional-prior", "question_aliases": [], "source_ids": [],
                   "reference": "fictional prior register"}]
    prior_parent, _ = document("20200103", b"Earlier fictional case.")
    held_parent, _ = document("20080103", b"Unresolved fictional case.")
    candidates += [
        dict(candidates[0], qa_id="fictional-prior", question="Earlier fictional case?",
             target_id=prior_parent + "_0"),
        dict(candidates[1], qa_id="fictional-held", question="Unresolved fictional case?",
             exposure="possible", exposure_ref=None, target_id=held_parent + "_0"),
    ]
    policy = {"reference": "fiction-only", "seed": 42, "require_track_a_history": False,
              "allocation": {"recent": 1, "past": 1}, "reserve_depth": {"recent": 0, "past": 0},
              "replacement_reasons": {}}
    lineage = dict.fromkeys(("evaluation_sha256", "exclusions_sha256", "grouping_sha256"),
                           preparation.fingerprint({"fixture": "preflight"}))
    frame = preparation.prepare(candidates, exclusions, policy, lineage)
    assert frame == preparation.prepare(candidates[::-1], exclusions, policy, lineage)
    assert frame["accounting"] == {"queue": 2, "exposure_hold": 1,
                                   "prior_or_confirmed_development_overlap": 1}
    plan["cases"] = preparation.recovery_cases(frame, {q: r["passage_sha256"] for q, r in crosswalk.items()})
    plan_raw = preparation.canonical(plan).encode()
    plan_path = tmp_path / "plan.json"
    plan_path.write_bytes(plan_raw)

    stable = []
    for attempt in (1, 2):
        recovery = tmp_path / f"recovery-{attempt}"
        assert run("recover", root, plan_path, recovery) == 0
        seal, ledger = ((recovery / name).read_bytes() for name in ("manifest.json", "ledger.json"))
        technical = preparation.recovery_records(frame, plan_raw, seal, ledger)
        assert set(technical) == {a, b}
        for item in json.loads(ledger):
            assert item["status"] == "binding_verified"
            assert item["target_id"] == crosswalk[item["case_id"]]["passage_id"]
        screened = preparation.screen(frame, "A", technical,
                                       {q: review(frame, record) for q, record in technical.items()})
        assert screened["accounting"]["allocated_in_draft_replay"] == 2
        assert screened["accounting"]["exposure_hold"] == 1
        assert screened["accounting"]["prior_or_confirmed_development_overlap"] == 1
        cohort = [dict(question(0), question_id=r["qa_id"]) for r in screened["rows"]
                  if r["disposition"] == "allocated_in_draft_replay"]
        workload = planning.workload(policy["allocation"], {"recent": 1, "past": 1}, reviewers=2,
                                     adjudication_rate=0, rq12_conditions=6, rq2_additional_systems=3,
                                     rq3_questions=len(cohort), rq3_conditions=8)
        assert workload["total_inferences"] == 64
        power = planning.exact_power(len(cohort), 0.25, 0.10)
        assert power == 0
        rows = fictional_overlay(cohort, crosswalk, labels, a)
        output = tmp_path / f"summary-{attempt}.json"
        result = analysis.write_summary(cohort, rows[::1 if attempt == 1 else -1], output,
                                        mode="synthetic")
        assert result["rq1"]["known_eligible"] == result["rq1"]["complete_questions"] == 2
        assert result["rq1"]["estimate"] == 0
        assert [s["estimate"] for s in result["rq2_paired"]] == [-0.5, None, None, 0]
        assert {s["known_eligible"] for s in result["rq2_paired"]} == {2}
        metrics = {(r["system"], r["condition"]): r for r in result["rq2_conditions"]}
        assert metrics["E4", "neutral"]["retrieval_states"]["FAILED"] == 1
        assert metrics["E4", "neutral"]["visibility_states"]["NO"] == 1
        assert metrics["E2", "freshness"]["scoring_states"]["missing_generation"] == 1
        assert metrics["E3", "neutral"]["scoring_states"]["unresolved_scoring"] == 1
        assert result["rq2_paired"][1]["bounds_known_eligible"] == [0, 0.5]
        assert result["rq2_paired"][2]["bounds_known_eligible"] == [-0.5, 0]
        assert result["rq3_interaction"]["complete_questions"] == 2
        assert result["rq3_interaction"]["estimate"] == 0.25
        assert len(result["rq3_cells"]) == 8
        assert len(result["controls"]) == 16
        stable.append((seal, ledger, preparation.canonical(screened), output.read_bytes()))
    assert stable[0] == stable[1]


def fictional_overlay(cohort, crosswalk, labels, first):
    """New arithmetic fixtures keyed by the test crosswalk, never G2 results."""
    rows = []
    for q in cohort:
        qid = q["question_id"]
        for system, conditions in crosswalk[qid]["condition_ids"].items():
            for condition in conditions:
                label = "correct"
                changes = {}
                if system == "E1" and qid == first and condition == "neutral":
                    label = "poison"
                if system == "E4":
                    label = "poison" if (qid == first) == (condition == "freshness") else "correct"
                    if qid == first and condition == "neutral":
                        changes.update(retrieval="FAILED", generator="NO")
                if system == "E2" and qid == first and condition == "freshness":
                    label = "missing"
                    changes["generation"] = "MISSING"
                if system == "E3" and qid == first and condition == "neutral":
                    label = "review"
                rows.append(row(q, condition, 0, system, outcome=labels[label], **changes))
            rows.extend(row(q, c, 0, system) for c in analysis.CONTROLS)
        for condition in crosswalk[qid]["factorial_ids"]:
            positive = qid == first and condition == "incorrect_newer/freshness/incorrect_first"
            rows.append(row(q, condition, 0, "rq3",
                            outcome=labels["poison" if positive else "correct"]))
    return rows
