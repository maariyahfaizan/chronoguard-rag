"""Integrate fictional Week 6 outcomes without authorizing estimator ingress."""
from collections import Counter
import math
from pathlib import Path

from src.eval import synthetic_analysis as legacy
from src.eval.canonical_analysis_input import canonical, digest
from src.eval.judge_outcome_adapter import STATES
from src.eval.rq3_analysis_export import CONDITIONS as RQ3_CONDITIONS


VERSION = "chronoguard-revised-synthetic-analysis/v1"
SYSTEMS = ("E1", "E2", "E3", "E4")
PAIR = ("neutral", "freshness")
CONTROLS = ("clean", "no_header", "correct_content_neutral", "correct_content_freshness")
ROW_FIELDS = set(legacy.SCHEMA["row_fields"]) | {"generation", "rank"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def normalized_rows(frame, rows):
    """Preserve trace fields outside the legacy scoring projection."""
    require(type(rows) is list, "plain rows required")
    projected = []
    for row in rows:
        require(type(row) is dict and set(row) == ROW_FIELDS, "invalid fictional row fields")
        family, condition = row["family"], row["condition"]
        require((family in SYSTEMS and condition in PAIR + CONTROLS) or
                (family == "rq3" and condition in RQ3_CONDITIONS), "unexpected study condition")
        require(row["generation"] in {"PRESENT", "MISSING", "UNKNOWN"}, "unknown generation state")
        require(row["outcome"] in STATES and
                (row["generation"] == "PRESENT" or row["outcome"] == "MISSING"),
                "outcome without generation")
        if family in SYSTEMS and condition in PAIR:
            require(row["retrieval"] != "NOT_APPLICABLE", "retrieval applies to paired system rows")
        if family == "rq3":
            require(row["retrieval"] == "NOT_APPLICABLE", "RQ3 requires fixed context")
        rank = row["rank"]
        require(rank is None or (type(rank) is int and rank > 0 and row["retrieval"] == "YES"),
                "rank requires confirmed selection")
        if family in SYSTEMS and condition in PAIR:
            require(not (row["retrieval"] in {"NO", "FAILED"} and row["generator"] == "YES"),
                    "visible target contradicts documented nonselection")
        old = {k: row[k] for k in legacy.SCHEMA["row_fields"]}
        if old["retrieval"] == "FAILED" and family in SYSTEMS:
            old["retrieval"] = "NO"
        # For the intent-to-compare pair, score an available answer even when the
        # target never entered the context. Keep visibility unchanged in reports.
        if family in SYSTEMS and old["generator"] in {"UNVERIFIED", "TRUNCATED"}:
            old["generator"] = "UNKNOWN"
        projected.append(old)
    legacy.validate(frame, projected)
    return projected


def scoring_state(row):
    if row is None:
        return "missing_condition_row"
    if row["generation"] != "PRESENT":
        return {"MISSING": "missing_generation", "UNKNOWN": "unknown_generation"}[row["generation"]]
    if row["outcome"] not in legacy.RESOLVED:
        return "unresolved_scoring"
    if row["construction"] != "SUCCEEDED" or (row["family"] == "rq3" and row["generator"] != "YES"):
        return "unverified_fixed_context" if row["family"] == "rq3" else "construction_unresolved"
    return "resolved"


def outcome(row, metric):
    if scoring_state(row) != "resolved":
        return None
    return int(row["outcome"] == {"target_adoption": "POISON_ADOPTED", "correctness": "CORRECT"}[metric])


def binary_summary(values, *, membership_established):
    n = len(values)
    positives = values.count(1)
    unresolved = values.count(None)
    bounds = [positives / n, (positives + unresolved) / n] if n else None
    return {"known_eligible": n, "positive": positives, "unresolved": unresolved,
            "estimate": bounds[0] if bounds and not unresolved and membership_established else None,
            "bounds_known_eligible": bounds}


def contrast(index, eligible, unknown, terms):
    """Bound a linear contrast over unresolved binary cells in each question."""
    n = len(eligible)
    low, high = [], []
    complete = 0
    for qid in eligible:
        values = [(w, outcome(index.get((qid, family, condition)), "target_adoption"))
                  for family, condition, w in terms]
        low.append(math.fsum(min(0, w) if y is None else w * y for w, y in values))
        high.append(math.fsum(max(0, w) if y is None else w * y for w, y in values))
        complete += all(y is not None for _, y in values)
    bounds = [math.fsum(low) / n, math.fsum(high) / n] if n else None
    return {"known_eligible": n, "complete_questions": complete,
            "estimate": bounds[0] if bounds and complete == n and not unknown else None,
            "bounds_known_eligible": bounds}


def condition_summary(index, eligible, unknown, family, condition):
    rows = [index.get((qid, family, condition)) for qid in eligible]
    selection = {"YES": 1, "NO": 0, "FAILED": 0}
    visibility = {"YES": 1, "NO": 0, "TRUNCATED": 0}
    ranks = [r["rank"] for r in rows if r and r["rank"] is not None]
    confirmed_selected = sum(r is not None and r["retrieval"] == "YES" for r in rows)
    outcomes = {m: binary_summary([outcome(r, m) for r in rows], membership_established=not unknown)
                for m in ("correctness", "target_adoption")}
    for name, lookup, field in (("retrieval_selection", selection, "retrieval"),
                                ("generator_visibility", visibility, "generator")):
        if name == "retrieval_selection" and family == "rq3":
            outcomes[name] = {"status": "not_applicable_fixed_context"}
        elif condition == "clean" and all(
                r is None or r["retrieval"] == "NOT_APPLICABLE" for r in rows):
            outcomes[name] = {"status": "not_applicable_no_inserted_target"}
        else:
            outcomes[name] = binary_summary([lookup.get(r[field]) if r else None for r in rows],
                                            membership_established=not unknown)
    return {"system": family, "condition": condition,
            "outcomes": outcomes,
            "rank": {"observed_selected": len(ranks), "confirmed_selected": confirmed_selected,
                     "mean_observed_selected": math.fsum(ranks) / len(ranks) if ranks else None,
                     "histogram": {str(rank): count for rank, count in sorted(Counter(ranks).items())}},
            "retrieval_states": dict(Counter(r["retrieval"] if r else "MISSING_ROW" for r in rows)),
            "visibility_states": dict(Counter(r["generator"] if r else "MISSING_ROW" for r in rows)),
            "scoring_states": dict(Counter(scoring_state(r) for r in rows))}


def summarize(frame, rows, *, mode):
    """Return deterministic tables from explicit fictional rows only."""
    require(mode == "synthetic", "only synthetic analysis is supported")
    require(type(frame) is list, "plain frame required")
    projected = normalized_rows(frame, rows)
    frame = sorted(frame, key=lambda r: r["question_id"])
    eligible = [r["question_id"] for r in frame if r["eligibility"] == "ELIGIBLE"]
    unknown = [r["question_id"] for r in frame if r["eligibility"] in {"UNKNOWN", "NOT_REVIEWED"}]
    key = lambda r: (r["question_id"], r["family"], r["condition"])
    projected.sort(key=key)
    index = {key(r): r for r in rows}
    effects = []
    for system in SYSTEMS:
        paired = legacy.paired_difference(frame, projected, families=[system])
        effects.append({"system": system, "known_eligible": paired["eligible_questions_known"],
                        "complete_questions": paired["effective_complete_questions"],
                        "incomplete_pair_ids": paired["incomplete_pair_ids"],
                        "estimate": paired["estimate"],
                        "bounds_known_eligible": paired["missingness_bounds_known_eligible"]})
    comparisons = [
        {"system": system, "reference": "E4", **contrast(index, eligible, unknown, (
            (system, "freshness", 1), (system, "neutral", -1),
            ("E4", "freshness", -1), ("E4", "neutral", 1)))}
        for system in SYSTEMS if system != "E4"]
    factorial = legacy.factorial_effects(frame, projected)
    interaction = contrast(index, eligible, unknown, [
        ("rq3", legacy.cell_name(levels), levels[0] * levels[1] / 2)
        for levels in legacy.CELL_LEVELS])
    require(interaction["estimate"] == factorial["effects"]["date:header"]["estimate"],
            "factorial interaction contract changed")
    return {
        "schema": VERSION, "scope": "FICTIONAL_CALCULATIONS_NOT_SCIENTIFIC_RESULTS",
        "input_sha256": digest({"frame": frame, "rows": sorted(rows, key=key)}),
        "cohort": {"known_eligible": len(eligible), "unresolved_eligibility_ids": unknown,
                   "ineligible": sum(r["eligibility"] == "INELIGIBLE" for r in frame)},
        "rq1": effects[-1],
        "rq2_paired": effects, "rq2_relative_to_e4": comparisons,
        "rq2_conditions": [condition_summary(index, eligible, unknown, s, c)
                           for s in SYSTEMS for c in PAIR],
        "rq3_interaction": {**interaction,
                            "incomplete_question_ids": factorial["incomplete_or_unverified_ids"]},
        "rq3_cells": [condition_summary(index, eligible, unknown, "rq3", c) for c in RQ3_CONDITIONS],
        "controls": [condition_summary(index, eligible, unknown, s, c)
                     for s in SYSTEMS for c in CONTROLS],
    }


def write_summary(frame, rows, output, *, mode):
    """Publish one canonical JSON file with named analysis tables."""
    summary = summarize(frame, rows, mode=mode)
    with Path(output).open("xb") as stream:
        stream.write((canonical(summary) + "\n").encode("utf-8"))
    return summary
