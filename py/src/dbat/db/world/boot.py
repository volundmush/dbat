"""Booting each kind of world file from its index, as libs/dbat/src/db/world/boot.cpp.

A kind's index (world/<kind>/index, or index.mini for a mini-mud) lists its files in the order they load. They are
all read first, so that the count of records, logged with how much memory they take, comes before anything they
hold is loaded; then each is loaded by its kind's reader.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    DB_BOOT_GLD,
    DB_BOOT_HLP,
    DB_BOOT_MOB,
    DB_BOOT_OBJ,
    DB_BOOT_SHP,
    DB_BOOT_TRG,
    DB_BOOT_WLD,
    DB_BOOT_ZON,
    GLD_PREFIX,
    HLP_PREFIX,
    INDEX_FILE,
    MINDEX_FILE,
    MOB_PREFIX,
    OBJ_PREFIX,
    SHP_PREFIX,
    TRG_PREFIX,
    WLD_PREFIX,
    ZON_PREFIX,
)
from dbat.io.load_error import load_error
from dbat.io.reader import fields, read_index, text_reader
from dbat.structs import SIZEOF, GameWorld
from dbat.util.log import mud_log
lazy from dbat.db.text.help import count_help_keywords, read_help_file, sort_help
lazy from dbat.db.world.guilds import read_guild_file
lazy from dbat.db.world.mobiles import read_mob_file
lazy from dbat.db.world.objects import read_object_file
lazy from dbat.db.world.rooms import read_room_file
lazy from dbat.db.world.shops import read_shop_file
lazy from dbat.db.world.triggers import read_trigger_file
lazy from dbat.db.world.zones import read_zone_file

__all__ = ["boot_index", "count_hash_records", "index_boot", "read_records"]


def count_hash_records(reader: text_reader) -> int:
    """The records of a file, as the old count found them: lines starting with "#", read in pieces of up to 127
    characters as fgets() into a 128-byte buffer read them (quirk: a long line's piece that starts with "#"
    counts)."""
    text = reader.text
    count = 0
    at = 0
    while at < len(text):
        if text[at] == "#":
            count += 1
        line_end = text.find("\n", at)
        line_end = len(text) if line_end == -1 else line_end + 1
        at = min(line_end, at + 127)
    return count


def _count_one(reader: text_reader) -> int:
    return 1


def _report_rooms(g: GameWorld, count: int) -> None:
    mud_log("   {:d} rooms, {:d} bytes.", count, SIZEOF["room_data"] * count)


def _report_mobs(g: GameWorld, count: int) -> None:
    mud_log("   {:d} mobs, {:d} bytes in index, {:d} bytes in prototypes.", count, SIZEOF["mob_index_data"] * count,
            SIZEOF["char_data"] * count)  # fmt: skip


def _report_objects(g: GameWorld, count: int) -> None:
    mud_log("   {:d} objs, {:d} bytes in index, {:d} bytes in prototypes.", count, SIZEOF["obj_index_data"] * count,
            SIZEOF["obj_data"] * count)  # fmt: skip


def _report_help(g: GameWorld, count: int) -> None:
    mud_log("   {:d} entries, {:d} bytes.", count, SIZEOF["help_index_element"] * count)


def _report_zones(g: GameWorld, count: int) -> None:
    mud_log("   {:d} zones, {:d} bytes.", count, SIZEOF["zone_data"] * count)


@dataclass(frozen=True, slots=True)
class _kind:
    mode: int
    prefix: str
    count: Callable[[text_reader], int]
    report: Callable[[GameWorld, int], None] | None  # logs the count; None for kinds that don't
    may_be_empty: bool  # shops and guilds: a world needs none
    load: Callable[[GameWorld, text_reader], None]
    finish: Callable[[GameWorld], None] | None  # after every file has loaded


def _kinds() -> list[_kind]:
    # a function, so that the lazy imports load only when a kind is booted
    return [
        _kind(DB_BOOT_ZON, ZON_PREFIX, _count_one, _report_zones, False, read_zone_file, None),
        _kind(DB_BOOT_TRG, TRG_PREFIX, count_hash_records, None, False, read_trigger_file, None),
        _kind(DB_BOOT_WLD, WLD_PREFIX, count_hash_records, _report_rooms, False, read_room_file, None),
        _kind(DB_BOOT_MOB, MOB_PREFIX, count_hash_records, _report_mobs, False, read_mob_file, None),
        _kind(DB_BOOT_OBJ, OBJ_PREFIX, count_hash_records, _report_objects, False, read_object_file, None),
        _kind(DB_BOOT_SHP, SHP_PREFIX, count_hash_records, None, True, read_shop_file, None),
        _kind(DB_BOOT_GLD, GLD_PREFIX, count_hash_records, None, True, read_guild_file, None),
        _kind(DB_BOOT_HLP, HLP_PREFIX, count_help_keywords, _report_help, False, read_help_file, sort_help),
    ]


def boot_index(g: GameWorld, mode: int) -> None:
    """Loads every file of kind mode that its index names; load_error if the kind can't be booted."""
    kind = next((k for k in _kinds() if k.mode == mode), None)
    if kind is None:
        raise load_error("", 0, f"there is no kind of world file {mode:d}")

    index = f"{kind.prefix}{MINDEX_FILE if g.mini_mud else INDEX_FILE}"
    names = read_index(index)

    # A file that can't be read is passed over in the count, so that a kind that may be empty still boots when its
    # index names only missing files; when there are records to load, it stops the boot.
    files: list[text_reader] = []
    missing: load_error | None = None
    count = 0
    for name in names:
        path = f"{kind.prefix}{name}"
        try:
            reader = text_reader.open(path)
        except load_error as e:
            mud_log("SYSERR: {}: can't be opened, and {} lists it", e.path, index)
            if missing is None:
                missing = load_error(e.path, 0, f"can't be opened, and {index} lists it")
            continue
        count += kind.count(reader)
        files.append(reader)

    if count == 0:
        if kind.may_be_empty:
            return
        raise load_error(index, 0, "the files it lists hold no records")
    if kind.report is not None:
        kind.report(g, count)
    if missing is not None:
        raise missing
    for reader in files:
        kind.load(g, reader)
    if kind.finish is not None:
        kind.finish(g)


def index_boot(g: GameWorld, mode: int) -> None:
    """boot_index(), stopping the game if it fails."""
    try:
        boot_index(g, mode)
    except load_error as e:
        mud_log("SYSERR: {}", e.text())
        sys.exit(1)


def read_records(reader: text_reader, label: str, read: Callable[[text_reader, int], None]) -> None:
    """Reads a file of "#<vnum>" records up to its "$", each with read(reader, vnum)."""
    none_read = -1  # before the first record; the errors print it so
    vnum = none_read
    while True:
        line = reader.line()
        if line is None:
            if vnum == none_read:  # quirk: so is a file whose only record is #-1
                raise reader.fail(f"the {label} file is empty")
            raise reader.fail(
                f"the file ends after {label} #{vnum:d}, where another or the '$' that ends the file was expected"
            )
        if line.startswith("$"):
            return
        if not line.startswith("#"):
            raise reader.fail(
                f"expected a #<vnum>, or the '$' that ends the file, after {label} #{vnum:d}; got '{line}'"
            )
        last = vnum
        f = fields(line[1:])
        vnum = f.number(vnum)
        if not f.count:
            raise reader.fail(f"expected a number after the '#', after {label} #{last:d}")
        if vnum >= 99999:
            return
        read(reader, vnum)
