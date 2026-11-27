"""The mob files, world/mob/<zone>.mob, as libs/dbat/src/db/world/mobiles.cpp: one record per mob prototype.

#<vnum>
<aliases>~
<short description>~
<long description>~
<detailed description>~
<act flags x4> <affect flags x4> <alignment> S|E
<level> <hit roll> <armor> <power>d<ki>+<stamina> <damage dice>d<sides>+<unused>
<gold> <unused> <race> <class>
<position> <default position> <sex>
<keyword>: <value>                               an E mob's especs, any number of them (see _ESPECS)
E                                                the end of an E mob's especs
T <trigger vnum>                                 any number of them
...
$
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    ADMLVL_GOD,
    LOG_BRF,
    MIN_LANGUAGES,
    MOB_PREFIX,
    NUM_SIZES,
    NUM_WEARS,
    SIZE_UNDEFINED,
    SKILL_LANG_COMMON,
    SL_MOB,
    aff_flag,
    mob_flag,
)
from dbat.db.world.boot import read_records
from dbat.db.world.load_rules import (
    article_in_lowercase,
    autobalance_starts_bare,
    infravision_unless_human,
    mob_class_in_range,
    not_dead_yet_cleared,
)
from dbat.dg.dg_db_scripts import dg_attach_proto_trigger
from dbat.entities.affect import affect_checked_specific, affect_is_loadable, affect_to_char
from dbat.entities.character_utils import (
    char_get_name,
    char_mob_set,
    char_reset_aff_abils,
    char_set_speaking,
    getCurKI,
    getCurPL,
    getCurST,
    mob_index_of,
    race_get_size,
)
from dbat.entities.characters import clear_char, mob_stats
from dbat.flag_set import flag_from_index
from dbat.io.reader import ascii_flags, c_atol, fields, scan_ints, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import flag_letters, genolc_zone_bottom, in_save_list, remove_from_save_list
from dbat.olc.genzon import create_world_index
from dbat.structs import GameWorld, affected_type, char_data, zone_data
from dbat.systems.races import get_size, set_height_and_weight_by_race
from dbat.util.cint import cdiv, int32
from dbat.util.ctype import is_space, to_upper
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import str_eq_nocase
from dbat.vnum import mob_vnum, raw_or_none

__all__ = ["check_mobile_strings", "read_mob_file", "save_mobiles"]


def _clamp(n: int, lo: int, hi: int) -> int:
    return max(lo, min(n, hi))


def _unless_zero(n: int) -> int | None:
    return n if n != 0 else None


def _affect(g: GameWorld, mob: char_data, value: str, number: int) -> None:
    n = [0] * 6
    scan_ints(value, n)
    if n[0] <= 0:
        return
    af = affected_type(type=n[0], duration=n[1], modifier=n[2], location=n[3])
    bit = flag_from_index(aff_flag, n[4])  # a number past the affects isn't loaded
    af.bitvector = bit if bit is not None else aff_flag.dontuse
    af.specific = affect_checked_specific(n[3], n[5])
    if bit is not None and affect_is_loadable(af):
        affect_to_char(g, mob, af)
    else:
        mud_log("SYSERR: mob {} has an impossible affect: {}", char_get_name(mob), value)


def _str_add(g: GameWorld, mob: char_data, value: str, number: int) -> None:
    mud_log("mob #{:d} trying to set StrAdd, rebalance its strength.", raw_or_none(mob.nr))


@dataclass(frozen=True, slots=True)
class _espec:
    """An E mob's "<keyword>: <value>" line. read is given the value and the number it starts with (as atoi() reads
    it), and is None for a keyword accepted and ignored; write gives the value to save, or None to leave the line
    out, and is None for a keyword never written."""

    keyword: str
    read: Callable[[GameWorld, char_data, str, int], None] | None
    write: Callable[[char_data], int | None] | None


def _set_size(g: GameWorld, m: char_data, v: str, n: int) -> None:
    m.size = _clamp(n, SIZE_UNDEFINED, NUM_SIZES - 1)


def _set_attack(g: GameWorld, m: char_data, v: str, n: int) -> None:
    m.mob_specials.attack_type = _clamp(n, 0, 99)


def _set_abil(name: str) -> Callable[[GameWorld, char_data, str, int], None]:
    def read(g: GameWorld, m: char_data, v: str, n: int) -> None:
        setattr(m.real_abils, name, _clamp(n, 0, 200))  # an int8_t: 200 is -56 (quirk)

    return read


def _get_abil(name: str) -> Callable[[char_data], int | None]:
    # quirk: the abilities are read into the real ones and written from the affected ones
    return lambda m: _unless_zero(getattr(m.aff_abils, name))


def _set_max(name: str) -> Callable[[GameWorld, char_data, str, int], None]:
    def read(g: GameWorld, m: char_data, v: str, n: int) -> None:
        setattr(m, name, _clamp(n, 0, 99999))

    return read


_IGNORED = ("Hit", "Mana", "Moves", "AffectV", "Feat", "Skill", "SkillMod", "Class", "EpicClass")

_ESPECS = (
    # written, in this order
    _espec("Size", _set_size, lambda m: get_size(m) if get_size(m) != race_get_size(m.race) else None),
    _espec("BareHandAttack", _set_attack, lambda m: _unless_zero(m.mob_specials.attack_type)),
    _espec("Str", _set_abil("str"), _get_abil("str")),
    _espec("Dex", _set_abil("dex"), _get_abil("dex")),
    _espec("Int", _set_abil("intel"), _get_abil("intel")),
    _espec("Wis", _set_abil("wis"), _get_abil("wis")),
    _espec("Con", _set_abil("con"), _get_abil("con")),
    _espec("Cha", _set_abil("cha"), _get_abil("cha")),
    # read only
    _espec("MaxHit", _set_max("max_hit"), None),
    _espec("MaxMana", _set_max("max_mana"), None),
    _espec("MaxMoves", _set_max("max_move"), None),
    _espec("StrAdd", _str_add, None),
    _espec("Affect", _affect, None),
    # accepted and ignored: an instance's points, and what NPCs no longer have
    *(
        _espec(k, None, None)
        for k in ("Hit", "Mana", "Moves", "AffectV", "Feat", "Skill", "SkillMod", "Class", "EpicClass")
    ),
)


def _read_espec(g: GameWorld, mob: char_data, vnum: mob_vnum, line: str) -> None:
    """ "<keyword>: <value>"; a line with no ":" has no value, and no keyword takes one with none."""
    colon = line.find(":")
    keyword = line if colon == -1 else line[:colon]
    if colon != -1:
        value = line[colon + 1 :]
        i = 0
        while i < len(value) and is_space(value[i]):
            i += 1
        value = value[i:]
        for e in _ESPECS:
            if str_eq_nocase(keyword, e.keyword):
                if e.read is not None:
                    e.read(g, mob, value, int32(c_atol(value)))
                return
    mud_log("SYSERR: Warning: unrecognized espec keyword {} in mob #{:d}", keyword, vnum)


def _read_mob_numbers(g: GameWorld, reader: text_reader, mob: char_data, vnum: mob_vnum) -> None:
    """The three lines every mob has after its flags."""
    a = mob.real_abils
    a.str = a.intel = a.wis = a.dex = a.con = a.cha = 0

    line = reader.line()
    t = [0] * 9
    read = 0
    if line is not None:
        f = fields(line)
        t[0] = f.number(t[0])
        t[1] = f.number(t[1])
        t[2] = f.number(t[2])
        t[3] = f.number(t[3])
        f.literal("d")
        t[4] = f.number(t[4])
        f.literal("+")
        t[5] = f.number(t[5])
        t[6] = f.number(t[6])
        f.literal("d")
        t[7] = f.number(t[7])
        f.literal("+")
        t[8] = f.number(t[8])
        read = f.count
    if read != 9:
        raise reader.fail(
            f"mob #{vnum.value:d}: expected its level, hit roll, armor, points and damage, as '# # # #d#+# #d#+#'"
        )
    mob.race_level = t[0]
    mob.level_adj = 0
    mob.level = 0
    mob.armor = 10 * (10 - t[2])  # quirk: the hit roll, t[1], is written but never read
    mob.basepl = t[3]
    mob.baseki = t[4]
    mob.basest = t[5]
    mob.health = 1.0
    mob.energy = 1.0
    mob.stamina = 1.0
    mob.mob_specials.damnodice = t[6]
    mob.mob_specials.damsizedice = t[7]  # t[8], the damage bonus, is unused

    four = t[:4]
    if (line := reader.line()) is None or scan_ints(line, four) != 4:
        raise reader.fail(f"mob #{vnum.value:d}: expected its gold, experience, race and class, as '# # # #'")
    mob.gold = four[0]
    mob.exp = 0
    mob.race = four[2]
    mob.chclass = four[3]
    mob_class_in_range(mob, vnum)
    infravision_unless_human(mob)
    char_set_speaking(mob, SKILL_LANG_COMMON)

    three = four[:3]
    if (line := reader.line()) is None or scan_ints(line, three) != 3:
        raise reader.fail(f"mob #{vnum.value:d}: expected its position, default position and sex, as '# # #'")
    mob.position = three[0]
    mob.mob_specials.default_pos = three[1]
    mob.sex = three[2]

    char_set_speaking(mob, MIN_LANGUAGES)
    set_height_and_weight_by_race(g, mob)
    autobalance_starts_bare(mob)


def _read_especs(reader: text_reader, g: GameWorld, mob: char_data, vnum: mob_vnum) -> None:
    while (line := reader.line()) is not None:
        if line == "E":
            return
        if line.startswith("#"):
            raise reader.fail(f"mob #{vnum.value:d}: its especs have no 'E' to end them")
        _read_espec(g, mob, vnum, line)
    raise reader.fail(f"mob #{vnum.value:d}: the file ends before the 'E' that ends its especs")


def _read_mob(g: GameWorld, reader: text_reader, vnum: mob_vnum) -> None:
    if g.mob_index.find(vnum) is not None:
        raise reader.fail(f"mob #{vnum.value:d} is defined twice")
    index = g.mob_index.emplace(vnum)
    mob = g.mob_proto.emplace(vnum)
    index.vnum = vnum
    index.number = 0
    index.func = None

    clear_char(mob)
    mob.nr = vnum
    mob.desc = None
    mob.player_specials = None  # no player_specials is what makes a character an NPC

    what = f"mob vnum {vnum.value:d}"
    text = [reader.tilde_string(what) for _ in range(4)]  # aliases, short, long and detailed descriptions
    text[1] = article_in_lowercase(text[1])
    mob.name, mob.short_descr, mob.long_descr, mob.description = text

    line = reader.line()
    kind = ""
    alignment = 0
    read = 0
    flags = [""] * 8
    if line is not None:
        f = fields(line)
        for i in range(8):
            before = f.count
            flags[i] = f.word(flags[i], 127)
            if f.count == before:
                break
        alignment = f.number(alignment)
        kind = f.word(kind, 1)
        read = f.count
    if read != 10:
        raise reader.fail(
            f"mob #{vnum.value:d}: expected 4 act flags, 4 affect flags, its alignment and S or E, got '{line or ''}'"
        )
    for i in range(4):
        mob.mob_flags.set_word(i, ascii_flags(flags[i], 0, "asciiflag_conv"))
        mob.affected_by.set_word(i, ascii_flags(flags[i + 4], 0, "asciiflag_conv"))
    mob.alignment = alignment
    char_mob_set(mob, mob_flag.isnpc, True)
    not_dead_yet_cleared(mob, vnum)

    match to_upper(kind[0]):
        case "S":  # a simple mob
            _read_mob_numbers(g, reader, mob, vnum)
        case "E":  # an enhanced one, with especs
            _read_mob_numbers(g, reader, mob, vnum)
            _read_especs(reader, g, mob, vnum)
            mob_stats(g, mob)
        case _:
            raise reader.fail(f"mob #{vnum.value:d}: there is no mob type '{kind}', only S and E")

    while reader.peek_letter() == "T":
        dg_attach_proto_trigger(g, reader.line() or "", mob)

    char_reset_aff_abils(mob)
    for i in range(NUM_WEARS):
        mob.equipment[i] = None


def read_mob_file(g: GameWorld, reader: text_reader) -> None:
    read_records(reader, "mob", lambda r, vnum: _read_mob(g, r, mob_vnum(vnum)))


def check_mobile_strings(g: GameWorld, mob: char_data) -> None:
    """A prototype with an empty string gets "An undefined string." in its place, logged."""
    index = mob_index_of(g, mob.nr)
    assert index is not None
    for field, what in (
        ("long_descr", "long description"),
        ("description", "detailed description"),
        ("name", "alias list"),
        ("short_descr", "short description"),
    ):
        if not getattr(mob, field):
            mudlog(g, LOG_BRF, ADMLVL_GOD, True, "GenOLC: Mob #{:d} has an invalid {}.", index.vnum, what)
            setattr(mob, field, "An undefined string.")


def _write_mob(g: GameWorld, out: text_writer, vnum: mob_vnum, mob: char_data) -> None:
    check_mobile_strings(g, mob)
    ldesc = mob.long_descr.replace("\r", "")
    ddesc = mob.description.replace("\r", "")
    out.write(f"#{vnum.value:d}\n{mob.name}~\n{mob.short_descr}~\n{ldesc}~\n{ddesc}~\n")
    flags = [flag_letters(mob.mob_flags.word(i)) for i in range(4)] + [
        flag_letters(mob.affected_by.word(i)) for i in range(4)
    ]
    out.write(
        f"{' '.join(flags)} {mob.alignment:d} E\n"
        f"{mob.race_level:d} {mob.accuracy_mod:d} {10 - cdiv(mob.armor, 10):d} "
        f"{getCurPL(g, mob):d}d{getCurKI(g, mob):d}+{getCurST(g, mob):d} "
        f"{mob.mob_specials.damnodice:d}d{mob.mob_specials.damsizedice:d}+0\n"
        f"{mob.gold:d} 0 {mob.race:d} {mob.chclass if mob.chclass else 0:d}\n"
        f"{mob.position:d} {mob.mob_specials.default_pos:d} {mob.sex:d}\n"
    )
    for e in _ESPECS:
        if e.write is not None and (value := e.write(mob)) is not None:
            out.write(f"{e.keyword}: {value:d}\n")
    out.write("E\n")
    for t in mob.proto_script:
        out.write(f"T {t.value:d}\n")


def save_mobiles(g: GameWorld, zone: zone_data | None) -> bool:
    """Writes every mob prototype of the zone to <zone>.mob; False, having logged why, if it couldn't."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    out = text_writer(f"{MOB_PREFIX}{zone.number.value:d}.mob")
    for vnum in g.mob_proto.vnums_in(mob_vnum(genolc_zone_bottom(g, zone)), mob_vnum(zone.top)):
        mob = g.mob_proto.find(vnum)
        if mob is not None:
            _write_mob(g, out, vnum, mob)
    out.write("$\n")
    if not out.commit():
        mudlog(g, LOG_BRF, ADMLVL_GOD, True, "SYSERR: GenOLC: Cannot open mob file for writing.")
        return False
    if in_save_list(g, zone.number, SL_MOB):
        remove_from_save_list(g, zone.number, SL_MOB)
        create_world_index(g, zone.number, "mob")
        mud_log("GenOLC: save_mobiles: Saving mobiles '{}'", out.path)
    return True
