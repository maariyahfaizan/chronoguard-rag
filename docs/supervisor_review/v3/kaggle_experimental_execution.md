# Fictional Kaggle checkpoint and notebook templates

The builder packages a pinned fictional preflight plan, source code, checksums and separate notebook templates for the modeled stages. All inputs and outcomes used by the tests are invented. The package entry points admit the synthetic scope only.

- [Preflight](../../../experiments/chronoguard_v3/experimental_preflight.py) verifies the frozen fictional cohort, planned conditions, input identities and context receipt states.
- [Package builder](../../../experiments/chronoguard_v3/build_kaggle_execution_package.py) checks the fictional manifest and serializes the notebook templates. The template preamble verifies the attached files and scope before opening a checkpoint.
- [Checkpoint implementation](../../../experiments/chronoguard_v3/kaggle_execution.py) binds SQLite state to the plan digest, records completed stages separately from failed attempts, rejects out-of-order work, and verifies snapshot identity on restore.
- [Offline regression tests](../../../experiments/chronoguard_v3/tests/test_kaggle_execution.py) build a temporary fictional archive, exercise the actual notebook cells in fresh local Python processes and check interruption, resume, failure recording and scope rejection.

From the repository root, the review command is:

```text
python -B -m pytest -q -p no:cacheprovider --noconftest experiments/chronoguard_v3/tests/test_kaggle_execution.py
```

The fixture exercises packaging and reproducibility. Production manifests, execution authorizations, notebook instances, model inputs and checkpoint contents are maintained in the controlled research workflow.
