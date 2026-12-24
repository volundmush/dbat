"""Save Rooms: a room flagged SAVE keeps what lies in it, in the database (dbat.storage.kept_json.SavedRoomDocument,
the records dbat.legacy.houses writes, as a house's file had them). Booting puts each one's objects back; autosave,
copyover and shutdown save them all. A room whose flag is taken away keeps its record, unloaded, until it is a Save
Room again (each boot logs how many such there are).

They replace the house system (etc/hcontrol, hcontrol, hsedit, house/<vnum>.house): dbat.import_world makes each
house record's room a Save Room (save_rooms_from_houses()), and dbat.import_state its file what the room keeps. The
old files are still read here for that, for dbat.convert_property and for dbat.harness.files."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, cast

from dbat.consts import HCONTROL_FILE, LIB_HOUSE, RoomFlag
from dbat.entities.flags import set_flag
from dbat.legacy import hcontrol, houses
from dbat.legacy.text import TextReader
from dbat.load_error import LoadError
from dbat.storage import files
from dbat.storage.paths import why_unreadable
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.vnum import room_vnum
lazy from dbat.storage import kept_json
lazy from dbat.storage.world import stored

if TYPE_CHECKING:
    from pydantic import BaseModel

    from dbat.entities import Room
    from dbat.storage.world_store import WorldKind

__all__ = [
    "HouseRecords",
    "SaveRoomsMade",
    "boot_save_rooms",
    "house_path",
    "load_saved_room",
    "load_saved_room_file",
    "read_house_records",
    "save_room",
    "save_rooms",
    "save_rooms_from_houses",
]


def house_path(vnum: room_vnum | None) -> str | None:
    """The old file of what a house kept (house/<vnum>.house), the name its records are read and logged by."""
    return None if vnum is None else f"{LIB_HOUSE}{vnum.value}.house"


def save_room(g: GameWorld, room: Room) -> None:
    """What lies in the room, kept; its room stays flagged to be saved if it couldn't be, so the next pass tries
    again."""
    vnum = room.number
    document = kept_json.saved_room_document(vnum.value, houses.dumps(g, room.contents))
    if stored(g, lambda: g.world_store.save("saved_rooms", [document]), f"SYSERR: Couldn't save room {vnum.value}"):
        set_flag(room, RoomFlag.HOUSE_CRASH, False)


def save_rooms(g: GameWorld) -> None:
    """Every Save Room's objects, kept."""
    for room in g.rooms.all():
        if RoomFlag.SAVE in room.room_flags:
            save_room(g, room)


def _put_back(g: GameWorld, vnum: room_vnum, document: kept_json.SavedRoomDocument) -> bool:
    try:
        houses.loads(g, TextReader(house_path(vnum) or "", kept_json.kept_text(document)), vnum)
    except LoadError as e:
        mud_log(f"SYSERR: {e.text()}")
        return False
    return True


def load_saved_room(g: GameWorld, vnum: room_vnum | None) -> bool:
    """What the room keeps, put back in it; False if it couldn't be (as logged, unless it keeps nothing)."""
    if vnum is None or g.room(vnum) is None:
        return False
    document = g.world_store.get("saved_rooms", vnum.value)
    return document is not None and _put_back(g, vnum, cast("kept_json.SavedRoomDocument", document))


def load_saved_room_file(g: GameWorld, vnum: room_vnum | None) -> bool:
    """load_saved_room() from a house's old file (house/<vnum>.house)."""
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


def boot_save_rooms(g: GameWorld) -> None:
    """From boot_db: each Save Room's objects put back."""
    left = 0
    for document in cast("list[kept_json.SavedRoomDocument]", g.world_store.all("saved_rooms")):
        vnum = room_vnum(document.room)
        room = g.room(vnum)
        if room is None or RoomFlag.SAVE not in room.room_flags:
            left += 1
            continue
        _put_back(g, vnum, document)
    if left:
        mud_log(f"   {left} rooms keep objects but aren't Save Rooms: left as they are.")


# ---- the old house records ----


@dataclass(slots=True, eq=False)
class HouseRecords:
    """What etc/hcontrol holds."""

    houses: list[hcontrol.House] = field(default_factory=lambda: [])
    missing: bool = False
    converted: bool = False  # the old binary dump, empty: none


def read_house_records(g: GameWorld, path: str = HCONTROL_FILE) -> HouseRecords:
    """The house records of an old house control file (missing, if there is none); LoadError if it can't be read."""
    got = HouseRecords()
    try:
        reader = files.open_text(path)
    except LoadError:
        if os.path.exists(path):
            raise
        got.missing = True
        return got
    if hcontrol.is_binary(reader.text):
        if reader.text:
            raise NotImplementedError("the old binary house control file: convert it with the C++ server first")
        got.converted = True
        return got
    got.houses = hcontrol.loads(g, reader)
    return got


@dataclass
class SaveRoomsMade:
    """What save_rooms_from_houses() did, in numbers."""

    rooms: int = 0  # made Save Rooms
    missing: int = 0  # records of rooms there aren't

    def __bool__(self) -> bool:
        return bool(self.rooms or self.missing)

    def text(self) -> str:
        return f"{self.rooms} house rooms made Save Rooms, {self.missing} records of rooms there aren't"


def save_rooms_from_houses(documents: dict[WorldKind, list[BaseModel]], data_dir: Path) -> SaveRoomsMade:
    """Each room an old house record names (data_dir/etc/hcontrol, if there is one) flagged SAVE, as the world is
    imported."""
    from dbat.storage.world_json import ZoneFile

    made = SaveRoomsMade()
    path = data_dir / HCONTROL_FILE
    if not path.is_file():
        return made
    numbers = set(hcontrol.record_rooms(files.read(str(path))))
    name = "save"  # (RoomFlag.SAVE, by its name in the files)
    for zone in cast("list[ZoneFile]", documents.get("zones", [])):
        for room in zone.rooms:
            if room.number in numbers:
                numbers.discard(room.number)
                if name not in room.flags:
                    room.flags = [*room.flags, name]
                made.rooms += 1
    made.missing = len(numbers)
    return made
