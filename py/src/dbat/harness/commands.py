"""Every command, with awkward arguments, at several admin levels and in several states, each case run on its own, as
libs/dbat/tests/test_commands.cpp runs them, and compared with the reference (PYTHON_PORT.md §8.3):

    python -m dbat.harness.commands [DIR] [--record] [COMMAND]

The reference is py/tests/reference/commands: Python's own output, in the parts the C++ ran, each run here as the C++
ran it; --record writes it anew. DIR is a transcript to compare with instead, the C++'s old one say.

What a case does is the C++ driver's: a tester of the level, in the state, types the command and the argument, three
pulses pass, the world is audited, and the record has the victim and every tester.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dbat.entities import Character
from dbat.harness import th
from dbat.harness.cases import CaseExit, Tally, fork_case, read_transcripts
from dbat.harness.scene_run import Frame, run_setup
from dbat.harness.scenes import Statement, load_entries
from dbat.harness.techniques import entry_args

__all__ = ["main", "run_shard"]

TRANSCRIPT_TIME = 1800000000
GRID = Path(__file__).resolve().parents[4] / "libs/dbat/tests/scenes/commands.grid"


@dataclass(slots=True)
class state_entry:
    name: str
    setup: list[Statement]


@dataclass(slots=True)
class command_grid:
    skipped: list[str]
    known_failures: list[str]
    arguments: list[str]
    levels: list[int]
    states: list[state_entry]


def load_grid() -> command_grid:
    from dbat.harness.scenes import SceneError

    gr = command_grid([], [], [], [], [])
    for e in load_entries(GRID):
        args, _ = entry_args(e)
        if e.kind == "skip":
            gr.skipped.append(args[0])
        elif e.kind == "known_failure":
            gr.known_failures.append(args[0])
        elif e.kind == "level":
            gr.levels.append(int(args[0]))
        elif e.kind == "state":
            gr.states.append(state_entry(args[0], e.setup))
        elif e.kind == "argument":
            gr.arguments.append(args[0])
        else:
            raise SceneError(f"{e.where}: commands.grid has no {e.kind}")
    return gr


def seed_for(command: str, player: int, state: int, argument: int) -> int:
    """The same seed for a case whatever else runs, so that a shard of the commands sees what the whole run does."""
    mask = 0xFFFFFFFFFFFFFFFF
    h = 14695981039346656037
    for c in command.encode("latin-1"):
        h = ((h ^ c) * 1099511628211) & mask
    h = ((h ^ ((player * 31 + state * 7 + argument) & mask)) * 1099511628211) & mask
    return h % 2147483646 + 1  # the generator needs 1 .. 2^31-2


def run_shard(transcript: str, shard: int, shards: int, only: str | None) -> Tally:
    """Shard `shard` of `shards`, as the C++ ran it, compared with that part's transcript."""
    from dbat.consts import ADMLVL_NONE
    from dbat.entities.objects import read_object
    from dbat.entities.relocate import char_from_room, char_to_room, obj_to_char
    from dbat.entities.world_audit import world_audit
    from dbat.util.formatting import str_format
    from dbat.util.rng import circle_srandom
    from dbat.vnum import obj_vnum, room_vnum

    theirs = read_transcripts([transcript])
    gr = load_grid()
    tally = Tally()
    here = os.getcwd()
    g = th.th_boot_at(TRANSCRIPT_TIME)
    try:

        def place(ch: Character, vnum: room_vnum) -> None:
            char_from_room(g, ch)
            char_to_room(g, ch, vnum)

        victim = th.th_player(g, "Victim", ADMLVL_NONE)
        place(victim, room_vnum(301))
        players: list[Character] = []
        for i, level in enumerate(gr.levels):
            ch = th.th_player(g, f"Tester{chr(ord('A') + i)}", level)
            place(ch, room_vnum(301))
            for vnum in (301, 302, 300):
                obj = read_object(g, obj_vnum(vnum))
                obj_to_char(g, obj, ch)
            players.append(ch)
        chars = [victim, *players]
        for ch in chars:
            th.th_take_output(g, ch)  # what logging in sent them

        def play_case(out: list[str], ch: Character, state: int, line: str, seed: int) -> None:
            circle_srandom(g, seed)
            run_setup(gr.states[state].setup, Frame(g, ch, victim, "", {}, "commands.grid"))
            th.th_type(g, ch, line)
            th.th_pulses(g, 3)
            if world_audit(g, lambda problem: out.append(f"AUDIT: {problem}\n")):
                raise CaseExit(3)
            out.append(th.th_write_case_record(g, chars, False))

        c = 1
        while c < len(g.complete_cmd_info) and not g.complete_cmd_info[c].command.startswith("\n"):
            command = g.complete_cmd_info[c].command.split("\0", 1)[0]  # the table's names end at a '\0'
            index = c
            c += 1
            if command in gr.skipped or command == "RESERVED" or (only and only != command) or index % shards != shard:
                continue
            for p, ch in enumerate(players):
                for s, state in enumerate(gr.states):
                    for a, argument in enumerate(gr.arguments):
                        seed = seed_for(command, p, s, a)
                        line = str_format("{} {}", command, argument)
                        what = str_format("'{}' level {:d} {}", line, ch.admlevel, state.name)
                        outcome = fork_case(lambda out, ch=ch, s=s, line=line, seed=seed: play_case(
                            out, ch, s, line, seed))  # fmt: skip
                        tally.add(what, outcome, theirs.pop(what, None))
    finally:
        th.th_shutdown(g)
        os.chdir(here)
    if not only:
        tally.note_gone(theirs)
    return tally


def main(argv: list[str] | None = None) -> int:
    from dbat.harness.techniques import main as drive

    return drive(argv, "dbat.harness.commands", run_shard)


if __name__ == "__main__":
    sys.exit(main())
