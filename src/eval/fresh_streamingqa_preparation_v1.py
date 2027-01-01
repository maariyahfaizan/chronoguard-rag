"""Draft, outcome-blind preparation for a separately authorized StreamingQA frame."""
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
import platform
import random

from scripts.prepare_week6_reserve import STRATA, normalize, sha256
from src.eval.artifact_hash_policy import digest, sha
from src.eval.index_week6_target_evidence import canonical, strict_json
from src.eval.recover_week6_targets_v1 import VERSION as RECOVERY_VERSION, target_parent


VERSION = "chronoguard-fresh-streamingqa-preparation/v1"
ADMITTED_EXPOSURES = {"independent": "independently_cleared", "research_owner": "owner_reviewed"}
EXPOSURES = {"confirmed", "possible", "unknown", *ADMITTED_EXPOSURES.values()}
REVIEW_CHECKS = ("semantic_support", "answer_validation", "alias_validation",
                 "target_contradiction")
TECHNICAL_CHECKS = ("document_recovery", "passage_identity")
RECOVERY_STATES = {"binding_verified", "parent_observed_only", "no_reference_hash",
                   "passage_hash_mismatch", "passage_not_found", "parent_not_found",
                   "not_in_official_keys", "ambiguous_parent", "archive_not_declared"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def shape(row, keys):
    require(isinstance(row, dict) and set(row) == set(keys.split()), f"expected fields: {keys}")


def string(value):
    require(isinstance(value, str) and bool(value.strip()), "expected nonempty string")
    return value


def strings(items):
    require(isinstance(items, list), "expected list of strings")
    return sorted({string(item) for item in items})


def fingerprint(value):
    return sha(canonical(value).encode("ascii"))


def policy_spec(policy):
    fields = "reference seed allocation reserve_depth replacement_reasons require_track_a_history"
    if isinstance(policy, dict) and "exposure_review" in policy:
        fields += " exposure_review"
    shape(policy, fields)
    require(policy.get("exposure_review", "independent") in ("independent", "research_owner"),
            "invalid exposure review policy")
    string(policy["reference"])
    require(type(policy["seed"]) is int, "seed must be an integer")
    require(type(policy["require_track_a_history"]) is bool, "invalid Track A history requirement")
    for name in ("allocation", "reserve_depth"):
        shape(policy[name], "recent past")
        require(all(type(n) is int and n >= 0 for n in policy[name].values()),
                f"invalid {name}")
    require(sum(policy["allocation"].values()) > 0, "empty allocation")
    reasons = policy["replacement_reasons"]
    require(isinstance(reasons, dict), "replacement reasons must map codes to checks")
    for code, check in reasons.items():
        string(code)
        require(check in (*REVIEW_CHECKS, *TECHNICAL_CHECKS), "unsupported replacement check")


def members(row, *, candidate):
    base = "qa_id question_aliases source_ids"
    shape(row, base + (" question stratum target_id exposure exposure_ref" if candidate else " reference"))
    qid = string(row["qa_id"])
    aliases = strings(row["question_aliases"])
    sources = strings(row["source_ids"])
    if candidate:
        aliases.append(string(row["question"]))
        sources.append(target_parent(row["target_id"]))
        require(row["stratum"] in STRATA, "invalid stratum")
        require(row["exposure"] in EXPOSURES, "invalid exposure state")
        if row["exposure"] in ADMITTED_EXPOSURES.values():
            string(row["exposure_ref"])
        elif row["exposure_ref"] is not None:
            string(row["exposure_ref"])
    else:
        string(row["reference"])
    return {("id", qid), *(("question", normalize(q)) for q in aliases),
            *(("source", s) for s in sources)}


def components(entries):
    """Join transitive overlaps across candidate and earlier populations."""
    parents = list(range(len(entries)))

    def root(node):
        while parents[node] != node:
            parents[node] = parents[parents[node]]
            node = parents[node]
        return node

    owners = {}
    for i, tokens in enumerate(entries):
        for token in sorted(tokens):
            other = owners.setdefault(token, i)
            parents[root(i)] = root(other)
    groups = defaultdict(list)
    for i in range(len(entries)):
        groups[root(i)].append(i)
    return groups.values()


def prepare(candidates, prior, policy, lineage):
    """Return a draft frame. Inputs are projected metadata, never model outcomes."""
    policy_spec(policy)
    admitted_exposure = ADMITTED_EXPOSURES[policy.get("exposure_review", "independent")]
    shape(lineage, "evaluation_sha256 exclusions_sha256 grouping_sha256")
    for value in lineage.values():
        digest(value)
    require(prior, "prior exclusion projection is required")
    candidates = sorted(candidates, key=lambda row: row["qa_id"])
    prior = sorted(prior, key=canonical)
    entries = [members(row, candidate=True) for row in candidates]
    entries.extend(members(row, candidate=False) for row in prior)
    ids = [row["qa_id"] for row in candidates]
    require(ids and len(ids) == len(set(ids)), "empty frame or duplicate candidate ID")

    ranks = {}
    for stratum in STRATA:
        ordered = [row["qa_id"] for row in candidates if row["stratum"] == stratum]
        random.Random(f'week6-v1:{policy["seed"]}:{stratum}').shuffle(ordered)
        ranks.update({qid: rank for rank, qid in enumerate(ordered, 1)})

    dispositions = {}
    n = len(candidates)
    for group in components(entries):
        current = [candidates[i] for i in group if i < n]
        if not current:
            continue
        historical = [prior[i - n] for i in group if i >= n]
        group_id = fingerprint(sorted(set().union(*(entries[i] for i in group))))
        strata = {row["stratum"] for row in current}
        if historical or any(row["exposure"] == "confirmed" for row in current):
            reason = "prior_or_confirmed_development_overlap"
        elif any(row["exposure"] != admitted_exposure for row in current):
            reason = "exposure_hold"
        elif len(strata) != 1:
            reason = "cross_stratum_group_hold"
        else:
            reason = None
        representative = min(current, key=lambda row: (ranks[row["qa_id"]], row["qa_id"]))
        for row in current:
            qid = row["qa_id"]
            dispositions[qid] = {
                "qa_id": qid, "stratum": row["stratum"], "original_rank": ranks[qid],
                "target_id": row["target_id"], "group_id": group_id,
                "exposure": row["exposure"], "exposure_ref": row["exposure_ref"],
                "prior_refs": sorted({r["reference"] for r in historical}),
                "component_ids": sorted(r["qa_id"] for r in current),
                "disposition": reason or ("queue" if row is representative else "group_overlap"),
            }
    rows = sorted(dispositions.values(), key=lambda r: (STRATA.index(r["stratum"]), r["original_rank"]))
    for stratum in STRATA:
        queued = [r for r in rows if r["stratum"] == stratum and r["disposition"] == "queue"]
        limit = policy["allocation"][stratum] + policy["reserve_depth"][stratum]
        for row in queued[limit:]:
            row["disposition"] = "beyond_queue_depth"
    return {
        "schema": VERSION, "status": "draft_only", "policy": deepcopy(policy),
        "lineage": deepcopy(lineage), "python": platform.python_version(),
        "input_sha256": {"candidates": fingerprint(candidates), "prior": fingerprint(prior)},
        "rows": rows, "accounting": dict(Counter(row["disposition"] for row in rows)),
    }


def recovery_cases(frame, references):
    """Project queued targets into the recovery plan's cases field."""
    queue = {row["qa_id"]: row for row in frame["rows"] if row["disposition"] == "queue"}
    require(set(references) <= queue.keys(), "reference outside queue")
    cases = []
    for qid, row in queue.items():
        ref = references.get(qid)
        if ref is not None:
            digest(ref)
            require(row["target_id"] != target_parent(row["target_id"]),
                    "passage reference requires passage ID")
        cases.append({"case_id": qid, "target_id": row["target_id"], "text_sha256": ref})
    return cases


def recovery_records(frame, plan_raw, manifest_raw, ledger_raw):
    """Bind the technical ledger to the exact recovery plan and output manifest."""
    plan, manifest, ledger = map(strict_json, (plan_raw, manifest_raw, ledger_raw))
    require(manifest["schema"] == RECOVERY_VERSION and manifest["mode"] == "recover",
            "unexpected recovery manifest")
    require(manifest["plan_sha256"] == sha(plan_raw) and
            manifest["outputs"]["ledger.json"] == sha(ledger_raw), "recovery digest mismatch")
    cases = plan["cases"]
    refs = {case["case_id"]: case["text_sha256"] for case in cases}
    require(len(refs) == len(cases) and
            {canonical(row) for row in cases} <=
            {canonical(row) for row in recovery_cases(frame, refs)}, "unknown recovery target")
    require(manifest["state"] in {"complete", "failed"}, "invalid recovery state")
    expected = {case["case_id"]: case for case in cases}
    records = {}
    require(isinstance(ledger, list), "invalid technical ledger")
    if manifest["state"] == "failed":
        require(not ledger, "failed run contains ledger rows")
        return {qid: {"status": "scan_failed", "manifest_sha256": sha(manifest_raw)}
                for qid in expected}
    for row in ledger:
        qid = row["case_id"]
        require(qid in expected and qid not in records and
                all(row[k] == v for k, v in expected[qid].items()) and
                row["status"] in RECOVERY_STATES, "unbound recovery row")
        if row["status"] == "binding_verified":
            observed = row["observed"]
            require(row["target_id"] != target_parent(row["target_id"]) and
                    sha(observed["text"].encode("utf-8")) == observed["text_sha256"] ==
                    expected[qid]["text_sha256"], "invalid verified passage binding")
        records[qid] = {"status": row["status"], "manifest_sha256": sha(manifest_raw),
                        "ledger_row_sha256": fingerprint(row)}
    require(records.keys() == expected.keys(), "incomplete recovery ledger")
    return records


def technical_checks(record):
    status = record["status"]
    document = ("pass" if status in {"binding_verified", "parent_observed_only",
                                   "no_reference_hash", "passage_hash_mismatch", "passage_not_found"}
                else "fail" if status in {"parent_not_found", "not_in_official_keys"} else "pending")
    passage = ("pass" if status == "binding_verified"
               else "fail" if status in {"passage_hash_mismatch", "passage_not_found"} else "pending")
    return {"document_recovery": document, "passage_identity": passage}


def screen(frame, track, technical, reviews):
    """Replay an external review queue. Never infer final eligibility from checks."""
    require(track in {"A", "B"}, "unknown track")
    policy = frame["policy"]
    require(track == "A" or policy.get("exposure_review", "independent") == "independent",
            "research-owner exposure review is limited to Track A")
    requires_history = track == "B" or policy["require_track_a_history"]
    frame_hash = fingerprint(frame)
    queue_ids = {r["qa_id"] for r in frame["rows"] if r["disposition"] == "queue"}
    require(set(reviews) <= queue_ids and set(technical) <= queue_ids, "record outside queue")
    output = []
    counts = Counter()
    blocked = set()
    for row in frame["rows"]:
        qid, stratum = row["qa_id"], row["stratum"]
        tech = technical.get(qid, {"status": "not_run"})
        checks = technical_checks(tech)
        review = reviews.get(qid)
        historical = "pending" if requires_history else "not_required"
        decision = "pending"
        if review is not None:
            shape(review, "frame_sha256 track technical_sha256 reference checks historical_authentication decision reason")
            require(review["frame_sha256"] == frame_hash and review["track"] == track and
                    review["technical_sha256"] == fingerprint(tech), "stale review binding")
            string(review["reference"])
            shape(review["checks"], " ".join(REVIEW_CHECKS))
            require(all(v in {"pass", "fail", "pending"} for v in review["checks"].values()),
                    "invalid review status")
            checks.update(review["checks"])
            historical, decision = review["historical_authentication"], review["decision"]
            require(historical in {"pass", "fail", "pending", "not_required"} and
                    (not requires_history or historical != "not_required"), "invalid historical authentication")
            require(decision in {"eligible", "ineligible", "pending"}, "invalid external decision")
            require(review["reason"] is None if decision != "ineligible" else
                    isinstance(review["reason"], str), "invalid external decision reason")
        disposition = row["disposition"]
        if disposition == "queue":
            if counts[stratum] == policy["allocation"][stratum]:
                disposition = "unused_reserve"
            elif stratum in blocked:
                disposition = "waiting_on_earlier_rank"
            elif decision == "eligible" and all(v == "pass" for v in checks.values()) and (
                    not requires_history or historical == "pass"):
                counts[stratum] += 1
                disposition = "allocated_in_draft_replay"
            elif decision == "ineligible" and checks.get(
                    policy["replacement_reasons"].get(review["reason"])) == "fail":
                disposition = "predefined_failure_advanced"
            else:
                disposition = "review_hold"
                blocked.add(stratum)
        output.append({**row, "disposition": disposition, "technical": tech,
                       "checks": {k: checks.get(k, "pending") for k in (*TECHNICAL_CHECKS, *REVIEW_CHECKS)},
                       "historical_authentication": historical,
                       "external_eligibility": decision, "external_review": deepcopy(review)})
    return {"schema": VERSION, "status": "draft_only", "track": track,
            "frame_sha256": frame_hash, "rows": output,
            "accounting": dict(Counter(row["disposition"] for row in output)),
            "shortfall": {s: policy["allocation"][s] - counts[s] for s in STRATA}}


def write_bundle(out, frame, screening=None):
    """Write new, restricted draft outputs. Publish the manifest last."""
    out = Path(out)
    if screening is not None:
        require(screening["frame_sha256"] == fingerprint(frame), "screening frame mismatch")
    out.mkdir(exist_ok=False)
    payloads = {"frame.json": frame, "exclusions.json": [
        row for row in frame["rows"] if row["disposition"] != "queue"]}
    if screening is not None:
        payloads["screening.json"] = screening
    for name, data in payloads.items():
        (out / name).write_bytes((canonical(data) + "\n").encode("ascii"))
    manifest = {"schema": VERSION, "status": "draft_only",
                "code_sha256": {"preparation": sha256(__file__),
                                "legacy_sampler": sha256(Path(__file__).resolve().parents[2]
                                                        / "scripts/prepare_week6_reserve.py")},
                "outputs": {name: sha256(out / name) for name in payloads}}
    (out / "manifest.json").write_bytes((canonical(manifest) + "\n").encode("ascii"))
    return manifest
