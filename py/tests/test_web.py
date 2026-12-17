"""The web port (net/web.py, PORT_HISTORY.md §9.2 S4): the real driver on Weft's event loop, and clients over real
WebSockets on a thread of their own."""

from __future__ import annotations

import asyncio
import os
import pty
import select
import signal
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

import pytest
from serving import Served, TelnetClient
from websockets.asyncio.client import connect as async_connect
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect
from websockets.typing import Subprotocol

from dbat.consts import KILLSCRIPT_FILE, MAX_CONNECTIONS_PER_IP, Ban
from dbat.harness.web_client import WebClient
from dbat.loop.game_loop import GameLoop
from dbat.net import async_driver, copyover, web
from dbat.net import protocol as p
from dbat.net.rest import plain_address
from dbat.net.server import GameServer
from dbat.net.web import WebServer
from dbat.net.web_port import WebOptions
from dbat.structs import BanEntry, GameWorld


def _serve(served: Served, client: Callable[[int], None], options: WebOptions | None = None) -> None:
    """The driver with a web port, until client (given the port) is done"""
    server = WebServer(options if options is not None else WebOptions(0))
    served.driver.web = server

    def run() -> None:
        for _ in range(100):
            if server.port:
                break
            time.sleep(0.05)
        client(server.port)

    served.run(run)


def test_a_web_player_beside_a_telnet_one(served: Served) -> None:
    clients: list[WebClient] = []

    def client(port: int) -> None:
        c = WebClient(port)  # wakes the driver, asleep
        clients.append(c)
        assert c.ws.subprotocol == "dbat.v1"
        c.log_in()
        telnet = TelnetClient(served.port)
        assert "Enter Username" in telnet.read(3, "Enter Username")
        assert "You say, '@Cover the web@W'" in c.say("say over the web", "over the web")
        assert c.say("users", "127.0.0.1")
        telnet.close()

    _serve(served, client)
    # ended by the shutdown: the client was told why, its character saved and left
    assert clients[0].bye().d.reason == "shutdown"
    assert clients[0].code == 1000
    ids = [m.id for m in clients[0].had]
    assert ids == list(range(1, len(ids) + 1))
    assert "Closing link to: Builder." in served.log()
    assert "SYSERR: The web" not in served.log()


def test_leaving_by_the_menu_says_bye(served: Served) -> None:
    def client(port: int) -> None:
        c = WebClient(port)
        c.text("Enter Username")
        c.say("Probe")
        c.say("Pa55word1")
        c.put(p.Command(d=p.CommandData(line="Q")))
        assert c.bye().d.reason == "quit"
        assert c.code == 1000

    _serve(served, client)


def test_a_reboot_says_restart(served: Served) -> None:
    clients: list[WebClient] = []

    def client(port: int) -> None:
        clients.append(WebClient(port))
        clients[0].text("Enter Username")
        served.g.circle_reboot = 1

    _serve(served, client)
    assert clients[0].bye().d.reason == "restart"


def test_who_is_turned_away_before_the_game(served: Served) -> None:
    def client(port: int) -> None:
        url = f"ws://127.0.0.1:{port}"
        for path, offered in (("/play", None), ("/play", [Subprotocol("dbat.v2")]), ("/", [Subprotocol("dbat.v1")])):
            with pytest.raises(InvalidStatus) as refused, connect(url + path, subprotocols=offered, proxy=None):
                pass
            assert refused.value.response.status_code == 403
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as answer:
            assert answer.status == 200
        for page in ("/docs", "/openapi.json"):
            with pytest.raises(urllib.error.HTTPError, match="404"):
                urllib.request.urlopen(f"http://127.0.0.1:{port}{page}")

    _serve(served, client)
    assert "New connection" not in served.log()  # the game heard of none of them


def test_a_banned_address_and_a_full_game(served: Served) -> None:
    ban = BanEntry()
    ban.site, ban.type = "127.0.0.1", Ban.ALL

    def client(port: int) -> None:
        served.g.ban_list.append(ban)
        assert WebClient(port).bye().d.reason == "refused"
        served.g.ban_list.remove(ban)
        served.g.config_info.operation.max_playing = 0
        full = WebClient(port).bye()
        assert full.d.reason == "refused" and full.text is not None and "is full right now" in full.text

    _serve(served, client)


def test_one_address_has_a_limit(served: Served) -> None:
    def client(port: int) -> None:
        kept = [WebClient(port) for _ in range(MAX_CONNECTIONS_PER_IP)]
        for c in kept:
            c.text("Enter Username")
        assert "Too many connections" in (WebClient(port).bye().text or "")
        kept[0].ws.close()
        time.sleep(0.5)
        WebClient(port).text("Enter Username")

    _serve(served, client)


