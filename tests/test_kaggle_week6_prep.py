import gzip
from datetime import datetime, timezone

import pytest

from src.eval import fresh_streamingqa_preparation_v1 as fresh
from src.eval import kaggle_week6_prep as prep
from src.eval import recover_kaggle_week6_targets as recovery
from src.eval.artifact_hash_policy import sha
from src.eval.audit_week6_evidence import KEYS_MD5, PARSER, WINDOWS_SHA256
from src.eval.index_week6_target_evidence import canonical, strict_json
from src.eval.recover_week6_targets_v1 import write_json


def dt(value):
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


def mounted(tmp_path, year=2020, *, compression="plain", rows=None):
    base = tmp_path / "mounts"
    root = base / prep.slug(year)
    folder = root / "week6_2015_backup" if year == 2015 else root
    parent = f"{year}0615000000000000\x00\x01" + "a" * 64 + "\x00\x01"
    record = {"doc_id": parent + "_0", "timestamp": dt(f"{year}-06-15").isoformat(), "text": "café"}
    records = [record] if rows is None else [dict(record, **row) for row in rows]
    decoded = "".join(canonical(record) + "\n" for record in records).encode()
    zipped = gzip.compress(decoded, mtime=0)
    path = folder / f"{year}.jsonl" / f".{year}.attempt1.jsonl.gz.tmp"
    path.parent.mkdir(parents=True)
    path.write_bytes(zipped if compression == "gzip" else decoded)
    audit_path = folder / f"{year}.audit.json"
    audit = {"year": year, "status": "complete", "passages": len(records),
             "archive_url": f"https://data.statmt.org/news-crawl/doc/en/news-docs.{year}.en.filtered.gz",
             "windows_sha256": WINDOWS_SHA256, "sorting_keys_md5": KEYS_MD5,
             "deepmind_extraction_sha256": "b" * 64, "output_sha256": sha(zipped),
             "prepend_date": False, "parser": PARSER}
    write_json(audit_path, audit)
    archived = {"path": str(path), "sidecar_json": canonical(audit),
                "content_sha256": sha(decoded), "sidecar_sha256": sha(audit_path.read_bytes())}
    october = {"status": "PASS", "mounted_evidence": str(path),
               "audit_sha256": archived["sidecar_sha256"], "windows_sha256": WINDOWS_SHA256,
               "passages": len(records), "compressed_sha256": sha(zipped),
               "uncompressed_sha256": sha(decoded)}
    intervals = [(dt(f"{year}-06-01"), dt(f"{year}-07-01"))]
    return base, path, audit_path, archived, october, intervals, parent


@pytest.mark.parametrize(("year", "compression", "use_october", "status"), [
    (2015, "plain", False, prep.PROVISIONAL),
    (2020, "plain", True, prep.HISTORICAL),
    (2019, "gzip", False, prep.HISTORICAL),
])
def test_verification_representations(tmp_path, year, compression, use_october, status):
    base, path, audit, archived, october, intervals, _ = mounted(tmp_path, year, compression=compression)
    before = path.read_bytes(), audit.read_bytes()
    root = base / prep.slug(year)
    receipt = prep.verify_year(root, year, 2, intervals, archived, october if use_october else None)
    assert receipt["status"] == status
    assert receipt["representations"][0]["path"] == path.relative_to(root).as_posix()
    assert receipt["representations"][0]["compression"] == compression
    assert receipt["representations"][0]["content_sha256"] == archived["content_sha256"]
    assert (path.read_bytes(), audit.read_bytes()) == before


def test_reference_disagreement_and_missing_and_truncated(tmp_path):
    base, path, audit, archived, october, intervals, _ = mounted(tmp_path, compression="gzip")
    root = base / prep.slug(2020)
    assert prep.verify_year(root, 2020, 1, intervals, archived,
                            dict(october, uncompressed_sha256="f" * 64))["status"] == prep.FAILURE
    path.write_bytes(path.read_bytes()[:-6])
    assert prep.verify_year(root, 2020, 1, intervals, archived)["status"] == prep.FAILURE
    path.unlink()
    assert prep.verify_year(root, 2020, 1, intervals, archived)["status"] == prep.MISSING
    assert prep.verify_year(base / prep.slug(2008), 2008, 1, intervals, archived)["status"] == prep.MISSING


def test_multiple_representations_must_agree(tmp_path):
    base, path, _, archived, _, intervals, _ = mounted(tmp_path, compression="gzip")
    root = base / prep.slug(2020)
    # Preserve the nested staging member and supply a sibling representation.
    plain = root / ".2020.jsonl"
    plain.write_bytes(gzip.decompress(path.read_bytes()))
    assert len(prep.verify_year(root, 2020, 1, intervals, archived)["representations"]) == 2
    plain.write_bytes(plain.read_bytes().replace(b"caf", b"bar"))
    assert prep.verify_year(root, 2020, 1, intervals, archived)["status"] == prep.FAILURE


