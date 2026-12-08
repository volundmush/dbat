"""The attacks' grid and the scenes, each case run on its own, as libs/dbat/tests/test_techniques.cpp runs them, and
compared with the reference (PYTHON_PORT.md §8.3):

    python -m dbat.harness.techniques [DIR] [--record] [COMMAND]

The reference is py/tests/reference/techniques: Python's own output, in the parts the C++ ran (shardK.txt.zst), which
--record writes anew; DIR is a transcript to compare with instead, the C++'s old one say (shardK.txt). The cases of one
part run in one process, in order, and what one leaves
saved on disk the next finds, so a part is run here as the C++ ran it: shard K of N, in a directory of its own. With
no --shard, every part runs, at once, in processes of their own.

What a case does is the C++ driver's, line for line: the attacker, the victim and the dummy in the arena, the attack's
skill and perfection, the defences, a seed of its own; the line typed, a pulse, the world audit, and the record.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from dbat.consts import AdminLevel, WearSlot
from dbat.entities import Character
from dbat.harness import th
from dbat.harness.cases import REFERENCE, CaseExit, Tally, fork_case, read_transcripts, write_transcript
from dbat.harness.scene_run import Frame, run_setup
from dbat.harness.scenes import Entry, Name, Scene, Statement, load_entries, load_scenes
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld

__all__ = ["main", "run_shard"]

TRANSCRIPT_TIME = 1800000000
SCENES = Path(__file__).resolve().parents[4] / "libs/dbat/tests/scenes"
# Python's own scenes (the main loop's services, PYTHON_PORT.md §8.18), after the C++'s, so no case of theirs moves
MORE_SCENES = Path(__file__).resolve().parents[3] / "tests/scenes/loop_more.scenes"
# and the Pythonic sweep's (PYTHON_PORT.md §8.19), after those
SWEEP_SCENES = Path(__file__).resolve().parents[3] / "tests/scenes/sweep_more.scenes"
# the parts in order, as all_scenes() has them
PARTS = ("offense", "dispatchers", "informative", "items_wizard", "other", "misc", "wizard", "items", "comm",
         "movement", "social")  # fmt: skip


@dataclass(slots=True)
class attacks_entry:
    command: str
    skill: Skill | None
    beast: bool  # only mobs make it, when they fight, by do_COMMAND: a critter makes it in the attacker's place
    area: bool  # it catches everyone, and takes no target: just the charge


@dataclass(slots=True)
class attackers_entry:
    name: str
    race: Race
    sensei: Sensei
    armed: bool  # wields the fixture's sword, for the slashes


@dataclass(slots=True)
class situation:
    """A situation the grid never sets up, tried with every attack, attacker and perfection."""

    name: str
    target: str  # "" for none
    fighting: bool  # fighting the dummy when it starts
    setup: list[Statement]  # given the attack's skill


@dataclass(slots=True)
class grid:
    attacks: list[attacks_entry]
    attackers: list[attackers_entry]
    targets: list[str]
    charges: list[str]
    skill_levels: list[int]
    defences: list[int]
    situations: list[situation]
    perfections: int = 0
    seeds: int = 0
    situation_seeds: int = 0
    scene_seeds: int = 0


def entry_args(e: Entry) -> tuple[list[Any], set[str]]:
    """An entry's arguments (strings, numbers and constants) and its flags (the bare names that aren't constants)."""
    from dbat import consts

    args: list[Any] = []
    flags: set[str] = set()
    from dbat.harness.legacy_api import SCENE_CONSTANTS
    from dbat.harness.scene_bindings import renamed_constant

    for w in e.words:
        if isinstance(w, Name):
            if (rs := renamed_constant(w.name)) is not None:
                args.append(rs)
            elif w.name in SCENE_CONSTANTS:
                args.append(SCENE_CONSTANTS[w.name])
            elif hasattr(consts, w.name):
                args.append(getattr(consts, w.name))
            else:
                flags.add(w.name)
        else:
            args.append(w)
    return args, flags


def load_grid() -> grid:
    from dbat.harness.scene_bindings import function
    from dbat.harness.scenes import SceneError

    gr = grid([], [], [], [], [], [], [])
    for e in load_entries(SCENES / "techniques.grid", ("skill",)):
        args, flags = entry_args(e)
        if e.kind == "attack":
            if "beast" in flags:
                function("do_" + args[0], "", e.where)  # it must be bound
            skill = args[1] if isinstance(args[1], Skill) else None  # 0 for none
            gr.attacks.append(attacks_entry(args[0], skill, "beast" in flags, "area" in flags))
        elif e.kind == "attacker":
            gr.attackers.append(attackers_entry(args[0], args[1], args[2], "armed" in flags))
        elif e.kind == "situation":
            gr.situations.append(situation(args[0], args[1], "fighting" in flags, e.setup))
        elif e.kind == "target":
            gr.targets.append(args[0])
        elif e.kind == "charge":
            gr.charges.append(args[0])
        elif e.kind == "skill_level":
            gr.skill_levels.append(int(args[0]))
        elif e.kind == "defence":
            gr.defences.append(int(args[0]))
        elif e.kind in ("perfections", "seeds", "situation_seeds", "scene_seeds"):
            setattr(gr, e.kind, int(args[0]))
        else:
            raise SceneError(f"{e.where}: techniques.grid has no {e.kind}")
    return gr


def all_scenes() -> list[tuple[str, Scene]]:
    """All the scenes, in order, with their parts."""
    out: list[tuple[str, Scene]] = []
    for part in PARTS:
        out.extend((part, sc) for sc in load_scenes(SCENES / f"{part}.scenes"))
    out.extend(("loop", sc) for sc in load_scenes(MORE_SCENES))
    out.extend(("sweep", sc) for sc in load_scenes(SWEEP_SCENES))
    return out


def seed_for(what: str) -> int:
    """FNV-1a of the case's name, made a seed the generator takes (1 .. 2^31-2)."""
    h = 14695981039346656037
    for c in what.encode("latin-1"):
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return h % 2147483646 + 1


