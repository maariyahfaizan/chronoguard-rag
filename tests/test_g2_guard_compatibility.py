"""G2 compatibility only. Install each historical boundary in a disposable child."""
import hashlib
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / "requirements.g2-compat-v1.txt"
EXPECTED = {"pytest": "9.1.1", "pluggy": "1.6.0"}
BASE = "src/eval/no_execution_boundary.py"
EXPORT = "src/eval/rq3_export_boundary.py"
LAUNCHERS = {
    3: "scripts/run_g2_i3_no_execution_tests.py",
    **{i: f"scripts/validate_g2_i{i}_no_execution.py" for i in range(4, 8)},
}


def check_environment():
    pins = PINS.read_text(encoding="utf-8").splitlines()
    if pins != [f"{name}=={v}" for name, v in EXPECTED.items()]:
        raise pytest.UsageError(f"Unexpected G2 compatibility specification: {pins!r}")
    for name, expected in EXPECTED.items():
        try:
            actual = version(name)
        except PackageNotFoundError:
            actual = "missing"
        if actual != expected:
            raise pytest.UsageError(
                f"G2 compatibility v1 requires {name}=={expected}, found {actual}. "
                "Use a separate environment as described in docs/g2_guard_compatibility.md."
            )


# Fail during collection, before installing any guard or starting any test.
check_environment()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def historical_bindings():
    paths = {BASE, EXPORT, *LAUNCHERS.values()}
    for stage, launcher in LAUNCHERS.items():
        inventory = ROOT / f"audits/g2_i{stage}_v1/source_inventory.json"
        records = json.loads(inventory.read_bytes())
        for name in [BASE, launcher] + ([EXPORT] if stage >= 4 else []):
            assert digest(ROOT / name) == records[name], (inventory, name)
    for revision in (1, 2, 3):
        inventory = ROOT / f"docs/supervisor_review/g4_submission_v{revision}/source_inventory.json"
        records = json.loads(inventory.read_bytes())["baseline_files"]
        for name in paths:
            assert digest(ROOT / name) == records[name]["sha256"], (inventory, name)


@pytest.fixture(scope="module", autouse=True)
def preserve_reviewed_files():
    historical_bindings()
    files = {ROOT / name for name in (
        BASE, EXPORT, *LAUNCHERS.values(), ".gitattributes", "requirements.txt",
        "requirements.local.txt", "requirements.local.lock.txt",
        "src/eval/artifact_hash_policy.py", "scripts/verify_historical_hash_compatibility.py",
        "tests/test_artifact_hash_policy.py", "docs/cross_platform_hash_policy.md",
    )}
    for pattern in ("audits/g2_i*_v1/*", "docs/supervisor_review/g4_submission_v*/*"):
        files.update(p for p in ROOT.glob(pattern) if p.is_file())
    before = {p: digest(p) for p in files}
    parent_profile = sys.getprofile()
    yield
    assert sys.getprofile() is parent_profile
    assert before == {p: digest(p) for p in files}
    historical_bindings()


# Only the child imports the historical code. No cleanup can uninstall audit hooks.
BOOT = """
import sys
import types
sys.path.insert(0, sys.argv[1])
from src.eval.no_execution_boundary import ExecutionBlocked
if sys.argv[2] == "base":
    from src.eval.no_execution_boundary import install
else:
    from src.eval.rq3_export_boundary import install
guard = install()
assert guard.report()["profile_active"]
assert sys.meta_path[0] is guard
assert "pytest" not in sys.modules and "pluggy" not in sys.modules
"""


