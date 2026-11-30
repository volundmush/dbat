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
    char_get_ability_trains,
    char_get_absorbs,
    char_get_accuracy,
    char_get_accuracy_mod,
    char_get_admflags,
    char_get_admlevel,
    char_get_aff_abils_cha,
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_affected_by,
    char_get_alignment,
    char_get_armor,
    char_get_aura,
    char_get_bad_pws,
    char_get_bank_gold,
    char_get_blesslvl,
    char_get_bonuses,
    char_get_boosts,
    char_get_class_level,
    char_get_con_cooldown,
    char_get_con_sdcooldown,
    char_get_conditions,
    char_get_dcount,
    char_get_ddesc,
    char_get_deathtime,
    char_get_distfea,
    char_get_droom,
    char_get_exp,
    char_get_eye,
    char_get_feature,
    char_get_forgetcount,
    char_get_forgeting,
    char_get_freeze_level,
    char_get_fury,
    char_get_gauntlet,
    char_get_genome,
    char_get_gold,
    char_get_hairc,
    char_get_hairl,
    char_get_hairs,
    char_get_height,
    char_get_hometown,
    char_get_host,
    char_get_idnum,
    char_get_ingestLearned,
    char_get_invis_level,
    char_get_kaioken,
    char_get_lastint,
    char_get_lastpl,
    char_get_lboard,
    char_get_level_adj,
    char_get_lifeperc,
    char_get_limb_condition,
    char_get_load_room,
    char_get_majinize,
    char_get_majinizer,
    char_get_mimic,
    char_get_moltexp,
    char_get_moltlevel,
    char_get_olc_zone,
    char_get_poofin,
    char_get_poofout,
    char_get_position,
    char_get_powerattack,
    char_get_practice_points,
    char_get_preference,
    char_get_race_level,
    char_get_radar1,
    char_get_radar2,
    char_get_radar3,
    char_get_rbank,
    char_get_rdisplay,
    char_get_relax_count,
    char_get_rewtime,
    char_get_rp,
    char_get_sex,
    char_get_size,
    char_get_skill_slots,
    char_get_skin,
    char_get_starphase,
    char_get_suppression,
    char_get_tail_growth,
    char_get_time_birth,
    char_get_time_created,
    char_get_time_logon,
    char_get_time_maxage,
    char_get_time_played,
    char_get_trainagl,
    char_get_traincon,
    char_get_trainint,
    char_get_trainspd,
    char_get_trainstr,
    char_get_trainwis,
    char_get_transclass,
    char_get_transcost,
    char_get_trp,
    char_get_upgrade,
    char_get_voice,
    char_get_weight,
    char_get_wimp_level,
    char_set_ability_trains,
    char_set_absorbs,
    char_set_accuracy,
    char_set_accuracy_mod,
    char_set_admlevel,
    char_set_alignment,
    char_set_armor,
    char_set_aura,
    char_set_backstabcool,
    char_set_bad_pws,
    char_set_bank_gold,
    char_set_baseki,
    char_set_basepl,
    char_set_basest,
    char_set_blesslvl,
    char_set_bonuses,
    char_set_boosts,
    char_set_class_level,
    char_set_combatexpertise,
    char_set_con_cooldown,
    char_set_con_sdcooldown,
    char_set_conditions,
    char_set_dcount,
    char_set_ddesc,
    char_set_deathtime,
    char_set_distfea,
    char_set_droom,
    char_set_energy,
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
    char_set_health,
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
    char_set_life,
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
    char_set_mimic,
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
    char_set_stamina,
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
    char_set_transcost,
    char_set_trp,
    char_set_upgrade,
    char_set_voice,
    char_set_weight,
    char_set_wimp_level,
    getBaseKI,
    getBasePL,
    getBaseST,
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
    char_set_mimic(r.ch, race)


def _write_mimic(w: pfile_writer, tag: str) -> None:
    """Written only while mimicking, so a Mimi line always names a race (0 is Human)."""
    race = char_get_mimic(w.ch)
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
    if char_get_admlevel(w.ch) >= ADMLVL_IMMORT:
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
    char_set_ddesc(r.ch, r.reader.tilde_string("its description"))


def _write_Desc(w: pfile_writer, t: str) -> None:
    if char_get_ddesc(w.ch):
        w.out.write(f"Desc:\n{kill_ems(char_get_ddesc(w.ch))}~\n")


