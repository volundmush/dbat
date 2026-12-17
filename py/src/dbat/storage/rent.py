"""Players' rent files, plrobjs/<bucket>/<name>.new (dbat.legacy.rent): saving what a player has, loading it again
(from the file's backup if it can't be read), listing it, and deleting the files that have timed out
(PORT_HISTORY.md §8.15)."""

from __future__ import annotations

import os

from dbat.consts import SECS_PER_REAL_DAY, AdminLevel, LogLevel, Rent
from dbat.entities import Character, Object
from dbat.legacy import rent
from dbat.legacy.object_records import BagRows, RecordKind
from dbat.legacy.object_records import loads as load_records
from dbat.legacy.text import LineCursor, TextReader
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.paths import PlayerFile, player_file, why_unreadable
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import take_int
from dbat.vnum import obj_vnum
lazy from dbat.storage.players import save_player
lazy from dbat.systems.rent import unpack_rented

__all__ = [
    "clean_all",
    "clean_rent_file",
    "delete_backup",
    "delete_if_crash",
    "delete_rent_file",
    "list_rent",
    "load_rent",
    "write_rent",
]


def _open(name: str, doing: str, number: int) -> tuple[TextReader | None, str | None]:
    """The rent file of name, open, and its path; no reader, logging why with the message's number if it is there but
    can't be read (unless doing is empty)."""
    path = player_file(PlayerFile.RENT, name)
    if path is None:
        return None, None
    try:
        return files.open_text(path), path
    except LoadError:
        if doing and os.path.exists(path):
            mud_log(f"SYSERR: {doing} {path} ({number}): {why_unreadable(path)}")
        return None, path


def write_rent(ch: Character, rentcode: Rent, cost: int, save_type: str) -> bool:
    """ch's things saved (the file it replaces kept as <name>.bak, which load_rent() falls back to); False if they
    couldn't be."""
    path = player_file(PlayerFile.RENT, ch.display_name())
    if path is None:
        mud_log(f"SYSERR: {'objsave.cpp'}:{0}: get_filename failed for {save_type} of {ch.display_name()}")
        return False
    return files.replace(path, rent.dumps(ch, rentcode, cost), True)


def delete_backup(ch: Character) -> None:
    path = player_file(PlayerFile.RENT, ch.display_name())
    if path is None:
        return
    try:
        os.remove(path + ".bak")
    except FileNotFoundError:
        pass
    except OSError:
        mud_log("ERROR: Couldn't delete_rent_file backup inv.")


def delete_rent_file(name: str) -> bool:
    reader, path = _open(name, "deleting crash file", 1)
    if reader is None or path is None:
        return False
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        mud_log(f"SYSERR: deleting crash file {path} (2): {e.strerror or str(e)}")
    return True


def _header(reader: TextReader, rentcode: Rent | None) -> tuple[rent.Header, LineCursor]:
    lines = LineCursor(reader)
    lines.next()
    return rent.read_header(lines.line, rentcode), lines


def delete_if_crash(ch: Character) -> bool:
    """ch's rent file deleted if it is a crash save; False if there's none."""
    reader, _ = _open(ch.display_name(), "checking for crash file", 3)
    if reader is None:
        return False
    if _header(reader, Rent.UNDEFINED)[0].rentcode == Rent.CRASH:
        delete_rent_file(ch.display_name())
    return True


def clean_rent_file(g: GameWorld, name: str) -> bool:
    """name's rent file deleted if it has timed out; whether it was."""
    reader, _ = _open(name, "OPENING OBJECT FILE", 4)
    if reader is None:
        return False
    h, _ = _header(reader, Rent.UNDEFINED)
    csd = g.config_info.csd
    if h.rentcode in (Rent.CRASH, Rent.FORCED, Rent.TIMED_OUT):
        if h.timed < g.now() - (csd.crash_file_timeout * SECS_PER_REAL_DAY):
            delete_rent_file(name)
            filetype = (
                "crash" if h.rentcode == Rent.CRASH else "forced rent" if h.rentcode == Rent.FORCED else "idlesave"
            )
            mud_log(f"    Deleting {name}'s {filetype} file.")
            return True
        # Must retrieve rented items w/in 30 days
    elif h.rentcode == Rent.RENTED and h.timed < g.now() - (csd.rent_file_timeout * SECS_PER_REAL_DAY):
        delete_rent_file(name)
        mud_log(f"    Deleting {name}'s rent file.")
        return True
    return False


def clean_all(g: GameWorld) -> None:
    for i in range(g.top_of_p_table + 1):
        if g.player_table[i].name:
            clean_rent_file(g, g.player_table[i].name)


