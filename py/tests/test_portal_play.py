"""Logging in and playing through the Portal (dbat/portal, PYTHON_PORT.md §6.2): the real driver and web port, the
Portal on its own event loop, and telnet clients over real sockets."""

from __future__ import annotations

import asyncio
import os
import re
import signal
import socket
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
from dbat.portal import login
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
        assert body.desc is None and body.in_room is not None  # left in the game, as any is

    _through(site, talk)


def test_the_game_is_away(site: Site) -> None:
    async def talk(portal: Portal, connect: Callable[..., Awaitable[Player]]) -> None:
        with socket.create_server(("127.0.0.1", 0)) as s:
            nowhere = f"http://127.0.0.1:{s.getsockname()[1]}"
        there = portal.game.url
        await portal.game.close()
        portal.game = type(portal.game)(nowhere)
        assert "isn't running just now" in await (await connect()).rest()
        await portal.game.close()
        portal.game = type(portal.game)(there)
        await (await connect()).read("Enter Username")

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
    assert bad.returncode == 1 and "The Portal can't start" in bad.stderr
