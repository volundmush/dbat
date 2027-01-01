"""dbat/migrate/rewrite.py (the migration's M9): what names a room the migration moves (makes a tile) or deletes, on
documents made by hand."""

from __future__ import annotations

from pydantic import BaseModel

from dbat.migrate.rewrite import rewrite, script_rooms
from dbat.storage.content_json import ObjectPrototypeFile, TriggerPrototypeFile
from dbat.storage.kept_json import KeptStructureDocument, SavedRoomDocument
from dbat.storage.world_json import StructurePrototypeFile, ZoneFile
from dbat.storage.world_store import WorldKind

TILE = "#V1:0:1:0"
MOVED = {45001: TILE}

SCRIPT = """\
wteleport %actor% 45001
mat 45001 say hi
mgoto #R45001
wzoneecho 45001 Hello.
wdoor 45001 north room 45001
odoor 300 north room 45001
mload mob 100 45001
oload obj 45001
if %findobj.45001(18988)% == 1 && %actor.room.vnum% == 45001
elseif 45001 != %self.room.vnum%
elseif %self.vnum% == 45001
end
wteleport %actor% 45002
wteleport %actor% %room%"""


def _trigger(attach: str = "room", script: str = SCRIPT) -> TriggerPrototypeFile:
    return TriggerPrototypeFile(number=7, name="pod", attach=attach, script=script)


def test_every_room_a_script_names() -> None:
    found = [(r.line, r.number, r.what, r.as_tile is not None) for r in script_rooms(SCRIPT, "room")]
    assert found == [
        (1, 45001, "wteleport's room", True),
        (2, 45001, "mat's room", True),
        (3, 45001, "mgoto's room", True),
        (4, 45001, "wzoneecho's room", True),
        (5, 45001, "wdoor's room", False),  # (a tile has no doors of a room's)
        (5, 45001, "wdoor's room to lead to", True),
        (6, 300, "odoor's room", False),
        (6, 45001, "odoor's room to lead to", True),
        (7, 45001, "mload's room", True),  # (oload's 45001 is an object's number)
        (9, 45001, "a find's room", True),
        (9, 45001, "a comparison of where actor is", True),
        (10, 45001, "a comparison of where self is", True),
        (11, 45001, "a comparison of the room's own number", True),
        (13, 45002, "wteleport's room", True),
    ]
    assert [r.what for r in script_rooms("if %self.vnum% == 45001", "mob")] == []  # (a mob's own number)


def test_a_script_naming_a_moved_room_names_its_tile() -> None:
    trigger = _trigger()
    done, changed = rewrite({"triggers": [trigger]}, MOVED, set())
    assert changed == {"triggers": [trigger]} and done
    assert trigger.script.split("\n") == [
        f"wteleport %actor% {TILE}",
        f"mat {TILE} say hi",
        f"mgoto {TILE}",
        f"wzoneecho {TILE} Hello.",
        f"wdoor 45001 north room {TILE}",
        f"odoor 300 north room {TILE}",
        f"mload mob 100 {TILE}",
        "oload obj 45001",
        f"if %findobj.{TILE}(18988)% == 1 && %actor.place% == {TILE}",
        f"elseif {TILE} != %self.place%",
        f"elseif %self.place% == {TILE}",
        "end",
        "wteleport %actor% 45002",
        "wteleport %actor% %room%",
    ]
    assert len(done.rewritten) == 11
    assert done.rewritten[0] == f"trigger 7 (pod), line 1: wteleport's room, room 45001, is {TILE}"
    assert done.left == [f"trigger 7 (pod), line 5: wdoor's room is room 45001, now {TILE}"]
    assert f"trigger 7 (pod), line 11: a comparison of the room's own number, room 45001, is {TILE}" in done.rewritten
    backwards = _trigger(script="if 45001 != %self.vnum%")
    rewrite({"triggers": [backwards]}, MOVED, set())
    assert backwards.script == f"if {TILE} != %self.place%"


