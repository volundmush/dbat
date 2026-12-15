"""The live server check: the real server (python -m dbat) on a scratch copy of the fixture world, a client over a
real socket logging in and playing, a copyover (the server execs itself, keeping the connection), playing on after
it, a new client after it, then SIGTERM for a clean shutdown. Beside it plays a client of the web port (but with the
poll driver, which can't have one): it is told "restart" at the copyover, logs in again after it, and is told
"shutdown" at the end. Then the server is booted again and stopped by a SIGTERM while nobody is connected. No driver
reaches these: they are the process's own doings.

    python -m dbat.harness.live [--world DIR] [--driver poll|async] [--telnet-only] [port]

--driver picks the game loop's driver: asyncio's (the server's default, net/async_driver.py), or the poll one. It goes
through the environment (DBAT_DRIVER, dbat/settings.py), and the log must show it ran before and after the copyover:
the settings survive the exec.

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

from dbat.consts import AdminLevel
from dbat.harness import th
from dbat.harness.web_client import WebClient
from dbat.races import Race
from dbat.senseis import Sensei

__all__ = ["main"]

ACCOUNT = "Probe\ntester<AT>example.com\nPa55word1\n3\n40\nBuilder\nEmpty\nEmpty\nEmpty\nEmpty\n1\n1\n0\n"


def _prepare(dest: str, world: str | None) -> None:
    """The world (the fixture if None), with the account Probe (no "test": the real data bans names with it) and its
    first character, Builder, an implementor; and Probeb, with Builderb, a player like any other."""
    from dbat.storage.players import save_index, save_player

    here = os.getcwd()
    th.th_use_world(os.path.abspath(world) if world else None)
    g = th.th_boot_at(int(time.time()))  # now, or the server's boot cleans Builder out as too old
    ch = th.th_player_as(g, "Builder", AdminLevel.IMPLEMENTOR, Race.HUMAN, Sensei.ROSHI)
    # saved as an implementor before the copy (the fixture's first player is one anyway; the real data's isn't)
    save_player(ch)
    save_player(th.th_player_as(g, "Builderb", AdminLevel.MORTAL, Race.HUMAN, Sensei.ROSHI))
    save_index(g)
    os.makedirs("user/P-T", exist_ok=True)
    with open("user/P-T/probe.usr", "w", encoding="utf-8", newline="") as fl:
        fl.write(ACCOUNT)
    with open("user/P-T/probeb.usr", "w", encoding="utf-8", newline="") as fl:
        fl.write(ACCOUNT.replace("Probe", "Probeb").replace("Builder", "Builderb"))
    shutil.copytree(os.getcwd(), dest, symlinks=True)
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


def _start(command: list[str], data: str, log: str, driver: str, web_port: int) -> subprocess.Popen[bytes]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("DBAT_")} | {"DBAT_DRIVER": driver}
    if web_port:
        env["DBAT_WEB_PORT"] = str(web_port)
    with open(log, "w") as out:
        return subprocess.Popen(command, cwd=data, stdout=out, stderr=out, env=env)


def _check_driver(log: str, driver: str, problems: list[str]) -> None:
    """asyncio's driver says so at each boot: twice with a copyover between, for asyncio; never, for the poll"""
    with open(log, encoding="latin-1") as f:
        said = f.read().count("The game loop runs on asyncio.")
    if said != (2 if driver == "async" else 0):
        problems.append(f"DBAT_DRIVER={driver}, but asyncio's driver ran {said} times (before and after the copyover)")


def _web_player(web_port: int) -> WebClient:
    c = WebClient(web_port)
    c.log_in("Probeb")
    c.say("say over the web", "over the web")
    return c


def _play(server: subprocess.Popen[bytes], port: int, web_port: int, log: str, problems: list[str]) -> WebClient | None:
    """Log in, copyover, play on, and a new client after it; the same over the web port, if there is one. That client
    is still there at the end."""
    web = _web_player(web_port) if web_port else None
    c = _client(port)
    c.read(1.5)
    c.say("Probe")
    c.say("Pa55word1")
    c.say("1")
    c.say("")
    c.say("1")
    c.say("copyover", 1.0)
    if web is not None and (reason := web.bye(10).d.reason) != "restart":
        problems.append(f"the web client was told {reason} at the copyover")
    if not _wait_for(log, "Copyover recovery initiated", 60):
        problems.append("the copyover didn't come back")
        return None
    c.read(2.0)
    if "You say, 'still here'" not in c.say("say still here", 2.0):
        problems.append("the player can't play on after the copyover")
    newcomer = _client(port)
    if "Enter Username" not in newcomer.read(3.0):
        problems.append("a new client after the copyover isn't greeted")
    if server.poll() is not None:
        problems.append("the server's process ended at the copyover")
    return _web_player(web_port) if web_port else None


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    world = None
    driver = "async"
    telnet_only = False
    while args[:1] in (["--world"], ["--driver"], ["--telnet-only"]):
        if args[0] == "--telnet-only":
            telnet_only = True
            args = args[1:]
            continue
        if args[0] == "--world":
            world = args[1]
        else:
            driver = args[1]
        args = args[2:]
    if driver not in ("poll", "async"):
        print(f"--driver is poll or async, not {driver}")
        return 2
    port = int(args[0]) if args else 4567
    web_port = 0 if telnet_only or driver == "poll" else port + 1
    top = tempfile.mkdtemp(prefix="dbat-live.")
    data = os.path.join(top, "data")
    log = os.path.join(top, "server.out")
    problems: list[str] = []
    web: WebClient | None = None
    _prepare(data, world)
    command = [sys.executable, "-m", "dbat", "-d", ".", str(port)]
    server = _start(command, data, log, driver, web_port)
    try:
        if not _wait_for(log, "Going to sleep", 60):
            problems.append("the server didn't boot")
        else:
            try:
                web = _play(server, port, web_port, log, problems)
            except (AssertionError, OSError) as e:
                problems.append(f"the web client: {e}")
        _stop(server, log, problems, "with players on")
        if web is not None and (reason := web.bye().d.reason) != "shutdown":
            problems.append(f"the web client was told {reason} at the shutdown")
        _check_driver(log, driver, problems)
    finally:
        if server.poll() is None:
            server.kill()

    # booted again, and stopped while asleep, nobody connected
    quiet_log = os.path.join(top, "quiet.out")
    server = _start(command, data, quiet_log, driver, web_port)
    try:
        if not _wait_for(quiet_log, "Going to sleep", 60):
            problems.append("the server didn't boot the second time")
        else:
            _stop(server, quiet_log, problems, "with nobody connected")
    finally:
        if server.poll() is None:
            server.kill()

    for p in problems:
        print(f"FAIL: {p}")
    clients = "telnet and web" if web_port else "telnet"
    print(f"live server ({driver}, {clients}): {'ok' if not problems else 'failed'} (log: {log})")
    if not problems and not os.environ.get("TH_KEEP"):
        shutil.rmtree(top, ignore_errors=True)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
