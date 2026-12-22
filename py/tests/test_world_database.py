"""The world in the database (the migration's M1): its documents as tables (dbat/database/documents.py and world.py),
read and written whole, the same as their files; the foreign keys and checks that keep it whole; a room moved to
another zone; the game's tables (help, socials, assemblies, the configuration and the text pages); and
dbat.import_world and dbat.export, from files to the database and back."""

from __future__ import annotations

import json
import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy.exc import IntegrityError

from dbat import export, import_world
from dbat.database.engine import DATABASE_FILE, open_database
from dbat.database.world import SqlWorld
from dbat.entities.location import GridKind
from dbat.harness import th
from dbat.storage import world_json
from dbat.storage.etc import load_config
from dbat.storage.text import add_news, reload_page, save_page
from dbat.storage.world import save_area, save_prototype, save_zone
from dbat.storage.world_files import read_world_files, write_world_files
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import room_vnum, zone_vnum

AREA: dict[str, Any] = {
    "format": 1,
    "number": 2,
    "name": "The Test Plains",
    "zone": 4,
    "destination": [1, 1, 0],
    "shapes": [{"kind": "round", "centre": [0, 1, 0], "reach": {"north": 3, "east": 2}, "sector": "forest"}],
    "overrides": [
        {"at": [0, 0, 0], "exits": {"south": {"to": 300}, "west": {"to": "#A2:0:0:0"}}},
        {"at": [1, 1, 0], "name": "A rock", "exits": {"north": None, "east": {"to": "#A2:2:1:0", "keyword": "gap"}}},
    ],
}
HOUSE: dict[str, Any] = {
    "format": 1,
    "number": 1,
    "name": "A hut",
    "shapes": [{"reach": {"east": 1}, "sector": "inside", "name": "A hall"}],
    "overrides": [{"at": [1, 0, 0], "name": "A kitchen", "exits": {"up": None, "west": {"to": "#S:0:0:0"}}}],
}
SHIP: dict[str, Any] = {
    "format": 1,
    "number": 1,
    "name": "A skiff",
    "shapes": [{"reach": {"north": 1}, "sector": "inside", "name": "A cabin"}],
    "controls": [0, 1, 0],
    "fuel": 300,
}


@pytest.fixture
def world() -> Iterator[GameWorld]:
    """The fixture booted from its database, with an Area and a prototype of each kind saved, blocked exits and
    exits by coordinates among them."""
    g = th.th_boot_at(1_800_000_000)
    world_json.area_loads(g, "2.json", json.dumps(AREA))
    g.next_area = 3
    assert save_area(g, g.areas[2])
    for kind, raw in ((GridKind.STRUCTURE, HOUSE), (GridKind.VEHICLE, SHIP)):
        world_json.prototype_loads(g, kind, "1.json", json.dumps(raw))
        g.prototypes(kind).next = 2
        assert save_prototype(g, g.prototypes(kind)[1])
    yield g
    th.th_shutdown(g)


def _tree(top: Path) -> dict[str, bytes]:
    return {str(p.relative_to(top)): p.read_bytes() for p in (top / "world").rglob("*.json")}


def _clean(path: Path) -> None:
    with sqlite3.connect(path) as raw:
        assert raw.execute("PRAGMA foreign_key_check").fetchall() == []
        assert raw.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


