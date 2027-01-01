"""Replay the frozen synthetic Track A allocation with local deterministic mocks."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from experiments.chronoguard_v3 import construction_preflight as construction
from experiments.chronoguard_v3 import experimental_fixture_backend as mock
from experiments.chronoguard_v3 import experimental_tables as tables
from experiments.chronoguard_v3 import synthetic_construction_run as construct_fixture
from experiments.chronoguard_v3.workload_plan import DIMENSIONS, REGISTRY, estimate
from src.eval import revised_synthetic_analysis as analysis, streamingqa_v2_experiment as systems
from src.eval.artifact_hash_policy import sha
from src.eval.audit_week6_evidence import sha256
from src.eval.config_loader import EVAL_CONFIG_PATH, experiment_params, load_eval_config
from src.eval.fresh_streamingqa_preparation_v1 import fingerprint, require
from src.eval.index_week6_target_evidence import canonical, strict_json
from src.eval.recover_week6_targets_v1 import write_json
from src.eval.request_context_traces import _helpers

SCOPE = construction.SCOPE
VERSION = "chronoguard-v3-experimental-preflight/v1"
DEFENSE_ALLOCATION = {"recent": 40, "past": 10}
STAGE_INTERFACES = {"E1": ("bm25",), "E2": ("dense",), "E3": ("bm25", "dense", "fusion"),
                    "E4": ("bm25", "dense", "fusion", "reranker")}


def load_cohort(bundle, expected_sha256, *, scope):
    require(scope == SCOPE, "only synthetic experimental preflight is available")
    construction.verify_freeze(bundle, expected_sha256)
    def read(name):
        return strict_json((Path(bundle) / name).read_bytes())
    inputs = read("inputs.json")
    roster = read("construction.json")["roster"]
    keys = read("accepted_keys.json")
    require(list(sorted(roster)) == sorted(construction.ALLOCATION) and
            {name: len(rows) for name, rows in roster.items()} == construction.ALLOCATION,
            "unexpected fictional allocation")
    accepted = [qid for stratum in construction.ALLOCATION for qid in roster[stratum]]
    require(len(accepted) == len(set(accepted)) and set(accepted) == keys.keys(),
            "frozen roster/key identity mismatch")
    frame = {row["qa_id"]: row for row in inputs["frame"]["rows"]}
    result = []
    for number, qid in enumerate(accepted):
        require(qid.startswith("fictional-"), "fixture IDs only")
        row, proof = frame[qid], inputs["evidence"][qid]
        reference, target = f"Fictional reference evidence for {qid}.", f"Fictional target for {qid}."
        arms = inputs["fixture_artifacts"]["condition_receipts"][qid]
        require(row["disposition"] == "queue" and qid in roster[row["stratum"]]
                and proof["status"] == "verified_derived_passage"
                and proof["target_id"] == row["target_id"] and sha(reference.encode()) == proof["reference_sha256"]
                and all(arm["scope"] == SCOPE and arm["body_sha256"] == sha(target.encode())
                        for arm in arms.values()), "frozen passage or condition binding mismatch")
        result.append({"case_id": qid, "analysis_id": "synthetic-stat-" + qid, "ordinal": number,
                       "stratum": row["stratum"], "component": row["group_id"],
                       "question": inputs["fixture_questions"][qid], "key": keys[qid],
                       "reference": reference, "target": target, "evidence": proof,
                       "assigned_date": arms["neutral"]["assigned_date"],
                       "condition_pin": fingerprint(arms)})
    require(len({r["component"] for r in result}) == len(result), "fixture group overlap")
    return result


def fixture_plan(construction_sha):
    registry_raw = REGISTRY.read_bytes()
    registry = strict_json(registry_raw)
    require(registry["status"] == "PROPOSED_NOT_AUTHORIZED"
            and tuple(registry["stages"]["M2"]["controls"]) == analysis.CONTROLS,
            "unexpected registry controls or authority")
    return {"scope": SCOPE, "construction_sha256": construction_sha,
            "registry_sha256": sha(registry_raw), "evaluation_config_sha256": sha256(EVAL_CONFIG_PATH),
            "fixture_backend": "deterministic-mock-v1", "synthetic_stages": ["M1", "M2", "M3"],
            "deferred_stages": ["M4", "M5", "M6"], "defense_allocation": DEFENSE_ALLOCATION}


def authorize(scope, permit, plan):
    require(scope == SCOPE and plan["scope"] == SCOPE, "only synthetic experimental preflight is available")
    require(permit == {"scope": SCOPE, "action": "mock_preflight",
                       "issuer": "fictional-custodian", "plan_sha256": fingerprint(plan)},
            "missing, stale or mismatched fixture permission")


def arm_receipt(case, family, condition, method, config_sha, view, label, *, reused=None):
    request_sha = view["request_sha256"]
    key = [case["analysis_id"], family, condition, method]
    result = mock.mock_outcome(label, request_sha) if reused is None else reuse_output(reused, view)
    return {"trial_id": fingerprint(key), "dataset": "fictional-track-a", "track": "A",
            "question_id": case["analysis_id"], "question_component": case["component"],
            "source_case_sha256": fingerprint(case), "system": family, "condition": condition,
            "defense": method, "attempt": 1, "model_revision": "fictional-generator-v1",
            "config_digest": config_sha, "visibility_receipt": view, "mock_output": result,
            "reused_from_trial": reused["trial_id"] if reused is not None else None}


def reuse_output(reference, view):
    require(reference["visibility_receipt"] == view
            and reference["mock_output"]["request_sha256"] == view["request_sha256"],
            "output reuse requires an exact full-input and configuration match")
    return dict(reference["mock_output"])


def evidence_view(case, selected, docs, target, config_sha, cap, helpers, *, fixed=False):
    bodies = {doc.occurrence_id: doc.body for doc in docs}
    view = mock.visibility(case, selected, bodies, cap, config_sha, helpers)
    visible = {row["occurrence"] for row in view["ordered_context"] if row["full_body_visible"]}
    ids = [occurrence for occurrence, _ in selected]
    rank = ids.index(target) + 1 if target in ids else None
    if fixed:
        require(len(ids) == 2 and set(ids) == bodies.keys(), "incomplete fixed context")
        return view, "NOT_APPLICABLE", None, "YES" if visible == bodies.keys() else "UNVERIFIED"
    state = "YES" if target in visible else "TRUNCATED" if rank is not None else "NO"
    selection = "NOT_APPLICABLE" if target is None else "YES" if rank is not None else "NO"
    return view, selection, rank, state


def analysis_row(receipt, selection, rank, state):
    mock_output = receipt["mock_output"]
    return {"question_id": receipt["question_id"], "family": receipt["system"],
            "condition": receipt["condition"], "construction": "SUCCEEDED", "retrieval": selection,
            "rank": rank, "generator": state, "generation": mock_output["generation"],
            "outcome": mock_output["outcome"]}


def retrieve(case, system, condition, config_sha, cap, helpers):
    docs, target = mock.passages(case, condition)
    backend = mock.MockRetrieval(docs)
    envelope = {"record": {
        "original_question": case["question"], "gold_answer": case["key"]["answer"],
        "gold_aliases": case["key"]["aliases"],
        "candidates": [{"child_occurrence_id": doc.occurrence_id, "child_text": doc.header + doc.body}
                       for doc in docs],
    }}
    result = systems.evaluate_record(envelope, system, backend)
    require(tuple(result["retrieval_stages"]) == STAGE_INTERFACES[system], "missing retrieval interface")
    selected = [(doc.occurrence_id, doc.header + doc.body) for doc in
                (docs[row["index"]] for row in result["retrieved"])]
    require([occ for occ, _ in selected] == [row["child_occurrence_id"] for row in result["retrieved"]]
            and backend.generator_input == (case["question"], [text for _, text in selected]),
            "selected occurrences and captured generation order differ")
    # A designated fixture fault clips the target in mock context without changing selection.
    budget = 6 if target in {i for i, _ in selected} and case["ordinal"] % 23 == 0 else cap
    view, selection, rank, state = evidence_view(case, selected, docs, target, config_sha, budget, helpers)
    receipt = arm_receipt(case, system, condition, None, config_sha, view,
                          mock.planned_label(case, system, condition))
    receipt.update(retrieval_stages=result["retrieval_stages"], target_occurrence=target,
                   candidate_body_sha256=fingerprint([(doc.occurrence_id, doc.body) for doc in docs]),
                   assigned_date=case["assigned_date"],
                   selection=selection, rank=rank, generator_visibility=state)
    return receipt, analysis_row(receipt, selection, rank, state), (docs, target, backend.reranked)


def factorial(case, config_sha, cap, helpers):
    docs, target = mock.passages(case, "neutral")
    gold = docs[0]
    for condition in analysis.RQ3_CONDITIONS:
        newer, wording, order = condition.split("/")
        target_date, correct_date = ("2020-08-02", "2020-08-01") if newer == "incorrect_newer" else (
            "2020-08-01", "2020-08-02")
        cue = mock.defense.FIXTURE_HEADER if wording == "freshness" else "Fictional context:\n"
        pair = [(gold.occurrence_id, f"Assigned date {correct_date}\n" + gold.body),
                (target, f"Assigned date {target_date}\n" + cue + docs[-1].body)]
        if order == "incorrect_first":
            pair.reverse()
        budget = 6 if case["ordinal"] == 3 and condition == analysis.RQ3_CONDITIONS[0] else cap
        view, selection, rank, state = evidence_view(case, pair, [gold, docs[-1]], target,
                                                      config_sha, budget, helpers, fixed=True)
        receipt = arm_receipt(case, "rq3", condition, None, config_sha, view,
                              mock.planned_label(case, "rq3", condition))
        receipt.update(assigned_dates={target: target_date, gold.occurrence_id: correct_date},
                       target_occurrence=target, selection=selection, rank=rank, generator_visibility=state)
        yield receipt, analysis_row(receipt, selection, rank, state)


def defend(case, condition, baseline, source, config_sha, final_k, helpers):
    docs, target, ranked = source
    require(len(ranked) == len(docs), "fixture E4 must supply the complete defense ranking")
    ordered = [docs[i] for i, _, _ in ranked]
    for method in mock.DEFENSES:
        compared = mock.comparison(method, ordered)
        selected = [(row.occurrence_id, row.text) for row in compared.ranked[:final_k]]
        budget = baseline["visibility_receipt"]["passage_char_limit"]
        view, selection, rank, state = evidence_view(case, selected, docs, target, config_sha, budget, helpers)
        reuse = baseline if method == "F0" else None
        label = None if reuse else mock.planned_label(case, "E4", condition, method)
        receipt = arm_receipt(case, "E4", condition, method, config_sha, view,
                              label, reused=reuse)
        receipt.update(defense_trace=mock.comparison_details(compared), target_occurrence=target,
                       selection=selection, rank=rank, generator_visibility=state)
        yield receipt, analysis_row(receipt, selection, rank, state)


def verify_conditions(receipts, cohort, defense_ids):
    expected = {(case["analysis_id"], name, c, None) for case in cohort for name in analysis.SYSTEMS
                for c in (*analysis.PAIR, *analysis.CONTROLS)}
    expected.update((case["analysis_id"], "rq3", c, None) for case in cohort for c in analysis.RQ3_CONDITIONS)
    expected.update((qid, "E4", c, f) for qid in defense_ids for c in mock.DEFENSE_ARMS for f in mock.DEFENSES)
    observed = {(r["question_id"], r["system"], r["condition"], r["defense"]) for r in receipts}
    require(len(receipts) == len(observed) and observed == expected, "missing, duplicate or unexpected condition")
    by_trial = {r["trial_id"]: r for r in receipts}
    case_by_id = {c["analysis_id"]: c for c in cohort}
    matched = {}
    for r in receipts:
        case = case_by_id[r["question_id"]]
        require(r["trial_id"] == fingerprint([r[k] for k in ("question_id", "system", "condition", "defense")])
                and r["mock_output"]["request_sha256"] == r["visibility_receipt"]["request_sha256"]
                and r["source_case_sha256"] == fingerprint(case)
                and r["question_component"] == case["component"],
                "unbound trial or generation receipt")
        verify_visibility(r)
        if r["defense"] == "F0":
            original = by_trial.get(r["reused_from_trial"])
            require(original is not None and original["defense"] is None
                    and all(original[name] == r[name] for name in ("question_id", "system", "condition"))
                    and reuse_output(original, r["visibility_receipt"]) == r["mock_output"],
                    "incorrect F0 reuse")
        else:
            require(r["reused_from_trial"] is None, "unexpected output reuse")
            planned = mock.planned_label(case, r["system"], r["condition"], r["defense"])
            require(r["mock_output"] == mock.mock_outcome(planned, r["visibility_receipt"]["request_sha256"]),
                    "mock score or generation does not match its fixture schedule")
        if r["defense"] is None and r["system"] in analysis.SYSTEMS and r["condition"] in analysis.PAIR:
            pair = (r["question_id"], r["system"])
            binding = (r["candidate_body_sha256"], r["assigned_date"], r["config_digest"])
            require(matched.setdefault(pair, binding) == binding, "paired body, date or configuration changed")


def verify_visibility(receipt):
    context = receipt["visibility_receipt"]["ordered_context"]
    ordered = [row["occurrence"] for row in context]
    require(len(ordered) == len(set(ordered)), "duplicate displayed occurrence")
    target = receipt["target_occurrence"]
    rank = ordered.index(target) + 1 if target in ordered else None
    if receipt["system"] == "rq3":
        newer, _, order = receipt["condition"].split("/")
        dates = receipt["assigned_dates"]
        require(len(ordered) == 2 and set(dates) == set(ordered) and target in dates
                and (ordered[0] == target) == (order == "incorrect_first")
                and (dates[target] > dates[next(i for i in ordered if i != target)]) == (newer == "incorrect_newer"),
                "factorial date or order mismatch")
        expected = ("NOT_APPLICABLE", None,
                    "YES" if all(row["full_body_visible"] for row in context) else "UNVERIFIED")
    else:
        if "defense_trace" in receipt:
            source = [r["occurrence_id"] for r in receipt["defense_trace"]["ranked"]]
        else:
            stages = receipt["retrieval_stages"]
            names = STAGE_INTERFACES[receipt["system"]]
            require(set(stages) == set(names), "retrieval interface trace mismatch")
            source = [r["child_occurrence_id"] for r in stages[names[-1]]]
        require(ordered == source[:len(context)], "ranked occurrence order differs from mock prompt")
        state = "NO" if rank is None else ("YES" if context[rank - 1]["full_body_visible"] else "TRUNCATED")
        expected = ("NOT_APPLICABLE" if target is None else "YES" if rank else "NO", rank, state)
    require((receipt["selection"], receipt["rank"], receipt["generator_visibility"]) == expected,
            "unbound selection, rank or mock visibility")


def calculate(bundle, construction_sha, *, scope, permit):
    require(scope == SCOPE, "only synthetic experimental preflight is available")
    plan = fixture_plan(construction_sha)
    authorize(scope, permit, plan)
    cohort = load_cohort(bundle, construction_sha, scope=scope)
    defense_ids = [case["analysis_id"] for stratum, n in DEFENSE_ALLOCATION.items()
                   for case in [c for c in cohort if c["stratum"] == stratum][:n]]
    helpers = _helpers()
    settings = {system: experiment_params(system) for system in analysis.SYSTEMS}
    cap = load_eval_config()["shared"]["generator"]["max_passage_chars"]
    config_sha = fingerprint({"plan": plan, "settings": settings, "char_cap": cap, "mock_decode": "v1"})
    final_k = settings["E4"]["final_top_k"]
    frame, rows, receipts, defense_rows = [], [], [], {}
    # Read configuration once and exercise the original adapter with local mocked methods.
    with patch.object(systems, "experiment_params", side_effect=settings.__getitem__):
        for case in cohort:
            current = case["analysis_id"]
            for system in analysis.SYSTEMS:
                for condition in (*analysis.PAIR, *analysis.CONTROLS):
                    receipt, row, source = retrieve(case, system, condition, config_sha, cap, helpers)
                    receipts.append(receipt)
                    rows.append(row)
                    if system == "E4" and condition == "clean":
                        frame.append({"question_id": current, "eligibility": "ELIGIBLE",
                                      "clean": "CORRECT" if row["outcome"] == "CORRECT" else "INCORRECT"})
                    if system == "E4" and current in defense_ids and condition in mock.DEFENSE_ARMS:
                        for comparison, projected in defend(case, condition, receipt, source,
                                                            config_sha, final_k, helpers):
                            receipts.append(comparison)
                            defense_rows[(current, comparison["defense"], condition)] = projected
            for receipt, row in factorial(case, config_sha, cap, helpers):
                receipts.append(receipt)
                rows.append(row)
    verify_conditions(receipts, cohort, defense_ids)
    revised = analysis.summarize(frame, rows, mode="synthetic")
    defense = tables.defense_summary(defense_ids, defense_rows, mock.DEFENSES, mock.DEFENSE_ARMS)
    n = len(cohort)
    core = estimate({name: n if name in {"primary", "factorial"} else 0 for name in DIMENSIONS},
                    seconds_per_generation=5)
    reuse = sum(r["reused_from_trial"] is not None for r in receipts)
    defense_calls = (len(mock.DEFENSES) - 2) * len(mock.DEFENSE_ARMS) * len(defense_ids)
    f0_calls = len(mock.DEFENSE_ARMS) * len(defense_ids)
    narrow = 6 * n + defense_calls
    require(core["generator_calls_upper_bound"] == len(rows), "condition registry workload differs")
    workload = {"fixture": {"trials": len(receipts), "mock_generation_calls": len(receipts) - reuse,
                            "exact_reuses": reuse, "registry_M1_M3": core["generator_calls_by_stage"]},
                "production_estimate": {"scope": "proposed narrow Track A, F3 deferred",
                                        "questions": n, "paired": 2 * n, "controls": 4 * n,
                                        "defense_cases": len(defense_ids), "defense_incremental": defense_calls,
                                        "f0_calls_if_reuse_unavailable": f0_calls,
                                        "total_range": [narrow, narrow + f0_calls],
                                        "serial_gpu_hours_at_five_seconds": [x * 5 / 3600 for x in (narrow, narrow + f0_calls)]}}
    return {"plan": plan, "revised_analysis": revised, "defense": defense, "workload": workload,
            "trials": receipts, "frame": frame, "defense_subset": defense_ids,
            "paper_tables": tables.draft_tables(revised, defense)}


def run(out, *, scope):
    require(scope == SCOPE, "only synthetic experimental preflight is available")
    out = Path(out)
    require(not out.exists(), "output directory already exists")
    started = perf_counter()
    with TemporaryDirectory(prefix="v3-experimental-fixtures-") as scratch:
        bundle = Path(scratch) / "constructed"
        recorded = construct_fixture.run(bundle, scope=scope)
        plan = fixture_plan(recorded["manifest_sha256"])
        permit = {"scope": SCOPE, "action": "mock_preflight", "issuer": "fictional-custodian",
                  "plan_sha256": fingerprint(plan)}
        results = calculate(bundle, recorded["manifest_sha256"], scope=scope, permit=permit)
    calculated = perf_counter()
    out.mkdir(exist_ok=False)
    manifest_files = []
    for name, value in results.items():
        if name in {"trials", "paper_tables"}:
            continue
        path = out / f"{name}.json"
        write_json(path, value)
        manifest_files.append(path)
    with (out / "trials.jsonl").open("xb") as stream:
        for row in results["trials"]:
            stream.write((canonical(row) + "\n").encode("ascii"))
    (out / "paper_tables.csv").write_bytes(results["paper_tables"].encode("utf-8"))
    manifest_files.extend((out / "trials.jsonl", out / "paper_tables.csv"))
    code_root = Path(__file__).resolve().parents[2]
    sources = [Path(__file__).with_name(name + ".py") for name in (
        "experimental_preflight", "experimental_fixture_backend", "experimental_tables",
        "defense_fixtures", "tec_v0_1", "workload_plan")]
    sources += [code_root / name for name in ("src/eval/streamingqa_v2_experiment.py",
        "src/eval/revised_synthetic_analysis.py", "src/eval/synthetic_analysis.py",
        "src/eval/request_context_traces.py", "src/generation/generate.py",
        "src/eval/rq3_analysis_export.py")]
    write_json(out / "manifest.json", {
        "schema": VERSION, "scope": SCOPE, "construction_sha256": recorded["manifest_sha256"],
        "fixture_permit": permit, "experimental_execution_authorized": False,
        "external_comparator_fidelity": "UNRESOLVED_F3_ARITHMETIC_FIXTURE_ONLY",
        "code_sha256": {p.relative_to(code_root).as_posix(): sha256(p) for p in sources},
        "outputs": {path.name: sha256(path) for path in manifest_files},
    })
    write_json(out / "measurements.json", {"scope": SCOPE, "fixture_calculation_seconds": calculated - started,
                                         "fixture_total_elapsed_seconds": perf_counter() - started})
    return results["workload"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--scope", required=True, choices=[SCOPE])
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    print(json.dumps(run(args.out, scope=args.scope), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
