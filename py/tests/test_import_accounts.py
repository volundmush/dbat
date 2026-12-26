"""The database's making and migrations (dbat/database), the import of the accounts kept in files into it
(dbat/import_accounts.py), and the server's refusing to start before it."""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest
from sqlalchemy import select

from dbat.database.accounts import SqlAccounts
from dbat.database.engine import DatabaseError, open_database
from dbat.database.tables import HEAD, refresh_tokens
from dbat.database.world import metadata  # (the world's tables too)
from dbat.entities.game_world import game_world_create
from dbat.import_accounts import ImportFailed, import_accounts, main
from dbat.net import server
from dbat.net.accounts import CUSTOMS_HEADING, Account

_PROBE = "Probe\nprobe<AT>example.com\nSe$$cret\n4\n40\nBuilder\nEmpty\nEmpty\nOther\nEmpty\n1\n1\n2\n"
_OLD = "Oldone\nnothing\nsecret\n0\n-3\nEmpty\nEmpty\nEmpty\nEmpty\nEmpty\n0\n0\n0\n"


@pytest.fixture
def data(tmp_path: Path) -> Path:
    files = {
        "K-O/oldone.usr": _OLD,
        "P-T/probe.usr": _PROBE,
        "P-T/probe.cus": f"{CUSTOMS_HEADING}\n@Ya belt@n\n\na cape\n\na cape\n\n",
        "K-O/oldone.cus": f"{CUSTOMS_HEADING}\n",
        "A-E/gone.cus": f"{CUSTOMS_HEADING}\na hat\n\n",
    }
    for name, text in files.items():
        path = tmp_path / "user" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    (tmp_path / "user/A-E/bad.cus").write_bytes(b"\x06\x7f\x9b\n\x00")
    return tmp_path


def _tree(data: Path) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for p in data.glob("user/*/*")}


def test_import(data: Path) -> None:
    before = _tree(data)
    for _ in range(2):  # again, from the same files, once the database is gone
        report = import_accounts(data)
        assert (report.accounts, report.customs) == (2, 2)
        assert [left.rsplit("/", 1)[1] for left in report.left_out] == [
            "bad.cus: not a customs file", "gone.cus: no such account"]  # fmt: skip
        store = SqlAccounts(open_database(str(data / "dbat.sqlite3")))
        a = store.find("PROBE")
        assert a is not None
        assert (a.user, a.email, a.total, a.rpp, a.level, a.rbank) == ("Probe", "probe<AT>example.com", 4, 40, 1, 2)
        assert a.slots == ["Builder", "Empty", "Empty", "Other", "Empty"]
        assert a.password_any_case and "cret" not in a.password
        for typed, right in (("Se$cret", True), ("SE$CRET", True), ("Se$$cret", False)):
            assert store.passwords.match(a.password, typed, a.password_any_case) is right
        assert store.customs("probe") == ["@Ya belt@n", "a cape"]
        old = store.find("oldone")
        assert old is not None and (old.email, old.total, old.rpp) == ("nothing", 0, -3)
        store.set_password(a, store.passwords.kept("New1"))
        again = store.find("probe")
        assert again is not None and not again.password_any_case
        (data / "dbat.sqlite3").unlink()
        for rest in data.glob("dbat.sqlite3-*"):
            rest.unlink()
    assert _tree(data) == before


def test_import_refuses_a_database_with_accounts(data: Path, capsys: pytest.CaptureFixture[str]) -> None:
    args = [str(data), "--database", str(data / "other.sqlite3")]
    assert main(args) == 0
    said = capsys.readouterr().out
    assert "2 accounts imported, with 2 customs." in said and "example.com" not in said and "cret" not in said
    assert main(args) == 1
    assert "already has accounts" in capsys.readouterr().err
    assert not (data / "dbat.sqlite3").exists()


