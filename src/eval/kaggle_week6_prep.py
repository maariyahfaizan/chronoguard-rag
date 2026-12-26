"""Verify mounted Week 6 evidence and report aggregate fresh-frame coverage."""
import argparse
from collections import Counter
from contextlib import closing, contextmanager, nullcontext
from datetime import datetime, timedelta, timezone
import gzip
import io
import math
from pathlib import Path
import platform
import sqlite3
import zlib

from src.eval.artifact_hash_policy import checked_file, digest, sha
from src.eval.audit_week6_evidence import YEARS, WINDOWS_SHA256, HashReader, discover, sha256
from src.eval.build_week6_archive_coverage import build_coverage
from src.eval.build_week6_windows import RETENTION_MULTIPLIER, WINDOW_DAYS
from src.eval.index_week6_target_evidence import DDL, DEFAULT_MAX_LINE, ingest, strict_json
from src.eval.integrate_week6_extraction import extraction_windows_for_year
from src.eval.recover_week6_targets_v1 import require, write_json

RECEIPT = "chronoguard-v3-p2-kaggle-shard/v1"
HISTORICAL = "historically_verified_derived_artifact"
PROVISIONAL = "matching_archived_observation"
MISSING = "missing_evidence"
FAILURE = "integrity_failure"
USABLE = {HISTORICAL, PROVISIONAL}
ARCHIVED_SHA = "7546ab523231b96df951d5371f4a7db39e18fff77458b409d06a18a0722d6c97"
OCTOBER_SHA = "99943b9a65aab33fbcdfc2e894aef906dee3cb9835de86354bdca8456c8fa8b6"
MOUNT_BASE = Path("/kaggle/input/datasets/maariyahanjum")
YEAR_FAILURES = (ValueError, OSError, EOFError, zlib.error, sqlite3.Error)
STEP = timedelta(microseconds=1)
MARGIN = timedelta(days=WINDOW_DAYS * RETENTION_MULTIPLIER)


def slug(year):
    suffix = "canonical-v1" if year == 2020 else "v1"
    return f"chronoguard-week6-screening400-{year}-{suffix}"


def pinned_json(path, expected):
    raw = Path(path).read_bytes()
    require(sha(raw) == digest(expected), "reference file SHA-256 mismatch")
    return strict_json(raw)


def merge_intervals(intervals):
    merged = []
    for start, end in sorted(intervals):
        if merged and start - merged[-1][1] <= STEP:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def historical_windows(path):
    raw = Path(path).read_bytes()
    normalized = raw.replace(b"\r\n", b"\n")
    require(sha(normalized) == WINDOWS_SHA256, "canonical LF windows SHA-256 mismatch")
    rows = [strict_json(line) for line in normalized.splitlines()]
    coverage = build_coverage(rows, archive_years=YEARS)
    intervals = {year: merge_intervals(extraction_windows_for_year(rows, coverage, year))
                 for year in YEARS}
    return intervals, {"physical_sha256": sha(raw), "canonical_lf_sha256": WINDOWS_SHA256}


def fresh_output(path, *input_roots):
    path = Path(path).resolve()
    require(all(not path.is_relative_to(Path(root).resolve())
                for root in (*input_roots, Path("/kaggle/input"))),
            "output directory must be outside the input roots")
    path.mkdir(exist_ok=False)
    return path


@contextmanager
def index_representation(item, year, intervals, targets=()):
    """Use the Week 6 target index scanner, retaining SQLite rows for targets only."""
    raw = item["audit_path"].read_bytes()
    require(strict_json(raw) == item["audit"], "audit changed before scan")
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(DDL)
        ingest(db, item["path"], item["audit_path"], item["audit"], set(targets),
               tuple(zip(*intervals)) if intervals else ((), ()), batch_size=50_000,
               max_line_bytes=DEFAULT_MAX_LINE, sidecar_raw=raw, year=year)
        db.row_factory = sqlite3.Row
        fields = ("bytes", "compression", "physical_sha256", "content_sha256",
                  "physical_lines", "records", "sidecar_sha256")
        report = dict(db.execute("SELECT " + ",".join(fields) + " FROM artifacts").fetchone())
        yield db, report


