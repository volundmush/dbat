"""Triggers on tiles: an override's triggers, saved in its Area's or prototype's file and in the database; a tile in
play running them (its script, its UID, its waits), staff attaching and detaching them, and an edit changing them."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

from dbat.consts import PASSES_PER_SEC, TRIG_NEW, AdminLevel, Direction, ScriptType, Sector
from dbat.database.engine import DATABASE_FILE, make_engine, open_database
from dbat.dg.interpreter import run
from dbat.dg.program import lex
from dbat.dg.triggers import TriggerPrototype
from dbat.dg.uids import OwnerKind, OwnerRef, Uid, UidKind
from dbat.entities import Character
from dbat.entities.areas import Area, Coordinates, Shape, Tile, TileOverride, copy_area, put_area, wake_tiles
from dbat.entities.location import GridKind, GridRef
from dbat.entities.resets import AttachTrigger, SetVariable
from dbat.harness import th
from dbat.net import admin_rules
from dbat.storage import world_json
from dbat.storage.structures import make_structure
from dbat.storage.world import save_area, save_prototype
from dbat.structs import GameWorld
from dbat.systems.structures import destroy_structure
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, trig_vnum, zone_vnum

C = Coordinates

AREA: dict[str, Any] = {
    "format": 1,
    "number": 2,
    "name": "The Test Plains",
    "zone": 4,
    "sector": "field",
    "overrides": [
        {"at": [0, 0, 0], "name": "A shrine", "triggers": [301, 300]},
        {"at": [1, 0, 0], "triggers": [310]},
    ],
}
HOUSE: dict[str, Any] = {
    "format": 1,
    "number": 1,
    "name": "A hut",
    "shapes": [{"reach": {"east": 1}, "sector": "inside", "name": "A hall"}],
    "overrides": [{"at": [1, 0, 0], "name": "A kitchen", "triggers": [300]}],
}


@pytest.fixture
def world() -> Iterator[GameWorld]:
    """The fixture booted from its database (triggers 300 to 399 in zone 3), with no Area or prototype yet."""
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def test_an_areas_file_keeps_its_tiles_triggers_in_order(world: GameWorld) -> None:
    area = world_json.area_loads(world, "2.json", json.dumps(AREA))
    assert area.overrides[C(0, 0, 0)].triggers == [trig_vnum(301), trig_vnum(300)]
    text = world_json.area_dumps(area)
    del world.areas[2]
    assert world_json.area_dumps(world_json.area_loads(world, "2.json", text)) == text
    assert json.loads(text)["overrides"][1]["triggers"] == [310]


def test_a_trigger_that_isnt_there_is_left_out_as_a_rooms_is(world: GameWorld) -> None:
    raw = json.loads(json.dumps(AREA))
    raw["overrides"][0]["triggers"] = [301, 9999, 300]
    area = world_json.area_loads(world, "2.json", json.dumps(raw))
    assert area.overrides[C(0, 0, 0)].triggers == [trig_vnum(301), trig_vnum(300)]


def test_the_database_keeps_an_areas_and_a_prototypes_tiles_triggers(world: GameWorld) -> None:
    world_json.area_loads(world, "2.json", json.dumps(AREA))
    world.next_area = 3
    assert save_area(world, world.areas[2])
    world_json.prototype_loads(world, GridKind.STRUCTURE, "1.json", json.dumps(HOUSE))
    world.prototypes(GridKind.STRUCTURE).next = 2
    assert save_prototype(world, world.prototypes(GridKind.STRUCTURE)[1])
    store = world.world_store
    area = cast("world_json.AreaFile", store.all("areas")[0])
    assert [(o.at, o.triggers) for o in area.overrides] == [((0, 0, 0), [301, 300]), ((1, 0, 0), [310])]
    house = cast("world_json.StructurePrototypeFile", store.all("structure_prototypes")[0])
    assert house.overrides[0].triggers == [300]
    # trigger 300 deleted: the tiles naming it don't any more, as a room's triggers don't
    triggers = [t for t in store.all("triggers") if cast("Any", t).number != 300]
    store.save_range("triggers", 300, 399, [t for t in triggers if 300 <= cast("Any", t).number <= 399])
    area = cast("world_json.AreaFile", store.all("areas")[0])
    assert [o.triggers for o in area.overrides] == [[301], [310]]
    house = cast("world_json.StructurePrototypeFile", store.all("structure_prototypes")[0])
    assert house.overrides[0].triggers == []


def test_the_panel_refuses_a_tiles_trigger_that_isnt_there(world: GameWorld) -> None:
    raw = json.loads(json.dumps(AREA))
    raw["overrides"][1]["triggers"] = [310, 9999]
    document = world_json.AreaFile.model_validate(raw)
    assert admin_rules.area_problems(world, document) == {"overrides.1.triggers.1: there is no trigger 9999"}
    assert admin_rules.area_problems(world, world_json.AreaFile.model_validate(AREA)) == set()


def _alembic(path: Path, how: str, revision: str) -> None:
    from alembic import command
    from alembic.config import Config

    from dbat.database import engine as database_engine

    engine = make_engine(str(path))
    with engine.connect() as connection:
        config = Config()
        config.set_main_option("script_location", str(database_engine._MIGRATIONS))  # pyright: ignore[reportPrivateUsage]
        config.attributes["connection"] = connection
        with connection.begin():
            getattr(command, how)(config, revision)
    engine.dispose()


def _tables(path: Path) -> set[str]:
    with sqlite3.connect(path) as db:
        return {n for (n,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}


def test_the_migration_adds_the_tiles_triggers_and_takes_them_away(tmp_path: Path) -> None:
    path = tmp_path / DATABASE_FILE
    open_database(str(path)).dispose()
    ours = {f"{kind}_override_triggers" for kind in ("area", "structure_prototype", "vehicle_prototype")}
    assert ours <= _tables(path)
    _alembic(path, "downgrade", "0018")
    assert not ours & _tables(path)
    _alembic(path, "upgrade", "head")
    assert ours <= _tables(path)


# ---- a tile in play running its triggers ----

_SCRIPTS = {
    396: "set here %self.place%\nglobal here",
    397: "set gift hello\nremote gift #A2:0:0:0",
    398: (
        "set place %self.place%\nglobal place\nset number %self.vnum%\nglobal number\nset uid %self%\nglobal uid\n"
        "set id %self.id%\nglobal id\nset look %self.name%, %self.sector%\nglobal look\nwait 1\nset waited yes\n"
        "global waited"
    ),
}


def _trigger(g: GameWorld, number: int) -> TriggerPrototype:
    proto = TriggerPrototype(vnum=trig_vnum(number), name=f"test {number}", attach_type=ScriptType.ROOM)
    proto.program = lex(_SCRIPTS[number], "")
    assert g.trigger_prototypes.insert(trig_vnum(number), proto) is not None
    return proto


@pytest.fixture
def played() -> Iterator[GameWorld]:
    """The fixture with Area 2 (zone 3): a field, its tile at 0:0:0 with trigger 398, made in play as at boot."""
    g = th.th_boot_at(1_800_000_000)
    for n in _SCRIPTS:
        _trigger(g, n)
    field = Shape(reach={d: 1 for d in Direction}, sector=Sector.FIELD, name="A grassy field")
    area = Area(g, number=2, name="Test", zone_number=zone_vnum(3), shapes=[field])
    area.overrides[C(0, 0, 0)] = TileOverride(triggers=[trig_vnum(398)])
    g.areas[2] = area
    wake_tiles(area)
    yield g
    th.th_shutdown(g)


def _tile(g: GameWorld, at: Coordinates | None = None) -> Tile:
    """Area 2's tile in play there (at 0:0:0 if not given)."""
    return nn(g.areas[2].tiles.get(at or C(0, 0, 0)))


