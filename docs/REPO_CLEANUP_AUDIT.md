# CLEAN-1 repository cleanup audit

23 November 2026. The proposal preserves scientific artifacts at their original paths. The only proposed physical removals are 71 enumerated local bytecode caches, subject to review. There are no proposed relocations. [Continue here](CONTINUE_HERE.md) is the repository entry point for restarting the research.

## Inventory and Git state

The pre-document working tree contains **10,582 readable files totaling 16,685,074,696 logical bytes (15.54 GiB)**. Counts exclude the parent `.git/`, empty directories, and inaccessible directory contents. The parent Git object store separately reports 1,637 loose objects, 296.08 MiB and zero packs. Local refs contain 157 reachable commits. Local HEAD, `origin/master` and the read-only GitHub branch query all resolve to `c98ec24b4c7b30eb239a7ac8daa0fe9ec80d41f6` (14 November 2026). Local `week5-wip` is three commits ahead of its cached remote-tracking ref, including the historical rename of the pilot pool checker. At entry there were 117 nonignored untracked files and no staged or tracked edits. The two audit documents bring the visible untracked count to 119.

| Location | Tracked | Untracked | Ignored | Nested Git | Logical bytes |
|---|---:|---:|---:|---:|---:|
| Root files | 9 | 1 | 0 | 0 | 85,035 |
| `audits/` | 91 | 81 | 0 | 0 | 40,893,732 |
| `configs/` | 6 | 0 | 0 | 0 | 27,449 |
| `data/` | 50 | 3 | 13 | 0 | 16,027,335,235 |
| `docs/` | 101 | 11 | 0 | 0 | 1,416,445 |
| `logs/` | 149 | 0 | 0 | 0 | 27,609,726 |
| `results/` | 83 | 20 | 4 | 0 | 323,816,032 |
| `scripts/` | 72 | 1 | 11 | 0 | 498,347 |
| `src/` | 75 | 0 | 32 | 0 | 1,314,320 |
| `tests/` | 59 | 0 | 31 | 0 | 790,813 |
| `.venv/` | 0 | 0 | 9,641 | 0 | 261,194,832 |
| `third_party/` | 0 | 0 | 0 | 38 | 92,730 |
| `notebooks/` (empty) | 0 | 0 | 0 | 0 | 0 |
| **Total** | **695** | **117** | **9,732** | **38** | **16,685,074,696** |

Git enumerates `third_party/streamingqa/` as one untracked directory entry, so its raw ignored listing shows 9,733 entries when the nested directory is included. The table counts its 38 readable files separately, including nested Git metadata. The nested checkout is at `18dc327429333750fbeca32fd4e27f328127774a`. `fetch_week6_wmt_evidence.py` imports its `extraction.py` dynamically, so preserve the checkout and record its external dependency rather than treating it as scratch.

Twenty pre-existing directories denied listing. They are `.pytest_cache/`, `.tmp_review_tests/`, and 18 `.venv/.tmp_*` directories for G2-I1/I2, P0-B1/B2/C1, and P1-A1/A2/B1/C1/C3. Earlier P0 records document the same class of access gap. Their contents and sizes remain unknown and should be treated as REVIEW. No directory links were traversed. File sizes are logical lengths, with filesystem allocation and external private archives outside this total.

## Proposed classifications

| Category | Files | Bytes | Scope |
|---|---:|---:|---|
| KEEP | **517** | 440,953,090 | 466 tracked, 46 untracked, five ignored. Current code/tests/configs and proposals, frozen data and completed baselines, active Week 6 dependencies, local F1–F3B evidence and protected source inputs. |
| ARCHIVE | **298** | 89,306,938 | 229 tracked and 69 untracked. Retain at original paths and label historical in navigation. |
| REMOVE | **71** | 783,382 | Ignored, source-backed local Python and pytest bytecode only. See the exact list below. |
| REVIEW | **9,696** | 16,154,031,286 | 9,656 ignored, two untracked and 38 nested. Includes 9,641 environment files. Preserve pending dependency/custody review. |

