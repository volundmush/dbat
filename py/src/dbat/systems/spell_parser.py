"""The spells' and skills' table and casting, as libs/dbat/src/systems/spell_parser.cpp: mag_assign_spells() (made from
the C++'s spello() and skillo() calls, one for one), skill_name(), find_skill_num(), skill_type() and call_magic().
Also mag_objectmagic(), for the magic items."""

from __future__ import annotations

from dbat.consts import (
    ADMLVL_IMPL,
    ART_ABUNDANT_STEP,
    CAST_POTION,
    CAST_SCROLL,
    CAST_STAFF,
    CAST_STRIKE,
    CAST_WAND,
    DEFAULT_STAFF_LVL,
    DEFAULT_WAND_LVL,
    DOMAIN_AIR,
    DOMAIN_CHARM,
    DOMAIN_DEATH,
    DOMAIN_DESTRUCTION,
    DOMAIN_EARTH,
    DOMAIN_EVIL,
    DOMAIN_FIRE,
    DOMAIN_GOOD,
    DOMAIN_HEALING,
    DOMAIN_MAGIC,
    DOMAIN_PROTECTION,
    DOMAIN_STRENGTH,
    DOMAIN_TRAVEL,
    DOMAIN_TRICKERY,
    DOMAIN_UNDEFINED,
    DOMAIN_UNIVERSAL,
    ITEM_POTION,
    ITEM_SCROLL,
    ITEM_STAFF,
    ITEM_WAND,
    NUM_CLASSES,
    NUM_RACES,
    POS_FIGHTING,
    POS_SITTING,
    POS_STANDING,
    SCHOOL_ABJURATION,
    SCHOOL_CONJURATION,
    SCHOOL_DIVINATION,
    SCHOOL_ENCHANTMENT,
    SCHOOL_EVOCATION,
    SCHOOL_ILLUSION,
    SCHOOL_NECROMANCY,
    SCHOOL_TRANSMUTATION,
    SCHOOL_UNDEFINED,
    SCHOOL_UNIVERSAL,
    SKILL_ABSORB,
    SKILL_APPRAISE,
    SKILL_AQUA_BARRIER,
    SKILL_ARMOR,
    SKILL_BAKUHATSUHA,
    SKILL_BALANCE,
    SKILL_BALEFIRE,
    SKILL_BARRIER,
    SKILL_BASH,
    SKILL_BEAM,
    SKILL_BIGBANG,
    SKILL_BLESS,
    SKILL_BLESSEDHAMMER,
    SKILL_BLOCK,
    SKILL_BRAWL,
    SKILL_BREAKER,
    SKILL_BUILD,
    SKILL_CLUB,
    SKILL_COMMUNE,
    SKILL_CONCENTRATION,
    SKILL_COOKING,
    SKILL_CREATE,
    SKILL_CRUSHER,
    SKILL_CURE,
    SKILL_CURSE,
    SKILL_DAGGER,
    SKILL_DDSLASH,
    SKILL_DEATHBALL,
    SKILL_DEATHBEAM,
    SKILL_DIMIZU,
    SKILL_DISGUISE,
    SKILL_DODGE,
    SKILL_DODONPA,
    SKILL_DUALBEAM,
    SKILL_DUALWIELD,
    SKILL_EAVESDROP,
    SKILL_ELBOW,
    SKILL_ENERGIZE,
    SKILL_ENLIGHTEN,
    SKILL_ENSNARE,
    SKILL_ERASER,
    SKILL_ESCAPE_ARTIST,
    SKILL_EXTRACT,
    SKILL_FINALFLASH,
    SKILL_FIRESHIELD,
    SKILL_FIRST_AID,
    SKILL_FLEX,
    SKILL_FOCUS,
    SKILL_FORGERY,
    SKILL_GALIKGUN,
    SKILL_GARDENING,
    SKILL_GENIUS,
    SKILL_GENKIDAMA,
    SKILL_GENOCIDE,
    SKILL_GRAPPLE,
    SKILL_GUN,
    SKILL_HANDLING,
    SKILL_HASSHUKEN,
    SKILL_HAYASA,
    SKILL_HEADBUTT,
    SKILL_HEAL,
    SKILL_HEALGLOW,
    SKILL_HEELDROP,
    SKILL_HELLFLASH,
    SKILL_HELLSPEAR,
    SKILL_HIDE,
    SKILL_HONOO,
    SKILL_HSPIRAL,
    SKILL_HYOGA_KABE,
    SKILL_INFUSE,
    SKILL_INGEST,
    SKILL_INSTANTT,
    SKILL_KAIOKEN,
    SKILL_KAKUSANHA,
    SKILL_KAMEHAMEHA,
    SKILL_KEEN,
    SKILL_KIBALL,
    SKILL_KIBLAST,
    SKILL_KICK,
    SKILL_KIENZAN,
    SKILL_KNEE,
    SKILL_KOTEIRU,
    SKILL_KOUSENGAN,
    SKILL_KURA,
    SKILL_LIGHTGRENADE,
    SKILL_LISTEN,
    SKILL_MALICE,
    SKILL_MASENKO,
    SKILL_METAMORPH,
    SKILL_MIGHT,
    SKILL_MIMIC,
    SKILL_MOVE_SILENTLY,
    SKILL_MULTIFORM,
    SKILL_MYSTICMUSIC,
    SKILL_OPEN_LOCK,
    SKILL_PARALYZE,
    SKILL_PARRY,
    SKILL_PBARRAGE,
    SKILL_POISON,
    SKILL_POSE,
    SKILL_POTENTIAL,
    SKILL_PSLASH,
    SKILL_PSYBLAST,
    SKILL_PUNCH,
    SKILL_PURSUIT,
    SKILL_REGENERATE,
    SKILL_RENZO,
    SKILL_REPAIR,
    SKILL_ROGAFUFUKEN,
    SKILL_ROLL,
    SKILL_ROUNDHOUSE,
    SKILL_RUNIC,
    SKILL_SBC,
    SKILL_SCATTER,
    SKILL_SEARCH,
    SKILL_SEISHOU,
    SKILL_SELFD,
    SKILL_SENSE,
    SKILL_SHOGEKIHA,
    SKILL_SILK,
    SKILL_SLAM,
    SKILL_SLEIGHT_OF_HAND,
    SKILL_SOLARF,
    SKILL_SPEAR,
    SKILL_SPIRAL,
    SKILL_SPIRITBALL,
    SKILL_SPIRITCONTROL,
    SKILL_SPIT,
    SKILL_SPOT,
    SKILL_STARNOVA,
    SKILL_STYLE,
    SKILL_SUNDER,
    SKILL_SURVIVAL,
    SKILL_SWORD,
    SKILL_TABLE_SIZE,
    SKILL_TAILWHIP,
    SKILL_TAISHA,
    SKILL_TELEPATHY,
    SKILL_THROW,
    SKILL_TRIBEAM,
    SKILL_TRIP,
    SKILL_TSKIN,
    SKILL_TSLASH,
    SKILL_TSUIHIDAN,
    SKILL_TWOHAND,
    SKILL_UPPERCUT,
    SKILL_VIGOR,
    SKILL_WARP,
    SKILL_WELLSPRING,
    SKILL_WITHER,
    SKILL_WRAZOR,
    SKILL_WSPIKE,
    SKILL_YOIK,
    SKILL_ZANZOKEN,
    SKILL_ZEN,
    SKLEARN_CROSSCLASS,
    SPELL_ACID_BREATH,
    SPELL_ACID_SPLASH,
    SPELL_ANIMAL_GROWTH,
    SPELL_ANIMATE_DEAD,
    SPELL_BALEFUL_POLYMORPH,
    SPELL_BANE,
    SPELL_BESTOW_CURSE,
    SPELL_BLESS,
    SPELL_BLINDNESS,
    SPELL_BULL_STRENGTH,
    SPELL_BURNING_HANDS,
    SPELL_CALL_LIGHTNING,
    SPELL_CHARM,
    SPELL_CHILL_TOUCH,
    SPELL_CLOUDKILL,
    SPELL_COLOR_SPRAY,
    SPELL_CONE_OF_COLD,
    SPELL_CONTROL_WEATHER,
    SPELL_CREATE_FOOD,
    SPELL_CREATE_WATER,
    SPELL_CURE_CRITIC,
    SPELL_CURE_LIGHT,
    SPELL_DARKVISION,
    SPELL_DAZE,
    SPELL_DETECT_ALIGN,
    SPELL_DETECT_MAGIC,
    SPELL_DETECT_POISON,
    SPELL_DG_AFFECT,
    SPELL_DISPEL_EVIL,
    SPELL_DISPEL_GOOD,
    SPELL_DISRUPT_UNDEAD,
    SPELL_EARTHQUAKE,
    SPELL_ENCHANT_WEAPON,
    SPELL_ENERGY_DRAIN,
    SPELL_FAERIE_FIRE,
    SPELL_FEAR,
    SPELL_FIRE_BREATH,
    SPELL_FIRE_SHIELD,
    SPELL_FIREBALL,
    SPELL_FLARE,
    SPELL_FROST_BREATH,
    SPELL_GAS_BREATH,
    SPELL_GROUP_ARMOR,
    SPELL_HARM,
    SPELL_HAYASA,
    SPELL_HEAL,
    SPELL_HOLD_MONSTER,
    SPELL_ICE_STORM,
    SPELL_IDENTIFY,
    SPELL_INFLICT_CRITIC,
    SPELL_INFLICT_LIGHT,
    SPELL_INVISIBLE,
    SPELL_LIGHTNING_BOLT,
    SPELL_LIGHTNING_BREATH,
    SPELL_LOCATE_OBJECT,
    SPELL_MAGE_ARMOR,
    SPELL_MAGIC_MISSILE,
    SPELL_MAJOR_CREATION,
    SPELL_MASS_HEAL,
    SPELL_NEUTRALIZE_POISON,
    SPELL_PARALYZE,
    SPELL_PASSWALL,
    SPELL_PORTAL,
    SPELL_PROT_FROM_EVIL,
    SPELL_RAY_OF_FROST,
    SPELL_REMOVE_BLINDNESS,
    SPELL_REMOVE_CURSE,
    SPELL_RESISTANCE,
    SPELL_SANCTUARY,
    SPELL_SEE_INVIS,
    SPELL_SENSE_LIFE,
    SPELL_SENSU,
    SPELL_SHOCKING_GRASP,
    SPELL_SHOUT,
    SPELL_SLEEP,
    SPELL_SUMMON,
    SPELL_SUMMON_MONSTER_I,
    SPELL_SUMMON_MONSTER_II,
    SPELL_SUMMON_MONSTER_III,
    SPELL_SUMMON_MONSTER_IV,
    SPELL_SUMMON_MONSTER_IX,
    SPELL_SUMMON_MONSTER_V,
    SPELL_SUMMON_MONSTER_VI,
    SPELL_SUMMON_MONSTER_VII,
    SPELL_SUMMON_MONSTER_VIII,
    SPELL_TELEPORT,
    SPELL_WATERWALK,
    SPELL_WORD_OF_RECALL,
    VAL_POTION_LEVEL,
    VAL_SCROLL_LEVEL,
    VAL_STAFF_CHARGES,
    VAL_STAFF_LEVEL,
    VAL_STAFF_SPELL,
    VAL_WAND_CHARGES,
    VAL_WAND_LEVEL,
    VAL_WAND_SPELL,
    act_to,
    aff_flag,
    consume_cmd,
    find_flag,
    mag_component,
    mag_routine,
    mag_save,
    room_flag,
    skill_flag,
    skill_kind,
    spell_target,
    unused_spellname,
)
from dbat.flag_set import flag_family, flag_set
from dbat.structs import GameWorld, char_data, obj_data
from dbat.util.args import take_arg
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
lazy from dbat.dg.dg_triggers import consume_otrigger
lazy from dbat.entities.accessors import (
    char_get_in_room,
    obj_get_action_description,
    obj_get_type_flag,
    obj_get_value,
    obj_set_value,
)
lazy from dbat.entities.character_utils import char_aff_set, send_to_char
lazy from dbat.entities.extract import extract_obj
lazy from dbat.entities.iterate import room_people
lazy from dbat.net.messages import act, act_target
lazy from dbat.systems.search import generic_find

