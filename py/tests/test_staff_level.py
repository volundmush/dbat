"""Setting an account's staff level from the command line (dbat.staff_level), for the first Implementor."""

from __future__ import annotations

from pathlib import Path

import pytest

from dbat.consts import AdminLevel
from dbat.database.accounts import SqlAccounts
from dbat.database.changes import SqlChanges
from dbat.database.engine import DATABASE_FILE, open_database
from dbat.staff_level import WHO, main, read_level
from dbat.util.asserts import nn


def test_levels_by_name_or_number() -> None:
    assert read_level("implementor") is AdminLevel.IMPLEMENTOR
    assert read_level("Greater god") is AdminLevel.GREATER_GOD
    assert read_level("2") is AdminLevel.BUILDER
    assert read_level("7") is None
    assert read_level("emperor") is None


def test_setting_the_first_implementor(tmp_path: Path, capsys: pytest.CaptureFixture[str],
                                       monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    monkeypatch.chdir(tmp_path)  # (no dbat.toml here)
    engine = open_database(str(tmp_path / DATABASE_FILE))
    accounts = SqlAccounts(engine)
    accounts.create("Owner", "x<AT>example.com", accounts.passwords.kept("Pa55$word1"))
    engine.dispose()

    assert main([str(tmp_path), "owner", "implementor"]) == 0
    assert capsys.readouterr().out == "Owner's staff level is now implementor (6); it was not set.\n"
    assert main([str(tmp_path), "Owner", "emperor"]) == 1
    assert "one of mortal (0)" in capsys.readouterr().err
    assert main([str(tmp_path), "Nobody", "builder"]) == 1
    assert "no account 'Nobody'" in capsys.readouterr().err

    engine = open_database(str(tmp_path / DATABASE_FILE))
    try:
        assert nn(SqlAccounts(engine).find("Owner")).superuser_level is AdminLevel.IMPLEMENTOR
        (change,) = SqlChanges(engine).history()
        assert (change.account, change.kind, change.key, change.after) == (
            WHO,
            "account",
            "Owner",
            '{"superuser_level": 6}',
        )
    finally:
        engine.dispose()
