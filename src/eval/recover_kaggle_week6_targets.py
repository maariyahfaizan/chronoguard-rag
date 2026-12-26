"""Recover only explicit V3 targets from receipt-bound Week 6 passage shards."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import time

from src.eval.artifact_hash_policy import checked_file, digest, sha
from src.eval.audit_week6_evidence import YEARS, WINDOWS_SHA256, sha256, validate_audit
from src.eval.evidence_identity import SCHEMA_VERSION
from src.eval.fresh_streamingqa_preparation_v1 import recovery_records as bind_v3_records
from src.eval.index_week6_target_evidence import peak_memory, strict_json
from src.eval.kaggle_week6_prep import (
    HISTORICAL, MOUNT_BASE, PROVISIONAL, YEAR_FAILURES, fresh_output,
    historical_windows, index_representation, read_receipt, slug,
)
from src.eval.recover_week6_targets_v1 import VERSION, require, target_parent, write_json

SOURCE_KIND = "kaggle_derived_passage_shard"


def validate_cases(cases):
    require(isinstance(cases, list) and cases, "missing cases")
    ids = set()
    for case in cases:
        require(isinstance(case, dict) and set(case) == {"case_id", "target_id", "text_sha256"},
                "invalid case fields")
        case_id = case["case_id"]
        require(isinstance(case_id, str) and case_id and case_id not in ids,
                "invalid or duplicate case ID")
        ids.add(case_id)
        target = case["target_id"]
        parent = target_parent(target)
        require(int(parent[:4]) in YEARS, "unsupported target year")
        if case["text_sha256"] is not None:
            require(target != parent, "reference hash requires a passage ID")
            digest(case["text_sha256"])


def recovery_records(frame, plan_raw, manifest_raw, ledger_raw):
    """Reuse V3's identity checks and retain the derived-source scope in its records."""
    manifest = strict_json(manifest_raw)
    require(manifest.get("source_kind") == SOURCE_KIND, "unexpected recovery source")
    records = bind_v3_records(frame, plan_raw, manifest_raw, ledger_raw)
    for row in strict_json(ledger_raw):
        record = records[row["case_id"]]
        record["status"] = "shard:" + row["status"]
        record["shard_verification"] = row["shard_verification"]
    return records


def technical_checks(record):
    status = record["status"]
    return {"document_recovery": "pending",
            "passage_identity": {"shard:binding_verified": "pass",
                                 "shard:passage_hash_mismatch": "fail"}.get(status, "pending")}


def target_rows(db, cases, year, receipt_status):
    for case in cases:
        target = case["target_id"]
        parent = target_parent(target)
        runs = db.execute("SELECT member_count FROM observations WHERE parent_id=?", (parent,)).fetchall()
        passages = db.execute(
            "SELECT a.pid, v.vid, v.text, v.timestamp FROM aliases a JOIN variants v ON a.pid=v.pid "
            "JOIN occurrences o ON v.vid=o.vid WHERE a.parent_id=? ORDER BY o.line",
            (parent,)).fetchall()
        row = {**case, "year": year, "parent_id": parent, "parent_occurrences": len(runs),
               "shard_verification": receipt_status}
        if not passages:
            row["status"] = "parent_not_found"
        elif len(runs) != 1 or runs[0]["member_count"] != len(passages):
            row["status"] = "ambiguous_parent"
        elif target == parent:
            row["status"] = "parent_observed_only"
            row["observed"] = {
                "timestamp": passages[0]["timestamp"],
                "passages": [{"passage_id": p["pid"], "variant_id": p["vid"],
                              "text_sha256": sha(p["text"])} for p in passages],
            }
        else:
            passage = next((p for p in passages if p["pid"] == target), None)
            if passage is None:
                row["status"] = "passage_not_found"
            else:
                text_hash = sha(passage["text"])
                reference = case["text_sha256"]
                row["status"] = ("no_reference_hash" if reference is None else
                                 "binding_verified" if text_hash == reference else "passage_hash_mismatch")
                row["observed"] = {"variant_id": passage["vid"], "text_sha256": text_hash,
                                   "timestamp": passage["timestamp"]}
                if row["status"] == "binding_verified":
                    row["observed"]["text"] = passage["text"].decode("utf-8")
        yield row