__all__ = [
    "call_magic",
    "find_skill_num",
    "mag_assign_spells",
    "mag_objectmagic",
    "skill_name",
    "skill_type",
    "spell_has_routine",
    "unused_spellname",
]


def _mag_nextstrike(level: int, caster: char_data, spellnum: int) -> None:
    pass


def skill_name(g: GameWorld, num: int) -> str:
    """For when you are not 100% sure that you have a valid spell/skill number."""
    if 0 < num < SKILL_TABLE_SIZE:
        return g.spell_info[num].name
    if num == -1:
        return "UNUSED"
    return "UNDEFINED"


def find_skill_num(g: GameWorld, name: str, sktype: flag_set[skill_kind]) -> int:
    from dbat.util.args import take_word
    from dbat.util.stringutils import is_abbrev

    for skindex in range(SKILL_TABLE_SIZE):
        skill = g.spell_info[skindex]
        if not skill.skilltype.intersects(sktype):
            continue
        if is_abbrev(name, skill.name):
            return skindex
        # each word of name abbreviating the matching word of the skill's
        ok = True
        first, skill_rest = take_word(skill.name)
        first2, name_rest = take_word(name)
        while first and first2 and ok:
            if not is_abbrev(first2, first):
                ok = False
            first, skill_rest = take_word(skill_rest)
            first2, name_rest = take_word(name_rest)
        if ok and not first2:
            return skindex
    return -1


