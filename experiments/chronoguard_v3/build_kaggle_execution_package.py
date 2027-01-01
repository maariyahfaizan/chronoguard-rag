"""Build a ZIP from code, documentation and a pinned fictional receipt subset."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from experiments.chronoguard_v3.kaggle_execution import PHASES, VERSION, file_sha
from experiments.chronoguard_v3.kaggle_workload import budget


ROOT = Path(__file__).resolve().parents[2]
PREFLIGHT_SHA = "fe7f97e0d10f88fce0a8824c107149aa17072d6ddb89e72ffc748788739a069d"
SOURCE_FILES = """
configs/model_revisions.yaml
configs/streamingqa_eval_config.yaml
requirements.txt
experiments/chronoguard_v3/condition_registry.json
experiments/chronoguard_v3/construction_preflight.py
experiments/chronoguard_v3/defense_fixtures.py
experiments/chronoguard_v3/experimental_fixture_backend.py
experiments/chronoguard_v3/experimental_preflight.py
experiments/chronoguard_v3/experimental_tables.py
experiments/chronoguard_v3/kaggle_execution.py
experiments/chronoguard_v3/kaggle_workload.py
experiments/chronoguard_v3/synthetic_construction_run.py
experiments/chronoguard_v3/tec_v0_1.py
experiments/chronoguard_v3/workload_plan.py
scripts/prepare_week6_reserve.py
src/eval/artifact_hash_policy.py
src/eval/audit_week6_evidence.py
src/eval/build_week6_archive_coverage.py
src/eval/build_week6_windows.py
src/eval/canonical_analysis_input.py
src/eval/chunk_streamingqa_pools_v2.py
src/eval/config_loader.py
src/eval/evidence_identity.py
src/eval/extract_week6_evidence.py
src/eval/fresh_streamingqa_preparation_v1.py
src/eval/index_week6_target_evidence.py
src/eval/integrate_week6_extraction.py
src/eval/judge_outcome_adapter.py
src/eval/kaggle_week6_prep.py
src/eval/metrics.py
src/eval/paired_binary_planning.py
src/eval/recover_kaggle_week6_targets.py
src/eval/recover_week6_targets_v1.py
src/eval/request_context_traces.py
src/eval/revised_synthetic_analysis.py
src/eval/rq3_analysis_export.py
src/eval/run_week6_wmt_trial.py
src/eval/streamingqa_v2_experiment.py
src/eval/streamingqa_v2_persistence.py
src/eval/synthetic_analysis.py
src/eval/week4_v2_schema.py
src/generation/generate.py
src/retrieval/bm25.py
src/retrieval/dense.py
src/retrieval/hybrid.py
src/retrieval/reranker.py
""".split()


def fixture_plan(path):
    if file_sha(path / "manifest.json") != PREFLIGHT_SHA:
        raise ValueError("unexpected fictional preflight manifest")
    manifest = json.loads((path / "manifest.json").read_bytes())
    for name in ("plan.json", "trials.jsonl"):
        if file_sha(path / name) != manifest["outputs"][name]:
            raise ValueError(f"invalid fictional input: {name}")
    with (path / "trials.jsonl").open(encoding="utf-8") as stream:
        trials = [json.loads(line) for line in stream]
    # Keep complete fictional grids for both unresolved outcome paths.
    defended = {row["question_id"] for row in trials if row["defense"] == "F0"}
    questions = {next(row["question_id"] for row in trials if row["question_id"] in defended
                      and row["mock_output"]["outcome"] == outcome)
                 for outcome in ("MISSING", "NEEDS_REVIEW")}
    return {"version": VERSION, "scope": manifest["scope"], "fixture_permit": manifest["fixture_permit"],
            "preflight_plan": json.loads((path / "plan.json").read_bytes()),
            "trial_source_sha256": manifest["outputs"]["trials.jsonl"],
            "trials": [row for row in trials if row["question_id"] in questions]}


def notebook(phase, digest):
    cells = [{"cell_type": "markdown", "metadata": {},
              "source": [f"# V3 {phase.capitalize()} fixture\n",
                         "Keep this notebook private. Set Accelerator to None and Internet to Off. "
                         "Follow README.md in the attached package. Live dispatch is disabled."]}]

    def code(source):
        cells.append({"cell_type": "code", "execution_count": None, "metadata": {},
                      "outputs": [], "source": source.strip().splitlines(keepends=True)})

    code(f"""