The counts classify readable files before these two new documents. The default is KEEP. ARCHIVE covers `logs/{legacy,pilot_attacks,pilot_attacks_v2_nested,week4_post_freeze_smoke}/`, `results/{legacy,judge_validation,smoke_diagnostics}/`, incomplete Week 4 E1 `full_001`, `results/week4_post_freeze_smoke.json`, legacy attack sources and pools, historical P0-S and P0-v2 audit bundles, supervisor G4 submissions v1/v2 and precommit, P0-A5 and P0-A9, the root transition note, the older Week 4 closure and post-freeze notes, the earlier Week 6 held-out starter and development-review-queue note, and the ten scripts identified below. Corrected Week 5 logs are historical scientific evidence and remain essential to reproducing that pilot. The current Week 6 protocol, decision register and G4 v3 navigation retain their existing roles. The non-environment REVIEW set includes raw archive groups except the pinned StreamingQA evaluation input classified KEEP, local code backups, the orphan Python cache, the nested checkout, the untracked I6 reconciliation, and the supplied supervisor original. Preservation applies to both KEEP and ARCHIVE.

## Protected large artifacts and private custody

Seven untracked Week 4 files total **310,686,841 bytes**. A read-only audit streamed each member of the private ZIP and matched all seven paths, sizes and SHA-256 digests to the direct files, verification receipt and transfer manifest. Preserve the archive and its verification receipt under restricted custody. An independent off-machine backup was not verified.

| Exact path | Bytes |
|---|---:|
| `data/processed/week4_v2/a15_full_roundtrip_v1/pool.jsonl` | 59,520,323 |
| `data/processed/week4_v2/a15_full_roundtrip_v1/inputs/streamingqa_control_pools.jsonl` | 1,948,894 |
| `data/processed/week4_v2/a15_full_roundtrip_v1/inputs/streamingqa_eval.jsonl.gz` | 7,455,358 |
| `results/week4_v2/week4_v2_e1_full_002/answers.jsonl` | 60,050,340 |
| `results/week4_v2/week4_v2_e2_full_002/answers.jsonl` | 60,051,173 |
| `results/week4_v2/week4_v2_e3_full_002/answers.jsonl` | 60,672,401 |
| `results/week4_v2/week4_v2_e4_full_002/answers.jsonl` | 60,988,352 |

Keep the rest of the frozen A15 package, E1–E4 receipts and summaries, tokenizer receipt, annotation inputs and labels, posthoc QA, and `results/week4_v2/transfer_manifest.json`. `scripts/week4_posthoc_analysis.py` builds exact ZIP names from the system and `full_002` run suffix. Output persistence derives `results/week4_v2/` relative to its module. The transfer report records seven CRLF/LF text differences. Preserve raw bytes and the exact-path attributes on the frozen control sample and sealed audit files.

Keep the W6-F1 inventory/reconciliation, F2 roster/decision request, F3A fixed draw and reviewer materials, and F3B release and overlap records under `results/week6_feasibility/`. Preserve B1/B2/C1, the screening IDs, rank/exposure records, and the required recovery source ledgers. The [G4 v3 reproducibility dependencies](supervisor_review/g4_submission_v3/reproducibility_dependencies.md) identify logical roots and restricted external dependencies. The P0-S4C historic reviewer material and A17 annotations also remain private where applicable.

F4 materials are held outside the repository. Preserve both original submissions, the preliminary report, comparison and adjudication template. The original submission hashes match the preliminary report, and both embedded packet hashes match the corresponding F3A packet and its manifest entry. Each of the three F4 derivatives has a byte-identical local copy. These are outside the cleanup counts. No completed adjudication was identified in the inspected set. Verify institutional custody and retain any returned adjudication and supporting evidence separately. Keep raw judgments, reviewer identity/access records, original supervisor materials, reconstructed news, and other restricted material outside public Git. The scoped ignore file covers all untracked contents of `results/week6_feasibility/` except the ignore file itself. Material elsewhere still requires explicit publication review.

## Dependency, duplication and classification decisions