def test_a_message_too_long_ends_it(served: Served) -> None:
    def client(port: int) -> None:
        c = WebClient(port)
        c.text("Enter Username")
        c.ws.send("x" * (p.MAX_MESSAGE + 1))
        c.read(lambda _: False)
        assert c.code == 1009
        time.sleep(0.3)
        assert not list(served.g.each_connection())

    _serve(served, client)


def test_a_hang_up_leaves_the_character_link_dead(served: Served) -> None:
    def client(port: int) -> None:
        c = WebClient(port)
        c.log_in()
        c.ws.socket.shutdown(socket.SHUT_RDWR)  # no closing handshake
        time.sleep(0.6)
        assert not list(served.g.each_connection())

    _serve(served, client)
    assert "Closing link to: Builder." in served.log()


def test_a_client_that_stops_reading_is_cut_off(served: Served, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(web, "STALL_TIME", 1.0)

    def client(port: int) -> None:
        sock = socket.socket()
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
        sock.connect(("127.0.0.1", port))
        sock.sendall(
            b"GET /play HTTP/1.1\r\nHost: x\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            b"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\n"
            b"Sec-WebSocket-Protocol: dbat.v1\r\n\r\n"
        )
        hello = p.encode(p.Hello()).encode()
        sock.sendall(bytes((0x81, 0x80 | len(hello), 0, 0, 0, 0)) + hello)  # (masked with nothing)
        time.sleep(0.5)
        [d] = served.g.each_connection()
        for _ in range(40):  # far more than the sockets hold
            for _ in range(20):
                d.send("x" * 10_000 + "\r\n")
            time.sleep(0.1)
            if not list(served.g.each_connection()):
                break
        time.sleep(1.5)
        assert not list(served.g.each_connection())
        sock.close()

    started = time.monotonic()
    _serve(served, client)
    assert time.monotonic() - started < 15


@pytest.mark.parametrize(("trusted", "host"), [("127.0.0.0/8", "203.0.113.9"), (None, "127.0.0.1")])
def test_a_forwarded_address_is_only_a_trusted_proxys(served: Served, trusted: str | None, host: str) -> None:
    def client(port: int) -> None:
        WebClient(port, forwarded="203.0.113.9").text("Enter Username")
        assert [d.host for d in served.g.each_connection()] == [host]

    _serve(served, client, WebOptions(0, trusted_proxies=trusted))


def test_over_ipv6_an_ipv4_client_is_itself(served: Served) -> None:
    def client(port: int) -> None:
        WebClient(port).text("Enter Username")
        assert [d.host for d in served.g.each_connection()] == ["127.0.0.1"]

    _serve(served, client, WebOptions(0, ip="::"))


def test_addresses() -> None:
    assert plain_address("::ffff:1.2.3.4") == "1.2.3.4"
    assert plain_address("1.2.3.4") == "1.2.3.4"
    assert plain_address("2001:DB8::1") == "2001:db8::1"
    assert plain_address("@rsomewhere") == plain_address("") == "unknown"


def test_tls(served: Served, tmp_path: Path) -> None:
    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    command = ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
               "-addext", "subjectAltName=IP:127.0.0.1", "-keyout", str(key), "-out", str(cert)]  # fmt: skip
    subprocess.run(command, check=True, capture_output=True)

    async def talk(port: int) -> None:
        # The library's asyncio client: its threaded one (WebClient's) hangs on TLS 1.3 now and then, with any server
        tls = ssl.create_default_context(cafile=str(cert))
        url = f"wss://127.0.0.1:{port}/play"
        async with async_connect(url, subprotocols=[Subprotocol(p.PROTOCOL)], ssl=tls, proxy=None) as ws:
            await ws.send(p.encode(p.Hello()))
            async with asyncio.timeout(5):
                while "Enter Username" not in str(await ws.recv()):
                    pass

    def client(port: int) -> None:
        asyncio.run(talk(port))

    _serve(served, client, WebOptions(0, tls_cert=str(cert), tls_key=str(key)))
    assert "wss://127.0.0.1:" in served.log()


@pytest.mark.parametrize("why", ["taken", "no certificate"])
def test_a_web_port_that_cant_be_opened_ends_the_server(served: Served, why: str, tmp_path: Path) -> None:
    missing = str(tmp_path / "none.pem")
    bad = WebOptions(served.port) if why == "taken" else WebOptions(0, tls_cert=missing, tls_key=missing)
    server = GameServer(served.g, web=bad)
    with pytest.raises(SystemExit) as stopped:
        if why == "taken":
            server.boot()  # it says so before it loads the world
        else:
            server.loop = GameLoop(served.g)
            server._port = WebServer(bad)  # pyright: ignore[reportPrivateUsage]
            server.run()
    assert stopped.value.code == 1
    assert "can't be opened" in served.log()
    assert Path(KILLSCRIPT_FILE).exists()  # autorun.sh isn't to try again


