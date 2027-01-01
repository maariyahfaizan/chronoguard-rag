"""Fictional-only replay of the proposed narrow Track A construction gates."""
from collections import Counter
from datetime import timedelta
from pathlib import Path

from src.eval.artifact_hash_policy import sha
from src.eval.audit_week6_evidence import sha256, utc
from src.eval.evidence_identity import EvidenceRecord, variant_id
from src.eval.fresh_streamingqa_preparation_v1 import (
    REVIEW_CHECKS, fingerprint, require, shape,
)
from src.eval.kaggle_week6_prep import HISTORICAL, MARGIN, coverage_class, merge_intervals
from src.eval.index_week6_target_evidence import strict_json
from src.eval.recover_week6_targets_v1 import target_parent, write_json

SCOPE = "SYNTHETIC_ONLY"
ALLOCATION = {"recent": 240, "past": 60}
RESERVE = {"recent": 260, "past": 50}
AUDIT = {"recent": 24, "past": 6}
REFERRAL_CAP = 20
ROLES = {
    "primary": "fictional-researcher",
    "audit": "fictional-independent-reviewer",
    "referral": "fictional-independent-reviewer",
    "adjudication": "fictional-adjudicator",
    "pause": "fictional-custodian",
}
# Fixture reason code only. Real reason codes and their approval remain open.
FAILURE = {"fictional-unsupported": "semantic_support"}
FROZEN_REFERENCES = {
    "condition_receipts", "answer_alias_keys", "scoring_plan", "model_config", "analysis",
}
PAYLOADS = ("inputs.json", "events.json", "construction.json", "permissions.json", "accepted_keys.json")


def authorize(scope, permit, inputs, action):
    """Admit only a bound fictional exercise. This is no live authority provider."""
    require(scope == SCOPE, "only synthetic construction is available")
    expected = {"scope": SCOPE, "issuer": ROLES["pause"], "action": action,
                "inputs_sha256": fingerprint(inputs)}
    require(permit == expected, "missing, stale or wrong-scope fictional permission")
    require(all(row["qa_id"].startswith("fictional-") for row in inputs["frame"]["rows"]),
            "nonfictional candidate ID")


def evidence_status(case, recovered, receipt, timing, retained):
    """Check the derived passage, window and reference time in the fixture scope."""
    if receipt.get("scope") != SCOPE or receipt["status"] != HISTORICAL or receipt["year"] != 2020:
        return "unverified_shard"
    if receipt["fixture_retained_intervals"] != [[a.isoformat(), b.isoformat()] for a, b in retained]:
        return "unbound_retained_intervals"
    if recovered is None or recovered["status"] != "binding_verified":
        return "unresolved_passage" if recovered is None else recovered["status"]
    if (any(recovered[key] != value for key, value in case.items())
            or recovered["year"] != 2020 or recovered["shard_verification"] != HISTORICAL
            or recovered["parent_id"] != target_parent(case["target_id"])
            or recovered["parent_occurrences"] != 1):
        return "unbound_passage"
    observed = recovered["observed"]
    text = observed["text"].encode("utf-8")
    if (sha(text) != case["text_sha256"] or observed["text_sha256"] != case["text_sha256"]
            or variant_id(EvidenceRecord(case["target_id"], text, observed["timestamp"]))
            != observed["variant_id"]):
        return "passage_hash_mismatch"
    when = utc(observed["timestamp"])
    center, question = utc(timing["evidence_time"]), utc(timing["question_time"])
    start, end = center - MARGIN, center + MARGIN
    if (start.year != 2020 or end.year != 2020
            or coverage_class(start, end, merge_intervals(retained)) != "fully_covered"):
        return "window_not_fully_covered"
    if (when.year != 2020 or not start <= when <= end
            or when.date() != center.date() or when > question
            or when.strftime("%Y%m%d") != recovered["parent_id"][:8]):
        return "incompatible_publication_time"
    return "verified_derived_passage"


def reviewer_packet(inputs, qid):
    """The external packet binds evidence and rubric without showing first ratings."""
    return {"scope": SCOPE, "case_id": qid, "evidence": inputs["evidence"][qid],
            "question": inputs["fixture_questions"][qid],
            "answer_key": inputs["fixture_artifacts"]["answer_alias_keys"][qid],
            "matched_conditions": inputs["fixture_artifacts"]["condition_receipts"][qid],
            "rubric_sha256": inputs["rubric_sha256"]}


def adjudication_packet(packet, primary, independent):
    return {"scope": SCOPE, "packet_sha256": fingerprint(packet),
            "primary_sha256": fingerprint(primary), "independent_sha256": fingerprint(independent)}


def decision_record(review):
    return {key: review[key] for key in ("decision", "checks", "reason")}


def material_disagreement(primary, independent):
    # Fictional reviews mark checklist disagreements as material for branch coverage.
    return decision_record(primary) != decision_record(independent)