def _global(tile: Tile, name: str) -> str | None:
    vd = nn(tile.script).global_vars.find(name)
    return vd.value if vd is not None else None


def test_a_tiles_uid_is_its_place() -> None:
    uid = nn(Uid.parse("#A2:59:399:-2"))
    assert (uid.kind, uid.grid, uid.at, str(uid)) == (UidKind.TILE, GridRef(GridKind.AREA, 2), C(59, 399, -2),
                                                      "#A2:59:399:-2")  # fmt: skip
    assert str(Uid.parse("#v7:0:1:0")) == "#V7:0:1:0"
    for not_one in ("#A2", "#S:1:0:0", "#A2:1:0", "#X2:0:0:0"):
        assert Uid.parse(not_one) is None, not_one


def test_a_tile_with_triggers_is_in_play_and_stays(played: GameWorld) -> None:
    tile = _tile(played)
    assert [t.vnum() for t in tile.scripts.triggers()] == [trig_vnum(398)] and tile.matters()
    played.sweep_tiles()
    assert _tile(played) is tile
    assert played.by_uid(Uid.of(tile)) is tile and played.find_script_place("#A2:0:0:0") is tile


def test_a_tiles_script_sees_its_place_and_waits(played: GameWorld) -> None:
    tile = _tile(played)
    trig = tile.scripts.triggers()[0]
    run(played, tile, trig, TRIG_NEW)
    assert (_global(tile, "place"), _global(tile, "number"), _global(tile, "uid"), _global(tile, "id")) == (
        "#A2:0:0:0", "-1", "#A2:0:0:0", "#A2:0:0:0")  # fmt: skip
    assert _global(tile, "look") == "A grassy field, Plain"  # (from the Shape under it)
    assert trig.wait_event is not None and _global(tile, "waited") is None
    played.sweep_tiles()  # (no one there: kept for its script)
    th.th_pulses(played, 2 * PASSES_PER_SEC)
    assert _global(tile, "waited") == "yes"


