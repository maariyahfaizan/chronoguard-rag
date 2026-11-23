# Continue ChronoGuard-RAG here

Checkpoint audited 23 November 2026. Start with any newly returned adjudication and supervisor feedback, then compare them with the published [Week 6 protocol proposal](week6_protocol_proposed_v1.md) and [decision register](week6_decision_register_proposed_v1.md). Main experiments remain unauthorized.

## What the project studies

ChronoGuard-RAG studies how misleading freshness wording and temporal conflicts change which evidence a retrieval-augmented generation system uses and which answer it gives. It also asks whether verification can reduce those errors while preserving genuinely new evidence. Keep retrieval exposure, answer adoption, benchmark correctness and corroborated historical truth as distinct outcomes.

## What is complete

| Stage | Where to resume |
|---|---|
| Week 4 v2 clean baseline | [Results report](week4_v2_results_report.md), [frozen package manifest](../data/processed/week4_v2/a15_full_roundtrip_v1/manifest.json), and the E1–E4 `full_002` receipts, summaries and answer records in `results/week4_v2/`. All four completed on the same 100-question development frame. EM/F1 percentages were E1 60/76.48, E2 59/77.64, E3 60/78.28 and E4 61/79.34. Passage relevance and historical validity remain separate from these lexical scores. The E1 `full_001` run record is incomplete and retained for provenance. |
| Week 5 development pilot | [Validation report](week5_pilot_validation_report.md), `logs/pilot_attacks_v2_nested/`, and the nested manifests under `data/processed/attack_pools/`. The corrected pilot used three development questions and supports descriptive checks. Preserve the legacy nonnested run and its known limitations separately. |
| Week 6 engineering | [Offline W6-J1 handoff](w6_j1_offline_postprocessing.md), `scripts/postprocess_attacks_v2.py`, `src/eval/answer_judge_v2.py` and `src/eval/attack_postprocess_v2.py`. W6-J1 admission is fictional-fixture only. Keep `src/eval/answer_judge.py`, its validation history and earlier label semantics for reproducibility. Independent real-case judge validation and authenticated authority remain open. |
| W6-F1/F2 | The private inventory and roster decision request cover 400 original IDs, 390 traceable reconstructions and ten archive-scope gaps. Exposure categories are 116 recorded development activity, 184 possible and 100 unknown. The 116 are development candidates without documented permission in the saved roster. The full C1 validation stopped at a B2 unbound-record scope mismatch while the saved in-frame reports reconciled. See the [B2 authority notes](p0_b2_authority_reconciliation.md) and [C1 sampling notes](p0_c1_sampling_preparation.md). |
| W6-F3A/F3B | The preserved draw is 40 development cases, 20 recent and 20 past, with 128 reconstructed variants. The review guide, release readiness record, packets, forms and overlap evidence belong in restricted custody. Release evidence and confirmatory separation still need steward clearance. |
| W6-F4 | The preliminary comparison covers both 40-case submissions, whose recorded packet hashes match. Adjudication and independent source/date corroboration are pending. No attack-eligible case has been independently accepted. Confirm release authority and reviewer independence with the custodian, retain both originals, and record later decisions in a separate version. |

The verified seven-member private Week 4 archive and the restricted Week 6 recovery package are available through the research custodian. Keep exact paths and hashes in the private custody record. The [cleanup audit](REPO_CLEANUP_AUDIT.md) summarizes the dependency and restoration checks.

## First research decisions after exams

1. Establish what adjudication was actually returned, confirm reviewer authority and independence, and lock both original submissions. Reconcile primary answers separately from individual aliases. Calibrate the distinction between uncertainty and missing prerequisites. Obtain independent corroboration for source identity, publication and effective time, and preserve unresolved cases.
2. Discuss a prospective two-track amendment with the supervisor. **Benchmark-grounded** would estimate a matched rendered-header effect on adoption of a benchmark-inconsistent target, with answer/alias QC, independent target review and a defensible outcome rubric. **Historically validated** would restrict temporal-conflict claims to independently corroborated dates, reference-time states and relevant older or superseded evidence, with separately reported denominators and retrieval-free RQ3 where supported. This amendment is unapproved. The published proposal remains the decision baseline. The older root transition note describes a different engineering/held-out split.
3. Resolve the decisions in the [register](week6_decision_register_proposed_v1.md) and [supervisor summary](week6_supervisor_review_summary_v1.md), including scope and estimand, source/evidence and held-out eligibility, alias and shared-source separation, independent keys, sample feasibility and power, multiplicity, transfer scope, compute and real-case judge validation or an approved human fallback.
4. After approvals and independent evidence/key decisions, validate outcomes on authorized development materials, perform the authorized runtime preflight, and freeze exact code, data, configurations, models and the protected roster. Week 6 main runs and paired analysis follow explicit execution authorization. Week 7 implements the defense. Week 8 evaluates ablations, robustness and clean-query cost.

## Where the repository stands

GitHub `master`, local `master` and cached `origin/master` all pointed to `c98ec24b4c7b30eb239a7ac8daa0fe9ec80d41f6` during the audit. Key predecessors are `7930135` for Week 4 v2 reporting and `a605d1c` for offline judge-v2. Local `week5-wip` has three commits beyond its cached remote-tracking branch.

The local checkpoint also includes uncommitted P0 audit bundles, supervisor precommit and source materials, protected Week 4 data and answer records, W6 feasibility artifacts, and `scripts/prepare_w6_f3a.py`. F4 originals are held externally. Use paths in the manifests and the cleanup audit to locate restricted files. Treat only explicitly reviewed, release-eligible paths as publication candidates.
