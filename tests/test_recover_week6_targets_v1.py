"""Exercise the official parser on fictional WMT rows only."""
import base64
import gzip
import json
from pathlib import Path
import shutil

import pytest

from src.eval.artifact_hash_policy import sha
from src.eval.recover_week6_targets_v1 import run


def document(day, text):
    encoded = base64.b64encode(text)
    key = day + "000000000000\x00\x01" + sha(encoded) + "\x00\x01"
    return key, day.encode() + b"\t" + encoded + b"\t" + encoded + b"\n"


def binding(path):
    data = path.read_bytes()
    return {"path": path.name, "bytes": len(data), "sha256": sha(data)}


@pytest.fixture
def inputs(tmp_path):
    source = Path(__file__).resolve().parents[1] / "third_party/streamingqa/extraction.py"
    if not source.is_file():
        pytest.skip("restore the official StreamingQA parser for this integration suite")
    root = tmp_path / "input"
    root.mkdir()
    parser = root / "extraction.py"
    shutil.copyfile(source, parser)
    archives, cases, keys = {}, [], []
    for year in ("2008", "2020"):
        key, record = document(year + "0102", b"Fictional council met. The outcome was blue.")
        _, unrelated = document(year + "0103", b"Unrelated fictional item.")
        archive = root / f"{year}.gz"
        archive.write_bytes(gzip.compress(unrelated + record, mtime=0))
        archives[year] = binding(archive)
        keys.append(key)
        cases.append({"case_id": "fiction-" + year, "target_id": key + "_0",
                      "text_sha256": sha(b"Fictional council met. The outcome was blue.")})
    key_file = root / "keys.gz"
    key_file.write_bytes(gzip.compress(("\n".join(keys) + "\n").encode(), mtime=0))
    return root, {"parser": binding(parser), "keys": binding(key_file),
                  "archives": archives, "cases": cases}


def execute(tmp_path, inputs, name, mode="recover"):
    root, plan = inputs
    plan_path = tmp_path / (name + ".json")
    plan_path.write_bytes(json.dumps(plan).encode())
    out = tmp_path / name
    return run(mode, root, plan_path, out), out


def read(out, name):
    return json.loads((out / name).read_bytes())


def test_two_year_replay_and_check(tmp_path, inputs):
    code, checked = execute(tmp_path, inputs, "check", "check")
    assert code == 0 and read(checked, "ledger.json") == []
    first, a = execute(tmp_path, inputs, "a")
    second, b = execute(tmp_path, inputs, "b")
    assert first == second == 0
    for name in ("manifest.json", "ledger.json", "failures.json"):
        assert (a / name).read_bytes() == (b / name).read_bytes()
    assert [row["status"] for row in read(a, "ledger.json")] == ["binding_verified"] * 2
    assert read(a, "measurements.json")["peak_process_rss_bytes"] > 0
    assert read(a, "measurements.json")["verified_gzip_bytes"] > 0
    with pytest.raises(FileExistsError):
        execute(tmp_path, inputs, "a")


@pytest.mark.parametrize("defect", ["missing", "wrong_hash", "bad_gzip"])
def test_integrity_failure_disallows_partial_ledger(tmp_path, inputs, defect):
    root, plan = inputs
    archive = root / "2020.gz"
    if defect == "missing":
        archive.unlink()
    elif defect == "wrong_hash":
        plan["archives"]["2020"]["sha256"] = "0" * 64
    else:
        archive.write_bytes(archive.read_bytes()[:-2])
        plan["archives"]["2020"] = binding(archive)
    code, out = execute(tmp_path, inputs, "failure")
    assert code == 2
    assert read(out, "manifest.json")["state"] == "failed"
    assert read(out, "ledger.json") == []
    assert read(out, "failures.json")[0]["stage"] == "archive:2020"


def test_ambiguous_and_mismatched_targets(tmp_path, inputs):
    root, plan = inputs
    archive = root / "2020.gz"
    data = gzip.decompress(archive.read_bytes())
    archive.write_bytes(gzip.compress(data + data, mtime=0))
    plan["archives"]["2020"] = binding(archive)
    plan["cases"][0]["text_sha256"] = "0" * 64
    code, out = execute(tmp_path, inputs, "unresolved")
    assert code == 1
    rows = read(out, "ledger.json")
    assert [row["status"] for row in rows] == ["passage_hash_mismatch", "ambiguous_parent"]
    assert "text" not in rows[0]["observed"] and "observed" not in rows[1]


def test_unavailable_year_and_missing_reference(tmp_path, inputs):
    _, plan = inputs
    del plan["archives"]["2020"]
    plan["cases"][0]["text_sha256"] = None
    code, out = execute(tmp_path, inputs, "shortage")
    assert code == 1
    assert [row["status"] for row in read(out, "ledger.json")] == [
        "no_reference_hash", "archive_not_declared"]


def test_parent_only_observation_is_not_a_passage_binding(tmp_path, inputs):
    _, plan = inputs
    case = plan["cases"][0]
    case["target_id"] = case["target_id"].removesuffix("_0")
    case["text_sha256"] = None
    code, out = execute(tmp_path, inputs, "parent")
    assert code == 1
    row = read(out, "ledger.json")[0]
    assert row["status"] == "parent_observed_only"
    assert row["observed"]["passages"][0]["passage_id"] == case["target_id"] + "_0"
