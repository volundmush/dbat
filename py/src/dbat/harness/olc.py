"""Journeys through the OLC editors, as libs/dbat/tests/test_olc.cpp runs them, and compared with its transcript
(PORT_HISTORY.md §8.3):

    python -m dbat.harness.olc [DIR] [--record] [PREFIX]

The reference is py/tests/reference/olc: Python's own output, in the parts the C++ ran, each run here as the C++ ran it;
--record writes it anew. DIR is a transcript to compare with instead, the C++'s old one say. A journey is a builder,
made fresh in the fixture world, typing lines (tests/scenes/olc.grid, then the port's own in
py/tests/scenes/olc_more.grid): commands that open the editors, then what each
menu asks for. "@2 LINE" has the second builder (made on first use, an implementor) type LINE, and "@pulse N" runs N
pulses. After every line the record has what the builder was sent and the state its connection is in, and what a watcher
sees (an implementor standing by, who sees the game's log at its fullest); at the end, every file the journey changed,
in full."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from dbat.consts import AdminLevel
from dbat.database.engine import DATABASE_FILE
from dbat.entities import Character
from dbat.entities.flags import set_flag
from dbat.harness import th
from dbat.harness.cases import CaseExit, Tally, fork_case, read_transcripts
from dbat.harness.legacy_api import SCENE_CONSTANTS
from dbat.harness.login import seed_for
from dbat.harness.scene_run import Frame, run_setup
from dbat.harness.scenes import Statement, load_entries
from dbat.harness.techniques import entry_args
from dbat.structs import GameWorld

__all__ = ["main", "run_shard"]

TRANSCRIPT_TIME = 1700000000  # the clock, stopped
SHOWN_IN_FULL = 65536  # longer changed files are shown by their hash
GRID = Path(__file__).resolve().parents[4] / "libs/dbat/tests/scenes/olc.grid"
# journeys the port added (PORT_HISTORY.md §8.16), after the C++'s, so that theirs keep their places in the shards
MORE_GRID = Path(__file__).resolve().parents[3] / "tests/scenes/olc_more.grid"
MADE_BY_LOGIN = ("plrfiles/", "intro/", "sense/", "user/", "test.log")


@dataclass(slots=True)
class journey:
    name: str
    admlevel: AdminLevel
    lines: list[str] = field(default_factory=list[str])
    setup: list[Statement] | None = None  # after the builder is made


def load_grid() -> list[journey]:
    from dbat.harness.scenes import SceneError

    out: list[journey] = []
    for e in [e for grid in (GRID, MORE_GRID) for e in load_entries(grid)]:
        args, _ = entry_args(e)
        if e.kind == "journey":
            level = e.options.get("level")
            j = journey(
                str(args[0]), AdminLevel.IMPLEMENTOR if level is None else AdminLevel(int(_option_value(level)))
            )
            if e.setup:
                j.setup = e.setup
            out.append(j)
        elif e.kind == "line" and out:
            out[-1].lines.append(str(args[0]))
        else:
            raise SceneError(f"{e.where}: an OLC grid has no {e.kind} here")
    return out


def _option_value(v: object) -> int:
    """An option's value: a number, or a constant's name."""
    import dbat.consts as consts

    if isinstance(v, int):
        return v
    named = getattr(v, "name", None)  # a constant's name, as the scene language reads it
    text = named if isinstance(named, str) else str(v)
    return (
        int(text)
        if text.lstrip("-").isdigit()
        else int(SCENE_CONSTANTS[text] if text in SCENE_CONSTANTS else getattr(consts, text))
    )


def _hash_of(data: bytes) -> int:
    h = 14695981039346656037
    for c in data:
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h


def _as_written(text: str) -> str:
    """Text as the C++ wrote it, read back one character per byte, as its transcript is."""
    from dbat.util.encoding import encode

    return encode(text).decode("latin-1")


def _write_context_help() -> None:
    """Every context help entry gives its own number, so a journey asking for help shows which one the editor chose"""
    with open("text/contexthelp", "w", encoding="latin-1") as f:
        for context in range(200):  # past the last; the game passes over those
            f.write(f"#{context:d}\nContext help {context:d}.~\n")


def _files_under(top: str) -> list[str]:
    out: list[str] = []
    for root, _, names in os.walk(top):
        for name in names:
            path = os.path.join(root, name)
            if os.path.isfile(path):
                out.append(os.path.relpath(path, top))
    return out


def _changed_files(original: str, out: list[str]) -> None:
    """Every file under here that differs from the same file under original, or that it lacks, in name order; then
    every file the original has that is gone"""
    here = sorted(_files_under("."))
    gone = sorted(n for n in _files_under(original) if not os.path.exists(n) and not n.startswith(DATABASE_FILE))
    for name in here:
        # the report, and the files making the builders writes, the same in every journey
        if name.startswith(("case-", *MADE_BY_LOGIN, DATABASE_FILE)):
            continue
        with open(name, "rb") as f:
            data = f.read()
        before = os.path.join(original, name)
        existed = os.path.exists(before)
        if existed:
            with open(before, "rb") as f:
                if f.read() == data:
                    continue
        what = "changed" if existed else "new"
        if len(data) > SHOWN_IN_FULL:
            out.append(f"== {what} {name}: {len(data):d} bytes, hash {_hash_of(data):x}\n")
        else:
            out.append(f"== {what} {name}: {len(data):d} bytes\n{data.decode('latin-1')}\n== end\n")
    for name in gone:
        out.append(f"== gone {name}\n")


def _builder(g: GameWorld, name: str, admlevel: AdminLevel) -> Character:
    """A builder, who sees the whole of the game's log"""
    from dbat.consts import PrefFlag

    ch = th.th_player(g, name, admlevel)
    set_flag(ch, PrefFlag.LOG1, True)
    set_flag(ch, PrefFlag.LOG2, True)
    th.th_take_output(ch)
    return ch