def load_rent(ch: Character) -> int:
    """Loads ch's objects from their rent file (or its backup, if it can't be read): 1 if they have none, -1 if
    neither could be read, else whether they should be charged for them (0) or not (1)."""
    g = ch.world
    path = player_file(PlayerFile.RENT, ch.display_name())
    if path is None:
        return 1
    backup = path + ".bak"

    try:
        reader = files.open_text(path)
    except LoadError:
        pass
    else:
        return _load_file(ch, reader)

    if not os.path.exists(path) and not os.path.exists(backup):
        return 1  # never had any, or lost them all and saved that

    mud_log(f"SYSERR: READING OBJECT FILE {path} (5): {why_unreadable(path)}")
    ch.send(
        "\r\n********************* NOTICE *********************\r\nThere was a problem loading your objects from "
        "disk.\r\nTrying your backup object file.\r\n"
    )

    try:
        reader = files.open_text(backup)
    except LoadError:
        pass
    else:
        mudlog(
            g,
            LogLevel.NORMAL,
            max(AdminLevel.IMMORTAL, ch.invis_level),
            True,
            f"{ch.display_name()} loading backup object file {backup}.",
        )
        return _load_file(ch, reader)

    mud_log(f"SYSERR: {'objsave.cpp'}:{0}: fopen backup object file failed for {backup}: {why_unreadable(backup)}")
    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.IMMORTAL, ch.invis_level),
        True,
        f"{ch.display_name()} entering game with no equipment. Loading backup failed.",
    )
    ch.send(
        "\r\n********************* NOTICE *********************\r\nThere was a problem loading your objects from "
        "backup.\r\nContact staff for assistance.\r\n"
    )
    return -1


_RENT_MESSAGES: dict[Rent | None, tuple[LogLevel, str]] = {
    Rent.RENTED: (LogLevel.NORMAL, "{} un-renting and entering game."),
    Rent.CRASH: (LogLevel.NORMAL, "{} retrieving crash-saved items and entering game."),
    Rent.CRYO: (LogLevel.NORMAL, "{} un-cryo'ing and entering game."),
    Rent.FORCED: (LogLevel.NORMAL, "{} retrieving force-saved items and entering game."),
    Rent.TIMED_OUT: (LogLevel.NORMAL, "{} retrieving force-saved items and entering game."),
}


def _load_file(ch: Character, reader: TextReader) -> int:
    g = ch.world
    h, in_ = _header(reader, Rent.UNDEFINED)
    orig_rent_code = h.rentcode

    if orig_rent_code in (Rent.RENTED, Rent.TIMED_OUT):
        save_player(ch)
    level, message = _RENT_MESSAGES.get(
        orig_rent_code, (LogLevel.BRIEF, "WARNING: {} entering game with undefined rent code.")
    )
    mudlog(g, level, max(AdminLevel.IMMORTAL, ch.invis_level), True, message.format(ch.display_name()))

    if not in_.eof:
        in_.next()

    rows = BagRows(g, ch, None)
    num_objs = 0

    def loaded(temp: Object, locate: int) -> None:
        nonlocal num_objs
        num_objs += 1
        unpack_rented(ch, temp, locate)
        rows.place(temp, locate)

    try:
        load_records(g, in_, RecordKind.rent, loaded)
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}")
        return False
    rows.spill_all()  # those whose container never came, to the inventory

    # Little hoarding check. -gg 3/1/98
    mudlog(
        g,
        LogLevel.NORMAL,
        max(AdminLevel.IMMORTAL, ch.invis_level),
        True,
        f"{ch.display_name()} (level {ch.total_level()}) has {num_objs} objects (max "
        f"{g.config_info.csd.max_obj_save}).",
    )
    return orig_rent_code not in (Rent.RENTED, Rent.CRYO)


def list_rent(ch: Character, name: str) -> None:
    """What name's rent file holds (show rent): its kind, then each object and what it costs."""
    g = ch.world
    reader, path = _open(name, "", 0)
    if reader is None:
        ch.send(f"{name} has no rent file.\r\n")
        return
    ch.send(f"{path or ''}\r\n")

    h, lines = _header(reader, None)
    kinds = {Rent.RENTED: "Rent", Rent.CRASH: "Crash", Rent.CRYO: "Cryo", Rent.TIMED_OUT: "TimedOut",
             Rent.FORCED: "TimedOut"}  # fmt: skip
    ch.send(f"{kinds.get(h.rentcode, 'Undef')}\r\n")  # type: ignore[arg-type]

    buf = ""
    while lines.next():
        if not lines.line.startswith("#"):
            continue
        taken = take_int(lines.line[1:])
        if taken is None:
            continue
        nr = taken[0]
        if nr != -1:
            if g.obj_proto(obj_vnum(nr)) is not None:
                obj = nn(g.read_object(obj_vnum(nr)))
                buf += f"[{nr:>5}] ({obj.cost_per_day:>5}au) {obj.short_description:<20}\r\n"
                obj.extract()
            else:
                buf += f"[-----] NONEXISTENT OBJECT #{nr}\r\n"
            continue
        # a unique item: past its values and XAP lines, its name, its short description kept, its long and action
        # descriptions, then the line whose last number is its cost per day
        lines.next()
        lines.next()
        strings: list[str] = []
        try:
            for _ in range(4):
                strings.append(lines.string("a listed rent file's object"))
        except LoadError as e:
            mud_log(f"SYSERR: {e.text()}")
            break
        lines.next()
        numbers: list[int] = []  # the line's first eight numbers, as far as they go
        rest = lines.line
        while len(numbers) < 8 and (taken := take_int(rest)) is not None:
            numbers.append(taken[0])
            rest = taken[1]
        cost_per_day = numbers[7] if len(numbers) == 8 else 0
        buf += f"[{nr:>5}] ({cost_per_day:>5}au) {strings[1] or '(null)':<20}\r\n"
    ch.send(buf)
