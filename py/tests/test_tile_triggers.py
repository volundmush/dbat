"""Triggers on tiles: an override's triggers, saved in its Area's or prototype's file and in the database; a tile in
play running them (its script, its UID, its waits), staff attaching and detaching them, an edit changing them, and the
world triggers' events firing on a tile, and the world commands it runs; areaedit and the panel editing them, and the
panel refusing to delete what a tile uses."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

from dbat.consts import PASSES_PER_SEC, TRIG_NEW, AdminLevel, Direction, ScriptType, Sector, WldTrig, cmd_door
from dbat.database.engine import DATABASE_FILE, make_engine, open_database
from dbat.dg import events
from dbat.dg.interpreter import run
from dbat.dg.language import check_hour_triggers, check_random_triggers
from dbat.dg.program import lex
from dbat.dg.triggers import TriggerPrototype
from dbat.dg.uids import OwnerKind, OwnerRef, Uid, UidKind
from dbat.entities import Character
from dbat.entities.areas import Area, Coordinates, Shape, Tile, TileOverride, copy_area, put_area, wake_tiles
from dbat.entities.location import GridKind, GridRef
from dbat.entities.resets import AttachTrigger, LoadMob, LoadObject, SetVariable
from dbat.entities.structures import Structure
from dbat.harness import th
from dbat.net import admin_kinds, admin_rules, admin_schema
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import kinds
from dbat.storage import world_json
from dbat.storage.content_json import mob_document
from dbat.storage.history import Thing
from dbat.storage.structures import make_structure
from dbat.storage.world import save_area, save_prototype
from dbat.structs import GameWorld
from dbat.systems.structures import destroy_structure
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, obj_vnum, room_vnum, trig_vnum, zone_vnum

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
    assert _typed(imm, "attach room 396 #A2:-1:0:0") == "Trigger 396 (test 396) attached to tile #A2:-1:0:0.\r\n"
    assert [t.vnum().value for t in _tile(g, C(-1, 0, 0)).scripts.triggers()] == [396]  # (from anywhere)
    assert _typed(imm, "attach room 396 #A2:9:0:0").startswith("No room exists with that number.\r\n")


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


# ---- the world triggers' events on a tile ----

_FIRED = "set fired %actor.name%\nglobal fired"
_YES = "set fired yes\nglobal fired"


def _on_tile(g: GameWorld, types: WldTrig | tuple[WldTrig, ...], script: str, *, narg: int = 100, arglist: str = "",
             at: Coordinates | None = None) -> Tile:  # fmt: skip
    """Area 2's tile there (0:0:0 if not given), its triggers swapped for one test trigger 391 of those types."""
    bits = 0
    for t in types if isinstance(types, tuple) else (types,):
        bits |= t.word(0)
    proto = TriggerPrototype(vnum=trig_vnum(391), name="test 391", attach_type=ScriptType.ROOM, trigger_type=bits,
                             narg=narg, arglist=arglist)  # fmt: skip
    proto.program = lex(script, "")
    g.trigger_prototypes.insert(trig_vnum(391), proto)
    tile = nn(g.tile_at(2, at or C(0, 0, 0)).place)
    assert isinstance(tile, Tile)
    tile.scripts.extract()
    tile.scripts.attach(proto.spawn())
    return tile


@pytest.fixture
def mortal(played: GameWorld) -> Iterator[Character]:
    """A player standing on Area 2's tile at 1:0:0, east of the one with triggers."""
    ch = th.th_player(played, "Walker", AdminLevel.MORTAL)
    ch.leave()
    ch.put_at(played.tile_at(2, C(1, 0, 0)))
    th.th_take_output(ch)
    yield ch
    ch.leave()
    ch.extract()


def test_coming_onto_a_tile_and_leaving_it_fire_its_triggers(mortal: Character) -> None:
    g = mortal.world
    tile = _on_tile(g, WldTrig.ENTER, _FIRED + "\nset way %direction%\nglobal way")
    th.th_type(mortal, "west")
    assert mortal.location == g.tile_at(2, C(0, 0, 0)) and _global(tile, "fired") == "Walker"
    assert _global(tile, "way") == "east"  # (the way they came from)
    tile = _on_tile(g, WldTrig.LEAVE, "return 0")
    th.th_type(mortal, "east")
    assert mortal.location == g.tile_at(2, C(0, 0, 0))  # (stopped)
    _on_tile(g, WldTrig.ENTER, "return 0", at=C(1, 0, 0))
    _on_tile(g, WldTrig.LEAVE, _FIRED)
    th.th_type(mortal, "east")
    assert mortal.location == g.tile_at(2, C(0, 0, 0))  # (sent back by the tile they came to)


