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
import re
import shutil
import sys
from pathlib import Path

from dbat.consts import CONFIG_FILE, NEW_OBJ_FILES, RENT_RENTED, RENT_TIMEDOUT
from dbat.db.db import boot_db
from dbat.db.etc.auction import auc_save
from dbat.db.etc.config_file import load_config
from dbat.db.etc.time_file import save_mud_time
from dbat.db.fileop import player_path
from dbat.db.players.aliases import read_aliases, write_aliases
from dbat.db.players.index import save_player_index
from dbat.db.players.pfile import load_char, save_char
from dbat.db.players.script_vars import read_saved_vars, save_char_vars
from dbat.db.world.guilds import save_guilds
from dbat.db.world.mobiles import save_mobiles
from dbat.db.world.objects import save_objects
from dbat.db.world.rooms import save_rooms
from dbat.db.world.shops import save_shops
from dbat.db.world.triggers import save_triggers
from dbat.db.world.zones import save_zone
from dbat.entities.assemblies import assemblySaveAssemblies
from dbat.entities.characters import clear_char
from dbat.entities.game_world import game_world_create
from dbat.harness.statedump import section_of, state_dump
from dbat.io.files import read_text
from dbat.io.load_error import load_error
from dbat.io.reader import fields, line_cursor, text_reader
from dbat.net.accounts import save_account, userLoad
from dbat.olc.cedit import save_config
from dbat.structs import GameWorld, char_data, descriptor_data, player_special_data
from dbat.util.log import set_logfile
from dbat.util.rng import circle_srandom
from dbat.vnum import trig_vnum

__all__ = ["main", "run"]

PINNED_TIME = 1800000000  # the clock, from the boot on, as tools/py_ref.sh and tools/roundtrip.cpp pin it

# The saved trees of players' files, compared file by file both ways (a file one side deleted counts), by directory
# and suffix, searched under the directory's buckets
SAVED_TREES = [
    ("plrfiles", ".plr"),
    ("plrvars", ".mem"),
    ("plralias", ".alias"),
    ("user", ".usr"),
]

# The saved files the port writes so far, by directory and suffix
SAVED = [
    ("world/zon", ".zon"),
    ("world/zon", "index"),
    ("world/mob", ".mob"),
    ("world/mob", "index"),
    ("world/obj", ".obj"),
    ("world/obj", "index"),
    ("world/shp", ".shp"),
    ("world/shp", "index"),
    ("world/gld", ".gld"),
    ("world/gld", "index"),
    ("world/trg", ".trg"),
    ("world/trg", "index"),
    ("world/wld", ".wld"),
    ("world/wld", "index"),
    ("etc", "config"),
    ("etc", "time"),
    ("etc", "auction"),
    ("etc", "assemblies"),
    ("plrfiles", "index"),
]


# What the port doesn't load yet shows in what it does: until a step is ported, its effects are masked on both sides
# of the comparison, and the report says so. Each is (the step, what it changes, the masking).
_ROOM_FLAGS = re.compile(r"^(\d+) (\S+) (\S+ \S+ \S+ -?\d+)$", re.M)  # a .wld room's zone, flags and sector line


_HOUSE_BITS = (1 << 11) | (1 << 12) | (1 << 13)  # room_flag house, house_crash and atrium: letters l, m and n


def _no_house_flags_dump(lines: list[str]) -> list[str]:
    """The rooms section without the flags houses set (house, house_crash, atrium) and what rooms hold."""
    out: list[str] = []
    for ln in lines:
        if ln.startswith("  holds"):
            continue
        if ln.startswith("room "):
            words = ln.split(" ")
            first, rest = words[7].split(",", 1)
            words[7] = f"{int(first) & ~_HOUSE_BITS},{rest}"
            ln = " ".join(words)
        out.append(ln)
    return out


def _no_house_flags_wld(text: str) -> str:
    def strip(m: re.Match[str]) -> str:
        letters = m[2] if m[2].isdigit() else "".join(c for c in m[2] if c not in "lmn")
        return f"{m[1]} {letters or '0'} {m[3]}"

    return _ROOM_FLAGS.sub(strip, text)


PENDING = {
    "statedump rooms": (
        "P2i",
        "houses flag their rooms (house, house_crash, atrium) and load their objects into them",
        _no_house_flags_dump,
    ),
    "world/wld": ("P2i", "the flags houses set on their rooms (house, house_crash, atrium)", _no_house_flags_wld),
}


