# Research entry points

Use the [restart guide](../docs/CONTINUE_HERE.md) to identify the current checkpoint before choosing a runner.

| Workstream | Entry points and evidence |
| --- | --- |
| Week 4 v2 — baseline reproduction and analysis | [Runner](run_streamingqa_v2.py), [adapter](../src/eval/streamingqa_v2_experiment.py), [adapter tests](../tests/test_streamingqa_v2_experiment.py), and [saved-output analysis](week4_posthoc_analysis.py). Use the [experiment documentation](../docs/streamingqa_v2_experiment.md) for frozen inputs and settings. |
| Week 5 — historical development pilot | [Pilot runner](run_pilot_attacks_kaggle.py), [pool checker](check_pilot_pools.py), [postprocessor](postprocess_pilot_attacks.py), and [failure analysis](find_failure_cases_v2.py) are reproduction entry points for the [development pilot](../docs/week5_pilot_validation_report.md). Preserve nested and legacy run histories separately. |
| Week 6 — current evidence preparation and review | [Reserve preparation](prepare_week6_reserve.py), [screening preparation](prepare_week6_screening_batch.py), and [exposure recording](record_week6_exposure.py) document the existing frame and ranks. The local `prepare_w6_f3a.py` records the 40-case preparation recipe. Use the saved draw and original submissions for independent adjudication. |
| Week 6 — judge-v2 offline processing | [Postprocessor](postprocess_attacks_v2.py), [judge tests](../tests/test_answer_judge_v2.py), and [W6-J1 handoff](../docs/w6_j1_offline_postprocessing.md). The offline admission path accepts fictional fixtures only. |
| Week 6 — synthetic matched controls and RQ3 | [Matched requests](../docs/g2_i2_matched_runner_requests.md), [RQ3 factorial](../docs/p1_b1_rq3_factorial.md), and [offline export validator](validate_g2_i4_no_execution.py) cover engineering contracts and checks. |
| Week 6 main experiments and Weeks 7–8 defense | Main-experiment entry points are pending authorization. Use the [Week 6 proposal](../docs/week6_protocol_proposed_v1.md) and [decision register](../docs/week6_decision_register_proposed_v1.md) for the evidence, design, and authorization gates. Defense implementation and evaluation remain planned. |

## Historical inspections and repairs

These scripts remain at their original paths for tracing earlier decisions.

- **Week 5 repairs:** [pool patch](../apply_week5_attack_pool_patch.py) and [pilot identity repair](fix_pilot_identity.py) document changes applied during development. They write files and should be used only when reconstructing the documented historical step in an isolated copy.
- **Historical probes:** [duplicate sources](../inspect_duplicate_sources.py), [one-case attack](../inspect_one_attack.py), [E1 spot check](check_e1_q1_shift.py), [runner names](check_runner_names.py), [control targets](compare_control_targets.py), [pilot stale counts](count_pilot_stale_candidates.py), [first failure analysis](find_failure_cases.py), [gold-review fields](inspect_gold_review_fields.py), [outage candidates](inspect_outage_candidates.py), [stale schema](inspect_stale_schema.py), and [pilot stale slots](show_pilot1_stale.py).
- **Evidence dependencies:** [Coverage diagnostics](diagnose_streamingqa_coverage.py) verify the saved P0-S3B package. [Gold date-gap inspection](inspect_gold_date_gaps.py) produces an input for the [gold evidence review builder](build_gold_evidence_review.py). Retain these as validation or reproduction entry points for their respective records.

`configs/` holds baseline settings and [later model revision pins](../configs/model_revisions.yaml). `src/` holds implementation and `tests/` holds regression and offline verification. Consult the [cleanup audit](../docs/REPO_CLEANUP_AUDIT.md) before changing an artifact path.
