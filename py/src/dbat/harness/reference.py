"""Checking the Python's loading and saving against the C++'s (PYTHON_PORT.md §9.1, P2).

    python -m dbat.harness.reference REF OUT

REF is what tools/py_ref.sh made: REF/orig, the data as it was, and REF/data, after the C++ booted it, wrote
statedump.txt and saved every file back. This copies REF/orig to OUT, boots it as far as the port goes, writes its
statedump.txt and saves the files whose savers are ported, then compares: each ported section of the dump, and
each saved file. Exits 0 if all of it matches.
"""

from __future__ import annotations

import filecmp
import os
import shutil
import sys
from pathlib import Path

from dbat.db.db import boot_world
from dbat.db.world.triggers import save_triggers
from dbat.entities.game_world import game_world_create
from dbat.harness.statedump import section_of, state_dump
from dbat.io.files import read_text
from dbat.structs import GameWorld
from dbat.util.log import set_logfile
from dbat.util.rng import circle_srandom
from dbat.vnum import trig_vnum

__all__ = ["main", "run"]

# The saved files the port writes so far, by directory and suffix
SAVED = [("world/trg", ".trg"), ("world/trg", "index")]


def roundtrip(g: GameWorld) -> None:
    """Saves what tools/roundtrip.cpp saves, as far as the savers are ported."""
    for z in g.zones.all():
        if g.trig_index.vnums_in(trig_vnum(z.bot), trig_vnum(z.top)):  # as on disk: no file for a zone without
            save_triggers(g, z)


def run(ref: Path, out: Path) -> tuple[list[str], bool]:
    """Boots and saves a copy of ref/orig in out; a report of what matches the C++'s, and whether all of it does."""
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ref / "orig", out, symlinks=True)
    here = os.getcwd()
    os.chdir(out)
    try:
        with open("boot.log", "w", encoding="utf-8") as log:
            set_logfile(log)
            g = game_world_create()
            circle_srandom(g, 12345)
            boot_world(g)
            sections = state_dump(g, "statedump.txt")
            roundtrip(g)
    finally:
        set_logfile(sys.stderr)
        os.chdir(here)

    report: list[str] = []
    ok = True
    theirs = section_of(read_text(ref / "data/statedump.txt"))
    ours = section_of(read_text(out / "statedump.txt"))
    for name in sections:
        if theirs[name] != ours[name]:
            ok = False
            first = next(
                (i for i, (a, b) in enumerate(zip(theirs[name], ours[name], strict=False)) if a != b),
                min(len(theirs[name]), len(ours[name])),
            )
            report.append(
                f"statedump {name}: differs at its line {first + 1} ({len(theirs[name])} lines, ours {len(ours[name])})"
            )
            report.append(f"  C++:    {theirs[name][first] if first < len(theirs[name]) else '(none)'!r}")
            report.append(f"  Python: {ours[name][first] if first < len(ours[name]) else '(none)'!r}")
        else:
            report.append(f"statedump {name}: same ({len(ours[name])} lines)")
    for directory, suffix in SAVED:
        names = sorted(n for n in os.listdir(ref / "data" / directory) if n.endswith(suffix))
        differ = [n for n in names if not filecmp.cmp(ref / "data" / directory / n, out / directory / n, shallow=False)]
        ok = ok and not differ
        report.append(f"{directory}/*{suffix}: {len(names) - len(differ)} of {len(names)} the same")
        report += [f"  differs: {directory}/{n}" for n in differ[:20]]
    return report, ok


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    report, ok = run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
    print("\n".join(report))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