def test_a_script_naming_a_deleted_room_blocks() -> None:
    trigger = _trigger(script="wait 1\nwteleport %actor% 45002")
    done, changed = rewrite({"triggers": [trigger]}, MOVED, {45002})
    assert not done and not changed
    assert done.blocked == ["trigger 7 (pod), line 2: wteleport's room is room 45002, which is deleted"]


def _zones() -> list[BaseModel]:
    return [
        ZoneFile.model_validate(
            {
                "format": 1,
                "number": 3,
                "name": "Three",
                "builders": "",
                "lifespan": 30,
                "reset_mode": 0,
                "orbit": 45001,
                "rooms": [
                    {
                        "number": 300,
                        "name": "Here",
                        "description": "",
                        "sector": "inside",
                        "exits": {"north": {"to": 45001}, "south": {"to": 301}},
                    },
                    {
                        "number": 45001,
                        "name": "Cabin",
                        "description": "",
                        "sector": "inside",
                        "exits": {"west": {"to": 300}},
                        "triggers": [7],
                    },
                ],
            }
        )
    ]


def test_places_naming_a_moved_room_name_its_tile() -> None:
    documents: dict[WorldKind, list[BaseModel]] = {"zones": _zones()}
    done, changed = rewrite(documents, MOVED, set())
    zone = changed["zones"][0]
    assert isinstance(zone, ZoneFile) and zone.orbit == TILE
    here, cabin = zone.rooms
    assert here.exits["north"] is not None and here.exits["north"].to == TILE
    assert cabin.exits["west"] is not None and cabin.exits["west"].to == 300  # (its tile has its exits)
    assert done.rewritten == [
        f"zone 3's orbit, room 45001, is {TILE}",
        f"room 300's exit north (to), room 45001, is {TILE}",
    ]
    assert done.left == [] and done.triggers_moved == 1  # (its tile has them)


def test_what_holds_a_rooms_number_only_is_left_or_blocks() -> None:
    portal = ObjectPrototypeFile.model_validate({
        "number": 9, "keywords": "portal", "short_description": "a portal", "long_description": "A portal.",
        "type": "portal", "values": {"destination": 45001},
    })  # fmt: skip
    record = {"object": 9, "keywords": "portal", "short_description": "a portal", "long_description": "A portal.",
              "type": "portal", "size": "medium", "values": {"destination": 45001}}  # fmt: skip
    kept = SavedRoomDocument.model_validate({"room": 386, "objects": [record]})
    done, _ = rewrite({"objects": [portal], "saved_rooms": [kept]}, MOVED, set())
    assert done and done.left == [
        f"object 9's destination is room 45001, now {TILE}: a value holds a room's number only",
        f"Save Room 386: object 9's destination is room 45001, now {TILE}: a value holds a room's number only",
    ]
    done, _ = rewrite({"objects": [portal]}, {}, {45001})
    assert done.blocked == ["object 9's destination is room 45001, which is deleted"]


def test_a_structure_standing_in_a_deleted_room_blocks() -> None:
    standing = KeptStructureDocument(number=2, prototype=1, standing=45002)
    done, _ = rewrite({"structures": [standing]}, {}, {45002})
    assert done.blocked == ["structure 2's standing leads to room 45002, which is deleted"]
    done, changed = rewrite({"structures": [standing]}, {45002: TILE}, set())
    assert standing.standing == TILE and changed == {"structures": [standing]}


