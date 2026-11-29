"""Bot journals replayed, as libs/dbat/tests/test_bot.cpp replays them (test_bot --replay), and their fingerprints
compared with the C++'s (PYTHON_PORT.md §8.1, P6):

    python -m dbat.harness.bot DIR [--shard K/N] [PREFIX]
    python -m dbat.harness.bot --make DIR CPP_TEST_BOT FIRST_SEED SEEDS STEPS SHARDS

--make has the C++ bot play SEEDS seeds of STEPS steps each, writing their journals to DIR/journals (seedN-STEPS.txt)
with the tests/corpus journals beside them, and replays every journal there with the C++ to make the transcript, in
SHARDS parts (DIR/shardK.txt): run it again with other seeds or lengths to add to them. A journal's "restart" lines
are left out of the replays the fingerprints come from (restart can change them); instead the C++'s save at the
restart (its ../first, kept with TH_KEEP) goes to DIR/first, and Python saves everything at the same point and compares
the files. A case's record is the audit's problems and the fingerprint, an FNV-1a hash of every byte of output the
run's connections were sent.

Journal lines (see test_bot.cpp): seed N, spawn LABEL LEVEL DICE RACE SENSEI, login LABEL NAME, connect LABEL,
type LABEL TEXT, clock SECONDS, leave LABEL, pulse N; any can start with @N, which seeds the game's generator.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from dbat.consts import MAX_INPUT_LENGTH, PASSES_PER_SEC
from dbat.harness import th
from dbat.harness.cases import CaseExit, Tally, fork_case, read_transcripts
from dbat.io.reader import c_atol, fields
from dbat.structs import GameWorld, char_data, descriptor_data
from dbat.util.stringutils import parse_int

__all__ = ["main", "run_shard"]

START_TIME = 1800000000
MAX_CONNECTIONS = 64
CORPUS = Path(__file__).resolve().parents[4] / "libs/dbat/tests/corpus"
_MASK64 = (1 << 64) - 1


def _roll(state: list[int], sides: int) -> int:
    """The bot's dice: a 64-bit LCG, its state in state[0]."""
    state[0] = (state[0] * 6364136223846793005 + 1442695040888963407) & _MASK64
    return (state[0] >> 33) % sides


@dataclass(slots=True)
class _connection:
    label: str
    d: descriptor_data
    peer: int  # the client's end of its socket, or -1 for a player made by spawn


def _strtoul(text: str) -> tuple[int, str]:
    """The number text starts with (after spaces), and what's after it, as strtoul() reads them."""
    s = text.lstrip(" \t\n\v\f\r")
    i = 0
    while i < len(s) and s[i].isdigit():
        i += 1
    if i == 0:
        return 0, text
    return int(s[:i]) & _MASK64, s[i:]


