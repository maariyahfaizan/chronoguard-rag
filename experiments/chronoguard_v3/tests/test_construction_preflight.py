"""Full-size fictional construction tests. No case, shard or model inputs."""
from copy import deepcopy
from datetime import datetime, timezone
import json

import pytest

from experiments.chronoguard_v3 import construction_preflight as rules
from experiments.chronoguard_v3 import synthetic_construction_run as fixtures
from src.eval.audit_week6_evidence import sha256


@pytest.fixture(scope="module")
def inputs(tmp_path_factory):
    return fixtures.inputs_for(tmp_path_factory.mktemp("fictional-shard"))


@pytest.fixture(scope="module")
def events(inputs):
    return fixtures.scenario(inputs)


def replay(inputs, events):
    return rules.replay(inputs, events, scope=rules.SCOPE,
                        permit=fixtures.permit(inputs, "construction"))


def seal(path, inputs, events):
    return rules.freeze(path, inputs, events, scope=rules.SCOPE,
                        construction_permit=fixtures.permit(inputs, "construction"),
                        freeze_permit=fixtures.permit(inputs, "freeze", events))


def test_pinned_ranks_caps_and_transitive_exposure(inputs):
    rows, prior = fixtures.population()
    frame, _ = fixtures.frame_for(rows[::-1], prior[::-1])
    assert frame == inputs["frame"]
    assert frame["accounting"] == {
        "queue": 610, "beyond_queue_depth": 16, "prior_or_confirmed_development_overlap": 3,
        "exposure_hold": 3, "cross_stratum_group_hold": 2, "group_overlap": 1,
    }
    disposition = {row["qa_id"]: row["disposition"] for row in frame["rows"]}
    assert disposition["fictional-held-peer"] == "exposure_hold"
    assert disposition["fictional-prior-bridge"] == "prior_or_confirmed_development_overlap"
    for stratum, cap in {"recent": 500, "past": 110}.items():
        ranks = [row["original_rank"] for row in frame["rows"]
                 if row["stratum"] == stratum and row["disposition"] == "queue"]
        assert len(ranks) == cap and ranks == sorted(set(ranks)) and max(ranks) > cap


def test_full_allocation_and_byte_identical_freeze(tmp_path):
    a, b = tmp_path / "first", tmp_path / "second"
    result = fixtures.run(a, scope=rules.SCOPE)
    assert result == fixtures.run(b, scope=rules.SCOPE)
    assert result["allocation"] == rules.ALLOCATION and result["shortfall"] == {"recent": 0, "past": 0}
    assert result["dispositions"] == {"accepted": 300, "predefined_failure_advanced": 3, "unused_reserve": 307}
    assert result["audit_cases"] == 30 and result["adjudications"] == 1
    assert result["external_reviews"] == {"audit": 31, "referral": 1}
    assert {p.name: p.read_bytes() for p in a.iterdir()} == {p.name: p.read_bytes() for p in b.iterdir()}
    assert len(json.loads((a / "accepted_keys.json").read_bytes())) == 300
    manifest = rules.verify_freeze(a, result["manifest_sha256"])
    assert not manifest["protected_construction_authorized"] and not manifest["execution_authorized"]
    with pytest.raises(FileExistsError):
        fixtures.run(a, scope=rules.SCOPE)
    (a / "events.json").write_text("[]", encoding="ascii")
    with pytest.raises(ValueError, match="fixture output hash mismatch"):
        rules.verify_freeze(a, result["manifest_sha256"])


