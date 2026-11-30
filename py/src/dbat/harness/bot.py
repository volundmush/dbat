"""Bot journals replayed, as libs/dbat/tests/test_bot.cpp replays them (test_bot --replay), and compared with the
reference (PYTHON_PORT.md §8.1):

    python -m dbat.harness.bot [DIR] [--record] [PREFIX]
    python -m dbat.harness.bot --make CPP_TEST_BOT FIRST_SEED SEEDS STEPS

The reference, py/tests/reference/bot, holds the journals (journalsK.txt.zst, the inputs) and their records
(shardK.txt.zst); --record writes the records anew. A record is the audit's problems; the fingerprint, an FNV-1a hash
of every byte of output the run's connections were sent; each file that saving everything at the end changed, with
its size and hash; and test_bot's restart: the game booted again from that save and everything saved again, with
whatever came out differently, and whether every player's objects came back. DIR is an old C++ transcript, made with
journals beside it (DIR/journals/NAME.txt), to compare with instead.

--make has the C++ bot play SEEDS seeds of STEPS steps each (seedN-STEPS), adds them and the tests/corpus journals to
the bundles (their "restart" lines left out: the round trip is every journal's), and --record then makes their
records. Only the C++ bot plays new journals: the twin only replays them.

Journal lines (see test_bot.cpp): seed N, spawn LABEL LEVEL DICE RACE SENSEI, login LABEL NAME, connect LABEL,
type LABEL TEXT, clock SECONDS, leave LABEL, pulse N; any can start with @N, which seeds the game's generator.
"""

from __future__ import annotations

import difflib
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from dbat.consts import MAX_INPUT_LENGTH, PASSES_PER_SEC
from dbat.entities import Character
from dbat.entities.flags import set_flag
from dbat.harness import th
from dbat.harness.cases import REFERENCE, CaseExit, Tally, fork_case, read_transcripts, write_transcript
from dbat.io.reader import c_atol, fields
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, descriptor_data
from dbat.util.asserts import nn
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
                ch = th.th_player_as(g, label, level, nn(Race.by_id(race)), nn(Sensei.by_id(sensei)))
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


def nn_desc(ch: Character) -> descriptor_data:
    assert ch.desc is not None
    return ch.desc


def _player_in_game(g: GameWorld, name: str) -> bool:
    from dbat.entities.character_utils import char_get_name, char_is_npc
    from dbat.entities.iterate import each_char
    from dbat.util.stringutils import str_eq_nocase

    return any(not char_is_npc(ch) and str_eq_nocase(char_get_name(ch), name) for ch in each_char(g))


def _equip_bot(g: GameWorld, ch: Character, kit: int) -> None:
    """A low-level character fails most commands at the first check, so give them the means to get further."""
    from dbat.consts import SKILL_TABLE_SIZE, AffFlag, PrefFlag
    from dbat.entities.accessors import char_set_class_level, char_set_gold
    from dbat.entities.character_utils import char_set_skills_base, restore
    from dbat.entities.objects import read_object
    from dbat.entities.relocate import char_from_room, char_to_room, obj_to_char

    state = [kit]
    char_set_class_level(ch, 1 + _roll(state, 100))
    char_set_gold(ch, 100000)
    ch.basepl = 1000000
    ch.baseki = 1000000
    ch.basest = 1000000
    ch.sex = _roll(state, 3)
    for n in range(SKILL_TABLE_SIZE):  # every number rolls, as the journals expect; only a skill's is kept
        if _roll(state, 2):
            value = 1 + _roll(state, 100)
            skill = Skill.by_id(n)
            if skill is not None:
                char_set_skills_base(ch, skill, value)
    for _ in range(_roll(state, 4)):
        set_flag(ch, nn(AffFlag.from_bit(_roll(state, AffFlag.count()))), True)
    for _ in range(_roll(state, 4)):
        set_flag(ch, nn(PrefFlag.from_bit(_roll(state, PrefFlag.count()))), True)
    restore(g, ch, False)
    for _ in range(_roll(state, 8) + 2):
        vnums = g.object_prototypes.vnums()
        n = _roll(state, g.object_prototypes.size())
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


def _digest(data: bytes) -> str:
    return hashlib.blake2b(b"\n".join(_kept_lines(data)), digest_size=8).hexdigest()


def _note_saved(before: dict[str, bytes], out: list[str]) -> None:
    """Each file the save left different from how it was before the journal played: its size and hash, both of it as
    compared (without the lines _IGNORED_LINE leaves out)."""
    after = _tree(".")
    for name in sorted(set(before) | set(after)):
        if name not in after:
            out.append(f"removed {name}\n")
        elif name not in before or _digest(before[name]) != _digest(after[name]):
            kept = b"\n".join(_kept_lines(after[name]))
            out.append(f"saved {name}: {len(kept):d} bytes, hash {_digest(after[name])}\n")