class _replay:
    """One journal's run: the connections it knows by label, and the fingerprint of all the output."""

    def __init__(self, g: GameWorld, out: list[str]) -> None:
        self.g = g
        self.out = out
        self.connections: list[_connection] = []
        self.fingerprint = 14695981039346656037
        self.clock_jumps = 0

    # ---- the output ----

    def _fingerprint_bytes(self, data: bytes) -> None:
        fp = self.fingerprint
        for b in data:
            fp = ((fp ^ b) * 1099511628211) & _MASK64
        self.fingerprint = fp

    def _mask(self, d: descriptor_data) -> None:
        from dbat.net.connection import desc_output, desc_rewrite_output

        if " [trig #" in desc_output(d):
            desc_rewrite_output(d, th.th_mask_script_context(desc_output(d)))

    def _send_real_output(self, c: _connection) -> None:
        """A connection's output goes through the game's real output code, and the client reads it."""
        from dbat.net.connection import desc_output
        from dbat.net.game_loop import game_send_output

        if desc_output(c.d) and game_send_output(self.g, c.d) >= 0:
            while True:
                try:
                    data = os.read(c.peer, 32768)
                except BlockingIOError:
                    return
                if not data:
                    return
                self._fingerprint_bytes(data)

    def take_all_output(self) -> None:
        from dbat.entities.iterate import each_desc
        from dbat.io.files import encode
        from dbat.net.connection import desc_discard_output, desc_output

        self.forget_closed_connections()
        for c in self.connections:
            if c.peer >= 0:
                self._mask(c.d)
                self._send_real_output(c)
        for d in each_desc(self.g):
            self._mask(d)
            self._fingerprint_bytes(encode(desc_output(d)))
            desc_discard_output(self.g, d)

    # ---- the connections ----

    def forget_closed_connections(self) -> None:
        """Forgets connections the game has closed, which it can do at any moment."""
        open_ = {id(d) for _, d in self.g.descriptors.visit()}
        kept: list[_connection] = []
        for c in self.connections:
            if id(c.d) in open_:
                kept.append(c)
            elif c.peer >= 0:
                os.close(c.peer)
        self.connections = kept

    def find_connection(self, label: str) -> _connection | None:
        return next((c for c in self.connections if c.label == label), None)

    def add_connection(self, label: str, d: descriptor_data, peer: int) -> None:
        self.connections.append(_connection(label[:15], d, peer))

    # ---- the journal's lines ----

    def do_action(self, line: bytes) -> None:
        """Does one journal line."""
        from dbat.entities.world_audit import world_audit
        from dbat.io.files import decode
        from dbat.net.connection import close_socket
        from dbat.util.rng import circle_srandom

        g = self.g
        self.forget_closed_connections()
        text = line.decode("latin-1")  # one character per byte, as the C++ reads it

        if text.startswith("@"):
            n, rest = _strtoul(text[1:])
            circle_srandom(g, (n + 1) & _MASK64)  # a seed of 0 would stick on one value
            text = rest[1:] if rest.startswith(" ") else rest

        if text.startswith("seed "):
            circle_srandom(g, _strtoul(text[5:])[0])
        elif text.startswith("spawn "):
            got = self._spawn_fields(text[6:])
            if got is not None and len(self.connections) < MAX_CONNECTIONS:
                label, level, kit, race, sensei = got
                ch = th.th_player_as(g, label, level, race, sensei)
                _equip_bot(g, ch, kit)
                self.add_connection(label, nn_desc(ch), -1)
        elif text.startswith("login "):
            words = text[6:].split()
            if len(words) >= 2 and len(self.connections) < MAX_CONNECTIONS:
                label, name = words[0][:15], words[1][:63]
                # the game itself won't load a player who's already in it
                if not _player_in_game(g, name):
                    ch = th.th_existing_player(g, name)
                    if ch is not None:
                        self.add_connection(label, nn_desc(ch), -1)
        elif text.startswith("connect "):
            if len(self.connections) < MAX_CONNECTIONS:
                d, peer = th.th_connect(g)
                if d is not None:
                    self.add_connection(text[8:], d, peer)
        elif text.startswith("type "):
            sp = text.find(" ", 5)
            if sp != -1:
                c = self.find_connection(text[5:sp])
                typed = text[sp + 1 :].encode("latin-1")
                if c is not None:
                    if c.peer < 0:
                        th.th_type_at(g, c.d, decode(typed[: MAX_INPUT_LENGTH - 1]))
                    else:
                        th.th_send(g, c.d, c.peer, typed + b"\n")
        elif text.startswith("leave "):
            c = self.find_connection(text[6:])
            if c is not None:
                close_socket(g, c.d)  # what the game does when a connection hangs up
        elif text.startswith("clock "):
            self.clock_jumps += c_atol(text[6:])
            g.pinned_time = START_TIME + self.clock_jumps + g.pulse // PASSES_PER_SEC
        elif text.startswith("pulse "):
            th.th_pulses(g, parse_int(text[6:]))
            g.pinned_time = START_TIME + self.clock_jumps + g.pulse // PASSES_PER_SEC

        self.take_all_output()
        if world_audit(g, lambda problem: self.out.append(f"AUDIT: {problem}\n")):
            raise CaseExit(3)

    @staticmethod
    def _spawn_fields(text: str) -> tuple[str, int, int, int, int] | None:
        """ "%15s %d %lu %d %d" """
        f = fields(text)
        label = f.word("", 15)
        level = f.number(0)
        kit = f.number64(0) & _MASK64
        race = f.number(0)
        sensei = f.number(0)
        return (label, level, kit, race, sensei) if f.count == 5 else None


def nn_desc(ch: char_data) -> descriptor_data:
    assert ch.desc is not None
    return ch.desc


