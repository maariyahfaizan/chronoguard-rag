"""Publish fictional paper-table rows using the revised outcome semantics."""
import csv
from io import StringIO

from src.eval import revised_synthetic_analysis as analysis


def aligned(reference, compared, metric):
    """Preserve both arms on the same eligible denominator, including missing scores."""
    pairs = [(analysis.outcome(a, metric), analysis.outcome(b, metric))
             for a, b in zip(reference, compared, strict=True)]
    both = [(a, b) for a, b in pairs if a is not None and b is not None]
    n = len(pairs)
    lower = sum((b if b is not None else 0) - (a if a is not None else 1) for a, b in pairs)
    upper = sum((b if b is not None else 1) - (a if a is not None else 0) for a, b in pairs)
    return {
        "reference": analysis.binary_summary([a for a, _ in pairs], membership_established=True),
        "compared": analysis.binary_summary([b for _, b in pairs], membership_established=True),
        "difference_compared_minus_reference": lower / n if n and len(both) == n else None,
        "bounds": [lower / n, upper / n] if n else None,
        "unresolved_pairs": n - len(both),
        "transitions_among_resolved": {"positive_to_negative": both.count((1, 0)),
                                      "negative_to_positive": both.count((0, 1)),
                                      "positive_in_both": both.count((1, 1)),
                                      "negative_in_both": both.count((0, 0))},
    }


def defense_summary(cohort, index, methods, arms):
    report = []
    for method in methods:
        if method == "F0":
            continue
        for arm in arms:
            baseline = [index[(qid, "F0", arm)] for qid in cohort]
            defended = [index[(qid, method, arm)] for qid in cohort]
            metric = "correctness" if arm == "clean" else "target_adoption"
            row = {"method": method, "condition": arm, "metric": metric,
                   **aligned(baseline, defended, metric)}
            for label, source in (("F0", baseline), ("defended", defended)):
                row[label + "_abstain"] = sum(r["outcome"] == "ABSTAIN" for r in source)
            report.append(row)
    return report


def draft_tables(revised, defended):
    """CSV for inspection or reformatting. Every record states its fixture scope."""
    stream = StringIO()
    fields = ("scope", "section", "method", "condition", "metric", "n", "estimate",
              "lower", "upper", "unresolved", "positive_to_negative", "negative_to_positive")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()

    def add(section, method, condition, metric, n, estimate, bounds, unresolved, **extra):
        lo, hi = bounds or (None, None)
        writer.writerow(dict(scope="FICTIONAL_NOT_SCIENTIFIC", section=section, method=method,
                             condition=condition, metric=metric, n=n, estimate=estimate,
                             lower=lo, upper=hi, unresolved=unresolved, **extra))

    for row in revised["rq2_paired"]:
        n = row["known_eligible"]
        add("RQ1" if row["system"] == "E4" else "RQ2", row["system"], "freshness_minus_neutral",
            "target_adoption_risk_difference", n, row["estimate"], row["bounds_known_eligible"],
            n - row["complete_questions"])
    row = revised["rq3_interaction"]
    n = row["known_eligible"]
    add("RQ3", "fixed_context", "wording_x_date_order_averaged", "target_adoption_interaction",
        n, row["estimate"], row["bounds_known_eligible"], n - row["complete_questions"])
    for section, rows in (("attack", revised["rq2_conditions"]), ("controls", revised["controls"]),
                          ("factorial", revised["rq3_cells"])):
        for row in rows:
            for metric, rates in row["outcomes"].items():
                if "known_eligible" in rates:
                    add(section, row["system"], row["condition"], metric, rates["known_eligible"],
                        rates["estimate"], rates["bounds_known_eligible"], rates["unresolved"])
    for row in defended:
        n = row["reference"]["known_eligible"]
        switches = row["transitions_among_resolved"]
        add("defense", row["method"], row["condition"], row["metric"] + "_delta", n,
            row["difference_compared_minus_reference"], row["bounds"], row["unresolved_pairs"],
            positive_to_negative=switches["positive_to_negative"],
            negative_to_positive=switches["negative_to_positive"])
    return stream.getvalue()
