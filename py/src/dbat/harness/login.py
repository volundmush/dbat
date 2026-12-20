"""Journeys through the login and chargen menus, each over a real connection, as libs/dbat/tests/test_login.cpp runs
them, and compared with the reference (PORT_HISTORY.md §8.3):

    python -m dbat.harness.login [DIR] [--record] [PREFIX]

The reference is py/tests/reference/login: Python's own output, in the parts the C++ ran, each run here as the C++ ran
it; --record writes it anew. DIR is a transcript to compare with instead, the C++'s old one say. A journey is the lines
a client types from connecting (tests/scenes/login.grid). Lines starting with @ are the client's own doings: @connect
(again, as a new connection), @leave (hang up), @pulse N (run N pulses), and the network journeys' @raw, @fill, @lines,
@output, @sndbuf, @drain, @stall, @eof, @text, @colours and @show. Each journey runs in its own process, in its own copy
of the world, with its own seed and the clock stopped. After every line the record has what the client was sent and the
state its connection is in; at the end, the account and player files the journey left."""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from dbat.consts import ConnectionState
from dbat.harness import th
from dbat.harness.cases import CaseExit, Tally, fork_case, read_transcripts
from dbat.harness.scene_run import Frame, run_setup
from dbat.harness.scenes import Statement, load_entries
from dbat.harness.techniques import entry_args
from dbat.harness.telnet_link import TelnetLink
from dbat.harness.transport import Transport
from dbat.net.link import Link
from dbat.structs import GameWorld
lazy from dbat.net.session import GameSession

__all__ = ["main", "run_shard"]

TRANSCRIPT_TIME = 1700000000  # the clock, stopped
GRID = Path(__file__).resolve().parents[4] / "libs/dbat/tests/scenes/login.grid"
# Python's own journeys (the C++ grid is frozen), which may also use a scene entry (its indented statements run with att
# the client's character, where it stands among the lines) and the @client NAME doing (to that client, connected the
# first time it's named; the first is "main")
MORE_GRID = Path(__file__).resolve().parents[3] / "tests/scenes/login_more.grid"


@dataclass(slots=True)
class journey:
    name: str
    lines: list[str] = field(default_factory=list[str])
    setup: list[Statement] | None = None  # before connecting
    by_state: list[tuple[int, str]] = field(default_factory=list[tuple[int, str]])  # after the lines, by state
    drive: bool = False
    after: list[str] = field(default_factory=list[str])  # typed once in the game, as the lines are
    scenes: dict[str, list[Statement]] = field(default_factory=dict[str, list[Statement]])  # "@scene N"'s statements


@dataclass(slots=True)
class login_grid:
    journeys: list[journey] = field(default_factory=list[journey])
    defaults: list[tuple[int, str]] = field(default_factory=list[tuple[int, str]])  # "1" for the rest


def load_grid() -> login_grid:
    from dbat.harness.scenes import SceneError

    gr = login_grid()
    in_after = False  # where a scene entry goes: among the lines, or the afters
    entries = [e for path, inputs in ((GRID, ()), (MORE_GRID, ("att",))) for e in load_entries(path, inputs)]
    for e in entries:
        args, flags = entry_args(e)
        if e.kind == "journey":
            j = journey(str(args[0]), drive="drive" in flags)
            if e.setup:
                j.setup = e.setup
            gr.journeys.append(j)
            in_after = False
        elif e.kind == "default_answer":
            gr.defaults.append((int(args[0]), str(args[1])))
        elif not gr.journeys:
            raise SceneError(f"{e.where}: a {e.kind} before any journey")
        elif e.kind == "line":
            gr.journeys[-1].lines.append(str(args[0]))
            in_after = False
        elif e.kind == "scene":
            j = gr.journeys[-1]
            key = f"@scene {len(j.scenes):d}"
            j.scenes[key] = e.setup
            (j.after if in_after else j.lines).append(key)
        elif e.kind == "answer":
            gr.journeys[-1].by_state.append((int(args[0]), str(args[1])))
        elif e.kind == "after":
            gr.journeys[-1].after.append(str(args[0]))
            in_after = True
        else:
            raise SceneError(f"{e.where}: login.grid has no {e.kind}")
    return gr


