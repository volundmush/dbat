"""The players in the database (the migration's M2a): their files as documents (dbat/storage/character_json.py), read
and written as the game wrote them; no document where there was no file; dbat.import_state and dbat.export, from
files to the database and back; and an import of the world, which leaves them."""

from __future__ import annotations

import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

from dbat import export, import_state, import_world
from dbat.consts import AdminLevel, AffFlag, Apply
from dbat.database.engine import DATABASE_FILE, open_database
from dbat.database.world import SqlWorld
from dbat.entities import Character
from dbat.entities.affect import Affect
from dbat.entities.character import PlayerSpecials
from dbat.entities.characters import clear_char
from dbat.harness import th
from dbat.legacy import pfile
from dbat.legacy.text import TextReader
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.storage.character_json import character_document, pfile_text
from dbat.storage.players import (
    delete_player_files,
    intro_known,
    introduced_name,
    load_player,
    locked_out,
    lockout_names,
    remember_sensed,
    save_player,
    sensed,
    write_aliases,
    write_intro,
    write_lockout,
)
from dbat.structs import GameWorld
from dbat.systems.aliases import Alias
from dbat.util.asserts import nn

CPP_PLAYERS = Path(__file__).resolve().parents[2] / "libs/dbat/tests/fixtures/accounts/plrfiles"


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def _players(g: GameWorld) -> list[Character]:
    """Players of each kind the file writes differently: a mortal with affects, aliases, introductions and sense
    memory, an implementor (no skills), a mutant and a bio-android (their genomes)."""
    alpha = th.th_player(g, "Alpha", AdminLevel.MORTAL)
    made = [alpha, th.th_player(g, "Imma", AdminLevel.IMPLEMENTOR),
            th.th_player_as(g, "Mutie", AdminLevel.MORTAL, Race.MUTANT, Sensei.ROSHI),
            th.th_player_as(g, "Bio", AdminLevel.MORTAL, Race.BIO, Sensei.ROSHI)]  # fmt: skip
    boost = Affect(type=Skill.by_id(479), duration=-1, modifier=8, location=Apply.STRENGTH,
                   bitvector=nn(AffFlag.from_bit(77)))  # fmt: skip
    alpha.add_affect(boost)
    alpha.description = "A tall one.\r\nWith a hat.\r\n"
    held = alpha.aliases()
    assert held is not None
    held[:] = [Alias(alias="hi", replacement=" say hello", type=0)]
    write_aliases(alpha)
    write_intro(alpha, made[1], "boss")
    remember_sensed(alpha, made[2])
    for ch in made:
        save_player(ch)
    return made


def _tree(top: Path) -> dict[str, bytes]:
    return {str(p.relative_to(top)): p.read_bytes() for d in ("plrfiles", "plralias", "plrvars", "intro", "sense")
            for p in (top / d).rglob("*") if p.is_file() and not p.name.startswith(".")}  # fmt: skip


def _clean(path: Path) -> None:
    with sqlite3.connect(path) as raw:
        assert raw.execute("PRAGMA foreign_key_check").fetchall() == []
        assert raw.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


def test_the_players_come_back_from_the_database_as_their_files(world: GameWorld, tmp_path: Path) -> None:
    _players(world)
    th.th_state_files(world)
    exported = _tree(Path.cwd())
    assert {"plrfiles/A-E/alpha.plr", "plrfiles/index", "plralias/A-E/alpha.alias", "intro/A-E/alpha.itr",
            "sense/A-E/alpha.sen"} <= set(exported)  # fmt: skip
    for name, data in exported.items():
        if name.endswith(".plr"):
            text = data.decode("latin-1")
            assert pfile_text(character_document(Path(name).stem, text)) == text  # the same, byte for byte
    alpha = cast("Any", world.world_store.get("characters", "alpha"))
    assert (alpha.race, alpha.affects[0].type, alpha.affects[0].location) == (
        None,
        f"skill:{nn(Skill.by_id(479)).name.lower()}",
        "strength",
    )  # a human's: the default, no line
    mutie = cast("Any", world.world_store.get("characters", "mutie"))
    assert mutie.race == "mutant"
    # files to a database of their own, and out again: the same files
    copy = tmp_path / "copy"
    shutil.copytree(Path.cwd(), copy, ignore=shutil.ignore_patterns(f"{DATABASE_FILE}*"))
    import_world.import_world(copy)
    counts = import_state.import_state(copy)
    assert counts["characters"] == 4 and counts["player_index"] == 1
    _clean(copy / DATABASE_FILE)
    out = tmp_path / "out"
    export.export_world(copy / DATABASE_FILE, out)
    assert _tree(out) == exported