def call_magic(g: GameWorld, caster: char_data, cvict: char_data | None, ovict: obj_data | None, spellnum: int,
               level: int, casttype: int, arg: str = "") -> int:  # fmt: skip
    """The very heart of the entire magic system: all invocations of all types of magic come through here. Spellnum 0
    is legal but silently ignored here, to make callers simpler."""
    from dbat.dg.dg_find import find_obj
    from dbat.dg.dg_triggers import cast_mtrigger, cast_otrigger, cast_wtrigger
    from dbat.entities.character_utils import char_is_dead, send_to_char
    from dbat.entities.room_utils import room_flagged
    from dbat.net.messages import act, act_target
    from dbat.systems import magic as m

    if spellnum < 0 or spellnum >= SKILL_TABLE_SIZE:
        return 0
    sinfo = g.spell_info[spellnum]

    # Any of these scripts can purge the object or force the caster away.
    ovict_id = ovict.id if ovict is not None else 0
    if (
        not cast_wtrigger(g, caster, cvict, ovict, spellnum)
        or char_is_dead(caster)
        or (ovict is not None and find_obj(g, ovict_id) is None)
    ):
        return 0
    if not cast_otrigger(g, caster, ovict, spellnum):
        return 0
    if (
        not cast_mtrigger(g, caster, cvict, spellnum)
        or char_is_dead(caster)
        or (ovict is not None and find_obj(g, ovict_id) is None)
    ):
        return 0

    if (
        room_flagged(g, caster.in_room, room_flag.peaceful)
        and caster.admlevel < ADMLVL_IMPL
        and (sinfo.violent or sinfo.routines.test(mag_routine.damage))
    ):
        send_to_char(g, caster, "A flash of white light fills the room, dispelling your violent magic!\r\n")
        act(g, "White light from no particular source suddenly fills the room, then vanishes.", False, caster, None,
            None, act_target(act_to.room))  # fmt: skip
        return 0

    if sinfo.routines.test(mag_routine.nextstrike) and casttype != CAST_STRIKE:
        _mag_nextstrike(level, caster, spellnum)
        return 1
    if sinfo.routines.test(mag_routine.damage) and m.mag_damage(level, caster, cvict, spellnum) == -1:
        return -1  # Successful and target died, don't cast again.
    if sinfo.routines.test(mag_routine.affects):
        m.mag_affects(g, level, caster, cvict, spellnum)
    if sinfo.routines.test(mag_routine.unaffects):
        m.mag_unaffects(g, level, caster, cvict, spellnum)
    if sinfo.routines.test(mag_routine.points):
        m.mag_points(g, level, caster, cvict, spellnum)
    if sinfo.routines.test(mag_routine.alter_objs):
        m.mag_alter_objs(g, level, caster, ovict, spellnum)
    if sinfo.routines.test(mag_routine.groups):
        m.mag_groups(g, level, caster, spellnum)
    if sinfo.routines.test(mag_routine.masses):
        m.mag_masses(g, level, caster, spellnum)
    if sinfo.routines.test(mag_routine.areas):
        m.mag_areas(g, level, caster, spellnum)
    if sinfo.routines.test(mag_routine.creations):
        m.mag_creations(g, level, caster, spellnum)
    if sinfo.routines.test(mag_routine.manual):
        from dbat.systems import spells as sp

        manual = {SPELL_CHARM: sp.spell_charm, SPELL_CREATE_WATER: sp.spell_create_water,
                  SPELL_DETECT_POISON: sp.spell_detect_poison, SPELL_ENCHANT_WEAPON: sp.spell_enchant_weapon,
                  SPELL_IDENTIFY: sp.spell_identify, SPELL_LOCATE_OBJECT: sp.spell_locate_object,
                  SPELL_SUMMON: sp.spell_summon, SPELL_WORD_OF_RECALL: sp.spell_recall,
                  SPELL_TELEPORT: sp.spell_teleport, SPELL_PORTAL: sp.spell_portal,
                  ART_ABUNDANT_STEP: sp.art_abundant_step}  # fmt: skip
        spell = manual.get(spellnum)
        if spell is not None:
            spell(g, level, caster, cvict, ovict, arg)
    if sinfo.routines.test(mag_routine.affectsv):
        m.mag_affectsv(g, level, caster, cvict, spellnum)
    return 1


def skill_type(g: GameWorld, snum: int) -> flag_set[skill_kind]:
    return g.spell_info[snum].skilltype


def _set[E: flag_family](family: type[E], v: flag_set[E] | E | None) -> flag_set[E]:
    """A spello() argument as its flag_set: {} (None), one flag, or flags joined with |."""
    if v is None:
        return flag_set(family)
    if isinstance(v, flag_set):
        return v.copy()
    return flag_set(family, [v])


def _spello(g: GameWorld, spl: int, name: str, max_mana: int, min_mana: int, mana_change: int, minpos: int,
            targets: flag_set[spell_target] | spell_target | None, violent: bool,
            routines: flag_set[mag_routine] | mag_routine | None, save_flags: flag_set[mag_save] | mag_save | None,
            comp_flags: flag_set[mag_component] | mag_component | None, wearoff: str | None, cmspell_level: int,
            school: int, domain: int) -> None:  # fmt: skip
    """Assigns a spell on boot up."""
    s = g.spell_info[spl]
    for i in range(NUM_CLASSES):
        s.min_level[i] = g.config_info.play.level_cap
    for i in range(NUM_RACES):
        s.race_can_learn[i] = g.config_info.play.level_cap
    s.mana_max = max_mana
    s.mana_min = min_mana
    s.mana_change = mana_change
    s.ki_max = 0
    s.ki_min = 0
    s.ki_change = 0
    s.min_position = minpos
    s.targets = _set(spell_target, targets)
    s.violent = violent
    s.routines = _set(mag_routine, routines)
    s.name = name
    s.wear_off_msg = wearoff or ""
    s.skilltype = flag_set(skill_kind, [skill_kind.spell])
    s.flags = flag_set(skill_flag)
    s.save_flags = _set(mag_save, save_flags)
    s.comp_flags = _set(mag_component, comp_flags)
    s.spell_level = cmspell_level
    s.school = school
    s.domain = domain


def _unused_spell(g: GameWorld, spl: int) -> None:
    s = g.spell_info[spl]
    for i in range(NUM_CLASSES):
        s.min_level[i] = g.config_info.play.level_cap
        s.can_learn_skill[i] = SKLEARN_CROSSCLASS
    for i in range(NUM_RACES):
        s.race_can_learn[i] = SKLEARN_CROSSCLASS
    s.mana_max = 0
    s.mana_min = 0
    s.mana_change = 0
    s.ki_max = 0
    s.ki_min = 0
    s.ki_change = 0
    s.min_position = 0
    s.targets = flag_set(spell_target)
    s.violent = False
    s.routines = flag_set(mag_routine)
    s.name = unused_spellname
    s.skilltype = flag_set(skill_kind)
    s.flags = flag_set(skill_flag)
    s.save_flags = flag_set(mag_save)
    s.comp_flags = flag_set(mag_component)
    s.spell_level = 0
    s.school = 0
    s.domain = 0


def _skillo(g: GameWorld, skill: int, name: str, flags: flag_set[skill_flag] | skill_flag | None) -> None:
    _spello(g, skill, name, 0, 0, 0, 0, None, False, None, None, None, None, 0, 0, 0)
    g.spell_info[skill].skilltype = flag_set(skill_kind, [skill_kind.skill])
    g.spell_info[skill].flags = _set(skill_flag, flags)