def _note_changes(first: str, now: str, out: list[str], skip: str | None = None) -> None:
    """Each file that came out differently the second time it was saved (test_bot's report_changes()), the changed
    lines as a diff: what a file holds that isn't read back the way it was written."""
    a = {k: v for k, v in _tree(first).items() if skip is None or not k.startswith(skip)}
    b = {k: v for k, v in _tree(now).items() if skip is None or not k.startswith(skip)}
    for name in sorted(set(a) | set(b)):
        if name not in b:
            out.append(f"SAVE CHANGED: {name}: only the first time\n")
        elif name not in a:
            out.append(f"SAVE CHANGED: {name}: only the second time\n")
        else:
            la = [x.decode("latin-1") for x in _kept_lines(a[name])]
            lb = [x.decode("latin-1") for x in _kept_lines(b[name])]
            if la != lb:
                out.append(f"SAVE CHANGED: {name}\n")
                diff = [x for x in difflib.unified_diff(la, lb, n=0, lineterm="") if not x.startswith(("---", "+++"))]
                out.extend(f"  {x}\n" for x in diff[:_MAX_DIFF])
                if len(diff) > _MAX_DIFF:
                    out.append(f"  ... {len(diff) - _MAX_DIFF:d} more\n")


_MAX_DIFF = 20


def _return_all_players(g: GameWorld) -> None:
    """Every player brought back into the game and what they carry saved (test_bot's return_all_players())."""
    from dbat.db.objsave import Crash_crashsave

    for i in range(g.top_of_p_table + 1):
        ch = th.th_existing_player(g, g.player_table[i].name)
        if ch is not None:
            Crash_crashsave(g, ch)


def _object_vnums(path: str) -> list[str]:
    with open(path, "rb") as f:
        return sorted(x.decode("latin-1") for x in f.read().split(b"\n") if re.match(rb"^#[0-9]", x))


def _restart(g: GameWorld, before: dict[str, bytes], out: list[str]) -> None:
    """test_bot's restart_and_compare(): everything saved (what the save changed goes in the record), the game stopped
    and copied to ../first, booted again from it, and the players that boot cleaned out (too old) taken out of the copy;
    every player saved again, and what came out differently noted. Objects only come back with a player in the game,
    given new unique ids the first time, so then only whether each is still there is noted; then the game is stopped
    and booted again, and each object file must come out as it went in."""
    from dbat.db.players.pfile import load_char, save_char
    from dbat.entities.accessors import char_set_pfilepos
    from dbat.entities.characters import clear_char
    from dbat.entities.extract import free_char
    from dbat.structs import player_special_data

    when = g.pinned_time
    _save_everything(g)
    _note_saved(before, out)
    th.th_stop(g)
    shutil.rmtree("../first", ignore_errors=True)
    shutil.copytree(".", "../first", symlinks=True)
    g = th.th_start_again(when)
    # The bot's jumps of the clock make players old enough for the boot to clean them out, as it should.
    with open("test.log", encoding="utf-8", errors="surrogateescape") as f:
        cleaned = {m.group(1).lower() for m in re.finditer(r"PCLEAN: (\S+) ", f.read())}
    for name in sorted(cleaned):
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
        pc = Character(g)
        clear_char(pc)
        pc.player_specials = player_special_data()
        position = load_char(g, g.player_table[i].name, pc)
        if position >= 0:
            char_set_pfilepos(pc, position)  # save_char() skips characters without one
            save_char(g, pc)
        free_char(g, pc)
    _save_zones(g)
    _note_changes("../first", ".", out, skip="plrobjs")
    _return_all_players(g)
    for root, _, files in os.walk("../first/plrobjs"):
        for file in sorted(files):
            if not file.endswith(".new"):
                continue
            mine = os.path.join(root, file)
            now = os.path.join("plrobjs", os.path.relpath(mine, "../first/plrobjs"))
            left = _object_vnums(now) if os.path.exists(now) else []
            for vnum in _object_vnums(mine):
                if vnum in left:
                    left.remove(vnum)
                else:
                    out.append(f"object lost: {os.path.relpath(mine, '../first')}: {vnum}\n")
    shutil.rmtree("../first/plrobjs", ignore_errors=True)
    shutil.copytree("plrobjs", "../first/plrobjs", symlinks=True)
    th.th_stop(g)
    g = th.th_start_again(when)
    _return_all_players(g)
    _note_changes("../first/plrobjs", "plrobjs", out)


