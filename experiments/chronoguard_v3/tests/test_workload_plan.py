"""Planning-only validation on fictional counts. No runtime dependencies."""
import json

import pytest

from experiments.chronoguard_v3.workload_plan import DIMENSIONS, REGISTRY, estimate


def test_registry_structure_and_controls():
    plan = json.loads(REGISTRY.read_text(encoding="utf-8"))
    assert plan["status"] == "PROPOSED_NOT_AUTHORIZED"
    assert set(plan["stages"]) == {f"M{i}" for i in range(1, 7)}
    assert len(plan["stages"]["M2"]["controls"]) == 4
    assert set(plan["stages"]["M3"]["levels"].values()) == {2}
    assert plan["stages"]["M3"]["calls"]["factorial"] == 8


def test_complete_fictional_workload_and_no_double_counting():
    counts = dict(zip(DIMENSIONS, (10, 10, 4, 5, 3, 2, 4), strict=True))
    result = estimate(counts, seconds_per_generation=4, overhead_seconds=60)
    assert result["generator_calls_by_stage"] == {
        "M1": 20, "M2": 220, "M3": 80, "M4": 50, "M5": 12, "M6": 16}
    assert result["generator_calls_upper_bound"] == 398
    assert result["illustrative_gpu_hours"] == pytest.approx((398 * 4 + 60) / 3600)
    assert result == estimate(dict(reversed(list(counts.items()))),
                              seconds_per_generation=4, overhead_seconds=60)


@pytest.mark.parametrize("change", [{"primary": 0}, {"replay": 11}, {"transfer_factorial": 1},
                                    {"alternate": True}, {"shared": -1}])
def test_incompatible_subset_counts_fail(change):
    counts = dict.fromkeys(DIMENSIONS, 0)
    counts["primary"] = 10
    with pytest.raises(ValueError):
        estimate(counts | change, seconds_per_generation=1)
