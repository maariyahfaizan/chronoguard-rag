# ChronoGuard-RAG V3 — novelty audit and experimental implications

**Audit date:** 24 December 2026

**Disposition:** provisional literature audit; full-text and comparator feasibility gates remain open.

**Companion:** [novelty_matrix.csv](novelty_matrix.csv)

## 1. Coverage and search process

The supervisor's 24 December V3 experimental directive defines the 11 mandatory works and the M1–M6/TEC comparison axis. All 11 have a dedicated row. Two additional close methodological works were identified and included: Wan et al. (2024), which tests minimally changed evidence prefixes, and Wallat et al. (2026), which examines actual factual updates and contextual conflict. The 13-row table uses 25 columns, including direct paper URLs, section/page evidence (where accessible), controls, denominators, reported findings, limitations, artifact and reproduction status, module overlap, track distinction, defense and action.

This is a targeted citation and novelty audit, **not a systematic review**. Searches used named titles/authors, arXiv IDs, paper PDFs and repository links, then related queries combining temporal conflict, freshness/recency, header/prefix, date manipulation, ranking, controlled counterfactuals, poisoning, applicability, historical revisions, evidence endorsement and defense. ACL Anthology proceedings and available arXiv text were prioritized. Repository pages and paper-linked artifacts were inspected when reachable. Indexed literature summaries were used only to identify leads and flag limitations when the original was inaccessible; they are not primary-source page verification. The 2025 recency reranking paper's accessible 2026 revised manuscript was used and dated in the matrix. No priority claim is established by this non-exhaustive search.