def _crash_load_save(g: GameWorld, pc: char_data) -> None:
    """Until P2i ports Crash_load(): the save_char() it makes before loading any objects, for a player whose rent
    file says they rented or timed out. It saves the character a second time, and each save turns the list of their
    affects around (save_char() takes them off and puts them back on, newest first)."""
    path = player_path(NEW_OBJ_FILES, pc.name)
    if path is None:
        return
    for name in (path, path + ".bak"):  # the backup only if the file itself can't be read
        try:
            reader = text_reader.open(name)
        except load_error:
            continue
        in_ = line_cursor(reader)
        in_.next()
        rentcode = fields(in_.line).number(0)
        if rentcode in (RENT_RENTED, RENT_TIMEDOUT):
            save_char(g, pc)
        return


def roundtrip(g: GameWorld) -> None:
    """Saves what tools/roundtrip.cpp saves, as far as the savers are ported, in its order."""
    for i in range(g.top_of_p_table + 1):  # every player, with their script variables and aliases
        pc = char_data()
        clear_char(pc)
        pc.player_specials = player_special_data()
        pos = load_char(g, g.player_table[i].name, pc)
        if pos < 0:
            continue
        pc.pfilepos = pos  # save_char() skips characters without a player-file position
        save_char(g, pc)
        read_saved_vars(pc)
        save_char_vars(g, pc)
        read_aliases(g, pc)
        write_aliases(g, pc)
        _crash_load_save(g, pc)  # what they carry (Crash_load(), Crash_crashsave()): P2i
    for _, _, names in os.walk("user"):  # every account, by its file's name
        for name in names:
            if name.endswith(".usr"):
                d = descriptor_data()
                userLoad(d, name.removesuffix(".usr"))
                save_account(d)
    for z in g.zones.all():
        save_mobiles(g, z)
        save_objects(g, z)
        save_rooms(g, z)
        save_shops(g, z)
        save_guilds(g, z)
        if g.trig_index.vnums_in(trig_vnum(z.bot), trig_vnum(z.top)):  # as on disk: no file for a zone without
            save_triggers(g, z)
        save_zone(g, z)
    save_config(g, None)
    save_mud_time(g, g.time_info)
    auc_save(g)
    assemblySaveAssemblies(g)
    save_player_index(g)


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
            g.config_info.CONFFILE = CONFIG_FILE  # main(): the config, before the boot
            load_config(g)
            circle_srandom(g, 12345)  # as tools/py_ref.sh pins them, when boot_db() starts
            g.pinned_time = PINNED_TIME
            boot_db(g)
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
        pending = PENDING.get(f"statedump {name}")
        if pending is not None and theirs[name] != ours[name]:
            theirs[name], ours[name] = pending[2](theirs[name]), pending[2](ours[name])  # type: ignore[operator]
            report.append(f"statedump {name}: masked until {pending[0]}: {pending[1]}")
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
        pending = PENDING.get(directory)
        if pending is not None and differ:
            mask = pending[2]
            report.append(f"{directory}: masked until {pending[0]}: {pending[1]}")
            differ = [
                n
                for n in differ
                if mask(read_text(ref / "data" / directory / n)) != mask(read_text(out / directory / n))  # type: ignore[operator]
            ]
        ok = ok and not differ
        report.append(f"{directory}/*{suffix}: {len(names) - len(differ)} of {len(names)} the same")
        report += [f"  differs: {directory}/{n}" for n in differ[:20]]
    for directory, suffix in SAVED_TREES:
        theirs_files = _tree(ref / "data" / directory, suffix)
        ours_files = _tree(out / directory, suffix)
        only_theirs = sorted(theirs_files - ours_files)
        only_ours = sorted(ours_files - theirs_files)
        differ = [
            n
            for n in sorted(theirs_files & ours_files)
            if not filecmp.cmp(ref / "data" / directory / n, out / directory / n, shallow=False)
        ]
        ok = ok and not (only_theirs or only_ours or differ)
        same = len(theirs_files & ours_files) - len(differ)
        report.append(f"{directory}/**/*{suffix}: {same} of {len(theirs_files)} the same")
        report += [f"  only the C++'s: {directory}/{n}" for n in only_theirs[:10]]
        report += [f"  only ours: {directory}/{n}" for n in only_ours[:10]]
        report += [f"  differs: {directory}/{n}" for n in differ[:20]]
    return report, ok


def _tree(root: Path, suffix: str) -> set[str]:
    """The files under root ending in suffix, by their paths under it."""
    if not root.is_dir():
        return set()
    return {str(p.relative_to(root)) for p in root.rglob(f"*{suffix}") if p.is_file()}


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    report, ok = run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
    print("\n".join(report))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
