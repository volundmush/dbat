"""The spells' routines, as libs/dbat/src/systems/magic.cpp: affect_update() wearing spells off, and each routine
call_magic() runs (mag_affects(), mag_points() and the rest)."""

# ruff: noqa: SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    APPLY_AC,
    APPLY_ACCURACY,
    APPLY_ALLSAVES,
    APPLY_NONE,
    APPLY_STR,
    APPLY_WILL,
    ART_EMPTY_BODY,
    ART_QUIVERING_PALM,
    ART_STUNNING_FIST,
    ART_WHOLENESS_OF_BODY,
    HUNGER,
    ITEM_DRINKCON,
    ITEM_FOOD,
    ITEM_FOUNTAIN,
    ITEM_WEAPON,
    POS_SLEEPING,
    SPELL_BANE,
    SPELL_BESTOW_CURSE,
    SPELL_BLESS,
    SPELL_BLINDNESS,
    SPELL_BULL_STRENGTH,
    SPELL_CHILL_TOUCH,
    SPELL_CREATE_FOOD,
    SPELL_CURE_CRITIC,
    SPELL_CURE_LIGHT,
    SPELL_DARKVISION,
    SPELL_DAZE,
    SPELL_DETECT_ALIGN,
    SPELL_DETECT_MAGIC,
    SPELL_EARTHQUAKE,
    SPELL_FAERIE_FIRE,
    SPELL_FIRE_SHIELD,
    SPELL_FLARE,
    SPELL_GROUP_ARMOR,
    SPELL_GROUP_RECALL,
    SPELL_HAYASA,
    SPELL_HEAL,
    SPELL_INVISIBLE,
    SPELL_MAGE_ARMOR,
    SPELL_MASS_HEAL,
    SPELL_NEUTRALIZE_POISON,
    SPELL_PARALYZE,
    SPELL_POISON,
    SPELL_PROT_FROM_EVIL,
    SPELL_REMOVE_BLINDNESS,
    SPELL_REMOVE_CURSE,
    SPELL_RESISTANCE,
    SPELL_SANCTUARY,
    SPELL_SEE_INVIS,
    SPELL_SENSE_LIFE,
    SPELL_SENSU,
    SPELL_SLEEP,
    SPELL_STONESKIN,
    SPELL_SUMMON_MONSTER_I,
    SPELL_SUMMON_MONSTER_II,
    SPELL_SUMMON_MONSTER_III,
    SPELL_SUMMON_MONSTER_IV,
    SPELL_SUMMON_MONSTER_IX,
    SPELL_SUMMON_MONSTER_V,
    SPELL_SUMMON_MONSTER_VI,
    SPELL_SUMMON_MONSTER_VII,
    SPELL_SUMMON_MONSTER_VIII,
    SPELL_WATERWALK,
    VAL_FOOD_POISON,
    VAL_WEAPON_DAMSIZE,
    act_to,
    admin_flag,
    aff_flag,
    extra_flag,
    mag_save,
    mob_flag,
)
from dbat.dg.dg_triggers import load_otrigger
from dbat.entities.accessors import (
    char_affects,
    char_get_aff_abils_intel,
    char_get_conditions,
    char_get_in_room,
    char_get_master,
    char_get_position,
    char_get_race_level,
    char_get_speedboost,
    char_set_conditions,
    char_set_position,
    char_set_speedboost,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
    obj_set_value,
)
from dbat.entities.affect import affect_from_char, affect_join, affect_remove, affected_by_spell
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_aff_flagged,
    char_get_ki,
    char_get_level,
    char_is_npc,
    char_mob_flagged,
    char_set_ki,
    getCurPL,
    getEffMaxPL,
    restore,
    send_to_char,
)
from dbat.entities.iterate import char_followers, each_affected, room_people
from dbat.entities.object_utils import obj_extra_flagged, obj_extra_set
from dbat.entities.objects import add_unique_id, read_object
from dbat.entities.relocate import obj_to_char
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, affected_type, char_data, obj_data, obj_vnum
from dbat.systems.fight import update_pos
from dbat.util.cint import cdiv, int32, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import dice, rand_number