Dependency review used index and history enumeration, filesystem traversal including ignored entries, targeted source and test searches, module/CLI inspection, manifest and receipt checks, and direct SHA-256 comparisons. Scanned docs for byte-identical Markdown and DOCX copies and compared same-size files of at least 5 MiB outside the environment. No byte-identical documents were found under `docs/` in those formats. The G4 v1–v3 packages overlap by design and preserve distinct seals and decision states. Main/master history retains tracked scripts and published audits. SHA-256 alone identifies bytes, so historical untracked items still need an independently verified restore source with the required paths.

| Exact path or scoped group | Current purpose and dependency | Reproduction / backup | Proposed action and risk |
|---|---|---|---|
| `results/week4_v2/week4_v2_e1_full_001/answers.jsonl` (untracked, 60,050,340 B) and its `run.json`, `summary.json` | Incomplete E1 provenance. Answer bytes equal `full_002/answers.jsonl`, but the transfer manifest and run receipts distinguish exact paths and status. | Identical answer bytes in verified private archive under `full_002`; the other receipts and path semantics are distinct. | ARCHIVE in place, high risk for removal. |
| `data/raw/streamingqa_eval.jsonl.gz` (ignored, 7,455,358 B) and its A15 input copy | Exact duplicate bytes with different consumers. W6 feasibility/B1/B2 use the raw path and A15 uses the frozen input path. | Both match SHA-256 beginning `263826e3`. The A15 path is in the verified archive. | KEEP both, high risk for removal or path substitution. |
| `data/raw/wmt/news-docs.2008.en.filtered.gz` through `news-docs.2014.en.filtered.gz` and `data/raw/wmt_sorting_key_ids.txt.gz` (ignored) | Seven older-year source inputs consumed by year-pattern code and a 439,101,648-byte sorting-key file. The shards span 0.97–2.99 GB each. Their source inventories and extraction lineage matter. | Upstream availability and rights, complete local independent backups and exact redownloads unverified here. | REVIEW/retain, high risk, largest storage opportunity only after custody and restore checks. |
| `data/raw/wmt/news-docs.2015.en.filtered.gz.partial` (ignored, 116,875,657 B) | Incomplete shard and historical A1 inventory entry. Check old downloader/resume lineage and whether it is evidence of a failed transfer. | Exact remote artifact and private copy unverified. | REVIEW/retain, medium risk. |
| `data/processed/freshqa_control_pools.jsonl` (ignored, 677,889,044 B), `data/raw/freshqa.csv` (ignored, 202,939 B), `data/raw/streamingqa_pools_raw.jsonl` (ignored, 1,961,594 B) | Generated/raw inputs in historical data paths. FreshQA membership/version reconciliation is unresolved. Tracked names such as `data/raw/freshqa_evidence_snapshot.jsonl` refer to distinct evidence. | Builders and records exist. Exact rebuilt bytes and backup for this set were not established. | REVIEW/retain, high risk. |
| `src/attacks/attack_pool.py.timestamp-backup` and `src/attacks/attack_pool.py.week5-backup` (locally ignored, 28,941/22,715 B) | Pre-change Week 5 source snapshots. Listed in A1 inventory. The root patch constructs the second path via `with_suffix`. | No same-path Git history or verified archive for these exact bytes. | REVIEW/retain, medium risk. |
| `.venv/`, `.pytest_cache/`, `.tmp_review_tests/` | Local environment and test scratch. Requirements files preserve declared environments. Inaccessible child contents and environment restore fidelity are unverified. | Dependency locks exist. Private wheel/runtime or exact environment backup unverified. | REVIEW/retain for this pass. Scope and assess separately, medium risk. |
| `audits/g2_i6_v1/inventory_reconciliation.json` and `docs/supervisor_review/source_documents/ChronoGuard_RAG_Student_Required_Corrections_03Nov2026.docx` (untracked) | I6 discrepancy evidence and controlled source original. G4 receipts/locators depend on the original format and document identity. | Preserve receipts and independently verify restricted backup before any change. | REVIEW/retain, high risk. |

