#!/usr/bin/env bash
# golden.sh [--check]: writes the golden fixtures for the Python port (PORT_HISTORY.md, milestone P1) to
# py/tests/golden/, from tests/golden.cpp built in the debug tree (build/). With --check, writes them to a temporary
# directory instead and fails if they differ from the ones checked in.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cmake -S "$root" -B "$root/build" > /dev/null
cmake --build "$root/build" --target dbat_golden -j "${JOBS:-8}" > /dev/null
out="$root/py/tests/golden"
if [ "${1:-}" = "--check" ]; then
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  "$root/build/bin/dbat_golden" "$tmp"
  diff -r "$out" "$tmp" > /dev/null || { echo "golden.sh: the fixtures in py/tests/golden/ are out of date" >&2; exit 1; }
  echo "golden.sh: up to date"
else
  rm -rf "$out"
  "$root/build/bin/dbat_golden" "$out"
fi
