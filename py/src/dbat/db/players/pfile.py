"""Player files, plrfiles/<bucket>/<name>.plr, as libs/dbat/src/db/players/pfile.cpp: a line for each thing kept
about a character, "<tag>: <value>", where the tag is 4 characters. A few tags are followed by a list or a string on
the lines after them (Desc, Skil, SklB, Bonu, Affs). Most are written only when they differ from their default
(dbat.consts' PFDEF_*).

PFILE_TAGS is every tag: how it is read and how it is written, in the order the file has them, then the tags only
older files have (converted from the C++'s table by a one-off script).
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    MAX_AFFECT,
    NUM_CLASSES,
    NUM_COLOR,
    PFDEF_AC,
    PFDEF_ACCURACY,
    PFDEF_ALIGNMENT,
    PFDEF_BADPWS,
    PFDEF_BANK,
    PFDEF_BASEKI,
    PFDEF_BASEPL,
    PFDEF_BASEST,
    PFDEF_CHA,
    PFDEF_CLASS,
    PFDEF_CON,
    PFDEF_DEX,
    PFDEF_DISTFEA,
    PFDEF_DROOM,
    PFDEF_DRUNK,
    PFDEF_EXP,
    PFDEF_EYE,
    PFDEF_FREEZELEV,
    PFDEF_GAUNTLET,
    PFDEF_GOLD,
    PFDEF_HAIRL,
    PFDEF_HEIGHT,
    PFDEF_HOMETOWN,
    PFDEF_HUNGER,
    PFDEF_INT,
    PFDEF_INVISLEV,
    PFDEF_KI,
    PFDEF_LEVEL,
    PFDEF_LOADROOM,
    PFDEF_LPLAY,
    PFDEF_MAXKI,
    PFDEF_OLC,
    PFDEF_PRACTICES,
    PFDEF_RACE,
    PFDEF_SKIN,
    PFDEF_SPEAKING,
    PFDEF_STR,
    PFDEF_THIRST,
    PFDEF_WEIGHT,
    PFDEF_WIMPLEV,
    PFDEF_WIS,
    PLR_FILE,
    SKILL_TABLE_SIZE,
    AdminFlag,
    AdminLevel,
    AffFlag,
    Apply,
    AuraColor,
    BonusTrait,
    Condition,
    ConnectionState,
    DistinguishingFeature,
    EyeColor,
    FightPreference,
    HairColor,
    HairLength,
    HairStyle,
    Limb,
    LogLevel,
    Mutation,
    NewsBoard,
    PindexFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    Sex,
    Size,
    SkinColor,
    Song,
    Stat,
    WearSlot,
)
from dbat.db.fileop import player_path
from dbat.db.players.index import get_ptable_by_name, save_player_index
from dbat.db.players.script_vars import save_char_vars
from dbat.entities import Character
from dbat.entities.affect import (
    affect_checked_specific,
    affect_is_loadable,
)
from dbat.entities.field_paths import get_path, set_path
from dbat.entities.flags import has_flag
from dbat.entities.game_world import game_now
from dbat.flags import GameFlag
from dbat.game_enum import Family, member_or
from dbat.io.load_error import load_error
from dbat.io.reader import ascii_flags, c_atol, c_atoll, fields, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import flag_letters
from dbat.races import Race, genome_by_id, genome_id
from dbat.senseis import Sensei
from dbat.skills import Skill, ability_by_id
from dbat.sparse import set_or_drop
from dbat.structs import GameWorld, affected_type
from dbat.systems.class_ import birth_age, max_age
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog
from dbat.vnum import raw_or_none, room_vnum, vnum, vnum_or_none, zone_vnum

__all__ = ["PFILE_TAGS", "load_char", "save_char"]


class pfile_reader:
    """The state a player file is read with. Some of it lasts from one line to the next, as the old reader's buffers
    did (quirk): a flags line short of its four words keeps the words of the flags line before it, whichever kind it
    was, and "SkCl", "Tcos", "Ecls" and "Mcls" share their numbers."""

    def __init__(self, g: GameWorld, ch: Character, reader: text_reader) -> None:
        self.g = g
        self.ch = ch
        self.reader = reader
        self.value = ""  # the line after its tag
        self.flag_words = ["", "", "", ""]
        self.num = self.num2 = self.num3 = 0
        self.genomes = [0, 0]  # Geno and Gen1, whose meaning the race says

    def as_int(self) -> int:
        return c_atol(self.value)

    def as_llong(self) -> int:
        return c_atoll(self.value)

    def number64(self) -> int:
        """sscanf("%lld"): 0 if there is no number."""
        return fields(self.value).number64(0)

    def flags[E: GameFlag](self, family: type[E]) -> E:
        """Four flags words, as the family's flags (a word the line lacks is the last line's: quirk)."""
        f = fields(self.value)
        for i in range(4):
            before = f.count
            self.flag_words[i] = f.word(self.flag_words[i], 127)
            if f.count == before:
                break
        return family.from_words([ascii_flags(self.flag_words[i], 0, "asciiflag_conv") for i in range(4)])

    def current_and_max(self) -> int:
        """ "Hit : <current>/<max>" and the like: the max, or 0 if the line doesn't have both."""
        f = fields(self.value)
        f.number64(0)
        ok = f.literal("/")
        mx = f.number64(0)
        return mx if ok and f.count == 2 else 0

    def list_line(self) -> str | None:
        """The next line of a list, as get_line() read it."""
        return self.reader.line()