def test_what_the_pods_and_houses_left_behind_is_left() -> None:
    """A room done with (a deleted house's) keeps its exits; a prototype's exit can't lead to one tile of them all; the
    old ship objects, taken out of play, aren't looked at."""
    zones = _zones()
    zone = zones[0]
    assert isinstance(zone, ZoneFile)
    zone.rooms[0].number = 18800
    prototype = StructurePrototypeFile.model_validate({
        "format": 1, "number": 1, "name": "A house", "shapes": [], "destination": [0, 0, 0],
        "overrides": [{"at": [0, 0, 0], "exits": {"down": {"to": 45001}}}],
    })  # fmt: skip
    ship = ObjectPrototypeFile.model_validate({
        "number": 46001, "keywords": "pod", "short_description": "a pod", "long_description": "A pod.",
        "type": "vehicle", "values": {"interior": 45001},
    })  # fmt: skip
    documents: dict[WorldKind, list[BaseModel]] = {
        "zones": zones, "structure_prototypes": [prototype], "objects": [ship],
    }  # fmt: skip
    done, changed = rewrite(documents, MOVED, set(), done_with={18800}, gone={46001})
    assert "structure_prototypes" not in changed and prototype.overrides[0].exits["down"] is not None
    assert prototype.overrides[0].exits["down"].to == 45001
    assert done.rewritten == [f"zone 3's orbit, room 45001, is {TILE}"]
    assert done.left[0] == (
        f"structure prototype 1, tile 0:0:0's exit down (to) is room 45001, now {TILE}: a prototype's can't lead to "
        "one tile"
    )


def test_the_cplusplus_uids_become_todays() -> None:
    """} and a bare number (by its range), or }C305 as the port once wrote it, in a script or a saved variable."""
    from dbat.consts import OBJ_ID_BASE, ROOM_ID_BASE
    from dbat.storage.character_json import variables_document

    script = f"if %actor% == }}305 || %actor% == }}C306\nmecho }}{OBJ_ID_BASE + 5} }}{ROOM_ID_BASE + 300} }}R301\nend"
    trigger = _trigger(script=script)
    variables = variables_document("ann", [("friend", "}C42", 0), ("plain", "no uid here", 0)])
    done, changed = rewrite({"triggers": [trigger], "variables": [variables]}, {}, set())
    assert done and changed == {"triggers": [trigger], "variables": [variables]}
    assert trigger.script == f"if %actor% == #C305 || %actor% == #C306\nmecho #O{OBJ_ID_BASE + 5} #R300 #R301\nend"
    assert [v.value for v in variables.variables] == ["#C42", "no uid here"]
    assert done.rewritten[0] == "trigger 7 (pod), line 1: }305 is #C305"
    assert done.rewritten[-1] == "ann's variable friend: }C42 is #C42"
    assert len(done.rewritten) == 6


def test_an_exits_number_as_a_commands_room_becomes_its_place() -> None:
    """The ships' ogoto %self.room.east(vnum)%: a tile has no number; the exit's place is the same room from a room."""
    script = (
        "if (%self.room.east(vnum)% == 224)\n  ogoto %self.room.east(vnum)%\nend\n"
        "mteleport %actor% %here.NORTH(vnum)%\n"
        "wdoor %self.west(vnum)% east room %self.west(vnum)%\neval there %self.room.up(vnum)%"
    )
    trigger = _trigger(script=script)
    done, changed = rewrite({"triggers": [trigger]}, {}, set())
    assert done and changed == {"triggers": [trigger]}
    assert trigger.script == (
        "if (%self.room.east(vnum)% == 224)\n  ogoto %self.room.east(room)%\nend\n"
        "mteleport %actor% %here.NORTH(room)%\n"
        "wdoor %self.west(vnum)% east room %self.west(room)%\neval there %self.room.up(vnum)%"
    )
    assert done.rewritten == [
        "trigger 7 (pod), line 2: ogoto's room, %self.room.east(room)%",
        "trigger 7 (pod), line 4: mteleport's room, %here.NORTH(room)%",
        "trigger 7 (pod), line 5: wdoor's room to lead to, %self.west(room)%",
    ]
    again, _ = rewrite({"triggers": [trigger]}, {}, set())
    assert again.rewritten == []


