#!/usr/bin/env bash
# scripts/smoke_check.sh <project_dir> — copies project_dir to a scratch
# directory before installing a venv into it, so a committed golden
# fixture is never polluted with .venv/ (or, for a freshly-generated
# temp-dir project, this is just belt-and-suspenders).
set -euo pipefail
project_dir="$1"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
cp -R "$project_dir/." "$scratch/"
python3 -m venv "$scratch/.venv"
"$scratch/.venv/bin/pip" install -q -e "$scratch"
"$scratch/.venv/bin/python" - <<'PYEOF'
import importlib
import pkgutil
import sys

import src

failures = []
for module_info in pkgutil.walk_packages(
    src.__path__, prefix='src.', onerror=lambda name: failures.append(f'{name}: package import failed')
):
    try:
        importlib.import_module(module_info.name)
    except Exception as exc:  # noqa: BLE001 - report every failure, don't stop at the first
        failures.append(f'{module_info.name}: {exc!r}')

if failures:
    print(f'{len(failures)} module(s) failed to import:', file=sys.stderr)
    for line in failures:
        print(f'  {line}', file=sys.stderr)
    sys.exit(1)

print('all modules under src/ imported cleanly', file=sys.stderr)
PYEOF
