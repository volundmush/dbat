"""The live server check: the real server (python -m dbat) on a scratch copy of the fixture world, and the real Portal
(python -m dbat.portal) beside it. A telnet client logs in through the Portal and plays, lives through a copyover (the
server execs itself), and plays on after it, with a new client after it; then SIGTERM, for a clean shutdown. Beside it
plays a client of the web port: it is told "restart" at the copyover, and "shutdown" at the end. An account made over
the REST API before the copyover, and its password changed over telnet, is logged in to after it; and the web client
comes back then with a play ticket, straight into the game. Then the server is booted again and stopped by a SIGTERM
while nobody is connected; and once more, for a client that loses its connection, then lives through a copyover, a
reboot and the server killed outright, each time taking its session up again (net/resume.py). Beside it a telnet player
comes through the Portal, whose one connection lives through them all, as do the commands typed meanwhile.
No test driver reaches these: they are the process's own doings.

    python -m dbat.harness.live [--world DIR] [web port]

The web port is named by the environment (DBAT_WEB_PORT, dbat/settings.py), so that it is open again after the copyover
shows that the settings survive the exec. The Portal's is the one after it.

It never touches the live data: the world is the test fixture, or --world's (a copy of the real data, say), copied to
a temp directory; DIR itself is only read.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from websockets.exceptions import WebSocketException

from dbat.consts import AdminLevel, ExtraFlag, WearFlag
from dbat.database.engine import DATABASE_FILE
from dbat.entities import ObjectPrototype
from dbat.entities.flags import has_flag
from dbat.harness import th
from dbat.harness.web_client import WebClient
from dbat.import_accounts import import_accounts
from dbat.import_state import import_state
from dbat.import_world import import_world
from dbat.net import protocol as p
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.util.asserts import nn

__all__ = ["main"]

ACCOUNT = "Probe\ntester<AT>example.com\nPa55word1\n3\n40\nBuilder\nEmpty\nEmpty\nEmpty\nEmpty\n1\n1\n0\n"


def _kept(proto: ObjectPrototype) -> bool:
    """Whether its objects can be carried, and are saved with a character's things"""
    return WearFlag.TAKE in proto.wear_flags and not has_flag(proto, ExtraFlag.NORENT) and proto.cost_per_day >= 0


def _prepare(dest: str, world: str | None) -> None:
    """The world (the fixture if None), with the account Probe (no "test": the real data bans names with it) and its
    first character, Builder, an implementor; and Probeb, with Builderb, a player like any other."""
    from dbat.storage.players import save_index, save_player
    from dbat.systems.rent import save_belongings

    here = os.getcwd()
    th.th_use_world(os.path.abspath(world) if world else None)
    g = th.th_boot_at(int(time.time()))  # now, or the server's boot cleans Builder out as too old
    ch = th.th_player_as(g, "Builder", AdminLevel.IMPLEMENTOR, Race.HUMAN, Sensei.ROSHI)
    ch.inventory.add(next(o for v in g.object_prototypes.vnums() if _kept(o := nn(g.obj_proto(v)))).spawn())
    save_belongings(ch)
    # saved as an implementor before the copy (the fixture's first player is one anyway; the real data's isn't)
    save_player(ch)
    other = th.th_player_as(g, "Builderb", AdminLevel.MORTAL, Race.HUMAN, Sensei.ROSHI)
    other.inventory.add(next(o for v in g.object_prototypes.vnums() if _kept(o := nn(g.obj_proto(v)))).spawn())
    save_belongings(other)
    save_player(other)
    save_index(g)
    th.th_state_files(g)  # (the players' files: the copy's database is made again from them)
    os.makedirs("user/P-T", exist_ok=True)
    with open("user/P-T/probe.usr", "w", encoding="utf-8", newline="") as fl:
        fl.write(ACCOUNT)
    with open("user/P-T/probeb.usr", "w", encoding="utf-8", newline="") as fl:
        fl.write(ACCOUNT.replace("Probe", "Probeb").replace("Builder", "Builderb"))
    shutil.copytree(os.getcwd(), dest, symlinks=True)
    for old in Path(dest).glob(f"{DATABASE_FILE}*"):  # (made again: world, players, these accounts)
        old.unlink()
    import_world(Path(dest))
    import_accounts(Path(dest))  # (before the players: they are its accounts')
    import_state(Path(dest))
    th.th_shutdown(g)
    os.chdir(here)