def test_recovery_rebinds_bytes_and_integrates_with_v3(tmp_path, monkeypatch):
    base, path, _, archived, october, intervals, parent = mounted(tmp_path)
    receipt = prep.verify_year(base / prep.slug(2020), 2020, 3, intervals, archived, october)
    receipt_root = tmp_path / "receipts"
    receipt_root.mkdir()
    receipt_path = receipt_root / "2020.json"
    write_json(receipt_path, receipt)
    different_parent = parent.replace("a" * 64, "c" * 64)
    requests = [("binding", parent + "_0", sha("café".encode())),
                ("observe", parent, None), ("unbound", parent + "_0", None),
                ("absent", different_parent, None), ("mismatch", parent + "_0", "a" * 64),
                ("absent_passage", parent + "_1", None)]
    cases = [{"case_id": case, "target_id": target, "text_sha256": ref} for case, target, ref in requests]
    plan = tmp_path / "plan.json"
    write_json(plan, {"receipts": {"2020": {"path": receipt_path.name,
                                           "sha256": sha(receipt_path.read_bytes())}}, "cases": cases})
    monkeypatch.setattr(recovery, "historical_windows", lambda _: ({2020: intervals}, {}))
    output = tmp_path / "run"
    assert recovery.run(base, None, receipt_root, plan, output) == 1
    manifest, raw_ledger = [(output / name).read_bytes() for name in ("manifest.json", "ledger.json")]
    frame = {"rows": [{"qa_id": case, "target_id": target, "disposition": "queue"}
                      for case, target, _ in requests]}
    assert fresh.recovery_records(frame, plan.read_bytes(), manifest, raw_ledger)["binding"]["status"] == "binding_verified"
    records = recovery.recovery_records(frame, plan.read_bytes(), manifest, raw_ledger)
    assert {key: row["status"] for key, row in records.items()} == {
        "binding": "shard:binding_verified", "observe": "shard:parent_observed_only",
        "unbound": "shard:no_reference_hash", "absent": "shard:parent_not_found",
        "mismatch": "shard:passage_hash_mismatch", "absent_passage": "shard:passage_not_found",
    }
    assert recovery.technical_checks(records["binding"]) == {"document_recovery": "pending",
                                                            "passage_identity": "pass"}
    assert fresh.technical_checks(records["binding"])["document_recovery"] == "pending"
    ledger = {row["case_id"]: row for row in strict_json(raw_ledger)}
    assert ledger["binding"]["observed"]["text"] == "café"
    assert "text" not in ledger["unbound"]["observed"]
    assert "document_text_sha256" not in ledger["observe"]["observed"]
    changed = path.read_bytes().replace(b"caf", b"bar")
    path.write_bytes(changed)
    failed = tmp_path / "failed"
    assert recovery.run(base, None, receipt_root, plan, failed) == 2
    assert strict_json((failed / "ledger.json").read_bytes()) == []


def test_provisional_gate_and_ambiguous_parent(tmp_path, monkeypatch):
    base, _, _, archived, _, intervals, parent = mounted(tmp_path, rows=[{}, {"text": "other"}])
    receipt = prep.verify_year(base / prep.slug(2020), 2020, 1, intervals, archived)
    receipt_path = tmp_path / "2020.json"
    write_json(receipt_path, receipt)
    plan = tmp_path / "plan.json"
    write_json(plan, {"receipts": {"2020": {"path": receipt_path.name,
                                           "sha256": sha(receipt_path.read_bytes())}},
                      "cases": [{"case_id": "x", "target_id": parent + "_0",
                                 "text_sha256": sha("café".encode())}]})
    monkeypatch.setattr(recovery, "historical_windows", lambda _: ({2020: intervals}, {}))
    refs, runs = tmp_path / "receipts", tmp_path / "runs"
    refs.mkdir()
    runs.mkdir()
    receipt_path.rename(refs / receipt_path.name)
    assert recovery.run(base, None, refs, plan, runs / "closed") == 1
    assert recovery.run(base, None, refs, plan, runs / "opted", allow_provisional=True) == 1
    for name, status in [("closed", "archive_not_declared"), ("opted", "ambiguous_parent")]:
        row, = strict_json((runs / name / "ledger.json").read_bytes())
        assert row["status"] == status
        assert "observed" not in row


def test_aggregate_coverage_preserves_year_edges_and_privacy(tmp_path):
    intervals = {
        2019: [(dt("2019-10-01"), dt("2020-01-01") - prep.STEP)],
        2020: [(dt("2020-01-01"), dt("2020-03-15"))],
    }
    rows = [{"qa_id": "must-not-export", "evidence_ts": dt(day).timestamp(), "recent_or_past": stratum}
            for day, stratum in [("2020-01-01", "recent"), ("2020-03-15", "recent"), ("2018-01-01", "past")]]
    path = tmp_path / "frame"
    path.write_bytes(gzip.compress("".join(canonical(row) + "\n" for row in rows).encode()))
    expected = sha(path.read_bytes())
    annual = {2019: prep.PROVISIONAL, 2020: prep.HISTORICAL}
    counts = prep.assess(path, expected, intervals, annual)
    assert counts["historical_extraction_geometry"]["all"] == {
        "fully_covered": 1, "partially_covered": 1, "uncovered": 1}
    assert counts["matching_mounts_including_provisional"]["recent"]["fully_covered"] == 1
    assert counts["historically_verified_mounts"]["recent"]["partially_covered"] == 2
    assert "must-not-export" not in canonical(counts)
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        prep.assess(path, "f" * 64, intervals, annual)
