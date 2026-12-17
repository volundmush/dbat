#!/usr/bin/env bash
# py_ref.sh [--boot [--resets N]] DATA OUT: the C++ reference for the Python port (PORT_HISTORY.md, milestones P2-P3).
#
# Copies DATA to OUT/data, boots the C++ server on it under gdb with the RNG seed pinned (12345, as verify.sh does)
# and the clock pinned (1800000000, as tools/roundtrip.cpp pins it, from the start of boot_db() on: the game's time
# and the weather it rolls come from the clock), and stops it:
#
#   by default, at the first zone reset: everything has been loaded, and nothing has been reset yet (P2);
#   with --boot, when boot_db() returns: every zone has been reset once (P3), and with --resets N, after every zone
#   has then been reset N more times (tools/statedump.cpp's reset_every_zone()).
#
# There it writes OUT/data/statedump.txt (tools/statedump.cpp) and saves every file back (tools/roundtrip.cpp, with
# the clock pinned), then kills the server. OUT/orig is the untouched copy, for the Python side to load.
#
# Scripts don't run: every trigger that fires runs as if its script were empty, until the Python port has the script
# engine (P4). run_trigger()'s first bytes are patched in memory to "mov eax, 1; ret", so it returns 1 at once (a
# breakpoint would do the same, but one hit inside a function gdb calls abandons the call). Which triggers fire, and
# the chance rolls that decide it, are real. That needs run_trigger() to be a function of its own, so the server is
# built with -fno-inline.
#
# The Python port boots OUT/orig the same way and must write the same statedump.txt and the same saved files
# (py/tests/test_reference.py, dbat.harness.reference). The server is built once into build/py-ref; the C++ is
# frozen, so it only needs building again if that changes (delete build/py-ref). Never point DATA at the live data:
# it isn't changed, but OUT is a full copy of it.
set -euo pipefail
mode=first-reset resets=0
while [ $# -gt 2 ]; do
  case $1 in
    --boot) mode=boot; shift ;;
    --resets) resets=$2; shift 2 ;;
    *) echo "usage: $0 [--boot [--resets N]] DATA OUT" >&2; exit 2 ;;
  esac
done
[ $# -eq 2 ] || { echo "usage: $0 [--boot [--resets N]] DATA OUT" >&2; exit 2; }
data=$(cd "$1" && pwd)
out=$2
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
bin="$root/build/py-ref"
[ -x "$bin/dbat" ] || "$root/tools/build-tree.sh" "$root" "$bin" -O1 -fno-inline
rm -rf "$out"
mkdir -p "$out/orig" "$out/data"
cp -a "$data/." "$out/orig/"
cp -a "$data/." "$out/data/"
out=$(cd "$out" && pwd)
echo "$mode $resets" > "$out/mode"  # for the Python side: where to stop
{
  cat <<'GDB'
set pagination off
set confirm off
handle SIGPIPE nostop noprint pass
break boot_db
run -d data 4196 > boot.log 2>&1
call (void)circle_srandom(g, 12345)
set var g->pinned_time = 1800000000
set $rt = (unsigned char *) &'(anonymous namespace)::run_trigger'
set *($rt + 0) = 0xb8
set *($rt + 1) = 0x01
set *($rt + 2) = 0x00
set *($rt + 3) = 0x00
set *($rt + 4) = 0x00
set *($rt + 5) = 0xc3
GDB
  if [ "$mode" = boot ]; then
    echo "break game_loop.cpp:94"  # the line after boot_db()
    echo "continue"
    [ "$resets" -gt 0 ] && echo "call (long)reset_every_zone(g, $resets)"
  else
    echo "break reset_zone"
    echo "continue"
  fi
  cat <<'GDB'
call (long)state_dump(g)
call (long)roundtrip_dump(g)
kill
quit
GDB
} > "$out/ref.gdb"
(cd "$out" && timeout 3600 gdb -q -batch -x "$out/ref.gdb" "$bin/dbat" > gdb.out 2>&1) || true
if [ ! -s "$out/data/statedump.txt" ]; then
  echo "py_ref: no statedump.txt; see $out/gdb.out and $out/boot.log" >&2
  exit 1
fi
echo "py_ref: $out/data ($(grep -c . "$out/data/statedump.txt") statedump lines)"