def test_a_command_said_or_dropped_on_a_tile_fires_its_triggers(mortal: Character) -> None:
    g = mortal.world
    mortal.leave()
    mortal.put_at(g.tile_at(2, C(0, 0, 0)))
    tile = _on_tile(g, WldTrig.COMMAND, _FIRED + "\nset said %arg%\nglobal said", arglist="pray")
    th.th_take_output(mortal)
    th.th_type(mortal, "pray for rain")
    assert (_global(tile, "fired"), _global(tile, "said")) == ("Walker", "for rain")
    tile = _on_tile(g, WldTrig.SPEECH, "set heard %speech%\nglobal heard", arglist="*")
    th.th_type(mortal, "say hello there")
    assert _global(tile, "heard") == "hello there"
    tile = _on_tile(g, WldTrig.DROP, "set dropped %object.vnum%\nglobal dropped\nreturn 0")
    thing = nn(g.read_object(obj_vnum(nn(next(iter(g.object_prototypes.vnums())).value))))
    mortal.inventory.add(thing)
    th.th_type(mortal, f"drop {thing.name.split()[0]}")
    assert _global(tile, "dropped") == str(nn(thing.item_number).value) and thing.carried_by is mortal  # (stopped)


def test_a_spell_or_a_door_on_a_tile_fires_its_triggers(mortal: Character) -> None:
    g = mortal.world
    tile = _on_tile(g, WldTrig.CAST, _FIRED + "\nreturn 0", at=C(1, 0, 0))
    assert not events.cast(mortal, mortal, None, 1)
    assert _global(tile, "fired") == "Walker"
    tile = _on_tile(g, WldTrig.DOOR, "set what %cmd% %direction%\nglobal what\nreturn 0", at=C(1, 0, 0))
    assert not events.door(mortal, 0, Direction.NORTH)
    assert _global(tile, "what") == f"{cmd_door[0]} north"


def test_a_tiles_random_triggers_fire_while_its_zone_has_a_player(played: GameWorld) -> None:
    tile = _on_tile(played, WldTrig.RANDOM, _YES)
    check_random_triggers(played)
    assert _global(tile, "fired") is None  # (no one in zone 3)
    tile = _on_tile(played, (WldTrig.RANDOM, WldTrig.GLOBAL), _YES)
    check_random_triggers(played)
    assert _global(tile, "fired") == "yes"


def test_a_tiles_random_triggers_fire_with_a_player_in_its_zone(mortal: Character) -> None:
    tile = _on_tile(mortal.world, WldTrig.RANDOM, _YES)
    check_random_triggers(mortal.world)
    assert _global(tile, "fired") == "yes"


def test_a_tiles_time_triggers_fire_at_their_hour(mortal: Character) -> None:
    g = mortal.world
    tile = _on_tile(g, WldTrig.TIME, "set hour %time%\nglobal hour", narg=(g.time_info.hours + 1) % 24)
    check_hour_triggers(g)
    assert _global(tile, "hour") is None
    g.time_info.hours = (g.time_info.hours + 1) % 24
    check_hour_triggers(g)
    assert _global(tile, "hour") == str(g.time_info.hours)


def test_a_zone_reset_fires_its_tiles_reset_triggers_after_their_resets(played: GameWorld) -> None:
    tile = _on_tile(played, WldTrig.RESET, "set mood %self.mood%\nglobal mood")
    played.areas[2].overrides[C(0, 0, 0)].resets = [SetVariable("mood", "calm")]
    nn(played.zone(zone_vnum(3))).reset()
    assert _global(tile, "mood") == "calm"  # (set by the reset just before)


def test_a_structures_reset_triggers_fire_once_as_it_is_made(played: GameWorld) -> None:
    proto = TriggerPrototype(vnum=trig_vnum(391), name="test 391", attach_type=ScriptType.ROOM,
                             trigger_type=WldTrig.RESET.word(0), narg=100)  # fmt: skip
    proto.program = lex("set made %self.place%\nglobal made\neval times %times% + 1\nglobal times", "")
    played.trigger_prototypes.insert(trig_vnum(391), proto)
    raw = json.loads(json.dumps(HOUSE))
    raw["overrides"][0]["triggers"] = [391]
    world_json.prototype_loads(played, GridKind.STRUCTURE, "1.json", json.dumps(raw))
    played.prototypes(GridKind.STRUCTURE).next = 2
    house = make_structure(played, GridKind.STRUCTURE, 1, played.at(300))
    assert house is not None and not isinstance(house, str)
    kitchen = nn(house.tiles.get(C(1, 0, 0)))
    assert (_global(kitchen, "made"), _global(kitchen, "times")) == (f"#S{house.number}:1:0:0", "1")
    assert nn(house.zone).number == zone_vnum(3)
    nn(played.zone(zone_vnum(3))).reset()
    assert _global(kitchen, "times") == "1"  # (the reset of the zone it stands in isn't its)