def _show_output(out: list[str], who: str, ch: Character) -> None:
    """What ch has been sent since last time, and the state its connection is in"""
    g = ch.world
    d = ch.desc
    if d is None or not any(other is d for _, other in g.descriptors.visit()):
        out.append(f"{who}(no connection)\n")
        return
    text = th.th_output(ch)
    if who and not text:  # the others are shown only when they're sent something
        return
    out.append(f"{who}{_as_written(text)}\n[state {d.state.id:d}]\n")
    th.th_take_output(ch)


class _stderr_into:
    """The C++ case points stdout and stderr at the same file: stdout is buffered in blocks of 4096 bytes, and stderr
    isn't, so what goes to stderr lands where the last full block of stdout ended."""

    BLOCK = 4096

    def __init__(self, out: list[str]) -> None:
        self.out = out
        self.inserts: list[tuple[int, str]] = []

    def write(self, s: str) -> int:
        written = sum(len(x) for x in self.out)
        self.inserts.append((written - written % self.BLOCK, _as_written(s)))
        return len(s)

    def flush(self) -> None:
        pass

    def merge(self) -> None:
        """The record as the file has it."""
        text = "".join(self.out)
        for at, s in reversed(self.inserts):
            text = text[:at] + s + text[at:]
        self.out[:] = [text]


def _play(g: GameWorld, j: journey, own: str, out: list[str]) -> None:
    err = _stderr_into(out)
    sys.stderr = err
    try:
        _play_in(g, j, own, out)
    finally:
        err.merge()


def _play_in(g: GameWorld, j: journey, own: str, out: list[str]) -> None:
    from dbat.entities.world_audit import world_audit
    from dbat.util.rng import circle_srandom
    from dbat.util.stringutils import parse_int

    original = os.getcwd()
    # each journey plays in its own copy of the world, so the files one saves aren't there for the next
    shutil.copytree(".", os.path.join(own, "data"), symlinks=True)
    os.chdir(os.path.join(own, "data"))
    th.th_reopen_world(g)

    circle_srandom(g, seed_for(j.name))
    watcher = _builder(g, "Watcher", AdminLevel.IMPLEMENTOR)
    ch = _builder(g, "Builder", j.admlevel)
    second: Character | None = None
    if j.setup is not None:
        run_setup(j.setup, Frame(g, ch, None, "olc", {}, "olc.grid"))
    th.th_take_output(ch)
    th.th_take_output(watcher)
    for line in j.lines:
        if line.startswith("@pulse "):
            th.th_pulses(g, parse_int(line[7:]))
            out.append(f"{line}\n")
            _show_output(out, "", ch)
            _show_output(out, "w: ", watcher)
            continue
        if line.startswith("@2 "):
            if second is None:
                second = _builder(g, "Second", AdminLevel.IMPLEMENTOR)
            out.append(f"2> {line[3:]}\n")
            assert second.desc is not None
            th.th_type_at(second.desc, line[3:])
            _show_output(out, "2: ", second)
            _show_output(out, "", ch)
            _show_output(out, "w: ", watcher)
            continue
        out.append(f"> {line}\n")
        assert ch.desc is not None
        th.th_type_at(ch.desc, line)
        _show_output(out, "", ch)
        if second is not None:
            _show_output(out, "2: ", second)
        _show_output(out, "w: ", watcher)
    out.append(f"rng {g.rng_seed:d}\n")
    if world_audit(g, lambda problem: out.append(f"AUDIT: {problem}\n")):
        raise CaseExit(3)
    th.th_world_files(g)  # (the world's files, as the database has them)
    _changed_files(original, out)


def run_shard(transcript: str, shard: int, shards: int, only: str | None) -> Tally:
    """Shard `shard` of `shards`, as the C++ ran it, compared with that part's transcript."""
    theirs = read_transcripts([transcript])
    journeys = load_grid()
    tally = Tally()
    here = os.getcwd()
    th.th_before_boot(_write_context_help)
    g = th.th_boot_at(TRANSCRIPT_TIME)
    try:
        for i, j in enumerate(journeys):
            if i % shards != shard or (only and not j.name.startswith(only)):
                continue
            own = os.path.join(tempfile.gettempdir(), f"dbat-olc-{os.getpid()}-{i}")
            outcome = fork_case(lambda out, j=j, own=own: _play(g, j, own, out))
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

    return drive(argv, "dbat.harness.olc", run_shard)


if __name__ == "__main__":
    sys.exit(main())