def _player_in_game(g: GameWorld, name: str) -> bool:
    from dbat.entities.character_utils import char_get_name, char_is_npc
    from dbat.entities.iterate import each_char
    from dbat.util.stringutils import str_eq_nocase

    return any(not char_is_npc(ch) and str_eq_nocase(char_get_name(ch), name) for ch in each_char(g))


def _equip_bot(g: GameWorld, ch: char_data, kit: int) -> None:
    """A low-level character fails most commands at the first check, so give them the means to get further."""
    from dbat.consts import SKILL_TABLE_SIZE, aff_flag, pref_flag
    from dbat.entities.accessors import char_set_class_level, char_set_gold
    from dbat.entities.character_utils import char_aff_set, char_prf_set, char_set_skills_base, restore
    from dbat.entities.objects import read_object
    from dbat.entities.relocate import char_from_room, char_to_room, obj_to_char
    from dbat.flag_set import flag_count

    state = [kit]
    char_set_class_level(ch, 1 + _roll(state, 100))
    char_set_gold(ch, 100000)
    ch.basepl = 1000000
    ch.baseki = 1000000
    ch.basest = 1000000
    ch.sex = _roll(state, 3)
    for skill in range(SKILL_TABLE_SIZE):
        if _roll(state, 2):
            char_set_skills_base(ch, skill, 1 + _roll(state, 100))
    for _ in range(_roll(state, 4)):
        char_aff_set(ch, aff_flag(_roll(state, flag_count(aff_flag))), True)
    for _ in range(_roll(state, 4)):
        char_prf_set(g, ch, pref_flag(_roll(state, flag_count(pref_flag))), True)
    restore(g, ch, False)
    for _ in range(_roll(state, 8) + 2):
        vnums = g.obj_proto.vnums()
        n = _roll(state, g.obj_proto.size())
        obj_to_char(g, read_object(g, vnums[n]) if n < len(vnums) else None, ch)
    char_from_room(g, ch)
    char_to_room(g, ch, g.rooms.nth(_roll(state, g.rooms.size())))


def _journal_lines(data: bytes) -> list[bytes]:
    """The journal's lines as fgets() reads them into a MAX_LINE buffer: a longer line comes in pieces."""
    most = MAX_INPUT_LENGTH + 64 - 1
    lines: list[bytes] = []
    at = 0
    while at < len(data):
        end = data.find(b"\n", at)
        stop = len(data) if end == -1 else end + 1
        stop = min(stop, at + most)
        piece = data[at:stop]
        at = stop
        for cut in (b"\r", b"\n"):
            i = piece.find(cut)
            if i != -1:
                piece = piece[:i]
        lines.append(piece)
    return lines


def _save_everything(g: GameWorld) -> None:
    """Saves everything, the way the game does when it shuts down (test_bot's save_everything())."""
    from dbat.db.etc.time_file import save_mud_time
    from dbat.db.house import House_save_all
    from dbat.db.objsave import Crash_crashsave, Crash_save_all
    from dbat.db.players.pfile import save_char
    from dbat.entities.characters import desc_is_playing
    from dbat.entities.iterate import each_desc

    for d in each_desc(g):
        if d.character is not None and desc_is_playing(d):
            Crash_crashsave(g, d.character)  # first, as it clears the flag saying it needs doing
            save_char(g, d.character)
    Crash_save_all(g)
    House_save_all(g)
    save_mud_time(g, g.time_info)
    _save_zones(g)


def _save_zones(g: GameWorld) -> None:
    """Every zone's files (the game's save_zones())."""
    from dbat.db.world.guilds import save_guilds
    from dbat.db.world.mobiles import save_mobiles
    from dbat.db.world.objects import save_objects
    from dbat.db.world.rooms import save_rooms
    from dbat.db.world.shops import save_shops
    from dbat.db.world.zones import save_zone

    for z in list(g.zones.all()):
        save_rooms(g, z)
        save_mobiles(g, z)
        save_objects(g, z)
        save_shops(g, z)
        save_guilds(g, z)
        save_zone(g, z)


_IGNORED_LINE = re.compile(r"^User: |^[0-9] 1[0-9]{9} ")  # the connection's user, and when an object file was saved