def test_an_import_that_fails_leaves_no_accounts(data: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dbat import import_accounts as module

    def same_but_probe(a: Account, b: Account) -> bool:
        return a.user != "Probe"

    monkeypatch.setattr(module, "_same", same_but_probe)
    with pytest.raises(ImportFailed, match="Probe didn't come back"):
        import_accounts(data, passwords=lambda p: p)
    assert SqlAccounts(open_database(str(data / "dbat.sqlite3"))).count() == 0
    (data / "user/K-O/oldone.usr").write_text(_PROBE)
    with pytest.raises(ImportFailed, match="someone else"):
        import_accounts(data)


def test_a_resume_tokens_room_becomes_a_place(tmp_path: Path) -> None:
    """0003: the room's number a resume token held is its place, as a Location writes it."""
    from alembic import command
    from alembic.config import Config

    from dbat.database.engine import make_engine

    path = tmp_path / "dbat.sqlite3"
    engine = make_engine(str(path))
    with engine.begin() as connection:
        config = Config()
        config.set_main_option("script_location", str(Path(open_database.__code__.co_filename).parent / "migrations"))
        config.attributes["connection"] = connection
        command.upgrade(config, "0002")
    engine.dispose()
    with sqlite3.connect(path) as raw:
        raw.execute(
            "INSERT INTO accounts (id, key, name, email, password_hash, password_any_case, total, rpp, level, rbank) "
            "VALUES (1, 'probe', 'Probe', '', '', 0, 0, 0, 0, 0)"
        )
        raw.execute(
            "INSERT INTO resume_tokens (account_id, token_hash, character, room, editing) VALUES "
            "(1, 'a', 7, 300, 0), (1, 'b', NULL, NULL, 0)"
        )
    open_database(str(path)).dispose()
    with sqlite3.connect(path) as raw:
        assert raw.execute("SELECT token_hash, place FROM resume_tokens ORDER BY token_hash").fetchall() == [
            ("a", "#R300"),
            ("b", None),
        ]


def test_the_database(tmp_path: Path) -> None:
    path = tmp_path / "dbat.sqlite3"
    engine = open_database(str(path))
    assert path.stat().st_mode & 0o777 == 0o600
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    with engine.connect() as connection:  # the migrations make what tables.py says, and end at HEAD
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, metadata) == []
        assert context.get_current_revision() == HEAD
    engine.dispose()
    with sqlite3.connect(path) as raw:
        raw.execute("UPDATE alembic_version SET version_num = '9999'")  # a newer game's
    with pytest.raises(DatabaseError, match="can't be opened"):
        open_database(str(path))
    path.write_bytes(b"not a database at all, but long enough to be looked at" * 40)
    with pytest.raises(DatabaseError, match="not a database"):
        open_database(str(path))


def test_checkpoints(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("dbat.database.engine._CHECKPOINT_EVERY", 50)
    path = tmp_path / "dbat.sqlite3"
    store = SqlAccounts(open_database(str(path)))
    a = store.create("Probe", "e", "hash")
    assert a is not None
    wal = tmp_path / "dbat.sqlite3-wal"
    sizes: list[int] = []
    for _ in range(8):
        for _ in range(50):
            a.rpp += 1
            store.save(a)
        sizes.append(wal.stat().st_size)
        time.sleep(0.1)  # between the saves of a pass and the next
    assert sizes[-1] < 2 * sizes[0], sizes  # used again from its start, once what it has is in the database file
    store.close()


def test_checkpoints_of_forked_saves(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The harness's cases save in forked processes, each ending before it counts enough commits to bring them in: the
    parent does, before forking the next, once the -wal file has grown (from wherever it was opened)."""
    monkeypatch.setattr("dbat.database.engine._BEFORE_FORK_BYTES", 64 << 10)
    monkeypatch.chdir(tmp_path)
    store = SqlAccounts(open_database("dbat.sqlite3"))
    a = store.create("Probe", "e", "hash")
    assert a is not None
    monkeypatch.chdir("/")
    wal = tmp_path / "dbat.sqlite3-wal"
    sizes: list[int] = []
    for _ in range(40):
        pid = os.fork()
        if pid == 0:
            for _ in range(20):
                a.rpp += 1
                store.save(a)
            os._exit(0)
        os.waitpid(pid, 0)
        sizes.append(wal.stat().st_size)
    assert sizes[-1] < 2 * sizes[0], sizes  # (without: a child's saves more each time)
    assert not (Path("/") / "dbat.sqlite3").exists()
    store.close()


def test_what_goes_with_an_account(tmp_path: Path) -> None:
    engine = open_database(str(tmp_path / "dbat.sqlite3"))
    store = SqlAccounts(engine)
    a = store.create("Probe", "e", "hash")
    assert a is not None
    assert store.create("PROBE", "e", "hash") is None  # there is one
    store.add_custom("Probe", "a cape")

    def token() -> None:
        with engine.begin() as connection:
            connection.execute(refresh_tokens.insert().values(account_id=1, token_hash="x", expires=1))

    def tokens() -> int:
        with engine.begin() as connection:
            return len(connection.execute(select(refresh_tokens)).all())

    token()
    store.set_email(a, "f")
    assert tokens() == 1
    store.set_password(a, "another")
    assert tokens() == 0
    token()
    store.delete("probe")
    assert tokens() == 0 and store.customs("probe") == []
    store.save(a)  # a session still has it
    assert not store.exists("probe")


def test_the_server_wants_the_import(data: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(data)
    g = game_world_create()
    with pytest.raises(DatabaseError, match="import_accounts"):
        server.open_accounts(g, None)
    import_accounts(data, passwords=lambda p: p)
    server.open_accounts(g, None)
    assert g.accounts.exists("probe")


def test_the_server_starts_with_no_accounts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    g = game_world_create()
    accounts = server.open_accounts(g, str(tmp_path / "elsewhere.sqlite3"))
    assert not g.accounts.exists("probe")
    accounts.close()
    assert os.listdir() == ["elsewhere.sqlite3"]  # no -wal or -shm, which a copy of the file would miss


def test_the_harness_brings_no_database() -> None:
    code = (
        "import sys; from dbat.harness import th; from dbat.harness.scene_bindings import game_index; game_index();"
        "sys.exit(any(m.split('.')[0] in ('sqlalchemy', 'alembic') for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
