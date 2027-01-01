# Draft fresh StreamingQA benchmark preparation

This library is engineering infrastructure for the proposed fresh evaluation. It has no command that loads the official distribution, draws protected cases, or freezes a benchmark. The W6-V2-B1 result of 35,091 metadata candidates describes capacity before additional grouping, access review and evidence recovery. The earlier 272 conditional candidates remain unresolved. Neither count establishes an eligible population.

## Input contract and ordering

An authorized custodian would project the official evaluation metadata to candidate rows with `qa_id`, `question`, `question_aliases`, `source_ids`, `stratum`, `target_id`, `exposure`, and `exposure_ref`. Use the official `recent` or `past` stratum. Supply a WMT parent or passage ID as the recovery target. Provide additional source cluster IDs for previously established overlap, including aliases and syndication. The pipeline also derives the parent ID from the target. Use consistent source identifiers across candidate and prior rows.

Supply prior rows with `qa_id`, `question_aliases`, `source_ids`, and a custody `reference`. The projection must cover the entire earlier 400, the ten archive-scope exclusions as already accounted for in the prior records, Week 4 and Week 5 populations, and all other known development material. Include every known ID alias as a prior row. Include normalized-question aliases and reviewed shared-source links. The library performs exact matching and transitive grouping. Near-duplicate discovery, syndication review, and judgment of exposure coverage belong upstream. Candidate exposure uses `confirmed`, `possible`, `unknown`, or `independently_cleared`. The default exposure policy admits only `independently_cleared` members with a recorded decision reference. An explicitly scoped Track A policy can set `exposure_review: research_owner`, which requires `owner_reviewed` and a decision reference for every group member. Track B retains independent clearance. Absence from a prior list does not supply clearance.

Call `prepare(candidates, prior, policy, lineage)` with hashes for the official evaluation input, exclusion inventory, and grouping evidence. Retain those inputs separately. The explicit policy supplies its reference, integer seed, recent/past allocation, reserve depth beyond each allocation, reason-code mapping, and whether Track A additionally requires historical authentication. The reference records provenance and does not confer approval. The library reuses the legacy normalization and per-stratum shuffle algorithm. It assigns original ranks over sorted metadata IDs before removing any exclusions, so exclusions leave auditable rank gaps. Confirm this ranking universe prospectively since it can differ from shuffling after exclusions. Ties within a stratum are resolved by ID.

Connected components join normalized questions and known source identities, including links through prior rows. A component linked to prior or confirmed exposure is excluded. A possible or unknown exposure holds the entire component. Cross-stratum components are also held. The first ranked member of a remaining component is its sole representative. Lower ranked members of the same component are kept out of the reserve. Resolve any newly discovered links through a new prospectively governed frame version.

## Recovery and independent review

1. Call `recovery_cases(frame, references)` to populate the recovery tool's `cases` field. The custodian may use subsets of the projected targets in separate pinned plans. Hashes supplied here must match exact UTF-8 passage text without the date prefix. Parent-only recovery returns passage observations and fingerprints. If the custodian later binds a passage target to a separately verified prospective reference, version the draft frame before screening. Reviews and passage receipts must bind the new target and frame. Hash comparison verifies text identity against the declared reference. It establishes neither historical custody nor the authentic date of a passage.
2. After authorized recovery, call `recovery_records(frame, plan_raw, manifest_raw, ledger_raw)` for each batch. Supply the original bytes so the adapter can verify the exact plan and ledger hashes and target identity. Merge only disjoint case batches or explicitly version any superseding receipts. A failed run leaves its cases pending. Missing parents and passage mismatches are distinguished from unresolved duplicates and missing reference hashes.
3. Supply an external review record for each reviewed ID. It binds the frame fingerprint, track, and technical record fingerprint, and points to the authoritative review record. The referenced review supports separate checks for semantic evidence, the answer, aliases, and target contradiction. Keep the per-alias decisions and reviewer/adjudicator attestations in that record. The library records the aggregate status for each check and carries the final eligibility decision supplied by the independent authority. It does not infer independent acceptance or verify reviewer authority from the reference string.
4. Call `screen(frame, track, technical, reviews)`. Document recovery, passage identity, semantic support, answer validity, alias validity, target contradiction, independent eligibility, and historical authentication remain separate fields. Track A does not require historical publication authentication unless expressly set in the policy. Track B always requires a separate positive historical authentication record. A recovered passage hash alone cannot satisfy that record.

Screening follows the original ranks inside a fixed recent or past queue. The replay advances only on an externally recorded ineligibility decision whose predefined reason maps to a failed check. An unlisted failure, inconsistent review, or unresolved decision holds that stratum at the current rank. Exhaustion produces an explicit shortfall. No candidate is borrowed across strata or outside the fixed reserve depth. The API takes no model outcomes. The custodian must ensure upstream review and rule changes remain outcome-blind and must enforce the freeze outside this library.

`write_bundle(out, frame, screening)` creates a new restricted output directory with deterministic frame, exclusion, and optional screening records, plus a checksum manifest. Keep the draft outputs and references under authorized custody. Independent review, custody, and construction approval still apply.

## Synthetic verification

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTEST_ADDOPTS = ''
$env:PYTEST_PLUGINS = ''
$scratch = Join-Path $env:TEMP ('cg-w6-bench-' + [guid]::NewGuid().ToString('N'))
python -B -m pytest -q -p no:cacheprovider --noconftest --tb=short --basetemp $scratch tests/test_fresh_streamingqa_preparation_v1.py tests/test_recover_week6_targets_v1.py
```

The recovery integration tests use the local official parser on fictional gzip data. No protected roster or scientific eligibility decision is produced by these tests.
