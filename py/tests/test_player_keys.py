"""A player is their account's, and what is a player's is theirs, by foreign keys (migration 0018): kept by the ids,
named by the documents (dbat.database.documents' Ref.as_id); deleted with them; ids never given out twice; a save
without a connection keeps the account; whose a player is, from the account slots (dbat/storage/player_accounts.py);
and the migration of a database from before."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest
from sqlalchemy.exc import IntegrityError

from dbat.consts import AdminLevel
from dbat.database.engine import DATABASE_FILE, make_engine, open_database
from dbat.harness import th
from dbat.net.accounts import Account
from dbat.storage import character_json
from dbat.storage.player_accounts import own_players
from dbat.storage.players import delete_player_files, save_player, write_intro
from dbat.structs import GameWorld


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def _raw() -> sqlite3.Connection:
    return sqlite3.connect(DATABASE_FILE)


def test_a_player_is_their_accounts_and_theirs_go_with_them(world: GameWorld) -> None:
    alpha = th.th_player(world, "Alpha", AdminLevel.MORTAL)
    write_intro(alpha, alpha, "me")
    with _raw() as raw:
        (account,) = raw.execute("SELECT id FROM accounts WHERE key = 'test'").fetchone()
        (me, of) = raw.execute("SELECT id, account_id FROM characters WHERE key = 'alpha'").fetchone()
        assert of == account  # (the harness's accounts are rows too)
        assert raw.execute("SELECT character_id FROM intro_lists").fetchall() == [(me,)]
    assert cast("Any", world.world_store.get("characters", "alpha")).account == "Test"  # named, as the file has it
    delete_player_files("Alpha", world)
    with _raw() as raw:
        for table in ("characters", "intro_lists", "rent_files", "alias_lists"):
            assert raw.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)


def test_what_is_a_players_needs_the_player(world: GameWorld) -> None:
    nobodys = character_json.intros_document("nobody", "")
    with pytest.raises(IntegrityError):
        world.world_store.save("intros", [nobodys])


def test_an_id_is_never_given_out_twice(world: GameWorld) -> None:
    th.th_player(world, "Alpha", AdminLevel.MORTAL)
    th.th_player(world, "Beta", AdminLevel.MORTAL)
    with _raw() as raw:
        (beta,) = raw.execute("SELECT id FROM characters WHERE key = 'beta'").fetchone()
    delete_player_files("Beta", world)
    th.th_player(world, "Gamma", AdminLevel.MORTAL)
    with _raw() as raw:
        (gamma,) = raw.execute("SELECT id FROM characters WHERE key = 'gamma'").fetchone()
    assert gamma > beta


def test_a_save_without_a_connection_keeps_the_account(world: GameWorld) -> None:
    alpha = th.th_player(world, "Alpha", AdminLevel.MORTAL)
    alpha.desc = None  # (its link lost)
    save_player(alpha)
    assert cast("Any", world.world_store.get("characters", "alpha")).account == "Test"  # not "NOUSER"


def test_nouser_is_no_account_and_written_back_as_it_was() -> None:
    text = "Name: Alpha\nUser: NOUSER\nLevl: 1\n"
    document = cast("Any", character_json.character_document("alpha", text))
    assert document.account is None
    assert character_json.pfile_text(document) == text


def _doc(key: str, account: str | None) -> Any:
    text = f"Name: {key.capitalize()}\n" + (f"User: {account}\n" if account else "")
    return character_json.character_document(key, text)


def _account(user: str, *slots: str) -> Account:
    a = Account(user, "e", "p", total=3, slots=[*slots, *["Empty"] * (5 - len(slots))])
    return a


def test_a_player_is_the_account_whose_slots_list_them() -> None:
    accounts = [_account("one", "Ann", "Bob"), _account("two", "Bob", "Cy"), _account("three")]
    documents: dict[Any, list[Any]] = {
        "characters": [_doc("ann", "NOUSER"), _doc("bob", "Two"), _doc("cy", "One"), _doc("dee", "three"),
                       _doc("eve", "gone")],
        "intros": [character_json.intros_document(k, "") for k in ("ann", "eve", "fay")],
    }  # fmt: skip
    owned = own_players(documents, accounts)
    assert {d.key: d.account for d in documents["characters"]} == {
        "ann": "One",  # the slots, not NOUSER
        "bob": "Two",  # in two accounts' slots: the one the file names
        "cy": "Two",  # the slots, not the file
        "dee": "Three",  # in no slots: the file's
    }  # eve: no account has her
    assert (owned.by_slots, owned.by_file, owned.left_out) == (2, 2, 1)
    assert [d.key for d in documents["intros"]] == ["ann"] and owned.unowned == {"intros": 2}
    documents["characters"] = [_doc("eve", "gone")]
    assert own_players(documents, accounts, leave_out=False).left_out == 1
    assert documents["characters"][0].account is None  # kept, with none
    documents["characters"] = [_doc("bob", "three")]
    assert own_players(documents, accounts).blocked  # two accounts list him, his file names neither


def _put(raw: sqlite3.Connection, table: str, **given: object) -> int:
    """A row, its columns that may not be none 0 unless given."""
    columns = {
        name: given.get(name, 0)
        for _, name, _, notnull, default, pk in raw.execute(f"PRAGMA table_info({table})")
        if (notnull and default is None and not pk) or name in given
    }
    names = ", ".join(f'"{n}"' for n in columns)
    marks = ", ".join("?" for _ in columns)
    return cast("int", raw.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})", list(columns.values())).lastrowid)


def _alembic(path: Path, how: str, revision: str) -> None:
    from alembic import command
    from alembic.config import Config

    from dbat.database import engine as database_engine

    engine = make_engine(str(path))
    with engine.connect() as connection:
        raw = connection.connection.dbapi_connection
        assert raw is not None
        raw.execute("PRAGMA foreign_keys = OFF")
        config = Config()
        config.set_main_option("script_location", str(database_engine._MIGRATIONS))  # pyright: ignore[reportPrivateUsage]
        config.attributes["connection"] = connection
        with connection.begin():
            getattr(command, how)(config, revision)
    engine.dispose()


def test_a_database_from_before_is_migrated(tmp_path: Path) -> None:
    path = tmp_path / DATABASE_FILE
    _alembic(path, "upgrade", "0017")
    with sqlite3.connect(path) as raw:
        one = _put(raw, "accounts", key="one", name="One")
        _put(raw, "characters", key="ann", account="One")
        _put(raw, "characters", key="bob", account="NOUSER")
        ann_aliases = _put(raw, "alias_lists", key="ann")
        _put(raw, "aliases", alias_list_id=ann_aliases, alias="hi")
        nobodys = _put(raw, "rent_files", key="nobody")
        kept = _put(raw, "rented_objects", rent_file_id=nobodys)
        _put(raw, "rented_object_spells", rented_object_id=kept)
    open_database(str(path)).dispose()  # (to the newest, its foreign keys checked)
    with sqlite3.connect(path) as raw:
        ids = dict(raw.execute("SELECT key, id FROM characters"))
        assert dict(raw.execute("SELECT key, account_id FROM characters")) == {"ann": one, "bob": None}
        assert raw.execute("SELECT character_id FROM alias_lists").fetchall() == [(ids["ann"],)]
        assert raw.execute("SELECT count(*) FROM aliases").fetchone() == (1,)
        for table in ("rent_files", "rented_objects", "rented_object_spells"):  # nobody's: gone
            assert raw.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
        assert raw.execute("PRAGMA foreign_key_check").fetchall() == []
    _alembic(path, "downgrade", "0017")
    with sqlite3.connect(path) as raw:
        assert dict(raw.execute("SELECT key, account FROM characters")) == {"ann": "One", "bob": None}
        assert raw.execute("SELECT key FROM alias_lists").fetchall() == [("ann",)]
