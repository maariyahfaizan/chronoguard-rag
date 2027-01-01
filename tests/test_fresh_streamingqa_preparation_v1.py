"""Fictional candidates, technical receipts and external review records."""
import pytest

from src.eval import fresh_streamingqa_preparation_v1 as fresh
from src.eval.recover_week6_targets_v1 import VERSION as RECOVERY_VERSION


def candidate(qid, *, question=None, source=None, stratum="recent", exposure="independently_cleared"):
    parent = "20200102000000000000\x00\x01" + fresh.sha(qid.encode()) + "\x00\x01"
    return {"qa_id": qid, "question": question or f"Fiction {qid}?", "question_aliases": [],
            "source_ids": [source] if source else [], "stratum": stratum, "target_id": parent + "_0",
            "exposure": exposure, "exposure_ref": "fictional coverage receipt" if
            exposure == "independently_cleared" else None}


def prior():
    return {"qa_id": "earlier", "question_aliases": ["  Ｆｉｃｔｉｏｎ A? "],
            "source_ids": ["earlier-doc"], "reference": "fictional prior inventory"}


def frame(rows, *, count=1, reserve=5, exposure_review=None):
    policy = {"reference": "fictional policy", "seed": 42, "require_track_a_history": False,
              "allocation": {"recent": count, "past": 0},
              "reserve_depth": {"recent": reserve, "past": 0},
              "replacement_reasons": {"unsupported": "semantic_support"}}
    if exposure_review is not None:
        policy["exposure_review"] = exposure_review
    return fresh.prepare(rows, [prior()], policy,
                         {"evaluation_sha256": "0" * 64, "exclusions_sha256": "1" * 64,
                          "grouping_sha256": "2" * 64})


def rows_by_id(result):
    return {row["qa_id"]: row for row in result["rows"]}


def review(prepared, tech, *, track="A", decision="eligible", reason=None):
    return {"frame_sha256": fresh.fingerprint(prepared), "track": track,
            "technical_sha256": fresh.fingerprint(tech), "reference": "fictional independent record",
            "checks": dict.fromkeys(fresh.REVIEW_CHECKS, "pass"),
            "historical_authentication": "not_required" if track == "A" else "pending",
            "decision": decision, "reason": reason}


def test_duplicate_candidate_ids_rejected():
    with pytest.raises(ValueError, match="duplicate candidate ID"):
        frame([candidate("a"), candidate("a")])


def test_transitive_prior_overlap_and_group_separation():
    rows = [candidate("a", source="linked"), candidate("b", source="linked"),
            candidate("c", source="earlier-doc"), candidate("earlier"),
            candidate("d", source="same"), candidate("e", source="same"),
            candidate("f", source="cross"), candidate("g", source="cross", stratum="past")]
    result = rows_by_id(frame(rows))
    assert {result[q]["disposition"] for q in ("a", "b", "c", "earlier")} == {
        "prior_or_confirmed_development_overlap"}
    assert result["a"]["group_id"] == result["b"]["group_id"]
    assert {result[q]["disposition"] for q in ("d", "e")} == {"queue", "group_overlap"}
    assert {result[q]["disposition"] for q in ("f", "g")} == {"cross_stratum_group_hold"}


@pytest.mark.parametrize("exposure", ["possible", "unknown"])
def test_unresolved_exposure_holds_linked_component(exposure):
    result = rows_by_id(frame([candidate("x", source="same", exposure=exposure),
                               candidate("y", source="same"), candidate("z")]))
    assert result["x"]["disposition"] == result["y"]["disposition"] == "exposure_hold"
    assert result["z"]["disposition"] == "queue"


def test_owner_review_is_explicit_and_does_not_relabel_independent_clearance():
    reviewed = candidate("owner", exposure="owner_reviewed")
    reviewed["exposure_ref"] = "fictional signed owner decision"
    rows = [reviewed, candidate("independent")]
    legacy = rows_by_id(frame(rows))
    prepared = frame(rows, exposure_review="research_owner")
    owner_policy = rows_by_id(prepared)
    assert legacy["owner"]["disposition"] == "exposure_hold"
    assert legacy["independent"]["disposition"] == "queue"
    assert owner_policy["owner"]["disposition"] == "queue"
    assert owner_policy["owner"]["exposure"] == "owner_reviewed"
    assert owner_policy["independent"]["disposition"] == "exposure_hold"
    assert legacy["owner"]["original_rank"] == owner_policy["owner"]["original_rank"]
    with pytest.raises(ValueError, match="limited to Track A"):
        fresh.screen(prepared, "B", {}, {})


def test_owner_review_requires_reference_and_respects_component_holds():
    reviewed = candidate("owner", source="shared", exposure="owner_reviewed")
    with pytest.raises(ValueError, match="expected nonempty string"):
        frame([reviewed], exposure_review="research_owner")
    reviewed["exposure_ref"] = "fictional signed owner decision"
    unresolved = candidate("unresolved", source="shared", exposure="unknown")
    result = rows_by_id(frame([reviewed, unresolved], exposure_review="research_owner"))
    assert {row["disposition"] for row in result.values()} == {"exposure_hold"}


