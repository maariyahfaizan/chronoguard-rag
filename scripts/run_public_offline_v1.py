"""Run the reviewed public subset only. No generic pytest discovery or passthrough."""
from collections import Counter
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "tests/public_offline_v1.json"
PINS = {"pytest": "9.1.1", "pluggy": "1.6.0", "PyYAML": "6.0.3"}


def normalized_nodeid(nodeid):
    # Normalize pytest's filesystem path only. Parameter IDs are opaque text;
    # a backslash there can be part of a test value rather than a path separator.
    path, separator, test_id = nodeid.partition("::")
    return path.replace("\\", "/") + (separator + test_id if separator else "")


def preflight():
    for package, expected in PINS.items():
        try:
            installed = version(package)
        except PackageNotFoundError:
            installed = "missing"
        if installed != expected:
            raise ValueError(f"{package}=={expected} required, found {installed}")
    if not shutil.which("git"):
        raise ValueError("Git is required for the isolated T1 checkout tests")

    from src.eval.artifact_hash_policy import canonical_lf, sha

    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    selectors, expected = [], {}
    for name, spec in plan["selected"].items():
        if not re.fullmatch(r"tests/test_[a-z0-9_]+\.py", name):
            raise ValueError(f"Invalid public module: {name}")
        path = ROOT / name
        if path.resolve() != path or sha(canonical_lf(path.read_bytes())) != spec["lf_sha256"]:
            raise ValueError(f"Review changed test source before inclusion: {name}")
        nodeids = spec.get("nodeids")
        if (not isinstance(nodeids, list) or len(nodeids) != spec["cases"] or
                any(not isinstance(nodeid, str) or not nodeid.startswith(name + "::")
                    for nodeid in nodeids)):
            raise ValueError(f"Invalid independent node identity inventory: {name}")
        expected[name] = spec["cases"]
        if "only" in spec:
            for node in spec["only"]:
                if not re.fullmatch(r"(?:Test\w+::)?test_\w+", node):
                    raise ValueError(f"Invalid selector: {node}")
                selectors.append(name + "::" + node)
        else:
            selectors.append(name)
    if not selectors:
        raise ValueError("Empty public selection")
    for category, records in plan["excluded"].items():
        print(f"Excluded ({category}, static cases): {sum(records.values())}")
    print(f"Required: {sum(expected.values())} cases across {len(expected)} modules; "
          "exact node identities and multiplicities pinned", flush=True)
    return selectors, expected, plan


class RequiredCases:
    def __init__(self, expected, selectors, root, plan):
        self.expected = expected
        self.root = root
        self.selectors = selectors
        self.expected_only = {}
        for selector in selectors:
            path, marker, case = selector.partition("::")
            if marker:
                self.expected_only.setdefault(path, []).append(case)
        self.expected_nodes = Counter(
            nodeid for spec in plan["selected"].values() for nodeid in spec["nodeids"]
        )
        self.collected = Counter()
        self.passed = Counter()
        self.incomplete = Counter()

    def pytest_collection_finish(self, session):
        self.collected = Counter(normalized_nodeid(item.nodeid) for item in session.items)
        actual = Counter()
        invalid = []
        for nodeid in self.collected:
            path, _, test_id = nodeid.partition("::")
            if not test_id or not any(path == name and
                    (name not in self.expected_only or any(
                        test_id == chosen or test_id.startswith(chosen + "[")
                        for chosen in self.expected_only[name]))
                    for name in self.expected):
                invalid.append(nodeid)
            actual[path] += 1
        if (set(actual) != set(self.expected) or invalid or
                self.collected != self.expected_nodes or
                sum(self.collected.values()) != len(session.items)):
            import pytest
            missing = self.expected_nodes - self.collected
            extra = self.collected - self.expected_nodes
            pytest.exit("Public collection identity inventory changed: "
                        f"missing={list(missing.items())[:8]}; extra={list(extra.items())[:8]}; "
                        f"invalid={invalid[:8]}", returncode=2)

    def pytest_runtest_logreport(self, report):
        if report.skipped or hasattr(report, "wasxfail"):
            self.incomplete[normalized_nodeid(report.nodeid)] += 1
        elif report.when == "call" and report.passed:
            self.passed[normalized_nodeid(report.nodeid)] += 1


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto", "urllib.Request"}:
        raise RuntimeError(f"Network action outside public offline scope: {event}")


def main():
    if len(sys.argv) != 1:
        raise SystemExit("This runner accepts no additional selectors or pytest arguments.")
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    sys.dont_write_bytecode = True
    os.environ.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTEST_ADDOPTS="", PYTEST_PLUGINS="",
                      PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    try:
        selectors, expected, plan = preflight()
    except (KeyError, OSError, ValueError) as error:
        print(f"Public preflight blocked: {error}", file=sys.stderr)
        return 2

    sys.addaudithook(offline)
    import pytest

    required = RequiredCases(expected, selectors, ROOT, plan)
    with tempfile.TemporaryDirectory(prefix="cg-public-v1-") as scratch:
        config = Path(scratch) / "pytest.ini"
        config.write_text("[pytest]\n", encoding="utf-8")
        code = pytest.main([
            "-c", str(config), "--rootdir", str(ROOT), "--noconftest",
            "--basetemp", str(config.parent / "cases"), "-p", "no:cacheprovider",
            "-q", "-ra", "--tb=short", *selectors,
        ], plugins=[required])
    if code:
        return int(code)
    if required.incomplete or required.passed != required.expected_nodes:
        print("Incomplete public scope: every required case occurrence must pass; "
              f"passed={sum(required.passed.values())}, skipped={sum(required.incomplete.values())}, "
              f"required={sum(required.expected_nodes.values())}.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