class _client:
    def __init__(self, port: int) -> None:
        self.sock = socket.create_connection(("127.0.0.1", port))
        self.sock.settimeout(0.2)

    def read(self, wait: float) -> str:
        """What comes in for wait seconds, colour codes and escapes gone"""
        end = time.monotonic() + wait
        got = b""
        while time.monotonic() < end:
            try:
                chunk = self.sock.recv(65536)
            except TimeoutError:
                continue
            if not chunk:
                break
            got += chunk
        return re.sub(r"@.|\x1b\[[0-9;]*[A-Za-z]", "", got.decode("latin-1"))

    def say(self, line: str, wait: float = 1.0) -> str:
        self.sock.sendall(line.encode() + b"\r\n")
        return self.read(wait)


def _wait_for(path: str, text: str, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        with open(path, encoding="latin-1") as f:
            if text in f.read():
                return True
        time.sleep(0.2)
    return False


def _stop(server: subprocess.Popen[bytes], log: str, problems: list[str], when: str) -> None:
    """SIGTERM, and a clean shutdown expected."""
    server.send_signal(signal.SIGTERM)
    try:
        code = server.wait(30)
    except subprocess.TimeoutExpired:
        server.kill()
        code = None
        problems.append(f"SIGTERM {when} didn't stop the server")
    if code not in (0, None):
        problems.append(f"the server exited {code} after SIGTERM {when}")
    if not _wait_for(log, "Normal termination of game.", 1):
        problems.append(f"no normal termination in the log after SIGTERM {when}")


def _start(command: list[str], data: str, log: str, web_port: int) -> subprocess.Popen[bytes]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("DBAT_")}
    env["DBAT_WEB_PORT"] = str(web_port)
    with open(log, "a") as out:
        return subprocess.Popen(command, cwd=data, stdout=out, stderr=out, env=env)


def _web_player(web_port: int) -> WebClient:
    c = WebClient(web_port)
    c.log_in("Probeb")
    c.say("say over the web", "over the web")
    return c


@dataclass
class _Api:
    """The REST API's client, with an account of its own, Newone"""

    port: int
    tokens: dict[str, Any] = field(default_factory=lambda: dict[str, Any]())

    def ask(self, what: str, path: str, expected: int, body: dict[str, Any] | None = None) -> Any:
        """The answer's body. AssertionError if its status isn't expected."""
        token = self.tokens.get("access_token", "none")
        answer = httpx.request(
            "GET" if body is None else "POST",
            f"http://127.0.0.1:{self.port}/api/v1{path}",
            json=body,
            headers={"Authorization": f"Bearer {token}"},
            trust_env=False,
        )
        assert answer.status_code == expected, f"{what} over REST was answered {answer.status_code}: {answer.text}"
        return answer.json()

    def before(self, port: int) -> None:
        """Registers, has the password changed over telnet, and logs in with the new one."""
        account = {"name": "Newone", "email": "new@example.com", "password": "First1"}
        self.ask("registering", "/accounts", 201, account)
        c = _client(port)
        c.read(1.5)
        for line in ("Newone", "First1", "P", "Second2", "Q"):
            c.say(line)
        c.sock.close()
        self.ask("the old password", "/auth/login", 401, {"name": "Newone", "password": "First1"})
        self.tokens = self.ask("logging in", "/auth/login", 200, {"name": "Newone", "password": "Second2"})
        assert self.ask("the account", "/accounts/me", 200)["name"] == "Newone"

    def after(self) -> None:
        """The restart ended the access token, not the refresh token, and the password is the new one still."""
        self.ask("the access token after the copyover", "/accounts/me", 401)
        old = {"refresh_token": self.tokens["refresh_token"]}
        self.tokens = self.ask("the refresh token after the copyover", "/auth/refresh", 200, old)
        assert len(self.ask("the characters", "/accounts/me/characters", 200)) == 3
        self.ask("the password after the copyover", "/auth/login", 200, {"name": "Newone", "password": "Second2"})


def _web_player_by_ticket(web_port: int, account: str = "Probeb") -> WebClient:
    """The account's character, by a play ticket"""
    api = _Api(web_port)
    api.tokens = api.ask("logging in", "/auth/login", 200, {"name": account, "password": "Pa55word1"})
    characters = api.ask("the characters", "/accounts/me/characters", 200)
    c = WebClient(web_port, ticket=api.ask("a ticket", "/sessions", 201, {"character": characters[0]["id"]})["ticket"])
    c.say("say by ticket", "by ticket")
    return c


