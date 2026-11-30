"""Feats, as libs/dbat/src/systems/feats.cpp: so far the proficiency checks wearing and wielding ask, which allow
everything."""

from __future__ import annotations

from dbat.consts import (
    FEAT_ACROBATIC,
    FEAT_AGILE,
    FEAT_ALERTNESS,
    FEAT_ANIMAL_AFFINITY,
    FEAT_ARMOR_PROFICIENCY_HEAVY,
    FEAT_ARMOR_PROFICIENCY_LIGHT,
    FEAT_ARMOR_PROFICIENCY_MEDIUM,
    FEAT_ARMOR_PROFICIENCY_SHIELD,
    FEAT_ARMOR_PROFICIENCY_TOWER_SHIELD,
    FEAT_ATHLETIC,
    FEAT_AUGMENT_SUMMONING,
    FEAT_BLIND_FIGHT,
    FEAT_BREW_POTION,
    FEAT_CLEAVE,
    FEAT_COMBAT_CASTING,
    FEAT_COMBAT_EXPERTISE,
    FEAT_COMBAT_REFLEXES,
    FEAT_CRAFT_MAGICAL_ARMS_AND_ARMOR,
    FEAT_CRAFT_ROD,
    FEAT_CRAFT_STAFF,
    FEAT_CRAFT_WAND,
    FEAT_CRAFT_WONDEROUS_ITEM,
    FEAT_DECEITFUL,
    FEAT_DEFLECT_ARROWS,
    FEAT_DEFT_HANDS,
    FEAT_DIEHARD,
    FEAT_DILIGENT,
    FEAT_DODGE,
    FEAT_EMPOWER_SPELL,
    FEAT_ENDURANCE,
    FEAT_ENLARGE_SPELL,
    FEAT_ESCHEW_MATERIALS,
    FEAT_EVASION,
    FEAT_EXOTIC_WEAPON_PROFICIENCY,
    FEAT_EXTEND_SPELL,
    FEAT_EXTRA_TURNING,
    FEAT_FAR_SHOT,
    FEAT_FORGE_RING,
    FEAT_GREAT_CLEAVE,
    FEAT_GREAT_FORTITUDE,
    FEAT_GREATER_SPELL_FOCUS,
    FEAT_GREATER_SPELL_PENETRATION,
    FEAT_GREATER_TWO_WEAPON_FIGHTING,
    FEAT_GREATER_WEAPON_FOCUS,
    FEAT_GREATER_WEAPON_SPECIALIZATION,
    FEAT_HEIGHTEN_SPELL,
    FEAT_IMPROVED_BULL_RUSH,
    FEAT_IMPROVED_COUNTERSPELL,
    FEAT_IMPROVED_CRITICAL,
    FEAT_IMPROVED_DISARM,
    FEAT_IMPROVED_EVASION,
    FEAT_IMPROVED_FAMILIAR,
    FEAT_IMPROVED_FEINT,
    FEAT_IMPROVED_GRAPPLE,
    FEAT_IMPROVED_INITIATIVE,
    FEAT_IMPROVED_OVERRUN,
    FEAT_IMPROVED_PRECISE_SHOT,
    FEAT_IMPROVED_SHIELD_BASH,
    FEAT_IMPROVED_SUNDER,
    FEAT_IMPROVED_TRIP,
    FEAT_IMPROVED_TURNING,
    FEAT_IMPROVED_TWO_WEAPON_FIGHTING,
    FEAT_IMPROVED_UNARMED_STRIKE,
    FEAT_INVESTIGATOR,
    FEAT_IRON_WILL,
    FEAT_LEADERSHIP,
    FEAT_LIGHTNING_REFLEXES,
    FEAT_MAGICAL_APTITUDE,
    FEAT_MANYSHOT,
    FEAT_MARTIAL_WEAPON_PROFICIENCY,
    FEAT_MAXIMIZE_SPELL,
    FEAT_MOBILITY,
    FEAT_MOUNTED_ARCHERY,
    FEAT_MOUNTED_COMBAT,
    FEAT_NATURAL_SPELL,
    FEAT_NEGOTIATOR,
    FEAT_NIMBLE_FINGERS,
    FEAT_PERSUASIVE,
    FEAT_POINT_BLANK_SHOT,
    FEAT_POWER_ATTACK,
    FEAT_PRECISE_SHOT,
    FEAT_QUICK_DRAW,
    FEAT_QUICKEN_SPELL,
    FEAT_RAPID_RELOAD,
    FEAT_RAPID_SHOT,
    FEAT_RIDE_BY_ATTACK,
    FEAT_RUN,
    FEAT_SCRIBE_SCROLL,
    FEAT_SELF_SUFFICIENT,
    FEAT_SHOT_ON_THE_RUN,
    FEAT_SILENT_SPELL,
    FEAT_SIMPLE_WEAPON_PROFICIENCY,
    FEAT_SKILL_FOCUS,
    FEAT_SNEAK_ATTACK,
    FEAT_SPELL_FOCUS,
    FEAT_SPELL_MASTERY,
    FEAT_SPELL_PENETRATION,
    FEAT_SPIRITED_CHARGE,
    FEAT_SPRING_ATTACK,
    FEAT_STEALTHY,
    FEAT_STILL_SPELL,
    FEAT_STUNNING_FIST,
    FEAT_SUNDER,
    FEAT_TOUGHNESS,
    FEAT_TRACK,
    FEAT_TRAMPLE,
    FEAT_TWO_WEAPON_DEFENSE,
    FEAT_TWO_WEAPON_FIGHTING,
    FEAT_WEAPON_FINESSE,
    FEAT_WEAPON_FOCUS,
    FEAT_WEAPON_PROFICIENCY_BASTARD_SWORD,
    FEAT_WEAPON_PROFICIENCY_DRUID,
    FEAT_WEAPON_PROFICIENCY_ELF,
    FEAT_WEAPON_PROFICIENCY_MONK,
    FEAT_WEAPON_PROFICIENCY_ROGUE,
    FEAT_WEAPON_PROFICIENCY_WIZARD,
    FEAT_WEAPON_SPECIALIZATION,
    FEAT_WHIRLWIND_ATTACK,
    FEAT_WIDEN_SPELL,
    NUM_FEATS_DEFINED,
)
from dbat.entities import Character
from dbat.structs import GameWorld
from dbat.util.args import take_word
from dbat.util.stringutils import is_abbrev