def _tree(top: str) -> dict[str, bytes]:
    """The files under top that the comparison looks at: not backups, the log or the clock."""
    found: dict[str, bytes] = {}
    for root, _, names in os.walk(top):
        for name in names:
            if name.endswith(".bak") or name in ("test.log", "time"):
                continue
            path = os.path.join(root, name)
            with open(path, "rb") as f:
                found[os.path.relpath(path, top)] = f.read()
    return found


def _kept_lines(data: bytes) -> list[bytes]:
    return [x for x in data.split(b"\n") if not _IGNORED_LINE.match(x.decode("latin-1"))]


def _compare_saves(mine: str, theirs: str, out: list[str]) -> None:
    """Each file the two saves have differently, or that only one has."""
    a, b = _tree(theirs), _tree(mine)
    for name in sorted(set(a) | set(b)):
        if name not in b:
            out.append(f"SAVE MISSING: {name}\n")
        elif name not in a:
            out.append(f"SAVE EXTRA: {name}\n")
        elif a[name] != b[name]:
            la, lb = _kept_lines(a[name]), _kept_lines(b[name])
            if la != lb:
                i = next((k for k, (x, y) in enumerate(zip(la, lb, strict=False)) if x != y), min(len(la), len(lb)))
                theirs_line = la[i] if i < len(la) else b"(none)"
                mine_line = lb[i] if i < len(lb) else b"(none)"
                out.append(f"SAVE DIFFERS: {name} line {i + 1}: C++ {theirs_line!r}, Python {mine_line!r}\n")


def _restart(g: GameWorld, theirs: Path, out: list[str]) -> None:
    """test_bot's restart, as far as the copy of the save it keeps: everything saved, the game stopped and copied to
    ../first, booted again from it, and the players that boot cleaned out (too old) taken out of the copy; then every
    player saved again and brought back into the game, which saves what they carry, and those object files put in the
    copy in place of the first ones. Then the copy is compared with the C++'s."""
    from dbat.db.objsave import Crash_crashsave
    from dbat.db.players.pfile import load_char, save_char
    from dbat.entities.accessors import char_set_pfilepos
    from dbat.entities.characters import clear_char
    from dbat.entities.extract import free_char
    from dbat.structs import player_special_data

    when = g.pinned_time
    _save_everything(g)
    th.th_stop(g)
    shutil.rmtree("../first", ignore_errors=True)
    shutil.copytree(".", "../first", symlinks=True)
    g = th.th_start_again(when)
    # The bot's jumps of the clock make players old enough for the boot to clean them out, as it should.
    with open("test.log", encoding="utf-8", errors="surrogateescape") as f:
        cleaned = {m.group(1).lower() for m in re.finditer(r"PCLEAN: (\S+) ", f.read())}
    for name in cleaned:
        for root, _, files in os.walk("../first"):
            for file in files:
                if file.lower().startswith(name + "."):
                    os.remove(os.path.join(root, file))
        index = "../first/plrfiles/index"
        if os.path.exists(index):
            with open(index, "rb") as f:
                lines = f.read().split(b"\n")
            kept = [x for x in lines if not re.match(rb"^[0-9]* " + re.escape(name.encode()) + rb" ", x)]
            with open(index, "wb") as f:
                f.write(b"\n".join(kept))
    for i in range(g.top_of_p_table + 1):
        pc = char_data()
        clear_char(pc)
        pc.player_specials = player_special_data()
        position = load_char(g, g.player_table[i].name, pc)
        if position >= 0:
            char_set_pfilepos(pc, position)  # save_char() skips characters without one
            save_char(g, pc)
        free_char(g, pc)
    _save_zones(g)
    # Objects only come back with a player who's actually in the game.
    for i in range(g.top_of_p_table + 1):
        ch = th.th_existing_player(g, g.player_table[i].name)
        if ch is not None:
            Crash_crashsave(g, ch)
    shutil.rmtree("../first/plrobjs", ignore_errors=True)
    shutil.copytree("plrobjs", "../first/plrobjs", symlinks=True)
    _compare_saves("../first", str(theirs), out)