def _play(server: subprocess.Popen[bytes], portal: int, web_port: int, log: str, problems: list[str]) -> WebClient:
    """Log in, copyover, play on, and a new client after it, all through the Portal; the same over the web port, whose
    client is still there at the end."""
    web = _web_player(web_port)
    api = _Api(web_port)
    api.before(portal)
    c = _client(portal)
    _read_until(c, "Enter Username", 10)
    for line in ("Probe", "Pa55word1", "1", "", "1"):
        c.say(line)
    c.sock.sendall(b"copyover\r\n")
    if (reason := web.bye(10).d.reason) != "restart":
        problems.append(f"the web client was told {reason} at the copyover")
    _read_until(c, "The world shimmers", 10)
    c.sock.sendall(b"say still here\r\n")
    _read_until(c, "You say, 'still here'", 90)
    if not _wait_for(log, "Back after a copyover.", 1):
        problems.append("the log doesn't say that it's back after the copyover")
    newcomer = _client(portal)
    _read_until(newcomer, "Enter Username", 10)
    if server.poll() is not None:
        problems.append("the server's process ended at the copyover")
    api.after()
    return _web_player_by_ticket(web_port)


def _read_until(c: _client, text: str, seconds: float) -> str:
    end = time.monotonic() + seconds
    got = ""
    while text not in got:
        assert time.monotonic() < end, f"through the Portal, no {text!r} in {got!r}"
        got += c.read(0.2)
    return got


def _start_portal(top: str, port: int, web_port: int) -> tuple[subprocess.Popen[bytes], str]:
    """The Portal's process, once it has found the game, and its log"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("DBAT_")}
    env |= {"DBAT_PORTAL_PORT": str(port), "DBAT_PORTAL_SERVER_URL": f"http://127.0.0.1:{web_port}"}
    log = os.path.join(top, "portal.out")
    with open(log, "w") as out:
        process = subprocess.Popen([sys.executable, "-m", "dbat.portal"], cwd=top, stdout=out, stderr=out, env=env)
    if not _wait_for(log, "the game server is there", 20):
        process.kill()
        raise AssertionError("the Portal didn't find the game")
    return process, log


@dataclass
class _Portal:
    """The Portal's process, and Probeb's player, who stays connected to it throughout"""

    process: subprocess.Popen[bytes]
    log: str
    player: _client
    before: tuple[str, str] = ("", "")

    @classmethod
    def start(cls, top: str, port: int, web_port: int) -> _Portal:
        process, log = _start_portal(top, port, web_port)
        try:
            it = cls(process, log, _client(port))
            _read_until(it.player, "Enter Username", 10)
            for line in ("Probeb", "Pa55word1", "1", "", "1"):
                it.player.say(line)
            it.before = it.whereabouts()
            assert len(it.before[1].splitlines()) > 1, f"Builderb has nothing: {it.before[1]}"
        except BaseException:
            process.kill()
            raise
        return it

    def whereabouts(self) -> tuple[str, str]:
        """Where the player's character is, and what it carries"""
        self.player.read(0.3)
        room = next(line for line in self.player.say("look").splitlines() if "Location:" in line)
        things = self.player.say("inventory").partition("Inventory")[2].partition("\r\n\r\n")[0]
        return room, things

    def type_ahead(self, what: str) -> None:
        """Once the player has been told that the game is away"""
        _read_until(self.player, "The world shimmers", 30)
        self.player.sock.sendall(f"say one after {what}\r\nsay two after {what}\r\n".encode())

    def check(self, what: str) -> None:
        said = _read_until(self.player, f"You say, 'two after {what}", 90)
        assert said.count(f"one after {what}") == 1, f"after {what}, what was typed is wrong: {said!r}"
        assert "User Menu" not in said and "Enter Username" not in said, f"after {what}, it is at the menus"
        assert (now := self.whereabouts()) == self.before, f"after {what}, through the Portal: {now}, not {self.before}"

    def stop(self) -> None:
        self.process.send_signal(signal.SIGTERM)
        assert self.process.wait(10) == 0, f"the Portal exited {self.process.returncode}"
        with open(self.log) as f:
            assert "SYSERR" not in (said := f.read()), f"the Portal's log: {said}"


def _whereabouts(c: WebClient) -> tuple[str, list[str]]:
    """Where c's character is, and what it carries"""
    c.say("look", "Location:")
    room = next(line for m in reversed(c.had) if m.t == "text" for line in m.text.split("\n") if "Location:" in line)
    things = c.say("inventory", "Inventory").split("Inventory")[1].split("\n\n")[0]
    return room, things.split("\n")[2:]


