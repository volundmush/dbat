"""Script UIDs (PORT_HISTORY.md §8.9): #C305, #O1300005 and #R300 say what they name, written as a place is; the C++'s
} forms aren't read; %x.id%'s bare number still is, by its range."""

from __future__ import annotations

from dbat.consts import MOB_ID_BASE, OBJ_ID_BASE, ROOM_ID_BASE
from dbat.dg.uids import Uid, UidKind, character_uid, object_uid, room_uid
from dbat.vnum import room_vnum

C, OB, R = UidKind.CHARACTER, UidKind.OBJECT, UidKind.ROOM


def test_text() -> None:
    assert character_uid(305) == "#C305"
    assert object_uid(OBJ_ID_BASE + 5) == "#O1300005"
    assert room_uid(room_vnum(300)) == "#R300"
    assert room_uid(None) == "#R0"  # the void's


def test_parse_new() -> None:
    assert Uid.parse("#C305") == Uid(C, 305)
    assert Uid.parse("#O1300005") == Uid(OB, 1300005)
    assert Uid.parse("#R300") == Uid(R, 300)
    assert Uid.parse("#c305") == Uid(C, 305)  # a command's argument may come lowercased
    assert Uid.parse(str(Uid(C, MOB_ID_BASE + 7))) == Uid(C, MOB_ID_BASE + 7)


def test_parse_old() -> None:
    """The C++'s forms, } and a bare number, and # with only a number, name nothing."""
    for text in ("}305", "}C305", f"}}{ROOM_ID_BASE + 300}", "}", "#305", "#", "#12"):
        assert Uid.parse(text) is None, text


def test_bare() -> None:
    """%x.id%'s number, as remote, rdelete, attach, detach and makeuid read it."""
    assert Uid.parse("305") is None
    assert Uid.parse("305", bare=True) == Uid(C, 305)
    assert Uid.parse(str(ROOM_ID_BASE + 300), bare=True) == Uid(R, 300)
    assert Uid.parse("#O1300005", bare=True) == Uid(OB, 1300005)
    assert Uid.parse("0", bare=True) is None
    assert Uid.parse("-3", bare=True) is None
    assert Uid.parse("bob", bare=True) is None
