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