# ---- the world commands run by a tile ----


def _runs(g: GameWorld, script: str, at: Coordinates | None = None, grid: Area | Structure | None = None) -> Tile:
    """The script run once by the tile there (Area 2's at 0:0:0 if not given), as trigger 391."""
    proto = TriggerPrototype(vnum=trig_vnum(391), name="test 391", attach_type=ScriptType.ROOM,
                             trigger_type=WldTrig.RANDOM.word(0), narg=100)  # fmt: skip
    proto.program = lex(script, "")
    g.trigger_prototypes.insert(trig_vnum(391), proto)
    tile = nn((grid or g.areas[2]).tile(at or C(0, 0, 0)))
    tile.scripts.attach(proto.spawn())
    run(g, tile, tile.scripts.triggers()[-1], TRIG_NEW)
    return tile


def test_a_tile_speaks_to_whoever_is_there_and_around(mortal: Character) -> None:
    g = mortal.world
    _runs(g, "wasound A bell rings nearby.")
    assert th.th_output(mortal) == "A bell rings nearby.\r\n"  # (from the tile next door)
    th.th_take_output(mortal)
    _runs(g, "wecho The grass sways.\nwsend walker Psst.\nwzoneecho #A2:0:0:0 Thunder.", at=C(1, 0, 0))
    heard = th.th_output(mortal)
    assert "The grass sways." in heard and "Psst." in heard and "Thunder." in heard
    th.th_take_output(mortal)
    _runs(g, "wat #A2:1:0:0 wecho Over here.")
    assert th.th_output(mortal) == "Over here.\r\n"


def test_a_tile_loads_purges_forces_hurts_and_sends_away(mortal: Character) -> None:
    g = mortal.world
    vnum = nn(next(iter(g.object_prototypes.vnums())).value)
    tile = _runs(g, f"wload obj {vnum}", at=C(1, 0, 0))
    assert [nn(o.item_number).value for o in tile.inventory] == [vnum]
    _runs(g, "wpurge", at=C(1, 0, 0))
    assert not tile.contents
    health = mortal.health
    _runs(g, "wdamage walker 1\nwforce walker say ouch", at=C(1, 0, 0))
    assert mortal.health < health and "ouch" in th.th_output(mortal)
    _runs(g, "wteleport walker 300", at=C(1, 0, 0))
    assert mortal.location == g.at(300)


def test_a_tiles_door_changes_for_its_own_grid_alone(played: GameWorld) -> None:
    world_json.prototype_loads(played, GridKind.STRUCTURE, "1.json", json.dumps(HOUSE))
    played.prototypes(GridKind.STRUCTURE).next = 2
    one, two = (nn(make_structure(played, GridKind.STRUCTURE, 1, played.at(300))) for _ in range(2))
    assert not isinstance(one, str) and not isinstance(two, str)
    west, east = Direction.WEST.value, Direction.EAST.value
    _runs(played, f"wdoor #S{one.number}:1:0:0 {west} name gate\nwdoor #S{one.number}:0:0:0 {east} purge",
          at=C(1, 0, 0), grid=one)  # fmt: skip
    played.sweep_tiles()  # (the hall's change kept by the Structure, not its tile)
    assert nn(nn(one.tile(C(1, 0, 0))).exit(Direction.WEST)).keyword == "gate"
    assert nn(one.tile(C(0, 0, 0))).exit(Direction.EAST) is None
    assert nn(nn(two.tile(C(1, 0, 0))).exit(Direction.WEST)).keyword == ""
    assert nn(two.tile(C(0, 0, 0))).exit(Direction.EAST) is not None


def test_a_tiles_light_and_lava_change_any_place(played: GameWorld) -> None:
    from dbat.consts import RoomFlag
    from dbat.entities.flags import has_flag

    other = nn(played.areas[2].tile(C(1, 0, 0)))
    other.geffect = 1
    _runs(played, "weffect light #A2:1:0:0\nweffect lava #A2:1:0:0\nweffect gravity 50")
    assert has_flag(other, RoomFlag.INDOORS) and other.geffect == 5 and _tile(played).gravity == 50


