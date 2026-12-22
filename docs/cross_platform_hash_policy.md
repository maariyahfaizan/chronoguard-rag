# Cross-platform SHA-256 verification

This read-only companion to the historical validators distinguishes exact artifact
identity from source-text equivalence. It never updates an expected digest, writes
a restored artifact, invokes an audit builder or authorizes a historical run.
Use Python 3.11 or later. No model dependencies are needed.

## Run from the repository root

```text
python -B scripts/verify_historical_hash_compatibility.py --root . audits/g2_i2_v1/source_inventory.json audits/p1_c1_v1/reproducibility.json
python -B scripts/verify_historical_hash_compatibility.py --root . results/week4_v2/transfer_manifest.json docs/supervisor_review/p0_a9/candidate_manifest.json
python -B scripts/verify_historical_hash_compatibility.py --root . --repository-inputs audits/p0_c1_v1/source_inventory.json
```

Each argument is a root-relative manifest. Every entry is relative to the same
root, even in nested manifests. For a package-local flat checksum map, set
`--root` to the package directory and pass `sha256.json`. Do not reinterpret
package-local paths as project paths. Verify the manifest's own provenance
against an independently trusted record before relying on a result.

Supported historical forms are flat path-to-digest maps, P1-C1
`reproducibility.json` source hashes, Week 4 transfer files and P0-A9 candidate
files. All are exact-byte checks. P0-A9's auxiliary LF digest can constrain
diagnostics only. For P0-B1/B2/C1 use the explicit `--repository-inputs`
projection. It verifies distinct repository bindings, collapses identical
repeated references and reports excluded external references without opening
them. Conflicting duplicates fail. An in-scope pass says nothing about the
external recovery tree, missing custody records or full audit validity.

Use a stable, trusted filesystem snapshot. Manifest and target paths must be
relative, slash-separated regular files under the selected root. The verifier
rejects traversal, absolute/drive paths, Windows devices and streams, Git
metadata paths, symlinks, junctions and other reparse points below the root.
It rejects duplicate JSON keys, ambiguous case aliases, unknown policies and
invalid digests. It is not a sandbox against concurrent filesystem changes.
Exact hashing streams bytes. Text diagnostics and canonical hashing require
memory for the file and its transformed copies. Use trusted, bounded inputs.

## Reading the JSON Lines output

Each manifest produces one object. `strict_pass` requires exact physical
verification for every in-scope entry. `policy_pass` applies the declared
policy. `diagnostics` counts statuses and `results` gives paths, observed
digests, individual decisions and reconstruction details when applicable.

| Status | Interpretation | Strict | Policy |
|---|---|---|---|
| RAW_MATCH | Recorded physical digest and applicable metadata match | Pass | Pass |
| CANONICAL_LF_MATCH | Explicit source policy matches, physical bytes differ | Fail | Pass |
| EOL_EQUIVALENT_ONLY | A permitted LF or CRLF reconstruction actually reproduces the historical raw digest and recorded size if present | Fail | Fail |
| MIXED_EOL_UNRECOVERED | Recorded mixed endings and matching LF evidence exist, but the physical bytes differ | Fail | Fail |
| CONTENT_MISMATCH | No supported equivalence established | Fail | Fail |
| MISSING | An entry is absent | Fail | Fail |
| POLICY_ERROR | Invalid manifest, unsafe path, contradictory metadata or unreadable input | Fail | Fail |

Exit **0** requires strict and policy success. Exit **1** means an integrity
failure, including canonical-only success. Exit **2** takes precedence for
invalid requests, unreadable manifests and policy errors. A failed manifest
parse produces a manifest-level error. Do not use a diagnostic match to bypass
an existing strict validator.

## Rules for new manifests

1. **Exact bytes.** Use `exact_bytes` for sealed data, original archives,
   reviewer records, model files, serialized keys, frozen outputs, approval
   records, pinned validators and execution-boundary sources. Preserve the
   original bytes, length and digest in authenticated custody. For new sealed
   Git paths, review exact-path `-text` rules before first staging and verify
   the blob and fresh checkout against the original. A later attribute change
   cannot restore lost bytes.
2. **Portable source.** Permit `canonical_lf` only for explicitly designated
   `source_text` entries. Keep both physical and LF hashes. Validate UTF-8 and
   reject binary controls. Replace only CRLF byte pairs with LF. Preserve lone
   CR, BOM, whitespace, final newlines and Unicode composition. Do not parse or
   reserialize content. Consider scoped `text eol=lf` for new source paths
   before sealing. Never renormalize historical trees to match a digest.
3. **Existing canonical contracts.** Keep the established evidence-window
   checks in `src/eval/audit_week6_evidence.py` and B1 input-equivalence rules
   in `src/eval/evidence_admissibility.py` within their original scopes.
   Neither grants general canonical acceptance to downstream inventories.

Version 2 accepts a single entry with `schema_version: 2` or an object with
`schema_version: 2` and a nonempty `files` list. The following template uses
placeholders. Supply lowercase 64-digit hexadecimal SHA-256 values and actual
nonnegative integer byte counts.

```json
{
  "schema_version": 2,
  "files": [
    {
      "path": "src/example.py",
      "artifact_role": "source_text",
      "verification_policy": "canonical_lf",
      "raw_sha256": "<physical digest>",
      "raw_size_bytes": 1234,
      "canonical_lf_sha256": "<LF digest>",
      "line_endings": "CRLF",
      "canonicalization": "crlf_to_lf_only",
      "encoding": "utf-8"
    },
    {
      "path": "results/example.json",
      "artifact_role": "sealed_output",
      "verification_policy": "exact_bytes",
      "raw_sha256": "<physical digest>",
      "raw_size_bytes": 456
    }
  ]
}
```

Roles are `artifact`, `sealed_output` and `source_text`. Exact text records
may add both `line_endings` and `canonical_lf_sha256` for provenance. Allowed
endings are `LF`, `CRLF`, `mixed` (both forms) and `none` (no LF byte).
Record them from the original before any conversion. A mismatch alone never
establishes mixed endings. Without recorded mixed provenance the verifier
reports an unexplained mismatch unless a permitted reconstruction matches.
Ordinary legacy diagnostics are limited to UTF-8 .py, .md, .txt, .yaml, .yml,
.json, .jsonl and .csv files. Extensions grant no acceptance authority.

## Historical interpretation and regression checks

The Week 4 transfer and later P1/G2 inventories expect opposite representations
of `src/generation/generate.py`, `src/retrieval/dense.py` and
`src/retrieval/reranker.py`. Evaluate inventories separately. The P0-A9
`.gitattributes` difference includes substantive changes. Preserve it as a
mismatch. Obtain authenticated original snapshots for strict replay where
needed. Never rewrite the historical checksum to match the current checkout.

```text
python -B -m pytest -q -p no:cacheprovider tests/test_artifact_hash_policy.py tests/test_audit_week6_evidence.py tests/test_validate_week6_evidence.py
```

Git tests use temporary repositories and command-scoped autocrlf settings
(true, false and input). They compare staged bytes and forced checkouts under
LF, CRLF and byte-preserving attributes. Simulation on one host does not
replace a native run on the other operating system.
