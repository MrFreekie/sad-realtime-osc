#!/usr/bin/env bash
# Copies the published site into <dir>: used by the deploy job in pages.yml
# and by tests/check_offline.mjs, so the test runs on exactly what ships.
set -euo pipefail
cd "$(dirname "$0")/.."
out=$1
mkdir -p "$out/tests"
cp index.html sw.js "$out/"
cp -r web shared "$out/"
cp tests/parity_common.py tests/parity_cases.json "$out/tests/"
find "$out" -name '__pycache__' -prune -exec rm -rf {} +