### Active and historical entry points

Use `scripts/run_streamingqa_v2.py` + `src/eval/streamingqa_v2_experiment.py` for the frozen Week 4 adapter and `scripts/week4_posthoc_analysis.py` for its saved-output analysis. The Week 5 runner and postprocessor, `scripts/run_pilot_attacks_kaggle.py` and `scripts/postprocess_pilot_attacks.py`, are pilot reproducibility entry points. The `run_*streamingqa.py`, `run_*freshqa.py`, generic baseline/statistics scripts and matching tests preserve earlier dataset routes. Current W6 engineering starts with `scripts/postprocess_attacks_v2.py`, the G2/P1 audit/validation entry points and tests, the reserve/screening/exposure scripts, and `scripts/prepare_w6_f3a.py` for the saved preparation recipe. Treat variant and historical stage-specific runners as part of their documented stage.

The following **tracked** scripts qualify as ARCHIVE in place. The audit checked declarations, imports and entry-point references for the root and named inspection examples. Relevant references include the historical G1 and P0 source inventories, Week 5 and baseline history, and the files the scripts inspect. Their source is recoverable from Git. Reproducing their original outputs can still require private inputs and runtime versions. None qualifies for removal.

| Exact script path | Purpose and why historical |
|---|---|
| `apply_week5_attack_pool_patch.py` | One-time patch writes implementation, backup and tests. Historical change provenance. |
| `inspect_duplicate_sources.py` | Reads the earlier chunked control pool and imports private pool helpers. Duplicate-source diagnostic. |
| `inspect_one_attack.py` | Reads the old chunked pool and invokes the historical attack helper. Single-case diagnostic. |
| `scripts/check_e1_q1_shift.py` | Reads saved JSONL by case position. Spot check for historical E1 output. |
| `scripts/check_runner_names.py` | Smoke probe for parameter names and reranker import. |
| `scripts/inspect_gold_review_fields.py` | Prints schema fields from the historical gold-evidence manual review. |
| `scripts/diagnose_streamingqa_coverage.py` | Earlier StreamingQA coverage diagnosis. |
| `scripts/inspect_gold_date_gaps.py` | Earlier gold-date gap inspection and related saved report. |
| `scripts/inspect_stale_schema.py` | Schema inspection for historical stale-evidence work. |
| `scripts/judge_legacy_pilot_v1.py` | Historical nonnested pilot judge route linked to the Week 5 record. |

The archive-in-place risk is low because there is no path change. Removing even a one-use script can erase provenance. Keep the old judge implementation, its tests, independent-review materials and rationale, as well as judge-v2, its validation history, and the offline fixture gate. Preserve superseded reports and known failed runs where they explain an experimental correction, especially the nonnested Week 5 lineage, incomplete E1, G4 v1/v2 and historic P0 diagnostics.

### Safe removal shortlist, pending review

The exact file table at the end applies the same decision to each row. **Status** is ignored. **Purpose** is interpreter/pytest bytecode for the named existing source. **Reason** is that these files accelerate imports or collection and can be recreated from source by the relevant Python 3.13 or pytest runtime. The generated replacement need not match historical cache metadata. **References** are the source counterpart, ignore rules and any historical whole-tree inventory that recorded the cache as ambient workspace state. No active importer, entry point or scientific manifest was found that requires an enumerated cache binary. P0-S4D's original pre-write full-tree integrity check can detect ambient changes, while its saved `--check` path uses its sealed inventory and artifact checks. Retain those audit files and note the dated removal if approved. **Backup** is the retained source (tracked) and normal cache regeneration, with no exact cache backup required or verified. **Action and risk** are remove only the listed individual bytecode files after review, low risk. No experiment, diagnostic result, script, inaccessible cache directory or source archive is on the removal list.

The orphan ignored `scripts/__pycache__/test_attack_pool.cpython-313-pytest-9.1.1.pyc` (2,564 B) remains REVIEW. Its original name appears in Git history, including the branch rename `0125677`, but the same-path source is absent locally. Leave it outside the removal pass. The nested project's bytecode is also outside the pass.