@dataclass(slots=True)
class pfile_writer:
    g: GameWorld
    ch: Character
    out: text_writer
    affects: list[affected_type]  # as they were before they were taken off to save

    def number(self, tag: str, value: int | bool | vnum | None) -> None:
        """A number: a vnum as its number, none as -1, a bool as 0 or 1."""
        n = raw_or_none(value) if value is None or isinstance(value, vnum) else int(value)
        self.out.write(f"{tag}: {n:d}\n")

    def unless(self, tag: str, value: int | bool | vnum | None, fallback: int | bool | vnum | None) -> None:
        if value != fallback:
            self.number(tag, value)

    def text(self, tag: str, s: str) -> None:
        self.out.write(f"{tag}: {s}\n")

    def text_unless_empty(self, tag: str, s: str) -> None:
        """No line for an empty field, which reads back as empty all the same."""
        if s:
            self.text(tag, s)

    def flags(self, tag: str, value: GameFlag) -> None:
        w = value.words()
        self.out.write(f"{tag}: {flag_letters(w[0])} {flag_letters(w[1])} {flag_letters(w[2])} {flag_letters(w[3])}\n")


def _read_race(r: pfile_reader) -> None:
    """The race by its number (one there isn't: a human, logged)."""
    n = r.as_int()
    race = Race.by_id(n)
    if race is None:
        mud_log("SYSERR: Invalid race {:d} for player {}", n, r.ch.name)
        race = Race.HUMAN
    r.ch.race = race


def _read_mimic(r: pfile_reader) -> None:
    """The race mimicked, by its number (one there isn't: none, logged)."""
    n = r.as_int()
    race = Race.by_id(n)
    if race is None:
        mud_log("SYSERR: Invalid mimicked race {:d} for player {}", n, r.ch.name)
    r.ch.mimic = race


def _write_mimic(w: pfile_writer, tag: str) -> None:
    """Written only while mimicking, so a Mimi line always names a race (0 is Human)."""
    race = w.ch.mimic
    if race is not None:
        w.number(tag, race.id)


def _read_sensei(r: pfile_reader) -> None:
    """The sensei by their number (one there isn't: a commoner, logged)."""
    n = r.as_int()
    sensei = Sensei.by_id(n)
    if sensei is None:
        mud_log("SYSERR: Invalid class {:d} for player {}", n, r.ch.name)
        sensei = Sensei.COMMONER
    r.ch.sensei = sensei


def _read_affects(r: pfile_reader) -> None:
    r.ch.affected_by = r.flags(AffFlag)


def _read_admin_flags(r: pfile_reader) -> None:
    r.ch.admflags = r.flags(AdminFlag)


def _read_player_flags(r: pfile_reader) -> None:
    """A PC's player flags, from the line (an NPC's are lost, logged, as char_get_player_flags() reads them)."""

    ps = r.ch.player_data("player_flags")
    flags = r.flags(PlayerFlag)
    if ps is not None:
        ps.player_flags = flags


def _read_pref(r: pfile_reader) -> None:
    """A PC's preferences, from the line (an NPC's are lost, logged, as char_get_pref() reads them)."""

    ps = r.ch.player_data("pref")
    flags = r.flags(PrefFlag)
    if ps is not None:
        ps.pref = flags


def kill_ems(s: str) -> str:
    """ "\\r\\r" as one "\\r", as the old kill_ems() left a description."""
    return s.replace("\r\r", "\r")


def _id_of(skill: Skill | None) -> int:
    """A skill's number in the file; 0 for none."""
    return skill.id if skill is not None else 0


def read_skills(r: pfile_reader, mods: bool) -> None:
    """A list of skills, "<skill> <value> <perfection>" a line, up to one whose skill is 0 (quirk: whose perfection,
    if the line leaves it out, is the line before's, and is given to skill 0)."""
    num = num2 = num3 = 0
    while True:
        line = r.list_line()
        if line is None:
            break
        f = fields(line)
        num = f.number(num)  # once one fails, the rest are left as they were
        num2 = f.number(num2)
        num3 = f.number(num3)
        skill = Skill.by_id(num)
        if skill is not None:
            if mods:
                r.ch.set_skill_mod(skill, num2)
            else:
                r.ch.set_skill_base(skill, num2)
            r.ch.set_skill_perfection(skill, num3)
        elif (
            400 <= num < SKILL_TABLE_SIZE
        ):  # (SKILL_FIRST)  # a number a player's skills could hold, but no skill's: dropped
            mud_log("SYSERR: {} has an unknown skill {:d}, dropped", r.ch.name, num)
        if num == 0:
            break


def write_skills(w: pfile_writer, tag: str, mods: bool) -> None:
    if w.ch.admlevel >= AdminLevel.IMMORTAL:
        return
    w.out.write(f"{tag}:\n")
    for i in Skill:
        value = w.ch.skill_mod(i) if mods else w.ch.skill_base(i)
        if value:
            w.out.write(f"{i.id:d} {value:d} {w.ch.skill_perfection(i):d}\n")
    w.out.write("0 0\n")


def read_affects(r: pfile_reader) -> None:
    num = 0
    while True:
        line = r.list_line()
        if line is None:
            break
        n = [0] * 6
        f = fields(line)
        for i in range(6):
            before = f.count
            n[i] = f.number(n[i])
            if f.count == before:
                break
        num = n[0]
        if num != 0:
            bit = AffFlag.from_bit(n[4])  # a number past the affects isn't loaded
            kind = ability_by_id(num)  # one that is no skill or spell isn't either
            apply = Apply.by_id(n[3])  # nor one whose location isn't
            af = affected_type(
                type=kind,
                duration=n[1],
                modifier=n[2],
                location=apply if apply is not None else Apply.NONE,
                bitvector=bit if bit is not None else AffFlag.DONTUSE,
                specific=affect_checked_specific(apply, n[5]) if apply is not None else 0,
            )
            if bit is not None and kind is not None and apply is not None and affect_is_loadable(af):
                r.ch.add_affect(af)
            else:
                mud_log("SYSERR: {} has an impossible saved affect: {}", r.ch.display_name(), line)
        if num == 0:
            break