def _taken_up_again(web_port: int, token: str) -> WebClient:
    """Once the server is back"""
    end = time.monotonic() + 90
    while True:
        try:
            return WebClient(web_port, resume=token)
        except OSError, WebSocketException:
            if time.monotonic() > end:
                raise
            time.sleep(0.25)


def _resuming(start: Callable[[], subprocess.Popen[bytes]], web_port: int, log: str, problems: list[str]) -> None:
    """Builder, an implementor, through all that may end a connection; and Builderb, through the Portal"""
    server = start()
    portal: _Portal | None = None
    try:
        if not _wait_for(log, "Going to sleep", 60):
            problems.append("the server didn't boot the third time")
            return
        c = _web_player_by_ticket(web_port, "Probe")
        before = _whereabouts(c)
        assert before[1], f"Builder has nothing: {before[1]}"
        portal = _Portal.start(os.path.dirname(log), web_port + 1, web_port)
        for what in ("a lost connection", "a copyover", "a reboot", "a crash"):
            token = c.token()
            if what == "a lost connection":
                c.ws.close()
            elif what == "a crash":
                server.kill()
                server.wait()
                portal.type_ahead(what)
                server = start()
            else:
                c.put(p.Command(d=p.CommandData(line="copyover" if what == "a copyover" else "shutdown reboot")))
                bye = c.bye(15)
                assert bye.d.reason == "restart" and bye.d.resume, f"at {what}, the client was told {bye.d}"
                portal.type_ahead(what)
                if what == "a reboot":
                    assert server.wait(30) == 52, f"the server ended with {server.returncode} to reboot"
                    server = start()
            c = _taken_up_again(web_port, token)
            c.say(f"say after {what}", f"after {what}")
            said = "".join(m.text for m in c.had if m.t == "text")
            assert "User Menu" not in said and "Enter Username" not in said, f"after {what}, it is at the menus"
            assert (now := _whereabouts(c)) == before, f"after {what}: {now}, not {before}"
            if what != "a lost connection":
                portal.check(what)
        _stop(server, log, problems, "after the resuming")
        assert c.bye().d.resume
        _read_until(portal.player, "The world shimmers", 10)
        portal.stop()
    finally:
        if portal is not None and portal.process.poll() is None:
            portal.process.kill()
        if server.poll() is None:
            server.kill()


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    world = None
    if args[:1] == ["--world"]:
        world = args[1]
        del args[:2]
    web_port = int(args[0]) if args else 4567
    top = tempfile.mkdtemp(prefix="dbat-live.")
    data = os.path.join(top, "data")
    log = os.path.join(top, "server.out")
    problems: list[str] = []
    web: WebClient | None = None
    portal: subprocess.Popen[bytes] | None = None
    _prepare(data, world)
    command = [sys.executable, "-m", "dbat", "-d", "."]
    server = _start(command, data, log, web_port)
    try:
        if not _wait_for(log, "Going to sleep", 60):
            problems.append("the server didn't boot")
        else:
            try:
                portal, _ = _start_portal(top, web_port + 1, web_port)
                web = _play(server, web_port + 1, web_port, log, problems)
            except (AssertionError, OSError, httpx.HTTPError) as e:
                problems.append(f"playing: {e}")
        _stop(server, log, problems, "with players on")
        if web is not None and (reason := web.bye().d.reason) != "shutdown":
            problems.append(f"the web client was told {reason} at the shutdown")
    finally:
        if portal is not None:
            portal.kill()
            portal.wait()
        if server.poll() is None:
            server.kill()

    # booted again, and stopped while asleep, nobody connected
    quiet_log = os.path.join(top, "quiet.out")
    server = _start(command, data, quiet_log, web_port)
    try:
        if not _wait_for(quiet_log, "Going to sleep", 60):
            problems.append("the server didn't boot the second time")
        else:
            _stop(server, quiet_log, problems, "with nobody connected")
    finally:
        if server.poll() is None:
            server.kill()

    resume_log = os.path.join(top, "resume.out")
    try:
        _resuming(lambda: _start(command, data, resume_log, web_port), web_port, resume_log, problems)
    except (AssertionError, OSError, WebSocketException, httpx.HTTPError) as e:
        problems.append(f"resuming: {e}")

    for problem in problems:
        print(f"FAIL: {problem}")
    print(f"live server (web and the Portal): {'ok' if not problems else 'failed'} (log: {log})")
    if not problems and not os.environ.get("TH_KEEP"):
        shutil.rmtree(top, ignore_errors=True)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