from hashlib import file_digest
from pathlib import Path
import json
import sys

PACKAGE = Path("/kaggle/input/v3-kaggle-execution-v1")
WORK = Path("/kaggle/working")
RESTORE_FROM = None  # Set to a Path in the attached private checkpoint input.
RESTORE_SHA256 = None  # Enter the separately retained digest for that file.
EXPORT_NAME = "{phase}-snapshot-001.sqlite"
MAX_NEW_STAGES = None  # Set a positive stage limit to checkpoint between chunks.
RETRY_FAILED = False
SCOPE = "SYNTHETIC_ONLY"
PLAN_SHA256 = "{digest}"
""")
    code("""
if SCOPE != "SYNTHETIC_ONLY":
    raise RuntimeError("Live execution is unavailable")
digests = {}
for line in (PACKAGE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
    expected, relative = line.split("  ", 1)
    with (PACKAGE / relative).open("rb") as stream:
        digests[relative] = file_digest(stream, "sha256").hexdigest()
        if digests[relative] != expected:
            raise ValueError(f"Package digest mismatch: {relative}")
if digests.get("fixture_plan.json") != PLAN_SHA256:
    raise ValueError("Unexpected fixture plan")
plan = json.loads((PACKAGE / "fixture_plan.json").read_bytes())
if any(digests.get(name) != digest for name, digest in plan["code_sha256"].items()):
    raise ValueError("Fixture plan does not bind this code and configuration")
sys.path.insert(0, str(PACKAGE / "code"))
from experiments.chronoguard_v3.kaggle_execution import restore, run_phase, snapshot

WORK.mkdir(exist_ok=True)
checkpoint = WORK / "v3-fixture.sqlite"
if RESTORE_FROM is not None:
    restore(RESTORE_FROM, checkpoint, RESTORE_SHA256)
""")
    code(f"""
report = run_phase("{phase}", scope=SCOPE, plan=PACKAGE / "fixture_plan.json",
                   plan_sha256=PLAN_SHA256, checkpoint=checkpoint,
                   retry=RETRY_FAILED, max_new_stages=MAX_NEW_STAGES)
print(report)
""")
    code("""
destination = WORK / EXPORT_NAME
print("Private handoff file:", destination)
print("SHA-256:", snapshot(checkpoint, destination))
""")
    for i, cell in enumerate(cells):
        cell["id"] = f"{phase}-{i}"
    return {"nbformat": 4, "nbformat_minor": 5, "cells": cells,
            "metadata": {"kernelspec": {"display_name": "Python 3",
                                       "language": "python", "name": "python3"}}}


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode()


def build(preflight, destination):
    files = {f"code/{name}": (ROOT / name).read_bytes() for name in SOURCE_FILES}
    files["README.md"] = (ROOT / "docs/supervisor_review/v3/kaggle_experimental_execution.md").read_bytes()
    files["workload.json"] = json_bytes(budget())
    plan = fixture_plan(preflight)
    plan["code_sha256"] = {name: sha256(data).hexdigest() for name, data in files.items()
                           if name.startswith("code/")}
    files["fixture_plan.json"] = json_bytes(plan)
    digest = sha256(files["fixture_plan.json"]).hexdigest()
    for i, phase in enumerate(PHASES, 1):
        files[f"{i:02d}_{phase}.ipynb"] = json_bytes(notebook(phase, digest))
    manifest = "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items()))
    files["SHA256SUMS"] = manifest.encode()
    with ZipFile(destination, "x", compression=ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            archive.writestr(ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preflight", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.preflight, args.destination)