def test_the_fixture_comes_back_from_the_database_as_its_files(world: GameWorld, tmp_path: Path) -> None:
    converted = _tree(Path.cwd())  # as the converters wrote them, before the import
    th.th_world_files(world)
    exported = _tree(Path.cwd())
    assert {n: exported[n] for n in converted} == converted
    made = sorted(exported.keys() - converted.keys())
    assert made == [
        "world/areas/2.json", "world/areas/index.json", "world/structure_prototypes/1.json",
        "world/structure_prototypes/index.json", "world/vehicle_prototypes/1.json",
        "world/vehicle_prototypes/index.json",
    ]  # fmt: skip
    assert json.loads(exported["world/areas/2.json"]) == AREA
    # files to a database of their own, and out again: the same files, and the same documents
    copy = tmp_path / "copy"
    shutil.copytree(Path.cwd(), copy, ignore=shutil.ignore_patterns(f"{DATABASE_FILE}*"))
    imported = import_world.import_world(copy)
    counts = imported.counts
    assert not imported.planets  # the harness's import made them already
    assert counts["zones"] == 27 and counts["areas"] == 1 and counts["vehicle_prototypes"] == 1
    _clean(copy / DATABASE_FILE)
    out = tmp_path / "out"
    export.export_world(copy / DATABASE_FILE, out)
    assert _tree(out) == exported
    assert read_world_files(out) == read_world_files(Path.cwd())
    game = {str(p.relative_to(out)) for p in out.rglob("*") if p.is_file() and not p.is_relative_to(out / "world")}
    assert {"etc/assemblies", "etc/config", "misc/socials.new", "text/help/help.hlp", "text/motd"} <= game
    assert all((out / name).read_bytes() == Path(name).read_bytes() for name in game)


def test_what_would_break_the_world_is_refused(world: GameWorld) -> None:
    store = world.world_store
    lost = world_json.AreaFile.model_validate(AREA | {"number": 3, "zone": 77})
    with pytest.raises(IntegrityError):
        store.save("areas", [lost])  # no zone 77
    nowhere = world_json.AreaFile.model_validate(AREA | {"number": 3, "overrides": [
        {"at": [0, 0, 0], "exits": {"south": {"to": 99999}}}]})  # fmt: skip
    with pytest.raises(IntegrityError):
        store.save("areas", [nowhere])  # no room 99999
    assert [cast("world_json.AreaFile", a).number for a in store.all("areas")] == [2]  # neither written
    _clean(Path(DATABASE_FILE))


def test_a_room_saved_with_another_zone_leaves_its_old_one(world: GameWorld) -> None:
    room = nn(world.room(room_vnum(300)))
    three, four = nn(world.zone(zone_vnum(3))), nn(world.zone(zone_vnum(4)))
    room.move_to_zone(four)
    assert save_zone(world, four)
    zones = {z.number: z for z in cast("list[world_json.ZoneFile]", world.world_store.all("zones"))}
    assert 300 in {r.number for r in zones[4].rooms} and 300 not in {r.number for r in zones[3].rooms}
    assert save_zone(world, three)
    _clean(Path(DATABASE_FILE))


