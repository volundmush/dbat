"""A telnet client's link (harness/telnet_link.py, PORT_HISTORY.md §8.23), where the login driver's journeys don't
reach: what goes past the queue, and a client refused. The rest of it is the references'."""

from __future__ import annotations

import os
import socket
import sys
from collections.abc import Iterator

import pytest

from dbat.consts import MAX_INPUT_LENGTH, AdminLevel, PrefFlag
from dbat.entities.flags import set_flag
from dbat.entities.game_world import game_world_create
from dbat.harness import th
from dbat.harness.telnet_link import TelnetLink
from dbat.harness.transport import SocketTransport
from dbat.net.connection import admit
from dbat.net.link import ReadResult
from dbat.net.session import GameSession
from dbat.util.log import set_logfile


@pytest.fixture
def client() -> Iterator[tuple[GameSession, int]]:
    """A session over a socket, its greeting read, and the client's end"""
    g = game_world_create()
    g.config_info.operation.max_playing = 1
    d, peer = th.th_connect(g)
    assert d is not None
    d.flush()
    os.read(peer, 65536)
    yield d, peer
    d.close()
    os.close(peer)


def test_a_line_cut_is_shown_as_typed(client: tuple[GameSession, int]) -> None:
    d, peer = client
    os.write(peer, b"@R@@" + b"$" * 9000 + b"\r\n")  # each $ is doubled
    assert d.read() is ReadResult.LINES
    kept = "@R@@" + "$$" * ((MAX_INPUT_LENGTH - 2 - 4) // 2)
    assert os.read(peer, 65536).decode() == f"Line too long.  Truncated to:\r\n{kept}\r\n"
    assert [line.text for line in d.commands.lines] == [kept]


def test_lines_and_what_waits(client: tuple[GameSession, int]) -> None:
    d, peer = client
    os.write(peer, b"one\r\n\r\ntwo\n\rth")
    assert d.read() is ReadResult.LINES
    assert [line.text for line in d.commands.lines] == ["one", "two"]
    assert d.read() is ReadResult.WAITING
    os.write(peer, b"ree\n")
    assert d.read() is ReadResult.LINES
    assert [line.text for line in d.commands.lines] == ["one", "two", "three"]


def test_refused_when_full(client: tuple[GameSession, int]) -> None:
    d, _ = client
    refused, peer = th.th_connect(d.world)
    assert (refused, peer) == (None, -1)


def test_refuse_says_why_and_closes() -> None:
    class Wire:
        sent = b""
        closed = False
        handle = None

        def send(self, data: bytes):
            from dbat.harness.transport import IoResult, IoStatus

            self.sent += data
            return IoResult(IoStatus.done, bytes=len(data))

        def receive(self, most: int):
            raise AssertionError

        def close(self) -> None:
            self.closed = True

    g = game_world_create()
    wire = Wire()
    assert admit(g, TelnetLink(wire), "example.org") is None  # max_playing is 0
    assert wire.sent.startswith(b"Sorry, ") and wire.closed


def test_an_at_sign_said_while_playing_is_kept() -> None:
    """The colours of what's queued are worked out once, not again as it's sent"""
    g = th.th_boot_at(1_800_000_000)
    try:
        ch = th.th_player(g, "Speaker", AdminLevel.MORTAL)
        d = ch.desc
        assert d is not None
        for colour, shown in ((True, "\x1b[1;31mred@ @R"), (False, "red@ @R")):
            ours, theirs = socket.socketpair()
            ours.setblocking(False)
            th.th_telnet(d).transport = SocketTransport(ours.detach())
            set_flag(ch, PrefFlag.COLOR, colour)
            d.send("@Rred@@ @@R")
            d.flush()
            assert shown in theirs.recv(65536).decode()
            theirs.close()
            d.link.close(d, "quit")
    finally:
        th.th_shutdown(g)
        set_logfile(sys.stderr)  # the log th wrote to is closed