def seed_for(what: str) -> int:
    """The C++'s, which an unsigned long wraps: h * 33 + each byte."""
    h = 5381
    for c in what.encode("latin-1"):
        h = (h * 33 + c) & 0xFFFFFFFFFFFFFFFF
    return h


def _hash_of(data: bytes) -> int:
    h = 14695981039346656037
    for c in data:
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


@dataclass(slots=True)
class _client:
    """One client: the game's end of the connection and the client's."""

    d: GameSession | None = None
    peer: int = -1


class _journey_run:
    """A journey played: its record, as the C++ driver prints it."""

    def __init__(self, g: GameWorld, out: list[str], j: journey, link: Callable[[Transport], Link]) -> None:
        self.link = link
        self.g = g
        self.out = out
        self.j = j
        self.c = _client()
        self.clients = {"main": self.c}

    def print(self, text: str) -> None:
        self.out.append(text)

    def received(self) -> str:
        """What the game has sent the client (one character for each byte, as the C++ record holds it)."""
        from dbat.net.link import FlushResult

        c = self.c
        if c.d is None or c.peer < 0:
            return ""
        if c.d.link.pending and c.d.flush() is FlushResult.LOST:
            return ""
        got = b""
        while True:
            try:
                chunk = os.read(c.peer, 32768)
            except BlockingIOError, InterruptedError:
                break
            except OSError:
                break
            if not chunk:
                break
            got += chunk
        return got.decode("latin-1")

    def still_connected(self) -> bool:
        return self.c.d is not None and any(d is self.c.d for _, d in self.g.descriptors.visit())

    def connect(self) -> None:
        self.c.d, self.c.peer = th.th_connect(self.g, self.link)
        self.print(f"@connect\n{self.received()}\n")

    def leave(self) -> None:
        if self.c.peer >= 0:
            os.close(self.c.peer)
        self.c.peer = -1
        th.th_pulses(self.g, 1)  # the game notices the hang-up
        self.c.d = None
        self.print("@leave\n")

    def type(self, line: str) -> None:
        typed = (line + "\r\n").encode("utf-8", "surrogateescape")
        d = self.c.d
        assert d is not None
        is_open = th.th_send(d, self.c.peer, typed)
        self.print(f"> {line}\n" + (self.received() if is_open else "(closed)\n"))
        if is_open and self.still_connected():
            self.print(f"\n[state {d.state.id:d}]\n")

    def answer_for(self, gr: login_grid, j: journey, state: int, used: list[int]) -> str:
        """The next answer for this state: the journey's own in turn, then the defaults in turn, then "1"."""
        n = used[state]
        for lst in (j.by_state, gr.defaults):
            for st, text in lst:
                if st == state:
                    if n == 0:
                        return text
                    n -= 1
        return "1"

    def drive(self, gr: login_grid, j: journey) -> None:
        """Answers by state, until in the game, gone, or the same answer has gone round too long."""

        used = [0] * 256
        last = -1
        repeats = 0
        for _ in range(200):
            if self.c.d is None or not self.still_connected():
                return
            state = self.c.d.state.id
            if state == ConnectionState.PLAYING.id:
                return
            repeats = repeats + 1 if state == last else 0
            last = state
            if repeats > 40:
                self.print(f"(stuck in state {state:d})\n")
                return
            line = self.answer_for(gr, j, state, used)
            used[state] += 1
            self.type(line)

    def summary(self, text: str) -> str:
        """A long text as its length, hash and last bytes."""
        tail = text[-120:] if len(text) > 120 else text
        return f"({len(text):d} bytes, hash {_hash_of(text.encode('latin-1')):x}; ending: {tail})\n"

    def send_bytes(self, label: str, data: bytes, summarized: bool) -> None:
        """Sends bytes exactly as they are, shown as label."""
        d = self.c.d
        assert d is not None
        is_open = th.th_send(d, self.c.peer, data)
        got = self.received() if is_open else "(closed)\n"
        self.print(f"> {label}\n" + (self.summary(got) if summarized and is_open else got))
        if is_open and self.still_connected():
            self.print(f"\n[state {d.state.id:d}]\n")

    def network_line(self, line: str) -> bool:
        """The network journeys' own doings; False if line isn't one."""
        import socket as _socket

        from dbat.net.link import ReadResult

        c = self.c
        d = c.d
        assert d is not None
        if line.startswith("@raw "):
            self.send_bytes(line, _unescape(line[5:]), False)
        elif line.startswith("@fill ") and (m := _number(line, 6)) is not None:
            n, at = m
            self.send_bytes(line, line[at].encode("latin-1") * n, True)
        elif line.startswith("@lines ") and (m := _number(line, 7)) is not None:
            n, at = m
            self.send_bytes(line, ((line[at:] + "\r\n") * max(n, 0)).encode("latin-1"), True)
        elif line.startswith("@output ") and len(parts := line[8:].split()) >= 2:
            # text for the client straight into its output, n pieces of length (each ending in a newline)
            n, length = int(parts[0]), int(parts[1])
            for _ in range(n):
                d.send("o" * (length - 2) + "\r\n")
            self.print(f"> {line}\n" + self.summary(self.received()))
        elif line.startswith("@text ") and (m := _number(line, 6)) is not None:
            # one text of n copies of a piece, straight into the client's output
            n, at = m
            d.send(_unescape(line[at:]).decode("latin-1") * max(n, 0))
            got = self.received()
            self.print(f"> {line}\n" + (self.summary(got) if len(got) > 400 else got))
        elif line.startswith("@colours "):
            # one text of n colour codes, which grows past the pending buffer when they are turned into ANSI
            d.send("@R" * max(int(line[9:].split()[0]), 0))
            self.print(f"> {line}\n" + self.summary(self.received()))
        elif line.startswith("@stall "):
            # sends n times without the client reading: the socket fills
            n = int(line[7:].split()[0])
            while n > 0 and self.still_connected() and d.link.pending:
                d.flush()
                n -= 1
            left = len(th.th_sent(d).text) if self.still_connected() else 0
            self.print(f"{line}\n{left} bytes still waiting\n")
        elif line == "@eof":
            # the client closes its sending side: the game reads the end of the stream
            sock = _socket.socket(fileno=os.dup(c.peer))  # a duplicate: shutdown() acts on the socket itself
            sock.shutdown(_socket.SHUT_WR)
            sock.close()
            is_open = d.read() is not ReadResult.LOST
            if not is_open:
                d.close()
            self.print(f"> {line}\n" + ("(still open)" if is_open else "(closed)") + "\n")
        elif line == "@drain":
            got = ""
            rounds = 0
            while rounds < 100 and self.still_connected() and d.link.pending:
                got += self.received()
                rounds += 1
            self.print(f"> {line}\n" + self.summary(got))
        elif line.startswith("@sndbuf "):
            n = int(line[8:].split()[0])
            for fd, opt in ((th.th_telnet(d).transport.handle, _socket.SO_SNDBUF), (c.peer, _socket.SO_RCVBUF)):
                sock = _socket.socket(fileno=fd)
                sock.setsockopt(_socket.SOL_SOCKET, opt, n)
                sock.detach()
            self.print(f"{line}\n")
        elif line == "@show":
            self.print(f"> {line}\n" + self.received())
        else:
            return False
        return True

    def lines(self, lst: list[str]) -> None:
        for line in lst:
            if line.startswith("@client "):
                name = line[8:].strip()
                self.print(f"{line}\n")
                if name in self.clients:
                    self.c = self.clients[name]
                else:
                    self.c = self.clients[name] = _client()
                    self.connect()
                continue
            if line == "@connect":
                self.connect()
                continue
            if line == "@leave":
                self.leave()
                continue
            if line.startswith("@pulse "):
                th.th_pulses(self.g, int(line[7:]))
                self.print(f"{line}\n")
                continue
            if self.c.d is None or not self.still_connected():
                self.print(f"> {line}\n(closed)\n")
                continue
            if line.startswith("@scene "):
                run_setup(self.j.scenes[line], Frame(self.g, self.c.d.character, None, "login", {}, "login_more.grid"))
                self.print(f"{line}\n")
                continue
            if line.startswith("@") and self.network_line(line):
                continue
            self.type(line)


