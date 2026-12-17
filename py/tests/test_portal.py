"""The Portal (dbat/portal, PORT_HISTORY.md §8.26): its settings, what it imports, and its telnet side over real
sockets: lines however they end, the options it takes and refuses, hidden passwords, and the limits that protect it."""

from __future__ import annotations

import asyncio
import ssl
import subprocess
import sys
import zlib
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
import uvloop

from dbat.consts import MAX_CONNECTIONS_PER_IP, MAX_RAW_INPUT_LENGTH
from dbat.net import protocol as p
from dbat.portal import telnet
from dbat.portal.settings import PortalSettings
from dbat.portal.telnet import Listener, Terminal
from dbat.settings import SettingsError

IAC, DONT, DO, WONT, WILL, SB, SE, GA, EOR_MARK = (bytes([n]) for n in (255, 254, 253, 252, 251, 250, 240, 249, 239))
BINARY, ECHO, SGA, TTYPE, EOR, NAWS, LINEMODE, CHARSET, MCCP2, MCCP3, GMCP = (
    bytes([n]) for n in (0, 1, 3, 24, 25, 31, 34, 42, 86, 87, 201)
)
IS, SEND = b"\0", b"\1"
OFFERS = IAC + DO + TTYPE + IAC + DO + NAWS + IAC + WILL + EOR
COMPRESSED = IAC + WILL + MCCP2 + IAC + WILL + MCCP3  # offered too, but not over TLS

_loop: Callable[[], asyncio.AbstractEventLoop] = asyncio.new_event_loop  # what _run() runs on

type Serve = Callable[[Terminal], Awaitable[None]]


class Client:
    """The other end"""

    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.reader, self.writer = reader, writer
        self.had = b""

    async def read(self, until: bytes) -> bytes:
        """What comes, up to until"""
        got = await asyncio.wait_for(self.reader.readuntil(until), 5)
        self.had += got
        return got

    async def rest(self) -> bytes:
        try:
            got = await asyncio.wait_for(self.reader.read(), 5)
        except ConnectionResetError:
            got = b""
        self.had += got
        return got

    def send(self, data: bytes) -> None:
        self.writer.write(data)


def _run(serve: Serve, talk: Callable[[Listener, Callable[[], Awaitable[Client]]], Awaitable[None]],
         max_clients: int = 100) -> None:  # fmt: skip
    async def both() -> None:
        listener = Listener(serve, max_clients)
        port = await listener.listen(0, "127.0.0.1")
        clients: list[Client] = []

        async def connect() -> Client:
            clients.append(Client(*await asyncio.open_connection("127.0.0.1", port)))
            return clients[-1]

        try:
            async with asyncio.timeout(20):
                await talk(listener, connect)
        finally:
            await listener.close()
            for c in clients:
                c.writer.close()

    asyncio.run(both(), loop_factory=_loop)


async def _echo(t: Terminal) -> None:
    """Says each line it has, as Python writes it"""
    t.say("ready\n")
    while (line := await t.read_line()) is not None:
        t.say(f"{line!r}\n".replace("@", "@@"))


# ---- the settings ----


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for key in ("SETTINGS", *(k.upper() for k in PortalSettings.model_fields)):
        monkeypatch.delenv(f"DBAT_PORTAL_{key}", raising=False)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_settings(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    s = PortalSettings.load()
    assert (s.port, s.bind_ip, s.tls_port, s.server_url, s.hold_time) == (1280, "", None, "http://127.0.0.1:4080", 600)
    (folder / "portal.toml").write_text('port = 4100\nserver_url = "https://game.example:4443/"\n')
    monkeypatch.setenv("DBAT_PORTAL_HOLD_TIME", "30")
    s = PortalSettings.load()
    assert (s.port, s.server_url, s.hold_time) == (4100, "https://game.example:4443", 30)
    (folder / "other.toml").write_text("port = 4200\n")
    monkeypatch.setenv("DBAT_PORTAL_SETTINGS", "other.toml")
    assert PortalSettings.load().port == 4200
    monkeypatch.setenv("DBAT_PORTAL_PORT", "4300")
    assert PortalSettings.load().port == 4300


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("prot = 1280", "prot"),
        ("port = 0", "port"),
        ("tls_port = 4002", "go together"),
        ('tls_cert = "a"\ntls_key = "b"', "go together"),
        ('port = 4002\ntls_port = 4002\ntls_cert = "a"\ntls_key = "b"', "the same"),
        ('server_url = "ws://127.0.0.1:4080"', "server_url"),
        ('server_url = "http://127.0.0.1:4080/play"', "server_url"),
        ('server_url = "http://127.0.0.1:none"', "server_url"),
        ("port = ", "portal.toml"),
    ],
)
def test_bad_settings(folder: Path, text: str, why: str) -> None:
    (folder / "portal.toml").write_text(text)
    with pytest.raises(SettingsError, match=why):
        PortalSettings.load()