def _play(g: GameWorld, journal: bytes, own: str, out: list[str]) -> None:
    # the record is what test_bot prints, which leaves out what the game prints to stderr
    sys.stderr = open(os.devnull, "w")  # noqa: SIM115 (the forked case's, until it exits)
    # each journal plays in its own copy of the world, as each C++ replay boots its own
    shutil.copytree(".", os.path.join(own, "data"), symlinks=True)
    os.chdir(os.path.join(own, "data"))
    before = _tree(".")
    run = _replay(g, out)
    for line in _journal_lines(journal):
        if line == b"restart":  # --make strips these: the round trip below is every journal's
            continue
        if line and not line.startswith(b"#"):
            run.do_action(line)
    out.append(f"fingerprint {run.fingerprint:x}\n")
    _restart(g, before, out)


def _journals(transcript: str, shard: int, names: Iterable[str]) -> dict[str, bytes]:
    """The journals of a part: from its bundle beside the transcript (journalsK.txt.zst), or else (an old C++
    transcript) each from DIR/journals/NAME.txt."""
    bundle = Path(transcript).parent / f"journals{shard:d}.txt.zst"
    if bundle.exists():
        return {name: text.encode("latin-1") for name, (_, text) in read_transcripts([bundle]).items()}
    folder = Path(transcript).parent / "journals"
    return {name: (folder / f"{name}.txt").read_bytes() for name in sorted(names)}


def run_shard(transcript: str, shard: int, shards: int, only: str | None) -> Tally:
    """The journals in one part, compared with that part's transcript."""
    theirs = read_transcripts([transcript])
    journals = _journals(transcript, shard, theirs)
    tally = Tally()
    here = os.getcwd()
    g = th.th_boot_at(START_TIME)
    try:
        for i, (name, journal) in enumerate(journals.items()):
            if only and not name.startswith(only):
                continue
            own = os.path.join(tempfile.gettempdir(), f"dbat-bot-{os.getpid()}-{i}")
            outcome = fork_case(lambda out, journal=journal, own=own: _play(g, journal, own, out))
            shutil.rmtree(own, ignore_errors=True)  # with ../first, the restart's copy
            tally.add(name, outcome, theirs.pop(name, None))
    finally:
        th.th_shutdown(g)
        os.chdir(here)
    if not only:
        tally.note_gone(theirs)
    return tally


def bundle(journals: dict[str, bytes], shards: int) -> None:
    """The journals as the reference's bundles, journalsK.txt.zst (the K-th of every `shards`, by name), each with an
    empty transcript beside it if it has none, for --record to fill."""
    names = sorted(journals)
    for k in range(shards):
        part = [(name, 0, journals[name].decode("latin-1")) for i, name in enumerate(names) if i % shards == k]
        write_transcript(REFERENCE / "bot" / f"journals{k:d}.txt.zst", part)
        records = REFERENCE / "bot" / f"shard{k:d}.txt.zst"
        if not records.exists():
            write_transcript(records, [])


def make(binary: str, first: int, seeds: int, steps: int) -> int:
    """New journals from the C++ bot (SEEDS seeds of STEPS steps from FIRST), with the corpus's, added to the
    reference's bundles; --record then makes their records."""
    root = REFERENCE / "bot"
    journals: dict[str, bytes] = {}
    for k in range(8):
        path = root / f"journals{k:d}.txt.zst"
        if path.exists():
            journals |= {name: text.encode("latin-1") for name, (_, text) in read_transcripts([path]).items()}
    with tempfile.TemporaryDirectory(prefix="dbat-bot-make.") as temp:
        env = dict(os.environ, TMPDIR=temp)
        for seed in range(first, first + seeds):
            path = Path(temp) / f"seed{seed:d}-{steps:d}.txt"
            subprocess.run([binary, "--seed", str(seed), str(steps), "--journal", str(path)], cwd=temp, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)  # fmt: skip
            journals[path.stem] = b"".join(x + b"\n" for x in path.read_bytes().split(b"\n") if x and x != b"restart")
    for journal in sorted(CORPUS.glob("*.txt")):
        journals[f"corpus-{journal.stem}"] = journal.read_bytes()
    bundle(journals, 8)
    print(f"{len(journals):d} journals in 8 parts: now python -m dbat.harness.bot --record")
    return 0


def main(argv: list[str] | None = None) -> int:
    from dbat.harness.techniques import main as drive

    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "--make":
        if len(args) != 5:
            print(__doc__, file=sys.stderr)
            return 2
        return make(args[1], int(args[2]), int(args[3]), int(args[4]))
    return drive(argv, "dbat.harness.bot", run_shard)


if __name__ == "__main__":
    sys.exit(main())