def mag_assign_spells(g: GameWorld) -> None:
    # Do not change the loop below.
    for i in range(SKILL_TABLE_SIZE):
        _unused_spell(g, i)
    # Do not change the loop above.

    _spello(
        g,
        SPELL_ANIMATE_DEAD,
        "animate dead",
        35,
        10,
        3,
        POS_STANDING,
        spell_target.obj_room,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        3,
        SCHOOL_NECROMANCY,
        DOMAIN_DEATH,
    )
    _spello(
        g,
        SPELL_MAGE_ARMOR,
        "mage armor",
        30,
        15,
        3,
        POS_FIGHTING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "You feel less protected.",
        1,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_BLESS,
        "blessed",
        35,
        5,
        3,
        POS_STANDING,
        spell_target.char_room | spell_target.obj_inv,
        False,
        mag_routine.action_full | mag_routine.affects | mag_routine.alter_objs,
        None,
        None,
        "You feel less righteous.",
        1,
        SCHOOL_UNDEFINED,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SKILL_SPIRITCONTROL,
        "spirit control",
        35,
        5,
        3,
        POS_STANDING,
        spell_target.char_room | spell_target.obj_inv,
        False,
        mag_routine.action_full | mag_routine.affects | mag_routine.alter_objs,
        None,
        None,
        "You no longer have full control of your spirit.",
        1,
        SCHOOL_UNDEFINED,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_BLINDNESS,
        "blindness",
        35,
        25,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        False,
        mag_routine.action_full | mag_routine.affects,
        mag_save.fort | mag_save.none,
        None,
        "You feel a cloak of blindness dissolve.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SKILL_SOLARF,
        "blind",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "You are no longer blind!",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_BURNING_HANDS,
        "burning hands",
        30,
        10,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.reflex | mag_save.half,
        None,
        None,
        1,
        SCHOOL_TRANSMUTATION,
        DOMAIN_FIRE,
    )
    _spello(
        g,
        SPELL_CALL_LIGHTNING,
        "call lightning",
        40,
        25,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.reflex | mag_save.half,
        None,
        None,
        3,
        SCHOOL_UNDEFINED,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_INFLICT_CRITIC,
        "inflict critic",
        30,
        10,
        2,
        POS_FIGHTING,
        spell_target.char_room,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.will | mag_save.half,
        None,
        None,
        4,
        SCHOOL_UNDEFINED,
        DOMAIN_HEALING,
    )
    _spello(
        g,
        SPELL_INFLICT_LIGHT,
        "inflict light",
        30,
        10,
        2,
        POS_FIGHTING,
        spell_target.char_room,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.will | mag_save.half,
        None,
        None,
        1,
        SCHOOL_UNDEFINED,
        DOMAIN_HEALING,
    )
    _spello(
        g,
        SPELL_CHARM,
        "charm person",
        75,
        50,
        2,
        POS_FIGHTING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.manual,
        mag_save.will | mag_save.none,
        None,
        "You feel more self-confident.",
        1,
        SCHOOL_ENCHANTMENT,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_CHILL_TOUCH,
        "chill touch",
        30,
        10,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage | mag_routine.affects,
        mag_save.fort | mag_save.partial,
        None,
        "You feel your strength return.",
        1,
        SCHOOL_NECROMANCY,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_COLOR_SPRAY,
        "color spray",
        30,
        15,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.will | mag_save.none,
        None,
        None,
        1,
        SCHOOL_ILLUSION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_CONTROL_WEATHER,
        "control weather",
        75,
        25,
        5,
        POS_STANDING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        7,
        SCHOOL_TRANSMUTATION,
        DOMAIN_AIR,
    )
    _spello(
        g,
        SPELL_CREATE_FOOD,
        "create food",
        30,
        5,
        4,
        POS_STANDING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.creations,
        None,
        None,
        None,
        3,
        SCHOOL_UNDEFINED,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_CREATE_WATER,
        "create water",
        30,
        5,
        4,
        POS_STANDING,
        spell_target.obj_inv | spell_target.obj_equip,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_REMOVE_BLINDNESS,
        "remove blindness",
        30,
        5,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.unaffects,
        None,
        None,
        None,
        3,
        SCHOOL_UNDEFINED,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_CURE_CRITIC,
        "cure critic",
        30,
        10,
        2,
        POS_FIGHTING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.points,
        None,
        None,
        None,
        4,
        SCHOOL_UNDEFINED,
        DOMAIN_HEALING,
    )
    _spello(
        g,
        SPELL_CURE_LIGHT,
        "cure light",
        30,
        10,
        2,
        POS_FIGHTING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.points,
        None,
        None,
        None,
        1,
        SCHOOL_UNDEFINED,
        DOMAIN_HEALING,
    )
    _spello(
        g,
        SPELL_BESTOW_CURSE,
        "bestow curse",
        80,
        50,
        2,
        POS_FIGHTING,
        spell_target.char_room,
        True,
        mag_routine.affects,
        mag_save.will | mag_save.none,
        None,
        "You feel more optimistic.",
        8,
        SCHOOL_NECROMANCY,
        DOMAIN_DESTRUCTION,
    )
    _spello(
        g,
        SPELL_BANE,
        "bane",
        80,
        50,
        2,
        POS_FIGHTING,
        spell_target.char_room,
        True,
        mag_routine.affects,
        mag_save.will | mag_save.none,
        None,
        "You feel more optimistic.",
        8,
        SCHOOL_ENCHANTMENT,
        DOMAIN_CHARM,
    )
    _spello(
        g,
        SPELL_DETECT_ALIGN,
        "detect alignment",
        20,
        10,
        2,
        POS_STANDING,
        spell_target.char_room | spell_target.self_only,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "You feel less aware.",
        1,
        SCHOOL_DIVINATION,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_SEE_INVIS,
        "see invisibility",
        20,
        10,
        2,
        POS_STANDING,
        spell_target.char_room | spell_target.self_only,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "Your eyes stop tingling.",
        2,
        SCHOOL_DIVINATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_DETECT_MAGIC,
        "detect magic",
        20,
        10,
        2,
        POS_STANDING,
        spell_target.char_room | spell_target.self_only,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "The detect magic wears off.",
        0,
        SCHOOL_UNIVERSAL,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_DETECT_POISON,
        "detect poison",
        15,
        5,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.obj_inv | spell_target.obj_room,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        "The detect poison wears off.",
        0,
        SCHOOL_DIVINATION,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_DISPEL_EVIL,
        "dispel evil",
        40,
        25,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.will | mag_save.none,
        None,
        None,
        5,
        SCHOOL_UNDEFINED,
        DOMAIN_GOOD,
    )
    _spello(
        g,
        SPELL_DISPEL_GOOD,
        "dispel good",
        40,
        25,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.will | mag_save.none,
        None,
        None,
        5,
        SCHOOL_UNDEFINED,
        DOMAIN_EVIL,
    )
    _spello(
        g,
        SPELL_EARTHQUAKE,
        "earthquake",
        40,
        25,
        3,
        POS_FIGHTING,
        spell_target.ignore,
        True,
        mag_routine.action_full | mag_routine.areas,
        mag_save.reflex | mag_save.half,
        None,
        None,
        8,
        SCHOOL_UNDEFINED,
        DOMAIN_DESTRUCTION | DOMAIN_EARTH,
    )
    _spello(
        g,
        SPELL_ENCHANT_WEAPON,
        "enchant weapon",
        150,
        100,
        10,
        POS_STANDING,
        spell_target.obj_inv,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        9,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_ENERGY_DRAIN,
        "energy drain",
        40,
        25,
        1,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.damage | mag_routine.manual,
        mag_save.fort | mag_save.none,
        None,
        None,
        9,
        SCHOOL_NECROMANCY,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_GROUP_ARMOR,
        "group armor",
        50,
        30,
        2,
        POS_STANDING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.groups,
        None,
        None,
        None,
        5,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_FAERIE_FIRE,
        "faerie fire",
        20,
        10,
        2,
        POS_STANDING,
        spell_target.char_world | spell_target.not_self,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        1,
        SCHOOL_EVOCATION,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_FIREBALL,
        "fireball",
        40,
        30,
        2,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.reflex | mag_save.half,
        None,
        None,
        3,
        SCHOOL_EVOCATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_MASS_HEAL,
        "mass heal",
        80,
        60,
        5,
        POS_STANDING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.groups,
        None,
        None,
        None,
        6,
        SCHOOL_CONJURATION,
        DOMAIN_HEALING,
    )
    _spello(
        g,
        SPELL_HARM,
        "harm",
        75,
        45,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.fort | mag_save.none,
        None,
        None,
        6,
        SCHOOL_UNDEFINED,
        DOMAIN_DESTRUCTION,
    )
    _spello(
        g,
        SPELL_HEAL,
        "heal",
        60,
        40,
        3,
        POS_FIGHTING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.points | mag_routine.unaffects,
        None,
        None,
        None,
        6,
        SCHOOL_UNDEFINED,
        DOMAIN_HEALING,
    )
    _spello(
        g,
        SPELL_SENSU,
        "sensu",
        1,
        0,
        3,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.points,
        None,
        None,
        None,
        6,
        SCHOOL_DIVINATION,
        DOMAIN_HEALING,
    )
    _spello(
        g,
        SPELL_IDENTIFY,
        "identify",
        50,
        25,
        5,
        POS_STANDING,
        spell_target.obj_inv | spell_target.obj_room,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        2,
        SCHOOL_DIVINATION,
        DOMAIN_MAGIC,
    )
    _spello(
        g,
        SPELL_DARKVISION,
        "darkvision",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.self_only,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "Your night vision seems to fade.",
        2,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_INVISIBLE,
        "invisibility",
        35,
        25,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.obj_inv | spell_target.obj_room,
        False,
        mag_routine.action_full | mag_routine.affects | mag_routine.alter_objs,
        None,
        None,
        "You feel yourself exposed.",
        2,
        SCHOOL_ILLUSION,
        DOMAIN_TRICKERY,
    )
    _spello(
        g,
        SPELL_LIGHTNING_BOLT,
        "lightning bolt",
        30,
        15,
        1,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        mag_save.reflex | mag_save.half,
        None,
        None,
        3,
        SCHOOL_EVOCATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_LOCATE_OBJECT,
        "locate object",
        25,
        20,
        1,
        POS_STANDING,
        spell_target.obj_world,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        3,
        SCHOOL_DIVINATION,
        DOMAIN_TRAVEL,
    )
    _spello(
        g,
        SPELL_MAGIC_MISSILE,
        "magic missile",
        25,
        10,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        None,
        None,
        None,
        1,
        SCHOOL_EVOCATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_PARALYZE,
        "stone",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "Your body is no longer petrified.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SKILL_HASSHUKEN,
        "hasshuken",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "Your arms slow down.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SKILL_CURSE,
        "curse",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "You are no longer cursed!",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SKILL_MIGHT,
        "might",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "Your strength fades.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SKILL_PARALYZE,
        "paralyze",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "Your feel like you are able to move again.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SKILL_POISON,
        "poison",
        50,
        20,
        3,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self | spell_target.obj_inv,
        True,
        mag_routine.action_full | mag_routine.affects | mag_routine.alter_objs,
        mag_save.fort | mag_save.none,
        None,
        "You feel like you got over something.",
        4,
        SCHOOL_NECROMANCY,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SKILL_POISON,
        "dark metamorphosis",
        50,
        20,
        3,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self | spell_target.obj_inv,
        True,
        mag_routine.action_full | mag_routine.affects | mag_routine.alter_objs,
        mag_save.fort | mag_save.none,
        None,
        "Your dark metamorphosis fades.",
        4,
        SCHOOL_NECROMANCY,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SKILL_POISON,
        "healing glow",
        50,
        20,
        3,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self | spell_target.obj_inv,
        True,
        mag_routine.action_full | mag_routine.affects | mag_routine.alter_objs,
        mag_save.fort | mag_save.none,
        None,
        "Your healing glow fades.",
        4,
        SCHOOL_NECROMANCY,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SKILL_ENLIGHTEN,
        "enlighten",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "You feel less wise.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SKILL_GENIUS,
        "genius",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "You am dumb dumbner now.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SKILL_FLEX,
        "flex",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "You feel less agile.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_PORTAL,
        "portal",
        75,
        75,
        0,
        POS_STANDING,
        spell_target.char_world | spell_target.not_self,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        7,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_PROT_FROM_EVIL,
        "protection from evil",
        40,
        10,
        3,
        POS_STANDING,
        spell_target.char_room | spell_target.self_only,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "You feel less protected.",
        1,
        SCHOOL_ABJURATION,
        DOMAIN_GOOD,
    )
    _spello(
        g,
        SPELL_REMOVE_CURSE,
        "remove curse",
        45,
        25,
        5,
        POS_STANDING,
        spell_target.char_room | spell_target.obj_inv | spell_target.obj_equip,
        False,
        mag_routine.action_full | mag_routine.unaffects | mag_routine.alter_objs,
        None,
        None,
        None,
        3,
        SCHOOL_ABJURATION,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_NEUTRALIZE_POISON,
        "neutralize poison",
        40,
        8,
        4,
        POS_STANDING,
        spell_target.char_room | spell_target.obj_inv | spell_target.obj_room,
        False,
        mag_routine.action_full | mag_routine.unaffects | mag_routine.alter_objs,
        None,
        None,
        None,
        4,
        SCHOOL_CONJURATION,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_SANCTUARY,
        "sanctuary",
        110,
        85,
        5,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "The white aura around your body fades.",
        9,
        SCHOOL_UNDEFINED,
        DOMAIN_PROTECTION,
    )
    _spello(
        g,
        SPELL_SENSE_LIFE,
        "sense life",
        20,
        10,
        2,
        POS_STANDING,
        spell_target.char_room | spell_target.self_only,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "You feel less aware of your surroundings.",
        2,
        SCHOOL_DIVINATION,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_SHOCKING_GRASP,
        "shocking grasp",
        30,
        15,
        3,
        POS_FIGHTING,
        spell_target.char_room | spell_target.fight_vict,
        True,
        mag_routine.action_full | mag_routine.damage,
        None,
        None,
        None,
        1,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SLEEP,
        "sleep",
        40,
        25,
        5,
        POS_FIGHTING,
        spell_target.char_room,
        True,
        mag_routine.action_full | mag_routine.affects,
        mag_save.will | mag_save.none,
        None,
        "You feel like you can wake up again.",
        1,
        SCHOOL_ENCHANTMENT,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_HAYASA,
        "hayasa",
        40,
        25,
        5,
        POS_FIGHTING,
        spell_target.char_room,
        True,
        mag_routine.action_full | mag_routine.affects,
        mag_save.will | mag_save.none,
        None,
        "You feel your speed decrease as Hayasa fades.",
        1,
        SCHOOL_ENCHANTMENT,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SKILL_TSKIN,
        "tough skin",
        25,
        10,
        1,
        POS_STANDING,
        spell_target.char_room | spell_target.not_self,
        True,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        None,
        "Your skin isn't quite so thick anymore.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_BULL_STRENGTH,
        "bull strength",
        35,
        30,
        1,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "You feel weaker.",
        2,
        SCHOOL_TRANSMUTATION,
        DOMAIN_STRENGTH,
    )
    _spello(
        g,
        SPELL_SUMMON,
        "summon",
        75,
        50,
        3,
        POS_STANDING,
        spell_target.char_world | spell_target.not_self,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        7,
        SCHOOL_CONJURATION,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_TELEPORT,
        "teleport",
        75,
        50,
        3,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        5,
        SCHOOL_TRANSMUTATION,
        DOMAIN_TRAVEL,
    )
    _spello(
        g,
        SPELL_WATERWALK,
        "waterwalk",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        "Your feet seem less buoyant.",
        3,
        SCHOOL_UNDEFINED,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_WORD_OF_RECALL,
        "word of recall",
        20,
        10,
        2,
        POS_FIGHTING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.manual,
        None,
        None,
        None,
        6,
        SCHOOL_UNDEFINED,
        DOMAIN_UNIVERSAL,
    )
    _spello(
        g,
        SPELL_RESISTANCE,
        "resistance",
        40,
        20,
        0,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affectsv,
        None,
        mag_component.material | mag_component.somatic | mag_component.verbal | mag_component.divine_focus,
        None,
        0,
        SCHOOL_ABJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_ACID_SPLASH,
        "acid splash",
        40,
        20,
        0,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        mag_component.somatic | mag_component.verbal,
        None,
        0,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_DAZE,
        "daze",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.will | mag_save.none,
        mag_component.material | mag_component.somatic | mag_component.verbal,
        None,
        0,
        SCHOOL_ENCHANTMENT,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_FLARE,
        "flare",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affectsv,
        mag_save.fort | mag_save.none,
        mag_component.verbal,
        None,
        0,
        SCHOOL_EVOCATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_RAY_OF_FROST,
        "ray of frost",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        mag_component.somatic | mag_component.verbal,
        None,
        0,
        SCHOOL_EVOCATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_DISRUPT_UNDEAD,
        "disrupt undead",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        mag_component.somatic | mag_component.verbal,
        None,
        0,
        SCHOOL_NECROMANCY,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_I,
        "summon monster i",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        1,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_II,
        "summon monster ii",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        2,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_III,
        "summon monster iii",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        3,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_IV,
        "summon monster iv",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        4,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_V,
        "summon monster v",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        5,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_VI,
        "summon monster vi",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        6,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_VII,
        "summon monster vii",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        7,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_VIII,
        "summon monster viii",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        8,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SUMMON_MONSTER_IX,
        "summon monster ix",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.ignore,
        False,
        mag_routine.action_full | mag_routine.summons,
        None,
        None,
        None,
        9,
        SCHOOL_CONJURATION,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_FIRE_SHIELD,
        "fire shield",
        40,
        20,
        2,
        POS_FIGHTING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affectsv,
        None,
        None,
        None,
        4,
        SCHOOL_EVOCATION,
        DOMAIN_FIRE,
    )
    _spello(
        g,
        SPELL_ICE_STORM,
        "ice storm",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_SHOUT,
        "shout",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_FEAR,
        "fear",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_CLOUDKILL,
        "cloudkill",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_MAJOR_CREATION,
        "major creation",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_HOLD_MONSTER,
        "hold monster",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_CONE_OF_COLD,
        "cone of cold",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_ANIMAL_GROWTH,
        "animal growth",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_BALEFUL_POLYMORPH,
        "baleful polymorph",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_PASSWALL,
        "passwall",
        40,
        20,
        2,
        POS_STANDING,
        spell_target.char_room,
        False,
        mag_routine.action_full | mag_routine.affects,
        None,
        None,
        None,
        0,
        SCHOOL_UNDEFINED,
        DOMAIN_UNDEFINED,
    )
    _spello(
        g,
        SPELL_FIRE_BREATH,
        "fire breath",
        0,
        0,
        0,
        POS_SITTING,
        spell_target.ignore,
        True,
        None,
        None,
        None,
        None,
        0,
        0,
        0,
    )
    _spello(
        g,
        SPELL_GAS_BREATH,
        "gas breath",
        0,
        0,
        0,
        POS_SITTING,
        spell_target.ignore,
        True,
        None,
        None,
        None,
        None,
        0,
        0,
        0,
    )
    _spello(
        g,
        SPELL_FROST_BREATH,
        "frost breath",
        0,
        0,
        0,
        POS_SITTING,
        spell_target.ignore,
        True,
        None,
        None,
        None,
        None,
        0,
        0,
        0,
    )
    _spello(
        g,
        SPELL_ACID_BREATH,
        "acid breath",
        0,
        0,
        0,
        POS_SITTING,
        spell_target.ignore,
        True,
        None,
        None,
        None,
        None,
        0,
        0,
        0,
    )
    _spello(
        g,
        SPELL_LIGHTNING_BREATH,
        "lightning breath",
        0,
        0,
        0,
        POS_SITTING,
        spell_target.ignore,
        True,
        None,
        None,
        None,
        None,
        0,
        0,
        0,
    )
    _spello(
        g,
        SPELL_DG_AFFECT,
        "Script-inflicted",
        0,
        0,
        0,
        POS_SITTING,
        spell_target.ignore,
        True,
        None,
        None,
        None,
        None,
        0,
        0,
        0,
    )
    _skillo(g, SKILL_FLEX, "flex", skill_flag.chamod | skill_flag.needtrain)
    _skillo(g, SKILL_GENIUS, "genius", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_ENLIGHTEN, "enlighten", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_TSKIN, "tough skin", skill_flag.strmod | skill_flag.armorall)
    _skillo(g, SKILL_KAIOKEN, "kaioken", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_BLESS, "bless", skill_flag.wismod | skill_flag.needtrain)
    _skillo(g, SKILL_CURSE, "curse", skill_flag.wismod | skill_flag.needtrain)
    _skillo(g, SKILL_POISON, "poison", skill_flag.wismod | skill_flag.needtrain)
    _skillo(g, SKILL_VIGOR, "vigor", skill_flag.wismod | skill_flag.needtrain)
    _skillo(g, SKILL_POSE, "special pose", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_HASSHUKEN, "hasshuken", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_GARDENING, "gardening", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_EXTRACT, "extract", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_RUNIC, "runic", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_COMMUNE, "commune", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SOLARF, "solar flare", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_MIGHT, "might", skill_flag.strmod | skill_flag.needtrain)
    _skillo(g, SKILL_BALANCE, "balance", skill_flag.dexmod | skill_flag.armorall)
    _skillo(g, SKILL_BUILD, "build", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_CONCENTRATION, "concentration", skill_flag.conmod)
    _skillo(g, SKILL_SPOT, "spot", skill_flag.wismod)
    _skillo(g, SKILL_FIRST_AID, "first aid", skill_flag.wismod | skill_flag.needtrain)
    _skillo(g, SKILL_DISGUISE, "disguise", skill_flag.chamod)
    _skillo(g, SKILL_ESCAPE_ARTIST, "escape", skill_flag.dexmod | skill_flag.armorall)
    _skillo(g, SKILL_APPRAISE, "appraise", skill_flag.intmod)
    _skillo(g, SKILL_HEAL, "heal", skill_flag.wismod | skill_flag.armorbad)
    _skillo(g, SKILL_FORGERY, "forgery", skill_flag.intmod)
    _skillo(g, SKILL_HIDE, "hide", skill_flag.dexmod | skill_flag.armorall)
    _skillo(g, SKILL_LISTEN, "listen", skill_flag.wismod)
    _skillo(g, SKILL_EAVESDROP, "eavesdrop", skill_flag.intmod)
    _skillo(g, SKILL_CURE, "cure poison", skill_flag.wismod | skill_flag.needtrain)
    _skillo(g, SKILL_OPEN_LOCK, "open lock", skill_flag.dexmod | skill_flag.needtrain | skill_flag.armorbad)
    _skillo(g, SKILL_REGENERATE, "regenerate", skill_flag.conmod | skill_flag.needtrain)
    _skillo(g, SKILL_KEEN, "keen sight", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SEARCH, "search", skill_flag.intmod)
    _skillo(g, SKILL_MOVE_SILENTLY, "move silently", skill_flag.dexmod | skill_flag.armorall)
    _skillo(g, SKILL_ABSORB, "absorb", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SLEIGHT_OF_HAND, "sleight of hand", skill_flag.dexmod | skill_flag.armorall)
    _skillo(g, SKILL_INGEST, "ingest", skill_flag.strmod | skill_flag.needtrain)
    _skillo(g, SKILL_REPAIR, "fix", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SENSE, "sense", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SURVIVAL, "survival", skill_flag.wismod | skill_flag.needtrain)
    _skillo(g, SKILL_YOIK, "yoikominminken", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_CREATE, "create", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SPIT, "stone spit", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_POTENTIAL, "potential release", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_TELEPATHY, "telepathy", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_FOCUS, "focus", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_INSTANTT, "instant transmission", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_SWORD, "sword", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_DAGGER, "dagger", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_CLUB, "club", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SPEAR, "spear", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_GUN, "gun", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_BRAWL, "brawl", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_DODGE, "dodge", skill_flag.chamod | skill_flag.needtrain)
    _skillo(g, SKILL_PARRY, "parry", skill_flag.dexmod | skill_flag.needtrain)
    _skillo(g, SKILL_BLOCK, "block", skill_flag.dexmod | skill_flag.needtrain)
    _skillo(g, SKILL_ZANZOKEN, "zanzoken", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_BARRIER, "barrier", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_THROW, "throw", skill_flag.dexmod | skill_flag.needtrain)
    _skillo(g, SKILL_PUNCH, "punch", skill_flag.strmod | skill_flag.needtrain)
    _skillo(g, SKILL_KICK, "kick", skill_flag.strmod | skill_flag.needtrain)
    _skillo(g, SKILL_ELBOW, "elbow", skill_flag.strmod | skill_flag.needtrain)
    _skillo(g, SKILL_KNEE, "knee", skill_flag.strmod | skill_flag.needtrain)
    _skillo(g, SKILL_ROUNDHOUSE, "roundhouse", skill_flag.strmod | skill_flag.needtrain)
    _skillo(g, SKILL_UPPERCUT, "uppercut", skill_flag.strmod | skill_flag.needtrain)
    _skillo(g, SKILL_SLAM, "slam", skill_flag.strmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_HEELDROP, "heeldrop", skill_flag.strmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_KIBALL, "kiball", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_KIBLAST, "kiblast", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_BEAM, "beam", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_TSUIHIDAN, "tsuihidan", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SHOGEKIHA, "shogekiha", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_RENZO, "renzokou energy dan", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_MASENKO, "masenko", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_DODONPA, "dodonpa", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_GALIKGUN, "galik gun", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_KAMEHAMEHA, "kamehameha", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_DEATHBEAM, "deathbeam", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_ERASER, "eraser cannon", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_TSLASH, "twin slash", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_PSYBLAST, "psychic blast", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_HONOO, "honoo", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_DUALBEAM, "dual beam", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_ROGAFUFUKEN, "rogafufuken", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_BAKUHATSUHA, "bakuhatsuha", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_KIENZAN, "kienzan", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_TRIBEAM, "tribeam", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_SBC, "special beam cannon", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_FINALFLASH, "final flash", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_CRUSHER, "crusher ball", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_DDSLASH, "darkness dragon slash", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_PBARRAGE, "psychic barrage", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_HELLFLASH, "hell flash", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_HELLSPEAR, "hell spear blast", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_KAKUSANHA, "kakusanha", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_SCATTER, "scatter shot", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_BIGBANG, "big bang", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_PSLASH, "phoenix slash", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_DEATHBALL, "deathball", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_SPIRITBALL, "spirit ball", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_GENKIDAMA, "genki dama", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier5)
    _skillo(g, SKILL_GENOCIDE, "genocide", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier5)
    _skillo(g, SKILL_DUALWIELD, "dual wield", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_TWOHAND, "twohand", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_STYLE, "fighting arts", skill_flag.intmod)
    _skillo(g, SKILL_KURA, "kuraiiro seiki", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_TAILWHIP, "tailwhip", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier1)
    _skillo(g, SKILL_KOUSENGAN, "kousengan", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier1)
    _skillo(g, SKILL_TAISHA, "taisha reiki", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_PARALYZE, "paralyze", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_INFUSE, "infuse", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_ROLL, "roll", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_TRIP, "trip", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_GRAPPLE, "grapple", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_WSPIKE, "water spikes", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_SELFD, "self destruct", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_SPIRAL, "spiral comet", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_BREAKER, "star breaker", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_MIMIC, "mimic", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_WRAZOR, "water razor", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_KOTEIRU, "koteiru bakuha", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_DIMIZU, "dimizu toride", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_HYOGA_KABE, "hyoga kabe", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_WELLSPRING, "wellspring", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_AQUA_BARRIER, "aqua barrier", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_WARP, "warp pool", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_HSPIRAL, "hell spiral", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_ARMOR, "nanite armor", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_FIRESHIELD, "fireshield", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_COOKING, "cooking", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_SEISHOU, "seishou enko", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier2)
    _skillo(g, SKILL_SILK, "silk", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_BASH, "bash", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_HEADBUTT, "headbutt", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_ENSNARE, "ensnare", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_STARNOVA, "starnova", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_MALICE, "malice breaker", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_ZEN, "zen blade strike", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier3)
    _skillo(g, SKILL_SUNDER, "sundering force", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_WITHER, "wither", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_METAMORPH, "dark metamorphosis", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_HAYASA, "hayasa", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_ENERGIZE, "energize throwing", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_PURSUIT, "pursuit", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_HEALGLOW, "healing glow", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_HANDLING, "handling", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_MYSTICMUSIC, "mystic music", skill_flag.intmod | skill_flag.needtrain)
    _skillo(g, SKILL_LIGHTGRENADE, "light grenade", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_MULTIFORM, "multiform", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier1)
    _skillo(g, SKILL_SPIRITCONTROL, "spirit control", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier1)
    _skillo(g, SKILL_BALEFIRE, "balefire", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier4)
    _skillo(g, SKILL_BLESSEDHAMMER, "blessed hammer", skill_flag.intmod | skill_flag.needtrain | skill_flag.tier1)


