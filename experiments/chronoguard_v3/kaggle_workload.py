"""Hypothetical serial accelerator budgets for the proposed narrow protocol."""
import json
from math import ceil

from experiments.chronoguard_v3.workload_plan import DIMENSIONS, estimate


def budget():
    broad = estimate(dict.fromkeys(DIMENSIONS, 0) | {"primary": 300, "factorial": 300},
                     seconds_per_generation=0)["generator_calls_by_stage"]
    defense_slots = 50 * 3 * 6
    f0 = 50 * 3
    base = 300 * 6
    active = 50 * 3 * 4
    logical = base + active + f0
    scenarios = []
    for name, generation, retrieval, scoring, retries, setup in (
        ("fast", 2, .5, 0, 0, .5),
        ("middle", 5, 1.5, 1, .05, 1),
        ("slow", 10, 4, 3, .10, 2),
    ):
        stages = {}
        for stage, seconds, bounds in (
            ("retrieval", retrieval, (base, logical + 50 * 3)),
            ("generation", generation, (base + active, logical)),
            ("scoring", scoring, (base + active, logical)),
        ):
            retry_counts = [ceil(count * retries) for count in bounds]
            stages[stage] = {"initial_units": bounds, "extra_attempts": retry_counts,
                             "assumed_seconds_per_unit": seconds,
                             "gpu_hours": [(count + extra) * seconds / 3600
                                           for count, extra in zip(bounds, retry_counts)]}
        scenarios.append({"name": name, "stages": stages, "retry_fraction": retries,
                          "setup_gpu_hours": setup, "total_gpu_hours": [
                              round(setup + sum(stage["gpu_hours"][i]
                                                for stage in stages.values()), 3)
                              for i in (0, 1)]})
    synthetic_records = sum(broad.values()) + defense_slots
    return {
        "scope": "PROPOSED_PLANNING_ONLY",
        "broad_stage_counts": broad,
        "broad_fixture_defense_slots": defense_slots,
        "broad_fixture_records": synthetic_records,
        "broad_fixture_mock_generation_receipts": synthetic_records - f0,
        "narrow_base_e4_trials": base,
        "narrow_active_defense_trials": active,
        "narrow_f0_trials": f0,
        "narrow_logical_score_slots": logical,
        "scenarios": scenarios,
    }


if __name__ == "__main__":
    print(json.dumps(budget(), indent=2))
