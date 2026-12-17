#!/usr/bin/env bash
# drivers_ref.sh OUT [SHARDS]: the C++ transcripts of test_commands and test_techniques, for the Python port's twins
# (PORT_HISTORY.md P5; dbat.harness.commands, dbat.harness.techniques).
#
# Each driver runs as SHARDS processes (16 for the commands and 24 for the techniques unless given), each shard in a
# directory of its own: the cases of a shard run in order and see what earlier ones saved, so the Python runs each
# shard the same way and must be given the same number of them. OUT/commands/shardK.txt and
# OUT/techniques/shardK.txt are the parts; each shard's log, with its exit status, is beside it.
set -euo pipefail
[ $# -ge 1 ] || { echo "usage: $0 OUT [SHARDS]" >&2; exit 2; }
out=$(realpath -m "$1")
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
for driver in commands techniques; do
  bin="$root/build/bin/dbat_test_$driver"
  [ -x "$bin" ] || { echo "drivers_ref: build $bin first (cmake --build build --target dbat_test_$driver)" >&2; exit 2; }
done
run() { # run DRIVER SHARDS DIR
  local driver=$1 n=$2 dir=$3
  rm -rf "$dir"
  mkdir -p "$dir"
  for k in $(seq 0 $((n - 1))); do
    mkdir -p "$dir/run$k"
    (cd "$dir/run$k" && "$root/build/bin/dbat_test_$driver" --transcript "$dir/shard$k.txt" --shard "$k/$n" \
      > "$dir/log$k.txt" 2>&1; echo "exit $?" >> "$dir/log$k.txt") &
  done
  wait
  rm -rf "$dir"/run*
}
run commands "${2:-16}" "$out/commands"
run techniques "${2:-24}" "$out/techniques"
echo "drivers_ref: $(cat "$out"/commands/shard*.txt | grep -c '^######## ') commands cases," \
  "$(cat "$out"/techniques/shard*.txt | grep -c '^######## ') techniques cases"