def test_future_partial_mismatched_and_ambiguous_evidence(tmp_path):
    candidate = fixtures.candidate("one")
    _, prior = fixtures.population()
    frame, _ = fixtures.frame_for([candidate], prior)
    _, receipt, ledger, cases = fixtures.fixture_recovery(tmp_path, frame)
    case, = cases
    row = ledger[case["case_id"]]
    def check(timing=fixtures.TIMING, intervals=fixtures.INTERVALS, observed=row, audited=receipt):
        return rules.evidence_status(case, observed, audited, timing, intervals)
    assert check() == "verified_derived_passage"
    assert check(audited={**receipt, "status": "matching_archived_observation"}) == "unverified_shard"
    assert check(timing={**fixtures.TIMING, "question_time": "2020-05-01T00:00:00+00:00"}) == "incompatible_publication_time"
    gap = datetime(2020, 6, 1, tzinfo=timezone.utc)
    start = fixtures.INTERVALS[0][0]
    assert check(intervals=[(start, gap)]) == "unbound_retained_intervals"
    partial = {**receipt, "fixture_retained_intervals": [[start.isoformat(), gap.isoformat()]]}
    assert check(intervals=[(start, gap)], audited=partial) == "window_not_fully_covered"
    corrupt = deepcopy(row)
    corrupt["observed"]["text"] += " changed"
    assert check(observed=corrupt) == "passage_hash_mismatch"
    assert check(observed={**row, "parent_occurrences": 2}) == "unbound_passage"
    other = tmp_path / "ambiguous"
    other.mkdir()
    indexed, _, _, _ = fixtures.fixture_recovery(other, frame, duplicate=case["case_id"])
    assert indexed[case["case_id"]]["status"] == "ambiguous_parent"


def test_hold_stops_rank_and_exhaustion_cannot_borrow(inputs):
    first, second = fixtures.primary_events(inputs)[:2]
    pending = {**first, "decision": "pending", "reason": None}
    with pytest.raises(ValueError, match="not next review rank"):
        replay(inputs, [second])
    with pytest.raises(ValueError, match="initial review already sealed"):
        replay(inputs, [pending, pending])
    result = replay(inputs, [pending])
    assert result["dispositions"][second["qa_id"]] == "waiting_on_earlier_rank"
    reduced = deepcopy(inputs)
    queue = {row["qa_id"] for row in reduced["frame"]["rows"]
             if row["stratum"] == "recent" and row["disposition"] == "queue"}
    for row in reduced["frame"]["rows"]:
        if row["qa_id"] in queue:
            row["disposition"] = "beyond_queue_depth"
            del reduced["evidence"][row["qa_id"]]
    past = [event for event in fixtures.primary_events(inputs) if "past-" in event["qa_id"]]
    result = replay(reduced, past)
    assert result["shortfall"] == {"recent": 240, "past": 0}


def test_blinding_independence_and_stale_review(inputs):
    primary = fixtures.primary_events(inputs)
    audit_qid = replay(inputs, primary)["pending_audit"][0]
    packet = rules.reviewer_packet(inputs, audit_qid)
    assert not ({"decision", "checks", "reviewer", "model_outcome"} & packet.keys())
    external = fixtures.review(inputs, audit_qid, "audit")
    with pytest.raises(ValueError, match="unauthorized fixture reviewer"):
        replay(inputs, [*primary, {**external, "actor": rules.ROLES["primary"]}])
    with pytest.raises(ValueError, match="stale review packet"):
        replay(inputs, [*primary, {**external, "packet_sha256": "0" * 64}])
    with pytest.raises(ValueError, match="expected fields"):
        replay(inputs, [*primary, {**external, "model_outcome": "fictional"}])
    sampled = set(replay(inputs, primary)["audit_members"])
    nonmember = next(event["qa_id"] for event in primary if event["qa_id"] not in sampled)
    with pytest.raises(ValueError, match="outside current independent audit"):
        replay(inputs, [*primary, fixtures.review(inputs, nonmember, "audit")])


def test_disputed_case_blocks_until_independently_adjudicated(tmp_path, inputs, events):
    idx = next(i for i, event in enumerate(events) if event["kind"] == "adjudication")
    pre = replay(inputs, events[:idx])
    target = events[idx]["qa_id"]
    assert pre["disputes"] == [target] and any(pre["shortfall"].values())
    with pytest.raises(ValueError, match="construction gate is open"):
        seal(tmp_path / "held", inputs, events[:idx])
    assert not (tmp_path / "held").exists()
    after = replay(inputs, events)
    assert after["disputes"] == [] and after["adjudicated"] == [target]
    assert all(target not in rows for rows in after["roster"].values())
    assert after["dispositions"][target] == "predefined_failure_advanced"
    assert {stratum: len(set(rows) & set(after["audit_members"]))
            for stratum, rows in after["roster"].items()} == {"recent": 24, "past": 6}
    first = replay(inputs, events[:idx - 1])
    assert len(set(after["audit_members"]) - set(first["audit_members"])) <= 1


