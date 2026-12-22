# G2 no-execution guard compatibility v1

This is a test environment for the original G2-I3 through G2-I7 boundaries.
The tested interpreter is **CPython 3.13.7 on Windows**. The package pins in
[requirements.g2-compat-v1.txt](../requirements.g2-compat-v1.txt) are
`pytest==9.1.1` and `pluggy==1.6.0`. Keep the research environment unchanged.

## Why pin pluggy?

The base guard denies calls whose function name starts with `_apply_` before
their bodies execute. This protects attack helpers. The export guard delegates
to the same check and adds restrictions on judging and statistical inference.
Pluggy 1.7.0 includes a legitimate hook helper named
`pluggy._caller.HookCaller._apply_defaults` that collides with this rule.
Pytest 9.1.1 permits pluggy versions from 1.5 up to, but excluding, 2.
Pinning pytest alone therefore leaves room for an incompatible resolution.

The investigation reproduced the name collision with inert code and inspected
the 1.7.0 source statically. The original failing environment's exact version
was not established. This suite tests 1.6.0, where the helper is absent.
It deliberately expects a synthetic function with that name to remain blocked.
No exception to the rule or change to an existing launcher is needed.

## Create a separate environment

Run from the repository root. Use an already installed CPython 3.13.7.
The commands check the patch version, refuse to reuse an existing destination,
and use the new interpreter explicitly. No activation is necessary. Only the
installation step needs access to a package index or an approved wheel mirror.

### Windows PowerShell

```powershell
$ErrorActionPreference = 'Stop'
$envDir = Join-Path $HOME 'chronoguard-g2-compat-v1'
if (Test-Path -LiteralPath $envDir) { throw 'Choose a new environment directory' }
py -3.13 -I -c "import sys; sys.exit(0 if sys.version_info[:3] == (3,13,7) else 'CPython 3.13.7 required')"
if ($LASTEXITCODE -ne 0) { throw 'Check the interpreter version' }
py -3.13 -I -m venv $envDir
if ($LASTEXITCODE -ne 0) { throw 'Environment creation failed' }
$python = Join-Path $envDir 'Scripts/python.exe'
& $python -I -m pip --isolated install -r requirements.g2-compat-v1.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $python -I -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTEST_ADDOPTS = ''
$env:PYTEST_PLUGINS = ''
$tempBase = Join-Path $env:TEMP ('cg-g2-' + [guid]::NewGuid().ToString('N'))
& $python -I -B -m pytest -q -p no:cacheprovider --noconftest --basetemp=$tempBase tests/test_g2_guard_compatibility.py
if ($LASTEXITCODE -ne 0) { throw 'G2 compatibility checks failed' }
```

### POSIX shell

```sh
(
  set -eu
  envdir="$HOME/chronoguard-g2-compat-v1"
  if [ -e "$envdir" ] || [ -L "$envdir" ]; then
    echo 'Choose a new environment directory' >&2
    exit 1
  fi
  python3.13 -I -c "import sys; sys.exit(0 if sys.version_info[:3] == (3,13,7) else 'CPython 3.13.7 required')"
  python3.13 -I -m venv "$envdir"
  py="$envdir/bin/python"
  "$py" -I -m pip --isolated install -r requirements.g2-compat-v1.txt
  "$py" -I -m pip check
  export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTEST_ADDOPTS='' PYTEST_PLUGINS=''
  tempbase="$(mktemp -d)/cases"
  "$py" -I -B -m pytest -q -p no:cacheprovider --noconftest --basetemp="$tempbase" tests/test_g2_guard_compatibility.py
)
```

For an existing compatible environment, skip creation and installation. Use its
explicit interpreter path for the final test command. Always use a fresh
temporary base because pytest clears its base directory. Dependency mismatches
stop collection with a message giving the required and observed versions.
Do not change the research environment to satisfy this check.

## What the regression suite establishes

[The compatibility suite](../tests/test_g2_guard_compatibility.py) verifies
the two guard files and five launcher files against the corresponding
`audits/g2_i3_v1` through `audits/g2_i7_v1` source inventories and all three
G4 submission baseline inventories. It checks preservation of the T1 files,
original dependency files, Git attributes and historical records around the run.

Each guard installation runs in a disposable isolated Python child. The
parent retains its own profiling state. The legitimate child installs the
boundary before importing pytest, disables external plugin autoload, ignores
conftest and project configuration, and checks setup, fixture, test, teardown
and session completion. Negative checks exercise synthetic names, the import
finder and inert audit events. No retrieval, generation, attack, judge,
statistical inference, defense, model loading or actual network request is
needed. Process creation belongs to the parent test harness.

Expected denials use the original guard's reviewed probe lifecycle. An
unexpected profile exception can clear Python's profiling callback. The suite
checks both an uncaught denial that terminates a child and a pytest denial
where the teardown health check detects lost profiling and fail-fast stops
the next test. Never suppress a denial and continue the session.

## Limits

The two pins establish a tested compatibility combination. They do not lock
all transitive packages, wheel hashes, system libraries, interpreters or
platforms. The POSIX instructions are provided for independent verification.
A passing run does not certify a native Linux environment, replay the five
historical G2 suites, resolve T1 byte mismatches or missing private inputs,
or authorize research execution. Retain the original launchers, allowlists,
reviewed guard hashes and scientific approval process.
