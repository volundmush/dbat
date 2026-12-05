"""Player files, plrfiles/<bucket>/<name>.plr, as libs/dbat/src/db/players/pfile.cpp: a line for each thing kept
about a character, "<tag>: <value>", where the tag is 4 characters. A few tags are followed by a list or a string on
the lines after them (Desc, Skil, SklB, Bonu, Affs). Most are written only when they differ from their default
(dbat.consts' PFDEF_*).

PFILE_TAGS is every tag: how it is read and how it is written, in the order the file has them, then the tags only
older files have (converted from the C++'s table by a one-off script).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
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
    SKILL_TABLE_SIZE,
    AdminFlag,
    AdminLevel,
    AffFlag,
    Apply,
    AuraColor,
    BonusTrait,
    Condition,
    DistinguishingFeature,
    EyeColor,
    FightPreference,
    HairColor,
    HairLength,
    HairStyle,
    Limb,
    Mutation,
    NewsBoard,
    PlayerFlag,
    Position,
    PrefFlag,
    Sex,
    Size,
    SkinColor,
    Song,
    Stat,
)
from dbat.entities import Character
from dbat.entities.affect import (
    affect_checked_specific,
    affect_is_loadable,
)
from dbat.entities.field_paths import get_path, set_path
from dbat.flags import GameFlag
from dbat.game_enum import Family, member_or
from dbat.legacy.text import TextReader, ascii_flags, c_atol, c_atoll, scanf
from dbat.olc.genolc import flag_letters
from dbat.races import Race, genome_by_id, genome_id
from dbat.senseis import Sensei
from dbat.skills import Skill, ability_by_id
from dbat.sparse import set_or_drop
from dbat.structs import GameWorld, affected_type
from dbat.systems.class_ import birth_age, max_age
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none, room_vnum, vnum, vnum_or_none, zone_vnum

__all__ = ["LOAD_DEFAULTS", "PFILE_TAGS", "after_load", "dumps", "loads", "reset"]


class pfile_reader:
    """The state a player file is read with. Some of it lasts from one line to the next, as the old reader's buffers
    did (quirk): a flags line short of its four words keeps the words of the flags line before it, whichever kind it
    was, and "SkCl", "Tcos", "Ecls" and "Mcls" share their numbers."""

    def __init__(self, ch: Character, reader: TextReader) -> None:
        self.g = ch.world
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
        return scanf(self.value, "%lld").get(0, 0)

    def flags[E: GameFlag](self, family: type[E]) -> E:
        """Four flags words, as the family's flags (a word the line lacks is the last line's: quirk)."""
        s = scanf(self.value, "%127s %127s %127s %127s")
        self.flag_words = [s.get(i, word) for i, word in enumerate(self.flag_words)]
        return family.from_words([ascii_flags(self.flag_words[i], 0, "asciiflag_conv") for i in range(4)])

    def current_and_max(self) -> int:
        """ "Hit : <current>/<max>" and the like: the max, or 0 if the line doesn't have both."""
        s = scanf(self.value, "%lld/%lld")
        return s[1] if s.read == 2 else 0

    def list_line(self) -> str | None:
        """The next line of a list, as get_line() read it."""
        return self.reader.line()


