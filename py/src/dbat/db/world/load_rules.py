"""The loaders' fix-ups to what the world's files say, as libs/dbat/src/db/world/load_rules.cpp: each a rule with a
name, called from its kind's reader as the record loads. (Rooms' so far; mobs' and objects' come with them, P2e.)"""

from __future__ import annotations

from dbat.consts import room_flag
from dbat.structs import extra_descr_data, room_data
from dbat.vnum import room_vnum

__all__ = ["extra_description_ends_a_line", "gravity_by_flags", "gravity_by_vnum"]


def gravity_by_flags(room: room_data) -> None:
    """Rooms flagged Vegeta or gravity x10 have 10 times gravity."""
    if room.room_flags.test(room_flag.vegeta) or room.room_flags.test(room_flag.gravityx10):
        room.gravity = 10


_GRAVITY_RANGES = (
    (19800, 19899, 1000),
    (64000, 64006, 100),
    (64007, 64016, 300),
    (64017, 64030, 500),
    (64031, 64048, 1000),
    (64049, 64070, 5000),
    (64071, 64096, 10000),
    (64097, 64097, 1000),
)


def gravity_by_vnum(room: room_data, vnum: room_vnum) -> None:
    """The gravity-training rooms have the gravity of their range of vnums, whatever their flags say."""
    for low, high, gravity in _GRAVITY_RANGES:
        if low <= vnum.value <= high:
            room.gravity = gravity


def extra_description_ends_a_line(descr: extra_descr_data) -> None:
    """An extra description ends in a line end, as the editors' formatting assumes (Welcor 09/03)."""
    if descr.description and not descr.description.endswith("\n"):
        descr.description += "\r\n"
