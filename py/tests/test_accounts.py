"""The account store (dbat/net/accounts.py), in files (harness/file_accounts.py) and in the database
(database/accounts.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

from dbat.database.accounts import SqlAccounts
from dbat.database.engine import open_database
from dbat.entities.game_world import game_world_create
from dbat.harness.file_accounts import FileAccounts
from dbat.net.accounts import (
    CUSTOMS_HEADING,
    MAX_REFRESH_TOKENS,
    Account,
    AccountStore,
    ResumePoint,
    customs_shown,
    reward_offline_user,
)
from dbat.vnum import room_vnum


@pytest.fixture(params=["files", "sql"])
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> AccountStore:
    monkeypatch.chdir(tmp_path)
    if request.param == "sql":
        return SqlAccounts(open_database("dbat.sqlite3"))
    (tmp_path / "user/P-T").mkdir(parents=True)
    return FileAccounts()


def _made(store: AccountStore) -> Account:
    made = store.create("probe", "probe<AT>example.com", "Pa55word1")
    assert made is not None
    return made


def _found(store: AccountStore) -> Account:
    found = store.find("PROBE")
    assert found is not None
    return found


def test_create(store: AccountStore) -> None:
    assert not store.exists("probe")
    assert store.find("probe") is None
    made = _made(store)
    assert store.exists("probe") and store.exists("PROBE")
    found = _found(store)
    for a in (made, found):
        assert (a.user, a.email, a.total, a.rpp, a.level, a.rbank) == ("Probe", "probe<AT>example.com", 3, 0, 0, 0)
        assert a.slots == ["Empty"] * 5


def test_save(store: AccountStore) -> None:
    a = _made(store)
    a.slots[1] = "Builder"
    a.total, a.rpp, a.level, a.rbank = 4, 7, 1, 2
    store.save(a)
    found = _found(store)
    assert found.slots == ["Empty", "Builder", "Empty", "Empty", "Empty"]
    assert (found.total, found.rpp, found.level, found.rbank) == (4, 7, 1, 2)


def test_an_old_copy_keeps_a_new_password_and_email(store: AccountStore) -> None:
    old = _made(store)
    new = _found(store)
    store.set_password(new, "Another1")
    store.set_email(new, "new<AT>example.com")
    old.rpp = 5
    store.save(old)
    found = _found(store)
    assert (found.password, found.email, found.rpp) == (new.password, "new<AT>example.com", 5)


def test_save_with_no_name(store: AccountStore) -> None:
    store.save(Account())
    assert not store.exists("")


def test_delete(store: AccountStore) -> None:
    _made(store)
    assert store.delete("Probe")
    assert store.find("probe") is None
    assert not store.delete("")


def test_customs(store: AccountStore) -> None:
    a = _made(store)
    store.prepare_customs(a)
    assert store.customs("probe") == []
    store.add_custom("Probe", "@Ya gold belt@n")
    store.add_custom("Probe", "a red cape")
    assert store.customs("probe") == ["@Ya gold belt@n", "a red cape"]
    g = game_world_create()
    g.accounts = store
    assert customs_shown(g, "Probe") == f"{CUSTOMS_HEADING}\n@Ya gold belt@n\na red cape\n"


def test_reward(store: AccountStore) -> None:
    g = game_world_create()
    g.accounts = store
    _made(store)
    reward_offline_user(g, "probe", 10)
    reward_offline_user(g, "probe", -11)  # it would go below 0
    reward_offline_user(g, "nobody", 10)
    assert _found(store).rpp == 10


def test_resume_tokens(store: AccountStore) -> None:
    a = _made(store)
    at_menu, playing = ResumePoint("Probe"), ResumePoint("Probe", 7, room_vnum(300), True)
    store.add_resume_token("menu", at_menu)
    assert store.use_resume_token("menu", 10**9) == at_menu  # (it doesn't expire while its session is there)
    assert store.use_resume_token("menu", 0) is None  # but is good once
    store.add_resume_token("lost", at_menu)
    store.move_resume_token("lost", playing)
    store.expire_resume_token("lost", 100)
    store.start_resume_clock(50, 350, set())
    assert store.use_resume_token("lost", 99) == playing
    for token in ("late", "here", "away", "gone"):
        store.add_resume_token(token, playing)
    store.expire_resume_token("late", 100)
    store.end_resume_token("gone")
    store.start_resume_clock(100, 400, {"here"})
    assert store.use_resume_token("late", 50) is None
    assert store.use_resume_token("here", 400) == playing
    assert store.use_resume_token("away", 400) is None
    assert store.use_resume_token("gone", 0) is None
    endings = (lambda: store.set_password(a, "Another1"), lambda: store.end_resume_tokens("PROBE"),
               lambda: store.delete("Probe"))  # fmt: skip
    for end in endings:
        store.add_resume_token("one", playing)
        end()
        assert store.use_resume_token("one", 0) is None


def test_refresh_tokens(store: AccountStore) -> None:
    a = _made(store)
    for n in range(MAX_REFRESH_TOKENS + 1):
        store.add_refresh_token("probe", f"hash{n}", 100)
    store.add_refresh_token("nobody", "theirs", 100)
    assert store.refresh_token_owner("hash0", 50) is None  # it has only its newest
    assert store.refresh_token_owner("hash1", 99) == "Probe"
    assert store.refresh_token_owner("hash1", 100) is None
    store.end_refresh_token("hash1")
    store.end_refresh_token("hash1")
    assert store.refresh_token_owner("hash1", 50) is None
    store.set_password(a, "Another1")
    assert store.refresh_token_owner("hash2", 50) is None
    store.add_refresh_token("Probe", "last", 100)
    store.delete("Probe")
    assert store.refresh_token_owner("last", 50) is None