def test_the_example_settings(folder: Path) -> None:
    """Its every key, uncommented, is one, and (but for those said to have none) at its default"""
    example = (Path(__file__).parent.parent / "portal.toml.example").read_text()
    keys = [line[2:] for line in example.splitlines() if line.startswith("# ") and " = " in line]
    (folder / "portal.toml").write_text("\n".join(keys))
    s = PortalSettings.load()
    assert {k.split(" = ")[0] for k in keys} == set(PortalSettings.model_fields)
    none = {"tls_port", "tls_cert", "tls_key", "log_file", "log_json"}
    assert s.model_dump(exclude=none) == PortalSettings.model_construct().model_dump(exclude=none)


# ---- what it imports ----


def test_it_has_nothing_of_the_game() -> None:
    code = """
import importlib, pkgutil, sys
import dbat.portal
for m in pkgutil.iter_modules(dbat.portal.__path__, "dbat.portal."):
    if not m.name.endswith("__main__"):
        importlib.import_module(m.name)
bad = ("dbat.structs", "dbat.entities", "dbat.commands", "dbat.systems", "dbat.database", "dbat.net.session",
       "dbat.net.login", "sqlalchemy", "alembic", "fastapi", "weft")
print(sorted(n for n in sys.modules if n.startswith(bad)))
"""
    found = subprocess.run([sys.executable, "-P", "-c", code], capture_output=True, text=True, check=True)
    assert found.stdout == "[]\n"


# ---- telnet ----


