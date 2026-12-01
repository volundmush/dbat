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
    ADMLVL_GOD,
    ADMLVL_IMMORT,
    CON_PLAYING,
    DRUNK,
    HUNGER,
    LOG_NRM,
    MAX_AFFECT,
    NUM_CLASSES,
    NUM_COLOR,
    NUM_WEARS,
    PFDEF_AC,
    PFDEF_ACCURACY,
    PFDEF_ALIGNMENT,
    PFDEF_BADPWS,
    PFDEF_BANK,
    PFDEF_BASEKI,
    PFDEF_BASEPL,
    PFDEF_BASEST,
    PFDEF_BOARD,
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
    PFDEF_HAIRC,
    PFDEF_HAIRL,
    PFDEF_HAIRS,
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
    PFDEF_POWERATT,
    PFDEF_PRACTICES,
    PFDEF_RACE,
    PFDEF_RADAR1,
    PFDEF_RADAR2,
    PFDEF_RADAR3,
    PFDEF_SEX,
    PFDEF_SIZE,
    PFDEF_SKIN,
    PFDEF_SPEAKING,
    PFDEF_STR,
    PFDEF_THIRST,
    PFDEF_WEIGHT,
    PFDEF_WIMPLEV,
    PFDEF_WIS,
    PLR_FILE,
    POS_STANDING,
    SKILL_TABLE_SIZE,
    THIRST,
    AdminFlag,
    AffFlag,
    PindexFlag,
    PlayerFlag,
    PrefFlag,
)
from dbat.db.fileop import player_path
from dbat.db.players.index import get_ptable_by_name, save_player_index
from dbat.db.players.script_vars import save_char_vars
from dbat.entities import Character, Object
from dbat.entities.accessors import (
    char_get_conditions,
    char_set_ability_trains,
    char_set_absorbs,
    char_set_accuracy,
    char_set_accuracy_mod,
    char_set_admlevel,
    char_set_alignment,
    char_set_armor,
    char_set_aura,
    char_set_bad_pws,
    char_set_bank_gold,
    char_set_baseki,
    char_set_basepl,
    char_set_basest,
    char_set_blesslvl,
    char_set_boosts,
    char_set_class_level,
    char_set_con_cooldown,
    char_set_con_sdcooldown,
    char_set_conditions,
    char_set_dcount,
    char_set_deathtime,
    char_set_distfea,
    char_set_droom,
    char_set_exp,
    char_set_eye,
    char_set_feature,
    char_set_forgetcount,
    char_set_forgeting,
    char_set_freeze_level,
    char_set_fury,
    char_set_gauntlet,
    char_set_genome,
    char_set_gold,
    char_set_hairc,
    char_set_hairl,
    char_set_hairs,
    char_set_height,
    char_set_hometown,
    char_set_host,
    char_set_idnum,
    char_set_ingestLearned,
    char_set_invis_level,
    char_set_kaioken,
    char_set_lastint,
    char_set_lastpl,
    char_set_lboard,
    char_set_level_adj,
    char_set_lifeperc,
    char_set_limb_condition,
    char_set_load_room,
    char_set_loguser,
    char_set_majinize,
    char_set_majinizer,
    char_set_max_hit,
    char_set_max_ki,
    char_set_max_mana,
    char_set_max_move,
    char_set_moltexp,
    char_set_moltlevel,
    char_set_olc_zone,
    char_set_pc_name,
    char_set_poofin,
    char_set_poofout,
    char_set_position,
    char_set_powerattack,
    char_set_practice_points,
    char_set_preference,
    char_set_race_level,
    char_set_racial_pref,
    char_set_radar1,
    char_set_radar2,
    char_set_radar3,
    char_set_rbank,
    char_set_rdisplay,
    char_set_real_abils_cha,
    char_set_real_abils_con,
    char_set_real_abils_dex,
    char_set_real_abils_intel,
    char_set_real_abils_str,
    char_set_real_abils_wis,
    char_set_relax_count,
    char_set_rewtime,
    char_set_rp,
    char_set_sex,
    char_set_size,
    char_set_skill_slots,
    char_set_skin,
    char_set_starphase,
    char_set_suppression,
    char_set_tail_growth,
    char_set_time_birth,
    char_set_time_created,
    char_set_time_logon,
    char_set_time_maxage,
    char_set_time_played,
    char_set_trainagl,
    char_set_traincon,
    char_set_trainint,
    char_set_trainspd,
    char_set_trainstr,
    char_set_trainwis,
    char_set_transclass,
    char_set_trp,
    char_set_upgrade,
    char_set_voice,
    char_set_weight,
    char_set_wimp_level,
)
from dbat.entities.affect import (
    affect_checked_specific,
    affect_is_loadable,
    affect_remove,
    affect_to_char,
    affect_total,
)
from dbat.entities.character_utils import (
    char_get_level,
    char_get_name,
    char_get_player_flags,
    char_get_pref,
    char_get_racial_pref,
    char_get_skills_base,
    char_get_skills_mod,
    char_get_skills_perf,
    char_get_speaking,
    char_get_suppressed,
    char_get_user,
    char_is_npc,
    char_reset_aff_abils,
    char_set_ki,
    char_set_skills_base,
    char_set_skills_mod,
    char_set_skills_perf,
    char_set_speaking,
    char_set_suppressed,
)
from dbat.entities.flags import has_flag
from dbat.entities.game_world import game_now
from dbat.entities.relocate import equip_char, unequip_char
from dbat.flags import GameFlag
from dbat.io.load_error import load_error
from dbat.io.reader import ascii_flags, c_atol, c_atoll, fields, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import flag_letters
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, ability_by_id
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
    from dbat.entities.accessors import ps_of

    ps = ps_of(r.g, r.ch, "player_flags")
    flags = r.flags(PlayerFlag)
    if ps is not None:
        ps.player_flags = flags


