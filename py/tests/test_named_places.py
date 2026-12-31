"""Named places (the regions plan's W5): the places the game sends someone to by a name (world/named_places.json,
g.named_place()), made by the import from the old code's rooms, kept in the files and the database, followed onto a
tile by the migration, and where shimmer, instant transmission, warp pool and the teleport songs go."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest
from pydantic import BaseModel

from dbat.commands.misc import techniques
from dbat.commands.other import abilities
from dbat.consts import AdminLevel, Sector
from dbat.entities import Character
from dbat.entities.areas import Area, Coordinates, Shape
from dbat.harness import th
from dbat.legacy.named_places import NAMED_PLACES
from dbat.load_error import LoadError
from dbat.migrate.rewrite import rewrite
from dbat.migrate.rules import ScriptLine, Spec, apply_spec
from dbat.skills import Skill
from dbat.storage.content_json import TriggerPrototypeFile
from dbat.storage.named_places import named_places_from_tables
from dbat.storage.world_files import read_world_files, write_world_files
from dbat.storage.world_json import NamedPlaceFile
from dbat.storage.world_store import WorldKind
from dbat.structs import GameWorld
from dbat.systems import songs
from dbat.vnum import zone_vnum

C = Coordinates


def test_the_import_makes_them_of_the_old_code() -> None:
    documents: dict[WorldKind, list[BaseModel]] = {"named_places": [NamedPlaceFile(name="shimmer-namek", at="#A1")]}
    assert named_places_from_tables(documents) == len(NAMED_PLACES) - 1
    made = {p.name: p.at for p in cast("list[NamedPlaceFile]", documents["named_places"])}
    assert made["shimmer-namek"] == "#A1"  # (what the files had is kept)
    assert made["transmission-namek"] == 10222 and made["warp-pool-namek"] == 10904
    assert list(made) == sorted(made)
    assert named_places_from_tables(documents) == 0


def test_every_name_the_game_asks_for_is_made() -> None:
    asked = {
        *(d.place for d in songs.DESTINATIONS),
        *(name for _, name in abilities._PLANETS_BY_KI),  # pyright: ignore[reportPrivateUsage]
        *(name for _, name in techniques._SHIMMER_PLACES),  # pyright: ignore[reportPrivateUsage]
        *(name for _, _, name in techniques._WARP_SEAS),  # pyright: ignore[reportPrivateUsage]
    }
    assert asked == set(NAMED_PLACES)


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def test_the_game_has_them_and_the_files_keep_them(world: GameWorld, tmp_path: Path) -> None:
    g = world
    assert len(g.named_places) == len(NAMED_PLACES)
    assert g.named_place("shimmer-namek") == g.at(10222)  # (the fixture has no room 10222: a scene makes one)
    assert g.named_place("song-teleport-earth") == g.at(300)

    write_world_files(g.world_store, tmp_path)
    assert (tmp_path / "world/named_places.json").exists()
    documents, _ = read_world_files(tmp_path)
    assert documents["named_places"] == g.world_store.all("named_places")

    text = (tmp_path / "world/named_places.json").read_text()
    (tmp_path / "world/named_places.json").write_text(text.replace("shimmer-namek", "shimmer-earth"))
    with pytest.raises(LoadError, match="a name is there twice"):
        read_world_files(tmp_path)


def test_a_name_no_place_has(world: GameWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    logged: list[str] = []
    monkeypatch.setattr("dbat.structs.mud_log", logged.append)
    assert world.named_place("shimmer-mars") is None
    assert logged == ["SYSERR: no place is named 'shimmer-mars' (world/named_places.json)"]


def _tiles(g: GameWorld) -> Area:
    """Area 2 of zone 4: a sea, 5 by 5 around 0:0."""
    sea = Shape(reach={way: 2 for way in techniques.Direction if way.value < 4}, sector=Sector.WATER,
                name="Open sea", description="Water all around.\r\n")  # fmt: skip
    area = Area(g, number=2, name="A sea", zone_number=zone_vnum(4), shapes=[sea])
    g.areas[2] = area
    return area


def _player(g: GameWorld, monkeypatch: pytest.MonkeyPatch, name: str = "Anubis") -> Character:
    def never_failing(_g: GameWorld, _n: int) -> int:
        return 0

    for module in (techniques, abilities):
        monkeypatch.setattr(module, "axion_dice", never_failing)
    ch = th.th_player(g, name, AdminLevel.MORTAL)
    for skill in (Skill.INSTANT_TRANSMISSION, Skill.WARP_POOL):
        ch.set_skill_base(skill, 100)
    ch.energy = 1.0
    th.th_take_output(ch)
    return ch


def test_each_way_goes_to_its_named_place_a_tile(world: GameWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    g = world
    _tiles(g)
    for i, name in enumerate(("shimmer-namek", "transmission-namek", "warp-pool-namek")):
        g.named_places[name] = g.tile_at(2, C(i, 1, 0))

    ch = _player(g, monkeypatch)
    th.th_type(ch, "shimmer planet-namek")
    assert ch.location == g.tile_at(2, C(0, 1, 0))
    th.th_type(ch, "instant planet-namek")
    assert ch.location == g.tile_at(2, C(1, 1, 0))
    ch.leave()
    ch.put_at(g.at(850))  # (Earth's sea: the warp pool's planet must be another)
    th.th_type(ch, "warppool namek")
    assert ch.location == g.tile_at(2, C(2, 1, 0)), th.th_output(ch)


def test_a_way_whose_place_is_gone_goes_nowhere(world: GameWorld, monkeypatch: pytest.MonkeyPatch) -> None:
    g = world
    del g.named_places["shimmer-namek"], g.named_places["transmission-namek"]
    ch = _player(g, monkeypatch)
    here = ch.location
    th.th_type(ch, "shimmer planet-namek")
    th.th_type(ch, "instant planet-namek")
    shown = th.th_output(ch)
    assert ch.location == here
    assert "You can't find your way there." in shown and "You can't sense that planet's ki." in shown


def _trigger(script: str) -> dict[WorldKind, list[BaseModel]]:
    return {"triggers": [TriggerPrototypeFile(number=13309, name="Ajissa Plant Trigger", script=script)]}


_WAS = "elseif (%actor.room.vnum% > 11999 || %actor.room.vnum% < 10000)"
_NOW = "elseif %actor.room.planet% != namek"
_SCRIPT = "return 1\nif (!%actor.varexists(farmtree)%)\n wait 1\n %send% %actor% Speak to the Elder.\n" + _WAS + "\nend"


def test_a_script_line_changed_by_the_spec() -> None:
    documents = _trigger(_SCRIPT)
    applied = apply_spec(Spec(scripts=[ScriptLine(13309, 5, was=_WAS, now=_NOW)]), documents)
    assert applied and applied.scripts == [f"trigger 13309's line 5 (Ajissa Plant Trigger): {_NOW}"]
    assert cast("TriggerPrototypeFile", documents["triggers"][0]).script.split("\n")[4] == _NOW

    indented = _trigger(_SCRIPT.replace(_WAS, "  " + _WAS))
    apply_spec(Spec(scripts=[ScriptLine(13309, 5, was=_WAS, now=_NOW)]), indented)
    assert cast("TriggerPrototypeFile", indented["triggers"][0]).script.split("\n")[4] == "  " + _NOW

    wrong = apply_spec(Spec(scripts=[ScriptLine(13309, 4, was=_WAS, now=_NOW), ScriptLine(13310, 1, "a", "b"),
                                     ScriptLine(13309, 9, "a", "b")]), _trigger(_SCRIPT))  # fmt: skip
    assert wrong.problems == [
        f"trigger 13309's line 4 isn't {_WAS!r} but '%send% %actor% Speak to the Elder.': the rule is out of date",
        "trigger 13310's line 1: there is no trigger 13310",
        "trigger 13309's line 9: it has 6 lines",
    ]


def test_the_migration_follows_them_onto_tiles() -> None:
    documents: dict[WorldKind, list[BaseModel]] = {
        "named_places": [NamedPlaceFile(name="shimmer-namek", at=10222), NamedPlaceFile(name="shimmer-earth", at=300)]
    }
    done, changed = rewrite(documents, {10222: "#A1:22:17:0"}, set())
    assert [cast("NamedPlaceFile", p).at for p in documents["named_places"]] == ["#A1:22:17:0", 300]
    assert changed["named_places"] == [documents["named_places"][0]]
    assert done.rewritten and "the named place shimmer-namek" in done.rewritten[0]
    blocked, _ = rewrite(documents, {}, {300})
    assert not blocked and "the named place shimmer-earth" in blocked.blocked[0]