def child(tmp_path, boundary, program, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTEST_")}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTEST_ADDOPTS="", PYTEST_PLUGINS="")
    return subprocess.run(
        [sys.executable, "-I", "-B", "-c", BOOT + program, str(ROOT), boundary, *args],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60,
    )


@pytest.mark.parametrize("boundary", ["base", "export"])
def test_guarded_pytest_lifecycle(tmp_path, boundary):
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (tmp_path / "conftest.py").write_text("raise AssertionError('unexpected conftest')\n")
    (tmp_path / "test_inert.py").write_text("""
import pytest
import sys

@pytest.fixture
def inert():
    sys._g2_check("fixture_setup")
    yield 42
    sys._g2_check("fixture_teardown")

def test_inert(inert):
    sys._g2_check("body")
    assert inert == 42
""", encoding="utf-8")
    result = child(tmp_path, boundary, """
import os
assert os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
import pytest, pluggy
assert (pytest.__version__, pluggy.__version__) == ("9.1.1", "1.6.0")
stages = []

def check(stage):
    assert guard.report()["profile_active"]
    stages.append(stage)

sys._g2_check = check

class Health:
    def pytest_runtest_setup(self, item):
        check("setup")
    def pytest_runtest_teardown(self, item):
        check("teardown")

check("before")
code = pytest.main(["-c", "pytest.ini", "--rootdir", ".", "--noconftest",
                    "-p", "no:cacheprovider", "--maxfail=1", "--basetemp", "cases",
                    "-q", "test_inert.py"], plugins=[Health()])
check("after")
assert code == 0
assert sorted(stages) == sorted(["before", "setup", "fixture_setup", "body",
                                 "teardown", "fixture_teardown", "after"])
assert not any(guard.denied.values())
assert not guard.report().get("blocked_backend_modules_loaded", [])
print("SESSION_VERIFIED")
""")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "SESSION_VERIFIED" in result.stdout


@pytest.mark.parametrize("boundary", ["base", "export"])
def test_expected_probes_rearm_and_keep_other_guards(tmp_path, boundary):
    result = child(tmp_path, boundary, """
operations = ["retrieval", "generation", "attack", "network", "process"]
if sys.argv[2] == "export":
    operations.extend(["judge", "statistics"])
for op in operations:
    key = "network_or_process" if op in ("network", "process") else "calls"
    before = guard.denied[key]
    try:
        guard.probe(op)
    except ExecutionBlocked:
        assert guard.denied[key] == before + 1
        assert guard.report()["profile_active"]
    else:
        raise AssertionError("probe not denied: " + op)

# Exercise the installed finder directly. Never import a real backend, even on failure.
modules = ["transformers", "torch", "src.retrieval.inert", "src.generation.generate"]
if sys.argv[2] == "export":
    modules.extend(["src.eval.answer_judge_v2", "src.eval.synthetic_analysis"])
for name in modules:
    try:
        sys.meta_path[0].find_spec(name)
    except ExecutionBlocked as exc:
        assert str(exc) == "prohibited module import: " + name
    else:
        raise AssertionError("finder accepted " + name)
assert guard.denied["imports"] == len(modules)
assert guard.denied["network_or_process"] == 2
assert guard.report()["profile_active"]
print("PROBES_VERIFIED")
""")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PROBES_VERIFIED" in result.stdout


COMMON = (
    "retrieve_best", "encode_texts", "rerank", "load_model", "from_pretrained",
    "generate_answer", "apply_attack", "_apply_future_date", "_apply_fabricated_fresh",
    "_apply_stale_evidence", "_apply_unseen_helper", "_apply_defaults",
)
EXTENDED = ("judge_answer", "factorial_effects", "paired_difference")


@pytest.mark.parametrize("boundary", ["base", "export"])
def test_pytest_stops_at_first_unexpected_denial(tmp_path, boundary):
    # pytest catches test exceptions. Check the launchers' fail-fast and health pattern
    # as well as the uncaught process-level denials tested below.
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (tmp_path / "test_stop.py").write_text("""
def _apply_defaults():
    print("BODY_ENTERED", flush=True)

def test_first():
    _apply_defaults()

def test_never():
    print("SECOND_TEST_RAN", flush=True)
""", encoding="utf-8")
    result = child(tmp_path, boundary, """
import pytest

class Health:
    def pytest_runtest_setup(self, item):
        assert guard.report()["profile_active"]
    def pytest_runtest_teardown(self, item):
        if not guard.report()["profile_active"]:
            raise RuntimeError("BOUNDARY_LOST")

raise SystemExit(pytest.main(["-c", "pytest.ini", "--rootdir", ".", "--noconftest",
                             "-p", "no:cacheprovider", "--maxfail=1", "--basetemp", "cases",
                             "-q", "-s", "--tb=line", "test_stop.py"], plugins=[Health()]))
""")
    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "prohibited call before body execution: _apply_defaults" in output
    assert "BOUNDARY_LOST" in output
    assert "BODY_ENTERED" not in output and "SECOND_TEST_RAN" not in output


@pytest.mark.parametrize("boundary,name", [
    (guard, name) for guard in ("base", "export") for name in COMMON
] + [("export", name) for name in EXTENDED])
def test_unexpected_denial_is_fatal_before_body(tmp_path, boundary, name):
    # One process per denial. No catch, rearming, retry or execution after a profile error.
    result = child(tmp_path, boundary, """
def sentinel():
    print("BODY_ENTERED", flush=True)

target = types.FunctionType(sentinel.__code__.replace(co_name=sys.argv[3]), globals())
print("ARMED", flush=True)
target()
print("CONTINUED_AFTER_CALL", flush=True)
""", name)
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.splitlines() == ["ARMED"]
    assert result.stderr.rstrip().endswith(
        "ExecutionBlocked: prohibited call before body execution: " + name
    ), result.stderr