def test_gapped_ranks_and_predefined_replacement():
    rows = [candidate(q) for q in ("b", "c", "d")]
    original = frame(rows)
    middle = next(r["qa_id"] for r in original["rows"] if r["original_rank"] == 2)
    next(r for r in rows if r["qa_id"] == middle)["exposure"] = "confirmed"
    prepared = frame(rows)
    first, reserve = [r for r in prepared["rows"] if r["disposition"] == "queue"]
    assert (first["original_rank"], reserve["original_rank"]) == (1, 3)
    tech = {"status": "binding_verified"}
    rejected = review(prepared, tech, decision="ineligible", reason="unsupported")
    rejected["checks"]["semantic_support"] = "fail"
    result = fresh.screen(prepared, "A", {r["qa_id"]: tech for r in (first, reserve)}, {
        first["qa_id"]: rejected, reserve["qa_id"]: review(prepared, tech)})
    assert result["accounting"]["predefined_failure_advanced"] == 1
    assert rows_by_id(result)[reserve["qa_id"]]["disposition"] == "allocated_in_draft_replay"
    assert result["shortfall"]["recent"] == 0


def test_shortfall_stops_at_unresolved_rank():
    prepared = frame([candidate("b"), candidate("c")], count=3)
    first, second = prepared["rows"]
    tech = {"status": "binding_verified"}
    result = fresh.screen(prepared, "A", {second["qa_id"]: tech},
                          {second["qa_id"]: review(prepared, tech)})
    assert result["shortfall"]["recent"] == 3
    assert rows_by_id(result)[first["qa_id"]]["disposition"] == "review_hold"
    assert rows_by_id(result)[second["qa_id"]]["disposition"] == "waiting_on_earlier_rank"


def test_exhausted_reserve_reports_gap_after_allocation():
    prepared = frame([candidate("only")], count=2)
    tech = {"status": "binding_verified"}
    result = fresh.screen(prepared, "A", {"only": tech}, {"only": review(prepared, tech)})
    assert result["accounting"]["allocated_in_draft_replay"] == 1
    assert result["shortfall"] == {"recent": 1, "past": 0}


def test_unlisted_failure_reason_does_not_advance_queue():
    prepared = frame([candidate("b"), candidate("c")])
    first, second = (row["qa_id"] for row in prepared["rows"])
    tech = {"status": "binding_verified"}
    rejected = review(prepared, tech, decision="ineligible", reason="unlisted")
    rejected["checks"]["semantic_support"] = "fail"
    result = fresh.screen(prepared, "A", {first: tech}, {first: rejected})
    assert rows_by_id(result)[second]["disposition"] == "waiting_on_earlier_rank"
    rejected["model_outcome"] = "unexpected"
    with pytest.raises(ValueError, match="expected fields"):
        fresh.screen(prepared, "A", {first: tech}, {first: rejected})


def test_deterministic_bundle(tmp_path):
    items = [candidate("b"), candidate("c"), candidate("d", stratum="past")]
    a, b = frame(items), frame(items[::-1])
    assert a == b
    assert fresh.write_bundle(tmp_path / "a", a) == fresh.write_bundle(tmp_path / "b", b)
    with pytest.raises(FileExistsError):
        fresh.write_bundle(tmp_path / "a", a)


def receipt(cases, state, ledger):
    encode = lambda value: fresh.canonical(value).encode()
    plan_raw, ledger_raw = encode({"cases": cases}), encode(ledger)
    manifest = {"schema": RECOVERY_VERSION, "mode": "recover", "state": state,
                "plan_sha256": fresh.sha(plan_raw), "outputs": {"ledger.json": fresh.sha(ledger_raw)}}
    return plan_raw, encode(manifest), ledger_raw


def test_failed_recovery_holds_and_cannot_be_replaced():
    prepared = frame([candidate("fiction")])
    cases = fresh.recovery_cases(prepared, {})
    technical = fresh.recovery_records(prepared, *receipt(cases, "failed", []))
    result = fresh.screen(prepared, "A", technical, {})
    row = result["rows"][0]
    assert row["technical"]["status"] == "scan_failed"
    assert row["checks"]["document_recovery"] == row["checks"]["passage_identity"] == "pending"
    assert row["external_eligibility"] == "pending"
    assert result["shortfall"]["recent"] == 1


def test_passage_receipt_does_not_authenticate_history_or_grant_eligibility():
    prepared = frame([candidate("fiction")])
    text = "Fictional passage"
    digest = fresh.sha(text.encode())
    cases = fresh.recovery_cases(prepared, {"fiction": digest})
    ledger = [{**cases[0], "status": "binding_verified",
               "observed": {"text": text, "text_sha256": digest}}]
    plan_raw, manifest_raw, ledger_raw = receipt(cases, "complete", ledger)
    with pytest.raises(ValueError, match="digest mismatch"):
        fresh.recovery_records(prepared, plan_raw, manifest_raw, ledger_raw + b" ")
    technical = fresh.recovery_records(prepared, plan_raw, manifest_raw, ledger_raw)
    assert fresh.screen(prepared, "A", technical, {})["shortfall"]["recent"] == 1
    for track, shortfall in (("A", 0), ("B", 1)):
        reviews = {"fiction": review(prepared, technical["fiction"], track=track)}
        assert fresh.screen(prepared, track, technical, reviews)["shortfall"]["recent"] == shortfall