__all__ = [
    "assign_feats",
    "feat_is_available",
    "find_feat_num",
    "is_proficient_with_armor",
    "is_proficient_with_weapon",
]


def is_proficient_with_armor(ch: Character, cmarmor_type: int) -> bool:
    return True


def is_proficient_with_weapon(ch: Character, cmweapon_type: int) -> bool:
    return True


def feat_is_available(ch: Character, featnum: int, iarg: int) -> bool:
    return False


def _feato(g: GameWorld, featnum: int, name: str, in_game: bool, can_learn: bool, can_stack: bool) -> None:
    f = g.feat_list[featnum]
    f.name = name
    f.in_game = in_game
    f.can_learn = can_learn
    f.can_stack = can_stack


# Each feat: its number, the name shown and trained by, whether it's in the game, whether a trainer teaches it (else
# a class or race is given it), and whether it can be learned more than once.
_FEATS: tuple[tuple[int, str, bool, bool, bool], ...] = (
    (FEAT_ALERTNESS, "alertness", True, False, False),
    (FEAT_ARMOR_PROFICIENCY_HEAVY, "heavy armor proficiency", False, True, False),
    (FEAT_ARMOR_PROFICIENCY_LIGHT, "light armor proficiency", False, True, False),
    (FEAT_ARMOR_PROFICIENCY_MEDIUM, "medium armor proficiency", False, True, False),
    (FEAT_BLIND_FIGHT, "blind fighting", True, True, False),
    (FEAT_BREW_POTION, "brew potion", False, True, False),
    (FEAT_CLEAVE, "cleave", False, True, False),
    (FEAT_COMBAT_CASTING, "combat casting", False, True, False),
    (FEAT_COMBAT_REFLEXES, "combat reflexes", False, True, False),
    (FEAT_CRAFT_MAGICAL_ARMS_AND_ARMOR, "craft magical arms and armor", False, True, False),
    (FEAT_CRAFT_ROD, "craft rod", False, True, False),
    (FEAT_CRAFT_STAFF, "craft staff", False, True, False),
    (FEAT_CRAFT_WAND, "craft wand", False, True, False),
    (FEAT_CRAFT_WONDEROUS_ITEM, "craft wonderous item", False, True, False),
    (FEAT_DEFLECT_ARROWS, "deflect arrows", False, False, False),
    (FEAT_DODGE, "dodge", True, True, False),
    (FEAT_EMPOWER_SPELL, "empower spell", False, True, False),
    (FEAT_ENDURANCE, "endurance", False, True, False),
    (FEAT_ENLARGE_SPELL, "enlarge spell", False, False, False),
    (FEAT_WEAPON_PROFICIENCY_BASTARD_SWORD, "weapon proficiency - bastard sword", False, True, False),
    (FEAT_EXTEND_SPELL, "extend spell", False, True, False),
    (FEAT_EXTRA_TURNING, "extra turning", False, True, False),
    (FEAT_FAR_SHOT, "far shot", False, False, False),
    (FEAT_FORGE_RING, "forge ring", False, True, False),
    (FEAT_GREAT_CLEAVE, "great cleave", False, False, False),
    (FEAT_GREAT_FORTITUDE, "great fortitude", True, True, False),
    (FEAT_HEIGHTEN_SPELL, "heighten spell", False, True, False),
    (FEAT_IMPROVED_BULL_RUSH, "improved bull rush", False, False, False),
    (FEAT_IMPROVED_CRITICAL, "improved critical", True, True, True),
    (FEAT_IMPROVED_DISARM, "improved disarm", False, True, False),
    (FEAT_IMPROVED_INITIATIVE, "improved initiative", True, True, False),
    (FEAT_IMPROVED_TRIP, "improved trip", True, True, False),
    (FEAT_IMPROVED_TWO_WEAPON_FIGHTING, "improved two weapon fighting", True, True, False),
    (FEAT_IMPROVED_UNARMED_STRIKE, "improved unarmed strike", False, False, False),
    (FEAT_IRON_WILL, "iron will", True, True, False),
    (FEAT_LEADERSHIP, "leadership", False, False, False),
    (FEAT_LIGHTNING_REFLEXES, "lightning reflexes", True, True, False),
    (FEAT_MARTIAL_WEAPON_PROFICIENCY, "martial weapon proficiency", False, True, False),
    (FEAT_MAXIMIZE_SPELL, "maximize spell", False, True, False),
    (FEAT_MOBILITY, "mobility", True, True, False),
    (FEAT_MOUNTED_ARCHERY, "mounted archery", False, False, False),
    (FEAT_MOUNTED_COMBAT, "mounted combat", False, False, False),
    (FEAT_POINT_BLANK_SHOT, "point blank shot", False, False, False),
    (FEAT_POWER_ATTACK, "power attack", True, True, False),
    (FEAT_PRECISE_SHOT, "precise shot", False, False, False),
    (FEAT_QUICK_DRAW, "quick draw", False, False, False),
    (FEAT_QUICKEN_SPELL, "quicken spell", False, True, False),
    (FEAT_RAPID_SHOT, "rapid shot", False, False, False),
    (FEAT_RIDE_BY_ATTACK, "ride by attack", False, False, False),
    (FEAT_RUN, "run", False, False, False),
    (FEAT_SCRIBE_SCROLL, "scribe scroll", False, True, False),
    (FEAT_SHOT_ON_THE_RUN, "shot on the run", False, False, False),
    (FEAT_SILENT_SPELL, "silent spell", False, True, False),
    (FEAT_SIMPLE_WEAPON_PROFICIENCY, "simple weapon proficiency", True, True, False),
    (FEAT_SKILL_FOCUS, "skill focus", True, True, True),
    (FEAT_SPELL_FOCUS, "spell focus", False, True, True),
    (FEAT_SPELL_MASTERY, "spell mastery", False, True, True),
    (FEAT_SPELL_PENETRATION, "spell penetration", False, True, False),
    (FEAT_SPIRITED_CHARGE, "spirited charge", False, False, False),
    (FEAT_SPRING_ATTACK, "spring attack", True, False, False),
    (FEAT_STILL_SPELL, "still spell", False, True, False),
    (FEAT_STUNNING_FIST, "stunning fist", False, True, False),
    (FEAT_SUNDER, "sunder", False, True, False),
    (FEAT_TOUGHNESS, "toughness", True, True, True),
    (FEAT_TRACK, "track", False, True, False),
    (FEAT_TRAMPLE, "trample", False, False, False),
    (FEAT_TWO_WEAPON_FIGHTING, "two weapon fighting", True, True, False),
    (FEAT_WEAPON_FINESSE, "weapon finesse", True, True, True),
    (FEAT_WEAPON_FOCUS, "weapon focus", False, True, True),
    (FEAT_WEAPON_SPECIALIZATION, "weapon specialization", False, True, True),
    (FEAT_WHIRLWIND_ATTACK, "whirlwind attack", False, True, False),
    (FEAT_WEAPON_PROFICIENCY_DRUID, "weapon proficiency - druids", False, False, False),
    (FEAT_WEAPON_PROFICIENCY_ROGUE, "weapon proficiency - rogues", False, False, False),
    (FEAT_WEAPON_PROFICIENCY_MONK, "weapon proficiency - monks", False, False, False),
    (FEAT_WEAPON_PROFICIENCY_WIZARD, "weapon proficiency - wizards", False, False, False),
    (FEAT_WEAPON_PROFICIENCY_ELF, "weapon proficiency - elves", False, False, False),
    (FEAT_ARMOR_PROFICIENCY_SHIELD, "shield armor proficiency", False, False, False),
    (FEAT_SNEAK_ATTACK, "sneak attack", True, False, True),
    (FEAT_EVASION, "evasion", True, False, False),
    (FEAT_IMPROVED_EVASION, "improved evasion", True, False, False),
    (FEAT_ACROBATIC, "acrobatic", True, True, False),
    (FEAT_AGILE, "agile", True, True, False),
    (FEAT_ALERTNESS, "alertness", True, False, False),
    (FEAT_ANIMAL_AFFINITY, "animal affinity", False, True, False),
    (FEAT_ATHLETIC, "athletic", True, True, False),
    (FEAT_AUGMENT_SUMMONING, "augment summoning", False, False, False),
    (FEAT_COMBAT_EXPERTISE, "combat expertise", False, False, False),
    (FEAT_DECEITFUL, "deceitful", True, True, False),
    (FEAT_DEFT_HANDS, "deft hands", False, True, False),
    (FEAT_DIEHARD, "diehard", True, False, False),
    (FEAT_DILIGENT, "diligent", True, True, False),
    (FEAT_ESCHEW_MATERIALS, "eschew materials", False, False, False),
    (FEAT_EXOTIC_WEAPON_PROFICIENCY, "exotic weapon proficiency", False, False, False),
    (FEAT_GREATER_SPELL_FOCUS, "greater spell focus", False, False, True),
    (FEAT_GREATER_SPELL_PENETRATION, "greater spell penetration", False, False, False),
    (FEAT_GREATER_TWO_WEAPON_FIGHTING, "greater two weapon fighting", True, False, False),
    (FEAT_GREATER_WEAPON_FOCUS, "greater weapon focus", False, True, True),
    (FEAT_GREATER_WEAPON_SPECIALIZATION, "greater weapon specialization", False, True, True),
    (FEAT_IMPROVED_COUNTERSPELL, "improved counterspell", False, False, False),
    (FEAT_IMPROVED_FAMILIAR, "improved familiar", False, False, False),
    (FEAT_IMPROVED_FEINT, "improved feint", False, False, False),
    (FEAT_IMPROVED_GRAPPLE, "improved grapple", False, False, False),
    (FEAT_IMPROVED_OVERRUN, "improved overrun", False, False, False),
    (FEAT_IMPROVED_PRECISE_SHOT, "improved precise shot", False, False, False),
    (FEAT_IMPROVED_SHIELD_BASH, "improved shield bash", False, False, False),
    (FEAT_IMPROVED_SUNDER, "improved sunder", False, False, False),
    (FEAT_IMPROVED_TURNING, "improved turning", False, False, False),
    (FEAT_INVESTIGATOR, "investigator", False, True, False),
    (FEAT_MAGICAL_APTITUDE, "magical aptitude", False, True, False),
    (FEAT_MANYSHOT, "manyshot", False, False, False),
    (FEAT_NATURAL_SPELL, "natural spell", False, False, False),
    (FEAT_NEGOTIATOR, "negotiator", False, True, False),
    (FEAT_NIMBLE_FINGERS, "nimble fingers", False, True, False),
    (FEAT_PERSUASIVE, "persuasive", False, True, False),
    (FEAT_RAPID_RELOAD, "rapid reload", False, False, False),
    (FEAT_SELF_SUFFICIENT, "self sufficient", False, True, False),
    (FEAT_STEALTHY, "stealthy", True, True, False),
    (FEAT_ARMOR_PROFICIENCY_TOWER_SHIELD, "tower shield armor proficiency", False, False, False),
    (FEAT_TWO_WEAPON_DEFENSE, "two weapon defense", False, False, False),
    (FEAT_WIDEN_SPELL, "widen spell", False, False, False),
)  # fmt: skip


def assign_feats(g: GameWorld) -> None:
    """The feats' table: every feat unused, then those the game has."""
    for i in range(NUM_FEATS_DEFINED):
        _feato(g, i, "Unused Feat", False, False, False)
    for row in _FEATS:
        _feato(g, *row)


def find_feat_num(g: GameWorld, name: str) -> int:
    """The feat name abbreviates, whole or word by word, or -1."""
    for ftindex in range(1, NUM_FEATS_DEFINED):
        if is_abbrev(name, g.feat_list[ftindex].name):
            return ftindex
        # each word of name abbreviating the matching word of the feat's
        ok = True
        first, feat_rest = take_word(g.feat_list[ftindex].name)
        first2, name_rest = take_word(name)
        while first and first2 and ok:
            if not is_abbrev(first2, first):
                ok = False
            first, feat_rest = take_word(feat_rest)
            first2, name_rest = take_word(name_rest)
        if ok and not first2:
            return ftindex
    return -1