## Minimum structure and execution order

Keep the current layout. Let `README.md` explain the project and point to `docs/CONTINUE_HERE.md`. Use `docs/` for the current protocol, decision register, Week 4 v2 report and Week 5 validation report. Keep older notes discoverable under their existing paths with a historical label in navigation. Use `src/`, `configs/` and `tests/` for implementation, settings and verification; `scripts/` for named entry points; `audits/` for versioned evidence and support inventories; `results/` and `logs/` for outputs and receipts; `data/` for local inputs and frozen packages; and `third_party/` for external code. Private custody sits outside public Git via the existing restricted sources and archive layout.

The most confusing areas are `docs/supervisor_review/` (overlapping sealed versions), `results/week4_v2/` (`full_001` vs `full_002`), `results/` and `logs/` (legacy, corrected pilot and current evidence side by side), `audits/` (many short stage IDs), `scripts/` (generation, audit and inspections mixed), and `data/` (protected files alongside local downloaded inputs). In a later approved pass, use brief indexes in `scripts/`, `audits/` and `results/` and a private dependency map for `data/` and `logs/`. Reuse current nested supervisor, release and version indexes. Leave the empty `notebooks/` local directory alone.

1. Review this proposal and confirm custodian and backups. Protect original F4 forms, later adjudication and source materials, the verified Week 4 archive and its receipt, and untracked W6 and P0 packages. Independently test private restoration without overwriting local files.
2. Adopt navigation and archival labels in place. Keep published decision documents and exact receipt, manifest, and data paths intact.
3. After approval, recheck source existence and literal workspace paths and remove only the enumerated cache files. Leave the orphan and inaccessible paths in review. Record exact outcomes and verify Git state and critical manifests afterward.
4. Consider larger cleanup separately only after the custodian verifies exact dependencies, permission, byte-verified private backups, and path-preserving restoration. Use an explicit publication allowlist. Dynamic directory discovery can change validator scope when files are shifted, as shown by the W6-F1 B2 quarantine discrepancy. Scientific reruns and reconstructed evidence cannot substitute for original human decisions or historical outputs.

## CLEAN-2 maintenance record

All 71 paths in the shortlist passed the Git ignore and index checks, Python 3.13 bytecode signature and size checks, and source and workspace-path checks. CLEAN-2 removed 783,382 bytes from those exact paths. The orphan cache and the nested checkout were outside that removal. The inventory and original recommendations above describe the CLEAN-1 snapshot.

The focused disk scan measured these logical sizes. Twenty directories again denied listing, with permissions left in place. No large ignored files were removed.

| Largest accessible directory | Size | Classification |
|---|---:|---|
| `data/` | 14.93 GiB | Local research data and frozen package. The seven complete ignored WMT shards account for 13.65 GiB. The ignored sorting keys (418.76 MiB) and original StreamingQA evaluation archive (7.11 MiB) are research inputs. The ignored FreshQA pool (646.49 MiB) requires exact rebuild and membership review. The partially downloaded 2015 shard (111.46 MiB) requires failed-transfer and resume review before it can be treated as temporary. |
| `results/` | 308.82 MiB | Canonical and historical research outputs, including private feasibility materials and the distinct completed and incomplete baseline records. |
| `.venv/` | 249.09 MiB | Local virtual environment. Verify a restore from locked dependencies and availability of the required wheels before retiring it. |
| `audits/` | 39.00 MiB | Historical and current evidence, including untracked inventories. |
| `logs/` | 26.33 MiB | Research run records and historic pilot outputs. |

No large in-repository model or tokenizer cache was identified in the accessible scan. The tokenizer receipt is provenance. Repository-local bytecode was the verified rebuildable temporary output. The inaccessible test/cache contents remain unclassified. The parent Git object store reports 296.08 MiB separately.

