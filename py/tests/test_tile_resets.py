"""An Area's tiles (the migration's M5a): an exit to a tile of the Area it's in by coordinates alone, "#A:x:y:z", as a
prototype's are; and a tile's resets, which its zone's reset runs after its rooms', as a room's are. A tile has no
triggers or variables of its own yet, so a reset attaching one to the tile is refused (a mob's or object's isn't)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import pytest

from dbat.consts import AdminLevel, Direction, ExitFlag
from dbat.entities.areas import Coordinates
from dbat.entities.flags import has_flag
from dbat.harness import th
from dbat.load_error import LoadError
from dbat.net.admin_rules import area_problems
from dbat.storage import world_json
from dbat.storage.world import save_area
from dbat.storage.world_json import AreaFile
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, obj_vnum, zone_vnum

C = Coordinates
MOB, OBJ = 300, 70


def _area(**overrides: Any) -> dict[str, Any]:
    """Area 5 of zone 4: a 2 by 2 field, its tile 0:0 with a door north (to 0:1, by coordinates alone), a guard and a
    rock reset there, the door reset closed."""
    tile = {"at": [0, 0, 0],
            "exits": {"north": {"to": "#A:0:1:0", "door": True, "keyword": "gate"}},
            "resets": [{"do": "load_mob", "mob": MOB, "limit": 5, "room_limit": 1},
                       {"do": "load_object", "obj": OBJ, "limit": 99, "room_limit": 1},
                       {"do": "door", "way": "north", "state": "closed"}]} | overrides  # fmt: skip
    return {"format": 1, "number": 5, "name": "A field", "zone": 4, "sector": None,
            "shapes": [{"reach": {"east": 1, "north": 1}, "centre": [0, 0, 0], "sector": "field"}],
            "overrides": [tile]}  # fmt: skip


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def _loaded(g: GameWorld, **overrides: Any) -> Any:
    area = world_json.area_loads(g, "5.json", json.dumps(_area(**overrides)))
    assert save_area(g, area)
    return area


def test_an_exit_by_coordinates_alone(world: GameWorld) -> None:
    g = world
    area = _loaded(g)
    own = nn(area.overrides[C(0, 0, 0)].exits[Direction.NORTH])
    assert str(own.to_room) == "#A:0:1:0"  # (kept so: the Area may be copied or renumbered)
    gate = nn(nn(area.tile(C(0, 0, 0))).exit(Direction.NORTH))
    assert gate.to_room == g.tile_at(5, C(0, 1, 0)) and gate.keyword == "gate"
    assert gate is nn(area.tile(C(0, 0, 0))).exit(Direction.NORTH)  # (one door, kept)
    document = world_json.area_document(area)
    assert document.overrides[0].exits["north"].to == "#A:0:1:0"  # type: ignore[union-attr]
    assert nn(g.world_store.get("areas", 5)) == document  # (and the database keeps it so)

    copied = world_json.area_from_document(g, document.model_copy(update={"number": 6}))
    assert nn(copied.tile(C(0, 0, 0))).exit(Direction.NORTH).to_room == g.tile_at(6, C(0, 1, 0))  # type: ignore[union-attr]


def test_the_zone_resets_its_tiles(world: GameWorld) -> None:
    g = world
    area = _loaded(g)
    tile = nn(area.tile(C(0, 0, 0)))
    door = nn(tile.exit(Direction.NORTH))
    assert not has_flag(door, ExitFlag.CLOSED)
    nn(g.zone(zone_vnum(4))).reset()
    assert [c.mob_vnum() for c in tile.occupants] == [mob_vnum(MOB)]
    assert [o.item_number for o in tile.inventory] == [obj_vnum(OBJ)]
    assert has_flag(door, ExitFlag.CLOSED)
    guard = next(iter(tile.occupants))
    assert guard.hometown == tile.location
    nn(g.zone(zone_vnum(4))).reset()  # (each as many as may be there already)
    assert len(list(tile.occupants)) == 1 and len(list(tile.inventory)) == 1


def test_a_tile_has_no_triggers_of_its_own(world: GameWorld) -> None:
    g = world
    trigger = next(t for t, _ in g.trigger_prototypes.visit()).value
    with pytest.raises(LoadError, match="no triggers or variables of its own"):
        _loaded(g, resets=[{"do": "trigger", "trigger": trigger}])
    on_the_mob = [{"do": "load_mob", "mob": MOB, "limit": 5, "then": [{"do": "trigger", "trigger": trigger}]}]
    assert _loaded(g, resets=on_the_mob)  # (the mob's)


def test_a_deleted_mob_leaves_its_tiles(world: GameWorld) -> None:
    g = world
    area = _loaded(g)
    assert g.delete_mob_prototype(mob_vnum(MOB))
    assert [type(r).__name__ for r in area.overrides[C(0, 0, 0)].resets] == ["LoadObject", "SetDoor"]
    stored = AreaFile.model_validate(nn(g.world_store.get("areas", 5)).model_dump())
    assert [r.do for r in stored.overrides[0].resets] == ["load_object", "door"]


def test_the_panel_checks_them(world: GameWorld) -> None:
    g = world
    document = AreaFile.model_validate(_area(resets=[{"do": "load_mob", "mob": 99999, "limit": 1}]))
    assert area_problems(g, document) == {"overrides.0.resets.0: there is no mob 99999"}


def test_stat_room_lists_a_tiles_resets(world: GameWorld) -> None:
    g = world
    area = _loaded(g)
    boss = th.th_player(g, "Boss", AdminLevel.IMPLEMENTOR)
    boss.leave()
    boss.put_at(nn(area.tile(C(0, 0, 0))).location)
    th.th_take_output(boss)
    th.th_type(boss, "stat room")
    shown = th.th_output(boss)
    assert "Zone commands in this room:" in shown and "None!" not in shown
    assert f"[{MOB}], MaxMud : 5, MaxR : 1" in shown and "Set door north as closed." in shown