# The tags whose reading or writing is more than a line


def _read_Desc(r: pfile_reader) -> None:
    r.ch.description = r.reader.tilde_string("its description")


def _write_Desc(w: pfile_writer, t: str) -> None:
    if w.ch.description:
        w.out.write(f"Desc:\n{kill_ems(w.ch.description)}~\n")


def _read_Tcos(r: pfile_reader) -> None:
    f = fields(r.value)
    r.num2 = f.number(r.num2)
    if f.count == 1:
        r.num3 = f.number(r.num3)
    if f.count == 2 and 0 <= r.num2 < 6:
        if r.num3:
            r.ch.bought_forms.add(r.num2 + 1)
        else:
            r.ch.bought_forms.discard(r.num2 + 1)


def _write_Tcos(w: pfile_writer, t: str) -> None:
    for i in range(6):
        if i + 1 in w.ch.bought_forms:
            w.out.write(f"{t}: {i:d} 1\n")


def _read_SkCl(r: pfile_reader) -> None:
    f = fields(r.value)
    r.num2 = f.number(r.num2)
    if f.count == 1:
        r.num3 = f.number(r.num3)
    r.ch.practice_points = r.num3


def _write_SkCl(w: pfile_writer, t: str) -> None:
    for i in range(NUM_CLASSES):
        if w.ch.practice_points != PFDEF_PRACTICES:
            w.out.write(f"{t}: {i:d} {w.ch.practice_points:d}\n")


def _read_Bonu(r: pfile_reader) -> None:
    num = [0] * len(BonusTrait)
    line = r.list_line()
    if line is not None:
        f = fields(line)
        for i in range(len(num)):
            before = f.count
            num[i] = f.number(num[i])
            if f.count == before:
                break
    for trait in BonusTrait:
        if num[trait.id] > 0:
            r.ch.set_bonus(trait, num[trait.id])


def _write_Bonu(w: pfile_writer, t: str) -> None:
    w.out.write(f"{t}:\n" + " ".join(f"{w.ch.bonus(trait):d}" for trait in BonusTrait) + "\n")


def _write_Affs(w: pfile_writer, t: str) -> None:
    w.out.write(f"{t}:\n")
    for saved in w.affects:
        if saved.type:
            w.out.write(
                f"{saved.type.id:d} {saved.duration:d} {saved.modifier:d} {saved.location.id:d} "
                f"{saved.bitvector.bit:d} {saved.specific:d}\n"
            )
    w.out.write("0 0 0 0 0 0\n")


def _read_Colr(r: pfile_reader) -> None:
    f = fields(r.value)
    r.num = f.number(r.num)
    colour = f.word("", 127)
    if f.count == 2 and 0 <= r.num < NUM_COLOR:
        ps = r.ch.player_specials
        assert ps is not None
        set_or_drop(ps.color_choices, r.num, colour, "")


def _write_Colr(w: pfile_writer, t: str) -> None:
    ps = w.ch.player_specials
    assert ps is not None
    for i in range(NUM_COLOR):
        if i in ps.color_choices:
            w.out.write(f"{t}: {i:d} {ps.color_choices[i]}\r\n")  # quirk: "\r\n"


def _read_Affv(r: pfile_reader) -> None:
    while (line := r.list_line()) is not None:  # up to its "0"
        if c_atol(line) == 0:
            break


def _read_cls(r: pfile_reader) -> None:
    f = fields(r.value)
    r.num = f.number(r.num)
    if f.count == 1 and f.literal("="):
        r.num2 = f.number(r.num2)


_read_Ecls = _read_Mcls = _read_cls


@dataclass(frozen=True, slots=True)
class pfile_tag:
    tag: str
    read: Callable[[pfile_reader], object]
    write: Callable[[pfile_writer, str], object] | None  # None for tags only read, from older files
    path: str | None = None  # the character's field it holds, for a tag made by int_field() and the rest


_ALWAYS = object()  # int_field's default for a tag written whatever its value


def int_field(tag: str, path: str, default: object = _ALWAYS,
              read: Callable[[pfile_reader], object] = pfile_reader.as_int) -> pfile_tag:  # fmt: skip
    """A tag holding one field of the character, by its path: written unless it's the default (or always)."""
    if default is _ALWAYS:
        return pfile_tag(
            tag, lambda r: set_path(r.ch, path, read(r)), lambda w, t: w.number(t, get_path(w.ch, path)), path
        )
    return pfile_tag(
        tag,
        lambda r: set_path(r.ch, path, read(r)),
        lambda w, t: w.unless(t, get_path(w.ch, path), default),  # type: ignore[arg-type]
        path,
    )


def enum_field(tag: str, path: str, family: type[Family], default: object, none: int = -1) -> pfile_tag:
    """A tag holding one field of the character, the number of a family's member, or `none`'s for none: written unless
    it's the default, which is also what a number without a member is read as (logged, but for `none`'s where none is
    the default)."""

    def read(r: pfile_reader) -> None:
        n = r.as_int()
        if default is None and n == none:
            set_path(r.ch, path, None)
        else:
            set_path(r.ch, path, member_or(family, n, default, f"player {r.ch.name}"))

    def write(w: pfile_writer, t: str) -> None:
        value = get_path(w.ch, path)
        if value is not default:
            w.number(t, value.id if value is not None else none)

    return pfile_tag(tag, read, write, path)