@dataclass(slots=True)
class pfile_writer:
    g: GameWorld
    ch: Character
    out: list[str]
    affects: list[affected_type]  # as they were before they were taken off to save

    def number(self, tag: str, value: int | bool | vnum | None) -> None:
        """A number: a vnum as its number, none as -1, a bool as 0 or 1."""
        n = raw_or_none(value) if value is None or isinstance(value, vnum) else int(value)
        self.out.append(f"{tag}: {n:d}\n")

    def unless(self, tag: str, value: int | bool | vnum | None, fallback: int | bool | vnum | None) -> None:
        if value != fallback:
            self.number(tag, value)

    def text(self, tag: str, s: str) -> None:
        self.out.append(f"{tag}: {s}\n")

    def text_unless_empty(self, tag: str, s: str) -> None:
        """No line for an empty field, which reads back as empty all the same."""
        if s:
            self.text(tag, s)

    def flags(self, tag: str, value: GameFlag) -> None:
        w = value.words()
        self.out.append(f"{tag}: {flag_letters(w[0])} {flag_letters(w[1])} {flag_letters(w[2])} {flag_letters(w[3])}\n")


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
        s = scanf(line, "%d %d %d")
        num, num2, num3 = s.get(0, num), s.get(1, num2), s.get(2, num3)  # once one fails, the rest are as they were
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
    w.out.append(f"{tag}:\n")
    for i in Skill:
        value = w.ch.skill_mod(i) if mods else w.ch.skill_base(i)
        if value:
            w.out.append(f"{i.id:d} {value:d} {w.ch.skill_perfection(i):d}\n")
    w.out.append("0 0\n")


def read_affects(r: pfile_reader) -> None:
    num = 0
    while True:
        line = r.list_line()
        if line is None:
            break
        s = scanf(line, "%d " * 6)
        n = [s.get(i, 0) for i in range(6)]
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
        w.out.append(f"Desc:\n{kill_ems(w.ch.description)}~\n")


def _read_Tcos(r: pfile_reader) -> None:
    s = scanf(r.value, "%d %d")
    r.num2, r.num3 = s.get(0, r.num2), s.get(1, r.num3)
    if s.read == 2 and 0 <= r.num2 < 6:
        if r.num3:
            r.ch.bought_forms.add(r.num2 + 1)
        else:
            r.ch.bought_forms.discard(r.num2 + 1)


def _write_Tcos(w: pfile_writer, t: str) -> None:
    for i in range(6):
        if i + 1 in w.ch.bought_forms:
            w.out.append(f"{t}: {i:d} 1\n")


def _read_SkCl(r: pfile_reader) -> None:
    s = scanf(r.value, "%d %d")
    r.num2, r.num3 = s.get(0, r.num2), s.get(1, r.num3)
    r.ch.practice_points = r.num3


def _write_SkCl(w: pfile_writer, t: str) -> None:
    for i in range(NUM_CLASSES):
        if w.ch.practice_points != PFDEF_PRACTICES:
            w.out.append(f"{t}: {i:d} {w.ch.practice_points:d}\n")


def _read_Bonu(r: pfile_reader) -> None:
    line = r.list_line()
    s = scanf(line or "", "%d " * len(BonusTrait))
    num = [s.get(i, 0) for i in range(len(BonusTrait))]
    for trait in BonusTrait:
        if num[trait.id] > 0:
            r.ch.set_bonus(trait, num[trait.id])


def _write_Bonu(w: pfile_writer, t: str) -> None:
    w.out.append(f"{t}:\n" + " ".join(f"{w.ch.bonus(trait):d}" for trait in BonusTrait) + "\n")


def _write_Affs(w: pfile_writer, t: str) -> None:
    w.out.append(f"{t}:\n")
    for saved in w.affects:
        if saved.type:
            w.out.append(
                f"{saved.type.id:d} {saved.duration:d} {saved.modifier:d} {saved.location.id:d} "
                f"{saved.bitvector.bit:d} {saved.specific:d}\n"
            )
    w.out.append("0 0 0 0 0 0\n")


def _read_Colr(r: pfile_reader) -> None:
    s = scanf(r.value, "%d %127s")
    r.num = s.get(0, r.num)
    colour = s.get(1, "")
    if s.read == 2 and 0 <= r.num < NUM_COLOR:
        ps = r.ch.player_specials
        assert ps is not None
        set_or_drop(ps.color_choices, r.num, colour, "")