def _read(g: GameWorld, text: str) -> str:
    """What the game makes of a player file: the file it writes of them, once read."""
    ch = Character(g)
    clear_char(ch)
    ch.player_specials = PlayerSpecials()
    pfile.reset(ch)
    pfile.loads(ch, TextReader("a player file", text))
    pfile.after_load(ch)
    return pfile.dumps(ch, list(ch.affected))


def test_a_file_the_cpp_wrote_reads_into_the_same_player(world: GameWorld) -> None:
    """Older tags, numbers naming nothing, flags the game doesn't name: kept as the reader takes them"""
    files = sorted(CPP_PLAYERS.rglob("*.plr"))
    assert files
    odd = "Name: Odd\nRace: 99\nSex : 7\nAct : a 0 0 zz\nHit : 10/200\nAffv:\n1\n2\n0\nSkil:\n9999 5 0\n0 0\nLF  : x\n"
    for text in [p.read_text(encoding="latin-1") for p in files] + [odd]:
        assert _read(world, pfile_text(character_document("someone", text))) == _read(world, text)


def test_no_document_is_no_file(world: GameWorld) -> None:
    alpha = th.th_player(world, "Alpha", AdminLevel.MORTAL)
    beta = th.th_player(world, "Beta", AdminLevel.MORTAL)
    assert lockout_names(world) is None  # no lockout list: as there was no file
    assert write_lockout(world, []) and lockout_names(world) == []
    assert write_lockout(world, ["Beta"]) and locked_out("beta", world) and not locked_out("Alpha", world)
    assert intro_known(alpha, beta) == 0 and introduced_name(alpha, beta) is None  # (made as they logged in)
    write_intro(alpha, beta, "pal")
    write_intro(alpha, beta, "friend")  # (only the key's row and what it holds: written again all the same)
    assert intro_known(alpha, beta) == 1 and introduced_name(alpha, beta) == "Friend"
    assert sensed(alpha, beta) == 0
    remember_sensed(alpha, beta)
    assert sensed(alpha, beta) == 1
    world.world_store.delete("senses", "alpha")
    assert sensed(alpha, beta) == 2  # no sense memory


def test_a_deleted_player_has_nothing_left(world: GameWorld) -> None:
    alpha = th.th_player(world, "Alpha", AdminLevel.MORTAL)
    write_intro(alpha, alpha, "me")
    delete_player_files("Alpha", world)
    for kind in ("characters", "aliases", "variables", "intros", "senses"):
        assert world.world_store.get(kind, "alpha") is None
    ch = Character(world)
    clear_char(ch)
    ch.player_specials = PlayerSpecials()
    assert load_player("Alpha", ch) < 0  # still in the index: their file can't be opened


def test_an_import_of_the_world_leaves_the_players(world: GameWorld, tmp_path: Path) -> None:
    _players(world)
    th.th_world_files(world)
    copy = tmp_path / "copy"
    shutil.copytree(Path.cwd(), copy, ignore=shutil.ignore_patterns(f"{DATABASE_FILE}*"))
    import_state.import_state(copy)
    import_world.import_world(copy)  # the world again: the players stay
    store = SqlWorld(open_database(str(copy / DATABASE_FILE)))
    try:
        assert sorted(cast("Any", c).key for c in store.all("characters")) == ["alpha", "bio", "imma", "mutie"]
        assert store.get("intros", "alpha") is not None
    finally:
        store.close()