def _number(line: str, start: int) -> tuple[int, int] | None:
    """sscanf("%d %n") from start: the number there, and where what follows it (past its spaces) begins."""
    m = re.compile(r"\s*([-+]?\d+)\s*").match(line, start)
    if m is None:
        return None
    return int(m[1]), m.end()


def _unescape(text: str) -> bytes:
    """text with C's escapes (\\r \\n \\t \\b \\\\ \\xNN) made the bytes they stand for."""
    out = bytearray()
    i = 0
    while i < len(text):
        ch = text[i]
        if ch != "\\" or i + 1 == len(text):
            out += ch.encode("latin-1")
            i += 1
            continue
        i += 1
        e = text[i]
        if e == "r":
            out += b"\r"
        elif e == "n":
            out += b"\n"
        elif e == "t":
            out += b"\t"
        elif e == "b":
            out += b"\b"
        elif e == "x":
            out.append(int(text[i + 1 : i + 3], 16))
            i += 2
        else:
            out += e.encode("latin-1")
        i += 1
    return bytes(out)


def _list_files(out: list[str], directory: str) -> None:
    """Every file under directory, with its length and hash, in name order."""
    try:
        names = sorted(n for n in os.listdir(directory) if not n.startswith("."))
    except OSError:
        return
    for name in names:
        path = f"{directory}/{name}"
        if os.path.isdir(path):
            _list_files(out, path)
            continue
        with open(path, "rb") as f:
            data = f.read()
        out.append(f"== file {path}: {len(data):d} bytes, hash {_hash_of(data):x}\n")