__all__ = [
    "affect_update",
    "mag_affects",
    "mag_affectsv",
    "mag_alter_objs",
    "mag_areas",
    "mag_creations",
    "mag_damage",
    "mag_groups",
    "mag_masses",
    "mag_newsaves",
    "mag_points",
    "mag_unaffects",
]

MAX_SPELL_AFFECTS = 5  # change if more needed


def affect_update(g: GameWorld) -> None:
    """Called from the heartbeat (causes spells to wear off)."""
    for i in each_affected(g):
        affects = list(char_affects(i))  # only the one at hand is removed, so what follows it stays as listed
        for n, af in enumerate(affects):
            next_ = affects[n + 1] if n + 1 < len(affects) else None
            if af.duration >= 1:
                af.duration -= 1
            elif af.duration == 0:
                if af.type > 0 and (next_ is None or next_.type != af.type or next_.duration > 0):
                    if g.spell_info[af.type].wear_off_msg:
                        send_to_char(g, i, str_format("{}\r\n", g.spell_info[af.type].wear_off_msg))
                    if char_get_speedboost(i) > 0 and af.type == SPELL_HAYASA:
                        char_set_speedboost(i, 0)
                affect_remove(g, i, af)


def mag_newsaves(ch: char_data, victim: char_data, spellnum: int, level: int, cast_stat: int) -> bool:
    return False


