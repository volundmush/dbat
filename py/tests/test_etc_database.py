"""The rest of etc in the database (the migration's M2c): the clock, the toplist, the bans, the disabled commands, the
house control file, the mail, the auction, the boards, the level tables, the context help, the invalid names and the
logs players write to, as documents by name (dbat/storage/etc_json.py); a file not as the game writes it kept as its
text; dbat.import_state and dbat.export, from files to the database and back."""

from __future__ import annotations

import os
import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

import pytest

from dbat import export, import_state, import_world
from dbat.consts import AdminLevel
from dbat.database.engine import DATABASE_FILE
from dbat.harness import th
from dbat.storage import etc_json
from dbat.storage.boards import create_board, load_board
from dbat.storage.etc import read_time, save_bans, save_mail, save_time
from dbat.storage.reports import add_report, report_lines, report_size
from dbat.structs import BanEntry, GameWorld, MailLetter
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


_ETC = ("etc/time", "etc/plrmail", "etc/badsites", "etc/hcontrol", "etc/levels", "misc/xnames", "misc/bugs",
        "intro/P-T/toplist.itr")  # fmt: skip


def _files(top: Path) -> dict[str, bytes]:
    found = {name: (top / name).read_bytes() for name in _ETC if (top / name).is_file()}
    boards = top / "etc/boards"
    if boards.is_dir():
        found |= {f"etc/boards/{p.name}": p.read_bytes() for p in boards.iterdir()}
    return found


def test_each_kind_is_kept_by_name() -> None:
    clock = etc_json.time_document("".join(f"{n}\n" for n in range(18)) + "300\n#A2:59:399:2\n" + "-1\n" * 5 + "7\n")
    assert (clock.text, clock.began, clock.selfish_meter, clock.shadow_dragon_1, clock.shadow_dragon_2,
            clock.shadow_dragon_3, clock.era_players) == (None, 0, 17, "300", "#A2:59:399:2", None, 7)  # fmt: skip
    bans = etc_json.bans_document("all bad.example 1700000000 Boss\n")
    assert (bans.text, bans.bans[0].kind, bans.bans[0].site, bans.bans[0].banned_by) == (
        None, "all", "bad.example", "Boss")  # fmt: skip
    house = (f"{etc_json.house_control_text(etc_json.HouseControlDocument())}#300\nAtrium: 301\nExit: 0\nBuilt: 5\n"
             "Mode: 0\nOwner: 3\nPaid: 6\nBits: 3\nBuiltBy: 3\nGuests: 4 9\n")  # fmt: skip
    houses = etc_json.house_control_document(house)
    h = houses.houses[0]
    assert (houses.text, h.exit, h.mode, h.flags, h.guests) == (None, "north", "private", ["noguests", "free"], [4, 9])
    letter = "Hello,\nthere: ü\n"
    mail = etc_json.mail_document(f"# dbat plrmail 2\n#3 4 5 {len(letter.encode()):d}\n{letter}\n")
    assert (mail.text, mail.letters[0].body) == (None, letter)
    board = etc_json.board_document(3099, "Board File\n1 2 3 1 2\n#1\nBoss\n10\nNews\nIt's out.\n~\nS0 alpha 10\n", 9)
    assert (board.text, board.messages[0].body, board.readers[0].reader) == (None, "It's out.\n", "alpha")
    help_ = etc_json.context_help_document("#001 * CONTEXT_OEDIT_MAIN_MENU\nThe menu.\n~\n")
    assert (help_.text, help_.entries[0].context) == (None, "oedit_main_menu")


def test_a_file_not_as_the_game_writes_it_is_kept_whole() -> None:
    for text in ("all  two-spaces 1 Boss\n", "no site\n", "nonsense ban 1 Boss"):
        assert etc_json.bans_document(text).text == text
        assert etc_json.bans_text(etc_json.bans_document(text)) == text
    hand = "#1\nContext help 1.~\n"  # no "* CONTEXT_" note
    assert etc_json.context_help_document(hand).text == hand
    odd = "# dbat hcontrol 2\n#300\nAtrium: 301\nExit: -20516\nBuilt: 5\nMode: 3\nOwner: 3\nPaid: 6\nBits: 0\n" \
          "BuiltBy: 3\nGuests:\n"  # fmt: skip
    kept = etc_json.house_control_document(odd)
    assert (kept.text, kept.houses[0].exit) == (None, "-20516")  # a way out naming no direction: its number
    assert etc_json.house_control_text(kept) == odd


def test_the_game_keeps_etc_in_the_database(world: GameWorld) -> None:
    g = world
    save_time(g, g.time_info)
    began = read_time(g, -1)
    assert began != -1 and cast("Any", g.world_store.all("time")[0]).text is None
    g.ban_list[:] = [BanEntry(site="bad.example", name="Boss", date=1_700_000_000)]
    save_bans(g)
    g.mail = [MailLetter(to=3, from_=4, time=5, text="Hi.\n")]
    assert save_mail(g)
    assert cast("etc_json.MailDocument", g.world_store.all("mail")[0]).letters[0].body == "Hi.\n"
    board = nn(create_board(g, obj_vnum(3099)))
    assert load_board(g, board.vnum) is not None
    # a log: a missing one is empty, and takes entries
    assert report_size(g, "bugs") == 0 and report_lines(g, "bugs", 5) is None
    assert add_report(g, "bugs", "one\n") and add_report(g, "bugs", "two\n")
    assert (report_size(g, "bugs"), report_lines(g, "bugs", 1)) == (8, "two\r\n")


def test_a_bug_report_goes_in_its_log(world: GameWorld) -> None:
    ch = th.th_player(world, "Alpha", AdminLevel.MORTAL)
    th.th_take_output(ch)
    th.th_type(ch, "bug the door sticks")
    assert "Okay.  Thanks!" in th.th_output(ch)
    entry = nn(report_lines(world, "bugs", 50))
    assert "the door sticks" in entry


def test_etc_comes_back_from_the_database_as_its_files(world: GameWorld, tmp_path: Path) -> None:
    g = world
    g.ban_list[:] = [BanEntry(site="bad.example", name="Boss", date=1_700_000_000)]
    save_bans(g)
    g.mail = [MailLetter(to=3, from_=4, time=5, text="Hi.\n")]
    save_mail(g)
    create_board(g, obj_vnum(3099))
    add_report(g, "bugs", "one\n")
    save_time(g, g.time_info)
    th.th_world_files(g)
    exported = _files(Path.cwd())
    assert {"etc/time", "etc/plrmail", "etc/badsites", "etc/levels", "misc/bugs", "etc/boards/3099"} <= set(exported)
    saved_at = cast("etc_json.BoardDocument", g.world_store.get("boards", 3099)).saved_at
    assert int(os.path.getmtime("etc/boards/3099")) == saved_at  # (as the week without an object counts)
    copy = tmp_path / "copy"
    shutil.copytree(Path.cwd(), copy, ignore=shutil.ignore_patterns(f"{DATABASE_FILE}*"))
    import_world.import_world(copy)
    counts = import_state.import_state(copy)
    assert counts["boards"] == 1 and counts["mail"] == 1 and counts["reports"] == 1
    with sqlite3.connect(copy / DATABASE_FILE) as raw:
        assert raw.execute("PRAGMA foreign_key_check").fetchall() == []
        assert raw.execute("SELECT site, banned_by FROM bans").fetchall() == [("bad.example", "Boss")]
        assert raw.execute("SELECT count(*) FROM level_classes").fetchone() == (31,)
    out = tmp_path / "out"
    export.export_world(copy / DATABASE_FILE, out)
    assert _files(out) == exported
