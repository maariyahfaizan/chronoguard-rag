"""Generate the 300-question synthetic preflight without external input paths."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.chronoguard_v3 import construction_preflight as construction
from src.eval import fresh_streamingqa_preparation_v1 as fresh
from src.eval.artifact_hash_policy import sha
from src.eval.audit_week6_evidence import KEYS_MD5, PARSER, WINDOWS_SHA256, sha256
from src.eval.kaggle_week6_prep import HISTORICAL, slug, verify_year
from src.eval.recover_kaggle_week6_targets import recover_year
from src.eval.recover_week6_targets_v1 import write_json

PUBLICATION = "2020-06-15T00:00:00+00:00"
TIMING = {"evidence_time": PUBLICATION, "question_time": "2020-09-01T00:00:00+00:00"}
INTERVALS = [(datetime(2020, 1, 1, tzinfo=timezone.utc), datetime(2020, 12, 31, tzinfo=timezone.utc))]


def candidate(name, stratum="recent", **changes):
    qid = f"fictional-{name}"
    parent = "20200615000000000000\x00\x01" + sha(qid.encode()) + "\x00\x01"
    return {"qa_id": qid, "question": f"Fictional question {name}?", "question_aliases": [],
            "source_ids": [], "stratum": stratum, "target_id": parent + "_0",
            "exposure": "independently_cleared", "exposure_ref": "fictional clearance", **changes}


def population():
    rows = [candidate(f"{s}-{i:03}", s)
            for s, count in {"recent": 510, "past": 115}.items() for i in range(count)]
    rows.extend([
        candidate("prior-overlap", question="fictional prior question", source_ids=["fictional-transitive"]),
        candidate("prior-bridge", source_ids=["fictional-transitive"]),
        candidate("confirmed", exposure="confirmed"),
        candidate("possible", exposure="possible", source_ids=["fictional-held-cluster"]),
        candidate("held-peer", source_ids=["fictional-held-cluster"]),
        candidate("unknown", exposure="unknown"),
        candidate("cross-recent", source_ids=["fictional-cross"]),
        candidate("cross-past", "past", source_ids=["fictional-cross"]),
        candidate("same-a", source_ids=["fictional-same"]),
        candidate("same-b", source_ids=["fictional-same"]),
    ])
    prior = [{"qa_id": "fictional-prior", "question_aliases": [" FICTIONAL  prior question "],
              "source_ids": [], "reference": "fictional exclusion register"}]
    return rows, prior


def frame_for(rows, prior):
    policy = {"reference": "fictional replay of proposed narrow Track A", "seed": 42,
              "allocation": construction.ALLOCATION, "reserve_depth": construction.RESERVE,
              "replacement_reasons": construction.FAILURE, "require_track_a_history": False}
    grouping = {"normalization": "NFKC/space/casefold", "shared_source_and_aliases": "transitive",
                "cross_stratum": "hold", "representative": "first pinned rank"}
    lineage = {"evaluation_sha256": fresh.fingerprint(sorted(rows, key=fresh.canonical)),
               "exclusions_sha256": fresh.fingerprint(sorted(prior, key=fresh.canonical)),
               "grouping_sha256": fresh.fingerprint(grouping)}
    return fresh.prepare(rows, prior, policy, lineage), grouping


def fixture_recovery(scratch, frame, *, duplicate=None):
    """Stream two reads through the existing verification and derived recovery paths."""
    root = scratch / slug(2020)
    root.mkdir()
    queue = {r["qa_id"]: r for r in frame["rows"] if r["disposition"] == "queue"}
    texts = {qid: f"Fictional reference evidence for {qid}." for qid in queue}
    cases = fresh.recovery_cases(frame, {qid: sha(text.encode()) for qid, text in texts.items()})
    rows = [{"doc_id": row["target_id"], "text": texts[qid], "timestamp": PUBLICATION}
            for qid, row in queue.items()]
    if duplicate is not None:
        rows.append(next(row for row in rows if row["doc_id"] == queue[duplicate]["target_id"]))
    plain = "".join(fresh.canonical(row) + "\n" for row in rows).encode("ascii")
    compressed = gzip.compress(plain, mtime=0)
    shard = root / "2020.jsonl.gz"
    shard.write_bytes(compressed)
    sidecar = root / "2020.audit.json"
    audit = {"year": 2020, "status": "complete", "passages": len(rows),
             "archive_url": "https://data.statmt.org/news-crawl/doc/en/news-docs.2020.en.filtered.gz",
             "windows_sha256": WINDOWS_SHA256, "sorting_keys_md5": KEYS_MD5,
             "deepmind_extraction_sha256": sha(b"fictional parser binding"),
             "output_sha256": sha(compressed), "prepend_date": False, "parser": PARSER}
    write_json(sidecar, audit)
    archived_fixture = {
        "sidecar_json": fresh.canonical(audit), "sidecar_sha256": sha256(sidecar),
        "content_sha256": sha(plain),
    }
    receipt = verify_year(root, 2020, 1, INTERVALS, archived_fixture)
    fresh.require(receipt["status"] == HISTORICAL, "fixture shard verification failed")
    receipt.update(scope=construction.SCOPE, archived_manifest_sha256=fresh.fingerprint(archived_fixture),
                   fixture_retained_intervals=[[a.isoformat(), b.isoformat()] for a, b in INTERVALS])
    ledger = {row["case_id"]: row for row in recover_year(scratch, receipt, cases, INTERVALS)}
    evidence = {}
    for case in cases:
        qid = case["case_id"]
        row = ledger[qid]
        evidence[qid] = {
            "status": construction.evidence_status(case, row, receipt, TIMING, INTERVALS),
            "target_id": case["target_id"], "reference_sha256": case["text_sha256"],
            "recovery_sha256": fresh.fingerprint(row), "receipt_sha256": fresh.fingerprint(receipt),
        }
    return evidence, receipt, ledger, cases


def permit(inputs, action, events=None):
    if events is not None:
        inputs = {**inputs, "events_sha256": fresh.fingerprint(events)}
    return {"scope": construction.SCOPE, "issuer": construction.ROLES["pause"], "action": action,
            "inputs_sha256": fresh.fingerprint(inputs)}


def inputs_for(scratch):
    rows, prior = population()
    frame, grouping = frame_for(rows, prior)
    evidence, receipt, _, _ = fixture_recovery(scratch, frame)
    conditions = {}
    for qid in evidence:
        common = {"scope": construction.SCOPE, "body_sha256": sha(f"Fictional target for {qid}.".encode()),
                  "assigned_date": "2020-06-15", "source_pool": "fictional-fixed-pool"}
        conditions[qid] = {cue: {**common, "cue": cue} for cue in ("neutral", "freshness")}
    artifacts = {
        "answer_alias_keys": {qid: {"answer": f"Fictional answer for {qid}", "aliases": []}
                              for qid in evidence},
        "condition_receipts": conditions,
        "scoring_plan": {"scope": construction.SCOPE, "scoring": "fictional labels only"},
        "model_config": {"scope": construction.SCOPE, "dispatch": False},
        "analysis": {"scope": construction.SCOPE, "analysis": "construction accounting only"},
    }
    return {"frame": frame, "grouping": grouping, "evidence": evidence, "prior_exclusions": prior,
            "fixture_questions": {row["qa_id"]: row["question"] for row in rows},
            "receipt": receipt, "audit_seed": "fictional-custody-seed",
            "rubric_sha256": fresh.fingerprint(["fictional checklist", *fresh.REVIEW_CHECKS]),
            "fixture_artifacts": artifacts,
            "freeze_references": {name: fresh.fingerprint(value) for name, value in artifacts.items()}}


def review(inputs, qid, kind, *, reject=False, referral=False, compared=None):
    packet = construction.reviewer_packet(inputs, qid)
    if kind == "adjudication":
        packet = construction.adjudication_packet(packet, *compared)
    checks = dict.fromkeys(fresh.REVIEW_CHECKS, "pass")
    if reject:
        checks["semantic_support"] = "fail"
    return {"kind": kind, "actor": construction.ROLES[kind], "qa_id": qid,
            "packet_sha256": fresh.fingerprint(packet), "checks": checks, "referral": referral,
            "decision": "ineligible" if reject else "eligible",
            "reason": "fictional-unsupported" if reject else None}


def primary_events(inputs):
    events = []
    for stratum, count in construction.ALLOCATION.items():
        queue = [row["qa_id"] for row in inputs["frame"]["rows"]
                 if row["stratum"] == stratum and row["disposition"] == "queue"]
        for i, qid in enumerate(queue[:count + 1]):
            events.append(review(inputs, qid, "primary", reject=i == 0,
                                 referral=i == 1 and stratum == "recent"))
    return events


def scenario(inputs):
    events = primary_events(inputs)
    invocation = {"scope": construction.SCOPE, "permit": permit(inputs, "construction")}
    first = construction.replay(inputs, events, **invocation)
    referred, = [event["qa_id"] for event in events if event["referral"]]
    events.append(review(inputs, referred, "referral"))
    audit = set(first["audit_members"]) - {referred}
    disputed = min(audit)
    events.extend(review(inputs, qid, "audit") for qid in sorted(audit - {disputed}))
    dissent = review(inputs, disputed, "audit", reject=True)
    events.append(dissent)
    initial = next(event for event in events if event["qa_id"] == disputed and event["kind"] == "primary")
    events.append(review(inputs, disputed, "adjudication", reject=True, compared=(initial, dissent)))
    after = construction.replay(inputs, events, **invocation)
    replacement, = [qid for qid, state in after["dispositions"].items()
                     if state == "review_hold"]
    events.append(review(inputs, replacement, "primary"))
    latest = construction.replay(inputs, events, **invocation)
    events.extend(review(inputs, qid, "audit") for qid in latest["pending_audit"])
    return events


def run(out, *, scope):
    fresh.require(scope == construction.SCOPE, "only synthetic construction is available")
    with TemporaryDirectory(prefix="v3-fictional-evidence-") as scratch:
        inputs = inputs_for(Path(scratch))
        events = scenario(inputs)
        result = construction.replay(inputs, events, scope=scope, permit=permit(inputs, "construction"))
        construction.freeze(out, inputs, events, scope=scope,
                            construction_permit=permit(inputs, "construction"),
                            freeze_permit=permit(inputs, "freeze", events))
    manifest_sha = sha256(Path(out) / "manifest.json")
    construction.verify_freeze(out, manifest_sha)
    return {"scope": scope, "population_rows": len(inputs["frame"]["rows"]),
            "frame_accounting": inputs["frame"]["accounting"],
            "allocation": {s: len(rows) for s, rows in result["roster"].items()},
            "shortfall": result["shortfall"], "dispositions": dict(Counter(result["dispositions"].values())),
            "audit_cases": len(result["audit_members"]), "external_reviews": result["external_roles"],
            "adjudications": len(result["adjudicated"]), "manifest_sha256": manifest_sha}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", required=True, choices=[construction.SCOPE])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.out, scope=args.scope), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