def _audit(g: GameWorld, out: list[str]) -> None:
    """The world audit after a case: what it finds is written, and fails the case (exit 3)."""
    from dbat.entities.world_audit import world_audit

    if world_audit(g, lambda problem: out.append(f"AUDIT: {problem}\n")):
        raise CaseExit(3)


def _set_fighting(ch: Character, vict: Character) -> None:
    from dbat.harness.scene_bindings import function

    function("set_fighting", "", "set_fighting")(ch, vict)


class Driver:
    """One booted game, the cast in the arena, and the grid."""

    def __init__(self, gr: grid) -> None:
        from dbat.entities.relocate import char_to_room, obj_to_room
        from dbat.harness.scene_kit import ARENA, cast
        from dbat.vnum import obj_vnum, room_vnum

        self.grid = gr
        self.g = g = th.th_boot_at(TRANSCRIPT_TIME)

        def place(ch: Character, vnum: room_vnum) -> None:
            ch.leave()
            char_to_room(ch, vnum)

        self.victim = th.th_player_as(g, "Victim", AdminLevel.MORTAL, Race.NAMEK, Sensei.PICCOLO)
        self.victim.level = 20  # past the newbie shield
        place(self.victim, ARENA)
        self.att: list[Character] = []
        for a in gr.attackers:
            ch = th.th_player_as(g, a.name, AdminLevel.MORTAL, a.race, a.sensei)
            ch.level = 20
            place(ch, ARENA)
            if a.armed:
                sword = g.read_object(obj_vnum(301))
                assert sword is not None
                ch.equipment.equip(sword, WearSlot.WIELD)
            th.th_take_output(ch)
            self.att.append(ch)
        th.th_take_output(self.victim)
        cast.chest = g.read_object(obj_vnum(300))  # to aim at
        obj_to_room(cast.chest, ARENA)
        cast.android = th.th_player_as(g, "Andy", AdminLevel.MORTAL, Race.ANDROID, Sensei.ANDSIX)
        cast.android.level = 20
        place(cast.android, room_vnum(300))
        th.th_take_output(cast.android)

    def play(self, out: list[str], a: int, att: Character, level: int, perf: int, defence: int, target: str,
             charge: str, sit: situation | None, seed: int) -> None:  # fmt: skip
        """sit is a situation, or None for the grid's plain setup."""
        from dbat.entities.relocate import char_to_room
        from dbat.harness.scene_kit import ARENA
        from dbat.systems.search import get_char_room_vis, search_target
        from dbat.util.formatting import str_format
        from dbat.util.rng import circle_srandom
        from dbat.vnum import mob_vnum

        g, victim, attack = self.g, self.victim, self.grid.attacks[a]
        dummy = get_char_room_vis(att, search_target("dummy"))
        beast = None
        if attack.beast:  # with no descriptor, it sees nothing and saves nothing: the rooms' record has it
            beast = att = g.read_mobile(mob_vnum(310))  # type: ignore[assignment]
            assert att is not None
            char_to_room(att, ARENA)
        chars = [victim] if beast is not None else [att, victim]

        circle_srandom(g, seed)
        if attack.skill is not None:
            att.set_skill_base(attack.skill, _int8(level))
            att.set_skill_perfection(attack.skill, _int8(perf))
        victim.set_skill_base(Skill.BLOCK, _int8(defence))
        victim.set_skill_base(Skill.DODGE, _int8(defence))
        victim.set_skill_base(Skill.PARRY, _int8(defence))
        att.restore_vitals(False)
        victim.restore_vitals(False)
        att.charge = att.maximum_ki()
        if attack.command == "bite":  # only mutants with the venom genome bite
            from dbat.harness.legacy_api import char_set_genome

            att.race = Race.MUTANT
            char_set_genome(att, 1, 7)  # Mutation.POISONOUS
        if sit is not None:
            run_setup(sit.setup, Frame(g, att, victim, "", {"skill": attack.skill}, "techniques.grid"))
        if (sit.fighting if sit is not None else not target) and dummy is not None:
            _set_fighting(att, dummy)
            _set_fighting(dummy, att)
        if attack.area:
            target = ""
        if beast is not None and target == "namek":  # a mob knows players by name
            target = "victim"
        line = str_format("{} {} {}", attack.command, target, charge)
        if beast is not None:
            from dbat.harness.legacy_api import command_function

            command_function("do_" + attack.command)(att, str_format("{} {}", target, charge), 0, 0)
        else:
            th.th_type(att, line)
        th.th_pulses(g, 1)
        _audit(g, out)
        out.append(th.th_write_case_record(g, chars, False))

    def play_scene(self, out: list[str], part: str, att: Character, sc: Scene, seed: int) -> None:
        from dbat.entities.relocate import char_to_room
        from dbat.harness.scene_kit import ARENA, cast
        from dbat.systems.search import get_char_room_vis, search_target
        from dbat.util.rng import circle_srandom
        from dbat.vnum import mob_vnum

        g, victim = self.g, self.victim
        dummy = get_char_room_vis(att, search_target("dummy"))
        chars: list[Character | None] = [att, victim, cast.helper]
        if sc.by_mob:  # with no descriptor, it sees nothing and saves nothing: the rooms' record has it
            mob = g.read_mobile(mob_vnum(310))
            assert mob is not None
            att = mob
            char_to_room(att, ARENA)
            chars = [victim, cast.helper]  # and the player it stands in for stays out of it
        circle_srandom(g, seed)
        victim.set_skill_base(Skill.BLOCK, 0)
        victim.set_skill_base(Skill.DODGE, 0)
        victim.set_skill_base(Skill.PARRY, 0)
        att.restore_vitals(False)
        victim.restore_vitals(False)
        att.charge = att.maximum_ki()
        run_setup(sc.setup, Frame(g, att, victim, part, {}, sc.where))
        if sc.fighting and dummy is not None:
            _set_fighting(att, dummy)
            _set_fighting(dummy, att)
        if sc.by_mob:
            from dbat.commands.offense.attack import CmdAttack

            CmdAttack.run(att, sc.line)
        else:
            th.th_type(att, sc.line)
        th.th_pulses(g, 1)
        _audit(g, out)
        record = [c for c in chars if c is not None]  # the helper is always cast
        out.append(th.th_write_case_record(g, record, False))


