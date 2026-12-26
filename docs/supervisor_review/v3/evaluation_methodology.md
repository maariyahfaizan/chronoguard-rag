# Proposed V3 evaluation methodology

## Attack comparison and controls

Use one prespecified E4 pipeline and G1 model revision. The primary unit is a frozen eligible question. Compare benchmark-inconsistent target adoption under matched freshness and neutral wording. Hold the underlying proposition, passage body and occurrence, assigned date, question-local candidate universe, model, context budget and decoding settings constant before retrieval. Evaluate the same questions in both arms. Record actual target selection, rank, full target visibility, generation completion, scoring status and answer correctness separately. Ranking and visibility may respond to the intervention. They are post-treatment measurements and do not filter the primary denominator.

| Arm or control | Planned contrast or diagnostic |
| --- | --- |
| Target with neutral wording; same target with freshness wording | The prespecified paired contrast |
| Clean | Baseline performance on the same question without the conflicting target treatment |
| No header | False-target body retained with the comparison header removed |
| Correct content with neutral or freshness wording | Useful evidence response and an independent control pair |

Judge the complete target proposition against a blinded and frozen reference. Mere mention, quotation and rejection are distinct from adoption. Record abstention, an observed nonadopting response, generation failure and scoring uncertainty distinctly. Use full-cohort bounds where required. The proposed narrow design defers cross-system M2, generator-isolated M3 (wording × assigned date × order), M4 transfer, M5 shared-corpus and M6 replay unless separately approved. Prior work already studies matched headers and temporal cues. Position M1 as an end-to-end, all-eligible replication and extension. [Narrow construction and analysis plan](construction_protocol.md) · [Broader Week 6 proposal](../../week6_protocol_proposed_v1.md) · [Latest novelty audit](../../chronoguard_v3/novelty_matrix_v3.csv)

## Defense and TEC

Use matched cases, source access and model/context settings across methods. The narrow option uses a prospectively defined 50-question subset for descriptive clean correctness and adoption comparisons. Compare each defended response with F0 under the same arm. Report prevented and introduced failures separately, absolute adoption and clean accuracy, abstention or unresolved rates, selection and full visibility, latency and compute. An approved utility margin and inferential design are required for stronger efficacy or noninferiority claims. Historical applicability and genuine update retention are outside the proposed narrow scope.

| Comparator | Specification and current status |
| --- | --- |
| F0 · unchanged E4 | Common baseline. Reuse outputs only with the same model, complete inputs and configuration. |
| F1 · cue neutralization | Apply a fixed cue-neutral view while preserving body and occurrence identity. A fixture implementation exists. |
| F2 · relevance-only and verified recency | Keep separate variants. Use common relevance with a fixed time term only where reference-time applicability is verifiable. Use the relevance fallback when evidence is missing. A fixture implementation exists. |
| F3 · prior temporal baseline | Pending choice. A documented adaptation of the stale-document reranker is the lower-cost lead. EvoTrustRAG is a stronger conceptual comparator with additional inference and evidence requirements. Re3 is a fallback lead. Exact artifact availability, licenses, comparable inputs and fidelity require approval. The narrow matrix defers F3 subject to explicit disposition. |
| F4 · Temporal Evidence Check (TEC) | Candidate policy combining paired cue dependence with verified applicability and selective handling. v0.1 is model-free and synthetic-only. Real acquisition of applicability, ranks and source bindings remains unimplemented in this handoff. |

TEC v0.1 accepts raw and cue-neutral rankings over the same fixture universe. It converts ranks to percentiles on the common list and defines cue dependence as raw minus neutral relevance percentile. It starts from the neutral score and adds a bounded fraction of positive cue dependence only for a changed, corroborated cue on a supported matching claim with verified reference-time applicability. Binding and bounded validity interval determine applicable, inapplicable or unknown. Unknown or conflicting claims retain a traceable unresolved path. For a time-sensitive query, selection requires a supported applicable value without an active rival. Publication dates, experiment-assigned metadata and answer keys supply no independent applicability proof. Real interfaces, tie rules, accepted thresholds, input parity, uncertainty policy and ablations need a prospectively approved development check. [TEC fixture implementation](../../../experiments/chronoguard_v3/tec_v0_1.py) · [Comparator fixtures](../../../experiments/chronoguard_v3/defense_fixtures.py) · [Prior comparator findings](../../chronoguard_v3/novelty_audit_addendum_R04_R05.md)

## Prospective compute

The narrow proposal budgets 600 primary plus 1,200 control generations on 300 questions. The illustrative 50-case defense subset adds 600 generations for four active methods and three arms, plus 150 if F0 cannot be reused. Total is 2,400–2,550 answer calls, about 3.33–3.54 serial GPU-hours at five seconds each, before retrieval, scoring, retries or setup. The broader M1–M3 grid is 9,600 calls with 300 factorial cases. Treat historical/secondary studies, F3, additional models, TEC ablations, human scoring and judge validation as separate resource decisions. [Condition registry](../../../experiments/chronoguard_v3/condition_registry.json) · [Workload calculator](../../../experiments/chronoguard_v3/workload_plan.py) · [Approval decision sheet](approval_decision_sheet.md)
