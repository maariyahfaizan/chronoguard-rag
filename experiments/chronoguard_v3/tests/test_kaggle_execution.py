"""Run all three shipped notebook templates on a fictional isolated input."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from zipfile import ZipFile

import pytest

from experiments.chronoguard_v3 import build_kaggle_execution_package as builder
from experiments.chronoguard_v3 import experimental_preflight as fixture
from experiments.chronoguard_v3 import kaggle_execution as execution
from experiments.chronoguard_v3.kaggle_workload import budget


@pytest.fixture(scope="module")
def package(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("kaggle-templates")
    preflight = tmp / "preflight"
    fixture.run(preflight, scope=fixture.SCOPE)
    archive = tmp / "templates.zip"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(builder, "PREFLIGHT_SHA", execution.file_sha(preflight / "manifest.json"))
        builder.build(preflight, archive)
    destination = tmp / "attached-input"
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        bundle.extractall(destination)
    return destination


def run(package, database, phase, **kwargs):
    path = package / "fixture_plan.json"
    return execution.run_phase(phase, scope=fixture.SCOPE, plan=path,
                               plan_sha256=execution.file_sha(path), checkpoint=database, **kwargs)


def ledger(database, table="completed"):
    with closing(sqlite3.connect(database)) as db:
        return db.execute(f"SELECT * FROM {table} ORDER BY trial, stage, attempt").fetchall()


def notebook(package, root, phase, *, restore=None, digest=None, limit=None, name="snapshot.sqlite"):
    path = next(package.glob(f"*_{phase}.ipynb"))
    cells = ["".join(cell["source"]) for cell in json.loads(path.read_bytes())["cells"]
             if cell["cell_type"] == "code"]
    # Execute the notebook's exact phase, restore and export cells in a fresh process.
    # The setup cell gets the local equivalents of Kaggle's mounts.
    prefix = cells[0] + (
        f"\nPACKAGE=Path({str(package)!r})\nWORK=Path({str(root)!r})"
        f"\nRESTORE_FROM={repr(str(restore)) if restore else 'None'}"
        f"\nRESTORE_SHA256={digest!r}\nMAX_NEW_STAGES={limit!r}\nEXPORT_NAME={name!r}\n")
    check = "\nassert not ({'torch', 'transformers', 'bitsandbytes'} & set(sys.modules))\n"
    proc = subprocess.run([sys.executable, "-B", "-I", "-c", "\n".join([prefix, *cells[1:], check])],
                          cwd=root.parent, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return root / name


def test_exact_notebook_cells_resume_in_fresh_sessions(package, tmp_path):
    first = notebook(package, tmp_path / "interrupted", "attacks", limit=7)
    assert len(ledger(first)) == 7
    with pytest.raises(ValueError, match="snapshot digest"):
        execution.restore(first, tmp_path / "bad.sqlite", "0" * 64)
    assert not (tmp_path / "bad.sqlite").exists()
    resumed = notebook(package, tmp_path / "resumed", "attacks",
                       restore=first, digest=execution.file_sha(first))
    assert set(ledger(first)) < set(ledger(resumed))
    defended = notebook(package, tmp_path / "defended", "defense",
                         restore=resumed, digest=execution.file_sha(resumed))
    scored = notebook(package, tmp_path / "scored", "scoring",
                       restore=defended, digest=execution.file_sha(defended))
    clean = tmp_path / "clean.sqlite"
    for phase in execution.PHASES:
        result = run(package, clean, phase)
        assert result["phase_complete"]
    assert ledger(scored) == ledger(clean)
    assert result["checkpoint_receipts"] == dict.fromkeys(execution.STAGES, 100)
    assert result["outcomes"]["MISSING"] and result["outcomes"]["NEEDS_REVIEW"]
    records = {(trial, stage): json.loads(raw)["data"] for trial, stage, _, raw, _ in ledger(clean)}
    reused = [data for (_, stage), data in records.items()
              if stage == "generation" and data["reused_from_trial"]]
    assert len(reused) == 6
    for record in reused:
        assert record["output"] == records[record["reused_from_trial"], "generation"]["output"]
    for (_, stage), data in records.items():
        if stage == "scoring" and data["outcome"] in {"MISSING", "NEEDS_REVIEW"}:
            assert data["resolved"] is False


def test_inflight_interruption_and_recorded_failure(package, tmp_path, monkeypatch):
    database = tmp_path / "checkpoint.sqlite"

    def interrupt(trial, stage):
        if stage == "generation":
            raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        run(package, database, "attacks", before_commit=interrupt)
    committed = ledger(database)
    assert len(committed) == 1 and committed[0][1] == "retrieval"
    original = execution._perform

    def fail(db, row, stage):
        if row["trial_id"] == committed[0][0] and stage == "generation":
            raise OSError("input text must stay outside the failure record")
        return original(db, row, stage)

    monkeypatch.setattr(execution, "_perform", fail)
    assert not run(package, database, "attacks")["phase_complete"]
    failure = ledger(database, "failures")
    assert len(failure) == 1 and b"input text" not in failure[0][3]
    assert run(package, database, "attacks")["recorded_failures"] == 1
    monkeypatch.setattr(execution, "_perform", original)
    assert run(package, database, "attacks", retry=True)["phase_complete"]
    assert ledger(database, "failures") == failure
    assert (committed[0][0], "generation", 2) in [row[:3] for row in ledger(database)]
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("UPDATE completed SET payload=?", (b"{}",))
    with pytest.raises(ValueError, match="receipt integrity"):
        run(package, database, "attacks")


def test_scope_order_and_plan_binding(package, tmp_path):
    database = tmp_path / "checkpoint.sqlite"
    with pytest.raises(ValueError, match="live execution"):
        execution.run_phase("attacks", scope="LIVE", plan=tmp_path / "unreadable",
                            plan_sha256="", checkpoint=database)
    assert not database.exists()
    with pytest.raises(ValueError, match="attack sources"):
        run(package, database, "defense")
    with pytest.raises(ValueError, match="before scoring"):
        run(package, database, "scoring")
    altered = tmp_path / "different-plan.json"
    altered.write_bytes((package / "fixture_plan.json").read_bytes() + b" ")
    with pytest.raises(ValueError, match="different bound execution plan"):
        execution.run_phase("attacks", scope=fixture.SCOPE, plan=altered,
                            plan_sha256=execution.file_sha(altered), checkpoint=database)


def test_workload():
    result = budget()
    assert result["broad_fixture_records"] == 10500
    assert result["broad_fixture_mock_generation_receipts"] == 10350
    assert result["narrow_logical_score_slots"] == 2550
    middle = result["scenarios"][1]
    assert middle["stages"]["generation"]["initial_units"] == (2400, 2550)
    assert middle["stages"]["generation"]["extra_attempts"] == [120, 128]
    assert middle["total_gpu_hours"] == [5.987, 6.645]