@pytest.fixture(params=["asyncio", "uvloop"])
def on_each_loop(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """(uvloop's is the one the Portal runs on)"""
    if request.param == "uvloop":
        monkeypatch.setitem(globals(), "_loop", uvloop.new_event_loop)


@pytest.mark.usefixtures("on_each_loop")
def test_a_client_that_negotiates_nothing() -> None:
    """It is spoken to at once, and its lines may end any way, and come in any pieces"""

    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        assert await c.read(b"ready\r\n") == OFFERS + COMPRESSED + b"ready\r\n"
        for sent, lines in (
            ((b"one\r\ntwo\nthree\rfour\r\0five\n\r",), ("one", "two", "three", "four", "five")),
            ((b"split\r", b"\nhalf", b" a line\r\n"), ("split", "half a line")),
            ((b"\r\n\r\n",), ("", "")),
            ((b"a\n", b"\n", b"b\r", b"\0c\r", b"\r"), ("a", "", "b", "c", "")),
            ((b"it's @Rred\r\n",), ("it's @Rred",)),
            (("café".encode() + b"\r\n",), ("café",)),
            ((b"\xf0\r\n",), ("�",)),
        ):
            for piece in sent:
                c.send(piece)
                await asyncio.sleep(0.02)
            for line in lines:
                assert await c.read(b"\n") == f"{line!r}\r\n".encode()
        assert IAC not in c.had.replace(OFFERS + COMPRESSED, b"")  # no prompt's end marked, say

    _run(_echo, talk)


@pytest.mark.usefixtures("on_each_loop")
def test_the_options_it_takes_and_refuses() -> None:
    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        await c.read(b"ready\r\n")
        for opt in (SGA, TTYPE, NAWS, LINEMODE, CHARSET, GMCP, ECHO, b"\xc8"):
            c.send(IAC + DO + opt)
            assert await c.read(opt) == IAC + WONT + opt
        for opt in (SGA, ECHO, EOR, LINEMODE, CHARSET, MCCP2, MCCP3, GMCP, b"\xc8"):
            c.send(IAC + WILL + opt)
            assert await c.read(opt) == IAC + DONT + opt
        c.send(IAC + DO + BINARY + IAC + WILL + BINARY)
        assert await c.read(IAC + DO + BINARY) == IAC + WILL + BINARY + IAC + DO + BINARY
        # what wasn't agreed to is passed over, as is what makes no sense; the line around it is whole
        c.send(b"be" + IAC + SB + MCCP3 + IAC + SE + b"fo" + IAC + SB + NAWS + b"\1" + IAC + SE + b"re")
        c.send(IAC + SB + IAC + SE + IAC + SB + TTYPE + IS + b"\xc3" + IAC + SE + IAC + SB + GMCP + b"{" + IAC + SE)
        c.send(IAC + b"\xf4" + b"\r\n")
        assert await c.read(b"\n") == b"'before'\r\n"

    _run(_echo, talk)


@pytest.mark.usefixtures("on_each_loop")
@pytest.mark.parametrize(
    ("answers", "ttype", "mtts"),
    [
        ((b"XTERM-256COLOR", b"XTERM-256COLOR"), "XTERM-256COLOR", None),
        ((b"MUDLET", b"XTERM", b"MTTS 2349"), "XTERM", 2349),
        ((b"VT220", b"VT100", b"ANSI"), "VT220", None),
        ((b"", ), None, None),
        ((b"A" * 100, b"B\x07", b"MTTS 99999999"), "B", 99999999 & 0xFFFF),
    ],
)  # fmt: skip
def test_what_it_says_of_its_terminal(answers: tuple[bytes, ...], ttype: str | None, mtts: int | None) -> None:
    told: list[tuple[object, ...]] = []

    async def serve(t: Terminal) -> None:
        t.on_change = lambda: told.append((t.width, t.height, t.ttype, t.mtts))
        await _echo(t)

    async def talk(listener: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        await c.read(b"ready\r\n")
        c.send(IAC + WILL + NAWS + IAC + SB + NAWS + b"\0\x84\0\x2b" + IAC + SE)
        c.send(IAC + WILL + TTYPE)
        for answer in answers:
            assert await c.read(SE) == IAC + SB + TTYPE + SEND + IAC + SE
            c.send(IAC + SB + TTYPE + IS + answer + IAC + SE)
        c.send(b"done\r\n")
        assert await c.read(b"\n") == b"'done'\r\n"  # it asked no more
        [t] = listener.clients
        assert (t.width, t.height, t.ttype, t.mtts) == (132, 43, ttype, mtts)
        assert told[-1] == (132, 43, ttype, mtts)
        # a size of 255 columns has IAC doubled; one of 0 isn't known; the same again is no change
        c.send(IAC + SB + NAWS + b"\0" + IAC + IAC + b"\0\0" + IAC + SE + b"again\r\n")
        await c.read(b"\n")
        before = len(told)
        assert (t.width, t.height) == (255, None)
        c.send(IAC + SB + NAWS + b"\0" + IAC + IAC + b"\0\0" + IAC + SE + b"again\r\n")
        await c.read(b"\n")
        assert len(told) == before

    _run(serve, talk)


async def _log_in(t: Terminal) -> None:
    """As the game's messages would ask"""
    t.show(p.Text(id=1, text="Name: "))
    t.show(p.Prompt(id=2, text=""))
    while (name := await t.read_line()) is not None:
        t.show(p.Text(id=3, text="Password: "))
        t.show(p.Input(id=4, d=p.InputData(mode="menu", secret=True)))
        t.show(p.Prompt(id=5, text=""))
        password = await t.read_line()
        t.show(p.Text(id=6, text=f"{name}:{password}.\nName: "))
        t.show(p.Input(id=7, d=p.InputData(mode="menu")))
        t.show(p.Prompt(id=8, text=""))


@pytest.mark.usefixtures("on_each_loop")
def test_a_password_is_hidden() -> None:
    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        c.send(IAC + DO + EOR)
        await c.read(b"Name: ")
        for _round in range(2):
            c.send(b"me\r\n")
            assert (await c.read(IAC + WILL + ECHO)).endswith(b"Password: " + IAC + WILL + ECHO)
            assert await c.read(EOR_MARK) == IAC + EOR_MARK
            c.send(IAC + DO + ECHO + b"secret\r\n")
            # the end of the line it didn't show, then what's typed is its own to show again
            assert await c.read(IAC + WONT + ECHO) == b"\r\nme:secret.\r\nName: " + IAC + WONT + ECHO
            assert await c.read(EOR_MARK) == IAC + EOR_MARK
            c.send(IAC + DONT + ECHO)

    _run(_log_in, talk)


@pytest.mark.usefixtures("on_each_loop")
def test_a_password_where_echo_is_refused_or_answered_late() -> None:
    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        await c.read(b"Name: ")
        c.send(b"me\r\n")
        await c.read(IAC + WILL + ECHO)
        c.send(IAC + DONT + ECHO + b"secret\r\n")
        assert b"\r\nme:" not in await c.read(IAC + WONT + ECHO)  # it showed the line's end itself
        c.send(b"me\r\n")
        await c.read(IAC + WILL + ECHO)
        c.send(b"secret\r\n")
        await c.read(IAC + WONT + ECHO)
        c.send(IAC + DO + ECHO + b"me\r\n")  # the answer to the offer, taken back since
        assert IAC + WILL not in (await c.read(b"Password: "))
        assert await c.read(ECHO) == IAC + WILL + ECHO  # offered again all the same

    _run(_log_in, talk)


@pytest.mark.usefixtures("on_each_loop")
def test_a_client_without_eor_has_ga() -> None:
    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        await c.read(b"Name: ")
        c.send(IAC + DONT + EOR + IAC + WILL + NAWS)
        c.send(b"me\r\n")
        assert (await c.read(GA)).endswith(b"Password: " + IAC + WILL + ECHO + IAC + GA)

    _run(_log_in, talk)


@pytest.mark.usefixtures("on_each_loop")
def test_tls(tmp_path: Path) -> None:
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-days",
         "2", "-subj", "/CN=localhost", "-keyout", str(key), "-out", str(cert)],
        check=True, capture_output=True,
    )  # fmt: skip
    seen: list[bool] = []

    async def serve(t: Terminal) -> None:
        seen.append(t.secure)
        await _echo(t)

    async def both() -> None:
        ours = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ours.load_cert_chain(cert, key)
        listener = Listener(serve, 10)
        port = await listener.listen(0, "127.0.0.1", ours)
        theirs = ssl.create_default_context(cafile=str(cert))
        theirs.check_hostname = False
        c = Client(*await asyncio.open_connection("127.0.0.1", port, ssl=theirs))
        assert await c.read(b"ready\r\n") == OFFERS + b"ready\r\n"
        c.send(b"hello\r\n")
        assert await c.read(b"\n") == b"'hello'\r\n"
        await listener.close()
        assert await c.rest() == b""
        c.writer.close()

    asyncio.run(both(), loop_factory=_loop)
    assert seen == [True]


