"""dbat.migrate (the migration's M7a and M8a): the old fixture's world, with two players the C++ wrote and their
accounts, migrated into a new database, the old folder only read, the same each time; and the spec's rules
(dbat/migrate/rules.py) applied to the world's documents and the players'."""

from __future__ import annotations

import copy
import hashlib
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from pydantic import BaseModel

from dbat.convert_content import convert_content
from dbat.convert_world import convert_world
from dbat.database.engine import open_database
from dbat.database.world import SqlWorld
from dbat.export import export_world
from dbat.harness.th import FIXTURE
from dbat.import_world import read_world
from dbat.migrate.__main__ import main
from dbat.migrate.layout import PlacePick, read_layout
from dbat.migrate.pipeline import MigrationFailed, migrate
from dbat.migrate.report import report_text
from dbat.migrate.rewrite import rewrite
from dbat.migrate.rules import (
    Applied,
    NewZone,
    Planet,
    RegionArea,
    Rooms,
    Spec,
    apply_spec,
    place_slots,
    settle_state,
)
from dbat.migrate.zones_draft import main as draft_main
from dbat.migrate.zones_studio import Studio, load
from dbat.migrate.zones_try import main as try_main
from dbat.storage.kept_json import SavedRoomDocument
from dbat.storage.state_files import read_state_files
from dbat.storage.world_json import AreaFile, ZoneFile
from dbat.storage.world_store import WorldKind

type Documents = dict[WorldKind, list[BaseModel]]

PLAYERS = FIXTURE.parent / "accounts"  # two players the C++ wrote, in room 100, each with an account