def test_whoever_and_whatever_is_on_a_tile_is_in_its_place(mortal: Character) -> None:
    g = mortal.world
    vnum = nn(next(iter(g.object_prototypes.vnums())).value)
    tile = _runs(g, f"wload obj {vnum}\nmakeuid here room x\nglobal here\nset where %findobj.#A2:1:0:0({vnum})%\n"
                    "global where", at=C(1, 0, 0))  # fmt: skip
    assert (_global(tile, "here"), _global(tile, "where")) == ("#A2:1:0:0", "1")
    proto = TriggerPrototype(vnum=trig_vnum(392), name="test 392", attach_type=ScriptType.OBJECT)
    proto.program = lex("set held %self.room% %self.is_inroom%\nglobal held", "")
    thing = nn(next(iter(tile.inventory)))
    thing.scripts.attach(proto.spawn())
    run(g, thing, thing.scripts.triggers()[-1], TRIG_NEW)
    vd = nn(thing.script).global_vars.find("held")
    assert vd is not None and vd.value == "#A2:1:0:0 #A2:1:0:0"
    tile = _on_tile(g, WldTrig.COMMAND, "set hers %actor.room%\nglobal hers", arglist="pray", at=C(1, 0, 0))
    th.th_type(mortal, "pray")
    assert _global(tile, "hers") == "#A2:1:0:0"


def test_a_thing_on_a_tile_goes_through_an_exit_by_its_place(played: GameWorld) -> None:
    """ogoto %self.room.east(room)%, as the migration writes the ships' ogoto %self.room.east(vnum)% (a tile has no
    number: -1, no room)."""
    g = played
    thing = nn(g.read_object(obj_vnum(nn(next(iter(g.object_prototypes.vnums())).value))))
    thing.put_at(g.tile_at(2, C(0, 0, 0)))
    proto = TriggerPrototype(vnum=trig_vnum(393), name="test 393", attach_type=ScriptType.OBJECT)
    proto.program = lex("set then %self.room.east(vnum)%\nglobal then\nogoto %self.room.east(room)%", "")
    thing.scripts.attach(proto.spawn())
    run(g, thing, thing.scripts.triggers()[-1], TRIG_NEW)
    vd = nn(thing.script).global_vars.find("then")
    assert vd is not None and vd.value == "-1"
    assert thing.location.place is _tile(g, C(1, 0, 0))


def _builder(g: GameWorld) -> Character:
    ch = th.th_player(g, "Mason", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(g.at(300))
    return ch


def test_areaedit_gives_an_override_its_triggers(played: GameWorld) -> None:
    ch = _builder(played)
    _typed(ch, "areaedit 2")
    for line in ("o", "n", "1:0:0", "8", "n", "396", "n", "1, 398", "x"):
        th.th_type(ch, line)
    assert "Triggers    : 2" in th.th_output(ch)
    assert C(1, 0, 0) not in played.areas[2].overrides  # (until it is saved)
    for line in ("q", "q", "q", "y"):
        th.th_type(ch, line)
    assert played.areas[2].overrides[C(1, 0, 0)].triggers == [trig_vnum(398), trig_vnum(396)]
    assert [t.vnum().value for t in _tile(played, C(1, 0, 0)).scripts.triggers()] == [398, 396]
    for line in ("areaedit 2", "o", "n", "1:0:0", "8", "d", "1", "d", "1", "x", "q", "q", "q", "y"):
        th.th_type(ch, line)
    assert played.areas[2].overrides[C(1, 0, 0)].triggers == []
    played.sweep_tiles()
    assert C(1, 0, 0) not in played.areas[2].tiles


def test_the_panels_override_form_has_the_triggers(world: GameWorld) -> None:
    for kind in ("areas", "structure_prototypes", "vehicle_prototypes"):
        triggers = admin_schema.schema(world, kind)["definitions"]["OverrideFile"]["properties"]["triggers"]
        assert triggers["title"] == "Triggers" and triggers["items"] == {"type": "integer"}, kind


def test_the_panel_wont_delete_what_a_tile_uses(world: GameWorld) -> None:
    boss = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
    world_json.area_loads(world, "2.json", json.dumps(AREA))
    world_json.prototype_loads(world, GridKind.STRUCTURE, "1.json", json.dumps(HOUSE))
    mob = mob_document(nn(world.mob_proto(mob_vnum(300)))).model_copy(
        update={"number": 340, "triggers": [], "armor": 10}
    )
    admin_kinds.create(world, boss, kinds()["mob"], mob)
    area = world.areas[2]
    area.overrides[C(2, 0, 0)] = TileOverride(resets=[LoadMob(mob_vnum(340)), LoadObject(obj_vnum(1))])
    area.overrides[C(3, 0, 0)] = TileOverride(resets=[AttachTrigger(trig_vnum(310))])

    def refused(kind: Thing, number: int) -> str:
        with pytest.raises(Refused) as e:
            admin_kinds.delete(world, boss, kinds()[kind], number, "*")
        assert e.value.code == "in_use", e.value.text
        return e.value.text

    assert "tile #A2:0:0:0" in refused("trigger", 301) and "tile 1:0:0 of #SP1" in refused("trigger", 300)
    assert "a reset on tile #A2:3:0:0" in refused("trigger", 310)
    assert "a reset on tile #A2:2:0:0" in refused("mob", 340)
    assert "a reset on tile #A2:2:0:0" in refused("object", 1)