**Inclusion:** supervisor-mandated works regardless of access; additionally, studies directly evaluating (a) minimally modified conflicting evidence, (b) genuine temporal knowledge conflict and validity, (c) observable passage ranking and answer selection, or (d) a defense mechanism that plausibly duplicates a proposed TEC component. General RAG, generic security and temporal group-fairness papers without those direct interventions/comparisons were not included as individual rows. For example, [ChronoBias](https://aclanthology.org/2025.findings-emnlp.405/) is a relevant adjacent time-conditional fairness benchmark, but not a test of the same evidence-cue contrast; [Bounded Provisional Visibility](https://arxiv.org/abs/2610.05826) addresses ingestion exposure rather than the proposed fixed-content evidence wording contrast. Both remain leads for a broader related-work section.

**Coverage ledger:** 11/11 required works identified; original full methods/experiments/limitations were inspected for five required works and both additional ones (7/13 total). Six required preprints remain inaccessible as original full text in this session. Even where paper and repository are accessible, exact artifact release/reproduction has not been demonstrated. No primary paper's absence of a matching experiment was inferred merely from missing access. None of the external experiments has been reproduced.

| Status | Works |
|---|---|
| Full-text inspection, reproduction not performed | R01 Chiang & Lee; R02 Fang et al.; R03 Kurfalı & Östling; R08 FRESCO; R09 Re3; R12 Wan et al.; R13 Wallat et al. |
| Original full-text unavailable; provisional, open | R04 Stale-Document Poisoning; R05 EvoTrustRAG; R06 ToxicRAG; R07 RAG-NAROK; R10 Prevented is Not Protected; R11 RAGuard |

Before freeze and manuscript preparation, retrieve the missing primary PDFs (including any supplementary materials), log actual version dates, replace indexed-summary locators with original section/page locators, check treatment ablations and exact comparator formulas, review code/licenses and update all affected conclusions. Preserve versions rather than silently replacing a previous audit. A search update is also necessary before any priority claim.

## 2. What can and cannot be claimed

**Do not claim the first freshness attack, the first date-induced conflict error, the first recency bias in reranking, the first attack based on recency/authority, the first stale-document poisoning, or the first temporal/conflict-aware counterfactual defense.** The prior literature already covers these concepts. Similarly, prior research has used matched clean/poison/defended conditions and distinguished prevented from introduced failures: these are methodological standards to adopt rather than contributions to claim.

The most promising contribution remains the *joint experimental identification* of a particular verbal-freshness cue's incremental effect with the underlying misleading proposition fixed and metadata/placement/protocol held constant; stage-specific observable effects on ranking, visibility and target endorsement; the interaction of verbal wording with assigned date and document order; and selectively altering evidence handling under independently corroborated temporal applicability. Fang et al.'s Section 5.4 supplies specific gap motivation but does not establish priority over later 2026 publications. R12 existing prefix interventions and R06/R07 update framing mean a general claim about wording is too broad. The proposed experiment is bounded by tested cues, models, pools and approved cases. No confirmation of an effect or of an unprecedented method follows from literature alone.

| Module | Defensible role | Novelty boundary and closest work |
|---|---|---|
| M1 | Primary paired all-eligible target-adoption contrast on E4; fixed evidence body and date | Strongest candidate incremental causal contrast. R01, R02, R06, R07, R12; full-text check R04/R06/R07 required. Do not imply real timestamps or genuine updates from a manipulated label. |
| M2 | Same eligible questions across E1–E4; retrieval, rank, visibility, correctness, target endorsement, missingness | Mechanism/architecture characterization, not first comparison of retrievers. R02, R06, R07, R10. Distinguish failure to retrieve from rejection after visible retrieval. |
| M3 | Generator-only balanced wording×assigned date×order; both full propositions visible; order-average the interaction | Date swap R01/R04 and physical order R03 are prior. Specific joint interaction is plausible, conditional on full-text checks and results. |
| M4 | Two extra wording families, alternate model; optional approved FreshQA | Robustness/transfer, not independently first or primary effect. R01, R02, R03, R06, R13. |
| M5 | Approved shared-corpus scale check | External-validity extension beyond local pools, not first large/sampled-corpus attack. R02/R06/R07/R09. No production-wide claim. |
| M6 | Cross actual retrieval list with rendered header state, preserving input exactly if target absent | Stage-specific controlled replay, not first counterfactual evaluation. R10/R11 must be checked for method equivalence. Do not label as full causal mediation. |
| TEC | Selective evidence policy using raw-vs-neutral score/rank cue dependence and independently observable applicability states | Most exposed novelty claim. R04 applicability, R05 evolution/intervention, R09 relevance/recency, R11 counterfactual influence. Added predictive/utility value, not a renamed heuristic, must be shown against F0–F3 and TEC ablations. |

## 3. Resource-conscious decisions to propose

These are recommendations, not approvals or replacements for the supervisor's directive.

1. **Fulfil the date-only control** from R01 as part of a qualified M3 implementation. Compare at common outcomes where possible; keep source paper binary task differences explicit.
2. **Prioritize R04 and R05 full PDFs today**; R06/R07 next for primary contrast ablations; R10/R11 for replay and defense methodology. Ask supervisor or authors for accessible primary versions and artifact release details. Do not declare any row cleared until those materials have been inspected.
3. **F3 comparator decision:** R05 EvoTrustRAG is the highest scientific overlap. If reproducible with permissible inputs and time, use it. In parallel establish feasibility of R04's fixed date-aware reranker as a lighter alternative (exact formula/normalization/config and metadata admissibility must be verified). R09 Re3 is a published fallback if its repository/configuration can be accessed. Select at least one credible, comparable F3 with supervisor agreement before execution; explicitly report unresolved availability and any adaptation. Never call a hand-written proxy an exact reproduction. R11's extra generation costs may make it a secondary comparison, not a reason to ignore its conceptual overlap. If prior comparisons cannot be made, obtain an explicit narrowed-scope decision rather than dispensing with F3.
4. **Retain F0/F1/F2**: unchanged E4; neutralization alone; relevance-only and simple relevance+verified-recency. The F1 contrast is essential: if TEC is no better than cue neutralization, do not claim incremental defense value. Compare on identical eligible items, observable evidence and cost. Record unknown applicability rather than substituting benchmark answer labels; gold is only for blinded assessment, never defense input.
5. **Track B**: evaluate authorization and feasibility of FRESCO first (public proceedings and artifact lead), in parallel request the R04 verified reversals. R13 is a secondary opportunity. Do not automatically accept a Wikipedia revision date as a fact's effective validity interval. Require independent provenance, evidence authenticity, answer/target and temporal applicability checks at the reference time. Confirm exposure separation, license and reviewer capacity. Maintain Track A and B denominators separately. If impossible, formally defer historical claims instead of relabeling synthetic/benchmark-relative cases as historical truth.
6. **Use aligned evaluation from R10**: pair defended/undefended and clean/poison outcomes, track introduced failures and prevented endorsements separately, report target mention vs actual endorsement, abstention, correct updates, utility and latency. Use the approved missingness policy and source-cluster aware inference. Do not reinterpret other papers' ASR or ranking measures as ChronoGuard's all-eligible risk difference.
7. **Protect time:** focus on M1–M3 and credible F3 feasibility while qualifying evidence and scoring; run M4–M6 only within the supervisor-approved resource and gating plan. Any blocked module requires a written scope decision, not an asserted pass. The four-week objective is a deadline for a defensible, complete report subject to these gates, not a promise of positive outcomes.

## 4. Provisional contribution language for discussion

We propose a controlled measurement framework for the incremental influence of verbal freshness cues on conflicting evidence in RAG, distinct from changing the claim content or assigning different dates. We evaluate target endorsement over a common eligible question population, characterize retrieval and generator-stage behavior and test the interaction of wording, assigned date and evidence order. We assess whether a temporal evidence verification policy adds value beyond neutralizing cues and prior temporal/conflict-aware methods, while preserving useful genuinely current evidence. Historical applicability conclusions are restricted to independently corroborated examples.

This is wording for proposal discussion only. Do not convert it to a completed-results claim before the experimental and novelty gates pass.

## 5. Acceptance / handoff

- CSV structure: unique records, nonempty required fields, stable identifiers R01–R13 and one audit date. Verify UTF-8/CSV parsing; no scientific evidence or private case IDs included.
- Full-text reviews remaining: R04, R05, R06, R07, R10, R11. Artifact license/version checks and reproduction plans remain open throughout.
- Before any protected operation: obey V3 intake, reviewer, scoring, runtime and authorization gates. This audit neither authorizes main execution nor changes the frozen historical studies or D01–D14 decisions.
- The literature audit is **provisional**; review/update is required before the benchmark/protocol freeze and again before submission. No experiment, external artifact execution, clone of prior authors' code, or model inference was performed.
