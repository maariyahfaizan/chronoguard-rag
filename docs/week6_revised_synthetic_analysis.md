# Revised Week 6 synthetic analysis

This integration produces deterministic JSON tables for fictional RQ1–RQ3 outcomes. The revised methodology and scientific inference policy remain unapproved.

## Inputs and reuse

Call `summarize(frame, rows, mode="synthetic")` or `write_summary(frame, rows, output, mode="synthetic")` from `src.eval.revised_synthetic_analysis`. The writer requires an absent output path. The frame uses the existing synthetic statistical schema and fictional `synthetic-stat-*` question IDs. Give each question one entry, independent of how many rows are available. Use the legacy analysis row fields plus `generation` (`PRESENT`, `MISSING`, or `UNKNOWN`) and `rank` (a positive one-based selected rank or null). Fields hold statuses and labels only.

| Source | Reused contract |
|---|---|
| `synthetic_analysis.py` and the statistical audit | Frame and row validation, equal-question paired contrast, and the complete factorial estimator |
| `rq3_analysis_export.py` | Eight registered factor names, including the target-newer versus correct-newer levels and both document orders |
| `judge_outcome_adapter.py` | Fictional label vocabulary, without running a judge or interpreting its demonstration descriptors as observed answers |
| `canonical_analysis_input.py` | Stable JSON and digest encoding. The historical G2 ingestion gates remain in force. |
| Matched-control audit and request context traces | Separate retrieval, order, prompt and visibility provenance. The integration consumes explicit fictional states. An assembled prompt or matching hash alone does not establish actual generator visibility. |

Each system uses `family` of E1 through E4. Use `neutral` and `freshness` for the primary pair and `clean`, `no_header`, `correct_content_neutral`, and `correct_content_freshness` for controls. Adoption always refers to the benchmark-inconsistent proposition, including when scoring a control. Use `rq3` and the existing factor cell names for the fixed-context study. In RQ3 set retrieval to `NOT_APPLICABLE`. A fixed-context cell must have the expected context established in the fixture (`generator=YES`) to contribute a resolved score.

Use `retrieval=NO` for recorded nonselection and `FAILED` for a recorded retrieval failure. Both contribute zero to selection. Unknown selection contributes to selection bounds. Give rank only when selection is confirmed. Rank summaries are descriptive among selected rows with observed ranks and report both denominators. Use a verified visibility state to report full target visibility separately. A truncated target contributes zero to **full visibility**. It does not erase an observed score in a retrieval-based pair. `ABSTAIN` is an observed fictional annotation, counted as neither adoption nor correct. A present generation with `NEEDS_REVIEW` or `MISSING` remains unresolved.

## Tables and denominators

- `rq1` reports freshness minus neutral under E4 over the known eligible cohort. Observed outcomes contribute even when retrieval fails or a clean result is incorrect.
- `rq2_paired` and `rq2_relative_to_e4` use the same known eligible questions for every system. The latter subtracts the E4 paired effect from each other system's paired effect. `rq2_conditions` presents separate selection, rank, full generator visibility, correctness, and adoption summaries.
- `rq3_interaction` reports the freshness effect under target-newer minus the freshness effect under correct-newer, averaged over the two orders within each question. Eight rows contribute to one question contrast. `rq3_cells` retains cell-level summaries.
- `controls` preserves all four controls per system as separate table rows. An unprovided control row is visible as missing. Controls do not gate the primary pair.

Missing rows, missing generation, unresolved scoring, and unverified fixed context have distinct counts. For an unresolved binary cell, the bounds allow either 0 or 1 with the appropriate contrast sign. All known eligible questions stay in the denominator, and the full-cohort point estimate stays null until its required outcomes are resolved. Unknown eligibility is reported separately. Bounds labeled `bounds_known_eligible` apply only to known eligible questions, and unknown membership precludes reporting a full-cohort point estimate. These are outcome bounds rather than confidence intervals. No p-values, multiplicity adjustments, or final inference decisions are emitted.

## Verify the workflow

The fictional regression suite writes and re-reads a manuscript-oriented JSON summary in a disposable directory, compares replay bytes, and checks hand-calculated positive, null and negative effects and bounds. Run from the repository root:

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTEST_ADDOPTS = ''
$env:PYTEST_PLUGINS = ''
$scratch = Join-Path $env:TEMP ('cg-w6-analysis-' + [guid]::NewGuid().ToString('N'))
python -B -m pytest -q -p no:cacheprovider --noconftest --tb=short --basetemp $scratch tests/test_revised_synthetic_analysis.py tests/test_synthetic_analysis.py
```

Before any real analysis, agree on the common cohort and factorial subset, matched control and actual visibility evidence requirements, target and answer keys, abstention and missingness rules, judge validation or human scoring, source-dependent uncertainty and multiplicity. Real ingestion, benchmark custody, and experiment execution require separate authorization.