def screen(frame, evidence, primary, adjudicated, disputed):
    """Replay rank order with a same-stratum reserve and unresolved-rank stop."""
    roster, disposition, shortfall = {}, {}, {}
    for stratum, quota in ALLOCATION.items():
        selected = roster[stratum] = []
        blocked = False
        for row in frame["rows"]:
            if row["stratum"] != stratum or row["disposition"] != "queue":
                continue
            qid = row["qa_id"]
            review = adjudicated.get(qid, primary.get(qid))
            if len(selected) == quota:
                result = "unused_reserve"
            elif blocked:
                result = "waiting_on_earlier_rank"
            elif evidence[qid]["status"] != "verified_derived_passage" or not review or qid in disputed:
                result = "review_hold"
            elif review["decision"] == "eligible" and all(v == "pass" for v in review["checks"].values()):
                selected.append(qid)
                result = "accepted"
            elif (review["decision"] == "ineligible"
                  and review["checks"].get(FAILURE.get(review["reason"])) == "fail"):
                result = "predefined_failure_advanced"
            else:
                result = "review_hold"
            disposition[qid] = result
            blocked |= result == "review_hold"
        shortfall[stratum] = quota - len(selected)
    return roster, disposition, shortfall


def audit_members(roster, seed):
    """Seed is supplied by the fixture custodian and pinned before reviews."""
    return {qid for stratum, rows in roster.items()
            for qid in sorted(rows, key=lambda q: (fingerprint([seed, stratum, q]), q))[:AUDIT[stratum]]}


def replay(inputs, events, *, scope, permit):
    authorize(scope, permit, inputs, "construction")
    frame, evidence = inputs["frame"], inputs["evidence"]
    require(frame["policy"]["seed"] == 42 and frame["policy"]["allocation"] == ALLOCATION
            and frame["policy"]["reserve_depth"] == RESERVE
            and not frame["policy"]["require_track_a_history"]
            and frame["policy"]["replacement_reasons"] == FAILURE, "fixture protocol parameters changed")
    queue = {r["qa_id"] for r in frame["rows"] if r["disposition"] == "queue"}
    require(queue == evidence.keys(), "evidence does not bind the queue")
    for stratum, quota in ALLOCATION.items():
        ranks = [r["original_rank"] for r in frame["rows"]
                 if r["disposition"] == "queue" and r["stratum"] == stratum]
        require(len(ranks) <= quota + RESERVE[stratum] and ranks == sorted(set(ranks)),
                "invalid queue rank order or capacity")
    primary, secondary, adjudicated = {}, {}, {}
    disputes, audit_disagreements, referrals = set(), set(), set()
    secondary_kinds = {}
    paused = None
    chain = []
    for event in events:
        require(paused is None, "batch paused")
        kind = event.get("kind")
        require(kind in ROLES and event.get("actor") == ROLES[kind], "unauthorized fixture reviewer role")
        if kind == "pause":
            shape(event, "kind actor reason")
            require(event["reason"] in {"leakage", "systematic_rubric_error"}, "invalid pause reason")
            paused = event["reason"]
        else:
            shape(event, "kind actor qa_id packet_sha256 decision checks reason referral")
            qid = event["qa_id"]
            require(qid in queue, "review outside queue")
            shape(event["checks"], " ".join(REVIEW_CHECKS))
            require(all(value in {"pass", "fail", "pending"} for value in event["checks"].values()),
                    "invalid checklist")
            require(event["decision"] in {"eligible", "ineligible", "pending"} and
                    (isinstance(event["reason"], str) and bool(event["reason"])
                     if event["decision"] == "ineligible" else event["reason"] is None),
                    "invalid review decision")
            require(type(event["referral"]) is bool and (not event["referral"] or kind == "primary"),
                    "referral must originate in primary review")
            packet = reviewer_packet(inputs, qid)
            if kind == "adjudication":
                require(qid in disputes and qid not in adjudicated, "no open adjudication")
                packet = adjudication_packet(packet, primary[qid], secondary[qid])
            require(event["packet_sha256"] == fingerprint(packet), "stale review packet")
            if kind == "primary":
                require(qid not in primary, "initial review already sealed")
                _, dispositions, _ = screen(frame, evidence, primary, adjudicated, disputes)
                require(dispositions[qid] == "review_hold" and qid not in disputes, "not next review rank")
                primary[qid] = event
                if event["referral"]:
                    referrals.add(qid)
                    if len(referrals) > REFERRAL_CAP:
                        paused = "referral_cap_exceeded"
            elif kind == "adjudication":
                require(event["decision"] != "pending", "adjudication unresolved")
                adjudicated[qid] = event
                disputes.remove(qid)
            else:
                require(qid in primary and qid not in secondary, "missing primary or repeated external review")
                if kind == "audit":
                    roster, _, shortfall = screen(frame, evidence, primary, adjudicated, disputes)
                    require(not any(shortfall.values()) and qid in audit_members(roster, inputs["audit_seed"]),
                            "case outside current independent audit sample")
                else:
                    require(qid in referrals, "case has no primary referral")
                if len(secondary) == sum(AUDIT.values()) + REFERRAL_CAP:
                    paused = "external_review_cap_exceeded"
                else:
                    secondary[qid] = event
                    secondary_kinds[qid] = kind
                    if material_disagreement(primary[qid], event) or event["decision"] == "pending":
                        disputes.add(qid)
                        if kind == "audit":
                            audit_disagreements.add(qid)
                    if len(audit_disagreements) >= 2:
                        paused = "audit_material_disagreements"
        chain.append(fingerprint({"prior": chain[-1] if chain else None, "event": event}))

    roster, dispositions, shortfall = screen(frame, evidence, primary, adjudicated, disputes)
    sample = audit_members(roster, inputs["audit_seed"])
    missing_audit = sample - secondary.keys()
    for qid in sample & secondary.keys():
        # An independent referral can satisfy a sampled audit, but material
        # disagreement then counts toward the audit stop as well.
        if material_disagreement(primary[qid], secondary[qid]):
            audit_disagreements.add(qid)
    if len(audit_disagreements) >= 2:
        paused = paused or "audit_material_disagreements"
    return {"scope": SCOPE, "roster": roster, "shortfall": shortfall, "dispositions": dispositions,
            "audit_members": sorted(sample), "pending_audit": sorted(missing_audit),
            "pending_referrals": sorted(referrals - secondary.keys()), "disputes": sorted(disputes),
            "audit_material_disagreements": sorted(audit_disagreements), "paused": paused,
            "external_roles": dict(Counter(secondary_kinds.values())), "adjudicated": sorted(adjudicated),
            "event_chain": chain, "inputs_sha256": fingerprint(inputs)}