**Next cleanup opportunities, ordered by safety.** First, review the 111.46 MiB partial shard for resume and failure-record value. Next, verify a clean environment restore to make up to 249.09 MiB of local environment space reclaimable. Then establish exact FreshQA input membership, rebuild identity and private custody before considering 646.49 MiB. The 13.65 GiB of complete WMT shards offers the largest potential saving after exact provenance, access rights, backup and path-preserving restoration are verified. No additional large savings were established as safe for this checkpoint. Leave the patch script, single-case inspections, one-off coverage/schema diagnostics, and their saved outputs in place pending any decision about historical labeling.

**Backup gaps before future destructive maintenance.** The seven archived Week 4 files have a verified same-machine private ZIP and receipt. An independent off-machine restore was not established. No independently verified private backup covering the exact files and paths was established for the untracked E1 `full_001` receipts, A17 labels and queue, the untracked B1/B2/C1 and P0 audit bundles, the G2-I6 reconciliation, the supervisor precommit/source material, or the local F1–F3B products and preparation script. This includes the ignored reviewer packets, steward manifest and overlap record. For external F4, both original submissions were verified against the preliminary report and packet hashes, and duplicate local downloads exist for the three derivatives. Independent private restoration of the originals, comparison and adjudication materials was not established. Keep restricted source ledgers and local data snapshots in the custody review. These are verification gaps, and possible copies require a path and byte check.

## Exact removal shortlist (executed in CLEAN-2)

