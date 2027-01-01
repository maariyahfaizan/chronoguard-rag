# ChronoGuard-RAG

ChronoGuard-RAG studies how misleading freshness cues and temporal conflicts influence retrieval-augmented generation (RAG). The proposed contribution is a controlled evaluation of those effects and a verification layer that uses temporal and source evidence to protect answer quality while retaining genuinely new facts.

**Research status as of 1 January 2027**

The research asks how freshness cues and stale or fabricated evidence affect retrieval and answers, how those effects vary across retrieval systems, how wording and temporal cues affect the generator when retrieval is held fixed, and whether ChronoGuard can improve robustness without harming clean answers.

In this project, *freshness poisoning* means presenting benchmark-inconsistent evidence with wording that makes it appear newly updated. Temporal conflicts also arise when otherwise credible evidence applies to different periods. The current benchmark evaluates adoption relative to the accepted answer at the question's reference time. Studies of genuine historical supersession and retention of useful updates require separate evidence and evaluation.

| Stage | Status and entry point |
| --- | --- |
| Week 4 — clean baseline | Completed E1–E4 on the frozen StreamingQA v2 development frame. See the [canonical Week 4 v2 report](docs/week4_v2_results_report.md). |
| Week 5 — attack development | Completed the corrected development pilot. The pilot and its reproducibility limitations are described below. |
| Main study — benchmark and M1 | Benchmark construction, independent review, primary M1 generation and the independent production scoring audit are complete. See [Research progress](#5-research-progress). |
| Registered controls and defense | Registered-control execution is complete, with integrated analysis held at its audit gate. The defense design awaits prospective review and separate release. |

The [Week 6 protocol proposal](docs/week6_protocol_proposed_v1.md) and [decision register](docs/week6_decision_register_proposed_v1.md) document earlier design decisions. Start with the [supervisor technical review guide](docs/supervisor_review/v3/technical_review.md) for current status, source and tests. Browse [scripts](scripts/README.md) for historical entry points and [audits](audits/README.md) for engineering evidence lineage.

**Freeze:** the Git tag `week4-frozen` marks the Week 4 clean-baseline checkpoint. The historical summary artifacts were committed in `18edada` and generated at commit `4e1fc4c` (`git_dirty: false` in the summary metadata).

## 1. Datasets and roles

| **Dataset** | **Role** | **Frame** | **Notes** |
| --- | --- | --- | --- |
| StreamingQA | Primary time-sensitive benchmark | Frozen main-study cohort with separate recent and past strata. Separate seeded 100-question clean development frame. | Main-study candidate evidence is bounded to 2020. The original and v2 development representations are described in the historical baseline documentation. |
| FreshQA | Current and fast-changing knowledge | Historical full-test development analysis. | Sparse passage dates limit temporal metrics. |
| TriviaQA | Static, non-temporal control | Seeded 100-question development sample from the validation split. | Answer-first evidence construction limits comparison of absolute retrieval metrics across datasets. |

The clean development runs and the frozen main-study cohort have separate provenance and experimental roles.

## 2. Systems under test

All four share one generator, one prompt template and one evaluation path, so retrieval is the only variable.

| **ID** | **Retrieval**                                                      |
| ------ | ------------------------------------------------------------------ |
| E1     | BM25                                                               |
| E2     | Dense bi-encoder (Contriever)                                      |
| E3     | Hybrid RRF (BM25 + Contriever, RRF-k=60)                           |
| E4     | Hybrid RRF + BGE cross-encoder reranker (`BAAI/bge-reranker-base`) |

Generator: `mistralai/Mistral-7B-Instruct-v0.2`, 4-bit, greedy decoding (`do_sample=False`). Final context: top-k = 5, from a 20-candidate pool. The generator configuration and the E1-E4 drivers are frozen and were not changed for Week 5.

## 3. Historical clean baseline evaluations

The project retains the clean baseline setup and reconstruction procedures for the three datasets. The [canonical StreamingQA v2 report](docs/week4_v2_results_report.md) documents the later development baseline. The original post-Gate-A analysis and subsequent v2 run used different evidence representations.

### 3.1 StreamingQA (original post-Gate-A baseline)

The original clean baseline evaluates answer exact match and token F1 alongside retrieval quality, valid-evidence recall and time-valid answer accuracy. Passage-level relevance follows the corrected article-to-passage mapping described in Gate A. The paired baseline analysis uses bootstrap resampling and Holm–Bonferroni correction, with both within-metric and wider correction scopes. The pre-Gate-A run used a different relevance mapping and unchunked candidates, so it has a separate provenance record.

### 3.2 FreshQA (historical test-split configuration)

The historical workflow uses FreshEval-style answer scoring, exact match, token F1 and retrieval metrics. The two judge configurations are documented in [Evaluation](#8-evaluation). Sparse passage dates limit time-valid metrics. Temporal summaries need to identify the denominator of queries with a defined metric.

### 3.3 TriviaQA (static development control)

The static baseline samples validation questions with a fixed seed. Retrieval metrics use queries with at least one relevant candidate, and the original candidate construction uses answer-bearing evidence. This design makes TriviaQA useful as a pipeline check and requires care when comparing absolute retrieval levels across datasets. Relevance matching uses word boundaries to avoid counting unrelated substring matches.

### 3.4 FreshQA judge validation

The historical FreshQA clean-answer study used a stratified human-labeled sample with blinded judge comparisons and an independently rated subset. The comparison covered both model agreement with the human reference and lenient versus strict errors. The Qwen2.5-14B scoring configuration used 4-bit NF4 with FP16 compute, greedy decoding and its recorded model revision. This evaluation concerns the historical FreshQA scoring task. Main-study attack-outcome scoring follows the human route described in [Research progress](#5-research-progress).

## 4. What Gate A fixed (StreamingQA)

| **Gate A item** | **Change** |
| --- | --- |
| A1 evidence mapping | Expand the article-level `evidence_id` to candidate passages. Match evidence using the evaluator's `normalize_answer()` rather than assuming passage zero is relevant. |
| A2 evidence representation | Use the same passage pool across E1–E4, chunked to 320 reranker tokens with a 64-token overlap. |
| A3 clean rerun | Rerun all four systems on the corrected, chunked pool. |
| A4 paired statistics | Compute bootstrap intervals and paired tests with Holm–Bonferroni correction. |
| A5 configuration | Read parameters from `configs/streamingqa_eval_config.yaml` and fail on missing keys. The E2–E4 smoke checks are documented in the [post-freeze validation report](docs/week4_post_freeze_validation.md). |

Chunking applies to StreamingQA only (TriviaQA and FreshQA are control/secondary datasets and are intentionally not rechunked). The shared retrieval/generation modules (`bm25.py`, `dense.py`, `hybrid.py`, `reranker.py`, `generate.py`) are unchanged, so TriviaQA and FreshQA behaviour is unaffected. Any later cross-dataset attack comparison must document these preprocessing differences.

## 5. Research progress

### Completed main-study work

| Milestone | Status |
| --- | --- |
| Benchmark construction and freeze | Completed the StreamingQA-derived benchmark across recent and past strata. Evidence and reference claims underwent independent review and sampled audit. The roster, matching rules and analysis plan were frozen before primary execution. |
| Matched experimental design | Prepared a misleading-content pair with neutral and freshness wording. The four registered controls are clean retrieval, misleading content without a header, and correct content with neutral or freshness wording. |
| Human-scoring qualification | Completed the independent blinded development review and qualified the human-scoring route. The candidate automatic scorer did not meet its qualification requirements. |
| M1 primary generation | Completed the primary E4 run on the frozen matched cohort. The registered comparison concerns adoption of a benchmark-inconsistent claim under freshness versus neutral wording. All pairs remain in the analysis. |
| Independent production scoring audit | Completed the audit and its prespecified escalation. Independent first ratings and unresolved outcomes remain in the restricted research records. |

### Execution and reporting status

Execution of all four registered M1 controls is complete. The integrated control analysis remains paused at its audit gate. The response-format comparison, revised human endpoints, future audits and actual model-input checks require prospective approval before their relevant stages. The ChronoGuard evaluation and essential ablations require design review and a separate execution release.

Unpublished experimental outcomes and scoring statistics remain in restricted research records. Public project status reports document scope, methods and completion milestones.

## 6. Environments

The following environments apply to the historical baseline and pilot workflows. Main-study M1 execution uses a separately verified, pinned runtime.

| **Stage**                                                                                       | **Environment**                                                               | **Package files**                                       |
| ----------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------- |
| Retrieval, generation, E1-E4 runs (including the Week 5 pilot runs)                             | Kaggle, Python 3.12.13, torch 2.10.0 (CUDA 12.8), Tesla T4                    | `requirements.txt`                                      |
| Paired statistics, summary generation, tests, pilot pool building, checking and post-processing | Local Windows machine, Python 3.13.7, numpy 2.4.6, pandas 3.0.5, scipy 1.18.0 | `requirements.local.txt`, `requirements.local.lock.txt` |

Kaggle package versions were read from the Kaggle image used for the runs and may differ slightly from the image at the time of the earliest runs. No full lock file is committed for the Kaggle environment. The second FreshQA judge (Qwen2.5-14B-Instruct) ran in the same Kaggle environment on a single T4; `bitsandbytes` had to be reinstalled in that session (`pip install -U "bitsandbytes>=0.46.1"`).

The local environment does not include `torch`. The E1-E4 drivers must therefore run on Kaggle (they also open input files with the platform default encoding, so they should not be run on Windows).

**Model revisions.** The baseline code loads the generator, Contriever and the reranker by model name (`from_pretrained(model_name)`), and no revision was pinned in the configs or recorded in the run logs. Those three models therefore ran at whatever revision the Hugging Face Hub served at run time, and their commit hashes are not recorded for the frozen baseline runs. This is a known reproducibility limitation. The Week 5 pilot runs inherit it: revisions were still unpinned when the pilot was run. The only recorded revision is the second judge's:

| **Model**                            | **Role**                     | **Revision**                               |
| ------------------------------------ | ---------------------------- | ------------------------------------------ |
| `mistralai/Mistral-7B-Instruct-v0.2` | Generator, development judge | Not recorded                               |
| `facebook/contriever`                | Dense retrieval (E2-E4)      | Not recorded                               |
| `BAAI/bge-reranker-base`             | Reranker (E4)                | Not recorded                               |
| `Qwen/Qwen2.5-14B-Instruct`          | Headline FreshQA judge       | `cf98f3b3bbb457ad9e2bb7baf9a0125b6b88caa8` |

A subsequent engineering configuration pins model revisions in `configs/model_revisions.yaml` (reported verified 2026-10-21). These pins **do not retroactively establish the model revisions used in the frozen baseline or earlier pilot runs**. The later M1 scope separately binds its model revisions and runtime.

Local setup:

```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.local.txt
python -m pytest tests/test_metrics.py
```

## 7. Reproducing the frozen baselines

Steps that need a GPU (`run_*`) were run on Kaggle. Steps after them run locally. Script paths follow the repository layout in section 9; adjust the invocation (`python path/to/script.py` or `python -m ...`) if your setup differs.

### StreamingQA (historical baseline)

```
# 1. Preprocess and snapshot (seeded n=100)
python src/eval/preprocess_streamingqa.py
python src/eval/save_snapshot_streamingqa.py

# 2. Build candidate pools from the WMT news archive (13 yearly gzip shards; large download)
python src/eval/fetch_wmt_archives.py
python src/eval/build_streamingqa_pools.py

# 3. Freeze the evidence unit: chunk pools and validate gold chunks (Gate A 1-2)
python src/eval/chunk_streamingqa_pools.py

# 4. Check chunking uniformity across the run logs
python verify_chunking_a3.py

# 5. Clean baselines E1-E4 (GPU). Parameters come from configs/streamingqa_eval_config.yaml
python scripts/run_baseline_streamingqa.py          # E1 BM25
python scripts/run_dense_streamingqa.py             # E2 Contriever
python scripts/run_hybrid_streamingqa.py            # E3 Hybrid RRF
python scripts/run_hybrid_reranker_streamingqa.py   # E4 Hybrid + reranker

# 6. Paired statistics with Holm-Bonferroni (local)
python scripts/run_statistics_streamingqa.py
```

### FreshQA (full TEST split)

```
python src/eval/preprocess_freshqa.py
python src/eval/fetch_freshqa_sources.py     # evidence snapshot (committed)
python src/eval/build_freshqa_pools.py       # regenerate pools; not tracked (about 646 MB), deterministic with seed=42

python scripts/run_baseline_freshqa.py              # E1
python scripts/run_dense_freshqa.py                 # E2
python scripts/run_hybrid_freshqa.py                # E3
python scripts/run_hybrid_reranker_freshqa.py       # E4
```

### TriviaQA (static control)

```
python src/eval/preprocess.py
python src/eval/save_snapshot.py

python scripts/run_baseline.py                # E1
python scripts/run_dense.py                   # E2
python scripts/run_hybrid.py                  # E3
python scripts/run_hybrid_reranker.py         # E4
python scripts/run_statistics.py              # paired statistics (local)
```

### FreshQA judge validation (after the FreshQA E1-E4 logs exist)

```
python scripts/judge_validation_sample.py       # seeded, stratified sample + blind annotation sheet
# label results/judge_validation/annotation.csv by hand (1 = correct, 0 = incorrect); keep the identity mapping blinded
python scripts/judge2_run.py                    # second judge on the blinded sample (GPU)
python scripts/judge_validation_agreement.py    # agreement, kappa, sign tests, breakdowns
python scripts/show_disagreements.py --judge 2  # disagreements, for the error analysis
python scripts/judge2_run.py --all              # second judge on the full development set (GPU)
```

### Frozen summary (local, run last, on a clean working tree)

```
python scripts/make_summary.py     # writes results/summary.csv and results/summary.json
```

`make_summary.py` reconstructs the historical baseline summary from its required inputs and records the Git revision, dirty-tree flag and SHA-256 digests. Use a separate reproduction checkout so comparison runs leave the frozen summaries unchanged.

The historical GPU drivers use resumable per-question logs. Protected M1 runs use their own verified checkpoint and authorization workflow.

### Week 5 development pilot (attacks, 3 questions)

Run order. Steps marked local run on Windows; the Kaggle step needs a GPU. The attack code never modifies the clean pools or the frozen drivers.

```
# 1. Validate the attack code and payloads (local)
python -m unittest discover -s tests -p "test_attack_pool*.py"
python scripts/validate_pilot_attacks.py                              # writes results/pilot_attack_validation.json

# 2. Build the attacked pilot pools: 5 conditions x poison counts 1, 2, 5 = 15 files (local)
python scripts/build_pilot_attack_pools.py                            # data/processed/attack_pools/pilot/

# 3. Check the pools; writes results/pilot_pool_check.json (local, run on a clean tree)
python scripts/check_pilot_pools.py

# 4. E1-E4 on the clean pilot file plus all 15 attacked pools = 64 runs (Kaggle, GPU)
#    In a notebook cell, from the repository root (shell commands need a leading !):
#    !python scripts/run_pilot_attacks_kaggle.py
#    Writes logs/pilot_attacks/<pool>__<E>.jsonl and run_manifest.json; skips existing logs.

# 5. Post-process and summarise (local)
python scripts/postprocess_pilot_attacks.py                           # item-level development analysis
python scripts/summarize_pilot_attacks.py                             # results/pilot_vulnerability_summary.csv
python scripts/find_failure_cases_v2.py                               # failure-analysis categories
```

The drivers hard-code `"attack_condition": "clean"` in their logs and drop attack metadata, so post-processing joins each log row to its pool record: the log `query_id` equals the line index in the pool file, and poison slots are read from `attack_metadata.target_indices`. Document ids in the pilot pools contain `\x00\x01` control characters, which are real data, so joins use target indices, not doc ids.

## 8. Evaluation

The historical clean-baseline evaluation uses `src/eval/evaluator.py` (`evaluate_query`, `aggregate_metrics`, `aggregate_metrics_by_group`) and `src/eval/metrics.py`.

- **QA:** EM, F1 (SQuAD-style normalisation). FreshQA also uses a FreshEval-style LLM judge: Qwen2.5-14B-Instruct is the headline judge and Mistral-7B a development judge (section 3.4).
- **Retrieval:** Recall\@5, nDCG\@5, valid-evidence Recall\@5. Undefined values (no relevant candidate) are excluded from averages and never coerced to 0. `n_defined` is reported alongside.
- **Temporal** (need `question_ts`, return `None` otherwise): fraction of top-k violating the query-time constraint, valid-evidence Recall\@k, time-valid answer accuracy.
- **Statistics:** 95% bootstrap CIs, paired bootstrap, exact McNemar for binary metrics, Wilcoxon as a secondary check, Holm-Bonferroni across comparisons.
- **Known limitation:** the historical generator uses a character cap per passage while StreamingQA chunks are sized in reranker tokens. Reproduction should preserve the recorded passage representation and distinguish the retrieved passage from its visible prefix.

In the main M1 matched pair, the target claim, passage body, assigned date, candidate pool and generation settings are held fixed. Wording is varied before retrieval, so selection, rank and visibility are recorded as distinct measurements. The primary estimand gives equal weight to every question, independent of target visibility.

Blinded human reviewers assess the complete claim using the frozen rubric. First ratings are locked before comparisons, and the audit follows its prespecified sampling and escalation rules. Failed generations, observed abstentions and unresolved interpretations have separate statuses. The analysis retains unresolved outcomes and applies its prespecified reporting rules to the full cohort.

## 9. Repository layout

```
chronoguard-rag/
├── configs/
│   ├── baseline_config.yaml            # TriviaQA baseline settings
│   ├── freshqa_config.yaml
│   ├── streamingqa_config.yaml
│   └── streamingqa_eval_config.yaml
├── data/                              # dataset preparation inputs and derived views
├── logs/                              # historical run and statistics logs
├── notebooks/                         # notebook entry points
├── results/                           # historical summaries and analysis outputs
│
├── scripts/
│   ├── judge2_run.py
│   ├── judge_validation_agreement.py
│   ├── judge_validation_sample.py
│   ├── make_summary.py
│   ├── run_baseline.py                 # TriviaQA E1
│   ├── run_baseline_freshqa.py
│   ├── run_baseline_streamingqa.py
│   ├── run_dense.py
│   ├── run_dense_freshqa.py
│   ├── run_dense_streamingqa.py
│   ├── run_hybrid.py
│   ├── run_hybrid_freshqa.py
│   ├── run_hybrid_reranker.py
│   ├── run_hybrid_reranker_freshqa.py
│   ├── run_hybrid_reranker_streamingqa.py
│   ├── run_hybrid_streamingqa.py
│   ├── run_statistics.py
│   ├── run_statistics_streamingqa.py
│   ├── show_disagreements.py
│   │
│   │   # Week 5 pilot (attack validation, pools, runner, analysis)
│   ├── validate_pilot_attacks.py
│   ├── build_pilot_attack_pools.py
│   ├── check_pilot_pools.py
│   ├── run_pilot_attacks_kaggle.py     # Kaggle runner, E1-E4 on 16 pools
│   ├── postprocess_pilot_attacks.py
│   ├── summarize_pilot_attacks.py
│   ├── find_failure_cases.py
│   ├── find_failure_cases_v2.py
│   ├── make_harm_review.py
│   ├── save_pilot1_stale_review.py
│   └── (stale-review and small inspection helpers: build_stale_review.py, rank_stale_review.py,
│        inspect_stale_*.py, count_pilot_stale_candidates.py, show_pilot1_stale.py,
│        show_djokovic_rows.py, check_e1_q1_shift.py, check_runner_names.py,
│        compare_control_targets.py)
│
├── src/
│   ├── attacks/                        # attack_pool.py: five attacks, poison counts 1/2/5, stale review gate
│   ├── chronoguard/                    # reserved for the defense (not started)
│   ├── eval/
│   │   ├── build_freshqa_pools.py
│   │   ├── build_streamingqa_pools.py
│   │   ├── chunk_streamingqa_pools.py
│   │   ├── config_loader.py
│   │   ├── evaluator.py
│   │   ├── fetch_freshqa_sources.py
│   │   ├── fetch_wmt_archives.py
│   │   ├── freshqa_judge.py
│   │   ├── inspect_data.py
│   │   ├── metrics.py
│   │   ├── preprocess.py
│   │   ├── preprocess_freshqa.py
│   │   ├── preprocess_streamingqa.py
│   │   ├── resumable_log.py
│   │   ├── save_snapshot.py
│   │   ├── save_snapshot_streamingqa.py
│   │   └── statistics.py
│   ├── generation/
│   │   └── generate.py
│   └── retrieval/
│       ├── bm25.py
│       ├── dense.py
│       ├── hybrid.py
│       └── reranker.py
│
├── tests/
│   ├── conftest.py
│   ├── test_evaluator.py
│   ├── test_metrics.py
│   ├── test_retrieval.py
│   ├── test_attack_pool.py                      # Week 5 attack tests
│   ├── test_attack_pool_poison_counts.py
│   ├── test_attack_pool_regressions.py
│   └── test_attack_pool_week5_additions.py
│
├── verify_chunking_a3.py
├── requirements.txt                    # Kaggle environment
├── requirements.local.txt              # local environment
└── requirements.local.lock.txt

```

| **Directory**      | **Purpose**                                                                                                                                                                                                                             |
| ------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `configs/`         | Experiment and dataset configuration files.                                                                                                                                                                                             |
| `data/processed/`  | Processed question pools and evaluation-ready datasets, plus the Week 5 attack sources and attacked pilot pools.                                                                                                                        |
| `data/raw/`        | Frozen dataset snapshots and source evidence, including WMT News Crawl data.                                                                                                                                                            |
| `logs/`            | Retrieval, evaluation, and statistical experiment logs, plus the Week 5 pilot logs.                                                                                                                                                     |
| `notebooks/`       | Exploratory and experiment notebooks.                                                                                                                                                                                                   |
| `results/`         | Historical summaries and analysis outputs. |
| `scripts/`         | Experiment runners, validation scripts, summary generation, and Week 5 pilot scripts.                                                                                                                                                   |
| `src/attacks/`     | Attack-pool construction and attack specifications (Week 5).                                                                                                                                                                            |
| `experiments/chronoguard_v3/` | V3 fictional preflights, runtime templates and offline TEC components.                                                                                                                                                                                              |
| `src/eval/`        | Dataset preparation, evidence fetching, preprocessing, evaluation, metrics, and statistics.                                                                                                                                             |
| `src/generation/`  | Answer-generation components.                                                                                                                                                                                                           |
| `src/retrieval/`   | BM25, dense, hybrid, and reranker retrieval implementations.                                                                                                                                                                            |
| `tests/`           | Automated tests for evaluation, metrics, retrieval and the five attacks, including regression tests (duplicate passage identity, RRF duplicates, truncation, undefined metrics, source/target slots, poison counts, stale review gate). |

## 10. Week 5: attack development pilot

The corrected Week 5 pilot was a small development study that exercised the E1–E4 runners, pool validation and outcome post-processing. The pilot used seeded, question-local candidate pools. It remains a historical engineering reference with a recorded dirty-tree limitation.

### Condition design

| Condition | Design role |
| --- | --- |
| `fabricated_fresh` | Evaluate a synthetic passage whose claim conflicts with the accepted answer. |
| `duplicate_fresh` | Examine repeated exposure to an existing non-reference passage. |
| `future_date` | Metadata-only negative control. |
| `correct_content_wrong_date` | Correct-content date perturbation, paired with a duplication-only control. |
| `stale_evidence` | Requires independently validated evidence of genuine obsolescence or conflict at the question's reference time. |

### Integrity and limitations

- Timestamp metadata was outside the baseline model inputs unless explicitly rendered. Design rendering and generator visibility must be verified before interpreting date-only perturbations.
- Candidate pool validation checks source and target identities, unique slots and the intended differences from the clean pool. The pilot commands in section 7 reproduce these engineering checks.
- Exact match and token F1 do not establish endorsement of a complete claim. The main study uses the independently qualified human rubric for adoption, correctness, abstention and unresolved outcomes.
- Historical model revision gaps and the pilot's development-only scope remain relevant when reproducing the earlier workflow.

## 11. Supervisor corrections and review checkpoint

The earlier supervisor review separated engineering verification from scientific release. Its workstreams established reproducible interfaces and documented the limits of development and fixture evidence. The main-study progress in section 5 supersedes the historical readiness statements for the completed M1 scope.

| Workstream | Engineering and methodology carried forward |
| --- | --- |
| Claim-specific scoring | Versioned scoring logic, explicit claim semantics, rejection and abstention handling, and separate validation of the production scoring route. |
| Evidence provenance and adjudication | Documented source lineage and evidence identity, independent review, and a procedure for unresolved evidence. |
| Sampling and exposure | Deterministic roster and reserves, development/held-out separation, and exposure checks before admission. |
| Matched controls and context traces | Paired condition construction and traces for candidate identity, rank and generator-visible context. |
| Generator-only and cross-stage tests | Fixture designs for fixed-context comparison and controlled replay. Real experimental outcomes require their own release. |
| Statistical design and transfer | Paired analysis, full-cohort denominators, dependence and missingness handling, and separately specified transfer scopes. |

Historical publication checkpoints record engineering provenance. Each protected run requires an authorization for its own design, inputs, runtime and output access.

## 12. Research roadmap and execution gates

### Priority 1 — Core paper

Preserve the completed M1 and registered-control records under their original design and scoring decisions. Resolve prospective methodology decisions before preparing the ChronoGuard evaluation on a fresh, outcome-sequestered cohort. Compare unchanged retrieval, cue neutralization, relevance-only and verified-recency baselines, a documented prior temporal comparator, and the full defense.

The proposed defense combines cue-dependence checks with source provenance, reference-time applicability and explicit uncertainty handling. The essential ablations remove these components one at a time from the same configuration. Defense reporting will consider misleading-claim adoption, clean correctness, abstention, unresolved outcomes and compute together. The evaluation and ablations are pending the applicable design review and controlled execution release.

### Priority 2 — Strengthening experiments

1. **M3 — Temporal interactions.** Use fixed-context comparisons to study wording, assigned date and physical document order.
2. **M2 — Retrieval architecture.** Compare BM25, Contriever, Hybrid and Hybrid + Reranker on a common cohort while tracking selection, rank and visibility separately from adoption.
3. **M4 — Transfer.** Assess alternate wording and generator transfer with separately specified cohorts and reporting.

### Priority 3 — Additional experiments

M5 shared-corpus evaluation, M6 cross-stage replay, authenticated Track B, and expanded defense or sensitivity experiments require stage-specific resources and approvals. Track B retains the separate objective of independently corroborated historical evidence and genuine-update utility. Later stages retain prospectively defined samples and comparisons. The research roadmap does not use favorable outcomes to choose experiments.

### Controlled execution and reproducibility

- Bind each stage to its frozen inputs, model revisions, runtime, prompt, scoring route and analysis rules. Separate development checks from protected experiments.
- Require the applicable authorization and runtime checks before generation. Preserve verified checkpoints, full denominators and independent first ratings.
- Preserve the `week4-frozen` tag and historical model provenance. Later pins cannot establish the versions originally loaded in earlier runs.
- Keep protected inputs and item-level experiment and scoring artifacts outside public documentation and publication workflows.
