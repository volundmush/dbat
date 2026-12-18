"""Logging in and playing through the Portal (dbat/portal, PORT_HISTORY.md §8.26): the real driver and web port, the
Portal on its own event loop, and telnet clients over real sockets."""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

import httpx
import pytest
import uvloop
from serving import TelnetClient
from test_rest import PASSWORD, Site, site

from dbat.consts import Ban
from dbat.net.session import GameSession
from dbat.portal import login, session
from dbat.portal.__main__ import Portal
from dbat.portal.settings import PortalSettings
from dbat.structs import BanEntry

__all__ = ["site"]

NEGOTIATION = re.compile(rb"\xff(?:[\xfb-\xfe].|\xfa.*?\xff\xf0|[\xef\xf9])", re.DOTALL)
DO_ECHO, WILL_ECHO, WONT_ECHO = b"\xff\xfd\x01", b"\xff\xfb\x01", b"\xff\xfc\x01"


class Player:
    """A telnet client of the Portal's"""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.reader, self.writer = reader, writer
        self.raw = b""  # all that has come
        self.seen = 0  # how much of it has been read

    async def read(self, until: str, wait: float = 5.0) -> str:
        """What comes, up to until, with no telnet commands in it"""
        try:
            async with asyncio.timeout(wait):
                while until.encode() not in self.raw[self.seen :]:
                    got = await self.reader.read(65536)
                    assert got, f"no {until!r} in {self.raw[self.seen :]!r}, and the end"
                    self.raw += got
        except TimeoutError:
            raise AssertionError(f"no {until!r} in {self.raw[self.seen :]!r}") from None
        end = self.raw.index(until.encode(), self.seen) + len(until)
        said, self.seen = self.raw[self.seen : end], end
        return NEGOTIATION.sub(b"", said).decode()

    async def rest(self) -> str:
        async with asyncio.timeout(5):
            while got := await self.reader.read(65536):
                self.raw += got
        said, self.seen = self.raw[self.seen :], len(self.raw)
        return NEGOTIATION.sub(b"", said).decode()

    async def say(self, line: str, until: str) -> str:
        self.writer.write(line.encode() + b"\r\n")
        return await self.read(until)

    async def log_in(self) -> None:
        await self.read("Enter Username")
        for line, until in (("Probe", "Password: "), (PASSWORD, "Make your choice"), ("1", "Press Return"),
                            ("", "Make your choice"), ("1", "TNL: ")):  # fmt: skip
            await self.say(line, until)


type Talk = Callable[[Portal, Callable[..., Awaitable[Player]]], Awaitable[None]]


def _through(site: Site, talk: Talk, trusted: str | None = "127.0.0.1") -> None:
    """talk, with the Portal in front of the game; its connect() may be told the address to connect from"""
    site.trusted = trusted

    def client(c: httpx.Client) -> None:
        async def run() -> None:
            url = f"http://127.0.0.1:{c.base_url.port}"
            portal = Portal(PortalSettings.model_construct(port=0, bind_ip="127.0.0.1", server_url=url))
            players: list[Player] = []

            async def connect(address: str = "127.0.0.1") -> Player:
                players.append(
                    Player(*await asyncio.open_connection("127.0.0.1", portal.port, local_addr=(address, 0)))
                )
                return players[-1]

            await portal.open()
            try:
                async with asyncio.timeout(60):
                    await talk(portal, connect)
            finally:
                await portal.close()
                for player in players:
                    player.writer.close()

        asyncio.run(run(), loop_factory=uvloop.new_event_loop)

    site.serve(client)


def _sessions(site: Site) -> list[GameSession]:
    return list(site.served.g.each_connection())