def _read_pref(r: pfile_reader) -> None:
    """A PC's preferences, from the line (an NPC's are lost, logged, as char_get_pref() reads them)."""
    from dbat.entities.accessors import ps_of

    ps = ps_of(r.g, r.ch, "pref")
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
                char_set_skills_mod(r.ch, skill, num2)
            else:
                char_set_skills_base(r.ch, skill, num2)
            char_set_skills_perf(r.ch, skill, num3)
        elif (
            400 <= num < SKILL_TABLE_SIZE
        ):  # (SKILL_FIRST)  # a number a player's skills could hold, but no skill's: dropped
            mud_log("SYSERR: {} has an unknown skill {:d}, dropped", r.ch.name, num)
        if num == 0:
            break


def write_skills(w: pfile_writer, tag: str, mods: bool) -> None:
    if w.ch.admlevel >= ADMLVL_IMMORT:
        return
    w.out.write(f"{tag}:\n")
    for i in Skill:
        value = char_get_skills_mod(w.ch, i) if mods else char_get_skills_base(w.ch, i)
        if value:
            w.out.write(f"{i.id:d} {value:d} {char_get_skills_perf(w.ch, i):d}\n")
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
            af = affected_type(
                type=kind,
                duration=n[1],
                modifier=n[2],
                location=n[3],
                bitvector=bit if bit is not None else AffFlag.DONTUSE,
                specific=affect_checked_specific(n[3], n[5]),
            )
            if bit is not None and kind is not None and affect_is_loadable(af):
                affect_to_char(r.g, r.ch, af)
            else:
                mud_log("SYSERR: {} has an impossible saved affect: {}", char_get_name(r.ch), line)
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
        r.ch.transcost[r.num2] = r.num3


def _write_Tcos(w: pfile_writer, t: str) -> None:
    for i in range(6):
        if w.ch.transcost[i]:
            w.out.write(f"{t}: {i:d} {int(w.ch.transcost[i]):d}\n")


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
    num = [0] * 52
    line = r.list_line()
    if line is not None:
        f = fields(line)
        for i in range(52):
            before = f.count
            num[i] = f.number(num[i])
            if f.count == before:
                break
    for i in range(52):
        if num[i] > 0:
            r.ch.bonuses[i] = num[i]


def _write_Bonu(w: pfile_writer, t: str) -> None:
    w.out.write(f"{t}:\n" + " ".join(f"{w.ch.bonuses[i]:d}" for i in range(52)) + "\n")


def _write_Affs(w: pfile_writer, t: str) -> None:
    w.out.write(f"{t}:\n")
    for saved in w.affects:
        if saved.type:
            w.out.write(
                f"{saved.type.id:d} {saved.duration:d} {saved.modifier:d} {saved.location:d} {saved.bitvector.bit:d} "
                f"{saved.specific:d}\n"
            )
    w.out.write("0 0 0 0 0 0\n")


def _read_Colr(r: pfile_reader) -> None:
    f = fields(r.value)
    r.num = f.number(r.num)
    colour = f.word("", 127)
    if f.count == 2 and 0 <= r.num < NUM_COLOR:
        ps = r.ch.player_specials
        assert ps is not None
        ps.color_choices[r.num] = colour


def _write_Colr(w: pfile_writer, t: str) -> None:
    ps = w.ch.player_specials
    assert ps is not None
    for i in range(NUM_COLOR):
        if ps.color_choices[i]:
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