def _write_Colr(w: pfile_writer, t: str) -> None:
    ps = w.ch.player_specials
    assert ps is not None
    for i in range(NUM_COLOR):
        if i in ps.color_choices:
            w.out.append(f"{t}: {i:d} {ps.color_choices[i]}\r\n")  # quirk: "\r\n"


def _read_Affv(r: pfile_reader) -> None:
    while (line := r.list_line()) is not None:  # up to its "0"
        if c_atol(line) == 0:
            break


def _read_cls(r: pfile_reader) -> None:
    s = scanf(r.value, "%d=%d")
    r.num, r.num2 = s.get(0, r.num), s.get(1, r.num2)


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


def loads(ch: Character, reader: TextReader) -> None:
    """A player file read into ch (over what reset() left there); load_error if it is damaged."""
    r = pfile_reader(ch, reader)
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


def dumps(ch: Character, affects: list[affected_type]) -> str:
    """ch's player file; affects are theirs, as they were before they were taken off to save."""
    w = pfile_writer(ch.world, ch, [], affects)
    for row in PFILE_TAGS:
        if row.write is not None:
            row.write(w, row.tag)
    return "".join(w.out)


def _no_skills(ch: Character) -> None:
    for i in Skill:
        ch.set_skill_base(i, 0)
        ch.set_skill_mod(i, 0)
        ch.set_skill_perfection(i, 0)


