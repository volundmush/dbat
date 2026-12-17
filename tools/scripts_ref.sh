#!/usr/bin/env bash
# scripts_ref.sh OUT [dbat_test_scripts options...]: the test_scripts transcript with scripts stubbed, for the Python
# port's driver (PORT_HISTORY.md P4a; dbat.harness.scripts --stubbed).
#
# Runs build/bin/dbat_test_scripts (a debug build, where run_trigger() is a function of its own) under gdb, with
# run_trigger()'s first bytes patched in memory to "mov eax, 1; ret", as tools/py_ref.sh does: every trigger that fires
# runs as if its script were empty. Which triggers fire, the chance rolls, the players, the setup and the record are
# real, so the transcript checks everything the driver does but the script engine (P4b on). The cases it forks inherit
# the patch. OUT is the transcript; the options are dbat_test_scripts's own (--world DIR, --synthetic, a vnum prefix).
set -euo pipefail
[ $# -ge 1 ] || { echo "usage: $0 OUT [dbat_test_scripts options...]" >&2; exit 2; }
out=$(realpath -m "$1"); shift
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
bin="$root/build/bin/dbat_test_scripts"
[ -x "$bin" ] || { echo "scripts_ref: build $bin first (cmake --build build --target dbat_test_scripts)" >&2; exit 2; }
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cat > "$work/ref.gdb" <<GDB
set pagination off
set confirm off
set detach-on-fork on
set follow-fork-mode parent
handle SIGPIPE nostop noprint pass
handle SIGALRM nostop noprint pass
break main
run --transcript $out $* > $work/run.log 2>&1
set \$rt = (unsigned char *) &'(anonymous namespace)::run_trigger'
set *(\$rt + 0) = 0xb8
set *(\$rt + 1) = 0x01
set *(\$rt + 2) = 0x00
set *(\$rt + 3) = 0x00
set *(\$rt + 4) = 0x00
set *(\$rt + 5) = 0xc3
continue
quit
GDB
(cd "$work" && TMPDIR="$work" timeout 7200 gdb -q -batch -x "$work/ref.gdb" "$bin" > "$work/gdb.out" 2>&1) || true
tail -1 "$work/run.log"
[ -s "$out" ] || { echo "scripts_ref: no transcript; see the gdb output:" >&2; cat "$work/gdb.out" >&2; exit 1; }
