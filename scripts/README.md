# Research entry points

Use the [restart guide](../docs/CONTINUE_HERE.md) to identify the current checkpoint before choosing a runner.

| Workstream | Entry points and evidence |
| --- | --- |
| Week 4 v2 clean baseline | [Runner](run_streamingqa_v2.py), [adapter](../src/eval/streamingqa_v2_experiment.py), [adapter tests](../tests/test_streamingqa_v2_experiment.py), and [saved-output analysis](week4_posthoc_analysis.py). The [experiment documentation](../docs/streamingqa_v2_experiment.md) identifies frozen inputs and settings. |
| Week 5 development pilot | [Pilot runner](run_pilot_attacks_kaggle.py), [postprocessor](postprocess_pilot_attacks.py), and [validation report](../docs/week5_pilot_validation_report.md). Preserve the nested and legacy run histories separately. |
| Week 6 offline engineering | [Judge-v2 postprocessor](postprocess_attacks_v2.py), [judge tests](../tests/test_answer_judge_v2.py) and [W6-J1 handoff](../docs/w6_j1_offline_postprocessing.md). The offline admission path is fiction-only. |
| Week 6 screening and feasibility | [Reserve preparation](prepare_week6_reserve.py), [screening preparation](prepare_week6_screening_batch.py), and [exposure recording](record_week6_exposure.py) explain the saved frame and ranks. Local `prepare_w6_f3a.py` records the existing 40-case selection and packet recipe. Use the saved draw for review. |

`configs/` holds baseline settings and [later model revision pins](../configs/model_revisions.yaml). `src/` holds implementation, and `tests/` holds its regression and offline verification. Historical baseline runners and one-time `check_*`, `inspect_*`, and `diagnose_*` scripts remain useful for tracing earlier outputs. Consult the [cleanup audit](../docs/REPO_CLEANUP_AUDIT.md) before changing a path or retiring a diagnostic.