def _play(g: GameWorld, journal: Path, own: str, out: list[str]) -> None:
    # the record is what test_bot prints, which leaves out what the game prints to stderr
    sys.stderr = open(os.devnull, "w")  # noqa: SIM115 (the forked case's, until it exits)
    # each journal plays in its own copy of the world, as each C++ replay boots its own
    shutil.copytree(".", os.path.join(own, "data"), symlinks=True)
    os.chdir(os.path.join(own, "data"))
    run = _replay(g, out)
    for line in _journal_lines(journal.read_bytes()):
        if line == b"restart":
            raise NotImplementedError("a journal's restart (save, reboot and compare): not in the twin")
        if line and not line.startswith(b"#"):
            run.do_action(line)
    out.append(f"fingerprint {run.fingerprint:x}\n")
    theirs = journal.parent.parent / "first" / journal.stem
    if theirs.is_dir():
        _restart(g, theirs, out)


def run_shard(transcript: str, shard: int, shards: int, only: str | None) -> Tally:
    """The journals in one part of the transcript, compared with it."""
    theirs = read_transcripts([transcript])
    journals = Path(transcript).parent / "journals"
    tally = Tally()
    here = os.getcwd()
    g = th.th_boot_at(START_TIME)
    try:
        for i, name in enumerate(sorted(theirs)):
            if only and not name.startswith(only):
                continue
            own = os.path.join(tempfile.gettempdir(), f"dbat-bot-{os.getpid()}-{i}")
            path = journals / f"{name}.txt"
            outcome = fork_case(lambda out, path=path, own=own: _play(g, path, own, out))
            shutil.rmtree(own, ignore_errors=True)
            tally.add(name, outcome, theirs.get(name))
    finally:
        th.th_shutdown(g)
        os.chdir(here)
    return tally


def _cpp_record(stdout: str) -> str:
    return "".join(line + "\n" for line in stdout.splitlines() if line.startswith(("AUDIT:", "fingerprint ")))


def _keep_first(binary: str, journal: Path, dest: Path) -> None:
    """The C++'s replay of the journal with its restart, keeping its world (TH_KEEP): the copy of its save the restart
    made (../first) is what Python's save is compared with."""
    with tempfile.TemporaryDirectory(prefix="dbat-bot-make.") as temp:
        env = dict(os.environ, TMPDIR=temp, TH_KEEP="1")
        r = subprocess.run([binary, "--replay", str(journal)], cwd=temp, env=env, capture_output=True, check=False)
        kept = next((line[5:] for line in r.stdout.decode("latin-1").splitlines() if line.startswith("kept ")), None)
        if kept is None or not os.path.isdir(os.path.join(kept, "first")):
            return
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(os.path.join(kept, "first"), dest, symlinks=True)


def make(directory: str, binary: str, first: int, seeds: int, steps: int, shards: int) -> int:
    """Journals from the C++ bot and the corpus, and the C++'s transcript of their replays."""
    root = Path(directory).resolve()
    journals = root / "journals"
    journals.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, TMPDIR=str(root))
    for seed in range(first, first + seeds):
        path = journals / f"seed{seed:d}-{steps:d}.txt"
        subprocess.run([binary, "--seed", str(seed), str(steps), "--journal", str(path)], cwd=root, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)  # fmt: skip
        _keep_first(binary, path, root / "first" / path.stem)
        path.write_bytes(b"".join(x + b"\n" for x in path.read_bytes().split(b"\n") if x and x != b"restart"))
    for journal in sorted(CORPUS.glob("*.txt")):
        shutil.copy(journal, journals / f"corpus-{journal.name}")
    names = sorted(p.stem for p in journals.glob("*.txt"))
    parts: list[list[str]] = [[] for _ in range(shards)]
    for i, name in enumerate(names):
        r = subprocess.run([binary, "--replay", str(journals / f"{name}.txt")], cwd=root, env=env, capture_output=True,
                           check=False)  # fmt: skip
        parts[i % shards].append(f"######## {name} | {r.returncode:d}\n{_cpp_record(r.stdout.decode('latin-1'))}")
    for k, part in enumerate(parts):
        (root / f"shard{k:d}.txt").write_text("".join(part), encoding="latin-1")
    print(f"{len(names):d} journals in {shards:d} parts")
    return 0


def main(argv: list[str] | None = None) -> int:
    from dbat.harness.techniques import main as drive

    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--make":
        if len(args) != 7:
            print(__doc__, file=sys.stderr)
            return 2
        return make(args[1], args[2], int(args[3]), int(args[4]), int(args[5]), int(args[6]))
    return drive(argv, "dbat.harness.bot", run_shard)


if __name__ == "__main__":
    sys.exit(main())
