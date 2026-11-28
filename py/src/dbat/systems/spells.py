"""Spells and skills, as libs/dbat/src/systems/spells.cpp: so far the skill rolls."""

from __future__ import annotations

from dbat.consts import (
    NUM_CLASSES,
    SKILL_HIDE,
    SKILL_LISTEN,
    SKILL_SPOT,
    SKILL_TABLE_SIZE,
    aff_flag,
    skill_flag,
    skill_kind,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_class_ranks,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_is_mutant,
    char_is_npc,
)
from dbat.structs import GameWorld, char_data
from dbat.util.cint import cdiv
from dbat.util.log import mud_log
from dbat.util.rng import rand_number

__all__ = ["roll_resisted", "roll_skill"]


def roll_skill(g: GameWorld, ch: char_data, snum: int) -> int:
    from dbat.systems.class_ import ability_mod_value, dex_mod_capped

    skval = 0
    if not char_is_npc(ch):
        skval = char_get_skill(ch, snum)
        if snum == SKILL_SPOT:
            if char_is_mutant(ch) and (ch.genome[0] == 4 or ch.genome[1] == 4):
                skval += 5
        elif snum == SKILL_HIDE:
            if char_aff_flagged(ch, aff_flag.liquefied):
                skval += 5
            elif char_is_mutant(ch) and (ch.genome[0] == 5 or ch.genome[1] == 5):
                skval += 10
    else:
        numb = 0
        for top, lo, hi in ((10, 15, 30), (20, 20, 40), (30, 40, 60), (60, 60, 80), (80, 70, 90), (90, 80, 95),
                            (100, 90, 100)):  # fmt: skip
            if char_get_level(ch) <= top:  # each that applies rolls again (quirk: so the last such roll counts)
                numb = rand_number(g, lo, hi)
        skval = numb
    if snum == SKILL_SPOT and char_get_skill(ch, SKILL_LISTEN):
        skval += cdiv(char_get_skill(ch, SKILL_LISTEN), 10)
    if snum < 0 or snum >= SKILL_TABLE_SIZE:
        return 0
    info = g.spell_info[snum]
    if info.skilltype.test(skill_kind.spell):
        roll = 0
        for i in range(NUM_CLASSES):
            if char_get_class_ranks(ch, i) and info.min_level[i] < char_get_class_ranks(ch, i):
                roll += char_get_class_ranks(ch, i)
        return roll + rand_number(g, 1, 20)
    if info.skilltype.test(skill_kind.skill):
        if not skval and info.flags.test(skill_flag.needtrain):
            return -1
        roll = skval
        if info.flags.test(skill_flag.strmod):
            roll += ability_mod_value(ch.aff_abils.str)
        if info.flags.test(skill_flag.dexmod):
            roll += dex_mod_capped(ch)
        if info.flags.test(skill_flag.conmod):
            roll += ability_mod_value(ch.aff_abils.con)
        if info.flags.test(skill_flag.intmod):
            roll += ability_mod_value(ch.aff_abils.intel)
        if info.flags.test(skill_flag.wismod):
            roll += ability_mod_value(ch.aff_abils.wis)
        if info.flags.test(skill_flag.chamod):
            roll += ability_mod_value(ch.aff_abils.cha)
        return roll + rand_number(g, 1, 20)
    mud_log("Trying to roll uncategorized skill/spell #{:d} for {}", snum, char_get_name(ch))
    return 0


def roll_resisted(g: GameWorld, actor: char_data, sact: int, resistor: char_data, sres: int) -> bool:
    return roll_skill(g, actor, sact) >= roll_skill(g, resistor, sres)
