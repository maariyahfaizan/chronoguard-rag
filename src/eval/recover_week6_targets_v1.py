"""Offline target recovery from explicitly pinned WMT inputs."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import gzip
from importlib.metadata import version
import io
import os
from pathlib import Path
import platform
import time
import zlib

from src.eval import evidence_identity as identity
from src.eval.artifact_hash_policy import checked_file, digest, sha
from src.eval.audit_week6_evidence import HashReader
from src.eval.index_week6_target_evidence import (
    PID, canonical, parent_id, peak_memory, strict_json,
)
from src.eval.run_week6_wmt_trial import load_official_extraction, sha256


VERSION = "chronoguard-w6-target-recovery/v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def target_parent(target_id):
    match = PID.fullmatch(target_id) if isinstance(target_id, str) else None
    return parent_id(match[1] if match else target_id)


def load_plan(raw, *, recovery):
    plan = strict_json(raw)
    require(isinstance(plan, dict) and set(plan) ==
            {"parser", "keys", "archives", "cases"}, "invalid plan fields")
    require(isinstance(plan["archives"], dict) and plan["archives"],
            "declare at least one archive")
    for year in plan["archives"]:
        require(year in {str(y) for y in range(2008, 2021)}, "invalid archive year")
    specs = [plan["parser"], plan["keys"], *plan["archives"].values()]
    for spec in specs:
        require(isinstance(spec, dict) and set(spec) == {"path", "bytes", "sha256"}
                and type(spec["bytes"]) is int and spec["bytes"] > 0,
                "invalid input binding")
        digest(spec["sha256"])
    require(isinstance(plan["cases"], list) and (plan["cases"] or not recovery), "missing cases")
    ids = set()
    for case in plan["cases"]:
        require(isinstance(case, dict) and set(case) ==
                {"case_id", "target_id", "text_sha256"}, "invalid case fields")
        qid = case["case_id"]
        require(isinstance(qid, str) and qid and qid not in ids, "invalid or duplicate case ID")
        ids.add(qid)
        target = case["target_id"]
        parent = target_parent(target)
        require(parent[:4] in {str(y) for y in range(2008, 2021)}, "unsupported target year")
        if case["text_sha256"] is not None:
            require(target != parent, "reference hash requires a passage ID")
            digest(case["text_sha256"])
    return plan


def pinned_path(root, spec):
    path = checked_file(root, spec["path"])
    require(path.stat().st_size == spec["bytes"], f"size mismatch: {spec['path']}")
    return path


def scan_gzip(path, spec, consume):
    """Hash compressed bytes while the consumer reads through gzip EOF."""
    with path.open("rb") as source:
        hashed = HashReader(source)
        with io.BufferedReader(hashed) as buffered:
            result = consume(buffered)
        require(hashed.digest.hexdigest() == spec["sha256"],
                f"SHA-256 mismatch: {spec['path']}")
    return result


def drain(buffered):
    with gzip.GzipFile(fileobj=buffered) as stream:
        while stream.read(1024 * 1024):
            pass


def project_keys(buffered, targets):
    with gzip.GzipFile(fileobj=buffered) as stream:
        return {key for line in stream if (key := line.strip().decode("utf-8")) in targets}


def recover_year(parser, buffered, keys, cases, year):
    by_parent = defaultdict(list)
    for case in cases:
        by_parent[target_parent(case["target_id"])].append(case)
    accepted_keys = set(by_parent) & keys
    key_bytes = gzip.compress("".join(key + "\n" for key in sorted(accepted_keys)).encode(), mtime=0)
    counts = defaultdict(int)
    recovered = {}
    parent_only = {}
    for doc in parser.get_deduplicated_wmt_docs([buffered], io.BytesIO(key_bytes)):
        parent = parent_id(doc.sorting_key)
        when = datetime.fromtimestamp(doc.publication_ts, tz=timezone.utc)
        require(parent in accepted_keys and when.year == int(year) and
                when.strftime("%Y%m%d") == parent[:8], "target document identity/date mismatch")
        counts[parent] += 1
        if counts[parent] > 1:
            continue
        wanted = {case["target_id"] for case in by_parent[parent]}
        document_hash = sha(doc.text)
        if parent in wanted:
            parent_only[parent] = {"timestamp": when.isoformat(), "document_text_sha256": document_hash,
                                   "passages": []}
        for ordinal, passage in enumerate(parser.get_wmt_passages_from_docs([doc], prepend_date=False)):
            require(passage.id == f"{parent}_{ordinal}", "passage identity/order mismatch")
            record = identity.EvidenceRecord(passage.id, passage.text, when.isoformat())
            if parent in parent_only:
                parent_only[parent]["passages"].append({
                    "passage_id": passage.id, "variant_id": identity.variant_id(record),
                    "text_sha256": sha(record.text)})
            if passage.id in wanted:
                recovered[passage.id] = {
                    "variant_id": identity.variant_id(record),
                    "text_sha256": sha(record.text), "text": record.text.decode("utf-8"),
                    "timestamp": record.timestamp, "document_text_sha256": document_hash,
                }
    for case in cases:
        pid = case["target_id"]
        parent = target_parent(pid)
        passage = recovered.get(pid)
        if parent not in keys:
            status = "not_in_official_keys"
        elif counts[parent] > 1:
            status = "ambiguous_parent"
        elif not counts[parent]:
            status = "parent_not_found"
        elif pid == parent:
            status = "parent_observed_only"
        elif passage is None:
            status = "passage_not_found"
        elif case["text_sha256"] is None:
            status = "no_reference_hash"
        elif case["text_sha256"] != passage["text_sha256"]:
            status = "passage_hash_mismatch"
        else:
            status = "binding_verified"
        row = {**case, "year": int(year), "parent_id": parent, "status": status,
               "parent_occurrences": counts[parent]}
        if passage and counts[parent] == 1:
            row["observed"] = {k: v for k, v in passage.items()
                               if k != "text" or status == "binding_verified"}
        elif status == "parent_observed_only":
            row["observed"] = parent_only[parent]
        yield row


def write_json(path, value):
    with path.open("xb") as stream:
        stream.write((canonical(value) + "\n").encode("ascii"))


def run(mode, root, plan_path, out):
    require(mode in {"check", "recover"}, "invalid mode")
    root = Path(root).resolve(strict=True)
    out = Path(out).resolve()
    require(out != root and root not in out.parents, "output must be outside input root")
    out.mkdir(exist_ok=False)
    started, cpu_started = time.perf_counter(), time.process_time()
    ledger, inputs, failures = [], {}, []
    scan_seconds = {}
    stage, plan_hash, parser = "plan", None, None
    try:
        raw = Path(plan_path).read_bytes()
        plan_hash = sha(raw)
        plan = load_plan(raw, recovery=mode == "recover")
        stage = "parser"
        parser_path = pinned_path(root, plan["parser"])
        require(sha256(parser_path) == plan["parser"]["sha256"], "parser SHA-256 mismatch")
        inputs["parser"] = plan["parser"]
        stage = "keys"
        scan_started = time.perf_counter()
        targets = {target_parent(c["target_id"]) for c in plan["cases"]}
        keys = scan_gzip(pinned_path(root, plan["keys"]), plan["keys"],
                         lambda stream: project_keys(stream, targets))
        inputs["keys"] = plan["keys"]
        scan_seconds[stage] = time.perf_counter() - scan_started
        stage = "parser_load"
        parser = load_official_extraction(parser_path) if mode == "recover" else None
        for year, spec in sorted(plan["archives"].items()):
            stage = f"archive:{year}"
            scan_started = time.perf_counter()
            cases = sorted((c for c in plan["cases"] if c["target_id"].startswith(year)),
                           key=lambda c: c["case_id"])
            path = pinned_path(root, spec)
            if parser and cases:
                rows = scan_gzip(path, spec, lambda stream:
                                 list(recover_year(parser, stream, keys, cases, year)))
                ledger.extend(rows)
            else:
                scan_gzip(path, spec, drain)
            inputs[stage] = spec
            scan_seconds[stage] = time.perf_counter() - scan_started
        if mode == "recover":
            for case in plan["cases"]:
                if case["target_id"][:4] not in plan["archives"]:
                    ledger.append({**case, "year": int(case["target_id"][:4]),
                                   "status": "archive_not_declared"})
    except (OSError, ValueError, EOFError, zlib.error, ImportError, KeyboardInterrupt) as exc:
        failures.append({"stage": stage, "error_type": type(exc).__name__, "message": str(exc)})
        ledger.clear()

    ledger.sort(key=lambda row: (row["year"], row["case_id"]))
    write_json(out / "ledger.json", ledger)
    write_json(out / "failures.json", failures + [
        {"case_id": row["case_id"], "status": row["status"]}
        for row in ledger if row["status"] != "binding_verified"])
    manifest = {
        "schema": VERSION, "mode": mode, "state": "failed" if failures else "complete",
        "plan_sha256": plan_hash, "verified_inputs": inputs, "prepend_date": False,
        "identity_schema": identity.SCHEMA_VERSION, "python": platform.python_version(),
        "zlib": zlib.ZLIB_RUNTIME_VERSION,
        "pytz": version("pytz") if parser is not None else None,
        "code_sha256": {name: sha256(Path(__file__).with_name(name + ".py")) for name in (
            "recover_week6_targets_v1", "artifact_hash_policy", "audit_week6_evidence",
            "index_week6_target_evidence", "evidence_identity", "run_week6_wmt_trial")},
        "outputs": {name: sha256(out / name) for name in ("ledger.json", "failures.json")},
    }
    temporary = out / "manifest.json.tmp"
    write_json(temporary, manifest)
    write_json(out / "measurements.json", {
        "elapsed_seconds": time.perf_counter() - started, "peak_process_rss_bytes": peak_memory(),
        "cpu_seconds": time.process_time() - cpu_started, "verified_scan_seconds": scan_seconds,
        "verified_gzip_bytes": sum(spec["bytes"] for key, spec in inputs.items() if key != "parser"),
        "final_output_bytes_excluding_measurements": sum(p.stat().st_size for p in out.iterdir()),
    })
    os.replace(temporary, out / "manifest.json")
    if failures:
        return 2
    return int(any(row["status"] != "binding_verified" for row in ledger))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("check", "recover"))
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--plan", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    return run(args.mode, args.root, args.plan, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