def _read_Tcos(r: pfile_reader) -> None:
    f = fields(r.value)
    r.num2 = f.number(r.num2)
    if f.count == 1:
        r.num3 = f.number(r.num3)
    if f.count == 2 and 0 <= r.num2 < 6:
        char_set_transcost(r.ch, r.num2, r.num3)


def _write_Tcos(w: pfile_writer, t: str) -> None:
    for i in range(6):
        if char_get_transcost(w.ch, i):
            w.out.write(f"{t}: {i:d} {int(char_get_transcost(w.ch, i)):d}\n")


def _read_SkCl(r: pfile_reader) -> None:
    f = fields(r.value)
    r.num2 = f.number(r.num2)
    if f.count == 1:
        r.num3 = f.number(r.num3)
    char_set_practice_points(r.g, r.ch, r.num3)


def _write_SkCl(w: pfile_writer, t: str) -> None:
    for i in range(NUM_CLASSES):
        if char_get_practice_points(w.g, w.ch) != PFDEF_PRACTICES:
            w.out.write(f"{t}: {i:d} {char_get_practice_points(w.g, w.ch):d}\n")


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
            char_set_bonuses(r.ch, i, num[i])


def _write_Bonu(w: pfile_writer, t: str) -> None:
    w.out.write(f"{t}:\n" + " ".join(f"{char_get_bonuses(w.ch, i):d}" for i in range(52)) + "\n")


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
    pfile_tag(
        "Voic", lambda r: char_set_voice(r.ch, r.value), lambda w, t: w.text_unless_empty(t, char_get_voice(w.ch))
    ),
    pfile_tag(
        "RPfe", lambda r: char_set_feature(r.ch, r.value), lambda w, t: w.text_unless_empty(t, char_get_feature(w.ch))
    ),
    pfile_tag(
        "Trns",
        lambda r: char_set_ability_trains(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_ability_trains(w.g, w.ch), 0),
    ),
    pfile_tag("Desc", _read_Desc, _write_Desc),
    pfile_tag(
        "PfIn",
        lambda r: char_set_poofin(r.g, r.ch, r.value),
        lambda w, t: w.text_unless_empty(t, char_get_poofin(w.g, w.ch)),
    ),
    pfile_tag(
        "PfOt",
        lambda r: char_set_poofout(r.g, r.ch, r.value),
        lambda w, t: w.text_unless_empty(t, char_get_poofout(w.g, w.ch)),
    ),
    pfile_tag(
        "Sex ", lambda r: char_set_sex(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_sex(w.ch), PFDEF_SEX)
    ),
    pfile_tag(
        "Size", lambda r: char_set_size(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_size(w.ch), PFDEF_SIZE)
    ),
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
        lambda w, t: w.unless(t, char_get_admlevel(w.ch), PFDEF_LEVEL),
    ),
    pfile_tag(
        "Levl",
        lambda r: char_set_class_level(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_class_level(w.ch), PFDEF_LEVEL),
    ),
    pfile_tag(
        "HitD",
        lambda r: char_set_race_level(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_race_level(w.ch), PFDEF_LEVEL),
    ),
    pfile_tag(
        "LvlA",
        lambda r: char_set_level_adj(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_level_adj(w.ch), PFDEF_LEVEL),
    ),
    pfile_tag(
        "Home",
        lambda r: char_set_hometown(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, char_get_hometown(w.ch), PFDEF_HOMETOWN),
    ),
    pfile_tag("Id  ", lambda r: char_set_idnum(r.ch, c_atol(r.value)), lambda w, t: w.number(t, char_get_idnum(w.ch))),
    pfile_tag(
        "Brth", lambda r: char_set_time_birth(r.ch, r.as_llong()), lambda w, t: w.number(t, char_get_time_birth(w.ch))
    ),
    pfile_tag(
        "Crtd",
        lambda r: char_set_time_created(r.ch, r.as_llong()),
        lambda w, t: w.number(t, char_get_time_created(w.ch)),
    ),
    pfile_tag(
        "MxAg", lambda r: char_set_time_maxage(r.ch, r.as_llong()), lambda w, t: w.number(t, char_get_time_maxage(w.ch))
    ),
    pfile_tag(
        "Plyd", lambda r: char_set_time_played(r.ch, r.as_llong()), lambda w, t: w.number(t, char_get_time_played(w.ch))
    ),
    pfile_tag(
        "Last", lambda r: char_set_time_logon(r.ch, r.as_llong()), lambda w, t: w.number(t, char_get_time_logon(w.ch))
    ),
    pfile_tag(
        "Host",
        lambda r: char_set_host(r.g, r.ch, r.value),
        lambda w, t: w.text_unless_empty(t, char_get_host(w.g, w.ch)),
    ),
    pfile_tag(
        "Hite",
        lambda r: char_set_height(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_height(w.ch), PFDEF_HEIGHT),
    ),
    pfile_tag(
        "Wate",
        lambda r: char_set_weight(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_weight(w.ch), PFDEF_HEIGHT),
    ),
    pfile_tag(
        "Alin",
        lambda r: char_set_alignment(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_alignment(w.ch), PFDEF_ALIGNMENT),
    ),
    pfile_tag(
        "Aura", lambda r: char_set_aura(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_aura(w.ch), PFDEF_SKIN)
    ),
    pfile_tag(
        "Act ",
        lambda r: _read_player_flags(r),
        lambda w, t: w.flags(t, char_get_player_flags(w.g, w.ch)),
    ),
    pfile_tag(
        "Aff ",
        lambda r: _read_affects(r),
        lambda w, t: w.flags(t, char_get_affected_by(w.ch)),
    ),
    pfile_tag("Pref", lambda r: _read_pref(r), lambda w, t: w.flags(t, char_get_pref(w.g, w.ch))),
    pfile_tag("AdmF", lambda r: _read_admin_flags(r), lambda w, t: w.flags(t, char_get_admflags(w.ch))),
    pfile_tag(
        "Wimp",
        lambda r: char_set_wimp_level(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_wimp_level(w.g, w.ch), PFDEF_WIMPLEV),
    ),
    pfile_tag(
        "PwrA",
        lambda r: char_set_powerattack(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_powerattack(w.ch), PFDEF_POWERATT),
    ),
    pfile_tag(
        "Frez",
        lambda r: char_set_freeze_level(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_freeze_level(w.g, w.ch), PFDEF_FREEZELEV),
    ),
    pfile_tag(
        "Invs",
        lambda r: char_set_invis_level(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_invis_level(w.g, w.ch), PFDEF_INVISLEV),
    ),
    pfile_tag(
        "Room",
        lambda r: char_set_load_room(r.g, r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, char_get_load_room(w.g, w.ch), PFDEF_LOADROOM),
    ),
    pfile_tag(
        "Badp",
        lambda r: char_set_bad_pws(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_bad_pws(w.g, w.ch), PFDEF_BADPWS),
    ),
    pfile_tag("Tcos", _read_Tcos, _write_Tcos),
    pfile_tag("SkCl", _read_SkCl, _write_SkCl),
    pfile_tag(
        "Hung",
        lambda r: char_set_conditions(r.g, r.ch, HUNGER, r.as_int()),
        lambda w, t: (
            w.unless(t, char_get_conditions(w.g, w.ch, HUNGER), PFDEF_HUNGER)
            if char_get_admlevel(w.ch) < ADMLVL_IMMORT
            else None
        ),
    ),
    pfile_tag(
        "Thir",
        lambda r: char_set_conditions(r.g, r.ch, THIRST, r.as_int()),
        lambda w, t: (
            w.unless(t, char_get_conditions(w.g, w.ch, THIRST), PFDEF_THIRST)
            if char_get_admlevel(w.ch) < ADMLVL_IMMORT
            else None
        ),
    ),
    pfile_tag(
        "Drnk",
        lambda r: char_set_conditions(r.g, r.ch, DRUNK, r.as_int()),
        lambda w, t: (
            w.unless(t, char_get_conditions(w.g, w.ch, DRUNK), PFDEF_DRUNK)
            if char_get_admlevel(w.ch) < ADMLVL_IMMORT
            else None
        ),
    ),
    pfile_tag(
        "Str ",
        lambda r: char_set_real_abils_str(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_aff_abils_str(w.ch), PFDEF_STR),
    ),
    pfile_tag(
        "Int ",
        lambda r: char_set_real_abils_intel(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_aff_abils_intel(w.ch), PFDEF_INT),
    ),
    pfile_tag(
        "Wis ",
        lambda r: char_set_real_abils_wis(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_aff_abils_wis(w.ch), PFDEF_WIS),
    ),
    pfile_tag(
        "Dex ",
        lambda r: char_set_real_abils_dex(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_aff_abils_dex(w.ch), PFDEF_DEX),
    ),
    pfile_tag(
        "Con ",
        lambda r: char_set_real_abils_con(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_aff_abils_con(w.ch), PFDEF_CON),
    ),
    pfile_tag(
        "Cha ",
        lambda r: char_set_real_abils_cha(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_aff_abils_cha(w.ch), PFDEF_CHA),
    ),
    pfile_tag(
        "Cool",
        lambda r: char_set_con_cooldown(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_con_cooldown(w.ch), PFDEF_BANK),
    ),
    pfile_tag(
        "Scoo",
        lambda r: char_set_con_sdcooldown(r.ch, r.as_int()),
        lambda w, t: w.number(t, char_get_con_sdcooldown(w.ch)) if char_get_con_cooldown(w.ch) != PFDEF_BANK else None,
    ),
    pfile_tag(
        "Ac  ", lambda r: char_set_armor(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_armor(w.ch), PFDEF_AC)
    ),
    pfile_tag(
        "Abso",
        lambda r: char_set_absorbs(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_absorbs(w.ch), PFDEF_GOLD),
    ),
    pfile_tag(
        "INGl",
        lambda r: char_set_ingestLearned(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_ingestLearned(w.ch), PFDEF_GOLD),
    ),
    pfile_tag(
        "Upgr",
        lambda r: char_set_upgrade(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_upgrade(w.ch), PFDEF_GOLD),
    ),
    pfile_tag(
        "Forg",
        lambda r: char_set_forgeting(r.ch, Skill.by_id(r.as_int())),
        lambda w, t: w.unless(t, _id_of(char_get_forgeting(w.ch)), PFDEF_BANK),
    ),
    pfile_tag(
        "Forc",
        lambda r: char_set_forgetcount(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_forgetcount(w.ch), PFDEF_BANK),
    ),
    pfile_tag(
        "Kaio",
        lambda r: char_set_kaioken(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_kaioken(w.ch), PFDEF_GOLD),
    ),
    pfile_tag(
        "Gold", lambda r: char_set_gold(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_gold(w.ch), PFDEF_GOLD)
    ),
    pfile_tag(
        "Bank",
        lambda r: char_set_bank_gold(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_bank_gold(w.ch), PFDEF_BANK),
    ),
    pfile_tag(
        "Exp ", lambda r: char_set_exp(r.ch, r.as_llong()), lambda w, t: w.unless(t, char_get_exp(w.ch), PFDEF_EXP)
    ),
    pfile_tag(
        "Tcla",
        lambda r: char_set_transclass(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_transclass(w.ch), PFDEF_EXP),
    ),
    pfile_tag(
        "Mexp",
        lambda r: char_set_moltexp(r.ch, r.number64()),
        lambda w, t: w.unless(t, char_get_moltexp(w.ch), PFDEF_EXP),
    ),
    pfile_tag(
        "Majm",
        lambda r: char_set_majinizer(r.ch, r.number64()),
        lambda w, t: w.unless(t, char_get_majinizer(w.ch), PFDEF_EXP),
    ),
    pfile_tag(
        "Mlvl",
        lambda r: char_set_moltlevel(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_moltlevel(w.ch), PFDEF_EXP),
    ),
    pfile_tag(
        "Fisd",
        lambda r: char_set_accuracy_mod(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_accuracy_mod(w.ch), PFDEF_ACCURACY),
    ),
    pfile_tag(
        "Pole",
        lambda r: char_set_accuracy(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_accuracy(w.ch), PFDEF_ACCURACY),
    ),
    pfile_tag(
        "Prff",
        lambda r: char_set_preference(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_preference(w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "Spek",
        lambda r: char_set_speaking(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_speaking(w.ch), PFDEF_SPEAKING),
    ),
    pfile_tag(
        "Olc ",
        lambda r: char_set_olc_zone(r.g, r.ch, vnum_or_none(zone_vnum, r.as_int())),
        lambda w, t: w.unless(t, raw_or_none(char_get_olc_zone(w.g, w.ch)), raw_or_none(PFDEF_OLC)),
    ),
    pfile_tag(
        "Gaun",
        lambda r: char_set_gauntlet(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_gauntlet(w.g, w.ch), PFDEF_GAUNTLET),
    ),
    pfile_tag(
        "Geno",
        lambda r: char_set_genome(r.ch, 0, r.as_int()),
        lambda w, t: w.unless(t, char_get_genome(w.ch, 0), PFDEF_EYE),
    ),
    pfile_tag(
        "Gen1",
        lambda r: char_set_genome(r.ch, 1, r.as_int()),
        lambda w, t: w.unless(t, char_get_genome(w.ch, 1), PFDEF_EYE),
    ),
    pfile_tag(
        "Posi",
        lambda r: char_set_position(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_position(w.ch), POS_STANDING),
    ),
    pfile_tag(
        "LFPC",
        lambda r: char_set_lifeperc(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_lifeperc(w.ch), PFDEF_WEIGHT),
    ),
    pfile_tag(
        "Bpl ", lambda r: char_set_basepl(r.ch, r.number64()), lambda w, t: w.unless(t, getBasePL(w.ch), PFDEF_BASEPL)
    ),
    pfile_tag(
        "Bki ", lambda r: char_set_baseki(r.ch, r.number64()), lambda w, t: w.unless(t, getBaseKI(w.ch), PFDEF_BASEKI)
    ),
    pfile_tag(
        "Bst ", lambda r: char_set_basest(r.ch, r.number64()), lambda w, t: w.unless(t, getBaseST(w.ch), PFDEF_BASEST)
    ),
    pfile_tag(
        "Droo",
        lambda r: char_set_droom(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, char_get_droom(w.ch), PFDEF_DROOM),
    ),
    pfile_tag(
        "Hrl ", lambda r: char_set_hairl(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_hairl(w.ch), PFDEF_HAIRL)
    ),
    pfile_tag(
        "Hrs ", lambda r: char_set_hairs(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_hairs(w.ch), PFDEF_HAIRS)
    ),
    pfile_tag(
        "Hrc ", lambda r: char_set_hairc(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_hairc(w.ch), PFDEF_HAIRC)
    ),
    pfile_tag(
        "Skn ", lambda r: char_set_skin(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_skin(w.ch), PFDEF_SKIN)
    ),
    pfile_tag(
        "Eye ", lambda r: char_set_eye(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_eye(w.ch), PFDEF_EYE)
    ),
    pfile_tag(
        "Phas",
        lambda r: char_set_distfea(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_distfea(w.ch), PFDEF_DISTFEA),
    ),
    pfile_tag(
        "Fury", lambda r: char_set_fury(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_fury(w.ch), PFDEF_HAIRL)
    ),
    pfile_tag(
        "Rad1",
        lambda r: char_set_radar1(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, char_get_radar1(w.ch), PFDEF_RADAR1),
    ),
    pfile_tag(
        "Rad2",
        lambda r: char_set_radar2(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, char_get_radar2(w.ch), PFDEF_RADAR2),
    ),
    pfile_tag(
        "Rad3",
        lambda r: char_set_radar3(r.ch, vnum_or_none(room_vnum, r.as_int())),
        lambda w, t: w.unless(t, char_get_radar3(w.ch), PFDEF_RADAR3),
    ),
    pfile_tag(
        "Lpla",
        lambda r: char_set_lastpl(r.ch, r.as_llong()),
        lambda w, t: w.unless(t, char_get_lastpl(w.ch), PFDEF_LPLAY),
    ),
    pfile_tag(
        "Lint",
        lambda r: char_set_lastint(r.ch, r.as_llong()),
        lambda w, t: w.unless(t, char_get_lastint(w.ch), PFDEF_LPLAY),
    ),
    pfile_tag(
        "Deat",
        lambda r: char_set_deathtime(r.ch, r.as_llong()),
        lambda w, t: w.unless(t, char_get_deathtime(w.ch), PFDEF_LPLAY),
    ),
    pfile_tag(
        "Rtim",
        lambda r: char_set_rewtime(r.ch, r.as_llong()),
        lambda w, t: w.unless(t, char_get_rewtime(w.ch), PFDEF_LPLAY),
    ),
    pfile_tag(
        "Boos",
        lambda r: char_set_boosts(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_boosts(w.ch), PFDEF_DISTFEA),
    ),
    pfile_tag(
        "Maji",
        lambda r: char_set_majinize(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_majinize(w.ch), PFDEF_LPLAY),
    ),
    pfile_tag(
        "Blss",
        lambda r: char_set_blesslvl(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_blesslvl(w.ch), PFDEF_HEIGHT),
    ),
    pfile_tag(
        "Boam",
        lambda r: char_set_lboard(r.ch, 0, r.as_llong()),
        lambda w, t: w.unless(t, char_get_lboard(w.ch, 0), PFDEF_BOARD),
    ),
    pfile_tag(
        "Boai",
        lambda r: char_set_lboard(r.ch, 1, r.as_llong()),
        lambda w, t: w.unless(t, char_get_lboard(w.ch, 1), PFDEF_BOARD),
    ),
    pfile_tag(
        "Boac",
        lambda r: char_set_lboard(r.ch, 2, r.as_llong()),
        lambda w, t: w.unless(t, char_get_lboard(w.ch, 2), PFDEF_BOARD),
    ),
    pfile_tag(
        "Boad",
        lambda r: char_set_lboard(r.ch, 3, r.as_llong()),
        lambda w, t: w.unless(t, char_get_lboard(w.ch, 3), PFDEF_BOARD),
    ),
    pfile_tag(
        "Boab",
        lambda r: char_set_lboard(r.ch, 4, r.as_llong()),
        lambda w, t: w.unless(t, char_get_lboard(w.ch, 4), PFDEF_BOARD),
    ),
    pfile_tag(
        "Lira",
        lambda r: char_set_limb_condition(r.ch, 0, r.as_int()),
        lambda w, t: w.unless(t, char_get_limb_condition(w.ch, 0), PFDEF_BOARD),
    ),
    pfile_tag(
        "Lila",
        lambda r: char_set_limb_condition(r.ch, 1, r.as_int()),
        lambda w, t: w.unless(t, char_get_limb_condition(w.ch, 1), PFDEF_BOARD),
    ),
    pfile_tag(
        "Lirl",
        lambda r: char_set_limb_condition(r.ch, 2, r.as_int()),
        lambda w, t: w.unless(t, char_get_limb_condition(w.ch, 2), PFDEF_BOARD),
    ),
    pfile_tag(
        "Lill",
        lambda r: char_set_limb_condition(r.ch, 3, r.as_int()),
        lambda w, t: w.unless(t, char_get_limb_condition(w.ch, 3), PFDEF_BOARD),
    ),
    pfile_tag("RPP ", lambda r: char_set_rp(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_rp(w.ch), PFDEF_SKIN)),
    pfile_tag(
        "RBan", lambda r: char_set_rbank(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_rbank(w.ch), PFDEF_SKIN)
    ),
    pfile_tag(
        "Supp",
        lambda r: char_set_suppression(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_suppression(w.ch), PFDEF_SKIN),
    ),
    pfile_tag(
        "Sups",
        lambda r: char_set_suppressed(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_suppressed(w.ch), PFDEF_SKIN),
    ),
    pfile_tag(
        "Trp ", lambda r: char_set_trp(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_trp(w.ch), PFDEF_SKIN)
    ),
    pfile_tag(
        "Deac", lambda r: char_set_dcount(r.ch, r.as_int()), lambda w, t: w.unless(t, char_get_dcount(w.ch), PFDEF_EYE)
    ),
    pfile_tag(
        "Trag",
        lambda r: char_set_trainagl(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_trainagl(w.g, w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "Trco",
        lambda r: char_set_traincon(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_traincon(w.g, w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "Trin",
        lambda r: char_set_trainint(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_trainint(w.g, w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "Trsp",
        lambda r: char_set_trainspd(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_trainspd(w.g, w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "Trst",
        lambda r: char_set_trainstr(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_trainstr(w.g, w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "Trwi",
        lambda r: char_set_trainwis(r.g, r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_trainwis(w.g, w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "Phse",
        lambda r: char_set_starphase(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_starphase(w.ch), PFDEF_EYE),
    ),
    pfile_tag("Mimi", lambda r: _read_mimic(r), lambda w, t: _write_mimic(w, t)),
    pfile_tag(
        "Slot",
        lambda r: char_set_skill_slots(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_skill_slots(w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "Tgro",
        lambda r: char_set_tail_growth(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_tail_growth(w.ch), PFDEF_EYE),
    ),
    pfile_tag(
        "rDis", lambda r: char_set_rdisplay(r.ch, r.value), lambda w, t: w.text_unless_empty(t, char_get_rdisplay(w.ch))
    ),
    pfile_tag(
        "Rela",
        lambda r: char_set_relax_count(r.ch, r.as_int()),
        lambda w, t: w.unless(t, char_get_relax_count(w.ch), PFDEF_EYE),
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
    char_set_sex(ch, PFDEF_SEX)
    char_set_size(ch, PFDEF_SIZE)
    ch.sensei = Sensei.ROSHI
    char_set_loguser(ch, "NOUSER")
    ch.race = nn(Race.by_id(PFDEF_RACE))
    char_set_admlevel(ch, PFDEF_LEVEL)
    char_set_class_level(ch, PFDEF_LEVEL)
    char_set_race_level(ch, PFDEF_LEVEL)
    char_set_rbank(ch, PFDEF_SKIN)
    char_set_rp(ch, PFDEF_SKIN)
    char_set_trp(ch, PFDEF_SKIN)
    char_set_suppression(ch, PFDEF_SKIN)
    char_set_suppressed(ch, PFDEF_SKIN)
    char_set_fury(ch, PFDEF_HAIRL)
    char_set_level_adj(ch, PFDEF_LEVEL)
    char_set_hometown(ch, PFDEF_HOMETOWN)
    char_set_height(ch, PFDEF_HEIGHT)
    char_set_weight(ch, PFDEF_WEIGHT)
    char_set_basepl(ch, PFDEF_BASEPL)
    char_set_health(ch, 1.0)
    char_set_relax_count(ch, PFDEF_EYE)
    char_set_blesslvl(ch, PFDEF_HEIGHT)
    char_set_life(ch, 1.0)
    char_set_lifeperc(ch, PFDEF_WEIGHT)
    char_set_position(ch, POS_STANDING)
    char_set_majinizer(ch, PFDEF_BASEPL)
    char_set_gauntlet(g, ch, PFDEF_GAUNTLET)
    char_set_baseki(ch, PFDEF_BASEKI)
    char_set_energy(ch, 1.0)
    char_set_basest(ch, PFDEF_BASEST)
    char_set_stamina(ch, 1.0)
    char_set_hairl(ch, PFDEF_HAIRL)
    char_set_hairc(ch, PFDEF_HAIRC)
    char_set_skin(ch, PFDEF_SKIN)
    char_set_eye(ch, PFDEF_EYE)
    char_set_hairs(ch, PFDEF_HAIRS)
    char_set_distfea(ch, PFDEF_DISTFEA)
    char_set_radar1(ch, PFDEF_RADAR1)
    char_set_lastpl(ch, PFDEF_LPLAY)
    char_set_boosts(ch, PFDEF_DISTFEA)
    char_set_majinize(ch, PFDEF_DISTFEA)
    char_set_lastint(ch, PFDEF_LPLAY)
    char_set_deathtime(ch, PFDEF_LPLAY)
    char_set_starphase(ch, PFDEF_EYE)
    char_set_mimic(ch, None)
    char_set_skill_slots(ch, 0)
    char_set_tail_growth(ch, 0)
    char_set_trainstr(g, ch, PFDEF_EYE)
    char_set_trainspd(g, ch, PFDEF_EYE)
    char_set_trainwis(g, ch, PFDEF_EYE)
    char_set_trainagl(g, ch, PFDEF_EYE)
    char_set_traincon(g, ch, PFDEF_EYE)
    char_set_trainint(g, ch, PFDEF_EYE)
    char_set_rewtime(ch, PFDEF_LPLAY)
    char_set_dcount(ch, PFDEF_EYE)
    char_set_genome(ch, 0, PFDEF_EYE)
    char_set_preference(ch, PFDEF_EYE)
    char_set_genome(ch, 1, PFDEF_EYE)
    char_set_aura(ch, PFDEF_SKIN)
    for i in range(52):
        char_set_bonuses(ch, i, PFDEF_BOARD)
    char_set_combatexpertise(ch, 0)
    char_set_powerattack(ch, 0)
    for i in range(4):
        char_set_limb_condition(ch, i, 0)
    for i in range(5):
        char_set_lboard(ch, i, PFDEF_BOARD)
    char_set_radar2(ch, PFDEF_RADAR2)
    char_set_radar3(ch, PFDEF_RADAR3)
    char_set_droom(ch, PFDEF_DROOM)
    char_set_alignment(ch, PFDEF_ALIGNMENT)
    ch.affected_by = AffFlag(0)  # PFDEF_AFFFLAGS is 0
    for flags in (char_get_player_flags(g, ch), char_get_pref(g, ch), ch.admflags):
        for w in range(4):
            flags = flags.with_word(w, 0)
    char_set_load_room(g, ch, PFDEF_LOADROOM)
    char_set_invis_level(g, ch, PFDEF_INVISLEV)
    char_set_freeze_level(g, ch, PFDEF_FREEZELEV)
    char_set_wimp_level(g, ch, PFDEF_WIMPLEV)
    char_set_powerattack(ch, PFDEF_POWERATT)
    char_set_conditions(g, ch, HUNGER, PFDEF_HUNGER)
    char_set_conditions(g, ch, THIRST, PFDEF_THIRST)
    char_set_conditions(g, ch, DRUNK, PFDEF_DRUNK)
    char_set_bad_pws(g, ch, PFDEF_BADPWS)
    for _ in range(NUM_CLASSES):
        char_set_practice_points(g, ch, PFDEF_PRACTICES)
    char_set_gold(ch, PFDEF_GOLD)
    char_set_backstabcool(ch, 0)
    char_set_con_cooldown(ch, 0)
    char_set_con_sdcooldown(ch, 0)
    char_set_bank_gold(ch, PFDEF_BANK)
    char_set_absorbs(ch, PFDEF_BANK)
    char_set_ingestLearned(ch, PFDEF_BANK)
    char_set_racial_pref(g, ch, PFDEF_BANK)
    char_set_upgrade(ch, PFDEF_BANK)
    char_set_forgeting(ch, None)  # (PFDEF_BANK, 0: none)
    char_set_forgetcount(ch, PFDEF_BANK)
    char_set_kaioken(ch, PFDEF_BANK)
    char_set_exp(ch, PFDEF_EXP)
    char_set_transclass(ch, PFDEF_EXP)
    char_set_moltexp(ch, PFDEF_EXP)
    char_set_accuracy_mod(ch, PFDEF_ACCURACY)
    char_set_accuracy(ch, PFDEF_ACCURACY)
    char_set_armor(ch, PFDEF_AC)
    char_set_real_abils_str(ch, PFDEF_STR)
    char_set_real_abils_dex(ch, PFDEF_DEX)
    char_set_real_abils_intel(ch, PFDEF_INT)
    char_set_real_abils_wis(ch, PFDEF_WIS)
    char_set_real_abils_con(ch, PFDEF_CON)
    char_set_real_abils_cha(ch, PFDEF_CHA)
    char_set_ki(ch, PFDEF_KI)
    char_set_max_ki(ch, PFDEF_MAXKI)
    char_set_speaking(ch, PFDEF_SPEAKING)
    char_set_olc_zone(g, ch, PFDEF_OLC)
    char_set_host(g, ch, "")
    char_set_time_maxage(ch, 0)
    char_set_time_created(ch, 0)
    char_set_time_birth(ch, 0)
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

    if not char_get_time_created(ch):
        mud_log("No creation timestamp for user {}, using current time", char_get_name(ch))
        char_set_time_created(ch, game_now(g))
    if not char_get_time_birth(ch):
        mud_log("No birthday for user {}, using standard starting age determination", char_get_name(ch))
        char_set_time_birth(ch, game_now(g) - birth_age(g, ch))
    if not char_get_time_maxage(ch):
        mud_log("No max age for user {}, using standard max age determination", char_get_name(ch))
        char_set_time_maxage(ch, char_get_time_birth(ch) + max_age(ch))

    affect_total(g, ch)

    if char_get_admlevel(ch) >= ADMLVL_IMMORT:  # initialization for imms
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
            host = char_get_host(g, ch)
            if not host or host == d.host:  # quirk: sets what is there
                char_set_host(g, ch, d.host)
        # We only update the time.played and time.logon if the character is playing.
        if d.connected == CON_PLAYING:
            ch.time.played = ch.time.played + (game_now(g) - ch.time.logon)
            ch.time.logon = game_now(g)

    fname = player_path(PLR_FILE, char_get_name(ch))
    if fname is None:
        return

    if char_get_trp(ch) < char_get_rp(ch):
        char_set_trp(ch, char_get_rp(ch))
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
    if p.admlevel != char_get_admlevel(ch):
        save_index = True
        p.admlevel = char_get_admlevel(ch)
    if p.last != char_get_time_logon(ch):
        save_index = True
        p.last = char_get_time_logon(ch)
    if p.played != char_get_lastpl(ch):
        save_index = True
        p.played = char_get_lastpl(ch)
    old_flags = p.flags
    p.flags = p.flags.with_flag(PindexFlag.DELETED, has_flag(ch, PlayerFlag.DELETED))
    p.flags = p.flags.with_flag(PindexFlag.NODELETE, has_flag(ch, PlayerFlag.NODELETE) or has_flag(ch, PlayerFlag.CRYO))
    p.flags = p.flags.with_flag(
        PindexFlag.NOWIZLIST, has_flag(ch, PlayerFlag.FROZEN) or has_flag(ch, PlayerFlag.NOWIZLIST)
    )
    if p.flags != old_flags or save_index:
        save_player_index(g)