# What a character is set to before their file is read over it, in this order: a field's path and its value, or a
# function of the character for what a field can't say
LOAD_DEFAULTS: tuple[tuple[str, object] | Callable[[Character], object], ...] = (
    lambda ch: ch.affected.clear(),
    _no_skills,
    ("sex", Sex.NEUTRAL),
    ("size", None),
    ("sensei", Sensei.ROSHI),
    ("loguser", "NOUSER"),
    ("race", nn(Race.by_id(PFDEF_RACE))),
    ("admlevel", AdminLevel.MORTAL),
    ("level", PFDEF_LEVEL),
    ("race_level", PFDEF_LEVEL),
    ("rbank", PFDEF_SKIN),
    ("rp", PFDEF_SKIN),
    ("trp", PFDEF_SKIN),
    ("suppression", PFDEF_SKIN),
    lambda ch: ch.set_suppressed(PFDEF_SKIN),
    ("fury", PFDEF_HAIRL),
    ("level_adj", PFDEF_LEVEL),
    ("hometown", PFDEF_HOMETOWN),
    ("height", PFDEF_HEIGHT),
    ("weight", PFDEF_WEIGHT),
    ("basepl", PFDEF_BASEPL),
    ("health", 1.0),
    ("relax_count", PFDEF_EYE),
    ("blesslvl", PFDEF_HEIGHT),
    ("life", 1.0),
    ("lifeperc", PFDEF_WEIGHT),
    ("position", Position.STANDING),
    ("majinizer", PFDEF_BASEPL),
    ("gauntlet", PFDEF_GAUNTLET),
    ("baseki", PFDEF_BASEKI),
    ("energy", 1.0),
    ("basest", PFDEF_BASEST),
    ("stamina", 1.0),
    ("hairl", HairLength.BALD),
    ("hairc", HairColor.NONE),
    ("skin", SkinColor.WHITE),
    ("eye", EyeColor.BLUE),
    ("hairs", HairStyle.NONE),
    ("distfea", DistinguishingFeature.EYE),
    lambda ch: ch.buoys.clear(),
    ("lastpl", PFDEF_LPLAY),
    ("boosts", PFDEF_DISTFEA),
    ("majinize", PFDEF_DISTFEA),
    ("lastint", PFDEF_LPLAY),
    ("deathtime", PFDEF_LPLAY),
    ("starphase", PFDEF_EYE),
    ("mimic", None),
    ("skill_slots", 0),
    ("tail_growth", 0),
    lambda ch: [ch.set_training(stat, 0) for stat in Stat],
    ("rewtime", PFDEF_LPLAY),
    ("dcount", PFDEF_EYE),
    lambda ch: ch.genomes.clear(),
    ("preference", None),
    lambda ch: ch.mutations.clear(),
    ("aura", AuraColor.WHITE),
    lambda ch: [ch.set_bonus(trait, 0) for trait in BonusTrait],
    ("combatexpertise", 0),
    ("song", None),
    lambda ch: ch.limbs.clear(),
    lambda ch: ch.news_read.clear(),
    ("droom", PFDEF_DROOM),
    ("alignment", PFDEF_ALIGNMENT),
    ("affected_by", AffFlag(0)),  # PFDEF_AFFFLAGS is 0
    lambda ch: (ch.player_flags(), ch.preferences()),  # quirk: meant to clear them; it reads them, changing nothing
    ("load_room", PFDEF_LOADROOM),
    ("invis_level", PFDEF_INVISLEV),
    ("freeze_level", PFDEF_FREEZELEV),
    ("wimp_level", PFDEF_WIMPLEV),
    ("song", None),
    lambda ch: ch.set_condition(Condition.HUNGER, PFDEF_HUNGER),
    lambda ch: ch.set_condition(Condition.THIRST, PFDEF_THIRST),
    lambda ch: ch.set_condition(Condition.DRUNK, PFDEF_DRUNK),
    ("bad_pws", PFDEF_BADPWS),
    ("practice_points", PFDEF_PRACTICES),  # (the C++ set it once for each class)
    ("gold", PFDEF_GOLD),
    ("backstabcool", 0),
    ("con_cooldown", 0),
    ("con_sdcooldown", 0),
    ("bank_gold", PFDEF_BANK),
    ("absorbs", PFDEF_BANK),
    ("ingestLearned", PFDEF_BANK),
    lambda ch: ch.set_racial_preference(PFDEF_BANK),
    ("upgrade", PFDEF_BANK),
    ("forgeting", None),  # (PFDEF_BANK, 0: none)
    ("forgetcount", PFDEF_BANK),
    ("kaioken", PFDEF_BANK),
    ("exp", PFDEF_EXP),
    ("transclass", PFDEF_EXP),
    ("moltexp", PFDEF_EXP),
    ("accuracy_mod", PFDEF_ACCURACY),
    ("accuracy", PFDEF_ACCURACY),
    ("armor", PFDEF_AC),
    ("real_abils.str", PFDEF_STR),
    ("real_abils.dex", PFDEF_DEX),
    ("real_abils.intel", PFDEF_INT),
    ("real_abils.wis", PFDEF_WIS),
    ("real_abils.con", PFDEF_CON),
    ("real_abils.cha", PFDEF_CHA),
    lambda ch: ch.set_ki(PFDEF_KI),
    ("max_ki", PFDEF_MAXKI),
    lambda ch: ch.set_speaking(PFDEF_SPEAKING),
    ("olc_zone", PFDEF_OLC),
    ("host", ""),
    ("time.maxage", 0),
    ("time.created", 0),
    ("time.birth", 0),
    lambda ch: ch.follower_ids.clear(),
    lambda ch: nn(ch.player_specials).color_choices.clear(),
)


def reset(ch: Character) -> None:
    """ch as LOAD_DEFAULTS has a character before their file is read."""
    for d in LOAD_DEFAULTS:
        if callable(d):
            d(ch)
        else:
            set_path(ch, d[0], d[1])


def after_load(ch: Character) -> None:
    """What a loaded character's file leaves to be worked out: times it doesn't say, an immortal's skills, and the
    conditions immortals and androids don't have."""
    g = ch.world
    if not ch.time.created:
        mud_log("No creation timestamp for user {}, using current time", ch.display_name())
        ch.time.created = g.now()
    if not ch.time.birth:
        mud_log("No birthday for user {}, using standard starting age determination", ch.display_name())
        ch.time.birth = g.now() - birth_age(ch)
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