def test_logging_in_and_playing(site: Site) -> None:
    async def talk(portal: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        one = await connect("127.0.0.5")
        one.writer.write(b"\xff\xfb\x1f\xff\xfa\x1f\0\x84\0\x2b\xff\xf0")  # a window of 132 by 43
        await one.log_in()
        assert "You say, '" in await one.say("say hello there", "hello there")
        [d] = _sessions(site)
        assert d.host == "127.0.0.5"
        assert (getattr(d.link, "width", None), getattr(d.link, "height", None)) == (132, 43)
        assert getattr(d.link, "client", None) == "dbat.portal"
        one.writer.write(b"\xff\xfa\x1f\0\x50\0\x18\xff\xf0")
        await one.say("say smaller", "smaller")
        assert (getattr(d.link, "width", None), getattr(d.link, "height", None)) == (80, 24)
        await one.say("say @Rred", "You say, 'red'")  # (this character has colour off)
        # an account's other session is closed, whichever way it came
        two = await connect("127.0.0.6")
        await two.read("Enter Username")
        await two.say("Probe", "Password: ")
        await two.say(PASSWORD, "Make your choice")
        assert "usurped by someone" in await one.rest()
        await two.say("Q", "")
        await two.rest()
        assert portal.listener.clients == []

    _through(site, talk)
    assert site.rows("refresh_tokens") == []


def test_as_telnet_has_it(site: Site) -> None:
    """The same typed at the game's own telnet and at the Portal is answered alike"""
    script = (
        ("Enter Username", None), ("Username?", ""), ("Username?", "pr0be"), ("Yes or no", "Newa"),
        ("Yes or no", "what"), ("Enter Username", "no"), ("Password: ", "probe"), ("username)", ""),
        ("Username?", "return"), ("Password: ", "Probe"), ("username)", "wrong"), ("Username?", "RETURN"),
        ("Yes or no", "Newa"), ("example given", "y"), ("Email?", ""), ("Email?", "no address"),
        ("Password: ", "me@example.com"), ("Password?", ""), ("Password?", "two words"),
        ("Make your choice", "Se$cret1"), ("", "Q"),
    )  # fmt: skip
    had: list[str] = []

    async def talk(portal: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        telnet = Player(*await asyncio.open_connection("127.0.0.1", site.served.port))
        for player, name in ((telnet, "Newa"), (await connect(), "Newb")):
            for until, line in script:
                if line is None:
                    await player.read(until)
                else:
                    await player.say(line.replace("Newa", name), until)
                await asyncio.sleep(0.15)
            await player.rest()
            had.append(NEGOTIATION.sub(b"", player.raw).decode().replace(name, "Newa"))
        telnet.writer.close()

    _through(site, talk)
    # (the game shows the email as it keeps it)
    one, other = (said.replace("<AT>", "@").splitlines() for said in had)
    assert one == other
    assert "have been fully saved" in had[0]


def test_the_password_is_hidden(site: Site) -> None:
    async def talk(_: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        one = await connect()
        await one.read("Enter Username")
        assert WILL_ECHO not in one.raw
        await one.say("Probe", "Password: ")
        await asyncio.sleep(0.1)
        one.writer.write(DO_ECHO)
        await one.say(PASSWORD, "Make your choice")
        assert one.raw.count(WILL_ECHO) == 1 and one.raw.index(WILL_ECHO) < one.raw.index(WONT_ECHO)

    _through(site, talk)


def test_wrong_passwords(site: Site) -> None:
    async def talk(_: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        one = await connect("127.0.0.7")
        await one.read("Enter Username")
        await one.say("Probe", "Password: ")
        for _try in range(2):
            await one.say("wrong", "Password or Return?")
        one.writer.write(b"wrong\r\n")
        assert "Too many wrong passwords" in await one.rest()
        for address, text in (("127.0.0.7", "Too many attempts"), ("127.0.0.8", "Password is wrong")):
            for _try in range(8):
                again = await connect(address)
                await again.read("Enter Username")
                await again.say("Probe", "Password: ")
                said = await again.say("wrong", "\n")
                if text in said + (await again.read("\n")):
                    break
            else:
                pytest.fail(f"{address} was never told {text}")

    _through(site, talk)
    assert "BAD PASSWORD from [127.0.0.7]" in site.served.log()


def test_the_rules_are_the_games(site: Site) -> None:
    async def talk(_: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        site.served.g.ban_list += [BanEntry(site="127.0.0.9", type=Ban.ALL)]
        assert "You have been banned" in await (await connect("127.0.0.9")).rest()
        site.served.g.circle_restrict = 101
        for name in ("Probe", "Newone"):
            one = await connect()
            await one.read("Enter Username")
            if name == "Probe":
                await one.say(name, "Password: ")
                one.writer.write(PASSWORD.encode() + b"\r\n")
            else:
                one.writer.write(name.encode() + b"\r\n")
            assert "locked for mortals" in await one.rest()

    _through(site, talk)


def test_one_left_idle(site: Site, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(login, "IDLE", 0.3)

    async def talk(_: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        said = await (await connect()).rest()
        assert "due to inactivity" in said and said.endswith("Timed out... goodbye.\r\n")

    _through(site, talk)


def test_a_client_that_hangs_up(site: Site) -> None:
    async def talk(portal: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        one, two = await connect(), await connect()
        await one.log_in()
        await two.read("Enter Username")
        [d] = _sessions(site)
        body = d.character
        assert body is not None
        for player in (one, two):
            player.writer.close()
        while portal.listener.clients or _sessions(site):
            await asyncio.sleep(0.05)
        assert body.desc is None and body.location.vnum is not None  # left in the game, as any is

    _through(site, talk)


class _Between:
    """A relay to the game's web port, which may be cut: every connection lost, and new ones refused"""

    def __init__(self, to: int) -> None:
        self.to = to
        self.port = 0
        self.server: asyncio.Server | None = None
        self.ways: set[asyncio.StreamWriter] = set()

    async def _relay(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        there, back = await asyncio.open_connection("127.0.0.1", self.to)
        self.ways |= {writer, back}

        async def copy(a: asyncio.StreamReader, b: asyncio.StreamWriter) -> None:
            with contextlib.suppress(OSError):
                while data := await a.read(65536):
                    b.write(data)
            b.close()

        await asyncio.gather(copy(reader, back), copy(there, writer))
        self.ways -= {writer, back}

    async def restore(self) -> None:
        self.server = await asyncio.start_server(self._relay, "127.0.0.1", self.port)
        self.port = self.server.sockets[0].getsockname()[1]

    def cut(self) -> None:
        assert self.server is not None
        self.server.close()
        for way in self.ways:
            way.transport.abort()


async def _put_between(site: Site, portal: Portal) -> _Between:
    between = _Between(int(portal.game.url.rpartition(":")[2]))
    await between.restore()
    await portal.game.close()
    portal.game = type(portal.game)(f"http://127.0.0.1:{between.port}")
    return between


@pytest.fixture
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    """It tries again often"""
    monkeypatch.setattr(session, "RETRY", (0.1, 0.2))


@pytest.mark.usefixtures("quick")
def test_the_player_stays_when_the_game_goes(site: Site) -> None:
    async def talk(portal: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        between = await _put_between(site, portal)
        one = await connect()
        await one.log_in()
        [d] = _sessions(site)
        body = d.character
        for again in range(2):  # (the token is a new one each time)
            between.cut()
            await one.read("The world shimmers")
            one.writer.write(b"".join(b"say held %d\r\n" % n for n in range(21)))
            await one.read("Only 20 commands can wait")
            await asyncio.sleep(0.3)
            await between.restore()
            for n in range(20):
                await one.read(f"You say, 'held {n}'", 10)
            assert "held 20" not in await one.say(f"say after it {again}", f"after it {again}")
            [d] = _sessions(site)
            assert d.character is body
        assert "Enter Username" not in one.raw.decode("latin-1").split("The world shimmers", 1)[1]

    _through(site, talk)


@pytest.mark.usefixtures("quick")
def test_at_a_menu_nothing_typed_waits(site: Site) -> None:
    async def talk(portal: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        between = await _put_between(site, portal)
        one = await connect()
        await one.read("Enter Username")
        await one.say("Probe", "Password: ")
        await one.say(PASSWORD, "Make your choice")
        between.cut()
        await one.read("The world shimmers")
        await one.say("Q", "isn't back yet")
        await between.restore()
        await one.read("Make your choice")
        await one.say("1", "Press Return")

    _through(site, talk)


@pytest.mark.usefixtures("quick")
def test_a_session_that_cant_be_taken_up(site: Site) -> None:
    """The player is told, and logs in again, over the same connection"""

    async def talk(portal: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        between = await _put_between(site, portal)
        one = await connect()
        await one.log_in()
        between.cut()
        await one.read("The world shimmers")
        with sqlite3.connect(site.database) as db:
            db.execute("delete from resume_tokens")
        await between.restore()
        assert "can't be taken up again" in await one.read("Enter Username")
        await one.say("Probe", "Password: ")
        await one.say(PASSWORD, "Make your choice")
        await one.say("1", "Press Return")

    _through(site, talk)


@pytest.mark.usefixtures("quick")
def test_the_game_is_away_too_long(site: Site) -> None:
    async def talk(portal: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        between = await _put_between(site, portal)
        one, two = await connect(), await connect()
        await one.log_in()
        await two.read("Enter Username")
        between.cut()
        await two.say("Probe", "isn't running just now")  # in the middle of logging in
        portal.settings.hold_time = 1
        late = await connect()
        assert (await late.rest()).endswith("isn't coming back soon. Please try again later.\r\n")
        await between.restore()
        assert "Welcome to Dragonball" in await two.read("Enter Username")  # it starts over
        await one.read("TNL: ")

    _through(site, talk)


@pytest.mark.usefixtures("quick")
def test_told_not_to_wait(site: Site) -> None:
    """shutdown die: the game won't be back, so no one is kept"""

    async def talk(_: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        one = await connect()
        await one.log_in()
        site.served.g.staying_down = True
        os.kill(os.getpid(), signal.SIGTERM)
        said = await one.rest()
        assert said.endswith("The game has closed. Please try again later.\r\n") and "shimmers" not in said

    _through(site, talk)


@pytest.mark.parametrize("trusted", ["127.0.0.1", None])
def test_whether_the_game_believes_it(site: Site, trusted: str | None, capfd: pytest.CaptureFixture[str]) -> None:
    async def talk(portal: Portal, _: Callable[..., Awaitable[Player]]) -> None:
        assert await portal.game.believes_us() is (trusted is not None)
        await asyncio.sleep(0.3)

    _through(site, talk, trusted)
    assert ("doesn't believe where" in site.served.log()) is (trusted is None)


def test_the_process(site: Site, tmp_path: Path) -> None:
    """python -m dbat.portal: its settings, its log, a player, and a SIGTERM"""
    site.trusted = "127.0.0.1"
    with socket.create_server(("127.0.0.1", 0)) as s:
        port = s.getsockname()[1]
    codes: list[int] = []

    def client(c: httpx.Client) -> None:
        env = os.environ | {
            "DBAT_PORTAL_PORT": str(port), "DBAT_PORTAL_BIND_IP": "127.0.0.1",
            "DBAT_PORTAL_SERVER_URL": f"http://127.0.0.1:{c.base_url.port}",
            "DBAT_PORTAL_LOG_FILE": str(tmp_path / "portal.log"),
        }  # fmt: skip
        portal = subprocess.Popen([sys.executable, "-P", "-m", "dbat.portal"], env=env, cwd=tmp_path)
        try:
            for _ in range(100):
                try:
                    player = TelnetClient(port)
                    break
                except ConnectionRefusedError:
                    time.sleep(0.1)
            else:
                pytest.fail("it never listened")
            for line in ("Probe", PASSWORD, "1", "", "1"):
                player.say(line, 0.6)
            assert "You say, '" in player.say("say by the process", 3, "process")
            portal.send_signal(signal.SIGTERM)
            assert "closing for maintenance" in player.read(3, "in a minute")
            codes.append(portal.wait(10))
        finally:
            portal.kill()

    site.serve(client)
    assert codes == [0]
    log = (tmp_path / "portal.log").read_text()
    assert "the game server is there" in log and "Portal: closing." in log
    assert "SYSERR" not in log and "Probe" not in log


def test_it_wont_start_on_bad_settings(tmp_path: Path) -> None:
    """(Without a game served here, which would take the process's exit code for itself)"""
    bad = subprocess.run(
        [sys.executable, "-P", "-m", "dbat.portal"], env=os.environ | {"DBAT_PORTAL_PORT": "none"}, cwd=tmp_path,
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert bad.returncode == 2 and "The Portal can't start" in bad.stderr