def verify_year(root, year, version, intervals, archived, october=None):
    receipt = {"schema": RECEIPT, "year": year, "dataset": slug(year),
               "declared_kaggle_version": version, "windows_sha256": WINDOWS_SHA256}
    try:
        require(root.resolve() == root.absolute(), "dataset root is a link")
        if not root.exists():
            return {**receipt, "status": MISSING, "reason": "dataset_mount_missing"}
        items = discover([root], years=[year], root_scoped=True)[year]
        original = strict_json(archived["sidecar_json"].encode("utf-8"))
        representations = []
        bases = set()
        if october is not None:
            require(year == 2020 and october["status"] == "PASS" and
                    october["mounted_evidence"] == archived["path"] and
                    october["audit_sha256"] == archived["sidecar_sha256"] and
                    october["windows_sha256"] == WINDOWS_SHA256 and
                    october["passages"] == original["passages"] and
                    october["compressed_sha256"] == original["output_sha256"] and
                    october["uncompressed_sha256"] == archived["content_sha256"],
                    "October verification receipt contradicts archived lineage")
        for item in items:
            require(item["audit"] == original and
                    sha256(item["audit_path"]) == archived["sidecar_sha256"],
                    "extraction audit differs from archived audit")
            with index_representation(item, year, intervals) as (_, report):
                require(report["sidecar_sha256"] == archived["sidecar_sha256"],
                        "scanned audit differs from archived audit")
                require(report["content_sha256"] == archived["content_sha256"],
                        "decoded SHA-256 differs from archived observation")
                if report["compression"] == "gzip":
                    bases.add("original_gzip")
                report.update(path=item["path"].relative_to(root).as_posix(),
                              audit_path=item["audit_path"].relative_to(root).as_posix())
                representations.append(report)
        if october is not None:
            bases.add("october_30_verification_receipt")
        return {**receipt, "status": HISTORICAL if bases else PROVISIONAL,
                "verification_basis": sorted(bases) or ["archived_plain_observation"],
                "archived_manifest_sha256": ARCHIVED_SHA,
                "october_receipt_sha256": OCTOBER_SHA if october is not None else None,
                "original_compressed_sha256": original["output_sha256"],
                "representations": representations}
    except YEAR_FAILURES as exc:
        # Receipt errors expose neither passage text nor IDs from malformed records.
        message = str(exc)
        missing = message.startswith(("Missing extraction audit", "Missing evidence shard"))
        public_reasons = {
            "October verification receipt contradicts archived lineage",
            "extraction audit differs from archived audit", "decoded SHA-256 differs from archived observation",
            "scanned audit differs from archived audit", "compressed-byte checksum mismatch",
            "decompressed-content checksum mismatch", "passage count differs from extraction sidecar",
            "source changed during scan", "sidecar changed during scan",
            "dataset root is a link",
        }
        reason = message if missing or message in public_reasons else "shard_or_lineage_validation_failed"
        return {**receipt, "status": MISSING if missing else FAILURE,
                "reason": reason, "error_type": type(exc).__name__}


def verify(mount_base, windows, archive_path, october_path, versions_path, years, output):
    archive = pinned_json(archive_path, ARCHIVED_SHA)
    october = pinned_json(october_path, OCTOBER_SHA)
    archived = {row["year"]: row for row in archive["artifacts"]}
    versions_raw = Path(versions_path).read_bytes()
    versions = strict_json(versions_raw)
    require(isinstance(versions, dict) and all(
        type(versions.get(str(year))) is int and versions[str(year)] > 0 for year in years),
        "declare the mounted Kaggle version number for each selected year")
    require(len(set(years)) == len(years), "duplicate requested years")
    intervals, windows_binding = historical_windows(windows)
    mount_base = Path(mount_base).resolve()
    out = fresh_output(output, mount_base)
    counts = Counter()
    for year in sorted(years):
        root = mount_base / slug(year)
        receipt = verify_year(root, year, versions[str(year)], intervals[year], archived[year],
                              october if year == 2020 else None)
        write_json(out / f"{year}.json", receipt)
        counts[receipt["status"]] += 1
        print(f"{year} {receipt['status']}", flush=True)
    write_json(out / "summary.json", {
        "schema": RECEIPT, "years": sorted(years), "counts": dict(counts),
        "windows": windows_binding, "versions_sha256": sha(versions_raw),
        "archived_manifest_sha256": ARCHIVED_SHA,
        "october_receipt_sha256": OCTOBER_SHA, "python": platform.python_version(),
        "zlib": zlib.ZLIB_RUNTIME_VERSION,
        "code_sha256": {name: sha256(Path(__file__).with_name(name + ".py")) for name in (
            "kaggle_week6_prep", "audit_week6_evidence", "index_week6_target_evidence",
            "evidence_identity", "integrate_week6_extraction", "build_week6_archive_coverage")},
        "receipts": {str(year): sha256(out / f"{year}.json") for year in sorted(years)},
    })
    return 2 if counts[MISSING] or counts[FAILURE] else int(bool(counts[PROVISIONAL]))


