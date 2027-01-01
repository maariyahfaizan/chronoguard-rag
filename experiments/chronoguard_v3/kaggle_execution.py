"""Offline Kaggle orchestration for the existing fictional preflight receipts."""
from collections import Counter
from contextlib import closing
from hashlib import file_digest
from pathlib import Path
from shutil import copyfileobj
import sqlite3

from experiments.chronoguard_v3 import experimental_fixture_backend as mock
from experiments.chronoguard_v3 import experimental_preflight as fixture
from src.eval.artifact_hash_policy import sha
from src.eval.fresh_streamingqa_preparation_v1 import fingerprint, require
from src.eval.index_week6_target_evidence import canonical, strict_json


VERSION = "chronoguard-v3-kaggle-execution/v1"
PHASES = ("attacks", "defense", "scoring")
STAGES = ("retrieval", "generation", "scoring")
IDENTITY = ("trial_id", "dataset", "track", "question_id", "question_component",
            "source_case_sha256", "system", "condition", "defense", "config_digest",
            "model_revision")
SCHEMA = """
CREATE TABLE IF NOT EXISTS binding (plan_sha256 TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS completed (
    trial TEXT, stage TEXT, attempt INTEGER, payload BLOB, digest TEXT,
    PRIMARY KEY (trial, stage)
);
CREATE TABLE IF NOT EXISTS failures (
    trial TEXT, stage TEXT, attempt INTEGER, payload BLOB, digest TEXT,
    PRIMARY KEY (trial, stage, attempt)
);
"""


