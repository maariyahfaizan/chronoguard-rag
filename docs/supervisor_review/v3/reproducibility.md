# V3 offline reproducibility

The review package contains source code and fictional fixtures. The commands below use local Python and existing dependencies. They require no credentials, datasets, model files, Kaggle access or network services at runtime.

## Standard review checks

Use Python 3.11 or newer with PyYAML and pytest installed. Run each command from the repository root. Use a separate process for each legacy guarded suite so its import and no-execution assertions run with the intended boundary.

```text
python -B -m src.eval.paired_binary_planning --grid
python -B -m pytest -q -p no:cacheprovider --noconftest experiments/chronoguard_v3/tests tests/test_paired_binary_planning.py tests/test_fresh_streamingqa_preparation_v1.py tests/test_kaggle_week6_prep.py tests/test_revised_synthetic_analysis.py tests/test_audit_week6_evidence.py
python -B scripts/run_g2_i3_no_execution_tests.py
python -B scripts/validate_g2_i4_no_execution.py
python -B scripts/validate_g2_i7_no_execution.py
```

Set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and clear inherited `PYTEST_ADDOPTS` and `PYTEST_PLUGINS` for the direct pytest command. Use `--basetemp` with a fresh writable directory if the default pytest temp directory is inaccessible. The fixtures exercise power arithmetic, deterministic sampling, exposure holds, plain/gzip recovery, digest-bound outputs and fictional result summaries. The [condition registry](../../../experiments/chronoguard_v3/condition_registry.json) is an aggregate count model. The [TEC fixture](../../../experiments/chronoguard_v3/tec_v0_1.py) requires `SYNTHETIC_ONLY` and provides no production dispatch.

The guarded legacy launchers verify no-execution behavior and unobserved-result boundaries. Their historical manifests pin physical source bytes. The Windows checkout used for review has `core.autocrlf=true` and repository attributes applied. A source ZIP with LF-only files can fail those historical checks. Use a separate checkout matching the recorded representation and keep the manifests intact.

## Optional parser-dependent regression

For a separately prepared checkout with an authorized local copy of the official StreamingQA parser at `third_party/streamingqa/extraction.py` and `pytz` installed, run the following against fictional gzip archives created by pytest. The third-party checkout and raw WMT inputs are outside the share-safe package.

```text
python -B -m pytest -q -p no:cacheprovider --noconftest tests/test_index_week6_target_evidence.py tests/test_recover_week6_targets_v1.py tests/test_week6_synthetic_integration_preflight.py
```

The real development evidence underwent a separate receipt and replay check. The [aggregate feasibility report](development_feasibility.md) states the result and limitations. The live plans, receipts, rosters, ledgers and measurements are controlled records.