def mag_objectmagic(g: GameWorld, ch: char_data, obj: obj_data, argument: str) -> None:
    """The entry-point for all magic items: called by the 'quaff', 'use', 'recite', etc. routines.

    For reference, object values 0-3:
    staff  - [0] level  [1] max charges  [2] num charges  [3] spell num
    wand   - [0] level  [1] max charges  [2] num charges  [3] spell num
    scroll - [0] level  [1] spell num    [2] spell num    [3] spell num
    potion - [0] level  [1] spell num    [2] spell num    [3] spell num

    Staves and wands will default to level 14 if the level is not specified; the DikuMUD format did not specify staff
    and wand levels in the world files (this is a CircleMUD enhancement)."""
    arg, _ = take_arg(argument)
    k, tch, tobj = generic_find(
        g, arg, find_flag.char_room | find_flag.obj_inv | find_flag.obj_room | find_flag.obj_equip, ch
    )
    kind = obj_get_type_flag(obj)

    if kind == ITEM_STAFF:
        act(g, "You tap $p three times on the ground.", False, ch, obj, None, act_target(act_to.actor))
        if obj_get_action_description(obj):
            act(g, obj_get_action_description(obj), False, ch, obj, None, act_target(act_to.room))
        else:
            act(g, "$n taps $p three times on the ground.", False, ch, obj, None, act_target(act_to.room))

        if obj_get_value(obj, VAL_STAFF_CHARGES) <= 0:
            send_to_char(g, ch, "It seems powerless.\r\n")
            act(g, "Nothing seems to happen.", False, ch, obj, None, act_target(act_to.room))
        else:
            obj_set_value(obj, VAL_STAFF_CHARGES, obj_get_value(obj, VAL_STAFF_CHARGES) - 1)
            char_aff_set(ch, aff_flag.nextnoaction, True)
            # Level to cast spell at.
            level = obj_get_value(obj, VAL_STAFF_LEVEL) or DEFAULT_STAFF_LVL
            # Problem : Area/mass spells on staves can cause crashes.
            # Solution: Remove the special nature of area/mass spells on staves.
            # Problem : People like that behavior.
            # Solution: We special case the area/mass spells here.
            if spell_has_routine(g, obj_get_value(obj, VAL_STAFF_SPELL), mag_routine.masses | mag_routine.areas):
                i = sum(1 for _ in room_people(g, char_get_in_room(ch)))
                while i > 0:
                    i -= 1
                    call_magic(g, ch, None, None, obj_get_value(obj, VAL_STAFF_SPELL), level, CAST_STAFF)
            else:
                for vict in room_people(g, char_get_in_room(ch)):
                    if ch is not vict:
                        call_magic(g, ch, vict, None, obj_get_value(obj, VAL_STAFF_SPELL), level, CAST_STAFF)
    elif kind == ITEM_WAND:
        if k == find_flag.char_room:
            if tch is ch:
                act(g, "You point $p at yourself.", False, ch, obj, None, act_target(act_to.actor))
                act(g, "$n points $p at $mself.", False, ch, obj, None, act_target(act_to.room))
            else:
                act(g, "You point $p at $N.", False, ch, obj, tch, act_target(act_to.actor))
                if obj_get_action_description(obj):
                    act(g, obj_get_action_description(obj), False, ch, obj, tch, act_target(act_to.room))
                else:
                    act(g, "$n points $p at $N.", True, ch, obj, tch, act_target(act_to.room))
        elif tobj is not None:
            act(g, "You point $p at $P.", False, ch, obj, tobj, act_target(act_to.actor))
            if obj_get_action_description(obj):
                act(g, obj_get_action_description(obj), False, ch, obj, tobj, act_target(act_to.room))
            else:
                act(g, "$n points $p at $P.", True, ch, obj, tobj, act_target(act_to.room))
        elif g.spell_info[obj_get_value(obj, VAL_WAND_SPELL)].routines.intersects(
            mag_routine.areas | mag_routine.masses
        ):
            # Wands with area spells don't need to be pointed.
            act(g, "You point $p outward.", False, ch, obj, None, act_target(act_to.actor))
            act(g, "$n points $p outward.", True, ch, obj, None, act_target(act_to.room))
        else:
            act(g, "At what should $p be pointed?", False, ch, obj, None, act_target(act_to.actor))
            return

        if obj_get_value(obj, VAL_WAND_CHARGES) <= 0:
            send_to_char(g, ch, "It seems powerless.\r\n")
            act(g, "Nothing seems to happen.", False, ch, obj, None, act_target(act_to.room))
            return
        obj_set_value(obj, VAL_WAND_CHARGES, obj_get_value(obj, VAL_WAND_CHARGES) - 1)
        char_aff_set(ch, aff_flag.nextnoaction, True)
        if obj_get_value(obj, VAL_WAND_LEVEL):
            call_magic(g, ch, tch, tobj, obj_get_value(obj, VAL_WAND_SPELL), obj_get_value(obj, VAL_WAND_LEVEL),
                       CAST_WAND)  # fmt: skip
        else:
            call_magic(g, ch, tch, tobj, obj_get_value(obj, VAL_WAND_SPELL), DEFAULT_WAND_LVL, CAST_WAND)
    elif kind == ITEM_SCROLL:
        if arg:
            if k is None:
                act(g, "There is nothing to here to affect with $p.", False, ch, obj, None, act_target(act_to.actor))
                return
        else:
            tch = ch

        act(g, "You recite $p which dissolves.", True, ch, obj, None, act_target(act_to.actor))
        if obj_get_action_description(obj):
            act(g, obj_get_action_description(obj), False, ch, obj, tch, act_target(act_to.room))
        else:
            act(g, "$n recites $p.", False, ch, obj, None, act_target(act_to.room))

        char_aff_set(ch, aff_flag.nextnoaction, True)
        for i in range(1, 4):
            if call_magic(g, ch, tch, tobj, obj_get_value(obj, i), obj_get_value(obj, VAL_SCROLL_LEVEL),
                          CAST_SCROLL) <= 0:  # fmt: skip
                break
        extract_obj(g, obj)
    elif kind == ITEM_POTION:
        if not consume_otrigger(g, obj, ch, consume_cmd.quaff):  # check trigger
            return

        act(g, "You swallow $p.", False, ch, obj, None, act_target(act_to.actor))
        if obj_get_action_description(obj):
            act(g, obj_get_action_description(obj), False, ch, obj, None, act_target(act_to.room))
        else:
            act(g, "$n swallows $p.", True, ch, obj, None, act_target(act_to.room))

        char_aff_set(ch, aff_flag.nextnoaction, True)
        for i in range(1, 4):
            if call_magic(g, ch, ch, None, obj_get_value(obj, i), obj_get_value(obj, VAL_POTION_LEVEL),
                          CAST_POTION) <= 0:  # fmt: skip
                break
        extract_obj(g, obj)
    else:
        mud_log(str_format("SYSERR: Unknown object_type {:d} in mag_objectmagic.", kind))


def spell_has_routine(g: GameWorld, spellnum: int, routines: flag_set[mag_routine]) -> bool:
    return g.spell_info[spellnum].routines.intersects(routines)