def file_sha(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load_plan(path, expected_sha256):
    raw = Path(path).read_bytes()
    require(sha(raw) == expected_sha256, "fixture plan digest mismatch")
    plan = strict_json(raw)
    require(plan["version"] == VERSION and plan["scope"] == fixture.SCOPE,
            "only the fictional Kaggle plan is admitted")
    fixture.authorize(plan["scope"], plan["fixture_permit"], plan["preflight_plan"])
    rows = {}
    for row in plan["trials"]:
        require(row["dataset"] == "fictional-track-a" and row["track"] == "A"
                and row["question_id"].startswith("synthetic-stat-fictional-")
                and row["model_revision"] == "fictional-generator-v1",
                "nonfictional trial identity")
        key = row["trial_id"]
        require(key not in rows and key == fingerprint(
            [row["question_id"], row["system"], row["condition"], row["defense"]]),
            "duplicate or invalid trial identity")
        fixture.verify_visibility(row)
        rows[key] = row
    require(bool(rows), "empty fixture plan")
    for row in rows.values():
        source = row["reused_from_trial"]
        if source is None:
            require(row["defense"] != "F0", "missing F0 lineage")
            continue
        require(row["defense"] == "F0" and source in rows and rows[source]["defense"] is None
                and all(rows[source][field] == row[field] for field in (
                    "question_id", "question_component", "source_case_sha256", "system",
                    "condition", "config_digest", "model_revision")), "invalid F0 lineage")
    return rows


def _receipt(row, stage, data):
    return {"identity": {key: row[key] for key in IDENTITY}, "stage": stage,
            "request_sha256": row["visibility_receipt"]["request_sha256"], "data": data}


def _get(db, trial, stage):
    item = db.execute("SELECT payload FROM completed WHERE trial=? AND stage=?",
                      (trial, stage)).fetchone()
    return None if item is None else strict_json(item[0])


def _verify(db, plan_digest, rows):
    require(db.execute("PRAGMA quick_check").fetchone() == ("ok",)
            and db.execute("SELECT plan_sha256 FROM binding").fetchall() == [(plan_digest,)],
            "invalid database or different bound execution plan")
    for table in ("completed", "failures"):
        for trial, stage, attempt, raw, digest in db.execute(
                f"SELECT trial, stage, attempt, payload, digest FROM {table}"):
            require(trial in rows and stage in STAGES and attempt > 0 and sha(raw) == digest,
                    "checkpoint receipt integrity failure")
            data = strict_json(raw)
            require(data == _receipt(rows[trial], stage, data["data"]), "checkpoint binding failure")
    for trial, stage, attempt in db.execute("SELECT trial, stage, attempt FROM completed"):
        previous = STAGES.index(stage) - 1
        require(previous < 0 or _get(db, trial, STAGES[previous]) is not None,
                "missing upstream stage receipt")
        if stage == "generation" and rows[trial]["reused_from_trial"]:
            source = rows[trial]["reused_from_trial"]
            require(_get(db, source, "generation") is not None, "missing reuse source")
        failed_attempts = db.execute(
            "SELECT COUNT(*), MAX(attempt) FROM failures WHERE trial=? AND stage=?",
            (trial, stage)).fetchone()
        require(failed_attempts == (attempt - 1, attempt - 1 or None), "invalid attempt lineage")


def _perform(db, row, stage):
    key = row["trial_id"]
    if stage == "retrieval":
        # Replay the existing instrumented retrieval result including fixed-context arms.
        fields = ("visibility_receipt", "retrieval_stages", "defense_trace", "assigned_dates",
                  "target_occurrence", "selection", "rank", "generator_visibility")
        return {field: row[field] for field in fields if field in row}
    if stage == "generation":
        view = _get(db, key, "retrieval")["data"]["visibility_receipt"]
        source = row["reused_from_trial"]
        output = {key: value for key, value in row["mock_output"].items() if key != "outcome"}
        if source:
            parent = _get(db, source, "generation")
            require(parent is not None, "complete the attack source before F0")
            reference = {"mock_output": parent["data"]["output"],
                         "visibility_receipt": _get(db, source, "retrieval")["data"]["visibility_receipt"]}
            require(fixture.reuse_output(reference, view) == output, "reused answer differs")
            output = dict(reference["mock_output"])
        require(output["request_sha256"] == view["request_sha256"], "unbound mock answer")
        return {"output": output, "reused_from_trial": source}
    generated = _get(db, key, "generation")
    answer = generated["data"]["output"]["mock_answer"]
    label = "MISSING" if answer is None else mock.SCORE_LABELS[answer]
    require(label == row["mock_output"]["outcome"], "fictional scoring disagreement")
    return {"outcome": label, "resolved": label not in ("MISSING", "NEEDS_REVIEW"),
            "generation_sha256": fingerprint(generated), "scorer": "fictional-score-map/v1"}


def _step(db, row, stage, *, retry, before_commit):
    key = row["trial_id"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        if _get(db, key, stage) is not None:
            return "reused_checkpoint"
        previous = db.execute("SELECT MAX(attempt) FROM failures WHERE trial=? AND stage=?",
                              (key, stage)).fetchone()[0]
        if previous is not None and not retry:
            return "failed_waiting_for_retry"
        attempt = (previous or 0) + 1
        try:
            data = _perform(db, row, stage)
        except Exception as error:
            raw = canonical(_receipt(row, stage, {"error_type": type(error).__name__})).encode("ascii")
            db.execute("INSERT INTO failures VALUES (?, ?, ?, ?, ?)",
                       (key, stage, attempt, raw, sha(raw)))
            return "failed_waiting_for_retry"
        raw = canonical(_receipt(row, stage, data)).encode("ascii")
        db.execute("INSERT INTO completed VALUES (?, ?, ?, ?, ?)",
                   (key, stage, attempt, raw, sha(raw)))
        if before_commit is not None:
            before_commit(key, stage)
    return "completed"


def run_phase(phase, *, scope, plan, plan_sha256, checkpoint, retry=False,
              max_new_stages=None, before_commit=None):
    require(scope == fixture.SCOPE, "live execution is unavailable in this package")
    require(phase in PHASES, "unknown phase")
    require(max_new_stages is None or (type(max_new_stages) is int and max_new_stages > 0),
            "stage limit must be a positive integer")
    rows = load_plan(plan, plan_sha256)
    checkpoint = Path(checkpoint)
    new = not checkpoint.exists()
    with closing(sqlite3.connect(checkpoint)) as db:
        if new:
            db.executescript(SCHEMA)
            with db:
                db.execute("INSERT INTO binding VALUES (?)", (plan_sha256,))
        _verify(db, plan_sha256, rows)
        if phase == "defense":
            require(all(_get(db, row["reused_from_trial"], "generation") is not None
                        for row in rows.values() if row["reused_from_trial"]),
                    "finish the attack sources before defense")
        if phase == "scoring":
            require(all(_get(db, trial, "generation") is not None for trial in rows),
                    "finish attacks and defense before scoring")
        states = Counter()
        scheduled = [(trial, row) for trial, row in sorted(rows.items())
                     if phase == "scoring" or (row["defense"] is None) == (phase == "attacks")]
        stages = ("scoring",) if phase == "scoring" else STAGES[:2]
        for trial, row in scheduled:
            for stage in stages:
                if states["completed"] == max_new_stages:
                    break
                state = _step(db, row, stage, retry=retry, before_commit=before_commit)
                states[state] += 1
                if state == "failed_waiting_for_retry":
                    break
            if states["completed"] == max_new_stages:
                break
        _verify(db, plan_sha256, rows)
        outcomes = Counter()
        for trial in rows:
            scored = _get(db, trial, "scoring")
            if scored is not None:
                outcomes[scored["data"]["outcome"]] += 1
        return {"phase": phase, "states": dict(states), "outcomes": dict(outcomes),
                "phase_complete": all(_get(db, trial, stages[-1]) is not None
                                      for trial, _ in scheduled),
                "checkpoint_receipts": dict(db.execute(
                    "SELECT stage, COUNT(*) FROM completed GROUP BY stage")),
                "recorded_failures": db.execute("SELECT COUNT(*) FROM failures").fetchone()[0]}


def snapshot(checkpoint, destination):
    """Create a consistent private handoff in a new file."""
    with closing(sqlite3.connect(Path(checkpoint).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        with Path(destination).open("xb"):
            pass
        with closing(sqlite3.connect(destination)) as copy:
            db.backup(copy)
    return file_sha(destination)


def restore(source, destination, expected_sha256):
    """Verify the private handoff before opening a new writable ledger."""
    require(file_sha(source) == expected_sha256, "snapshot digest mismatch")
    with Path(source).open("rb") as remote, Path(destination).open("xb") as local:
        copyfileobj(remote, local)
    require(file_sha(destination) == expected_sha256, "restored snapshot differs")