# In the order they are written
PFILE_TAGS: tuple[pfile_tag, ...] = (
    pfile_tag(
        "Name", lambda r: char_set_pc_name(r.ch, r.value), lambda w, t: w.text_unless_empty(t, char_get_name(w.ch))
    ),
    pfile_tag("User", lambda r: char_set_loguser(r.ch, r.value), lambda w, t: w.text(t, char_get_user(w.ch))),
    pfile_tag("Voic", lambda r: char_set_voice(r.ch, r.value), lambda w, t: w.text_unless_empty(t, w.ch.voice)),
    pfile_tag("RPfe", lambda r: char_set_feature(r.ch, r.value), lambda w, t: w.text_unless_empty(t, w.ch.feature)),
    pfile_tag(
        "Trns",
        lambda r: char_set_ability_trains(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.ability_trains, 0),
    ),
    pfile_tag("Desc", _read_Desc, _write_Desc),
    pfile_tag(
        "PfIn",
        lambda r: char_set_poofin(r.g, r.ch, r.value),
        lambda w, t: w.text_unless_empty(t, w.ch.poofin),
    ),
    pfile_tag(
        "PfOt",
        lambda r: char_set_poofout(r.g, r.ch, r.value),
        lambda w, t: w.text_unless_empty(t, w.ch.poofout),
    ),
    pfile_tag("Sex ", lambda r: char_set_sex(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.sex, PFDEF_SEX)),
    pfile_tag("Size", lambda r: char_set_size(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.size, PFDEF_SIZE)),
    pfile_tag("Clas", lambda r: _read_sensei(r), lambda w, t: w.unless(t, w.ch.sensei.id, PFDEF_CLASS)),
    pfile_tag("Race", lambda r: _read_race(r), lambda w, t: w.unless(t, w.ch.race.id, PFDEF_RACE)),
    pfile_tag(
        "Raci",
        lambda r: char_set_racial_pref(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_racial_pref(w.ch), PFDEF_BANK),
    ),
    pfile_tag(
        "AdmL",
        lambda r: char_set_admlevel(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.admlevel, PFDEF_LEVEL),
    ),
    pfile_tag(
        "Levl",
        lambda r: char_set_class_level(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.level, PFDEF_LEVEL),
    ),
    pfile_tag(
        "HitD",
        lambda r: char_set_race_level(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.race_level, PFDEF_LEVEL),
    ),
    pfile_tag(
        "LvlA",
        lambda r: char_set_level_adj(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.level_adj, PFDEF_LEVEL),
    ),
    pfile_tag(
        "Home",
        lambda r: char_set_hometown(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, w.ch.hometown, PFDEF_HOMETOWN),
    ),
    pfile_tag("Id  ", lambda r: char_set_idnum(r.ch, c_atol(r.value)), lambda w, t: w.number(t, w.ch.idnum)),
    pfile_tag("Brth", lambda r: char_set_time_birth(r.ch, r.as_llong()), lambda w, t: w.number(t, w.ch.time.birth)),
    pfile_tag(
        "Crtd",
        lambda r: char_set_time_created(r.ch, r.as_llong()),
        lambda w, t: w.number(t, w.ch.time.created),
    ),
    pfile_tag("MxAg", lambda r: char_set_time_maxage(r.ch, r.as_llong()), lambda w, t: w.number(t, w.ch.time.maxage)),
    pfile_tag("Plyd", lambda r: char_set_time_played(r.ch, r.as_llong()), lambda w, t: w.number(t, w.ch.time.played)),
    pfile_tag("Last", lambda r: char_set_time_logon(r.ch, r.as_llong()), lambda w, t: w.number(t, w.ch.time.logon)),
    pfile_tag(
        "Host",
        lambda r: char_set_host(r.g, r.ch, r.value),
        lambda w, t: w.text_unless_empty(t, w.ch.host),
    ),
    pfile_tag(
        "Hite",
        lambda r: char_set_height(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.height, PFDEF_HEIGHT),
    ),
    pfile_tag(
        "Wate",
        lambda r: char_set_weight(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.weight, PFDEF_HEIGHT),
    ),
    pfile_tag(
        "Alin",
        lambda r: char_set_alignment(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.alignment, PFDEF_ALIGNMENT),
    ),
    pfile_tag("Aura", lambda r: char_set_aura(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.aura, PFDEF_SKIN)),
    pfile_tag(
        "Act ",
        lambda r: _read_player_flags(r),
        lambda w, t: w.flags(t, char_get_player_flags(w.g, w.ch)),
    ),
    pfile_tag(
        "Aff ",
        lambda r: _read_affects(r),
        lambda w, t: w.flags(t, w.ch.affected_by),
    ),
    pfile_tag("Pref", lambda r: _read_pref(r), lambda w, t: w.flags(t, char_get_pref(w.g, w.ch))),
    pfile_tag("AdmF", lambda r: _read_admin_flags(r), lambda w, t: w.flags(t, w.ch.admflags)),
    pfile_tag(
        "Wimp",
        lambda r: char_set_wimp_level(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.wimp_level, PFDEF_WIMPLEV),
    ),
    pfile_tag(
        "PwrA",
        lambda r: char_set_powerattack(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.powerattack, PFDEF_POWERATT),
    ),
    pfile_tag(
        "Frez",
        lambda r: char_set_freeze_level(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.freeze_level, PFDEF_FREEZELEV),
    ),
    pfile_tag(
        "Invs",
        lambda r: char_set_invis_level(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.invis_level, PFDEF_INVISLEV),
    ),
    pfile_tag(
        "Room",
        lambda r: char_set_load_room(r.g, r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, w.ch.load_room, PFDEF_LOADROOM),
    ),
    pfile_tag(
        "Badp",
        lambda r: char_set_bad_pws(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.bad_pws, PFDEF_BADPWS),
    ),
    pfile_tag("Tcos", _read_Tcos, _write_Tcos),
    pfile_tag("SkCl", _read_SkCl, _write_SkCl),
    pfile_tag(
        "Hung",
        lambda r: char_set_conditions(r.g, r.ch, HUNGER, r.as_int()),
        lambda w, t: (
            w.unless(t, char_get_conditions(w.g, w.ch, HUNGER), PFDEF_HUNGER) if w.ch.admlevel < ADMLVL_IMMORT else None
        ),
    ),
    pfile_tag(
        "Thir",
        lambda r: char_set_conditions(r.g, r.ch, THIRST, r.as_int()),
        lambda w, t: (
            w.unless(t, char_get_conditions(w.g, w.ch, THIRST), PFDEF_THIRST) if w.ch.admlevel < ADMLVL_IMMORT else None
        ),
    ),
    pfile_tag(
        "Drnk",
        lambda r: char_set_conditions(r.g, r.ch, DRUNK, r.as_int()),
        lambda w, t: (
            w.unless(t, char_get_conditions(w.g, w.ch, DRUNK), PFDEF_DRUNK) if w.ch.admlevel < ADMLVL_IMMORT else None
        ),
    ),
    pfile_tag(
        "Str ",
        lambda r: char_set_real_abils_str(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.aff_abils.str, PFDEF_STR),
    ),
    pfile_tag(
        "Int ",
        lambda r: char_set_real_abils_intel(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.aff_abils.intel, PFDEF_INT),
    ),
    pfile_tag(
        "Wis ",
        lambda r: char_set_real_abils_wis(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.aff_abils.wis, PFDEF_WIS),
    ),
    pfile_tag(
        "Dex ",
        lambda r: char_set_real_abils_dex(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.aff_abils.dex, PFDEF_DEX),
    ),
    pfile_tag(
        "Con ",
        lambda r: char_set_real_abils_con(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.aff_abils.con, PFDEF_CON),
    ),
    pfile_tag(
        "Cha ",
        lambda r: char_set_real_abils_cha(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.aff_abils.cha, PFDEF_CHA),
    ),
    pfile_tag(
        "Cool",
        lambda r: char_set_con_cooldown(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.con_cooldown, PFDEF_BANK),
    ),
    pfile_tag(
        "Scoo",
        lambda r: char_set_con_sdcooldown(r.ch, r.as_int()),
        lambda w, t: w.number(t, w.ch.con_sdcooldown) if w.ch.con_cooldown != PFDEF_BANK else None,
    ),
    pfile_tag("Ac  ", lambda r: char_set_armor(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.armor, PFDEF_AC)),
    pfile_tag(
        "Abso",
        lambda r: char_set_absorbs(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.absorbs, PFDEF_GOLD),
    ),
    pfile_tag(
        "INGl",
        lambda r: char_set_ingestLearned(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.ingestLearned, PFDEF_GOLD),
    ),
    pfile_tag(
        "Upgr",
        lambda r: char_set_upgrade(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.upgrade, PFDEF_GOLD),
    ),
    pfile_tag(
        "Forg",
        lambda r: char_set_forgeting(r.ch, Skill.by_id(r.as_int())),
        lambda w, t: w.unless(t, _id_of(w.ch.forgeting), PFDEF_BANK),
    ),
    pfile_tag(
        "Forc",
        lambda r: char_set_forgetcount(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.forgetcount, PFDEF_BANK),
    ),
    pfile_tag(
        "Kaio",
        lambda r: char_set_kaioken(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.kaioken, PFDEF_GOLD),
    ),
    pfile_tag("Gold", lambda r: char_set_gold(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.gold, PFDEF_GOLD)),
    pfile_tag(
        "Bank",
        lambda r: char_set_bank_gold(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.bank_gold, PFDEF_BANK),
    ),
    pfile_tag("Exp ", lambda r: char_set_exp(r.ch, r.as_llong()), lambda w, t: w.unless(t, w.ch.exp, PFDEF_EXP)),
    pfile_tag(
        "Tcla",
        lambda r: char_set_transclass(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.transclass, PFDEF_EXP),
    ),
    pfile_tag(
        "Mexp",
        lambda r: char_set_moltexp(r.ch, r.number64()),
        lambda w, t: w.unless(t, w.ch.moltexp, PFDEF_EXP),
    ),
    pfile_tag(
        "Majm",
        lambda r: char_set_majinizer(r.ch, r.number64()),
        lambda w, t: w.unless(t, w.ch.majinizer, PFDEF_EXP),
    ),
    pfile_tag(
        "Mlvl",
        lambda r: char_set_moltlevel(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.moltlevel, PFDEF_EXP),
    ),
    pfile_tag(
        "Fisd",
        lambda r: char_set_accuracy_mod(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.accuracy_mod, PFDEF_ACCURACY),
    ),
    pfile_tag(
        "Pole",
        lambda r: char_set_accuracy(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.accuracy, PFDEF_ACCURACY),
    ),
    pfile_tag(
        "Prff",
        lambda r: char_set_preference(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.preference, PFDEF_EYE),
    ),
    pfile_tag(
        "Spek",
        lambda r: char_set_speaking(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_speaking(w.ch), PFDEF_SPEAKING),
    ),
    pfile_tag(
        "Olc ",
        lambda r: char_set_olc_zone(r.g, r.ch, vnum_or_none(zone_vnum, r.as_int())),
        lambda w, t: w.unless(t, raw_or_none(w.ch.olc_zone), raw_or_none(PFDEF_OLC)),
    ),
    pfile_tag(
        "Gaun",
        lambda r: char_set_gauntlet(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.gauntlet, PFDEF_GAUNTLET),
    ),
    pfile_tag(
        "Geno",
        lambda r: char_set_genome(r.ch, 0, r.as_int()),
        lambda w, t: w.unless(t, w.ch.genome[(0)], PFDEF_EYE),
    ),
    pfile_tag(
        "Gen1",
        lambda r: char_set_genome(r.ch, 1, r.as_int()),
        lambda w, t: w.unless(t, w.ch.genome[(1)], PFDEF_EYE),
    ),
    pfile_tag(
        "Posi",
        lambda r: char_set_position(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.position, POS_STANDING),
    ),
    pfile_tag(
        "LFPC",
        lambda r: char_set_lifeperc(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.lifeperc, PFDEF_WEIGHT),
    ),
    pfile_tag(
        "Bpl ", lambda r: char_set_basepl(r.ch, r.number64()), lambda w, t: w.unless(t, w.ch.basepl, PFDEF_BASEPL)
    ),
    pfile_tag(
        "Bki ", lambda r: char_set_baseki(r.ch, r.number64()), lambda w, t: w.unless(t, w.ch.baseki, PFDEF_BASEKI)
    ),
    pfile_tag(
        "Bst ", lambda r: char_set_basest(r.ch, r.number64()), lambda w, t: w.unless(t, w.ch.basest, PFDEF_BASEST)
    ),
    pfile_tag(
        "Droo",
        lambda r: char_set_droom(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, w.ch.droom, PFDEF_DROOM),
    ),
    pfile_tag("Hrl ", lambda r: char_set_hairl(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.hairl, PFDEF_HAIRL)),
    pfile_tag("Hrs ", lambda r: char_set_hairs(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.hairs, PFDEF_HAIRS)),
    pfile_tag("Hrc ", lambda r: char_set_hairc(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.hairc, PFDEF_HAIRC)),
    pfile_tag("Skn ", lambda r: char_set_skin(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.skin, PFDEF_SKIN)),
    pfile_tag("Eye ", lambda r: char_set_eye(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.eye, PFDEF_EYE)),
    pfile_tag(
        "Phas",
        lambda r: char_set_distfea(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.distfea, PFDEF_DISTFEA),
    ),
    pfile_tag("Fury", lambda r: char_set_fury(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.fury, PFDEF_HAIRL)),
    pfile_tag(
        "Rad1",
        lambda r: char_set_radar1(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, w.ch.radar1, PFDEF_RADAR1),
    ),
    pfile_tag(
        "Rad2",
        lambda r: char_set_radar2(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, w.ch.radar2, PFDEF_RADAR2),
    ),
    pfile_tag(
        "Rad3",
        lambda r: char_set_radar3(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, w.ch.radar3, PFDEF_RADAR3),
    ),
    pfile_tag(
        "Lpla",
        lambda r: char_set_lastpl(r.ch, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.lastpl, PFDEF_LPLAY),
    ),
    pfile_tag(
        "Lint",
        lambda r: char_set_lastint(r.ch, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.lastint, PFDEF_LPLAY),
    ),
    pfile_tag(
        "Deat",
        lambda r: char_set_deathtime(r.ch, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.deathtime, PFDEF_LPLAY),
    ),
    pfile_tag(
        "Rtim",
        lambda r: char_set_rewtime(r.ch, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.rewtime, PFDEF_LPLAY),
    ),
    pfile_tag(
        "Boos",
        lambda r: char_set_boosts(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.boosts, PFDEF_DISTFEA),
    ),
    pfile_tag(
        "Maji",
        lambda r: char_set_majinize(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.majinize, PFDEF_LPLAY),
    ),
    pfile_tag(
        "Blss",
        lambda r: char_set_blesslvl(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.blesslvl, PFDEF_HEIGHT),
    ),
    pfile_tag(
        "Boam",
        lambda r: char_set_lboard(r.ch, 0, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.lboard[(0)], PFDEF_BOARD),
    ),
    pfile_tag(
        "Boai",
        lambda r: char_set_lboard(r.ch, 1, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.lboard[(1)], PFDEF_BOARD),
    ),
    pfile_tag(
        "Boac",
        lambda r: char_set_lboard(r.ch, 2, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.lboard[(2)], PFDEF_BOARD),
    ),
    pfile_tag(
        "Boad",
        lambda r: char_set_lboard(r.ch, 3, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.lboard[(3)], PFDEF_BOARD),
    ),
    pfile_tag(
        "Boab",
        lambda r: char_set_lboard(r.ch, 4, r.as_llong()),
        lambda w, t: w.unless(t, w.ch.lboard[(4)], PFDEF_BOARD),
    ),
    pfile_tag(
        "Lira",
        lambda r: char_set_limb_condition(r.ch, 0, r.as_int()),
        lambda w, t: w.unless(t, w.ch.limb_condition[(0)], PFDEF_BOARD),
    ),
    pfile_tag(
        "Lila",
        lambda r: char_set_limb_condition(r.ch, 1, r.as_int()),
        lambda w, t: w.unless(t, w.ch.limb_condition[(1)], PFDEF_BOARD),
    ),
    pfile_tag(
        "Lirl",
        lambda r: char_set_limb_condition(r.ch, 2, r.as_int()),
        lambda w, t: w.unless(t, w.ch.limb_condition[(2)], PFDEF_BOARD),
    ),
    pfile_tag(
        "Lill",
        lambda r: char_set_limb_condition(r.ch, 3, r.as_int()),
        lambda w, t: w.unless(t, w.ch.limb_condition[(3)], PFDEF_BOARD),
    ),
    pfile_tag("RPP ", lambda r: char_set_rp(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.rp, PFDEF_SKIN)),
    pfile_tag("RBan", lambda r: char_set_rbank(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.rbank, PFDEF_SKIN)),
    pfile_tag(
        "Supp",
        lambda r: char_set_suppression(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.suppression, PFDEF_SKIN),
    ),
    pfile_tag(
        "Sups",
        lambda r: char_set_suppressed(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_suppressed(w.ch), PFDEF_SKIN),
    ),
    pfile_tag("Trp ", lambda r: char_set_trp(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.trp, PFDEF_SKIN)),
    pfile_tag("Deac", lambda r: char_set_dcount(r.ch, r.as_int()), lambda w, t: w.unless(t, w.ch.dcount, PFDEF_EYE)),
    pfile_tag(
        "Trag",
        lambda r: char_set_trainagl(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.trainagl, PFDEF_EYE),
    ),
    pfile_tag(
        "Trco",
        lambda r: char_set_traincon(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.traincon, PFDEF_EYE),
    ),
    pfile_tag(
        "Trin",
        lambda r: char_set_trainint(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.trainint, PFDEF_EYE),
    ),
    pfile_tag(
        "Trsp",
        lambda r: char_set_trainspd(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.trainspd, PFDEF_EYE),
    ),
    pfile_tag(
        "Trst",
        lambda r: char_set_trainstr(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.trainstr, PFDEF_EYE),
    ),
    pfile_tag(
        "Trwi",
        lambda r: char_set_trainwis(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.trainwis, PFDEF_EYE),
    ),
    pfile_tag(
        "Phse",
        lambda r: char_set_starphase(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.starphase, PFDEF_EYE),
    ),
    pfile_tag("Mimi", lambda r: _read_mimic(r), lambda w, t: _write_mimic(w, t)),
    pfile_tag(
        "Slot",
        lambda r: char_set_skill_slots(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.skill_slots, PFDEF_EYE),
    ),
    pfile_tag(
        "Tgro",
        lambda r: char_set_tail_growth(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.tail_growth, PFDEF_EYE),
    ),
    pfile_tag("rDis", lambda r: char_set_rdisplay(r.ch, r.value), lambda w, t: w.text_unless_empty(t, w.ch.rdisplay)),
    pfile_tag(
        "Rela",
        lambda r: char_set_relax_count(r.ch, r.as_int()),
        lambda w, t: w.unless(t, w.ch.relax_count, PFDEF_EYE),
    ),
    pfile_tag("Skil", lambda r: read_skills(r, False), lambda w, t: write_skills(w, t, False)),
    pfile_tag("Bonu", _read_Bonu, _write_Bonu),
    pfile_tag("SklB", lambda r: read_skills(r, True), lambda w, t: write_skills(w, t, True)),
    pfile_tag("Affs", lambda r: read_affects(r), _write_Affs),
    pfile_tag("Colr", _read_Colr, _write_Colr),
    pfile_tag("Lern", lambda r: char_set_practice_points(r.g, r.ch, r.as_int()), None),
    pfile_tag("Hit ", lambda r: char_set_max_hit(r.ch, r.current_and_max()), None),
    pfile_tag("Mana", lambda r: char_set_max_mana(r.ch, r.current_and_max()), None),
    pfile_tag("Move", lambda r: char_set_max_move(r.ch, r.current_and_max()), None),
    pfile_tag("Ki  ", lambda r: char_set_max_ki(r.ch, r.current_and_max()), None),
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
        mudlog(g, LOG_NRM, ADMLVL_GOD, True, "SYSERR: Couldn't open player file {}", fname)
        return -1

    # character initializations, necessary to keep some things straight
    ch.affected.clear()
    for i in Skill:
        char_set_skills_base(ch, i, 0)
        char_set_skills_mod(ch, i, 0)
        char_set_skills_perf(ch, i, 0)
    ch.sex = PFDEF_SEX
    ch.size = PFDEF_SIZE
    ch.sensei = Sensei.ROSHI
    ch.loguser = "NOUSER"
    ch.race = nn(Race.by_id(PFDEF_RACE))
    ch.admlevel = PFDEF_LEVEL
    ch.level = PFDEF_LEVEL
    ch.race_level = PFDEF_LEVEL
    ch.rbank = PFDEF_SKIN
    ch.rp = PFDEF_SKIN
    ch.trp = PFDEF_SKIN
    ch.suppression = PFDEF_SKIN
    char_set_suppressed(ch, PFDEF_SKIN)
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
    ch.position = POS_STANDING
    ch.majinizer = PFDEF_BASEPL
    ch.gauntlet = PFDEF_GAUNTLET
    ch.baseki = PFDEF_BASEKI
    ch.energy = 1.0
    ch.basest = PFDEF_BASEST
    ch.stamina = 1.0
    ch.hairl = PFDEF_HAIRL
    ch.hairc = PFDEF_HAIRC
    ch.skin = PFDEF_SKIN
    ch.eye = PFDEF_EYE
    ch.hairs = PFDEF_HAIRS
    ch.distfea = PFDEF_DISTFEA
    ch.radar1 = PFDEF_RADAR1
    ch.lastpl = PFDEF_LPLAY
    ch.boosts = PFDEF_DISTFEA
    ch.majinize = PFDEF_DISTFEA
    ch.lastint = PFDEF_LPLAY
    ch.deathtime = PFDEF_LPLAY
    ch.starphase = PFDEF_EYE
    ch.mimic = None
    ch.skill_slots = 0
    ch.tail_growth = 0
    ch.trainstr = PFDEF_EYE
    ch.trainspd = PFDEF_EYE
    ch.trainwis = PFDEF_EYE
    ch.trainagl = PFDEF_EYE
    ch.traincon = PFDEF_EYE
    ch.trainint = PFDEF_EYE
    ch.rewtime = PFDEF_LPLAY
    ch.dcount = PFDEF_EYE
    ch.genome[(0)] = PFDEF_EYE
    ch.preference = PFDEF_EYE
    ch.genome[(1)] = PFDEF_EYE
    ch.aura = PFDEF_SKIN
    for i in range(52):
        ch.bonuses[i] = PFDEF_BOARD
    ch.combatexpertise = 0
    ch.powerattack = 0
    for i in range(4):
        ch.limb_condition[i] = 0
    for i in range(5):
        ch.lboard[i] = PFDEF_BOARD
    ch.radar2 = PFDEF_RADAR2
    ch.radar3 = PFDEF_RADAR3
    ch.droom = PFDEF_DROOM
    ch.alignment = PFDEF_ALIGNMENT
    ch.affected_by = AffFlag(0)  # PFDEF_AFFFLAGS is 0
    for flags in (char_get_player_flags(g, ch), char_get_pref(g, ch), ch.admflags):
        for w in range(4):
            flags = flags.with_word(w, 0)
    ch.load_room = PFDEF_LOADROOM
    ch.invis_level = PFDEF_INVISLEV
    ch.freeze_level = PFDEF_FREEZELEV
    ch.wimp_level = PFDEF_WIMPLEV
    ch.powerattack = PFDEF_POWERATT
    char_set_conditions(g, ch, HUNGER, PFDEF_HUNGER)
    char_set_conditions(g, ch, THIRST, PFDEF_THIRST)
    char_set_conditions(g, ch, DRUNK, PFDEF_DRUNK)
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
    char_set_racial_pref(g, ch, PFDEF_BANK)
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
    char_set_ki(ch, PFDEF_KI)
    ch.max_ki = PFDEF_MAXKI
    char_set_speaking(ch, PFDEF_SPEAKING)
    ch.olc_zone = PFDEF_OLC
    ch.host = ""
    ch.time.maxage = 0
    ch.time.created = 0
    ch.time.birth = 0
    ch.followers.clear()
    ps = ch.player_specials
    assert ps is not None
    for i in range(NUM_COLOR):
        ps.color_choices[i] = ""

    try:
        read_pfile_tags(g, ch, reader)
    except load_error as e:
        mudlog(g, LOG_NRM, ADMLVL_GOD, True, "SYSERR: {}", e.text())
        return -1

    if not ch.time.created:
        mud_log("No creation timestamp for user {}, using current time", char_get_name(ch))
        ch.time.created = game_now(g)
    if not ch.time.birth:
        mud_log("No birthday for user {}, using standard starting age determination", char_get_name(ch))
        ch.time.birth = game_now(g) - birth_age(g, ch)
    if not ch.time.maxage:
        mud_log("No max age for user {}, using standard max age determination", char_get_name(ch))
        ch.time.maxage = ch.time.birth + max_age(ch)

    affect_total(g, ch)

    if ch.admlevel >= ADMLVL_IMMORT:  # initialization for imms
        for i in Skill:  # (the C++ also gave them 100 in the numbers no skill had)
            char_set_skills_base(ch, i, 100)
        for c in (HUNGER, THIRST, DRUNK):
            char_set_conditions(g, ch, c, -1)
    if ch.race is Race.ANDROID:
        for c in (HUNGER, THIRST, DRUNK):
            char_set_conditions(g, ch, c, -1)
    return id_


def save_char(g: GameWorld, ch: Character) -> None:
    """Writes the vital data of a player to the player file, and updates their entry in the player index."""
    if char_is_npc(ch) or ch.pfilepos < 0:
        return
    # If ch->desc is not null, then we need to update some session data before saving.
    d = ch.desc
    if d is not None:
        if d.host:
            host = ch.host
            if not host or host == d.host:  # quirk: sets what is there
                ch.host = d.host
        # We only update the time.played and time.logon if the character is playing.
        if d.connected == CON_PLAYING:
            ch.time.played = ch.time.played + (game_now(g) - ch.time.logon)
            ch.time.logon = game_now(g)

    fname = player_path(PLR_FILE, char_get_name(ch))
    if fname is None:
        return

    if ch.trp < ch.rp:
        ch.trp = ch.rp
    if d is not None and d.acct.user:
        from dbat.net.accounts import save_account

        save_account(d)

    # remove affects from eq and spells (from char_to_store)
    char_eq: list[Object | None] = []
    for i in range(NUM_WEARS):
        char_eq.append(unequip_char(g, ch, i) if ch.equipment[i] is not None else None)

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
        affect_remove(g, ch, ch.affected[0])
    char_reset_aff_abils(ch)

    out = text_writer(fname, True)
    write_pfile_tags(g, ch, out, tmp_aff)
    out.commit()

    # add spell and eq affections back in now
    for af in tmp_aff:
        if af.type:
            affect_to_char(g, ch, af)
    for i in range(NUM_WEARS):
        obj = char_eq[i]
        if obj is not None:
            equip_char(g, ch, obj, i)

    id_ = get_ptable_by_name(g, char_get_name(ch))
    if id_ < 0:
        return
    p = g.player_table[id_]
    save_index = False
    if p.level != char_get_level(ch):
        save_index = True
        p.level = char_get_level(ch)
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