def text_field(tag: str, path: str, *, always: bool = False) -> pfile_tag:
    """A tag holding one text field of the character: written unless it's empty (or always)."""
    if always:
        return pfile_tag(
            tag, lambda r: set_path(r.ch, path, r.value), lambda w, t: w.text(t, get_path(w.ch, path)), path
        )
    return pfile_tag(
        tag, lambda r: set_path(r.ch, path, r.value), lambda w, t: w.text_unless_empty(t, get_path(w.ch, path)), path
    )


def field_tag(tag: str, path: str, read: Callable[[pfile_reader], object],
              write: Callable[[pfile_writer, str], object] | None) -> pfile_tag:  # fmt: skip
    """A tag holding one field of the character, read by read, written by write (None: only read, from older files)."""
    return pfile_tag(tag, lambda r: set_path(r.ch, path, read(r)), write, path)


def genome_numbers(ch: Character) -> list[int]:
    """A mutant's mutations' numbers, or a bio-android's genomes'."""
    if ch.race is Race.MUTANT:
        return [m.id for m in ch.mutations]
    return [genome_id(race) for race in ch.genomes] if ch.race is Race.BIO else []


def genome_tag(tag: str, i: int) -> pfile_tag:
    def read(r: pfile_reader) -> None:
        r.genomes[i] = r.as_int()

    def write(w: pfile_writer, t: str) -> None:
        numbers = genome_numbers(w.ch)
        if i < len(numbers):
            w.number(t, numbers[i])

    return pfile_tag(tag, read, write)


def training_tag(tag: str, stat: Stat) -> pfile_tag:
    return pfile_tag(
        tag, lambda r: r.ch.set_training(stat, r.as_int()), lambda w, t: w.unless(t, w.ch.training(stat), 0)
    )


def board_tag(tag: str, board: NewsBoard) -> pfile_tag:
    return pfile_tag(
        tag, lambda r: r.ch.set_last_read(board, r.as_llong()), lambda w, t: w.unless(t, w.ch.last_read(board), 0)
    )


def limb_tag(tag: str, limb: Limb) -> pfile_tag:
    return pfile_tag(tag, lambda r: r.ch.set_limb(limb, r.as_int()), lambda w, t: w.unless(t, w.ch.limb(limb), 0))


def buoy_tag(tag: str, n: int) -> pfile_tag:
    return pfile_tag(
        tag,
        lambda r: r.ch.set_buoy(n, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, w.ch.buoy(n), room_vnum(0)),
    )