def test_two_audit_disagreements_and_referral_cap_pause(inputs):
    primary = fixtures.primary_events(inputs)
    qid1, qid2 = replay(inputs, primary)["pending_audit"][:2]
    dissent = fixtures.review(inputs, qid1, "audit", reject=True)
    initial = next(event for event in primary if event["qa_id"] == qid1)
    adjudication = fixtures.review(inputs, qid1, "adjudication", compared=(initial, dissent))
    sequence = [*primary, dissent, adjudication, fixtures.review(inputs, qid2, "audit", reject=True)]
    assert replay(inputs, sequence)["paused"] == "audit_material_disagreements"
    referrals = [{**event, "referral": True} for event in primary[:21]]
    assert replay(inputs, referrals)["paused"] == "referral_cap_exceeded"


def test_reauditing_replacement_respects_external_review_budget(inputs, events):
    first = fixtures.primary_events(inputs)
    original_sample = set(replay(inputs, first)["audit_members"])
    final_sample = set(replay(inputs, events)["audit_members"])
    referred = sorted(event["qa_id"] for event in first
                      if event["decision"] == "eligible"
                      and event["qa_id"] not in original_sample | final_sample)[:20]
    sequence = [{**event, "referral": event["qa_id"] in referred} for event in first]
    sequence.extend(fixtures.review(inputs, qid, "referral") for qid in referred)
    adjudication, = [event for event in events if event["kind"] == "adjudication"]
    disputed = adjudication["qa_id"]
    sequence.extend(fixtures.review(inputs, qid, "audit", reject=qid == disputed)
                    for qid in [*sorted(original_sample - {disputed}), disputed])
    sequence.append(adjudication)
    replacement, = [event for event in events[len(first):] if event["kind"] == "primary"]
    sequence.append(replacement)
    missing, = replay(inputs, sequence)["pending_audit"]
    result = replay(inputs, [*sequence, fixtures.review(inputs, missing, "audit")])
    assert result["paused"] == "external_review_cap_exceeded"
    assert result["external_roles"] == {"audit": 30, "referral": 20}
    assert result["pending_audit"] == [missing]


@pytest.mark.parametrize("reason", ["leakage", "systematic_rubric_error"])
def test_batch_pause_is_fail_closed(tmp_path, inputs, events, reason):
    event = {"kind": "pause", "actor": rules.ROLES["pause"], "reason": reason}
    paused = [*events, event]
    assert replay(inputs, paused)["paused"] == reason
    with pytest.raises(ValueError, match="construction gate is open"):
        seal(tmp_path / "paused", inputs, paused)
    with pytest.raises(ValueError, match="batch paused"):
        replay(inputs, [*paused, event])


def test_authority_is_required_and_never_grants_real_access(tmp_path, inputs, events):
    with pytest.raises(ValueError, match="only synthetic"):
        fixtures.run(tmp_path / "protected", scope="PROTECTED")
    with pytest.raises(ValueError, match="fictional permission"):
        rules.replay(inputs, events, scope=rules.SCOPE, permit=None)
    with pytest.raises(ValueError, match="fictional permission"):
        rules.freeze(tmp_path / "wrong", inputs, events, scope=rules.SCOPE,
                     construction_permit=fixtures.permit(inputs, "construction"),
                     freeze_permit=fixtures.permit(inputs, "freeze", events[:-1]))
    assert list(tmp_path.iterdir()) == []


def test_freeze_requires_full_audit_and_current_artifact_bindings(tmp_path, inputs, events):
    primary = fixtures.primary_events(inputs)
    assert replay(inputs, primary)["shortfall"] == {"recent": 0, "past": 0}
    with pytest.raises(ValueError, match="construction gate is open"):
        seal(tmp_path / "no-audit", inputs, primary)
    stale = deepcopy(inputs)
    stale["fixture_artifacts"]["scoring_plan"]["scoring"] = "fictional altered rubric"
    with pytest.raises(ValueError, match="stale freeze bindings"):
        seal(tmp_path / "stale", stale, events)
    assert list(tmp_path.iterdir()) == []
