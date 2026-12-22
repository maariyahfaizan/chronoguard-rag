# Public offline tests and authorized artifact restoration

## Public offline test scope

Use the reviewed allowlist and runner:

```text
python -I -B scripts/run_public_offline_v1.py
```

The runner checks pytest 9.1.1, pluggy 1.6.0 and PyYAML 6.0.3 before collection, pins each selected test file by canonical LF SHA-256, disables plugin autoload, excludes conftest, blocks network audit events and fails if any selected test fails or skips. It requires Git for isolated synthetic checkout tests.

The reviewed scope selects 28 modules and 625 test items. It includes applicable T1 and T2 checks. The T1 suite and T2 guard compatibility suite also have direct commands in their own documentation. The public runner does not make every repository test public or portable.

The following existing test remains selected:

`tests/test_build_week6_windows.py::TestWeek6Windows::test_rejects_missing_reserve_rank`

Its fixture uses recent reserve ranks 1 and 3 and past rank 1, then passes a path named `unused.jsonl.gz` without creating that raw-input file. The call therefore fails while opening the raw input before reaching the test's expected `Non-contiguous reserve ranks` assertion. The filtered-reserve tests provide a different fixture with both raw and reserve files and explicitly assert that gapped ranks 1, 3 and 2, 5 are accepted. This is evidence of a behavior difference, but it does not settle whether the older raw-input contract should reject rank gaps. Keep the case selected and treat its contract as unresolved; do not classify it as excluded or remove it to obtain a green run. Any selected case failure makes the runner exit nonzero.

The independent identity inventory contains 625 pytest items across 28 modules. It records complete node IDs. For `tests/test_artifact_hash_policy.py`, both independent collection and pytest's own report show 67 items. The earlier 67-versus-66 discrepancy came from the runner replacing every backslash in the entire node ID with `/`. That normalized a backslash-bearing parameter ID to the same string as a slash-bearing parameter ID. The runner now normalizes only the filesystem path before `::` and preserves the test ID verbatim. Collection compares node ID multiplicities and the item total, so path normalization cannot collapse parameter identities.

The allowlist and independently collected node identity inventory are in `tests/public_offline_v1.json`. Static case counts for excluded test groups are inventory estimates. The runner compares actual collected node IDs with that inventory and fails with a nonzero status on any identity or collection discrepancy.

## Test classification

### Self-contained public offline tests

The allowlist selects pure code and synthetic fixtures, including T1 byte-policy tests, T2 guard tests, fabricated evidence records, temporary archives and deterministic serialization checks. It excludes case functions that validate historical hashes against absent private evidence or require real model backends.

### Public tests requiring separately obtainable resources

These include official StreamingQA extraction tests requiring the separately obtainable `third_party/streamingqa/extraction.py` module and its listed dependencies, BM25 tests requiring the pinned rank-bm25 package, and model/tokenizer snapshot checks. Obtain resources from their authoritative public sources, verify their recorded digests and run under a separately reviewed scope. This public offline runner does not download them.

### Historical tests requiring private or missing artifacts

Examples include:

- P0-B1/B2/C1 manifests and checksum files that are untracked or absent from a clean clone.
- `audits/p0_s3b_v1/diagnostics.json`, which is untracked and contains preserved historical diagnostic inputs.
- Recovered evidence trees, W6 rosters, reviewer records and derived audit inputs.
- Week 4 raw evaluation and parent-pool inputs. Some exist locally as ignored files, while the clean tracked baseline contains only part of the A15 package.
- Historical research outputs and run logs.

Tests that compare current source files to these records require the exact authorized artifacts. Do not replace them with the synthetic fixtures used by the public suite.

### Tests requiring backends or additional authorization

Tests that import Transformers or PyTorch backends, load models or tokenizers, retrieve documents, run generation, dispatch attack pools or evaluate defenses are excluded. The five G2 no-execution suites are also excluded from generic collection because each has a dedicated guard-installing launcher. Run those launchers only under their reviewed execution boundary and authorization.

## Missing artifact findings

The clean tracked Git tree does not contain:

| Artifact | Clean-clone status | Consequence |
|---|---|---|
| `third_party/streamingqa/extraction.py` | Separately obtainable source excluded from Git | Official parser integration tests require authorized retrieval and checksum verification. |
| `audits/p0_s3b_v1/diagnostics.json` | Restricted/local untracked artifact | Preserved-parent diagnostic tests cannot run from a clean clone. |
| P0-B1/B2/C1 manifests and checksums | Restricted/local untracked research records | Historical source and eligibility validation is incomplete without authorized records and recovery inputs. |
| Full Week 4 inputs | Partial tracked package; raw evaluation and parent pool are local untracked inputs | Full A15 reproduction requires authorized, exact original package inputs. |

Access to an artifact does not establish that it is authoritative or complete. Check recorded root, byte count, SHA-256 and custody provenance before using it.

## Public-safe restoration guide

### Artifact roles

1. **Code and test source.** Obtain from the designated repository revision. Verify commit identity and file hashes.
2. **Public third-party source.** Obtain the exact revision named by the artifact inventory from its official repository. Check license, commit or release, archive digest and extracted file digest.
3. **Frozen benchmark and experiment inputs.** Restore only from authorized custody, preserving paths and physical bytes. Verify every expected raw digest and manifest binding. Never regenerate inputs to imitate an absent original.
4. **Restricted research evidence.** Request access from the designated custodian using the institution's approved process. Confirm purpose, scope, access expiry and whether local copies are permitted. Keep materials in the restricted environment.
5. **Model and tokenizer resources.** Use approved pinned revisions and independently recorded file inventories. Their presence does not authorize model execution.

### Restoration sequence

1. Check out the intended repository commit in a clean directory.
2. Review the applicable scientific and data-access authorization before requesting restricted artifacts.
3. Obtain only the artifact roles required for the approved task.
4. Restore into an access-controlled location with original relative paths where validators require them.
5. Verify archive and file digests before opening or transforming data. Preserve originals read-only.
6. Run the public offline scope first. Run a historical validator only when every required input and checksum is present and the relevant execution authorization permits it.
7. Report missing and mismatched dependencies explicitly. Do not regenerate sealed records or update expected hashes to force a pass.

This guide omits protected membership, reviewer identities and private correspondence. It does not grant access or authorize historical or scientific execution.

## Platform instructions

Use the existing [T2 compatibility guide](g2_guard_compatibility.md) to create an isolated environment with Python 3.13.7, pytest 9.1.1 and pluggy 1.6.0. Install PyYAML 6.0.3 as specified by the runner. The repository does not include a complete public offline dependency lock for every optional test resource.

Windows PowerShell:

```powershell
python -m venv "$env:TEMP\chronoguard-public-v1"
$python = "$env:TEMP\chronoguard-public-v1\Scripts\python.exe"
& $python -m pip install -r requirements.g2-compat-v1.txt "PyYAML==6.0.3"
& $python -I -B scripts/run_public_offline_v1.py
```

Linux shell, after independently installing Python 3.13.7:

```sh
python3.13 -m venv "$HOME/chronoguard-public-v1"
"$HOME/chronoguard-public-v1/bin/python" -m pip install -r requirements.g2-compat-v1.txt 'PyYAML==6.0.3'
"$HOME/chronoguard-public-v1/bin/python" -I -B scripts/run_public_offline_v1.py
```

The commands use public test dependencies only. Native Linux execution has not yet been verified. A successful public offline run establishes only that the allowlisted tests passed in that environment. It does not establish full historical reproducibility, dataset restoration or scientific acceptance.
