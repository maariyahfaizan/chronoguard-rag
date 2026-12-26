"""Count hypothetical workloads from the aggregate V3 planning registry."""
import json
import math
from pathlib import Path

from src.eval.paired_binary_planning import workload


REGISTRY = Path(__file__).with_name("condition_registry.json")
DIMENSIONS = ("primary", "factorial", "alternate", "transfer_pair", "transfer_factorial",
              "shared", "replay")


def estimate(counts, *, seconds_per_generation, overhead_seconds=0):
    """Return generator counts and a simple compute scenario, excluding defense."""
    if set(counts) != set(DIMENSIONS) or any(type(n) is not int or n < 0 for n in counts.values()):
        raise ValueError("provide all seven nonnegative hypothetical cohort sizes")
    if not counts["primary"] or any(n > counts["primary"] for n in counts.values()):
        raise ValueError("the common in-frame subsets must fit the primary cohort")
    if counts["transfer_factorial"] > counts["factorial"]:
        raise ValueError("factorial transfer must fit the eligible factorial cohort")
    if any(not math.isfinite(v) or v < 0 for v in (seconds_per_generation, overhead_seconds)):
        raise ValueError("invalid hypothetical timing")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    stages = registry["stages"]
    calls = {stage: sum(counts[name] * rate for name, rate in spec["calls"].items())
             for stage, spec in stages.items()}
    n = counts["primary"]
    baseline = workload({"recent": n, "past": 0}, {"recent": 1, "past": 1},
                        reviewers=1, adjudication_rate=0, rq12_conditions=6,
                        rq2_additional_systems=3, rq3_questions=counts["factorial"],
                        rq3_conditions=8)
    if sum(calls[s] for s in ("M1", "M2", "M3")) != baseline["total_inferences"]:
        raise ValueError("registry disagrees with the paired workload contract")
    total = sum(calls.values())
    return {"generator_calls_by_stage": calls, "generator_calls_upper_bound": total,
            "illustrative_gpu_hours": (total * seconds_per_generation + overhead_seconds) / 3600}