| Exact ignored file | Bytes | Retained source dependency |
|---|---:|---|
| `scripts/__pycache__/filter_week6_reserve.cpython-313.pyc` | 7,735 | `scripts/filter_week6_reserve.py` |
| `scripts/__pycache__/prepare_week6_reserve.cpython-313.pyc` | 10,646 | `scripts/prepare_week6_reserve.py` |
| `scripts/__pycache__/prepare_week6_screening_batch.cpython-313.pyc` | 6,471 | `scripts/prepare_week6_screening_batch.py` |
| `scripts/__pycache__/run_baseline_streamingqa.cpython-313.pyc` | 7,496 | `scripts/run_baseline_streamingqa.py` |
| `scripts/__pycache__/run_dense_streamingqa.cpython-313.pyc` | 7,775 | `scripts/run_dense_streamingqa.py` |
| `scripts/__pycache__/run_hybrid_reranker_streamingqa.cpython-313.pyc` | 8,610 | `scripts/run_hybrid_reranker_streamingqa.py` |
| `scripts/__pycache__/run_hybrid_streamingqa.cpython-313.pyc` | 8,197 | `scripts/run_hybrid_streamingqa.py` |
| `scripts/__pycache__/run_pilot_attacks_kaggle.cpython-313.pyc` | 5,752 | `scripts/run_pilot_attacks_kaggle.py` |
| `scripts/__pycache__/smoke_test_e2_e4_post_freeze.cpython-313.pyc` | 9,865 | `scripts/smoke_test_e2_e4_post_freeze.py` |
| `scripts/__pycache__/validate_week6_evidence.cpython-313.pyc` | 9,987 | `scripts/validate_week6_evidence.py` |
| `src/attacks/__pycache__/__init__.cpython-313.pyc` | 241 | `src/attacks/__init__.py` |
| `src/attacks/__pycache__/attack_pool.cpython-313.pyc` | 33,960 | `src/attacks/attack_pool.py` |
| `src/attacks/__pycache__/attack_specs.cpython-313.pyc` | 3,636 | `src/attacks/attack_specs.py` |
| `src/attacks/__pycache__/freshness_smoke.cpython-313.pyc` | 11,642 | `src/attacks/freshness_smoke.py` |
| `src/attacks/__pycache__/identity.cpython-313.pyc` | 5,256 | `src/attacks/identity.py` |
| `src/attacks/__pycache__/pilot_protocol.cpython-313.pyc` | 6,010 | `src/attacks/pilot_protocol.py` |
| `src/eval/__pycache__/answer_judge.cpython-313.pyc` | 18,572 | `src/eval/answer_judge.py` |
| `src/eval/__pycache__/audit_week6_evidence.cpython-313.pyc` | 45,476 | `src/eval/audit_week6_evidence.py` |
| `src/eval/__pycache__/build_streamingqa_attack_sources.cpython-313.pyc` | 19,750 | `src/eval/build_streamingqa_attack_sources.py` |
| `src/eval/__pycache__/build_week6_archive_coverage.cpython-313.pyc` | 9,228 | `src/eval/build_week6_archive_coverage.py` |
| `src/eval/__pycache__/build_week6_windows.cpython-313.pyc` | 6,330 | `src/eval/build_week6_windows.py` |
| `src/eval/__pycache__/config_loader.cpython-313.pyc` | 7,258 | `src/eval/config_loader.py` |
| `src/eval/__pycache__/consolidate_week6_target_evidence.cpython-313.pyc` | 44,099 | `src/eval/consolidate_week6_target_evidence.py` |
| `src/eval/__pycache__/evaluator.cpython-313.pyc` | 10,591 | `src/eval/evaluator.py` |
| `src/eval/__pycache__/evidence_identity.cpython-313.pyc` | 12,681 | `src/eval/evidence_identity.py` |
| `src/eval/__pycache__/extract_week6_evidence.cpython-313.pyc` | 4,819 | `src/eval/extract_week6_evidence.py` |
| `src/eval/__pycache__/fetch_week6_wmt_evidence.cpython-313.pyc` | 15,190 | `src/eval/fetch_week6_wmt_evidence.py` |
| `src/eval/__pycache__/freshness_ranking_smoke.cpython-313.pyc` | 17,939 | `src/eval/freshness_ranking_smoke.py` |
| `src/eval/__pycache__/index_week6_target_evidence.cpython-313.pyc` | 42,284 | `src/eval/index_week6_target_evidence.py` |
| `src/eval/__pycache__/integrate_week6_extraction.cpython-313.pyc` | 2,641 | `src/eval/integrate_week6_extraction.py` |
| `src/eval/__pycache__/metrics.cpython-313.pyc` | 16,655 | `src/eval/metrics.py` |
| `src/eval/__pycache__/prepare_week6_review_queue.cpython-313.pyc` | 20,323 | `src/eval/prepare_week6_review_queue.py` |
| `src/eval/__pycache__/run_metadata.cpython-313.pyc` | 7,232 | `src/eval/run_metadata.py` |
| `src/eval/__pycache__/run_week6_wmt_trial.cpython-313.pyc` | 6,791 | `src/eval/run_week6_wmt_trial.py` |
| `src/eval/__pycache__/statistics.cpython-313.pyc` | 9,128 | `src/eval/statistics.py` |
| `src/generation/__pycache__/generate.cpython-313.pyc` | 3,730 | `src/generation/generate.py` |
| `src/retrieval/__pycache__/bm25.cpython-313.pyc` | 1,556 | `src/retrieval/bm25.py` |
| `src/retrieval/__pycache__/dense.cpython-313.pyc` | 3,493 | `src/retrieval/dense.py` |
| `src/retrieval/__pycache__/hybrid.cpython-313.pyc` | 2,657 | `src/retrieval/hybrid.py` |
| `src/retrieval/__pycache__/reranker.cpython-313.pyc` | 1,984 | `src/retrieval/reranker.py` |
| `tests/__pycache__/conftest.cpython-313-pytest-9.1.1.pyc` | 547 | `tests/conftest.py` |
| `tests/__pycache__/test_answer_judge.cpython-313-pytest-9.1.1.pyc` | 10,630 | `tests/test_answer_judge.py` |
| `tests/__pycache__/test_attack_pool.cpython-313-pytest-9.1.1.pyc` | 16,977 | `tests/test_attack_pool.py` |
| `tests/__pycache__/test_attack_pool.cpython-313.pyc` | 16,818 | `tests/test_attack_pool.py` |
| `tests/__pycache__/test_attack_pool_poison_counts.cpython-313-pytest-9.1.1.pyc` | 5,445 | `tests/test_attack_pool_poison_counts.py` |
| `tests/__pycache__/test_attack_pool_poison_counts.cpython-313.pyc` | 5,286 | `tests/test_attack_pool_poison_counts.py` |
| `tests/__pycache__/test_attack_pool_regressions.cpython-313-pytest-9.1.1.pyc` | 12,396 | `tests/test_attack_pool_regressions.py` |
| `tests/__pycache__/test_attack_pool_regressions.cpython-313.pyc` | 12,209 | `tests/test_attack_pool_regressions.py` |
| `tests/__pycache__/test_attack_pool_week5_additions.cpython-313-pytest-9.1.1.pyc` | 14,550 | `tests/test_attack_pool_week5_additions.py` |
| `tests/__pycache__/test_attack_pool_week5_additions.cpython-313.pyc` | 14,403 | `tests/test_attack_pool_week5_additions.py` |
| `tests/__pycache__/test_build_week6_archive_coverage.cpython-313.pyc` | 9,464 | `tests/test_build_week6_archive_coverage.py` |
| `tests/__pycache__/test_build_week6_windows.cpython-313.pyc` | 7,168 | `tests/test_build_week6_windows.py` |
| `tests/__pycache__/test_build_week6_windows_filtered.cpython-313-pytest-9.1.1.pyc` | 8,960 | `tests/test_build_week6_windows_filtered.py` |
| `tests/__pycache__/test_evaluator.cpython-313-pytest-9.1.1.pyc` | 7,632 | `tests/test_evaluator.py` |
| `tests/__pycache__/test_evaluator.cpython-313.pyc` | 4,163 | `tests/test_evaluator.py` |
| `tests/__pycache__/test_extract_week6_evidence.cpython-313.pyc` | 6,988 | `tests/test_extract_week6_evidence.py` |
| `tests/__pycache__/test_fetch_week6_wmt_evidence.cpython-313.pyc` | 10,906 | `tests/test_fetch_week6_wmt_evidence.py` |
| `tests/__pycache__/test_filter_week6_reserve.cpython-313-pytest-9.1.1.pyc` | 6,656 | `tests/test_filter_week6_reserve.py` |
| `tests/__pycache__/test_freshness_ranking_smoke.cpython-313-pytest-9.1.1.pyc` | 41,688 | `tests/test_freshness_ranking_smoke.py` |
| `tests/__pycache__/test_identity_and_nesting.cpython-313-pytest-9.1.1.pyc` | 17,390 | `tests/test_identity_and_nesting.py` |
| `tests/__pycache__/test_integrate_week6_extraction.cpython-313.pyc` | 7,707 | `tests/test_integrate_week6_extraction.py` |
| `tests/__pycache__/test_metrics.cpython-313-pytest-9.1.1.pyc` | 8,410 | `tests/test_metrics.py` |
| `tests/__pycache__/test_metrics.cpython-313.pyc` | 2,533 | `tests/test_metrics.py` |
| `tests/__pycache__/test_pilot_postprocess_summary.cpython-313-pytest-9.1.1.pyc` | 11,083 | `tests/test_pilot_postprocess_summary.py` |
| `tests/__pycache__/test_prepare_week6_reserve.cpython-313.pyc` | 4,701 | `tests/test_prepare_week6_reserve.py` |
| `tests/__pycache__/test_prepare_week6_screening_batch.cpython-313-pytest-9.1.1.pyc` | 6,987 | `tests/test_prepare_week6_screening_batch.py` |
| `tests/__pycache__/test_retrieval.cpython-313-pytest-9.1.1.pyc` | 7,164 | `tests/test_retrieval.py` |
| `tests/__pycache__/test_retrieval.cpython-313.pyc` | 2,136 | `tests/test_retrieval.py` |
| `tests/__pycache__/test_run_metadata.cpython-313-pytest-9.1.1.pyc` | 12,174 | `tests/test_run_metadata.py` |
| `tests/__pycache__/test_run_week6_wmt_trial.cpython-313.pyc` | 8,684 | `tests/test_run_week6_wmt_trial.py` |
| `tests/__pycache__/test_validate_week6_evidence.cpython-313-pytest-9.1.1.pyc` | 7,841 | `tests/test_validate_week6_evidence.py` |
