"""Synthetic, offline compatibility tests. All writes stay in pytest's temp tree."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from scripts.verify_historical_hash_compatibility import parse_manifest
from src.eval.artifact_hash_policy import Entry, PolicyError, canonical_lf, verify


CLI = Path(__file__).resolve().parents[1] / "scripts/verify_historical_hash_compatibility.py"
LF = "alpha\nβeta\n".encode()
CRLF = LF.replace(b"\n", b"\r\n")
MIXED = LF.replace(b"\n", b"\r\n", 1)


def h(b):
    return hashlib.sha256(b).hexdigest()


def source():
    return dict(path="x.py", artifact_role="source_text", verification_policy="canonical_lf",
                raw_sha256=h(CRLF), raw_size_bytes=len(CRLF), canonical_lf_sha256=h(LF),
                line_endings="CRLF", canonicalization="crlf_to_lf_only", encoding="utf-8")


def parsed(row):
    return parse_manifest(json.dumps({"schema_version": 2, "files": [row]}).encode())[0][0]


def cli(root, *names):
    result = subprocess.run([sys.executable, "-B", str(CLI), "--root", str(root), *names],
                            capture_output=True, text=True)
    assert not result.stderr
    return result.returncode, [json.loads(line) for line in result.stdout.splitlines()]


@pytest.mark.parametrize("original", [LF, CRLF, MIXED])
def test_exact_and_mutation(tmp_path, original):
    file = tmp_path / "x.py"
    entry = Entry("x.py", h(original), len(original))
    file.write_bytes(original)
    assert verify(tmp_path, entry).status == "RAW_MATCH"
    file.write_bytes(original.replace(b"alpha", b"Alpha"))
    assert verify(tmp_path, entry).status == "CONTENT_MISMATCH"


@pytest.mark.parametrize("old,new", [(LF, CRLF), (CRLF, LF), (LF, MIXED)])
def test_reconstruction_is_only_diagnostic(tmp_path, old, new):
    file = tmp_path / "x.csv"
    file.write_bytes(new)
    r = verify(tmp_path, Entry("x.csv", h(old), len(old)))
    assert r.status == "EOL_EQUIVALENT_ONLY"
    assert not r.raw_match and not r.policy_match
    assert r.detail == ("LF" if old == LF else "CRLF")
    assert verify(tmp_path, Entry("x.csv", h(old), 999)).status == "CONTENT_MISMATCH"
    assert file.read_bytes() == new


def test_mixed_requires_provenance_and_matching_lf(tmp_path):
    f = tmp_path / "x.csv"
    f.write_bytes(LF)
    row = dict(path=f.name, artifact_role="sealed_output", verification_policy="exact_bytes",
               raw_size_bytes=len(MIXED), raw_sha256=h(MIXED),
               canonical_lf_sha256=h(LF), line_endings="mixed")
    entry = parsed(row)
    assert verify(tmp_path, Entry(f.name, h(MIXED))).status == "CONTENT_MISMATCH"
    assert verify(tmp_path, Entry(f.name, h(MIXED), lf=h(LF))).status == "CONTENT_MISMATCH"
    assert verify(tmp_path, entry).status == "MIXED_EOL_UNRECOVERED"
    f.write_bytes(CRLF)
    assert verify(tmp_path, entry).status == "MIXED_EOL_UNRECOVERED"
    f.write_bytes(CRLF + b"extra")
    assert verify(tmp_path, entry).status == "CONTENT_MISMATCH"
    f.write_bytes(MIXED)
    assert verify(tmp_path, entry).status == "RAW_MATCH"


@pytest.mark.parametrize("data", [LF + b"\n", LF[:-1], LF + b" ", LF.replace(b"\n", b" \n"),
                                  b"\xef\xbb\xbf" + LF, LF.replace(b"\n", b"\r"),
                                  "alpha\nγeta\n".encode(), b"changed\r\n"])
def test_only_crlf_changes(tmp_path, data):
    (tmp_path / "x.py").write_bytes(data)
    assert verify(tmp_path, parsed(source())).status == "CONTENT_MISMATCH"
    assert canonical_lf(b"a\rb\r\n") == b"a\rb\n"


@pytest.mark.parametrize("data", [b"\xff", b"\x00\n", b"text\x01"])
def test_binary(tmp_path, data):
    (tmp_path / "x.py").write_bytes(data)
    assert verify(tmp_path, parsed(source())).status == "POLICY_ERROR"
    assert verify(tmp_path, Entry("x.py", h(data))).status == "RAW_MATCH"


@pytest.mark.parametrize("changes", [
    {"verification_policy": "automatic"}, {"artifact_role": "sealed_output"},
    {"canonicalization": "strip"}, {"raw_sha256": "bad"}, {"raw_size_bytes": True},
    {"raw_size_bytes": -1}, {"encoding": "latin-1"}, {"line_endings": "guess"},
    {"canonical_lf_sha256": None}, {"allow_fallback": True},
])
def test_invalid_policy(changes):
    with pytest.raises(PolicyError):
        parsed({**source(), **changes})


@pytest.mark.parametrize("path", ["", ".", "..", "/abs", "a/../x", "./x", "a//b", "x/",
                                  "C:relative", "D:/x", r"\\server\share", r"a\b", "x:stream",
                                  "NUL.txt", "COM1", ".git/config", "x. ", "bad\x00file"])
def test_unsafe_paths(path):
    with pytest.raises(PolicyError):
        Entry(path, h(LF))


@pytest.mark.parametrize("bad", [
    b"{}", b"[]", b'{"x":"a","x":"b"}', b'{"schema_version":3,"files":[]}',
    b'{"schema_version":2,"files":[]}', b'{"files":[null],"file_count":1}',
    b'{"x":NaN}', b'{"x":null}', b'{"verification_policy":"loose"}',
])
def test_invalid_json_or_schema(tmp_path, bad):
    (tmp_path / "bad.json").write_bytes(bad)
    code, reports = cli(tmp_path, "bad.json")
    assert code == 2 and reports[0]["diagnostics"] == {"POLICY_ERROR": 1}


def test_duplicate_case_alias():
    with pytest.raises(PolicyError):
        parse_manifest(json.dumps({"x.py": h(LF), "X.py": h(CRLF)}).encode())


def test_canonical_requires_source_even_through_library():
    with pytest.raises(PolicyError):
        Entry("sealed.csv", h(CRLF), policy="canonical_lf", lf=h(LF))


def test_exact_versioned_seal_and_impossible_provenance(tmp_path):
    row = dict(path="sealed.json", artifact_role="sealed_output",
               verification_policy="exact_bytes", raw_sha256=h(CRLF), raw_size_bytes=len(CRLF))
    (tmp_path / "sealed.json").write_bytes(LF)
    result = verify(tmp_path, parsed(row))
    assert result.status == "EOL_EQUIVALENT_ONLY" and not result.policy_match
    row.update(line_endings="mixed", canonical_lf_sha256=h(LF))
    assert verify(tmp_path, parsed(row)).status == "POLICY_ERROR"


def test_legacy_policy_injection(tmp_path):
    doc = dict(file_count=1, verification_policy="canonical_lf",
               files=[dict(path="x.py", size_bytes=len(CRLF), sha256=h(CRLF))])
    with pytest.raises(PolicyError):
        parse_manifest(json.dumps(doc).encode())


def test_cli_root_and_missing(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (tmp_path / "outside").write_bytes(LF)
    (root / "bad").write_text(json.dumps({"../outside": h(LF)}))
    (root / "missing").write_text(json.dumps({"absent": h(LF)}))
    code, results = cli(root, "../outside", "bad", "missing")
    assert code == 2
    assert [list(r["diagnostics"]) for r in results] == [
        ["POLICY_ERROR"], ["POLICY_ERROR"], ["MISSING"]]
    assert cli(root, "missing")[0] == 1


def test_link_escape(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "other"
    outside.mkdir()
    (outside / "x").write_bytes(LF)
    link = root / "link"
    if os.name == "nt":
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(outside)],
                       check=True, capture_output=True)
    else:
        link.symlink_to(outside, target_is_directory=True)
    assert verify(root, Entry("link/x", h(LF))).status == "POLICY_ERROR"
    assert cli(root, "link/x")[0] == 2


def test_cli_conflicting_inventories(tmp_path):
    (tmp_path / "x.py").write_bytes(LF)
    for name, expected in (("lf", LF), ("crlf", CRLF)):
        (tmp_path / name).write_text(json.dumps({"x.py": h(expected)}))
    (tmp_path / "v2").write_text(json.dumps({"schema_version": 2, **source()}))
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    code, reports = cli(tmp_path, "lf", "crlf", "v2")
    assert code == 1
    assert [r["strict_pass"] for r in reports] == [True, False, False]
    assert [r["policy_pass"] for r in reports] == [True, False, True]
    assert [list(r["diagnostics"]) for r in reports] == [
        ["RAW_MATCH"], ["EOL_EQUIVALENT_ONLY"], ["CANONICAL_LF_MATCH"]]
    assert cli(tmp_path, "v2")[0] == 1
    assert cli(tmp_path, "lf")[0] == 0
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
    (tmp_path / "x.py").write_bytes(CRLF)
    assert cli(tmp_path, "v2")[0] == 0
    assert verify(tmp_path, parsed({**source(), "line_endings": "LF"})).status == "POLICY_ERROR"


def test_candidate_content_change(tmp_path):
    old = b"*.jsonl text eol=lf\r\n"
    (tmp_path / ".gitattributes").write_bytes(canonical_lf(old) + b"/sealed -text\n")
    record = dict(path=".gitattributes", sha256=h(old), bytes=len(old), git_state="tracked",
                  lf_sha256=h(canonical_lf(old)), role="context")
    manifest = {"schema": "chronoguard.p0_a9.review_candidate.v1", "files": [record]}
    entry = parse_manifest(json.dumps(manifest).encode())[0][0]
    assert verify(tmp_path, entry).status == "CONTENT_MISMATCH"


def test_external_root_never_followed(tmp_path):
    row = dict(path="x", bytes=len(LF), sha256=h(LF), root="repository")
    doc = dict(schema_version="chronoguard-sampling-preparation/p0-c1-v1",
               inputs={"a": row, "b": row, "external": {**row, "root": "recovered"}})
    (tmp_path / "x").write_bytes(LF)
    (tmp_path / "inventory").write_text(json.dumps(doc))
    assert cli(tmp_path, "inventory")[0] == 2
    code, reports = cli(tmp_path, "--repository-inputs", "inventory")
    assert code == 0 and reports[0]["entries"] == 1
    assert reports[0]["excluded_external_references"] == 1


@pytest.mark.skipif(not shutil.which("git"), reason="Git unavailable")
@pytest.mark.parametrize("mode", ["true", "false", "input"])
def test_isolated_git_checkout(tmp_path, mode):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_ATTR_NOSYSTEM="1",
               HOME=str(tmp_path), XDG_CONFIG_HOME=str(tmp_path))

    def git(*args):
        return subprocess.check_output(["git", "-c", "core.autocrlf=" + mode, *args],
                                       cwd=tmp_path, env=env, stderr=subprocess.PIPE)

    git("init", "-q")
    (tmp_path / ".gitattributes").write_bytes(b"lf text eol=lf\ncrlf text eol=crlf\nsafe -text\n")
    fixtures = {"lf": CRLF, "crlf": LF, "safe": MIXED, "default": LF}
    for name, data in fixtures.items():
        (tmp_path / name).write_bytes(data)
    git("add", "--", ".gitattributes", *fixtures)
    git("checkout-index", "--force", "--prefix=out/", "--", *fixtures)
    for name in fixtures:
        assert git("show", ":" + name) == (MIXED if name == "safe" else LF)
        output = (tmp_path / "out" / name).read_bytes()
        expected = {"lf": LF, "crlf": CRLF, "safe": MIXED,
                    "default": CRLF if mode == "true" else LF}
        assert output == expected[name]
        result = verify(tmp_path / "out", Entry(name, h(expected[name])))
        assert result.raw_match
