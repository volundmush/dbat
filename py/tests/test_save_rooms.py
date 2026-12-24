"""Save Rooms (the migration's M6c, storage/save_rooms.py): a room flagged SAVE keeps what lies in it, in the database,
and has it back when the game boots again; a room without the flag keeps nothing, and one whose flag is taken away
keeps its record without loading it. The world's import makes each old house record's room a Save Room. The house
system's commands are gone, and `game saverooms` lists the Save Rooms."""

from __future__ import annotations

import re
from pathlib import Path

from dbat.consts import AdminLevel, RoomFlag
from dbat.entities import Character
from dbat.entities.flags import set_flag
from dbat.harness import th
from dbat.legacy import hcontrol
from dbat.legacy.hcontrol import House
from dbat.storage.save_rooms import save_rooms, save_rooms_from_houses
from dbat.storage.world import save_zone
from dbat.storage.world_json import RoomFile, ZoneFile
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, room_vnum

WHEN = 1_800_000_000
THING = obj_vnum(320)


def _count(g: GameWorld, room: int) -> int:
    return sum(o.item_number == THING for o in g.at(room).contents)


def _flagged(g: GameWorld, room: int, on: bool) -> None:
    """The room's SAVE flag set or cleared, and its zone saved (as redit does)."""
    r = nn(g.room(room_vnum(room)))
    set_flag(r, RoomFlag.SAVE, on)
    assert save_zone(g, nn(r.zone))


def test_a_save_rooms_objects_come_back_when_the_game_boots() -> None:
    g = th.th_boot_at(WHEN)
    try:
        _flagged(g, 300, True)
        before = (_count(g, 300), _count(g, 301))
        for room in (300, 301):
            nn(g.read_object(THING)).put_at(g.at(room))
        assert RoomFlag.HOUSE_CRASH in g.at(300).room_flags  # (what's in it changed: to be saved)
        assert RoomFlag.HOUSE_CRASH not in g.at(301).room_flags
        save_rooms(g)
        assert RoomFlag.HOUSE_CRASH not in g.at(300).room_flags
        assert g.world_store.get("saved_rooms", 300) is not None and g.world_store.get("saved_rooms", 301) is None
        th.th_stop(g)
        g = th.th_start_again(WHEN)
        assert (_count(g, 300), _count(g, 301)) == (before[0] + 1, before[1])
    finally:
        th.th_shutdown(g)


def test_a_room_no_longer_a_save_room_keeps_its_record_unloaded() -> None:
    g = th.th_boot_at(WHEN)
    try:
        _flagged(g, 300, True)
        before = _count(g, 300)
        nn(g.read_object(THING)).put_at(g.at(300))
        save_rooms(g)
        _flagged(g, 300, False)
        th.th_stop(g)
        g = th.th_start_again(WHEN)
        assert _count(g, 300) == before and g.world_store.get("saved_rooms", 300) is not None
        _flagged(g, 300, True)
        th.th_stop(g)
        g = th.th_start_again(WHEN)
        assert _count(g, 300) == before + 1  # (a Save Room again: what it kept back)
    finally:
        th.th_shutdown(g)


def test_the_import_makes_each_house_records_room_a_save_room(tmp_path: Path) -> None:
    g = GameWorld()
    (tmp_path / "etc").mkdir()
    records = [House(vnum=room_vnum(n)) for n in (5, 7, 99)]
    (tmp_path / "etc/hcontrol").write_text(hcontrol.dumps(g, records), encoding="utf-8")

    def room(n: int, *flags: str) -> RoomFile:
        return RoomFile(number=n, name="A room", description="", sector="inside", flags=list(flags))

    zone = ZoneFile(format=1, number=0, name="Z", builders="", lifespan=30, reset_mode=0,
                    rooms=[room(5, "house"), room(6), room(7, "save")])  # fmt: skip
    made = save_rooms_from_houses({"zones": [zone]}, tmp_path)
    assert (made.rooms, made.missing) == (2, 1)  # (99 isn't there)
    assert [r.flags for r in zone.rooms] == [["house", "save"], [], ["save"]]
    assert not save_rooms_from_houses({"zones": [zone]}, tmp_path / "nowhere")


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return re.sub(r"@.", "", th.th_output(ch))


def test_the_house_commands_are_gone_and_game_lists_the_save_rooms() -> None:
    g = th.th_boot_at(WHEN)
    try:
        ch = th.th_player(g, "Boss", AdminLevel.IMPLEMENTOR)
        unknown = _typed(ch, "xyzzyx")
        for line in ("hcontrol show", "hsedit 300", "house"):
            assert _typed(ch, line) == unknown
        set_flag(nn(g.room(room_vnum(300))), RoomFlag.SAVE, True)
        seen = _typed(ch, "game saverooms")
        assert seen.startswith("Save Rooms\r\n----------\r\n 1: [  300] ") and " 2: " not in seen
    finally:
        th.th_shutdown(g)
