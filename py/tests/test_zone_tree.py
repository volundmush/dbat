"""The tree of zones (the migration's M3a): a zone's parent and the zones in it, a zone of no numbers, what a zone holds
from its parents (its flags, by Zone.flagged(), its gravity, and the planet it is on), kept in the database with a
foreign key to the parent and one zone a planet; the admin panel's rules for the tree; and the migration that brought
it, which keeps what the database held."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import IntegrityError

from dbat.consts import ZoneFlag
from dbat.database import engine as database_engine
from dbat.database.engine import open_database
from dbat.database.tables import HEAD
from dbat.harness import th
from dbat.net import admin_rules
from dbat.storage import world_json
from dbat.storage.world import save_zone
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import zone_vnum

WHEN = 1_800_000_000


def _settings(number: int, **given: object) -> world_json.ZoneSettings:
    return world_json.ZoneSettings.model_validate(
        {"format": 1, "number": number, "name": f"Zone {number}", "builders": "Someone", "lifespan": 30,
         "reset_mode": 2} | given
    )  # fmt: skip


def _made(g: GameWorld, document: world_json.ZoneSettings) -> None:
    """The zone made from the document, and saved."""
    zone = g.zones.emplace(zone_vnum(document.number))
    world_json.fill_zone(zone, document)
    assert save_zone(g, zone)


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(WHEN)
    yield g
    th.th_shutdown(g)


def test_a_zone_holds_what_its_parents_hold(world: GameWorld) -> None:
    _made(world, _settings(97, planet="zeta", planet_name="@GZeta@n", gravity=10, flags=["closed"]))
    _made(world, _settings(98, parent=97))
    three = nn(world.zone(zone_vnum(3)))
    world_json.fill_zone(three, world_json.zone_document(three).model_copy(update={"parent": 98}))
    seven, eight = nn(world.zone(zone_vnum(97))), nn(world.zone(zone_vnum(98)))
    assert seven.numbers is None and not seven.holds_number(700)
    assert [z.number.value for z in three.ancestry()] == [3, 98, 97]
    assert [z.number.value for z in seven.children()] == [98] and eight.parent_zone() is seven
    assert three.planet_zone() is seven and seven.planet_zone() is seven
    assert three.inherited_gravity() == 10
    assert three.flagged(ZoneFlag.CLOSED) and not three.flagged(ZoneFlag.CLOSED, inherit=False)
    assert not three.flagged(ZoneFlag.QUEST)
    # a loop, which the panel refuses, ends the walk up
    seven.parent = zone_vnum(3)
    assert [z.number.value for z in three.ancestry()] == [3, 98, 97]


def test_the_tree_is_kept_in_the_database(world: GameWorld) -> None:
    store = world.world_store
    _made(world, _settings(97, planet="zeta", planet_name="@GZeta@n"))
    _made(world, _settings(98, parent=97, lowest=None, highest=None))
    kept = nn(store.get("zones", 98))
    assert isinstance(kept, world_json.ZoneFile)
    assert (kept.parent, kept.lowest, kept.highest) == (97, None, None)
    with pytest.raises(IntegrityError):
        store.save("zones", [world_json.ZoneFile.model_validate(dict(_settings(99, parent=77)))])  # no zone 77
    with pytest.raises(IntegrityError):  # one zone a planet
        store.save("zones", [world_json.ZoneFile.model_validate(dict(_settings(99, planet="zeta")))])
    store.delete("zones", 97)
    assert cast_zone(store.get("zones", 98)).parent is None  # left at the top
    with sqlite3.connect(Path.cwd() / "dbat.sqlite3") as raw:
        assert raw.execute("PRAGMA foreign_key_check").fetchall() == []


def cast_zone(document: object) -> world_json.ZoneFile:
    assert isinstance(document, world_json.ZoneFile)
    return document


def test_a_zones_gravity_is_its_rooms_at_boot(world: GameWorld) -> None:
    _made(world, _settings(97, gravity=10))
    three = nn(world.zone(zone_vnum(3)))
    world_json.fill_zone(three, world_json.zone_document(three).model_copy(update={"parent": 97}))
    assert save_zone(world, three)
    before = {r.number: r.gravity for r in nn(world.zone(zone_vnum(0))).rooms()}
    th.th_stop(world)
    g = th.th_start_again(WHEN)
    try:
        gravities = {r.gravity for r in nn(g.zone(zone_vnum(3))).rooms()}
        assert gravities == {10}  # none of the fixture's zone 3 rooms has a gravity of its own
        assert {r.number: r.gravity for r in nn(g.zone(zone_vnum(0))).rooms()} == before  # in no zone
    finally:
        th.th_stop(g)


def test_the_panel_refuses_a_tree_that_isnt_one(world: GameWorld) -> None:
    _made(world, _settings(97, planet="zeta"))
    _made(world, _settings(98, parent=97))
    assert admin_rules.tree_problems(world, _settings(97, parent=98)) == {"zone 98 is inside it already"}
    assert admin_rules.tree_problems(world, _settings(99, parent=77)) == {"there is no zone 77 for it to be in"}
    assert admin_rules.tree_problems(world, _settings(99, planet="zeta")) == {"zone 97 is the planet zeta already"}
    assert admin_rules.tree_problems(world, _settings(97, planet="zeta")) == set()  # (itself)
    with pytest.raises(world_json.BadDocument):
        world_json.fill_zone(nn(world.zone(zone_vnum(98))), _settings(98, parent=98))


def test_the_migration_keeps_what_the_database_held(tmp_path: Path) -> None:
    """Zones are made again to change them (Alembic's batch mode), which, with the foreign keys on, would take the
    rooms in them: the migrations run with them off, and are checked before they're kept."""
    path = tmp_path / "old.sqlite3"
    engine = database_engine.make_engine(str(path))
    with engine.begin() as connection:
        config = Config()
        config.set_main_option("script_location", str(Path(database_engine.__file__).parent / "migrations"))
        config.attributes["connection"] = connection
        command.upgrade(config, "0009")
        connection.exec_driver_sql(
            "INSERT INTO zones (number, name, builders, lowest, highest, lifespan, reset_mode, flags, min_level, "
            "max_level) VALUES (3, 'Three', 'Someone', 300, 399, 30, 2, '[]', 0, 0)"
        )
        connection.exec_driver_sql(
            "INSERT INTO rooms (zone_id, position, number, name, description, sector, flags) "
            "VALUES (1, 0, 300, 'A room', '', 'inside', '[]')"
        )
    engine.dispose()
    open_database(str(path)).dispose()
    with sqlite3.connect(path) as raw:
        assert raw.execute("SELECT version_num FROM alembic_version").fetchall() == [(HEAD,)]
        assert raw.execute("SELECT number, parent, planet FROM zones").fetchall() == [(3, None, None)]
        assert raw.execute("SELECT number FROM rooms").fetchall() == [(300,)]
        assert raw.execute("PRAGMA foreign_key_check").fetchall() == []