# ---- what protects it ----


@pytest.mark.usefixtures("on_each_loop")
def test_the_most_from_one_address() -> None:
    async def talk(listener: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        there = [await connect() for _ in range(MAX_CONNECTIONS_PER_IP)]
        for c in there:
            await c.read(b"ready\r\n")
        one_more = await connect()
        assert b"Too many connections from your address" in await one_more.rest()
        there[0].writer.close()
        while len(listener.clients) == MAX_CONNECTIONS_PER_IP:
            await asyncio.sleep(0.01)
        await (await connect()).read(b"ready\r\n")

    _run(_echo, talk)


@pytest.mark.usefixtures("on_each_loop")
def test_the_most_clients() -> None:
    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        for _one in range(2):
            await (await connect()).read(b"ready\r\n")
        assert b"full right now" in await (await connect()).rest()

    _run(_echo, talk, max_clients=2)


@pytest.mark.usefixtures("on_each_loop")
def test_a_line_with_no_end() -> None:
    async def talk(listener: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        await c.read(b"ready\r\n")
        c.send(b"x" * (MAX_RAW_INPUT_LENGTH - 1) + b"\r\n")
        assert len(await c.read(b"\n")) == MAX_RAW_INPUT_LENGTH + 3
        c.send(b"x" * (MAX_RAW_INPUT_LENGTH + 10))
        assert await c.rest() == b""
        while listener.clients:
            await asyncio.sleep(0.01)

    _run(_echo, talk)


class Unpacking:
    """Reads what a client is sent once MCCP2 has begun"""

    def __init__(self, client: Client) -> None:
        self.client = client
        self.inflate = zlib.decompressobj()
        self.text = b""

    async def read(self, until: bytes) -> bytes:
        async with asyncio.timeout(5):
            while until not in self.text:
                data = await self.client.reader.read(4096)
                assert data, "closed"
                self.text += self.inflate.decompress(data)
        end = self.text.index(until) + len(until)
        got, self.text = self.text[:end], self.text[end:]
        return got


async def _start_mccp2(c: Client) -> Unpacking:
    c.send(IAC + DO + MCCP2)
    await c.read(IAC + SB + MCCP2 + IAC + SE)
    return Unpacking(c)


@pytest.mark.usefixtures("on_each_loop")
def test_what_the_client_is_sent_compressed() -> None:
    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        await c.read(b"ready\r\n")
        z = await _start_mccp2(c)
        c.send(b"plain\r\n")
        assert await z.read(b"\n") == b"'plain'\r\n"
        c.send(b"y" * 1000 + b"\r\n")
        assert await z.read(b"\n") == b"'" + b"y" * 1000 + b"'\r\n"
        c.send(IAC + DO + GMCP)  # telnet's own words are compressed too
        assert await z.read(GMCP) == IAC + WONT + GMCP
        c.send(IAC + DONT + MCCP2)  # ... until the client has had enough
        await asyncio.sleep(0.05)
        c.send(b"again\r\n")
        got = z.inflate.decompress(await c.read(b"'again'\r\n"))
        assert (got, z.inflate.eof, z.inflate.unused_data) == (b"", True, b"'again'\r\n")

    _run(_echo, talk)


@pytest.mark.usefixtures("on_each_loop")
@pytest.mark.parametrize("both", [False, True])
def test_what_the_client_sends_compressed(both: bool) -> None:
    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        await c.read(b"ready\r\n")
        reads = await _start_mccp2(c) if both else c
        pack = zlib.compressobj()
        c.send(IAC + DO + MCCP3 + b"plain\r\n" + IAC + SB + MCCP3 + IAC + SE)
        c.send(pack.compress(b"packed\r\nhalf") + pack.flush(zlib.Z_SYNC_FLUSH))
        assert await reads.read(b"\n") == b"'plain'\r\n"
        assert await reads.read(b"\n") == b"'packed'\r\n"
        c.send(pack.compress(b" a line\r\n") + pack.flush(zlib.Z_FINISH) + b"plain again\r\n")
        assert await reads.read(b"\n") == b"'half a line'\r\n"
        assert await reads.read(b"\n") == b"'plain again'\r\n"

    _run(_echo, talk)


@pytest.mark.usefixtures("on_each_loop")
@pytest.mark.parametrize("what", ["rubbish", "a line too long", "very many lines"])
def test_bad_compressed_input(what: str) -> None:
    ended: list[bool] = []

    async def serve(t: Terminal) -> None:
        t.say("ready\n")
        while not t.gone if what == "very many lines" else await t.read_line() is not None:
            await asyncio.sleep(0.01)  # (it reads nothing, so all that comes waits)
        ended.append(True)

    async def talk(listener: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        c = await connect()
        await c.read(b"ready\r\n")
        c.send(IAC + DO + MCCP3 + IAC + SB + MCCP3 + IAC + SE)
        million = b"x" * 1_000_000 if what == "a line too long" else b"x\r\n" * 333_333
        c.send(b"not zlib's" if what == "rubbish" else zlib.compress(million * 50))
        while not ended:
            await asyncio.sleep(0.01)
        await c.rest()
        while listener.clients:
            await asyncio.sleep(0.01)

    _run(serve, talk)
    assert ended == [True]


@pytest.mark.usefixtures("on_each_loop")
def test_a_client_that_stops_reading() -> None:
    ended: list[bool] = []

    async def serve(t: Terminal) -> None:
        while not t.gone:
            t.say("x" * 65536)
            await asyncio.sleep(0)
        ended.append(await t.read_line() is None)

    async def talk(listener: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        await connect()
        while not ended:
            await asyncio.sleep(0.01)

    _run(serve, talk)
    assert ended == [True]


@pytest.mark.usefixtures("on_each_loop")
def test_one_let_go_that_takes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """It isn't waited for long: what it was sent last is thrown away"""
    monkeypatch.setattr(telnet, "CLOSE_WAIT", 0.2)
    left: list[int] = []
    transports: list[asyncio.Transport] = []

    async def serve(t: Terminal) -> None:
        waiting = 0
        for _ in range(100):  # until the system takes no more
            t.say("x" * 65536)
            await asyncio.sleep(0)
            waiting = t._transport.get_write_buffer_size()  # pyright: ignore[reportPrivateUsage]
            if waiting:
                break
        left.append(waiting)
        transports.append(t._transport)  # pyright: ignore[reportPrivateUsage]

    async def talk(listener: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        await connect()
        while not transports:
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.5)
        assert left[0] > 0 and transports[0].get_write_buffer_size() == 0

    _run(serve, talk)


@pytest.mark.usefixtures("on_each_loop")
def test_one_clients_trouble_is_its_own() -> None:
    async def serve(t: Terminal) -> None:
        t.say("ready\n")
        if await t.read_line() == "break":
            raise RuntimeError("as asked")
        t.say("fine\n")

    async def talk(_: Listener, connect: Callable[[], Awaitable[Client]]) -> None:
        one, other = await connect(), await connect()
        for c in (one, other):
            await c.read(b"ready\r\n")
        one.send(b"break\r\n")
        assert await one.rest() == b""
        other.send(b"go on\r\n")
        assert await other.rest() == b"fine\r\n"

    _run(serve, talk)