def _int8(v: int) -> int:
    """(int8_t)v."""
    return ((v + 128) & 0xFF) - 128


def run_shard(transcript: str, shard: int, shards: int, only: str | None) -> Tally:
    """Shard `shard` of `shards`, as the C++ ran it, compared with that part's transcript."""
    from dbat.harness.scene_kit import cast
    from dbat.util.formatting import str_format

    theirs = read_transcripts([transcript])
    gr = load_grid()
    scenes = all_scenes()
    tally = Tally()
    here = os.getcwd()
    d = Driver(gr)
    try:
        n_attackers = len(d.att)

        def case(what: str, play: Callable[[list[str]], None]) -> None:
            tally.add(what, fork_case(play), theirs.pop(what, None))

        def what_of(a: int, att: Character, level: int, perf: int, defence: int, target: str, charge: str,
                    sit: situation | None, seed: int) -> str:  # fmt: skip
            return str_format("{} {} {} by {} at skill {:d} perfection {:d} against defence {:d}{}{}, seed {:d}",
                              gr.attacks[a].command, target, charge, att.name, level, perf, defence,
                              ", " if sit is not None else "", sit.name if sit is not None else "", seed)  # fmt: skip

        for a, attack in enumerate(gr.attacks):
            if a % shards != shard or (only and attack.command != only):
                continue
            for who in range(n_attackers):
                att = d.att[who]
                for level in gr.skill_levels:
                    for perf in range(gr.perfections):
                        for defence in gr.defences:
                            for target in gr.targets:
                                for charge in gr.charges:
                                    for seed in range(gr.seeds):
                                        what = what_of(a, att, level, perf, defence, target, charge, None, seed)
                                        case(what, lambda out, a=a, att=att, level=level, perf=perf, defence=defence,
                                             target=target, charge=charge, w=what: d.play(
                                                 out, a, att, level, perf, defence, target, charge, None,
                                                 seed_for(w)))  # fmt: skip
            for sit in gr.situations:
                for who in range(n_attackers):
                    att = d.att[who]
                    for perf in range(gr.perfections):
                        for seed in range(gr.situation_seeds):
                            cast.helper = d.att[(who + 1) % n_attackers]
                            what = what_of(a, att, 75, perf, 0, sit.target, "", sit, seed)
                            case(what, lambda out, a=a, att=att, perf=perf, sit=sit, w=what: d.play(
                                out, a, att, 75, perf, 0, sit.target, "", sit, seed_for(w)))  # fmt: skip
        n_attacks = len(gr.attacks)
        for i, (part, sc) in enumerate(scenes):
            command = "attack" if sc.by_mob else sc.line.split(" ", 1)[0]
            if (n_attacks + i) % shards != shard or (only and command != only):
                continue
            for who in range(n_attackers):
                att = d.att[who]
                for seed in range(sc.seeds or gr.scene_seeds):
                    cast.helper = d.att[(who + 1) % n_attackers]
                    what = str_format("{} by {}, {}, seed {:d}", sc.line, att.name, sc.name, seed)
                    case(what, lambda out, part=part, att=att, sc=sc, w=what: d.play_scene(
                        out, part, att, sc, seed_for(w)))  # fmt: skip
    finally:
        th.th_shutdown(d.g)
        os.chdir(here)
    if not only:
        tally.note_gone(theirs)
    return tally


