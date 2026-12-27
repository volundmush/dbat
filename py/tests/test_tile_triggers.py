"""Triggers on tiles: an override's triggers, saved in its Area's or prototype's file and in the database."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

from dbat.database.engine import DATABASE_FILE, make_engine, open_database
from dbat.entities.areas import Coordinates
from dbat.entities.location import GridKind
from dbat.harness import th
from dbat.net import admin_rules
from dbat.storage import world_json
from dbat.storage.world import save_area, save_prototype
from dbat.structs import GameWorld
from dbat.vnum import trig_vnum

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