def test_a_port_is_taken_before_it_is_open() -> None:
    """While the world loads, a client is refused at once, and tries again"""
    server = WebServer(WebOptions(0))
    server.bind()
    assert server._listener is not None  # pyright: ignore[reportPrivateUsage]
    port = server._listener.getsockname()[1]  # pyright: ignore[reportPrivateUsage]
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", port), 2)
    server._listener.close()  # pyright: ignore[reportPrivateUsage]


def test_a_signal_ends_it_asleep(served: Served) -> None:
    _serve(served, lambda _: time.sleep(0.3))
    assert "Waking up to process signal." in served.log()


def test_a_copyover_sends_web_clients_away_first(served: Served, monkeypatch: pytest.MonkeyPatch) -> None:
    """Typed by one of them: each has its bye before the exec, and everyone is saved; the wizlock goes with it"""
    byes: list[p.Bye] = []
    started: list[list[str]] = []
    served.g.launch_args = ["dbat", "-R0", "-q", "-C7"]

    def replace(exe: str, args: list[str]) -> None:
        started.append(args)

    monkeypatch.setattr(copyover.platform, "replace_process", replace)

    def client(port: int) -> None:
        c, menu = WebClient(port), WebClient(port)
        c.log_in()
        menu.text("Enter Username")
        served.g.circle_restrict = 5
        c.put(p.Command(d=p.CommandData(line="copyover")))
        for one in (c, menu):
            byes.append(one.bye())
            assert one.code == 1000
        said = "".join(m.text for m in c.had if isinstance(m, p.Text))
        assert "The universe stops for a moment" in said

    with pytest.raises(SystemExit) as stopped:  # (the exec, which "failed")
        _serve(served, client)
    assert stopped.value.code == 52
    assert [b.d.reason for b in byes] == ["restart", "restart"]
    [args] = started
    assert args[1:] == ["-m", "dbat", "-R5", "-q"]
    assert "Closing link to: Builder." in served.log()


def test_a_copyover_that_cant_be_done_sends_nobody_away(served: Served, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(copyover.platform, "executable_path", lambda: None)

    def client(port: int) -> None:
        c = WebClient(port)
        c.log_in()
        c.put(p.Command(d=p.CommandData(line="copyover")))
        c.say("say carrying on", "carrying on")

    _serve(served, client)
    assert "Copyover aborted: can't run the server binary" in served.log()


def test_one_that_fails_late_leaves_the_web_port_open(served: Served, monkeypatch: pytest.MonkeyPatch) -> None:
    """The web clients are gone by then, but may come back"""

    def client(port: int) -> None:
        c = WebClient(port)
        c.log_in()
        real = copyover.dismiss_for_copyover

        def dismiss(g: GameWorld) -> None:
            real(g)
            monkeypatch.setattr(copyover.platform, "executable_path", lambda: None)

        monkeypatch.setattr(async_driver, "dismiss_for_copyover", dismiss)
        c.put(p.Command(d=p.CommandData(line="copyover")))
        assert c.bye().d.reason == "restart"
        again = WebClient(port)
        again.log_in()
        again.say("say back again", "back again")

    _serve(served, client)


def test_the_terminal_client(served: Served) -> None:
    """harness/play.py on a terminal: what's typed is shown, but for the password; colour; the prompt; bye"""
    shown: list[str] = []
    codes: list[int | None] = []
    mine, theirs = pty.openpty()

    def client(port: int) -> None:
        command = [sys.executable, "-m", "dbat.harness.play", f"ws://127.0.0.1:{port}/play"]
        player = subprocess.Popen(command, stdin=theirs, stdout=theirs, stderr=theirs)
        os.close(theirs)

        def read(until: str, wait: float = 10.0) -> None:
            end = time.monotonic() + wait
            got = ""
            while until not in got and time.monotonic() < end:
                if select.select([mine], [], [], 0.1)[0]:
                    try:
                        got += os.read(mine, 65536).decode()
                    except OSError:  # it has ended
                        break
            shown.append(got)
            assert until in got, got

        def say(line: str, until: str) -> None:
            os.write(mine, line.encode() + b"\n")
            read(until)
            time.sleep(0.3)

        read("Enter Username")
        say("Probe", "assword")
        say("Pa55word1", "Builder")
        for line in ("1", "", "1"):
            say(line, "\n")
        say("say from a terminal", "You say, '")
        os.kill(os.getpid(), signal.SIGTERM)
        read("[Closed by the server: shutdown]")
        codes.append(player.wait(10))

    _serve(served, client)
    os.close(mine)
    everything = "".join(shown)
    assert "Pa55word1" not in everything
    assert "say from a terminal" in everything  # (shown as it was typed)
    assert "\x1b[" in everything
    assert codes == [0]