def test_an_import_replaces_the_world_and_says_what_went_in(
    world: GameWorld, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    th.th_world_files(world)
    out = tmp_path / "data"
    shutil.copytree(Path.cwd() / "world", out / "world")
    assert import_world.main([str(out)]) == 0
    said = capsys.readouterr().out
    assert said.startswith("Imported: 27 zones, ") and "1 areas, 114 landing sites, 1 structure prototypes" in said
    assert "Landing:" not in said  # (they were imported before: the old tables are left alone)
    (out / "world/zones/4.json").rename(out / "world/zones/5.json")
    assert import_world.main([str(out)]) == 1  # nothing imported: the world it had stays
    err = capsys.readouterr().err
    assert err.startswith("Nothing was imported: ") and "its name and its number must agree" in err
    store = SqlWorld(open_database(str(out / DATABASE_FILE)))
    assert [cast("world_json.ZoneFile", z).number for z in store.all("zones")] == [
        0,
        3,
        4,
        *range(5, 29),
    ]  # the planets' 5 on
    store.close()
    assert export.main([str(out), str(tmp_path / "back")]) == 0
    assert (tmp_path / "back/world/zones/4.json").exists()
    write_world_files(world.world_store, tmp_path / "again")
    assert _tree(tmp_path / "again") == _tree(tmp_path / "back")


def _zones(store: Any) -> dict[int, world_json.ZoneFile]:
    return {z.number: z for z in cast("list[world_json.ZoneFile]", store.all("zones"))}


def _resets_of(zone: world_json.ZoneFile, room: int) -> list[Any]:
    return next(r for r in zone.rooms if r.number == room).resets


def test_a_document_saved_again_keeps_what_names_it(world: GameWorld) -> None:
    store = world.world_store
    before = (_zones(store), store.all("shops"))
    keeper = next(m for m in store.all("mobs") if cast("Any", m).number == 301)
    store.save("mobs", [keeper])  # its row changed in place: the resets and the shop naming it don't notice
    store.save_range("mobs", 300, 399, [m for m in store.all("mobs") if 300 <= cast("Any", m).number <= 399])
    store.save("zones", [_zones(store)[3]])
    assert (_zones(store), store.all("shops")) == before
    _clean(Path(DATABASE_FILE))


def test_what_names_a_deleted_thing_is_told(world: GameWorld) -> None:
    store = world.world_store
    four = _zones(store)[4]
    first = four.rooms[0]
    exits = first.exits | {"up": world_json.ExitFile(to=303, keyword="ladder")}
    store.save(
        "zones", [four.model_copy(update={"rooms": [first.model_copy(update={"exits": exits}), *four.rooms[1:]]})]
    )
    before = _resets_of(_zones(store)[3], 303)
    assert any(getattr(r, "mob", None) == 301 for r in before)
    # mob 301 deleted: the reset loading it goes, with what follows from it; the shop it kept has no keeper
    mobs = [m for m in store.all("mobs") if cast("Any", m).number != 301]
    store.save_range("mobs", 300, 399, [m for m in mobs if 300 <= cast("Any", m).number <= 399])
    assert _resets_of(_zones(store)[3], 303) == [r for r in before if getattr(r, "mob", None) != 301]
    shop = cast("Any", store.all("shops")[0])
    assert (shop.keeper, shop.rooms) == (None, [303])
    # room 303 deleted: the exit to it from zone 4 leads nowhere, and the shop isn't in it
    three = _zones(store)[3]
    rooms = [
        r.model_copy(update={"exits": {d: e.model_copy(update={"to": None}) if e.to == 303 else e
                                       for d, e in r.exits.items()}})
        for r in three.rooms if r.number != 303
    ]  # fmt: skip
    store.save("zones", [three.model_copy(update={"rooms": rooms})])
    up = _zones(store)[4].rooms[0].exits["up"]
    assert (up.to, up.keyword) == (None, "ladder")
    assert cast("Any", store.all("shops")[0]).rooms == []
    _clean(Path(DATABASE_FILE))


def test_the_games_tables_are_read_from_the_database(world: GameWorld) -> None:
    """The configuration, a text page and the news, read from the database as the game boots and as editors save"""
    store = world.world_store
    config = store.all("config")[0]
    store.replace("config", [config.model_copy(update={"pk_allowed": True})])
    load_config(world)
    assert world.config_info.play.pk_allowed
    assert save_page(world, "motd", "Welcome!\n") and reload_page(world, "motd")
    assert world.motd == "Welcome!\r\n"  # (as the page was read from its file)
    assert add_news(world, "More news.\n")
    assert cast("Any", next(p for p in store.all("text_pages") if cast("Any", p).name == "news")).text == (
        "Fixture news.\nMore news.\n"
    )
    _clean(Path(DATABASE_FILE))


def test_an_assembly_goes_with_its_objects(world: GameWorld) -> None:
    """A component's object deleted, and the assembly loses it; its product deleted, and the assembly goes"""
    store = world.world_store

    def without(*numbers: int) -> None:
        kept = [o for o in store.all("objects") if 300 <= cast("Any", o).number <= 399]
        store.save_range("objects", 300, 399, [o for o in kept if cast("Any", o).number not in numbers])

    assert [c.object for c in cast("Any", store.all("assemblies")[0]).components] == [301, 302]
    without(302)
    assert [c.object for c in cast("Any", store.all("assemblies")[0]).components] == [301]
    without(300)
    assert store.all("assemblies") == []
    _clean(Path(DATABASE_FILE))
