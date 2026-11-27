#!/usr/bin/env bash
# py_ref.sh DATA OUT: the C++ reference for the Python port's file I/O (PYTHON_PORT.md, milestone P2).
#
# Copies DATA to OUT/data, boots the C++ server on it under gdb with the RNG seed pinned (12345, as verify.sh does)
# and the clock pinned (1800000000, as tools/roundtrip.cpp pins it, from the start of boot_db() on: the game's time
# and the weather it rolls come from the clock), and stops it at the first zone reset: everything has been loaded,
# and nothing has been reset yet (resets are P3). There it writes OUT/data/statedump.txt (tools/statedump.cpp) and saves every file back (tools/roundtrip.cpp, with
# the clock pinned), then kills the server. OUT/orig is the untouched copy, for the Python side to load.
#
# The Python port boots OUT/orig the same way and must write the same statedump.txt and the same saved files
# (py/tests/test_reference.py, dbat.harness.reference). The server is built once into build/py-ref; the C++ is frozen, so it only needs
# building again if that changes (delete build/py-ref). Never point DATA at the live data: it isn't changed, but OUT
# is a full copy of it.
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: $0 DATA OUT" >&2; exit 2; }
data=$(cd "$1" && pwd)
out=$2
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
bin="$root/build/py-ref"
[ -x "$bin/dbat" ] || "$root/tools/build-tree.sh" "$root" "$bin" -O1
rm -rf "$out"
mkdir -p "$out/orig" "$out/data"
cp -a "$data/." "$out/orig/"
cp -a "$data/." "$out/data/"
out=$(cd "$out" && pwd)
cat > "$out/ref.gdb" <<'GDB'
set pagination off
set confirm off
handle SIGPIPE nostop noprint pass
break boot_db
run -d data 4196 > boot.log 2>&1
call (void)circle_srandom(g, 12345)
set var g->pinned_time = 1800000000
break reset_zone
continue
call (long)state_dump(g)
call (long)roundtrip_dump(g)
kill
quit
GDB
(cd "$out" && timeout 1200 gdb -q -batch -x "$out/ref.gdb" "$bin/dbat" > gdb.out 2>&1) || true
if [ ! -s "$out/data/statedump.txt" ]; then
  echo "py_ref: no statedump.txt; see $out/gdb.out and $out/boot.log" >&2
  exit 1
fi
echo "py_ref: $out/data ($(grep -c . "$out/data/statedump.txt") statedump lines)"