def _parts(directory: str | Path) -> list[Path]:
    """The transcript's parts in DIR, shard0 on, compressed (.txt.zst) or not (.txt)."""
    found: dict[int, Path] = {}
    for p in Path(directory).iterdir():
        m = re.fullmatch(r"shard(\d+)\.txt(\.zst)?", p.name)
        if m:
            found[int(m[1])] = p
    return [found[k] for k in sorted(found)]


def run_parallel(directory: str | Path, module: str, only: str | None, record_to: Path | None = None) -> Tally:
    """Every part of the transcript in DIR, each in a process of its own, as the C++ ran them; with record_to, each
    part's cases are written there as the new reference (shardK.txt.zst)."""
    parts = _parts(directory)
    shards = len(parts)
    total = Tally()
    if not parts:
        total.missing += 1
        total.report.append(f"{directory}: no shardK.txt or shardK.txt.zst")
        return total
    with tempfile.TemporaryDirectory(prefix="dbat-tally.") as temp:
        procs: list[tuple[subprocess.Popen[bytes], Path]] = []
        for k, part in enumerate(parts):
            result = Path(temp) / f"tally{k}.json"
            args = [sys.executable, "-m", module, str(part), "--shard", f"{k}/{shards}", "--tally", str(result)]
            if record_to is not None:
                args += ["--record-to", str(record_to / f"shard{k}.txt.zst")]
            if only:
                args.append(only)
            procs.append((subprocess.Popen(args), result))
        for p, result in procs:
            p.wait()
            if result.exists():
                data = json.loads(result.read_text())
                total.merge(Tally(**data))
            else:
                total.differ += 1
                total.report.append(f"{result.name}: the worker failed (exit {p.returncode})")
    return total


