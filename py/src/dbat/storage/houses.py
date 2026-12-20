"""Houses: the objects left in each, in the database (the migration's M2b: dbat.storage.kept_json.HouseDocument, what
was its file, house/<vnum>.house, dbat.legacy.houses'), and booting the houses with their control records
(PORT_HISTORY.md §8.15). The game still writes and reads them as dbat.legacy.houses' text; load_house_file() reads
the old file, as dbat.harness.files compares it with the C++'s."""

from __future__ import annotations

import os
from typing import cast

from dbat.consts import HCONTROL_FILE, LIB_HOUSE, MAX_HOUSES, RoomFlag
from dbat.entities.flags import set_flag
from dbat.legacy import houses
from dbat.legacy.text import TextReader
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.etc import load_house_control, save_house_control
from dbat.storage.paths import why_unreadable
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.vnum import room_vnum
lazy from dbat.storage import kept_json
lazy from dbat.storage.world import stored

__all__ = ["boot_houses", "delete_house", "house_path", "load_house", "load_house_file", "save_all_houses",
           "save_house"]  # fmt: skip


def house_path(vnum: room_vnum | None) -> str | None:
    return None if vnum is None else f"{LIB_HOUSE}{vnum.value}.house"


def save_house(g: GameWorld, vnum: room_vnum | None) -> None:
    """Saves all objects in a house; its room stays flagged to be saved if they couldn't be, so the next pass tries
    again."""
    room = g.room(vnum)
    if room is None:
        return
    p = house_path(vnum)
    if p is None:
        return
    assert vnum is not None
    document = kept_json.house_document(vnum.value, houses.dumps(g, room.contents))
    if stored(g, lambda: g.world_store.save("houses", [document]), f"SYSERR: Couldn't write {p}"):
        set_flag(g.room(vnum), RoomFlag.HOUSE_CRASH, False)


def save_all_houses(g: GameWorld) -> None:
    for h in g.houses:
        if g.room(h.vnum) is not None:
            save_house(g, h.vnum)


def delete_house(g: GameWorld, vnum: room_vnum | None) -> None:
    """Deletes what save_house() kept of a house."""
    if vnum is not None:
        stored(g, lambda: g.world_store.delete("houses", vnum.value), f"SYSERR: Error deleting house #{vnum.value}.")


def load_house(g: GameWorld, vnum: room_vnum | None) -> bool:
    """The objects of a house, put back in it; False if they couldn't be (as logged, unless it has none kept)."""
    if g.room(vnum) is None:
        return False
    p = house_path(vnum)
    if p is None:
        return False
    assert vnum is not None
    document = g.world_store.get("houses", vnum.value)
    if document is None:
        return False
    try:
        houses.loads(g, TextReader(p, kept_json.house_text(cast("kept_json.HouseDocument", document))), vnum)
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}")
        return False
    return True


def load_house_file(g: GameWorld, vnum: room_vnum | None) -> bool:
    """load_house() from its old file (house/<vnum>.house)."""
    if g.room(vnum) is None:
        return False
    p = house_path(vnum)
    if p is None:
        return False
    try:
        reader = files.open_text(p)
    except LoadError:
        if os.path.exists(p):  # if it fails, NOT because of no file
            mud_log(f"SYSERR: READING HOUSE FILE {p} (5): {why_unreadable(p)}")
        return False
    try:
        houses.loads(g, reader, vnum)  # type: ignore[arg-type] - g.room(vnum) found it
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}")
        return False
    return True


def boot_houses(g: GameWorld) -> None:
    """From boot_db: loads the control records, the houses' objects, and sets their rooms' flags. A record whose
    owner or room is gone, or whose room is a house already, is dropped. LoadError if the control file is broken."""
    g.houses.clear()
    file = load_house_control(g)
    if file.missing:
        mud_log(f"   No houses to load_house. File '{HCONTROL_FILE}' does not exist.")
        return

    for temp_house in file.houses:
        if len(g.houses) >= MAX_HOUSES:
            break
        if g.player_name(temp_house.owner) is None:
            continue  # owner no longer exists -- skip
        if g.room(temp_house.vnum) is None:
            continue  # this vnum doesn't exist -- skip
        if g.house(temp_house.vnum) is not None:
            continue  # this vnum is already a house -- skip

        g.houses.append(temp_house)
        set_flag(g.room(temp_house.vnum), RoomFlag.HOUSE, True)
        load_house(g, temp_house.vnum)

    save_house_control(g)  # keeps what it held as etc/hcontrol.bak
    if file.converted:
        mud_log(
            f"Converted {HCONTROL_FILE} from the old binary format ({len(file.houses)} houses); the old file is kept "
            f"as {HCONTROL_FILE}.bak"
        )
