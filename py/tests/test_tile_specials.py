"""A tile's special procedure (systems/spec_assign.py place_special): its override names it (dump, auction), kept in
the files and the database, and edited in areaedit and the panel; a death trap's dump, where they are dumps; the mobs'
and objects' there, as in a room. (convert_area's: tests/test_convert_area.py)"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any, cast

import pytest

from dbat.consts import AdminLevel, PlaceSpecial
from dbat.entities import Character, Object
from dbat.entities.areas import Coordinates
from dbat.harness import th
from dbat.net import admin_schema
from dbat.storage import world_json
from dbat.storage.world import save_area
from dbat.structs import GameWorld
from dbat.systems.spec_assign import PLACE_SPECIALS, place_special
from dbat.systems.spec_procs import auction, dump
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum, room_vnum

C = Coordinates
FIELD: dict[str, Any] = {
    "format": 1,
    "number": 2,
    "name": "Field",
    "zone": 3,
    "shapes": [{"reach": {"north": 3, "east": 3, "south": 3, "west": 3}, "sector": "field", "name": "A field"}],
    "overrides": [
        {"at": [1, 0, 0], "name": "A rubbish heap", "special": "dump"},
        {"at": [-1, 0, 0], "name": "A pit", "flags": ["death"]},
    ],
}  # fmt: skip
DUMP, PIT = C(1, 0, 0), C(-1, 0, 0)


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    world_json.area_loads(g, "2.json", json.dumps(FIELD))
    yield g
    th.th_shutdown(g)


def _staff(g: GameWorld, at: Coordinates) -> Character:
    ch = th.th_player(g, "Sweeper", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(g.tile_at(2, at))
    return ch


def _thing(g: GameWorld, ch: Character) -> Object:
    obj = nn(g.read_object(obj_vnum(nn(next(iter(g.object_prototypes.vnums())).value))))
    ch.inventory.add(obj)
    return obj


def test_a_tile_named_a_dump_is_one(world: GameWorld) -> None:
    g = world
    ch = _staff(g, DUMP)
    assert place_special(ch.location) is dump and place_special(g.tile_at(2, C(0, 0, 0))) is None
    obj = _thing(g, ch)
    th.th_take_output(ch)
    th.th_type(ch, f"drop {obj.name.split()[0]}")
    assert "You are awarded for outstanding performance." in th.th_output(ch)
    assert not list(ch.location.contents)
    th.th_type(ch, "stat room")
    assert "SpecProc: Exists" in th.th_output(ch)
    ch.leave()
    ch.put_at(g.tile_at(2, C(0, 0, 0)))
    th.th_type(ch, "stat room")
    assert "SpecProc: None" in th.th_output(ch)


def test_a_death_trap_is_a_dump_where_they_are(world: GameWorld) -> None:
    g = world
    pit = g.tile_at(2, PIT)
    g.config_info.play.dts_are_dumps = False
    assert place_special(pit) is None
    g.config_info.play.dts_are_dumps = True
    assert place_special(pit) is dump
    assert place_special(g.tile_at(2, C(0, 0, 0))) is None
    assert place_special(g.at(300)) is nn(g.room(room_vnum(300))).func


def test_the_mobs_and_objects_there_have_theirs(world: GameWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    g = world
    ch = _staff(g, C(0, 0, 0))
    obj = _thing(g, ch)
    heard: list[str] = []

    def listening(who: Character, me: object, cmd: object, argument: str) -> bool:
        del who, cmd
        heard.append(argument.strip())
        return me is obj and argument.strip() == "hello"

    monkeypatch.setattr(nn(g.obj_proto(obj.item_number)), "func", listening)
    th.th_type(ch, f"drop {obj.name.split()[0]}")
    heard.clear()
    th.th_type(ch, "say hello")
    assert heard == ["hello"]


def test_the_files_the_database_and_the_panel_keep_it(world: GameWorld) -> None:
    g = world
    area = g.areas[2]
    assert area.overrides[DUMP].special is PlaceSpecial.DUMP and area.overrides[PIT].special is None
    text = world_json.area_dumps(area)
    assert '"special": "dump"' in text
    del g.areas[2]
    assert world_json.area_dumps(world_json.area_loads(g, "2.json", text)) == text
    g.next_area = 3
    assert save_area(g, g.areas[2])
    stored = cast("world_json.AreaFile", g.world_store.all("areas")[0])
    assert sorted(str(o.special) for o in stored.overrides) == ["None", "dump"]
    bad = json.dumps({**FIELD, "number": 9, "overrides": [{"at": [0, 0, 0], "special": "pet_shops"}]})
    with pytest.raises(Exception, match="there is no special procedure 'pet_shops'"):
        world_json.area_loads(g, "2.json", bad)
    for kind in ("areas", "structure_prototypes", "vehicle_prototypes"):
        special = admin_schema.schema(g, kind)["definitions"]["OverrideFile"]["properties"]["special"]
        assert special["title"] == "Special procedure", kind
    assert set(PLACE_SPECIALS) == set(PlaceSpecial) and PLACE_SPECIALS[PlaceSpecial.AUCTION] is auction


def test_areaedit_sets_it(world: GameWorld) -> None:
    g = world
    ch = _staff(g, C(0, 0, 0))
    for line in ("areaedit 2", "o", "n", "2:0:0", "s", "nonsense"):
        th.th_type(ch, line)
    assert "There is no such special procedure." in th.th_output(ch)
    for line in ("s", "auction", "q", "q", "q", "y"):
        th.th_type(ch, line)
    assert g.areas[2].overrides[C(2, 0, 0)].special is PlaceSpecial.AUCTION
    for line in ("areaedit 2", "o", "n", "2:0:0", "s", "", "q", "q", "q", "y"):
        th.th_type(ch, line)
    assert g.areas[2].overrides[C(2, 0, 0)].special is None
