"""Character accessors with logic in them, as libs/dbat/src/entities/character_utils.cpp: so far what loading and
saving use. (One-line accessors aren't ported: the field is read or written, PYTHON_PORT.md §9.1.)"""

from __future__ import annotations

import copy

from dbat.consts import (
    CLASS_ANDSIX,
    CLASS_BARDOCK,
    CLASS_BLACKGUARD,
    CLASS_DABURA,
    CLASS_DRAGON_DISCIPLE,
    CLASS_DUELIST,
    CLASS_DWARVEN_DEFENDER,
    CLASS_ELDRITCH_KNIGHT,
    CLASS_GINYU,
    CLASS_HIEROPHANT,
    CLASS_HORIZON_WALKER,
    CLASS_JINTO,
    CLASS_KABITO,
    CLASS_KRANE,
    CLASS_KURZAK,
    CLASS_LOREMASTER,
    CLASS_MYSTIC_THEURGE,
    CLASS_NAIL,
    CLASS_PICCOLO,
    CLASS_ROSHI,
    CLASS_SHADOWDANCER,
    CLASS_TAPION,
    CLASS_THAUMATURGIST,
    CLASS_TSUNA,
    NUM_WEARS,
    RACE_ANDROID,
    RACE_ANIMAL,
    RACE_BIO,
    RACE_DEMON,
    RACE_DRAGON,
    RACE_HALFBREED,
    RACE_HOSHIJIN,
    RACE_HUMAN,
    RACE_ICER,
    RACE_KONATSU,
    RACE_MAJIN,
    RACE_NAMEK,
    RACE_OGRE,
    RACE_SAIBA,
    RACE_SAIYAN,
    RACE_SERPENT,
    RACE_SPIRIT,
    RACE_TRUFFLE,
    SIZE_FINE,
    SIZE_LARGE,
    SIZE_MEDIUM,
    SIZE_SMALL,
    SIZE_TINY,
    SKILL_FIRST,
    SKILL_LANG_COMMON,
    SKILL_TABLE_SIZE,
    aff_flag,
    body_part,
    mob_flag,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.entities.accessors import char_by_id, ps_of
from dbat.entities.room_utils import room_flagged
from dbat.flag_set import flag_from_index, flag_set
from dbat.structs import GameWorld, alias_data, char_data, mob_index_data, skill_data
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, int8, int64
from dbat.util.formatting import Formattable, str_format
from dbat.vnum import mob_vnum, room_vnum
lazy from dbat.systems.races import race_current_form

__all__ = [
    "char_aff_flagged",
    "char_aff_set",
    "char_aliases",
    "char_body_flagged",
    "char_body_set",
    "char_by_id",
    "char_ether_stream",
    "char_get_class",
    "char_get_class_ranks",
    "char_get_level",
    "char_get_mob_spec",
    "char_get_mob_vnum",
    "char_get_name",
    "char_get_original",
    "char_get_player_flags",
    "char_get_pref",
    "char_get_racial_pref",
    "char_get_skills_base",
    "char_get_skills_mod",
    "char_get_skills_perf",
    "char_get_speaking",
    "char_get_suppressed",
    "char_get_user",
    "char_is_android",
    "char_is_andsix",
    "char_is_animal",
    "char_is_bardock",
    "char_is_bio",
    "char_is_blackguard",
    "char_is_dabura",
    "char_is_demon",
    "char_is_dragon",
    "char_is_dragon_disciple",
    "char_is_duelist",
    "char_is_dwarven_defender",
    "char_is_eldritch_knight",
    "char_is_evil",
    "char_is_ginyu",
    "char_is_good",
    "char_is_halfbreed",
    "char_is_hierophant",
    "char_is_horizon_walker",
    "char_is_hoshijin",
    "char_is_human",
    "char_is_humanoid",
    "char_is_icer",
    "char_is_jinto",
    "char_is_kabito",
    "char_is_konatsu",
    "char_is_krane",
    "char_is_kurzak",
    "char_is_loremaster",
    "char_is_majin",
    "char_is_mob",
    "char_is_mystic_theurge",
    "char_is_nail",
    "char_is_namek",
    "char_is_neutral",
    "char_is_npc",
    "char_is_piccolo",
    "char_is_roshi",
    "char_is_saiyan",
    "char_is_serpent",
    "char_is_shadowdancer",
    "char_is_tapion",
    "char_is_thaumaturgist",
    "char_is_truffle",
    "char_is_tsuna",
    "char_mob_flagged",
    "char_mob_set",
    "char_plr_flagged",
    "char_plr_set",
    "char_prf_flagged",
    "char_prf_set",
    "char_reset_aff_abils",
    "char_set_ki",
    "char_set_skills_base",
    "char_set_skills_mod",
    "char_set_skills_perf",
    "char_set_speaking",
    "char_set_suppressed",
    "char_unlink_from_affect_list",
    "clampHealth",
    "getCurCarriedWeight",
    "getCurKI",
    "getCurPL",
    "getCurST",
    "getEffBaseKI",
    "getEffBasePL",
    "getEffBaseST",
    "getEffMaxPL",
    "getMaxCarryWeight",
    "getMaxKI",
    "getMaxPL",
    "getMaxPLTrans",
    "getMaxST",
    "mob_index_of",
    "mob_proto_of",
    "race_get_size",
    "room_planet_zenith",
    "send_to_char",
    "speednar",
]


def clampHealth(val: float) -> float:
    """val held to 0 to 1, NaN as 0 (utils.hpp)."""
    if val < 0.0:
        return 0.0
    if val > 1.0:
        return 1.0
    if val != val:
        return 0.0
    return val


def char_is_npc(ch: char_data) -> bool:
    """No player_specials is what makes a character an NPC."""
    return ch.player_specials is None


def char_get_original(g: GameWorld, ch: char_data) -> char_data | None:
    return char_by_id(g, ch.original_uid) if ch.original_uid else None


def char_get_level(ch: char_data) -> int:
    return ch.level + ch.level_adj + ch.race_level


def char_get_class(ch: char_data) -> int:
    return ch.chclass if ch.chclass else 0


def char_is_human(ch: char_data) -> bool:
    return ch.race == RACE_HUMAN


def char_is_saiyan(ch: char_data) -> bool:
    return ch.race == RACE_SAIYAN


def char_is_icer(ch: char_data) -> bool:
    return ch.race == RACE_ICER


def char_is_konatsu(ch: char_data) -> bool:
    return ch.race == RACE_KONATSU


def char_is_android(ch: char_data) -> bool:
    return ch.race == RACE_ANDROID


def char_is_majin(ch: char_data) -> bool:
    return ch.race == RACE_MAJIN


def char_is_truffle(ch: char_data) -> bool:
    return ch.race == RACE_TRUFFLE


def char_is_hoshijin(ch: char_data) -> bool:
    return ch.race == RACE_HOSHIJIN


def char_is_serpent(ch: char_data) -> bool:
    return ch.race == RACE_SERPENT


def char_is_animal(ch: char_data) -> bool:
    return ch.race == RACE_ANIMAL


def char_is_humanoid(ch: char_data) -> bool:
    return not char_is_serpent(ch) and not char_is_animal(ch)


def race_get_size(r_id: int) -> int:
    match r_id:
        case _ if r_id == RACE_ANIMAL:
            return SIZE_FINE
        case _ if r_id in (RACE_SAIBA, RACE_OGRE):
            return SIZE_LARGE
        case _ if r_id == RACE_SPIRIT:
            return SIZE_TINY
        case _ if r_id == RACE_TRUFFLE:
            return SIZE_SMALL
        case _:
            return SIZE_MEDIUM


def char_get_speaking(ch: char_data) -> int:
    return ch.player_specials.speaking if ch.player_specials is not None else SKILL_LANG_COMMON


def char_set_speaking(ch: char_data, v: int) -> None:
    if ch.player_specials is not None:
        ch.player_specials.speaking = v


def char_mob_set(ch: char_data, flag: mob_flag, on: bool) -> None:
    """mob_flag_write(ch, flag, false, on): an NPC's mob flag; a player's only for isnpc (not ported: no player
    has it set)."""
    if char_is_npc(ch):
        ch.mob_flags.set(flag, on)
        return
    if flag is mob_flag.isnpc:
        raise NotImplementedError("mob_flag::isnpc on a player (player_flag::dontset, quirk): P2h")


def char_reset_aff_abils(ch: char_data) -> None:
    """The affected abilities made a copy of the real ones."""
    ch.aff_abils = copy.copy(ch.real_abils)


def _has_skills(ch: char_data, i: int) -> bool:
    return not char_is_npc(ch) and ch.player_specials is not None and SKILL_FIRST <= i < SKILL_TABLE_SIZE


def _skill_of(ch: char_data, i: int) -> skill_data:
    """Skill i's values (a copy, as the C++ returns one), all 0 for one not set or an NPC."""
    if not _has_skills(ch, i):
        return skill_data()
    assert ch.player_specials is not None
    found = ch.player_specials.skills.get(i & 0xFFFF)
    return copy.copy(found) if found is not None else skill_data()


def _change_skill(ch: char_data, i: int, field: str, v: int) -> None:
    """Changes skill i's field, dropping the skill once nothing is set."""
    if not _has_skills(ch, i):
        return
    assert ch.player_specials is not None
    skills = ch.player_specials.skills
    key = i & 0xFFFF
    s = skills.get(key)
    if s is None:
        s = skills[key] = skill_data()
    setattr(s, field, v)
    if not s.base and not s.mod and not s.perf:
        del skills[key]


def char_get_skills_base(ch: char_data, i: int) -> int:
    return _skill_of(ch, i).base


def char_get_skills_mod(ch: char_data, i: int) -> int:
    return _skill_of(ch, i).mod


def char_get_skills_perf(ch: char_data, i: int) -> int:
    return _skill_of(ch, i).perf


def char_set_skills_base(ch: char_data, i: int, v: int) -> None:
    _change_skill(ch, i, "base", int8(v))


def char_set_skills_mod(ch: char_data, i: int, v: int) -> None:
    _change_skill(ch, i, "mod", int8(v))


def char_set_skills_perf(ch: char_data, i: int, v: int) -> None:
    _change_skill(ch, i, "perf", int8(v))


def char_get_name(ch: char_data) -> str:
    """An NPC's short description, a PC's name."""
    return ch.short_descr if char_is_npc(ch) else ch.name


def char_get_user(ch: char_data) -> str:
    """The account the character's connection is logged in to, or "NOUSER"."""
    if ch.desc is not None and ch.desc.acct.user:
        return ch.desc.acct.user
    return "NOUSER"


def char_plr_flagged(ch: char_data, flag: player_flag) -> bool:
    return ch.player_specials is not None and ch.player_specials.player_flags.test(flag)


def char_aff_set(ch: char_data, flag: aff_flag, on: bool) -> None:
    ch.affected_by.set(flag, on)


def char_get_player_flags(g: GameWorld, ch: char_data) -> flag_set[player_flag]:
    """A PC's player flags; an NPC's read as none (and what's written to them is lost, as the C++'s static is)."""
    ps = ps_of(g, ch, "player_flags")
    return ps.player_flags if ps is not None else flag_set(player_flag)


def char_get_pref(g: GameWorld, ch: char_data) -> flag_set[pref_flag]:
    """A PC's preferences; an NPC's read as none (and what's written to them is lost)."""
    ps = ps_of(g, ch, "pref")
    return ps.pref if ps is not None else flag_set(pref_flag)


def char_get_racial_pref(ch: char_data) -> int:
    return ch.player_specials.racial_pref if ch.player_specials is not None else 0


def char_aliases(g: GameWorld, ch: char_data) -> list[alias_data] | None:
    ps = ps_of(g, ch, "aliases")
    return ps.aliases if ps is not None else None


def char_set_ki(ch: char_data, v: int) -> None:
    """Does nothing: the C++'s is empty."""


def char_get_suppressed(ch: char_data) -> int:
    return 0


def char_set_suppressed(ch: char_data, v: int) -> None:
    """Does nothing: the C++'s is empty."""


def char_is_mob(g: GameWorld, ch: char_data) -> bool:
    """An NPC with a prototype (a prototype goes only after every copy of it)."""
    return char_is_npc(ch) and ch.nr is not None


def char_get_mob_vnum(g: GameWorld, mob: char_data) -> mob_vnum | None:
    return mob.nr if char_is_mob(g, mob) else None


def char_unlink_from_affect_list(g: GameWorld, ch: char_data) -> None:
    g.affect_list.remove(ch.id, ch)


def mob_proto_of(g: GameWorld, vnum: mob_vnum | None) -> char_data | None:
    return g.mob_proto.find(vnum) if vnum is not None else None


def mob_index_of(g: GameWorld, vnum: mob_vnum | None) -> mob_index_data | None:
    return g.mob_index.find(vnum) if vnum is not None else None


# ---- power level, ki and stamina ----
# A form's mult is a long double: (bonus + base) * mult is worked out in 80 bits (long_double_times), where a
# Python float would lose an int64's low bits.


def _base_pl(ch: char_data) -> int:
    return ch.basepl


def getEffBasePL(g: GameWorld, ch: char_data) -> int:
    original = char_get_original(g, ch)
    if original is not None:
        return getEffBasePL(g, original)
    if ch.clones:
        return cdiv(_base_pl(ch), ch.clones + 1)
    return _base_pl(ch)


def getMaxPLTrans(g: GameWorld, ch: char_data) -> int:
    form = race_current_form(g, ch)
    if form.flag is not None:
        total = int64(int(long_double_times(form.bonus + getEffBasePL(g, ch), form.mult)))
    else:
        total = int64(int(long_double_times(getEffBasePL(g, ch), form.mult)))
    return int64(total + ch.max_hit)


def getMaxPL(g: GameWorld, ch: char_data) -> int:
    total = getMaxPLTrans(g, ch)
    if ch.kaioken > 0:
        total += cdiv(total, 10) * ch.kaioken
    if ch.affected_by.test(aff_flag.metamorph):
        total = int64(int(total + total * 0.6))
    return total


def getMaxCarryWeight(g: GameWorld, ch: char_data) -> int:
    return max(1, cdiv(getMaxPL(g, ch), 200) + ch.aff_abils.str * 50)


def _getCurGearWeight(ch: char_data) -> int:
    total_weight = 0
    for i in range(NUM_WEARS):
        eq = ch.equipment[i]
        if eq is not None:
            total_weight += eq.weight
    return total_weight


def getCurCarriedWeight(ch: char_data) -> int:
    return _getCurGearWeight(ch) + ch.carry_weight


# speednar()'s steps: the share of what ch can carry that they carry, down to the step at or below it
_SPEEDNAR_STEPS = (0.95, 0.90, 0.85, 0.80, 0.75, 0.70, 0.65, 0.60, 0.55, 0.50, 0.45, 0.40, 0.35, 0.30, 0.25, 0.20,
                   0.15, 0.10, 0.05, 0.01)  # fmt: skip


def speednar(g: GameWorld, ch: char_data) -> float:
    """How much of their power ch's load takes away: 1.0 at what they can carry, in steps of 0.05 below it."""
    carried = getCurCarriedWeight(ch)
    can_carry = getMaxCarryWeight(g, ch)
    if carried >= can_carry:
        return 1.0
    for step in _SPEEDNAR_STEPS:
        if carried >= can_carry * step:
            return step
    return 0.0


def getEffMaxPL(g: GameWorld, ch: char_data) -> int:
    maxpl = getMaxPL(g, ch)
    if char_is_npc(ch):
        return maxpl
    snar = speednar(g, ch)
    return int64(int(maxpl * (1.0 - snar)))


def getCurPL(g: GameWorld, ch: char_data) -> int:
    health = clampHealth(ch.health)
    if ch.suppression > 0:
        return int64(int(getEffMaxPL(g, ch) * min(health, ch.suppression / 100)))
    return int64(int(getEffMaxPL(g, ch) * health))


def getEffBaseKI(g: GameWorld, ch: char_data) -> int:
    original = char_get_original(g, ch)
    if original is not None:
        return getEffBaseKI(g, original)
    if ch.clones:
        return cdiv(ch.baseki, ch.clones + 1)
    return ch.baseki


def getMaxKI(g: GameWorld, ch: char_data) -> int:
    form = race_current_form(g, ch)
    if form.flag is not None:
        total = int64(int(long_double_times(form.bonus + getEffBaseKI(g, ch), form.mult)))
    else:
        total = getEffBaseKI(g, ch)
    return int64(total + ch.max_ki)


def getCurKI(g: GameWorld, ch: char_data) -> int:
    return int64(int(getMaxKI(g, ch) * clampHealth(ch.energy)))


def getEffBaseST(g: GameWorld, ch: char_data) -> int:
    original = char_get_original(g, ch)
    if original is not None:
        return getEffBaseST(g, original)
    if ch.clones:
        return cdiv(ch.basest, ch.clones + 1)
    return ch.basest


def getMaxST(g: GameWorld, ch: char_data) -> int:
    form = race_current_form(g, ch)
    if form.flag is not None:
        total = int64(int(long_double_times(form.bonus + getEffBaseST(g, ch), form.mult)))
    else:
        total = getEffBaseST(g, ch)
    return int64(total + ch.max_move)


def getCurST(g: GameWorld, ch: char_data) -> int:
    return int64(int(getMaxST(g, ch) * clampHealth(ch.stamina)))


def char_get_class_ranks(ch: char_data, whichclass: int) -> int:
    """quirk: every class's ranks are the character's level."""
    return char_get_level(ch)


def char_aff_flagged(ch: char_data, flag: aff_flag) -> bool:
    return ch.affected_by.test(flag)


def char_plr_set(ch: char_data, flag: player_flag, on: bool) -> None:
    if ch.player_specials is not None:
        ch.player_specials.player_flags.set(flag, on)


def char_is_good(ch: char_data) -> bool:
    return ch.alignment >= 50


def char_is_evil(ch: char_data) -> bool:
    return ch.alignment <= -50


def char_is_neutral(ch: char_data) -> bool:
    return not char_is_good(ch) and not char_is_evil(ch)


def char_is_andsix(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_ANDSIX


def char_is_bardock(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_BARDOCK


def char_is_dabura(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_DABURA


def char_is_ginyu(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_GINYU


def char_is_jinto(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_JINTO


def char_is_kabito(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_KABITO


def char_is_krane(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_KRANE


def char_is_kurzak(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_KURZAK


def char_is_nail(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_NAIL


def char_is_piccolo(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_PICCOLO


def char_is_roshi(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_ROSHI


def char_is_tapion(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_TAPION


def char_is_tsuna(ch: char_data) -> bool:
    return char_get_class(ch) == CLASS_TSUNA


def char_is_blackguard(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_BLACKGUARD) > 0


def char_is_dragon_disciple(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_DRAGON_DISCIPLE) > 0


def char_is_duelist(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_DUELIST) > 0


def char_is_dwarven_defender(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_DWARVEN_DEFENDER) > 0


def char_is_eldritch_knight(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_ELDRITCH_KNIGHT) > 0


def char_is_hierophant(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_HIEROPHANT) > 0


def char_is_horizon_walker(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_HORIZON_WALKER) > 0


def char_is_loremaster(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_LOREMASTER) > 0


def char_is_mystic_theurge(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_MYSTIC_THEURGE) > 0


def char_is_shadowdancer(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_SHADOWDANCER) > 0


def char_is_thaumaturgist(ch: char_data) -> bool:
    return char_get_class_ranks(ch, CLASS_THAUMATURGIST) > 0


def send_to_char(g: GameWorld, ch: char_data, fmt: str, *args: Formattable) -> int:
    """Sends ch the text (formatted as str_format() formats it, if there are args): nothing for a character with no
    descriptor. Writing to a descriptor is networking (P4)."""
    text = str_format(fmt, *args) if args else fmt
    if ch.desc is not None and text:
        raise NotImplementedError("send_to_char() to a connected character: write_to_output() is P4")
    return 0


def char_body_set(ch: char_data, where: int, on: bool) -> None:
    part = flag_from_index(body_part, where)
    if part is not None:
        ch.bodyparts.set(part, on)


def char_body_flagged(ch: char_data, where: int) -> bool:
    part = flag_from_index(body_part, where)
    return part is not None and ch.bodyparts.test(part)


def char_mob_flagged(ch: char_data, flag: mob_flag) -> bool:
    return char_is_npc(ch) and ch.mob_flags.test(flag)


def char_is_halfbreed(ch: char_data) -> bool:
    return ch.race == RACE_HALFBREED


def char_is_namek(ch: char_data) -> bool:
    return ch.race == RACE_NAMEK


def char_is_dragon(ch: char_data) -> bool:
    return ch.race == RACE_DRAGON


def char_is_bio(ch: char_data) -> bool:
    return ch.race == RACE_BIO


def char_is_demon(ch: char_data) -> bool:
    return ch.race == RACE_DEMON


def char_prf_flagged(g: GameWorld, ch: char_data, flag: pref_flag) -> bool:
    return char_get_pref(g, ch).test(flag)


def char_prf_set(g: GameWorld, ch: char_data, flag: pref_flag, on: bool) -> None:
    char_get_pref(g, ch).set(flag, on)


def char_get_mob_spec(g: GameWorld, ch: char_data) -> object | None:
    """The special procedure of ch's prototype, if ch is a mob."""
    if not char_is_mob(g, ch):
        return None
    ix = mob_index_of(g, ch.nr)
    assert ix is not None
    return ix.func


def room_planet_zenith(g: GameWorld, room: room_vnum | None) -> bool:
    """(room_utils.cpp) Whether room is on Zenith."""
    if room is None:
        return False
    v = room.value
    return 3400 <= v <= 3599 or 62900 <= v <= 62999 or v == 19600


def char_ether_stream(g: GameWorld, ch: char_data) -> bool:
    """Whether ch is where the ether stream flows (Earth, Aether, Namek or Zenith)."""
    # race_current_form() gets here for characters not in a room, such as saving during logout
    if ch.in_room is None:
        return False
    r = ch.in_room
    return (
        room_flagged(g, r, room_flag.earth)
        or room_flagged(g, r, room_flag.aether)
        or room_flagged(g, r, room_flag.namek)
        or room_planet_zenith(g, r)
    )