USAGE = """usage: python -m MODULE [DIR] [--record] [ONLY]

Runs every case and compares it with the reference (py/tests/reference/NAME, or the transcript in DIR); --record then
writes what ran as the new reference (review it with git diff before committing it). ONLY limits the run to the cases
whose names start with it (not with --record)."""


def main(argv: list[str] | None = None, module: str = "dbat.harness.techniques",
         shard_fn: Callable[[str, int, int, str | None], Tally] = run_shard) -> int:  # fmt: skip
    from dbat.harness import cases

    args = list(sys.argv[1:] if argv is None else argv)
    shard: tuple[int, int] | None = None
    tally_path: str | None = None
    record_to: str | None = None
    record = False
    positional: list[str] = []
    while args:
        a = args.pop(0)
        if a == "--shard":
            k, n = args.pop(0).split("/")
            shard = (int(k), int(n))
        elif a == "--tally":
            tally_path = args.pop(0)
        elif a == "--record-to":
            record_to = args.pop(0)
        elif a == "--record":
            record = True
        elif a.startswith("--"):
            print(USAGE, file=sys.stderr)
            return 2
        else:
            positional.append(a)
    if shard is not None:  # a worker: one part of the transcript
        if not positional:
            print(USAGE, file=sys.stderr)
            return 2
        cases.recording = record_to is not None
        tally = shard_fn(positional[0], shard[0], shard[1], positional[1] if len(positional) > 1 else None)
        if record_to is not None:
            write_transcript(record_to, tally.record or [])
        tally.record = None
        if tally_path:
            Path(tally_path).write_text(json.dumps(asdict(tally)))
            return 0
        print("\n".join(tally.summary()))
        return 0 if tally.ok() else 1
    reference = REFERENCE / module.rsplit(".", 1)[-1]
    directory: Path = reference
    if positional and Path(positional[0]).is_dir():
        directory = Path(positional.pop(0))
    only = positional[0] if positional else None
    if record and only:
        print("--record runs every case: it can't take ONLY", file=sys.stderr)
        return 2
    tally = run_parallel(directory, module, only, reference if record else None)
    print("\n".join(tally.summary()))
    if record:
        print(f"recorded {len(_parts(reference))} parts in {reference}")
        return 0
    return 0 if tally.ok() else 1


if __name__ == "__main__":
    sys.exit(main())
