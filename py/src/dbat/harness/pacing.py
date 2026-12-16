"""The pacing check (PYTHON_PORT.md §9.2, S1): how steadily the driver runs the game's passes, on the fixture world,
with real clients over TCP. The runs are of the asyncio driver: on the standard event loop (async), on uvloop, on Weft
with a web port (weft), that last with the players on WebSockets instead of telnet (web), and with the accounts in a
database and clients logging in over the REST API all the time (rest). Each serves the world
twice, with players idle and with every player typing all the time; the report has the pulses a second, the gaps
between passes (one pass is due every 100 ms) and the process time used.

    python -m dbat.harness.pacing [--seconds N] [--players N] [--gc-off]

Each run is a subprocess of its own (`--one DRIVER LOAD`), so no signal handler or world state carries over. The
driver is the real one; only GameLoop.finish_pass is wrapped, to note when each pass ends."""

from __future__ import annotations

import gc
import itertools
import json
import os
import signal
import socket
import statistics
import string
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from dbat.consts import AdminLevel
from dbat.harness import th
from dbat.loop.clock import PULSE_TIME
from dbat.loop.game_loop import GameLoop
from dbat.net import platform
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.util.log import set_logfile

__all__ = ["main"]

DRIVERS = ("async", "uvloop", "weft", "web", "rest")
REST_CLIENTS = 4  # each logging in over and over, to an account of its own
LOADS = ("idle", "busy")
WARM_UP = 6.0  # seconds for every player to log in before the passes are timed
BUSY_EVERY = 0.25  # seconds between a busy player's commands: well within one a pass, the most the game runs, so the
# queue never reaches the flood limit (MAX_QUEUED_INPUT)


class _TimedLoop(GameLoop):
    """GameLoop, noting when each pass ends (and the pulse count with it)."""

    ends: list[tuple[float, int, int]] = []  # noqa: RUF012 (one loop a process)

    def finish_pass(self) -> None:
        _TimedLoop.ends.append((time.monotonic(), self.g.pulse, self.g.descriptors.size()))
        GameLoop.finish_pass(self)


def _account(letter: str) -> str:
    slots = f"Builder{letter}\nEmpty\nEmpty\nEmpty\nEmpty\n"
    return f"Probe{letter}\ntester<AT>example.com\nPa55word1\n3\n40\n{slots}1\n1\n0\n"


@dataclass(slots=True)
class _Player:
    letter: str
    port: int
    busy: bool
    until: float

    def play(self) -> None:
        sock = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        sock.settimeout(0.05)

        def say(line: str, wait: float) -> None:
            sock.sendall(line.encode() + b"\r\n")
            end = time.monotonic() + wait
            while time.monotonic() < end:
                try:
                    if not sock.recv(65536):
                        return
                except TimeoutError:
                    pass

        say("", 1.0)  # the greeting
        for line in (f"Probe{self.letter}", "Pa55word1", "1", "", "1"):
            say(line, 0.6)
        lines = ("look", "score", "say pacing")
        n = 0
        while time.monotonic() < self.until:
            if self.busy:
                say(lines[n % len(lines)], BUSY_EVERY)
                n += 1
            else:
                time.sleep(0.05)
        sock.close()


class _WebPlayer(_Player):
    """The same player, over the web port"""

    def play(self) -> None:
        from websockets.sync.client import connect
        from websockets.typing import Subprotocol

        from dbat.net import protocol as p

        url = f"ws://127.0.0.1:{self.port}/play"
        while True:  # until the port is open, which is once the driver runs
            try:
                socket.create_connection(("127.0.0.1", self.port)).close()
                break
            except ConnectionRefusedError:
                time.sleep(0.05)
        with connect(url, subprotocols=[Subprotocol(p.PROTOCOL)], proxy=None) as ws:
            ws.send(p.encode(p.Hello()))

            def say(line: str | None, wait: float) -> None:
                if line is not None:
                    ws.send(p.encode(p.Command(d=p.CommandData(line=line))))
                end = time.monotonic() + wait
                while (left := end - time.monotonic()) > 0:
                    try:
                        ws.recv(timeout=left)
                    except TimeoutError:
                        return

            say(None, 1.0)  # the greeting
            for line in (f"Probe{self.letter}", "Pa55word1", "1", "", "1"):
                say(line, 0.6)
            lines = ("look", "score", "say pacing")
            n = 0
            while time.monotonic() < self.until:
                say(lines[n % len(lines)] if self.busy else None, BUSY_EVERY)
                n += 1


@dataclass(slots=True)
class _RestClient:
    """One logging in, and asking for its characters, over and over"""

    letter: str
    port: int
    until: float
    logins: int = 0

    def play(self) -> None:
        import httpx

        with httpx.Client(base_url=f"http://127.0.0.1:{self.port}/api/v1", trust_env=False) as c:
            while time.monotonic() < self.until:
                try:
                    tokens = c.post("/auth/login", json={"name": f"Probe{self.letter}", "password": "Pa55word1"}).json()
                    bearer = {"Authorization": f"Bearer {tokens['access_token']}"}
                    c.get("/accounts/me/characters", headers=bearer).raise_for_status()
                    self.logins += 1
                except httpx.ConnectError:  # the port isn't open yet
                    time.sleep(0.05)


def _free_port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as s:
        return s.getsockname()[1]