def read_receipt(path, year, expected=None):
    raw = Path(path).read_bytes()
    fingerprint = sha(raw)
    require(expected is None or fingerprint == digest(expected), "annual receipt SHA-256 mismatch")
    receipt = strict_json(raw)
    require(receipt["schema"] == RECEIPT and receipt["year"] == year and
            receipt["dataset"] == slug(year) and receipt["windows_sha256"] == WINDOWS_SHA256 and
            receipt["status"] in USABLE | {MISSING, FAILURE}, "incompatible annual receipt")
    return receipt, fingerprint


def coverage_class(start, end, intervals):
    if any(left <= start and end <= right for left, right in intervals):
        return "fully_covered"
    if any(left <= end and start <= right for left, right in intervals):
        return "partially_covered"
    return "uncovered"


def assess(metadata, expected, intervals, annual):
    groups = {
        "historical_extraction_geometry": YEARS,
        "matching_mounts_including_provisional": [year for year in annual if annual[year] in USABLE],
        "historically_verified_mounts": [year for year in annual if annual[year] == HISTORICAL],
    }
    classes = ("fully_covered", "partially_covered", "uncovered")
    strata = ("recent", "past")
    counts = {}
    ranges = {}
    for name, years in groups.items():
        ranges[name] = merge_intervals(pair for year in years for pair in intervals.get(year, ()))
        counts[name] = {stratum: dict.fromkeys(classes, 0) for stratum in strata}
    with Path(metadata).open("rb") as source:
        hashed = HashReader(source)
        with io.BufferedReader(hashed) as buffered:
            zipped = buffered.peek(2).startswith(b"\x1f\x8b")
            with (gzip.GzipFile(fileobj=buffered) if zipped else nullcontext(buffered)) as stream:
                for number, line in enumerate(stream, 1):
                    try:
                        row = strict_json(line)
                        stratum, seconds = row["recent_or_past"], row["evidence_ts"]
                        require(stratum in strata and type(seconds) in (int, float)
                                and math.isfinite(seconds), "invalid metadata values")
                        center = datetime.fromtimestamp(seconds, tz=timezone.utc)
                        start, end = center - MARGIN, center + MARGIN
                    except (ValueError, TypeError, KeyError, OverflowError, OSError):
                        raise ValueError(f"invalid coverage metadata at line {number}") from None
                    for name, intervals_for_group in ranges.items():
                        counts[name][stratum][coverage_class(start, end, intervals_for_group)] += 1
        require(hashed.digest.hexdigest() == digest(expected), "metadata frame SHA-256 mismatch")
    require(any(sum(row.values()) for row in counts["historical_extraction_geometry"].values()),
            "empty coverage metadata frame")
    for values in counts.values():
        values["all"] = {key: sum(values[s][key] for s in strata) for key in classes}
    return counts


def coverage(windows, receipts, metadata, expected, output):
    intervals, binding = historical_windows(windows)
    receipts = Path(receipts)
    inventory = strict_json((receipts / "summary.json").read_bytes())
    require(inventory["schema"] == RECEIPT and
            inventory["windows"]["canonical_lf_sha256"] == WINDOWS_SHA256,
            "incompatible receipt inventory")
    states, hashes = {}, {}
    for year in YEARS:
        expected_receipt = inventory["receipts"].get(str(year))
        if expected_receipt is not None:
            path = checked_file(receipts, f"{year}.json")
            receipt, fingerprint = read_receipt(path, year, expected_receipt)
            states[year], hashes[str(year)] = receipt["status"], fingerprint
    counts = assess(metadata, expected, intervals, states)
    out = fresh_output(output, receipts)
    write_json(out / "coverage.json", {
        "schema": "chronoguard-v3-p2-aggregate-coverage/v1",
        "windows": binding, "metadata_sha256": expected,
        "window_days_each_side": MARGIN.days, "annual_receipts": hashes,
        "annual_states": {str(y): states.get(y, "not_assessed") for y in YEARS},
        "code_sha256": sha256(__file__), "counts": counts,
    })
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    verification = commands.add_parser("verify")
    verification.add_argument("--mount-base", type=Path, default=MOUNT_BASE)
    verification.add_argument("--archived-manifest", type=Path, required=True)
    verification.add_argument("--october-receipt", type=Path, required=True)
    verification.add_argument("--versions", type=Path, required=True)
    verification.add_argument("--years", nargs="+", type=int, choices=YEARS, default=YEARS)
    assessment = commands.add_parser("coverage")
    assessment.add_argument("--receipts", type=Path, required=True)
    assessment.add_argument("--metadata", type=Path, required=True)
    assessment.add_argument("--metadata-sha256", required=True)
    for command in (verification, assessment):
        command.add_argument("--windows", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "verify":
        return verify(args.mount_base, args.windows, args.archived_manifest, args.october_receipt,
                      args.versions, args.years, args.out)
    return coverage(args.windows, args.receipts, args.metadata, args.metadata_sha256, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