def _tree(top: Path) -> dict[str, str]:
    return {
        str(p.relative_to(top)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(top.rglob("*"))
        if p.is_file()
    }


@pytest.fixture
def old(tmp_path: Path) -> Path:
    """A copy of the fixture's old world, with the JSON world and database of an earlier conversion beside it, which the
    migration leaves out."""
    folder = tmp_path / "old"
    shutil.copytree(FIXTURE, folder)
    shutil.copytree(PLAYERS, folder, dirs_exist_ok=True)
    (folder / "world" / "zones").mkdir()
    (folder / "world" / "zones" / "999.json").write_text("not the world")
    (folder / "dbat.sqlite3").write_text("not a database")
    return folder


def test_the_fixture_migrates_the_same_each_time_and_the_old_folder_is_only_read(old: Path, tmp_path: Path) -> None:
    before = _tree(old)
    exported: list[dict[str, str]] = []
    for i in (1, 2):
        new = tmp_path / f"new{i}.sqlite3"
        done = migrate(old, new, Spec())
        assert done, done.stopped
        assert new.is_file() and not Path(f"{new}-wal").exists()
        export_world(new, tmp_path / f"out{i}")
        exported.append(_tree(tmp_path / f"out{i}"))
    assert exported[0] == exported[1]
    assert "world/zones/0.json" in exported[0] and "world/zones/999.json" not in exported[0]
    assert _tree(old) == before
    assert not list(tmp_path.glob("dbat-migrate.*"))  # the copy it worked in is gone
    text = report_text(done)
    assert "The spec: 0 zones made" in text and "#5 Earth, the planet 'earth': 0 rooms" in text
    assert all(  # the fixture's own: no clock yet, some objects' charges and contents, procedures of objects it hasn't
        c == "Can't read from 'etc/time' time file." or c.startswith(("Object #3", "Attempt to assign spec"))
        for c in done.check
    )
    assert done.state["characters"] == 2 and done.accounts is not None and done.accounts.accounts == 2
    assert done.players is not None and done.players.loaded == 2 and not done.players.not_loaded
    assert done.players.objects == done.players.records == 4 and not done.players.at_start
    assert "The players, loaded as the login loads them: 2, carrying 4 objects of the 4" in text


def test_what_it_refuses(old: Path, tmp_path: Path) -> None:
    with pytest.raises(MigrationFailed, match="isn't a data folder"):
        migrate(tmp_path, tmp_path / "new.sqlite3", Spec())
    with pytest.raises(MigrationFailed, match="only read"):
        migrate(old, old / "new.sqlite3", Spec())
    (tmp_path / "there.sqlite3").write_text("")
    with pytest.raises(MigrationFailed, match="--replace"):
        migrate(old, tmp_path / "there.sqlite3", Spec())
    assert migrate(old, tmp_path / "there.sqlite3", Spec(), replace=True)


def test_stopped_by_the_spec_writes_nothing_but_the_report(old: Path, tmp_path: Path) -> None:
    new = tmp_path / "new.sqlite3"
    done = migrate(old, new, Spec(deleted=[300]))
    assert not done and not new.exists()
    assert done.applied is not None and done.applied.rooms_deleted == 1
    assert done.rewritten is not None
    assert any("the configuration's" in b and "room 300" in b for b in done.rewritten.blocked)
    assert "Naming a deleted room (each stops the migration):" in report_text(done)


def test_a_region_and_the_last_steps(old: Path, tmp_path: Path) -> None:
    """A region made an Area in the run, after the spec; then the empty zones deleted, and every room's resets found
    running as they did."""
    new = tmp_path / "new.sqlite3"
    done = migrate(old, new, Spec(areas=[RegionArea("Corner", Rooms(409, 409), zone=4, start=409, at=(0, 0))]))
    assert done, done.stopped
    [region] = done.regions
    assert (region.name, region.tiles, region.rooms_deleted) == ("Corner", 1, 1)
    assert done.finished is not None and done.finished.resets_checked > 0 and not done.finished.resets_wrong
    text = report_text(done)
    assert f"Corner: Area #{region.area} of zone #4, 1 tiles" in text
    assert "Rooms' resets run as before (as many, in a zone of the same lifespan and reset mode):" in text
    assert "The search's marks (BFS_MARK) taken off" in text


LAYOUT = """
leftovers = 900

[[zone]]
number = 60
name = "Earth"
planet = "earth"

  [[zone.zone]]
  number = 50
  name = "The Town"
  places = ["Town"]
  connected = true
  lifespan = 7
  areas = ["Corner"]
"""


def test_the_zone_layout(old: Path, tmp_path: Path) -> None:
    """Rooms 300 and 301 named as the Town's, the rooms reached from them without a door with them (but not the
    planets' rooms beside it: no planet's edge is crossed), the rest left over by old zone; Earth's zone renumbered, the
    Town in it (its rooms on Earth now, listed); the Area moved; the new timing listed, not stopped for."""
    wld = old / "world" / "wld" / "3.wld"
    text = wld.read_text(encoding="latin-1")
    wld.write_text(text.replace("#300\nTown Square~", "#300\nTown: Square~").replace("#301\nTraining Yard~",
                   "#301\nTown: Yard~"), encoding="latin-1")  # fmt: skip
    (tmp_path / "zones.toml").write_text(LAYOUT, encoding="utf-8")
    new = tmp_path / "new.sqlite3"
    region = RegionArea("Corner", Rooms(409, 409), zone=4, start=409, at=(0, 0))
    done = migrate(old, new, Spec(areas=[region]), layout=read_layout(tmp_path / "zones.toml"))
    assert done, done.stopped
    z = done.rezoned
    assert z is not None and not z.planned.problems
    assert (z.planned.how[300], z.planned.how[301]) == ("place", "place")
    assert "connection" in z.planned.how.values() and "leftover" in z.planned.how.values()
    assert all(n >= 900 for n in (lz.number for lz in z.planned.leftovers))
    store = SqlWorld(open_database(str(new)))
    try:
        zones = {cast("ZoneFile", d).number: cast("ZoneFile", d) for d in store.all("zones")}
        areas = [cast("AreaFile", a) for a in store.all("areas")]
    finally:
        store.close()
    assert {300, 301} <= {r.number for r in zones[50].rooms} and zones[50].lifespan == 7
    assert zones[60].planet == "earth" and zones[50].parent == 60
    assert 5 not in zones and 3 not in zones  # (every old zone replaced)
    assert any("were on no planet, now earth" in line for line in z.planets)  # (the Town's, under Earth now)
    assert not any("were on vegeta, now earth" in line for line in z.planets)  # (no planet's edge crossed)
    assert [a.zone for a in areas if a.name == "Corner"] == [50]
    assert z.retimed and done.finished is not None and not done.finished.resets_wrong
    text = report_text(done)
    assert "The zone layout: " in text and "   50 The Town: " in text and "   60 Earth [planet earth]: " in text
    assert "Rooms whose resets run on another timing now (the layout's: not stopped): " in text


def test_a_layout_wrong_for_the_world_stops_it(old: Path, tmp_path: Path) -> None:
    (tmp_path / "zones.toml").write_text('[[zone]]\nnumber = 1\nname = "A"\nplaces = ["Atlantis"]\n', encoding="utf-8")
    new = tmp_path / "new.sqlite3"
    done = migrate(old, new, Spec(), layout=read_layout(tmp_path / "zones.toml"))
    assert done.stopped == "the zone layout is wrong for the world (the report lists why)" and not new.exists()
    assert "  - zone 1 (A): no room is of place 'Atlantis'" in report_text(done)


def test_a_draft_is_drawn_and_tried_without_changing_the_database(old: Path, tmp_path: Path) -> None:
    """zones_draft on a database migrated with no layout: each planet's zone, and the Town's (five rooms named so, in
    no planet's zone: at the top), twice: five rooms of old zone 4 are named the Town's too, joined to none of it, so
    each old zone's groups are a zone, picked by a room; it reads back, and zones_try tries it cleanly, listing the
    Town's groups, and the zone studio edits it; the database unchanged by any."""
    wld = old / "world" / "wld" / "3.wld"
    text = wld.read_text(encoding="latin-1")
    for n, name in ((300, "Town Square"), (301, "Training Yard"), (302, "Bank"), (303, "General Store"),
                    (304, "Back Lane")):  # fmt: skip
        text = text.replace(f"#{n}\n{name}~", f"#{n}\nTown: {name}~")
    wld.write_text(text, encoding="latin-1")
    far = old / "world" / "wld" / "4.wld"
    text = far.read_text(encoding="latin-1")
    for n in (409, 410, 411, 412, 850):
        text = text.replace(f"#{n}\nHard-coded Room {n}~", f"#{n}\nTown: Far Room {n}~")
    far.write_text(text, encoding="latin-1")
    new = tmp_path / "new.sqlite3"
    assert migrate(old, new, Spec())
    before = hashlib.sha256(new.read_bytes()).hexdigest()
    assert draft_main([str(new)]) == 0
    drafted = tmp_path / "zones_draft.toml"
    layout = read_layout(drafted)
    tops = {z.name: z for z in layout.zone}
    assert "Earth" in tops and tops["Earth"].planet == "earth" and tops["Earth"].number == 1000
    town, far = tops["Town"], tops["Town (2)"]
    assert town.grows and town.number > 1000 and all(isinstance(p, PlacePick) for p in town.places)
    assert [p.room for p in far.places if isinstance(p, PlacePick)] == [409, 410, 411, 412, 850]
    assert "# 'Town', the group of room 409: rooms 409-409 (1), old zone 4 (Fixture Elsewhere)" in drafted.read_text()
    assert "# Left over, as the draft stands" in drafted.read_text(encoding="utf-8")
    assert try_main([str(new), str(drafted)]) == 0
    tried = (tmp_path / "zones_try.txt").read_text(encoding="utf-8")
    assert tried.startswith("The zone layout zones_draft.toml, tried on new.sqlite3") and "The zones:" in tried
    assert "Places in separate groups (a { place, room } pick takes one group): " in tried
    studio = Studio(load(new), drafted)  # (the studio on it: an edit saved)
    studio.edit([{"do": "set", "zone": town.number, "values": {"lifespan": 11}}])
    studio.save()
    assert read_layout(drafted).zone[[z.name for z in layout.zone].index("Town")].lifespan == 11
    assert hashlib.sha256(new.read_bytes()).hexdigest() == before


@pytest.fixture
def fixture_spec(monkeypatch: pytest.MonkeyPatch) -> None:
    """The command's spec one the fixture can have (the real one is the game's: its space, its zones)."""
    monkeypatch.setattr("dbat.migrate.__main__.SPEC", Spec())


@pytest.mark.usefixtures("fixture_spec")
def test_the_command(old: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    new = tmp_path / "new.sqlite3"
    assert main([str(old), str(new), "--no-layout"]) == 0
    assert "Migrated 27 zones, 254 rooms and 2 players into" in capsys.readouterr().out
    assert (tmp_path / "new.sqlite3.report.txt").read_text().startswith("dbat.migrate ")
    assert main([str(old), str(new), "--no-layout"]) == 1  # there already
    assert "--replace" in capsys.readouterr().err


# ---- the rules -------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def converted(tmp_path_factory: pytest.TempPathFactory) -> Documents:
    folder = tmp_path_factory.mktemp("converted") / "data"
    shutil.copytree(FIXTURE, folder)
    convert_world(folder)
    convert_content(folder)
    return read_world(folder)[0]


@pytest.fixture
def documents(converted: Documents) -> Documents:
    return copy.deepcopy(converted)


def _zones(documents: Documents) -> dict[int, ZoneFile]:
    return {z.number: z for z in cast("list[ZoneFile]", documents["zones"])}


def _room_zone(documents: Documents, number: int) -> int | None:
    return next((z.number for z in _zones(documents).values() for r in z.rooms if r.number == number), None)


def _unreferenced(documents: Documents) -> Iterator[int]:
    """The rooms nothing leads to."""
    led_to = {slot.get() for slot in place_slots(documents)}
    for z in _zones(documents).values():
        for r in z.rooms:
            if r.number not in led_to:
                yield r.number


def test_new_zones_parents_and_settings(documents: Documents) -> None:
    spec = Spec(
        zones=[NewZone(700, "The Afterlife", settings={"lifespan": 12}), NewZone(701, "King Kai's", parent=700)],
        parents={3: Planet("earth"), 4: 700},
        settings={Planet("vegeta"): {"gravity": 20}, 701: {"dragon_balls": False}},
    )
    applied = apply_spec(spec, documents)
    assert applied, applied.problems
    zones = _zones(documents)
    assert (zones[700].name, zones[700].lifespan, zones[700].parent) == ("The Afterlife", 12, None)
    assert (zones[701].parent, zones[701].dragon_balls) == (700, False)
    assert zones[3].parent == next(z.number for z in zones.values() if z.planet == "earth")
    assert zones[4].parent == 700
    assert next(z for z in zones.values() if z.planet == "vegeta").gravity == 20
    assert [z.number for z in documents["zones"]] == sorted(zones)  # type: ignore[attr-defined]
    assert (applied.zones_made, applied.parents_set, applied.settings_set) == (2, 2, 2)


def test_rooms_moved_and_deleted(documents: Documents) -> None:
    gone, *_ = _unreferenced(documents)
    in_zone_4 = sorted(r.number for r in _zones(documents)[4].rooms if r.number != gone)[:3]
    spec = Spec(zones=[NewZone(700, "Moved")], moved={Rooms(in_zone_4[0], in_zone_4[-1]): 700}, deleted=[gone])
    applied = apply_spec(spec, documents)
    assert applied, applied.problems
    assert [r.number for r in _zones(documents)[700].rooms] == in_zone_4
    assert _room_zone(documents, gone) is None
    assert (applied.rooms_moved, applied.rooms_deleted) == (3, 1)


def test_what_is_wrong_in_a_spec(documents: Documents) -> None:
    spec = Spec(
        zones=[NewZone(3, "Taken"), NewZone(700, "Bad", settings={"colour": "red"})],
        parents={999: 3, 3: Planet("pluto"), 4: 4},
        settings={3: {"gravity": "heavy"}},
        moved={123456: 3, 300: 998},
        deleted=[Rooms(900000, 900010), 300],
    )
    problems = apply_spec(spec, documents).problems
    assert any("there is a zone #3 already" in p for p in problems)
    assert any("has no setting colour" in p for p in problems)
    assert any("no zone #999" in p for p in problems)
    assert any("no zone the planet 'pluto'" in p for p in problems)
    assert any("zone #4 is in itself" in p for p in problems)
    assert any("the settings of #3: gravity" in p for p in problems)
    assert any("no room #123456" in p for p in problems)
    assert any("no zone #998" in p for p in problems)
    assert any("no rooms 900000 to 900010" in p for p in problems)
    assert any("room 300 is deleted too" in p for p in problems)


def test_what_is_wrong_in_a_region(documents: Documents) -> None:
    spec = Spec(
        areas=[
            RegionArea("A", Rooms(300, 301), zone=998, start=409, at=(0, 0), to_grid=[(409, "sideways")]),
            RegionArea("B", Rooms(301, 301), zone=3, start=301, at=(0, 0)),
            RegionArea("C", Rooms(900000, 900001), zone=3, start=900000, at=(0, 0)),
        ],
        deleted=[300],
    )
    problems = apply_spec(spec, documents).problems
    assert "the region 'A': there is no zone #998" in problems
    assert "the region 'A': its start, room 409, isn't one of its rooms" in problems
    assert "the region 'A': room 409, whose exit is fixed, isn't one of its rooms" in problems
    assert "the region 'A': 'sideways' isn't a way" in problems
    assert "the region 'A': room 300 is deleted too" in problems
    assert "the region 'B': room 301 is in the region 'A' too" in problems
    assert "the region 'C': there are no rooms 900000 to 900001" in problems


def test_what_leads_to_a_deleted_room_blocks(documents: Documents) -> None:
    exits_in = {
        cast("int", slot.get()): slot.where
        for slot in place_slots(documents)
        if "exit" in slot.where and slot.get() not in (0, 300) and not slot.where.startswith(f"room {slot.get()}'")
    }
    target, where = next(iter(sorted(exits_in.items())))
    applied = apply_spec(Spec(deleted=[target]), documents)
    blocked = rewrite(documents, {}, applied.deleted)[0].blocked
    assert f"{where} leads to room {target}, which is deleted" in blocked


def test_every_place_a_document_holds_is_looked_at() -> None:
    """A field that holds a place (a room's number or a tile: int | str) is one place_slots() knows; a new one must be
    added there, or the migration wouldn't see what leads to a room it deletes."""
    from dbat.storage import content_json, structure_json, world_json

    places: set[object] = {int | str, int | str | None, list[int | str], list[int | str] | None}
    found = {
        (name, field)
        for module in (world_json, content_json, structure_json)
        for name, model in vars(module).items()
        if isinstance(model, type) and issubclass(model, BaseModel) and model.__module__ == module.__name__
        for field, info in model.model_fields.items()
        if info.annotation in places
    }
    assert found == {
        ("ExitFile", "to"),
        ("ExitFile", "fail_room"),
        ("ExitFile", "total_fail_room"),
        ("ZoneSettings", "orbit"),
        ("ZoneSettings", "warp_point"),
        ("ZoneSettings", "launch_from"),
        ("ZoneFile", "orbit"),
        ("ZoneFile", "warp_point"),
        ("ZoneFile", "launch_from"),
        ("LandingSiteFile", "at"),
        ("NamedPlaceFile", "at"),
        ("ShopFile", "rooms"),
        ("StructureFile", "standing"),  # a Structure's or Vehicle's, which are the game's state, not its world: M8's
        ("StructureFile", "stood"),
        ("StructureDocument", "standing"),
    }


def test_a_player_in_a_deleted_room_goes_where_mortals_start(tmp_path: Path) -> None:
    folder = tmp_path / "data"
    shutil.copytree(PLAYERS, folder)
    state = read_state_files(folder)[0]
    settled = settle_state(Applied(deleted={100, 1}), state, 300)
    assert sorted(settled.to_start) == [
        "player kelvarin's hometown was room 1",
        "player kelvarin's load room was room 100",
        "player kelvarix's hometown was room 1",
        "player kelvarix's load room was room 100",
    ]
    assert {(getattr(c, "load_room"), getattr(c, "hometown")) for c in state["characters"]}  # noqa: B009 == {("300", "300")}
    assert not settled.blocked
    state["saved_rooms"] = [SavedRoomDocument(room=100)]
    assert settle_state(Applied(deleted={100}), state, 300).blocked == [
        "room 100 is deleted, and it keeps objects (a Save Room's)"
    ]
    assert settle_state(Applied(), state, 300).blocked == []


@pytest.mark.slow
@pytest.mark.usefixtures("fixture_spec")
def test_the_rehearsal_plays_the_new_database(old: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """--rehearse: dbat.harness.live on what was migrated (about a minute), without a space map (the fixture has none:
    the game doesn't read one)."""
    new = tmp_path / "new.sqlite3"
    assert main([str(old), str(new), "--rehearse"]) == 0, capsys.readouterr().out
    assert "The rehearsal (dbat.harness.live on it): passed" in (tmp_path / "new.sqlite3.report.txt").read_text()