def _one(driver: str, load: str, seconds: float, players: int, gc_off: bool) -> dict[str, float]:
    """One run, as a dict of its numbers."""
    letters = string.ascii_lowercase[:players]
    g = th.th_boot_at(1_800_000_000)
    os.makedirs("user/P-T", exist_ok=True)
    for letter in letters:
        th.th_player_as(g, f"Builder{letter}", AdminLevel.MORTAL, Race.HUMAN, Sensei.ROSHI)
        with open(f"user/P-T/probe{letter}.usr", "w", encoding="utf-8", newline="") as f:
            f.write(_account(letter))
    th.th_stop(g)
    g = th.th_start_again(1_800_000_000)
    g.listener = platform.listen_on("127.0.0.1", 0)
    with socket.socket(fileno=os.dup(g.listener)) as s:
        port = s.getsockname()[1]
    if driver == "rest":
        from dbat.database.accounts import SqlAccounts
        from dbat.database.engine import DATABASE_FILE, open_database
        from dbat.import_accounts import import_accounts

        import_accounts(Path.cwd())
        g.accounts = SqlAccounts(open_database(DATABASE_FILE))
    heard = platform.SignalFlags()
    platform.install_signals(heard)
    loop = _TimedLoop(g)

    start = time.monotonic()
    timed_from, until = start + WARM_UP, start + WARM_UP + seconds
    web_port = _free_port()
    kind, to = (_WebPlayer, web_port) if driver == "web" else (_Player, port)
    clients = [threading.Thread(target=kind(c, to, load == "busy", until).play, daemon=True) for c in letters]
    askers = [_RestClient(c, web_port, until) for c in letters[:REST_CLIENTS]] if driver == "rest" else []
    clients += [threading.Thread(target=asker.play, daemon=True) for asker in askers]
    for c in clients:
        c.start()

    cpu: list[float] = []

    def stopper() -> None:
        time.sleep(max(0.0, timed_from - time.monotonic()))
        cpu.append(time.process_time())
        time.sleep(max(0.0, until - time.monotonic()))
        cpu.append(time.process_time())
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=stopper, daemon=True).start()
    if gc_off:
        gc.disable()
    match driver:
        case "async":
            from dbat.net.async_driver import AsyncDriver

            AsyncDriver(loop, heard).run()
        case "weft" | "web" | "rest":
            from dbat.net.async_driver import AsyncDriver
            from dbat.net.web import WebServer
            from dbat.net.web_port import WebOptions

            AsyncDriver(loop, heard, web=WebServer(WebOptions(web_port))).run()
        case _:
            import uvloop

            from dbat.net.async_driver import AsyncDriver

            AsyncDriver(loop, heard, loop_factory=uvloop.new_event_loop).run()
    th.th_shutdown(g)
    set_logfile(sys.stderr)

    timed = [(t, p) for t, p, _ in _TimedLoop.ends if timed_from <= t <= until]
    counts = [n for t, _, n in _TimedLoop.ends if timed_from <= t <= until] or [0]
    gaps = [b - a for (a, _), (b, _) in itertools.pairwise(timed)]
    span = timed[-1][0] - timed[0][0] if len(timed) > 1 else 0.0
    gaps_ms = sorted(gap * 1000 for gap in gaps) or [0.0]
    return {
        "players": max(counts),
        "fewest": min(counts),
        "logins": sum(asker.logins for asker in askers),
        "passes": len(timed),
        "pulses_per_second": (timed[-1][1] - timed[0][1]) / span if span else 0.0,
        "gap_mean_ms": statistics.fmean(gaps_ms),
        "gap_p99_ms": gaps_ms[min(len(gaps_ms) - 1, int(len(gaps_ms) * 0.99))],
        "gap_max_ms": gaps_ms[-1],
        "late_passes": sum(1 for gap in gaps_ms if gap > PULSE_TIME * 1000 * 1.5),
        "cpu_percent": 100 * (cpu[1] - cpu[0]) / seconds if len(cpu) == 2 else 0.0,
    }


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    seconds, players, gc_off = 20.0, 10, False
    if args[:1] == ["--one"]:
        driver, load, seconds, players, gc_off = args[1], args[2], float(args[3]), int(args[4]), args[5] == "1"
        print(json.dumps(_one(driver, load, seconds, players, gc_off)))
        return 0
    while args:
        match args.pop(0):
            case "--seconds":
                seconds = float(args.pop(0))
            case "--players":
                players = int(args.pop(0))
            case "--gc-off":
                gc_off = True
            case other:
                print(f"unknown option {other}")
                return 2

    print(f"{seconds:g} s timed after a {WARM_UP:g} s warm-up, {players} players, gc {'off' if gc_off else 'on'}")
    print(f"{'driver':8} {'load':5} {'players':>7} {'fewest':>6} {'passes':>6} {'pulses/s':>8} {'mean ms':>8} "
          f"{'p99 ms':>7} {'max ms':>7} {'late':>5} {'cpu %':>6}")  # fmt: skip
    for driver in DRIVERS:
        for load in LOADS:
            command = [sys.executable, "-m", "dbat.harness.pacing", "--one", driver, load, str(seconds), str(players),
                       "1" if gc_off else "0"]  # fmt: skip
            done = subprocess.run(command, capture_output=True, text=True, check=False)
            if done.returncode != 0 or not done.stdout.strip():
                print(f"{driver:8} {load:5} failed: {done.stderr.strip().splitlines()[-1:]}")
                continue
            r = json.loads(done.stdout.strip().splitlines()[-1])
            print(f"{driver:8} {load:5} {r['players']:>7} {r['fewest']:>6} {r['passes']:>6} "
                  f"{r['pulses_per_second']:>8.2f} {r['gap_mean_ms']:>8.1f} {r['gap_p99_ms']:>7.1f} "
                  f"{r['gap_max_ms']:>7.1f} {r['late_passes']:>5} {r['cpu_percent']:>6.1f}"
                  + (f"  ({r['logins']} REST logins)" if r["logins"] else ""))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