def freeze(out, inputs, events, *, scope, construction_permit, freeze_permit):
    """Replay before creating any output. A manifest marks completion of a fixture."""
    authorize(scope, freeze_permit, {**inputs, "events_sha256": fingerprint(events)}, "freeze")
    result = replay(inputs, events, scope=scope, permit=construction_permit)
    require(not (result["paused"] or any(result["shortfall"].values()) or result["disputes"]
                 or result["pending_audit"] or result["pending_referrals"]), "construction gate is open")
    artifacts = inputs["fixture_artifacts"]
    require(set(artifacts) == FROZEN_REFERENCES and
            inputs["freeze_references"] == {name: fingerprint(value) for name, value in artifacts.items()},
            "incomplete or stale freeze bindings")
    accepted = [qid for rows in result["roster"].values() for qid in rows]
    groups = {row["qa_id"]: row["group_id"] for row in inputs["frame"]["rows"]}
    require(len({groups[qid] for qid in accepted}) == len(accepted), "accepted group overlap")
    for qid in accepted:
        require(qid in artifacts["answer_alias_keys"] and qid in artifacts["condition_receipts"],
                "missing accepted fixture keys or conditions")
        pair = artifacts["condition_receipts"][qid]
        shape(pair, "neutral freshness")
        require(all(pair[cue]["cue"] == cue and pair[cue]["scope"] == SCOPE for cue in pair)
                and all({k: v for k, v in arm.items() if k != "cue"}
                        == {k: v for k, v in pair["neutral"].items() if k != "cue"} for arm in pair.values()),
                "unmatched fixture condition pair")
    out = Path(out)
    out.mkdir(exist_ok=False)
    payloads = {"inputs.json": inputs, "events.json": events, "construction.json": result,
                "permissions.json": {"construction": construction_permit, "freeze": freeze_permit},
                "accepted_keys.json": {qid: artifacts["answer_alias_keys"][qid]
                                       for rows in result["roster"].values() for qid in rows}}
    for name, value in payloads.items():
        write_json(out / name, value)
    source_root = Path(__file__).resolve().parents[2]
    sources = (Path(__file__), Path(__file__).with_name("synthetic_construction_run.py"),
               source_root / "scripts/prepare_week6_reserve.py",
               *(source_root / f"src/eval/{name}.py" for name in (
                   "fresh_streamingqa_preparation_v1", "kaggle_week6_prep",
                   "recover_kaggle_week6_targets", "index_week6_target_evidence", "evidence_identity")))
    manifest = {"schema": "chronoguard-v3-track-a-synthetic-freeze/v1", "scope": SCOPE,
                "protected_construction_authorized": False, "execution_authorized": False,
                "code_sha256": {p.relative_to(source_root).as_posix(): sha256(p) for p in sources},
                "outputs": {name: sha256(out / name) for name in payloads}}
    write_json(out / "manifest.json", manifest)
    return manifest


def verify_freeze(out, manifest_sha256):
    """Verify a completed fixture against its separately recorded manifest digest."""
    out = Path(out)
    raw = (out / "manifest.json").read_bytes()
    require(sha(raw) == manifest_sha256, "fixture manifest hash mismatch")
    manifest = strict_json(raw)
    require(manifest["scope"] == SCOPE and manifest["protected_construction_authorized"] is False
            and manifest["execution_authorized"] is False, "invalid fixture scope")
    require(set(manifest["outputs"]) == set(PAYLOADS)
            and all(sha256(out / name) == manifest["outputs"][name] for name in PAYLOADS),
            "fixture output hash mismatch")
    return manifest