def test_the_owners_own_commands_name_rooms() -> None:
    """%teleport%, %at%, %door%, %load% and %zoneecho% are the m, o or w command of whoever runs them."""
    script = (
        "%teleport% all 45001\n%at% 45001 %echo% hi\n%door% 300 north room 45001\n%load% mob 100 45001\n"
        "%zoneecho% 45001 Hello.\n%load% obj 45001\n%goto% 45001"
    )
    found = [(r.line, r.what) for r in script_rooms(script, "object")]
    assert found == [
        (1, "%teleport%'s room"),
        (2, "%at%'s room"),
        (3, "%door%'s room"),
        (3, "%door%'s room to lead to"),
        (4, "%load%'s room"),
        (5, "%zoneecho%'s room"),
    ]  # (%load% obj's is an object's number; there is no %goto%)
    trigger = _trigger("object", script)
    rewrite({"triggers": [trigger]}, MOVED, set())
    assert trigger.script.split("\n")[:2] == [f"%teleport% all {TILE}", f"%at% {TILE} %echo% hi"]


ROUTE = """\
set route1s1 45001
set route1s2 45002
set count 45001
set shared 45001
global shared
eval odd 45001
ogoto %route1s1%
ogoto %route1s2%
%teleport% %actor% %route1s2%
wait 1
ogoto %shared%
ogoto %odd%
%echo% %odd% is my room."""


def test_a_variable_set_to_a_room_used_only_as_a_place_is_set_to_its_tile() -> None:
    moved = {45001: TILE, 45002: "#V1:0:2:0"}
    trigger = _trigger("object", ROUTE)
    done, _ = rewrite({"triggers": [trigger]}, moved, set())
    assert trigger.script.split("\n")[:6] == [
        f"set route1s1 {TILE}",
        "set route1s2 #V1:0:2:0",
        "set count 45001",  # (never used: a number, or a room nothing reads; listed)
        "set shared 45001",  # (global: another trigger may use it as anything)
        "global shared",
        "eval odd 45001",  # (used as more than a place)
    ]
    assert done.left == [
        f"trigger 7 (pod), line 3: the variable count, never used, is room 45001, now {TILE}",
        f"trigger 7 (pod), line 4: the variable shared's room (used as more than a place) is room 45001, now {TILE}",
        f"trigger 7 (pod), line 6: the variable odd's room (used as more than a place) is room 45001, now {TILE}",
    ]
    assert f"trigger 7 (pod), line 1: the variable route1s1's room, room 45001, is {TILE}" in done.rewritten


SPACE_TEST = """\
if (%self.room.vnum% >= 20000)
elseif %actor.room.vnum% < 20000 && 20000 <= %self.room.vnum%
elseif %self.room.vnum% > 20000
elseif %self.vnum% >= 20000
end"""


def test_the_old_test_of_being_in_space_is_the_flags() -> None:
    """Only when the rooms moved are space's; any other comparison by order is listed, and a deleted room's doesn't
    block."""
    trigger = _trigger("object", SPACE_TEST)
    done, _ = rewrite({"triggers": [trigger]}, {20000: TILE}, set(), space_from=20000)
    assert trigger.script.split("\n") == [
        "if (%self.room.roomflag(SPACE)%)",
        "elseif !%actor.room.roomflag(SPACE)% && %self.room.roomflag(SPACE)%",
        "elseif %self.room.vnum% > 20000",
        "elseif %self.vnum% >= 20000",  # (an object's own number)
        "end",
    ]
    assert done.left == [f"trigger 7 (pod), line 3: a comparison by order of where self is is room 20000, now {TILE}"]
    assert done.rewritten[0] == (
        "trigger 7 (pod), line 1: the old test of being in space, by room 20000, is %self.room.roomflag(SPACE)%"
    )
    untouched = _trigger("object", SPACE_TEST)
    done, _ = rewrite({"triggers": [untouched]}, {}, {20000})  # (not space's rooms)
    assert done and untouched.script == SPACE_TEST and len(done.left) == 4
    room = _trigger("room", "if %self.vnum% >= 20000")
    rewrite({"triggers": [room]}, {20000: TILE}, set(), space_from=20000)
    assert room.script == "if %self.roomflag(SPACE)%"
