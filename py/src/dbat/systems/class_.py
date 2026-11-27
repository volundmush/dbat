"""Classes and senseis, as libs/dbat/src/systems/class.cpp ("class" is a keyword, hence the "_"): so far the ages
loading a player uses, and which objects a class can wear."""

from __future__ import annotations

from dbat.consts import extra_flag
from dbat.entities.character_utils import (
    char_is_andsix,
    char_is_bardock,
    char_is_blackguard,
    char_is_dabura,
    char_is_dragon_disciple,
    char_is_duelist,
    char_is_dwarven_defender,
    char_is_eldritch_knight,
    char_is_ginyu,
    char_is_hierophant,
    char_is_horizon_walker,
    char_is_jinto,
    char_is_kabito,
    char_is_krane,
    char_is_kurzak,
    char_is_loremaster,
    char_is_mystic_theurge,
    char_is_nail,
    char_is_piccolo,
    char_is_roshi,
    char_is_shadowdancer,
    char_is_tapion,
    char_is_thaumaturgist,
    char_is_tsuna,
)
from dbat.structs import GameWorld, char_data, obj_data
from dbat.util.rng import rand_number

__all__ = ["birth_age", "invalid_class", "max_age"]


def birth_age(g: GameWorld, ch: char_data) -> int:
    return rand_number(g, 16, 18)


def max_age(ch: char_data) -> int:
    return 120


def invalid_class(ch: char_data, obj: obj_data) -> bool:
    """Whether obj is barred to ch's class, by its anti- and only- flags."""
    if obj.extra_flags.test(extra_flag.anti_wizard) and char_is_roshi(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_cleric) and char_is_piccolo(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_fighter) and char_is_nail(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_rogue) and char_is_krane(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_monk) and char_is_bardock(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_monk) and not char_is_bardock(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_wizard) and not char_is_roshi(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_jinto) and not char_is_jinto(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_cleric) and not char_is_piccolo(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_rogue) and not char_is_krane(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_assassin) and not char_is_kurzak(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_fighter) and not char_is_nail(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_paladin) and not char_is_ginyu(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_wizard) and char_is_roshi(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_paladin) and char_is_ginyu(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_barbarian) and char_is_kabito(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_bard) and char_is_andsix(ch):
        return True
    if obj.extra_flags.test(extra_flag.only_bard) and not char_is_andsix(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_ranger) and char_is_dabura(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_druid) and char_is_tapion(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_arcane_archer) and char_is_jinto(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_arcane_trickster) and char_is_tsuna(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_archmage) and char_is_kurzak(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_blackguard) and char_is_blackguard(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_dragon_disciple) and char_is_dragon_disciple(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_duelist) and char_is_duelist(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_dwarven_defender) and char_is_dwarven_defender(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_eldritch_knight) and char_is_eldritch_knight(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_hierophant) and char_is_hierophant(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_horizon_walker) and char_is_horizon_walker(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_loremaster) and char_is_loremaster(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_mystic_theurge) and char_is_mystic_theurge(ch):
        return True
    if obj.extra_flags.test(extra_flag.anti_shadowdancer) and char_is_shadowdancer(ch):
        return True
    return obj.extra_flags.test(extra_flag.anti_thaumaturgist) and char_is_thaumaturgist(ch)
