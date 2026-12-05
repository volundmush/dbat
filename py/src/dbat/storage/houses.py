"""Houses' files: the objects left in each, house/<vnum>.house (dbat.legacy.houses), and booting the houses with
their control records (PYTHON_PORT.md §8.15)."""

from __future__ import annotations

import os

from dbat.consts import HCONTROL_FILE, LIB_HOUSE, MAX_HOUSES, RoomFlag
from dbat.entities.flags import set_flag
from dbat.legacy import houses
from dbat.load_error import load_error
from dbat.storage import files
from dbat.storage.etc import load_house_control, save_house_control
from dbat.storage.paths import why_unreadable
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none, room_vnum

__all__ = ["boot_houses", "delete_house", "house_path", "load_house", "save_all_houses", "save_house"]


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
    if files.replace(p, houses.dumps(g, room.contents), True):
        set_flag(g.room(vnum), RoomFlag.HOUSE_CRASH, False)


def save_all_houses(g: GameWorld) -> None:
    for h in g.houses:
        if g.room(h.vnum) is not None:
            save_house(g, h.vnum)


def delete_house(vnum: room_vnum | None) -> None:
    """Deletes a house's save_house file."""
    p = house_path(vnum)
    if p is None or not os.path.exists(p):
        return
    try:
        os.remove(p)
    except OSError as e:
        mud_log("SYSERR: Error deleting house file #{:d}. (2): {}", raw_or_none(vnum), e.strerror or str(e))


def load_house(g: GameWorld, vnum: room_vnum | None) -> bool:
    """The objects of a house, put back in it; False if they couldn't be (as logged, unless it has no file)."""
    if g.room(vnum) is None:
        return False
    p = house_path(vnum)
    if p is None:
        return False
    try:
        reader = files.open_text(p)
    except load_error:
        if os.path.exists(p):  # if it fails, NOT because of no file
            mud_log("SYSERR: READING HOUSE FILE {} (5): {}", p, why_unreadable(p))
        return False
    try:
        houses.loads(g, reader, vnum)  # type: ignore[arg-type] - g.room(vnum) found it
    except load_error as e:
        mud_log("SYSERR: {}", e.text())
        return False
    return True


def boot_houses(g: GameWorld) -> None:
    """From boot_db: loads the control records, the houses' objects, and sets their rooms' flags. A record whose
    owner or room is gone, or whose room is a house already, is dropped. load_error if the control file is broken."""
    g.houses.clear()
    file = load_house_control()
    if file.missing:
        mud_log("   No houses to load_house. File '{}' does not exist.", HCONTROL_FILE)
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
        mud_log("Converted {} from the old binary format ({:d} houses); the old file is kept as {}.bak", HCONTROL_FILE,
                len(file.houses), HCONTROL_FILE)  # fmt: skip