def test_a_waiting_script_finds_its_tile_again(played: GameWorld) -> None:
    tile = _tile(played)
    ref = OwnerRef.of(tile)
    assert (ref.kind, ref.resolve(played)) == (OwnerKind.place, tile)
    put_area(played, _without_tile(played))
    assert ref.resolve(played) is None


def _without_tile(g: GameWorld) -> Area:
    """Area 2 edited: no tile at 0:0:0 any more."""
    edited = copy_area(g.areas[2])
    edited.shapes = [Shape(centre=C(5, 5, 0), sector=Sector.FIELD)]
    edited.overrides = {}
    return edited


def test_a_room_script_gives_a_tile_a_variable(played: GameWorld) -> None:
    room = nn(played.room(room_vnum(300)))
    room.scripts.attach(nn(played.trigger_prototypes.find(trig_vnum(397))).spawn())
    run(played, room, room.scripts.triggers()[-1], TRIG_NEW)
    assert _global(_tile(played), "gift") == "hello"


def test_an_edit_gives_a_tile_its_new_triggers(played: GameWorld) -> None:
    old = _tile(played).scripts.triggers()[0]
    edited = copy_area(played.areas[2])
    edited.overrides[C(0, 0, 0)].triggers = [trig_vnum(396)]
    edited.overrides[C(1, 0, 0)] = TileOverride(triggers=[trig_vnum(396), trig_vnum(398)])
    put_area(played, edited)
    assert old.owner_gone and played.triggers.find(old.id) is None
    assert [t.vnum().value for t in _tile(played).scripts.triggers()] == [396]
    assert [t.vnum().value for t in _tile(played, C(1, 0, 0)).scripts.triggers()] == [396, 398]
    put_area(played, _without_tile(played))
    assert C(0, 0, 0) not in played.areas[2].tiles and C(1, 0, 0) not in played.areas[2].tiles


@pytest.fixture
def imm(played: GameWorld) -> Iterator[Character]:
    ch = th.th_player(played, "Builder", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(played.tile_at(2, C(1, 0, 0)))
    yield ch
    ch.leave()
    ch.extract()


def _typed(ch: Character, line: str) -> str:
    th.th_take_output(ch)
    th.th_type(ch, line)
    return th.th_output(ch)


def test_staff_attach_and_detach_a_tiles_triggers(imm: Character) -> None:
    g = imm.world
    assert _typed(imm, "attach wtr 396 .") == "Trigger 396 (test 396) attached to tile #A2:1:0:0.\r\n"
    tile = _tile(g, C(1, 0, 0))
    assert [t.vnum().value for t in tile.scripts.triggers()] == [396]
    assert "Trigger: test 396, VNum: [  396]" in _typed(imm, "stat room")
    assert "on tile 'A grassy field' #A2:1:0:0: idle" in _typed(imm, "tstat 396")
    assert _typed(imm, "detach room all") == "All triggers removed from tile.\r\n"
    assert tile.script is None
    imm.leave()
    imm.put_at(g.at(300))
    g.sweep_tiles()
    assert C(1, 0, 0) not in g.areas[2].tiles


def test_a_structures_tiles_run_their_prototypes_triggers(played: GameWorld) -> None:
    raw = json.loads(json.dumps(HOUSE))
    raw["overrides"][0]["triggers"] = [398]
    world_json.prototype_loads(played, GridKind.STRUCTURE, "1.json", json.dumps(raw))
    played.prototypes(GridKind.STRUCTURE).next = 2
    one, two = (nn(make_structure(played, GridKind.STRUCTURE, 1, played.at(300))) for _ in range(2))
    assert not isinstance(one, str) and not isinstance(two, str)
    kitchens = [nn(s.tiles.get(C(1, 0, 0))) for s in (one, two)]
    first, second = (k.scripts.triggers()[0] for k in kitchens)
    assert first is not second and first.vnum() == second.vnum() == trig_vnum(398)
    run(played, kitchens[0], first, TRIG_NEW)
    assert _global(kitchens[0], "place") == f"#S{one.number}:1:0:0" and nn(kitchens[1].script).global_vars.empty()
    destroy_structure(played, one)
    assert played.triggers.find(first.id) is None and played.triggers.find(second.id) is second


def test_a_reset_gives_a_tile_a_trigger_and_a_variable(played: GameWorld) -> None:
    played.areas[2].overrides[C(0, 0, 0)].resets = [AttachTrigger(trig_vnum(396)), SetVariable("mood", "calm")]
    nn(played.zone(zone_vnum(3))).reset()
    tile = _tile(played)
    assert [t.vnum().value for t in tile.scripts.triggers()] == [398, 396] and _global(tile, "mood") == "calm"