# In the order they are written
PFILE_TAGS: tuple[pfile_tag, ...] = (
    field_tag("Name", "name", lambda r: r.value, lambda w, t: w.text_unless_empty(t, w.ch.display_name())),
    field_tag("User", "loguser", lambda r: r.value, lambda w, t: w.text(t, w.ch.account_name())),
    text_field("Voic", "voice"),
    text_field("RPfe", "feature"),
    int_field("Trns", "ability_trains", 0),
    pfile_tag("Desc", _read_Desc, _write_Desc),
    text_field("PfIn", "poofin"),
    text_field("PfOt", "poofout"),
    enum_field("Sex ", "sex", Sex, Sex.NEUTRAL),
    enum_field("Size", "size", Size, None),
    pfile_tag("Clas", lambda r: _read_sensei(r), lambda w, t: w.unless(t, w.ch.sensei.id, PFDEF_CLASS)),
    pfile_tag("Race", lambda r: _read_race(r), lambda w, t: w.unless(t, w.ch.race.id, PFDEF_RACE)),
    pfile_tag(
        "Raci",
        lambda r: r.ch.set_racial_preference(r.as_int()),
        lambda w, t: w.unless(t, w.ch.racial_preference(), PFDEF_BANK),
    ),
    enum_field("AdmL", "admlevel", AdminLevel, AdminLevel.MORTAL),
    int_field("Levl", "level", PFDEF_LEVEL),
    int_field("HitD", "race_level", PFDEF_LEVEL),
    int_field("LvlA", "level_adj", PFDEF_LEVEL),
    int_field("Home", "hometown", PFDEF_HOMETOWN, read=lambda r: vnum_or_none(room_vnum, r.as_int())),
    int_field("Id  ", "idnum", read=lambda r: c_atol(r.value)),
    int_field("Brth", "time.birth", read=pfile_reader.as_llong),
    int_field("Crtd", "time.created", read=pfile_reader.as_llong),
    int_field("MxAg", "time.maxage", read=pfile_reader.as_llong),
    int_field("Plyd", "time.played", read=pfile_reader.as_llong),
    int_field("Last", "time.logon", read=pfile_reader.as_llong),
    text_field("Host", "host"),
    int_field("Hite", "height", PFDEF_HEIGHT),
    int_field("Wate", "weight", PFDEF_HEIGHT),
    int_field("Alin", "alignment", PFDEF_ALIGNMENT),
    enum_field("Aura", "aura", AuraColor, AuraColor.WHITE),
    pfile_tag(
        "Act ",
        lambda r: _read_player_flags(r),
        lambda w, t: w.flags(t, w.ch.player_flags()),
    ),
    pfile_tag(
        "Aff ",
        lambda r: _read_affects(r),
        lambda w, t: w.flags(t, w.ch.affected_by),
    ),
    pfile_tag("Pref", lambda r: _read_pref(r), lambda w, t: w.flags(t, w.ch.preferences())),
    pfile_tag("AdmF", lambda r: _read_admin_flags(r), lambda w, t: w.flags(t, w.ch.admflags)),
    int_field("Wimp", "wimp_level", PFDEF_WIMPLEV),
    enum_field("PwrA", "song", Song, None, none=0),
    int_field("Frez", "freeze_level", PFDEF_FREEZELEV),
    int_field("Invs", "invis_level", PFDEF_INVISLEV),
    int_field("Room", "load_room", PFDEF_LOADROOM, read=lambda r: vnum_or_none(room_vnum, r.as_int())),
    int_field("Badp", "bad_pws", PFDEF_BADPWS),
    pfile_tag("Tcos", _read_Tcos, _write_Tcos),
    pfile_tag("SkCl", _read_SkCl, _write_SkCl),
    pfile_tag(
        "Hung",
        lambda r: r.ch.set_condition(Condition.HUNGER, r.as_int()),
        lambda w, t: (
            w.unless(t, w.ch.condition(Condition.HUNGER), PFDEF_HUNGER) if w.ch.admlevel < AdminLevel.IMMORTAL else None
        ),
    ),
    pfile_tag(
        "Thir",
        lambda r: r.ch.set_condition(Condition.THIRST, r.as_int()),
        lambda w, t: (
            w.unless(t, w.ch.condition(Condition.THIRST), PFDEF_THIRST) if w.ch.admlevel < AdminLevel.IMMORTAL else None
        ),
    ),
    pfile_tag(
        "Drnk",
        lambda r: r.ch.set_condition(Condition.DRUNK, r.as_int()),
        lambda w, t: (
            w.unless(t, w.ch.condition(Condition.DRUNK), PFDEF_DRUNK) if w.ch.admlevel < AdminLevel.IMMORTAL else None
        ),
    ),
    field_tag("Str ", "real_abils.str", pfile_reader.as_int, lambda w, t: w.unless(t, w.ch.aff_abils.str, PFDEF_STR)),
    field_tag(
        "Int ", "real_abils.intel", pfile_reader.as_int, lambda w, t: w.unless(t, w.ch.aff_abils.intel, PFDEF_INT)
    ),
    field_tag("Wis ", "real_abils.wis", pfile_reader.as_int, lambda w, t: w.unless(t, w.ch.aff_abils.wis, PFDEF_WIS)),
    field_tag("Dex ", "real_abils.dex", pfile_reader.as_int, lambda w, t: w.unless(t, w.ch.aff_abils.dex, PFDEF_DEX)),
    field_tag("Con ", "real_abils.con", pfile_reader.as_int, lambda w, t: w.unless(t, w.ch.aff_abils.con, PFDEF_CON)),
    field_tag("Cha ", "real_abils.cha", pfile_reader.as_int, lambda w, t: w.unless(t, w.ch.aff_abils.cha, PFDEF_CHA)),
    int_field("Cool", "con_cooldown", PFDEF_BANK),
    field_tag(
        "Scoo",
        "con_sdcooldown",
        pfile_reader.as_int,
        lambda w, t: w.number(t, w.ch.con_sdcooldown) if w.ch.con_cooldown != PFDEF_BANK else None,
    ),
    int_field("Ac  ", "armor", PFDEF_AC),
    int_field("Abso", "absorbs", PFDEF_GOLD),
    int_field("INGl", "ingestLearned", PFDEF_GOLD),
    int_field("Upgr", "upgrade", PFDEF_GOLD),
    field_tag(
        "Forg",
        "forgeting",
        lambda r: Skill.by_id(r.as_int()),
        lambda w, t: w.unless(t, _id_of(w.ch.forgeting), PFDEF_BANK),
    ),
    int_field("Forc", "forgetcount", PFDEF_BANK),
    int_field("Kaio", "kaioken", PFDEF_GOLD),
    int_field("Gold", "gold", PFDEF_GOLD),
    int_field("Bank", "bank_gold", PFDEF_BANK),
    int_field("Exp ", "exp", PFDEF_EXP, read=pfile_reader.as_llong),
    int_field("Tcla", "transclass", PFDEF_EXP),
    int_field("Mexp", "moltexp", PFDEF_EXP, read=lambda r: r.number64()),
    int_field("Majm", "majinizer", PFDEF_EXP, read=lambda r: r.number64()),
    int_field("Mlvl", "moltlevel", PFDEF_EXP),
    int_field("Fisd", "accuracy_mod", PFDEF_ACCURACY),
    int_field("Pole", "accuracy", PFDEF_ACCURACY),
    enum_field("Prff", "preference", FightPreference, None, none=0),
    pfile_tag(
        "Spek",
        lambda r: r.ch.set_speaking(r.as_int()),
        lambda w, t: w.unless(t, w.ch.speaking(), PFDEF_SPEAKING),
    ),
    field_tag(
        "Olc ",
        "olc_zone",
        lambda r: vnum_or_none(zone_vnum, r.as_int()),
        lambda w, t: w.unless(t, raw_or_none(w.ch.olc_zone), raw_or_none(PFDEF_OLC)),
    ),
    int_field("Gaun", "gauntlet", PFDEF_GAUNTLET),
    genome_tag("Geno", 0),
    genome_tag("Gen1", 1),
    enum_field("Posi", "position", Position, Position.STANDING),
    int_field("LFPC", "lifeperc", PFDEF_WEIGHT),
    int_field("Bpl ", "basepl", PFDEF_BASEPL, read=lambda r: r.number64()),
    int_field("Bki ", "baseki", PFDEF_BASEKI, read=lambda r: r.number64()),
    int_field("Bst ", "basest", PFDEF_BASEST, read=lambda r: r.number64()),
    int_field("Droo", "droom", PFDEF_DROOM, read=lambda r: vnum_or_none(room_vnum, r.as_int())),
    enum_field("Hrl ", "hairl", HairLength, HairLength.BALD),
    enum_field("Hrs ", "hairs", HairStyle, HairStyle.NONE),
    enum_field("Hrc ", "hairc", HairColor, HairColor.NONE),
    enum_field("Skn ", "skin", SkinColor, SkinColor.WHITE),
    enum_field("Eye ", "eye", EyeColor, EyeColor.BLUE),
    enum_field("Phas", "distfea", DistinguishingFeature, DistinguishingFeature.EYE),
    int_field("Fury", "fury", PFDEF_HAIRL),
    buoy_tag("Rad1", 1),
    buoy_tag("Rad2", 2),
    buoy_tag("Rad3", 3),
    int_field("Lpla", "lastpl", PFDEF_LPLAY, read=pfile_reader.as_llong),
    int_field("Lint", "lastint", PFDEF_LPLAY, read=pfile_reader.as_llong),
    int_field("Deat", "deathtime", PFDEF_LPLAY, read=pfile_reader.as_llong),
    int_field("Rtim", "rewtime", PFDEF_LPLAY, read=pfile_reader.as_llong),
    int_field("Boos", "boosts", PFDEF_DISTFEA),
    int_field("Maji", "majinize", PFDEF_LPLAY),
    int_field("Blss", "blesslvl", PFDEF_HEIGHT),
    board_tag("Boam", NewsBoard.MORTAL),
    board_tag("Boai", NewsBoard.IMMORTAL),
    board_tag("Boac", NewsBoard.REQUEST),
    board_tag("Boad", NewsBoard.PUNISHMENT),
    board_tag("Boab", NewsBoard.BUILDER),
    limb_tag("Lira", Limb.RIGHT_ARM),
    limb_tag("Lila", Limb.LEFT_ARM),
    limb_tag("Lirl", Limb.RIGHT_LEG),
    limb_tag("Lill", Limb.LEFT_LEG),
    int_field("RPP ", "rp", PFDEF_SKIN),
    int_field("RBan", "rbank", PFDEF_SKIN),
    int_field("Supp", "suppression", PFDEF_SKIN),
    pfile_tag(
        "Sups",
        lambda r: r.ch.set_suppressed(r.as_int()),
        lambda w, t: w.unless(t, w.ch.suppressed(), PFDEF_SKIN),
    ),
    int_field("Trp ", "trp", PFDEF_SKIN),
    int_field("Deac", "dcount", PFDEF_EYE),
    training_tag("Trag", Stat.AGILITY),
    training_tag("Trco", Stat.CONSTITUTION),
    training_tag("Trin", Stat.INTELLIGENCE),
    training_tag("Trsp", Stat.SPEED),
    training_tag("Trst", Stat.STRENGTH),
    training_tag("Trwi", Stat.WISDOM),
    int_field("Phse", "starphase", PFDEF_EYE),
    pfile_tag("Mimi", lambda r: _read_mimic(r), lambda w, t: _write_mimic(w, t)),
    int_field("Slot", "skill_slots", PFDEF_EYE),
    int_field("Tgro", "tail_growth", PFDEF_EYE),
    text_field("rDis", "rdisplay"),
    int_field("Rela", "relax_count", PFDEF_EYE),
    pfile_tag("Skil", lambda r: read_skills(r, False), lambda w, t: write_skills(w, t, False)),
    pfile_tag("Bonu", _read_Bonu, _write_Bonu),
    pfile_tag("SklB", lambda r: read_skills(r, True), lambda w, t: write_skills(w, t, True)),
    pfile_tag("Affs", lambda r: read_affects(r), _write_Affs),
    pfile_tag("Colr", _read_Colr, _write_Colr),
    field_tag("Lern", "practice_points", pfile_reader.as_int, None),
    field_tag("Hit ", "max_hit", lambda r: r.current_and_max(), None),
    field_tag("Mana", "max_mana", lambda r: r.current_and_max(), None),
    field_tag("Move", "max_move", lambda r: r.current_and_max(), None),
    field_tag("Ki  ", "max_ki", lambda r: r.current_and_max(), None),
    pfile_tag("LF  ", lambda r: None, None),
    pfile_tag("Affv", _read_Affv, None),
    pfile_tag("Ecls", _read_Ecls, None),
    pfile_tag("Mcls", _read_Mcls, None),
    pfile_tag("Clan", lambda r: None, None),
    pfile_tag("Clar", lambda r: None, None),
    pfile_tag("Damg", lambda r: None, None),
    pfile_tag("Eali", lambda r: None, None),
    pfile_tag("Page", lambda r: None, None),
    pfile_tag("Ship", lambda r: None, None),
    pfile_tag("Shpr", lambda r: None, None),
    pfile_tag("SkRc", lambda r: None, None),
    pfile_tag("Stuk", lambda r: None, None),
    pfile_tag("Thr1", lambda r: None, None),
    pfile_tag("Thr2", lambda r: None, None),
    pfile_tag("Thr3", lambda r: None, None),
    pfile_tag("Thr4", lambda r: None, None),
    pfile_tag("Thr5", lambda r: None, None),
    pfile_tag("ThB1", lambda r: None, None),
    pfile_tag("ThB2", lambda r: None, None),
    pfile_tag("ThB3", lambda r: None, None),
)
_BY_TAG = {row.tag: row for row in PFILE_TAGS}