def mag_damage(level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> int:
    """Every spell that does damage comes through here. -1 = dead, otherwise the amount of damage done."""
    return 0


def _new_affects(spellnum: int) -> list[affected_type]:
    return [
        affected_type(type=spellnum, bitvector=aff_flag.dontuse, modifier=0, location=APPLY_NONE)
        for _ in range(MAX_SPELL_AFFECTS)
    ]


def _saved(g: GameWorld, level: int, ch: char_data, victim: char_data, spellnum: int) -> bool:
    if mag_newsaves(ch, victim, spellnum, level, char_get_aff_abils_intel(ch)):
        if g.spell_info[spellnum].save_flags.intersects(mag_save.partial | mag_save.none):
            send_to_char(g, victim, "@g*save*@y You avoid any lasting affects.@n\r\n")
            return True
    return False


def _refused(
    g: GameWorld, ch: char_data, victim: char_data, spellnum: int, af: list[affected_type], accum: bool
) -> bool:
    # If this is a mob that has this affect set in its mob file, do not perform the affect. This prevents people from
    # un-sancting mobs by sancting them and waiting for it to fade, for example.
    if char_is_npc(victim) and not affected_by_spell(victim, spellnum):
        for a in af:
            if char_aff_flagged(victim, a.bitvector):
                send_to_char(g, ch, g.config_info.play.NOEFFECT)
                return True
    # If the victim is already affected by this spell, and the spell does not have an accumulative effect, then fail
    # the spell.
    if affected_by_spell(victim, spellnum) and not accum:
        send_to_char(g, ch, g.config_info.play.NOEFFECT)
        return True
    return False


def mag_affects(g: GameWorld, level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> None:
    """Every spell that does an affect comes through here. This determines the effect, whether it is added or
    replacement, whether it is legal or not, etc."""
    accum_affect = False
    accum_duration = False
    to_vict = ""
    to_room = ""

    if victim is None or ch is None:
        return
    af = _new_affects(spellnum)
    if _saved(g, level, ch, victim, spellnum):
        return

    if spellnum == SPELL_CHILL_TOUCH:
        af[0].location = APPLY_STR
        af[0].duration = 24
        af[0].modifier = -1
        accum_duration = True
        to_vict = "You feel your strength wither!"
    elif spellnum == SPELL_MAGE_ARMOR:
        af[0].location = APPLY_AC
        af[0].modifier = 40
        af[0].duration = 1 * char_get_level(ch)
        accum_duration = False
        to_vict = "You feel someone protecting you."
    elif spellnum == SPELL_BLESS:
        af[0].location = APPLY_ACCURACY
        af[0].modifier = 2
        af[0].duration = 6
        af[1].location = APPLY_WILL
        af[1].modifier = 1
        af[1].duration = 6
        accum_duration = True
        to_vict = "You feel righteous."
    elif spellnum == SPELL_BLINDNESS:
        if char_mob_flagged(victim, mob_flag.noblind):
            send_to_char(g, ch, "You fail.\r\n")
            return
        af[0].location = APPLY_ACCURACY
        af[0].modifier = -4
        af[0].duration = 2
        af[0].bitvector = aff_flag.blind
        af[1].location = APPLY_AC
        af[1].modifier = -4
        af[1].duration = 2
        af[1].bitvector = aff_flag.blind
        to_room = "$n seems to be blinded!"
        to_vict = "You have been blinded!"
    elif spellnum == SPELL_BANE:
        af[0].location = APPLY_ACCURACY
        af[0].duration = 1 + cdiv(level, 2)
        af[0].modifier = -1
        af[0].bitvector = aff_flag.curse
        af[1].location = APPLY_WILL
        af[1].duration = 1 + cdiv(level, 2)
        af[1].modifier = -1
        af[1].bitvector = aff_flag.curse
        accum_duration = True
        accum_affect = True
        to_room = "$n briefly glows red!"
        to_vict = "You feel very uncomfortable."
    elif spellnum == SPELL_BESTOW_CURSE:
        af[0].location = APPLY_STR
        af[0].duration = -1
        af[0].modifier = -6
        af[0].bitvector = aff_flag.curse
        af[1].location = APPLY_ACCURACY
        af[1].duration = -1
        af[1].modifier = -4
        af[1].bitvector = aff_flag.curse
        accum_duration = False
        accum_affect = False
        to_room = "$n briefly glows red!"
        to_vict = "You feel very uncomfortable."
    elif spellnum == SPELL_DETECT_ALIGN:
        af[0].duration = 12 + level
        af[0].bitvector = aff_flag.detect_align
        accum_duration = True
        to_vict = "Your eyes tingle."
    elif spellnum == SPELL_SEE_INVIS:
        af[0].duration = 12 + level
        af[0].bitvector = aff_flag.detect_invis
        accum_duration = True
        to_vict = "Your eyes tingle."
    elif spellnum == SPELL_DETECT_MAGIC:
        af[0].duration = 12 + level
        af[0].bitvector = aff_flag.detect_magic
        accum_duration = True
        to_vict = "Your eyes tingle."
    elif spellnum == SPELL_FAERIE_FIRE:
        af[0].location = APPLY_AC
        af[0].modifier = -1  # should make target easier to hit
        af[0].duration = 3
        accum_duration = False
        to_vict = "Your body flickers with a purplish light."
        to_room = "$n's body flickers with with a purplish light."
    elif spellnum == SPELL_DARKVISION:
        af[0].duration = 12 + level
        af[0].bitvector = aff_flag.infravision
        accum_duration = True
        to_vict = "Your eyes glow red."
        to_room = "$n's eyes glow red."
    elif spellnum == SPELL_INVISIBLE:
        af[0].duration = 12 + cdiv(level, 4)
        af[0].modifier = 4
        af[0].location = APPLY_AC
        af[0].bitvector = aff_flag.invisible
        accum_duration = True
        to_vict = "You vanish."
        to_room = "$n slowly fades out of existence."
    elif spellnum == SPELL_POISON:
        af[0].location = APPLY_STR
        af[0].duration = level
        af[0].modifier = -2
        af[0].bitvector = aff_flag.poison
        to_vict = "You feel very sick."
        to_room = "$n gets violently ill!"
    elif spellnum == SPELL_PROT_FROM_EVIL:
        af[0].duration = 24
        af[0].bitvector = aff_flag.protect_good
        accum_duration = True
        to_vict = "You feel invulnerable!"
    elif spellnum == SPELL_SANCTUARY:
        af[0].duration = 4
        af[0].bitvector = aff_flag.sanctuary
        accum_duration = True
        to_vict = "A white aura momentarily surrounds you."
        to_room = "$n is surrounded by a white aura."
    elif spellnum in (SPELL_SLEEP, SPELL_HAYASA):
        if not g.config_info.play.pk_allowed and not char_is_npc(ch) and not char_is_npc(victim):
            return
        if char_mob_flagged(victim, mob_flag.nosleep):
            return
        af[0].duration = 4 + cdiv(level, 4)
        af[0].bitvector = aff_flag.sleep
        if char_get_position(victim) > POS_SLEEPING:
            send_to_char(g, victim, "You feel very sleepy...  Zzzz......\r\n")
            act(g, "$n goes to sleep.", True, victim, None, None, act_target(act_to.room))
            char_set_position(victim, POS_SLEEPING)
    elif spellnum == SPELL_BULL_STRENGTH:
        af[0].location = APPLY_STR
        af[0].duration = level
        af[0].modifier = 1 + rand_number(g, 1, 4)
        accum_duration = False
        accum_affect = False
        to_vict = "You feel stronger!"
    elif spellnum == SPELL_SENSE_LIFE:
        to_vict = "Your feel your awareness improve."
        af[0].duration = level
        af[0].bitvector = aff_flag.sense_life
        accum_duration = True
    elif spellnum == SPELL_WATERWALK:
        af[0].duration = 24
        af[0].bitvector = aff_flag.waterwalk
        accum_duration = True
        to_vict = "You feel webbing between your toes."
    elif spellnum == SPELL_STONESKIN:
        af[0].duration = 1 * char_get_level(ch)
        accum_duration = False
        to_vict = "Your skin hardens into stone!"

    if _refused(g, ch, victim, spellnum, af, accum_duration or accum_affect):
        return

    for a in af:
        if a.bitvector != aff_flag.dontuse or a.location != APPLY_NONE:
            affect_join(g, victim, a, accum_duration, False, accum_affect, False)

    if to_vict:
        act(g, to_vict, False, victim, None, ch, act_target(act_to.actor))
    if to_room:
        act(g, to_room, True, victim, None, ch, act_target(act_to.room))


def _perform_mag_groups(g: GameWorld, level: int, ch: char_data, tch: char_data, spellnum: int) -> None:
    """Provides services to mag_groups(): the one to change to add new group spells."""
    from dbat.systems.spells import spell_recall

    if spellnum == SPELL_MASS_HEAL:
        mag_points(g, level, ch, tch, SPELL_HEAL)
    elif spellnum == SPELL_GROUP_ARMOR:
        mag_affects(g, level, ch, tch, SPELL_MAGE_ARMOR)
    elif spellnum == SPELL_GROUP_RECALL:
        spell_recall(g, level, ch, tch, None, "")


def mag_groups(g: GameWorld, level: int, ch: char_data | None, spellnum: int) -> None:
    """Group spells affect everyone grouped with the caster who is in the room, caster last."""
    if ch is None:
        return
    if not char_aff_flagged(ch, aff_flag.group):
        return
    k = char_get_master(g, ch) or ch
    for tch in char_followers(g, k):
        if char_get_in_room(tch) != char_get_in_room(ch):
            continue
        if not char_aff_flagged(tch, aff_flag.group):
            continue
        if ch is tch:
            continue
        _perform_mag_groups(g, level, ch, tch, spellnum)
    if k is not ch and char_aff_flagged(k, aff_flag.group):
        _perform_mag_groups(g, level, ch, k, spellnum)
    _perform_mag_groups(g, level, ch, ch, spellnum)


def mag_masses(g: GameWorld, level: int, ch: char_data | None, spellnum: int) -> None:
    """Mass spells affect every creature in the room except the caster. No spells of this class currently
    implemented."""
    for tch in room_people(g, char_get_in_room(nn(ch))):
        if tch is ch:
            continue


def mag_areas(g: GameWorld, level: int, ch: char_data | None, spellnum: int) -> None:
    """Every spell that affects an area (room) runs through here."""
    to_char = ""
    to_room = ""
    if ch is None:
        return
    if spellnum == SPELL_EARTHQUAKE:
        to_char = "You gesture and the earth begins to shake all around you!"
        to_room = "$n gracefully gestures and the earth begins to shake violently!"
    if to_char:
        act(g, to_char, False, ch, None, None, act_target(act_to.actor))
    if to_room:
        act(g, to_room, False, ch, None, None, act_target(act_to.room))

    for tch in room_people(g, char_get_in_room(ch)):
        # The skips: 1: the caster, 2: immortals, 3: if no pk on this mud, skips over all players, 4: pets (charmed
        # NPCs)
        if tch is ch:
            continue
        if char_adm_flagged(tch, admin_flag.nodamage):
            continue
        if not g.config_info.play.pk_allowed and not char_is_npc(ch) and not char_is_npc(tch):
            continue
        if not char_is_npc(ch) and char_is_npc(tch) and char_aff_flagged(tch, aff_flag.charm):
            continue
        # Doesn't matter if they die here so we don't check. -gg 6/24/98
        mag_damage(level, ch, tch, spellnum)


def mag_points(g: GameWorld, level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> None:
    """quirk: the healing is worked out and never given."""
    healing = 0
    if victim is None:
        return

    if spellnum == SPELL_CURE_LIGHT:
        healing = dice(g, 1, 8) + min(level, 5)
        send_to_char(g, victim, "You feel better.\r\n")
    elif spellnum == SPELL_CURE_CRITIC:
        healing = dice(g, 4, 8) + min(level, 20)
        send_to_char(g, victim, "You feel a lot better!\r\n")
    elif spellnum == SPELL_HEAL:
        healing = 100 + dice(g, 3, 8)
        send_to_char(g, victim, "A warm feeling floods your body.\r\n")
        if char_aff_flagged(nn(ch), aff_flag.cdeath):
            send_to_char(g, nn(ch), "Your nerves settle slightly\r\n")
    elif spellnum == SPELL_SENSU:
        if char_get_conditions(g, victim, HUNGER) > -1:
            char_set_conditions(g, victim, HUNGER, 48)
        restore(g, victim, True)
    elif spellnum == ART_WHOLENESS_OF_BODY:
        healing = int32(getEffMaxPL(g, victim) - getCurPL(g, victim))
        healing = max(0, healing)
        tmp = int32(cdiv(char_get_ki(nn(ch)), 2))
        if tmp > healing:
            tmp = healing
        else:
            healing = tmp
        char_set_ki(nn(ch), char_get_ki(nn(ch)) - tmp * 2)
    del healing
    update_pos(g, victim)


def mag_unaffects(g: GameWorld, level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> None:
    msg_not_affected = True
    to_room = ""
    if victim is None:
        return

    if spellnum in (SPELL_HEAL, SPELL_REMOVE_BLINDNESS):
        # Heal also restores health, so don't give the "no effect" message if the target isn't afflicted by the
        # 'blindness' spell.
        msg_not_affected = spellnum != SPELL_HEAL
        spell = SPELL_BLINDNESS
        to_vict = "Your vision returns!"
        to_room = "There's a momentary gleam in $n's eyes."
    elif spellnum == SPELL_NEUTRALIZE_POISON:
        spell = SPELL_POISON
        to_vict = "A warm feeling runs through your body!"
        to_room = "$n looks better."
    elif spellnum == SPELL_REMOVE_CURSE:
        spell = SPELL_BESTOW_CURSE
        to_vict = "You don't feel so unlucky."
    else:
        return

    if not affected_by_spell(victim, spell):
        if msg_not_affected:
            send_to_char(g, nn(ch), g.config_info.play.NOEFFECT)
        return

    affect_from_char(g, victim, spell)
    act(g, to_vict, False, victim, None, ch, act_target(act_to.actor))
    if to_room:
        act(g, to_room, True, victim, None, ch, act_target(act_to.room))


def mag_alter_objs(g: GameWorld, level: int, ch: char_data | None, obj: obj_data | None, spellnum: int) -> None:
    to_char = ""
    if obj is None:
        return

    if spellnum == SPELL_BLESS:
        if not obj_extra_flagged(obj, extra_flag.bless) and obj_get_weight(obj) <= 5 * level:
            obj_extra_set(obj, extra_flag.bless, True)
            to_char = "$p glows briefly."
    elif spellnum == SPELL_INVISIBLE:
        # quirk: reads extra_flag.invisible alone, meant extra_flag.noinvis or extra_flag.invisible: their numbers
        # or-ed as bits, 4 | 5 is 5, so an item that can't be made invisible still can
        if not obj_extra_flagged(obj, extra_flag.invisible):
            obj_extra_set(obj, extra_flag.invisible, True)
            to_char = "$p vanishes."
    elif spellnum == SPELL_POISON:
        if obj_get_type_flag(obj) in (ITEM_DRINKCON, ITEM_FOUNTAIN, ITEM_FOOD) and not obj_get_value(
            obj, VAL_FOOD_POISON
        ):
            obj_set_value(obj, VAL_FOOD_POISON, 1)
            to_char = "$p steams briefly."
    elif spellnum == SPELL_REMOVE_CURSE:
        if obj_extra_flagged(obj, extra_flag.nodrop):
            obj_extra_set(obj, extra_flag.nodrop, False)
            if obj_get_type_flag(obj) == ITEM_WEAPON:
                obj_set_value(obj, VAL_WEAPON_DAMSIZE, obj_get_value(obj, VAL_WEAPON_DAMSIZE) + 1)
            to_char = "$p briefly glows blue."
    elif spellnum == SPELL_NEUTRALIZE_POISON:
        if obj_get_type_flag(obj) in (ITEM_DRINKCON, ITEM_FOUNTAIN, ITEM_FOOD) and obj_get_value(obj, VAL_FOOD_POISON):
            obj_set_value(obj, VAL_FOOD_POISON, 0)
            to_char = "$p steams briefly."

    if not to_char:
        send_to_char(g, nn(ch), g.config_info.play.NOEFFECT)
    else:
        act(g, to_char, True, ch, obj, None, act_target(act_to.actor))
        act(g, to_char, True, ch, obj, None, act_target(act_to.room))


def mag_creations(g: GameWorld, level: int, ch: char_data | None, spellnum: int) -> None:
    if ch is None:
        return

    if spellnum == SPELL_CREATE_FOOD:
        z = obj_vnum(10)
    else:
        send_to_char(g, ch, "Spell unimplemented, it would seem.\r\n")
        return

    tobj = read_object(g, z)
    if tobj is None:
        send_to_char(g, ch, "I seem to have goofed.\r\n")
        mud_log(str_format("SYSERR: spell_creations, spell {:d}, obj {:d}: obj not found", spellnum, z))
        return
    add_unique_id(g, tobj)
    obj_to_char(g, tobj, ch)
    act(g, "$n creates $p.", False, ch, tobj, None, act_target(act_to.room))
    act(g, "You create $p.", False, ch, tobj, None, act_target(act_to.actor))
    load_otrigger(g, tobj)


def mag_affectsv(g: GameWorld, level: int, ch: char_data | None, victim: char_data | None, spellnum: int) -> None:
    """quirk: works the affects out and never gives them, only the messages."""
    accum_affect = False
    accum_duration = False
    to_vict = ""
    to_room = ""

    if victim is None or ch is None:
        return
    af = _new_affects(spellnum)
    if _saved(g, level, ch, victim, spellnum):
        return

    if spellnum == SPELL_PARALYZE:
        af[0].duration = cdiv(level, 2)
        af[0].bitvector = aff_flag.paralyze
        accum_duration = False
        to_vict = "You feel your limbs freeze!"
        to_room = "$n suddenly freezes in place!"
    elif spellnum == ART_STUNNING_FIST:
        af[0].duration = 1
        af[0].bitvector = aff_flag.stunned
        accum_duration = False
        to_vict = "You are in a stunned daze!"
        to_room = "$n is stunned."
    elif spellnum == ART_EMPTY_BODY:
        af[0].duration = cdiv(char_get_ki(ch), 10)
        af[0].bitvector = aff_flag.ethereal
        accum_duration = False
        to_vict = "You switch to the ethereal plane."
        to_room = "$n disappears."
    elif spellnum == ART_QUIVERING_PALM:
        if char_get_level(ch) <= char_get_level(victim):
            send_to_char(g, ch, "They are too high level for that.\r\n")
            return
        af[0].duration = max(6, 20 - level)
        af[0].bitvector = aff_flag.cdeath
        accum_duration = False
        to_vict = "You feel death closing in."
    elif spellnum == SPELL_RESISTANCE:
        af[0].duration = 12
        af[0].location = APPLY_ALLSAVES
        af[0].modifier = 1
        accum_duration = False
        to_vict = "You glow briefly with a silvery light."
        to_room = "$n glows briefly with a silvery light."
    elif spellnum == SPELL_DAZE:
        if char_get_race_level(victim) < 5:
            af[0].bitvector = aff_flag.nextnoaction
        accum_duration = False
        to_vict = "You are struck dumb by a flash of bright light!"
        to_room = "$n is struck dumb by a flash of bright light!"
    elif spellnum in (
        SPELL_SUMMON_MONSTER_I,
        SPELL_SUMMON_MONSTER_II,
        SPELL_SUMMON_MONSTER_III,
        SPELL_SUMMON_MONSTER_IV,
        SPELL_SUMMON_MONSTER_V,
        SPELL_SUMMON_MONSTER_VI,
        SPELL_SUMMON_MONSTER_VII,
        SPELL_SUMMON_MONSTER_VIII,
        SPELL_SUMMON_MONSTER_IX,
    ):
        af[0].duration = level
        af[0].bitvector = aff_flag.summoned
        accum_duration = False
        to_vict = "You are summoned to assist $N!"
        to_room = "$n appears, ready for action."
    elif spellnum == SPELL_FLARE:
        if char_mob_flagged(victim, mob_flag.noblind):
            send_to_char(g, ch, "You fail.\r\n")
            return
        af[0].location = APPLY_ACCURACY
        af[0].modifier = -1
        af[0].duration = 2
        af[0].bitvector = aff_flag.blind
        to_room = "$n seems to be dazzled!"
        to_vict = "You have been dazzled!"
    elif spellnum == SPELL_FIRE_SHIELD:
        af[0].duration = level * 5
        af[0].bitvector = aff_flag.fire_shield
        to_room = "$n is engulfed in a firey shield!"
        to_vict = "You are engulfed in a firey shield!"

    if _refused(g, ch, victim, spellnum, af, accum_duration or accum_affect):
        return

    if to_vict:
        act(g, to_vict, False, victim, None, ch, act_target(act_to.actor))
    if to_room:
        act(g, to_room, True, victim, None, ch, act_target(act_to.room))