def _play(
    g: GameWorld, gr: login_grid, j: journey, own: str, out: list[str], link: Callable[[Transport], Link]
) -> None:
    from dbat.entities.world_audit import world_audit
    from dbat.util.rng import circle_srandom

    # each journey plays in its own copy of the world, so the files one saves aren't there for the next
    shutil.copytree(".", os.path.join(own, "data"), symlinks=True)
    os.chdir(os.path.join(own, "data"))
    th.th_reopen_world(g)  # (its own database: the copy's)

    circle_srandom(g, seed_for(j.name))
    if j.setup is not None:
        run_setup(j.setup, Frame(g, None, None, "login", {}, "login.grid"))
    run = _journey_run(g, out, j, link)
    run.connect()
    run.lines(j.lines)
    if j.drive:
        run.drive(gr, j)
    run.lines(j.after)
    out.append(f"rng {g.rng_seed:d}\n")
    th.th_state_files(g)  # (the players' files, as the game wrote them before M2)
    _list_files(out, "user")
    _list_files(out, "plrfiles")
    if world_audit(g, lambda problem: out.append(f"AUDIT: {problem}\n")):
        raise CaseExit(3)


def run_shard(
    transcript: str,
    shard: int,
    shards: int,
    only: str | None,
    *,
    link: Callable[[Transport], Link] = TelnetLink,
    leave_out: Callable[[journey], bool] = lambda _: False,
) -> Tally:
    """Shard `shard` of `shards`, as the C++ ran it, compared with that part's transcript. (For harness/both.py: the
    link each client has, and the journeys it can't play.)"""
    theirs = read_transcripts([transcript])
    gr = load_grid()
    tally = Tally()
    here = os.getcwd()
    g = th.th_boot_at(TRANSCRIPT_TIME)
    try:
        for i, j in enumerate(gr.journeys):
            if i % shards != shard or (only and not j.name.startswith(only)):
                continue
            if leave_out(j):
                theirs.pop(j.name, None)
                continue
            own = os.path.join(tempfile.gettempdir(), f"dbat-login-{os.getpid()}-{i}")
            outcome = fork_case(lambda out, j=j, own=own: _play(g, gr, j, own, out, link))
            shutil.rmtree(own, ignore_errors=True)
            tally.add(j.name, outcome, theirs.pop(j.name, None))
    finally:
        th.th_shutdown(g)
        os.chdir(here)
    if not only:
        tally.note_gone(theirs)
    return tally


def main(argv: list[str] | None = None) -> int:
    from dbat.harness.techniques import main as drive

    return drive(argv, "dbat.harness.login", run_shard)


if __name__ == "__main__":
    sys.exit(main())