def read_pfile_tags(g: GameWorld, ch: Character, reader: text_reader) -> None:
    r = pfile_reader(g, ch, reader)
    while (line := reader.line()) is not None:
        if len(line) < 4:
            continue  # no tag; the old reader read past the line's end for one
        row = _BY_TAG.get(line[:4])
        if row is None:
            continue  # an unknown tag is passed over
        r.value = line[4:].lstrip(": ")
        row.read(r)
    for n in r.genomes:  # (a number it hasn't a meaning for, the old kyodaika's 11 too, isn't kept)
        if ch.race is Race.MUTANT and (mutation := Mutation.by_id(n)) is not None:
            ch.add_mutation(mutation)
        elif ch.race is Race.BIO and (genome := genome_by_id(n)) is not None:
            ch.add_genome(genome)


def write_pfile_tags(g: GameWorld, ch: Character, out: text_writer, affects: list[affected_type]) -> None:
    w = pfile_writer(g, ch, out, affects)
    for row in PFILE_TAGS:
        if row.write is not None:
            row.write(w, row.tag)


def load_char(g: GameWorld, name: str, ch: Character) -> int:
    """Loads the player called name into ch: their place in the player index, or -1 if they couldn't be."""
    id_ = get_ptable_by_name(g, name)
    if id_ < 0:
        return -1
    fname = player_path(PLR_FILE, g.player_table[id_].name)
    if fname is None:
        return -1
    try:
        reader = text_reader.open(fname)
    except load_error:
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "SYSERR: Couldn't open player file {}", fname)
        return -1

    # character initializations, necessary to keep some things straight
    ch.affected.clear()
    for i in Skill:
        ch.set_skill_base(i, 0)
        ch.set_skill_mod(i, 0)
        ch.set_skill_perfection(i, 0)
    ch.sex = Sex.NEUTRAL
    ch.size = None
    ch.sensei = Sensei.ROSHI
    ch.loguser = "NOUSER"
    ch.race = nn(Race.by_id(PFDEF_RACE))
    ch.admlevel = AdminLevel.MORTAL
    ch.level = PFDEF_LEVEL
    ch.race_level = PFDEF_LEVEL
    ch.rbank = PFDEF_SKIN
    ch.rp = PFDEF_SKIN
    ch.trp = PFDEF_SKIN
    ch.suppression = PFDEF_SKIN
    ch.set_suppressed(PFDEF_SKIN)
    ch.fury = PFDEF_HAIRL
    ch.level_adj = PFDEF_LEVEL
    ch.hometown = PFDEF_HOMETOWN
    ch.height = PFDEF_HEIGHT
    ch.weight = PFDEF_WEIGHT
    ch.basepl = PFDEF_BASEPL
    ch.health = 1.0
    ch.relax_count = PFDEF_EYE
    ch.blesslvl = PFDEF_HEIGHT
    ch.life = 1.0
    ch.lifeperc = PFDEF_WEIGHT
    ch.position = Position.STANDING
    ch.majinizer = PFDEF_BASEPL
    ch.gauntlet = PFDEF_GAUNTLET
    ch.baseki = PFDEF_BASEKI
    ch.energy = 1.0
    ch.basest = PFDEF_BASEST
    ch.stamina = 1.0
    ch.hairl = HairLength.BALD
    ch.hairc = HairColor.NONE
    ch.skin = SkinColor.WHITE
    ch.eye = EyeColor.BLUE
    ch.hairs = HairStyle.NONE
    ch.distfea = DistinguishingFeature.EYE
    ch.buoys.clear()
    ch.lastpl = PFDEF_LPLAY
    ch.boosts = PFDEF_DISTFEA
    ch.majinize = PFDEF_DISTFEA
    ch.lastint = PFDEF_LPLAY
    ch.deathtime = PFDEF_LPLAY
    ch.starphase = PFDEF_EYE
    ch.mimic = None
    ch.skill_slots = 0
    ch.tail_growth = 0
    for stat in Stat:
        ch.set_training(stat, 0)
    ch.rewtime = PFDEF_LPLAY
    ch.dcount = PFDEF_EYE
    ch.genomes.clear()
    ch.preference = None
    ch.mutations.clear()
    ch.aura = AuraColor.WHITE
    for trait in BonusTrait:
        ch.set_bonus(trait, 0)
    ch.combatexpertise = 0
    ch.song = None
    ch.limbs.clear()
    ch.news_read.clear()
    ch.droom = PFDEF_DROOM
    ch.alignment = PFDEF_ALIGNMENT
    ch.affected_by = AffFlag(0)  # PFDEF_AFFFLAGS is 0
    for flags in (ch.player_flags(), ch.preferences(), ch.admflags):
        for w in range(4):
            flags = flags.with_word(w, 0)
    ch.load_room = PFDEF_LOADROOM
    ch.invis_level = PFDEF_INVISLEV
    ch.freeze_level = PFDEF_FREEZELEV
    ch.wimp_level = PFDEF_WIMPLEV
    ch.song = None
    ch.set_condition(Condition.HUNGER, PFDEF_HUNGER)
    ch.set_condition(Condition.THIRST, PFDEF_THIRST)
    ch.set_condition(Condition.DRUNK, PFDEF_DRUNK)
    ch.bad_pws = PFDEF_BADPWS
    for _ in range(NUM_CLASSES):
        ch.practice_points = PFDEF_PRACTICES
    ch.gold = PFDEF_GOLD
    ch.backstabcool = 0
    ch.con_cooldown = 0
    ch.con_sdcooldown = 0
    ch.bank_gold = PFDEF_BANK
    ch.absorbs = PFDEF_BANK
    ch.ingestLearned = PFDEF_BANK
    ch.set_racial_preference(PFDEF_BANK)
    ch.upgrade = PFDEF_BANK
    ch.forgeting = None  # (PFDEF_BANK, 0: none)
    ch.forgetcount = PFDEF_BANK
    ch.kaioken = PFDEF_BANK
    ch.exp = PFDEF_EXP
    ch.transclass = PFDEF_EXP
    ch.moltexp = PFDEF_EXP
    ch.accuracy_mod = PFDEF_ACCURACY
    ch.accuracy = PFDEF_ACCURACY
    ch.armor = PFDEF_AC
    ch.real_abils.str = PFDEF_STR
    ch.real_abils.dex = PFDEF_DEX
    ch.real_abils.intel = PFDEF_INT
    ch.real_abils.wis = PFDEF_WIS
    ch.real_abils.con = PFDEF_CON
    ch.real_abils.cha = PFDEF_CHA
    ch.set_ki(PFDEF_KI)
    ch.max_ki = PFDEF_MAXKI
    ch.set_speaking(PFDEF_SPEAKING)
    ch.olc_zone = PFDEF_OLC
    ch.host = ""
    ch.time.maxage = 0
    ch.time.created = 0
    ch.time.birth = 0
    ch.follower_ids.clear()
    ps = ch.player_specials
    assert ps is not None
    ps.color_choices.clear()

    try:
        read_pfile_tags(g, ch, reader)
    except load_error as e:
        mudlog(g, LogLevel.NORMAL, AdminLevel.GOD, True, "SYSERR: {}", e.text())
        return -1

    if not ch.time.created:
        mud_log("No creation timestamp for user {}, using current time", ch.display_name())
        ch.time.created = game_now(g)
    if not ch.time.birth:
        mud_log("No birthday for user {}, using standard starting age determination", ch.display_name())
        ch.time.birth = game_now(g) - birth_age(g, ch)
    if not ch.time.maxage:
        mud_log("No max age for user {}, using standard max age determination", ch.display_name())
        ch.time.maxage = ch.time.birth + max_age(ch)

    ch.affect_total()

    if ch.admlevel >= AdminLevel.IMMORTAL:  # initialization for imms
        for i in Skill:  # (the C++ also gave them 100 in the numbers no skill had)
            ch.set_skill_base(i, 100)
        for c in (Condition.HUNGER, Condition.THIRST, Condition.DRUNK):
            ch.set_condition(c, -1)
    if ch.race is Race.ANDROID:
        for c in (Condition.HUNGER, Condition.THIRST, Condition.DRUNK):
            ch.set_condition(c, -1)
    return id_


