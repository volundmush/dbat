"""Boards' messages, bans and assemblies: lists of what there is."""

from __future__ import annotations

from dbat.consts import AssemblyType, Ban
from dbat.entities.assemblies import assemblyCreate, assemblyDestroy
from dbat.structs import GameWorld, ban_list_element, board_info, board_msg, house_control_rec
from dbat.systems.bans import isbanned
from dbat.systems.boards import _nth_message  # pyright: ignore[reportPrivateUsage]
from dbat.vnum import obj_vnum, room_vnum


def test_messages_are_numbered_from_either_end() -> None:
    board = board_info(messages=[board_msg(subject=s) for s in ("new", "mid", "old")])

    def subject(n: int, oldest: bool) -> str | None:
        msg = _nth_message(board, n, oldest)
        return msg.subject if msg is not None else None

    assert [subject(n, False) for n in range(-1, 5)] == [None, None, "new", "mid", "old", None]
    assert [subject(n, True) for n in range(-1, 5)] == [None, None, "old", "mid", "new", None]
    assert _nth_message(board_info(), 1, True) is None


def test_the_newest_board_is_found_first() -> None:
    g = GameWorld()
    first, second = board_info(vnum=obj_vnum(3)), board_info(vnum=obj_vnum(3))
    g.bboards += [first, second]
    assert g.board(obj_vnum(3)) is first and g.board(obj_vnum(4)) is None


def test_the_strongest_ban_counts() -> None:
    g = GameWorld()
    assert isbanned(g, "a.example.com") is Ban.NONE
    g.ban_list += [ban_list_element(site="example", type=Ban.NEW), ban_list_element(site="a.ex", type=Ban.ALL)]
    assert isbanned(g, "A.Example.com") is Ban.ALL and isbanned(g, "b.example.com") is Ban.NEW


def test_assemblies_stay_in_vnum_order() -> None:
    g = GameWorld()
    for n in (20, 10, 30, 5, 25, 1, 40):  # (one below the first of two or more once went in the wrong place)
        assert assemblyCreate(g, obj_vnum(n), AssemblyType.MAKE)
    assert not assemblyCreate(g, obj_vnum(5), AssemblyType.MAKE) and not assemblyCreate(
        g, obj_vnum(-1), AssemblyType.MAKE
    )
    assert [a.lVnum.value for a in g.assemblies] == [1, 5, 10, 20, 25, 30, 40]
    assert assemblyDestroy(g, obj_vnum(20)) and g.assembly(obj_vnum(20)) is None
    found = g.assembly(obj_vnum(25))
    assert found is not None and found.lVnum == obj_vnum(25)


def test_houses() -> None:
    g = GameWorld()
    h = house_control_rec(vnum=room_vnum(5))
    g.houses.append(h)
    assert g.house(room_vnum(5)) is h and g.house(room_vnum(6)) is None