def recover_year(mount_base, receipt, cases, intervals):
    year = receipt["year"]
    root = mount_base / slug(year)
    require(root.resolve() == root, "dataset root resolves outside its declared mount")
    spec = min(receipt["representations"], key=lambda r: (r["compression"] != "plain", r["path"]))
    path = checked_file(root, spec["path"])
    sidecar = checked_file(root, spec["audit_path"])
    raw = sidecar.read_bytes()
    require(sha(raw) == spec["sidecar_sha256"] and path.stat().st_size == spec["bytes"],
            "mounted evidence differs from verification receipt")
    audit = strict_json(raw)
    validate_audit(audit, year, WINDOWS_SHA256)
    require(audit["output_sha256"] == receipt["original_compressed_sha256"],
            "receipt and audit disagree on original gzip")
    item = {"path": path, "audit_path": sidecar, "audit": audit}
    targets = {target_parent(case["target_id"]) for case in cases}
    with index_representation(item, year, intervals, targets) as (db, report):
        require(all(spec[key] == value for key, value in report.items()),
                "rescanned bytes or counts differ from verification receipt")
        return list(target_rows(db, cases, year, receipt["status"]))


def run(mount_base, windows, receipt_root, plan_path, output, *, allow_provisional=False):
    mount_base, receipt_root = Path(mount_base).resolve(), Path(receipt_root).resolve()
    raw_plan = Path(plan_path).read_bytes()
    plan = strict_json(raw_plan)
    require(isinstance(plan, dict) and set(plan) == {"receipts", "cases"} and
            isinstance(plan["receipts"], dict), "invalid shard recovery plan")
    validate_cases(plan["cases"])
    for year, spec in plan["receipts"].items():
        require(year in {str(y) for y in YEARS} and isinstance(spec, dict) and
                set(spec) == {"path", "sha256"}, "invalid annual receipt binding")
        digest(spec["sha256"])
    intervals, windows_binding = historical_windows(windows)
    out = fresh_output(output, mount_base, receipt_root)
    ledger, inputs, failures, scan_seconds = [], {}, [], {}
    by_year = defaultdict(list)
    for case in plan["cases"]:
        by_year[int(case["target_id"][:4])].append(case)
    started = time.perf_counter()
    for year, cases in sorted(by_year.items()):
        scan_started = time.perf_counter()
        try:
            spec = plan["receipts"].get(str(year))
            status = "receipt_not_declared"
            if spec:
                receipt, fingerprint = read_receipt(checked_file(receipt_root, spec["path"]),
                                                  year, spec["sha256"])
                status = receipt["status"]
                inputs[str(year)] = {"sha256": fingerprint, "status": status,
                                     "dataset": receipt["dataset"]}
                if status == HISTORICAL or (status == PROVISIONAL and allow_provisional):
                    ledger.extend(recover_year(mount_base, receipt, cases, intervals[year]))
                    scan_seconds[str(year)] = time.perf_counter() - scan_started
                    continue
            ledger.extend({**case, "year": year, "status": "archive_not_declared",
                           "shard_verification": status} for case in cases)
        except (KeyError, TypeError, *YEAR_FAILURES) as exc:
            failures.append({"stage": f"shard:{year}", "error_type": type(exc).__name__,
                             "message": "receipt or shard revalidation failed"})
    if failures:
        ledger.clear()
    ledger.sort(key=lambda row: (row["year"], row["case_id"]))
    write_json(out / "ledger.json", ledger)
    write_json(out / "failures.json", failures + [
        {"case_id": row["case_id"], "status": row["status"]}
        for row in ledger if row["status"] != "binding_verified"])
    write_json(out / "measurements.json", {
        "elapsed_seconds": time.perf_counter() - started, "peak_process_rss_bytes": peak_memory(),
        "verified_scan_seconds": scan_seconds, "ledger_status_counts": dict(Counter(r["status"] for r in ledger)),
    })
    write_json(out / "manifest.json", {
        "schema": VERSION, "mode": "recover", "source_kind": SOURCE_KIND,
        "state": "failed" if failures else "complete", "plan_sha256": sha(raw_plan),
        "verified_inputs": inputs, "windows": windows_binding, "prepend_date": False,
        "allow_provisional": allow_provisional, "identity_schema": SCHEMA_VERSION,
        "code_sha256": {name: sha256(Path(__file__).with_name(name + ".py")) for name in (
            "recover_kaggle_week6_targets", "kaggle_week6_prep", "recover_week6_targets_v1",
            "index_week6_target_evidence", "evidence_identity")},
        "outputs": {name: sha256(out / name) for name in ("ledger.json", "failures.json")},
    })
    return 2 if failures else int(any(row["status"] != "binding_verified" for row in ledger))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mount-base", type=Path, default=MOUNT_BASE)
    parser.add_argument("--windows", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--allow-provisional", action="store_true")
    args = parser.parse_args()
    return run(args.mount_base, args.windows, args.receipts, args.plan, args.out,
               allow_provisional=args.allow_provisional)


if __name__ == "__main__":
    raise SystemExit(main())