def save_char(g: GameWorld, ch: Character) -> None:
    """Writes the vital data of a player to the player file, and updates their entry in the player index."""
    if ch.is_npc() or ch.pfilepos < 0:
        return
    # If ch->desc is not null, then we need to update some session data before saving.
    d = ch.desc
    if d is not None:
        if d.host:
            host = ch.host
            if not host or host == d.host:  # quirk: sets what is there
                ch.host = d.host
        # We only update the time.played and time.logon if the character is playing.
        if d.connected == ConnectionState.PLAYING:
            ch.time.played = ch.time.played + (game_now(g) - ch.time.logon)
            ch.time.logon = game_now(g)

    fname = player_path(PLR_FILE, ch.display_name())
    if fname is None:
        return

    if ch.trp < ch.rp:
        ch.trp = ch.rp
    if d is not None and d.acct.user:
        from dbat.net.accounts import save_account

        save_account(d)

    # remove affects from eq and spells (from char_to_store)
    char_eq = [(slot, ch.equipment.unequip(slot)) for slot in WearSlot if ch.equipment[slot] is not None]

    tmp_aff: list[affected_type] = []
    for i in range(MAX_AFFECT):
        if i < len(ch.affected):
            tmp_aff.append(copy.copy(ch.affected[i]))
        else:
            tmp_aff.append(affected_type(bitvector=AffFlag.DONTUSE))  # type 0: not used

    save_char_vars(g, ch)

    if len(ch.affected) > MAX_AFFECT + 1:
        mud_log("SYSERR: WARNING: OUT OF STORE ROOM FOR AFFECTED TYPES!!!")

    # remove the affections so that the raw values are stored; otherwise the effects are doubled when the char logs
    # back in
    while ch.affected:
        ch.remove_affect(ch.affected[0])
    ch.reset_affected_abilities()

    out = text_writer(fname, True)
    write_pfile_tags(g, ch, out, tmp_aff)
    out.commit()

    # add spell and eq affections back in now
    for af in tmp_aff:
        if af.type:
            ch.add_affect(af)
    for slot, obj in char_eq:
        ch.equipment.equip(obj, slot)

    id_ = get_ptable_by_name(g, ch.display_name())
    if id_ < 0:
        return
    p = g.player_table[id_]
    save_index = False
    if p.level != ch.total_level():
        save_index = True
        p.level = ch.total_level()
    if p.admlevel != ch.admlevel:
        save_index = True
        p.admlevel = ch.admlevel
    if p.last != ch.time.logon:
        save_index = True
        p.last = ch.time.logon
    if p.played != ch.lastpl:
        save_index = True
        p.played = ch.lastpl
    old_flags = p.flags
    p.flags = p.flags.with_flag(PindexFlag.DELETED, has_flag(ch, PlayerFlag.DELETED))
    p.flags = p.flags.with_flag(PindexFlag.NODELETE, has_flag(ch, PlayerFlag.NODELETE) or has_flag(ch, PlayerFlag.CRYO))
    p.flags = p.flags.with_flag(
        PindexFlag.NOWIZLIST, has_flag(ch, PlayerFlag.FROZEN) or has_flag(ch, PlayerFlag.NOWIZLIST)
    )
    if p.flags != old_flags or save_index:
        save_player_index(g)
