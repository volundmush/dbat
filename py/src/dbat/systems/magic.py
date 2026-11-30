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
    HUNGER,
    ITEM_DRINKCON,
    ITEM_FOOD,
    ITEM_FOUNTAIN,
    ITEM_WEAPON,
    POS_SLEEPING,
    VAL_FOOD_POISON,
    VAL_WEAPON_DAMSIZE,
    AdminFlag,
    AffFlag,
    ExtraFlag,
    MagSave,
    MobFlag,
    act_to,
)
from dbat.dg.dg_triggers import load_otrigger
from dbat.entities import Character, Object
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
    char_get_level,
    char_is_npc,
    restore,
    send_to_char,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import char_followers, each_affected, room_people
from dbat.entities.objects import add_unique_id, read_object
from dbat.entities.relocate import obj_to_char
from dbat.net.messages import act, act_target
from dbat.skills import Spell
from dbat.structs import GameWorld, affected_type, obj_vnum
from dbat.systems.fight import update_pos
from dbat.util.asserts import nn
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
                if af.type is not None and (next_ is None or next_.type != af.type or next_.duration > 0):
                    if isinstance(af.type, Spell) and af.type.wear_off_msg:  # (a skill's says nothing)
                        send_to_char(g, i, str_format("{}\r\n", af.type.wear_off_msg))
                    if char_get_speedboost(i) > 0 and af.type == Spell.HAYASA:
                        char_set_speedboost(i, 0)
                affect_remove(g, i, af)


def mag_newsaves(ch: Character, victim: Character, spellnum: Spell, level: int, cast_stat: int) -> bool:
    return False


def mag_damage(level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> int:
    """Every spell that does damage comes through here. -1 = dead, otherwise the amount of damage done."""
    return 0


def _new_affects(spellnum: Spell) -> list[affected_type]:
    return [
        affected_type(type=spellnum, bitvector=AffFlag.DONTUSE, modifier=0, location=APPLY_NONE)
        for _ in range(MAX_SPELL_AFFECTS)
    ]


def _saved(g: GameWorld, level: int, ch: Character, victim: Character, spellnum: Spell) -> bool:
    if mag_newsaves(ch, victim, spellnum, level, char_get_aff_abils_intel(ch)):
        if bool(spellnum.save_flags & MagSave.PARTIAL | MagSave.NONE):
            send_to_char(g, victim, "@g*save*@y You avoid any lasting affects.@n\r\n")
            return True
    return False


def _refused(
    g: GameWorld, ch: Character, victim: Character, spellnum: Spell, af: list[affected_type], accum: bool
) -> bool:
    # If this is a mob that has this affect set in its mob file, do not perform the affect. This prevents people from
    # un-sancting mobs by sancting them and waiting for it to fade, for example.
    if char_is_npc(victim) and not affected_by_spell(victim, spellnum):
        for a in af:
            if has_flag(victim, a.bitvector):
                send_to_char(g, ch, g.config_info.play.NOEFFECT)
                return True
    # If the victim is already affected by this spell, and the spell does not have an accumulative effect, then fail
    # the spell.
    if affected_by_spell(victim, spellnum) and not accum:
        send_to_char(g, ch, g.config_info.play.NOEFFECT)
        return True
    return False


def mag_affects(g: GameWorld, level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> None:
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

    if spellnum == Spell.CHILL_TOUCH:
        af[0].location = APPLY_STR
        af[0].duration = 24
        af[0].modifier = -1
        accum_duration = True
        to_vict = "You feel your strength wither!"
    elif spellnum == Spell.MAGE_ARMOR:
        af[0].location = APPLY_AC
        af[0].modifier = 40
        af[0].duration = 1 * char_get_level(ch)
        accum_duration = False
        to_vict = "You feel someone protecting you."
    elif spellnum == Spell.BLESSED:
        af[0].location = APPLY_ACCURACY
        af[0].modifier = 2
        af[0].duration = 6
        af[1].location = APPLY_WILL
        af[1].modifier = 1
        af[1].duration = 6
        accum_duration = True
        to_vict = "You feel righteous."
    elif spellnum == Spell.BLINDNESS:
        if has_flag(victim, MobFlag.NOBLIND):
            send_to_char(g, ch, "You fail.\r\n")
            return
        af[0].location = APPLY_ACCURACY
        af[0].modifier = -4
        af[0].duration = 2
        af[0].bitvector = AffFlag.BLIND
        af[1].location = APPLY_AC
        af[1].modifier = -4
        af[1].duration = 2
        af[1].bitvector = AffFlag.BLIND
        to_room = "$n seems to be blinded!"
        to_vict = "You have been blinded!"
    elif spellnum == Spell.BANE:
        af[0].location = APPLY_ACCURACY
        af[0].duration = 1 + level // 2
        af[0].modifier = -1
        af[0].bitvector = AffFlag.CURSE
        af[1].location = APPLY_WILL
        af[1].duration = 1 + level // 2
        af[1].modifier = -1
        af[1].bitvector = AffFlag.CURSE
        accum_duration = True
        accum_affect = True
        to_room = "$n briefly glows red!"
        to_vict = "You feel very uncomfortable."
    elif spellnum == Spell.BESTOW_CURSE:
        af[0].location = APPLY_STR
        af[0].duration = -1
        af[0].modifier = -6
        af[0].bitvector = AffFlag.CURSE
        af[1].location = APPLY_ACCURACY
        af[1].duration = -1
        af[1].modifier = -4
        af[1].bitvector = AffFlag.CURSE
        accum_duration = False
        accum_affect = False
        to_room = "$n briefly glows red!"
        to_vict = "You feel very uncomfortable."
    elif spellnum == Spell.DETECT_ALIGNMENT:
        af[0].duration = 12 + level
        af[0].bitvector = AffFlag.DETECT_ALIGN
        accum_duration = True
        to_vict = "Your eyes tingle."
    elif spellnum == Spell.SEE_INVISIBILITY:
        af[0].duration = 12 + level
        af[0].bitvector = AffFlag.DETECT_INVIS
        accum_duration = True
        to_vict = "Your eyes tingle."
    elif spellnum == Spell.DETECT_MAGIC:
        af[0].duration = 12 + level
        af[0].bitvector = AffFlag.DETECT_MAGIC
        accum_duration = True
        to_vict = "Your eyes tingle."
    elif spellnum == Spell.FAERIE_FIRE:
        af[0].location = APPLY_AC
        af[0].modifier = -1  # should make target easier to hit
        af[0].duration = 3
        accum_duration = False
        to_vict = "Your body flickers with a purplish light."
        to_room = "$n's body flickers with with a purplish light."
    elif spellnum == Spell.DARKVISION:
        af[0].duration = 12 + level
        af[0].bitvector = AffFlag.INFRAVISION
        accum_duration = True
        to_vict = "Your eyes glow red."
        to_room = "$n's eyes glow red."
    elif spellnum == Spell.INVISIBILITY:
        af[0].duration = 12 + level // 4
        af[0].modifier = 4
        af[0].location = APPLY_AC
        af[0].bitvector = AffFlag.INVISIBLE
        accum_duration = True
        to_vict = "You vanish."
        to_room = "$n slowly fades out of existence."
    elif spellnum == Spell.POISON:
        af[0].location = APPLY_STR
        af[0].duration = level
        af[0].modifier = -2
        af[0].bitvector = AffFlag.POISON
        to_vict = "You feel very sick."
        to_room = "$n gets violently ill!"
    elif spellnum == Spell.PROTECTION_FROM_EVIL:
        af[0].duration = 24
        af[0].bitvector = AffFlag.PROTECT_GOOD
        accum_duration = True
        to_vict = "You feel invulnerable!"
    elif spellnum == Spell.SANCTUARY:
        af[0].duration = 4
        af[0].bitvector = AffFlag.SANCTUARY
        accum_duration = True
        to_vict = "A white aura momentarily surrounds you."
        to_room = "$n is surrounded by a white aura."
    elif spellnum in (Spell.SLEEP, Spell.HAYASA):
        if not g.config_info.play.pk_allowed and not char_is_npc(ch) and not char_is_npc(victim):
            return
        if has_flag(victim, MobFlag.NOSLEEP):
            return
        af[0].duration = 4 + level // 4
        af[0].bitvector = AffFlag.SLEEP
        if char_get_position(victim) > POS_SLEEPING:
            send_to_char(g, victim, "You feel very sleepy...  Zzzz......\r\n")
            act(g, "$n goes to sleep.", True, victim, None, None, act_target(act_to.room))
            char_set_position(victim, POS_SLEEPING)
    elif spellnum == Spell.BULL_STRENGTH:
        af[0].location = APPLY_STR
        af[0].duration = level
        af[0].modifier = 1 + rand_number(g, 1, 4)
        accum_duration = False
        accum_affect = False
        to_vict = "You feel stronger!"
    elif spellnum == Spell.SENSE_LIFE:
        to_vict = "Your feel your awareness improve."
        af[0].duration = level
        af[0].bitvector = AffFlag.SENSE_LIFE
        accum_duration = True
    elif spellnum == Spell.WATERWALK:
        af[0].duration = 24
        af[0].bitvector = AffFlag.WATERWALK
        accum_duration = True
        to_vict = "You feel webbing between your toes."
    elif spellnum == Spell.STONESKIN:
        af[0].duration = 1 * char_get_level(ch)
        accum_duration = False
        to_vict = "Your skin hardens into stone!"

    if _refused(g, ch, victim, spellnum, af, accum_duration or accum_affect):
        return

    for a in af:
        if a.bitvector != AffFlag.DONTUSE or a.location != APPLY_NONE:
            affect_join(g, victim, a, accum_duration, False, accum_affect, False)

    if to_vict:
        act(g, to_vict, False, victim, None, ch, act_target(act_to.actor))
    if to_room:
        act(g, to_room, True, victim, None, ch, act_target(act_to.room))


def _perform_mag_groups(g: GameWorld, level: int, ch: Character, tch: Character, spellnum: Spell) -> None:
    """Provides services to mag_groups(): the one to change to add new group spells."""
    from dbat.systems.spells import spell_recall

    if spellnum == Spell.MASS_HEAL:
        mag_points(g, level, ch, tch, Spell.HEAL)
    elif spellnum == Spell.GROUP_ARMOR:
        mag_affects(g, level, ch, tch, Spell.MAGE_ARMOR)
    elif spellnum == Spell.GROUP_RECALL:
        spell_recall(g, level, ch, tch, None, "")


def mag_groups(g: GameWorld, level: int, ch: Character | None, spellnum: Spell) -> None:
    """Group spells affect everyone grouped with the caster who is in the room, caster last."""
    if ch is None:
        return
    if not has_flag(ch, AffFlag.GROUP):
        return
    k = char_get_master(g, ch) or ch
    for tch in char_followers(g, k):
        if char_get_in_room(tch) != char_get_in_room(ch):
            continue
        if not has_flag(tch, AffFlag.GROUP):
            continue
        if ch is tch:
            continue
        _perform_mag_groups(g, level, ch, tch, spellnum)
    if k is not ch and has_flag(k, AffFlag.GROUP):
        _perform_mag_groups(g, level, ch, k, spellnum)
    _perform_mag_groups(g, level, ch, ch, spellnum)


def mag_masses(g: GameWorld, level: int, ch: Character | None, spellnum: Spell) -> None:
    """Mass spells affect every creature in the room except the caster. No spells of this class currently
    implemented."""
    for tch in room_people(g, char_get_in_room(nn(ch))):
        if tch is ch:
            continue


def mag_areas(g: GameWorld, level: int, ch: Character | None, spellnum: Spell) -> None:
    """Every spell that affects an area (room) runs through here."""
    to_char = ""
    to_room = ""
    if ch is None:
        return
    if spellnum == Spell.EARTHQUAKE:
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
        if has_flag(tch, AdminFlag.NODAMAGE):
            continue
        if not g.config_info.play.pk_allowed and not char_is_npc(ch) and not char_is_npc(tch):
            continue
        if not char_is_npc(ch) and char_is_npc(tch) and has_flag(tch, AffFlag.CHARM):
            continue
        # Doesn't matter if they die here so we don't check. -gg 6/24/98
        mag_damage(level, ch, tch, spellnum)


def mag_points(g: GameWorld, level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> None:
    """quirk: the healing is worked out and never given."""
    healing = 0
    if victim is None:
        return

    if spellnum == Spell.CURE_LIGHT:
        healing = dice(g, 1, 8) + min(level, 5)
        send_to_char(g, victim, "You feel better.\r\n")
    elif spellnum == Spell.CURE_CRITIC:
        healing = dice(g, 4, 8) + min(level, 20)
        send_to_char(g, victim, "You feel a lot better!\r\n")
    elif spellnum == Spell.HEAL:
        healing = 100 + dice(g, 3, 8)
        send_to_char(g, victim, "A warm feeling floods your body.\r\n")
        if has_flag(nn(ch), AffFlag.CDEATH):
            send_to_char(g, nn(ch), "Your nerves settle slightly\r\n")
    elif spellnum == Spell.SENSU:
        if char_get_conditions(g, victim, HUNGER) > -1:
            char_set_conditions(g, victim, HUNGER, 48)
        restore(g, victim, True)
    # (the C++'s ART_WHOLENESS_OF_BODY branch: 1001, past the table, never reached)
    del healing
    update_pos(g, victim)


def mag_unaffects(g: GameWorld, level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> None:
    msg_not_affected = True
    to_room = ""
    if victim is None:
        return

    if spellnum in (Spell.HEAL, Spell.REMOVE_BLINDNESS):
        # Heal also restores health, so don't give the "no effect" message if the target isn't afflicted by the
        # 'blindness' spell.
        msg_not_affected = spellnum != Spell.HEAL
        spell = Spell.BLINDNESS
        to_vict = "Your vision returns!"
        to_room = "There's a momentary gleam in $n's eyes."
    elif spellnum == Spell.NEUTRALIZE_POISON:
        spell = Spell.POISON
        to_vict = "A warm feeling runs through your body!"
        to_room = "$n looks better."
    elif spellnum == Spell.REMOVE_CURSE:
        spell = Spell.BESTOW_CURSE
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


def mag_alter_objs(g: GameWorld, level: int, ch: Character | None, obj: Object | None, spellnum: Spell) -> None:
    to_char = ""
    if obj is None:
        return

    if spellnum == Spell.BLESSED:
        if not has_flag(obj, ExtraFlag.BLESS) and obj_get_weight(obj) <= 5 * level:
            set_flag(obj, ExtraFlag.BLESS, True)
            to_char = "$p glows briefly."
    elif spellnum == Spell.INVISIBILITY:
        # quirk: reads extra_flag.invisible alone, meant extra_flag.noinvis or extra_flag.invisible: their numbers
        # or-ed as bits, 4 | 5 is 5, so an item that can't be made invisible still can
        if not has_flag(obj, ExtraFlag.INVISIBLE):
            set_flag(obj, ExtraFlag.INVISIBLE, True)
            to_char = "$p vanishes."
    elif spellnum == Spell.POISON:
        if obj_get_type_flag(obj) in (ITEM_DRINKCON, ITEM_FOUNTAIN, ITEM_FOOD) and not obj_get_value(
            obj, VAL_FOOD_POISON
        ):
            obj_set_value(obj, VAL_FOOD_POISON, 1)
            to_char = "$p steams briefly."
    elif spellnum == Spell.REMOVE_CURSE:
        if has_flag(obj, ExtraFlag.NODROP):
            set_flag(obj, ExtraFlag.NODROP, False)
            if obj_get_type_flag(obj) == ITEM_WEAPON:
                obj_set_value(obj, VAL_WEAPON_DAMSIZE, obj_get_value(obj, VAL_WEAPON_DAMSIZE) + 1)
            to_char = "$p briefly glows blue."
    elif spellnum == Spell.NEUTRALIZE_POISON:
        if obj_get_type_flag(obj) in (ITEM_DRINKCON, ITEM_FOUNTAIN, ITEM_FOOD) and obj_get_value(obj, VAL_FOOD_POISON):
            obj_set_value(obj, VAL_FOOD_POISON, 0)
            to_char = "$p steams briefly."

    if not to_char:
        send_to_char(g, nn(ch), g.config_info.play.NOEFFECT)
    else:
        act(g, to_char, True, ch, obj, None, act_target(act_to.actor))
        act(g, to_char, True, ch, obj, None, act_target(act_to.room))


def mag_creations(g: GameWorld, level: int, ch: Character | None, spellnum: Spell) -> None:
    if ch is None:
        return

    if spellnum == Spell.CREATE_FOOD:
        z = obj_vnum(10)
    else:
        send_to_char(g, ch, "Spell unimplemented, it would seem.\r\n")
        return

    tobj = read_object(g, z)
    if tobj is None:
        send_to_char(g, ch, "I seem to have goofed.\r\n")
        mud_log(str_format("SYSERR: spell_creations, spell {:d}, obj {:d}: obj not found", spellnum.id, z))
        return
    add_unique_id(g, tobj)
    obj_to_char(g, tobj, ch)
    act(g, "$n creates $p.", False, ch, tobj, None, act_target(act_to.room))
    act(g, "You create $p.", False, ch, tobj, None, act_target(act_to.actor))
    load_otrigger(g, tobj)


def mag_affectsv(g: GameWorld, level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> None:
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

    if spellnum == Spell.STONE:
        af[0].duration = level // 2
        af[0].bitvector = AffFlag.PARALYZE
        accum_duration = False
        to_vict = "You feel your limbs freeze!"
        to_room = "$n suddenly freezes in place!"
    # (the C++'s ART_STUNNING_FIST, ART_EMPTY_BODY and ART_QUIVERING_PALM branches: 1000 and up, past the table,
    # never reached)
    elif spellnum == Spell.RESISTANCE:
        af[0].duration = 12
        af[0].location = APPLY_ALLSAVES
        af[0].modifier = 1
        accum_duration = False
        to_vict = "You glow briefly with a silvery light."
        to_room = "$n glows briefly with a silvery light."
    elif spellnum == Spell.DAZE:
        if char_get_race_level(victim) < 5:
            af[0].bitvector = AffFlag.NEXTNOACTION
        accum_duration = False
        to_vict = "You are struck dumb by a flash of bright light!"
        to_room = "$n is struck dumb by a flash of bright light!"
    elif spellnum in (
        Spell.SUMMON_MONSTER_I,
        Spell.SUMMON_MONSTER_II,
        Spell.SUMMON_MONSTER_III,
        Spell.SUMMON_MONSTER_IV,
        Spell.SUMMON_MONSTER_V,
        Spell.SUMMON_MONSTER_VI,
        Spell.SUMMON_MONSTER_VII,
        Spell.SUMMON_MONSTER_VIII,
        Spell.SUMMON_MONSTER_IX,
    ):
        af[0].duration = level
        af[0].bitvector = AffFlag.SUMMONED
        accum_duration = False
        to_vict = "You are summoned to assist $N!"
        to_room = "$n appears, ready for action."
    elif spellnum == Spell.FLARE:
        if has_flag(victim, MobFlag.NOBLIND):
            send_to_char(g, ch, "You fail.\r\n")
            return
        af[0].location = APPLY_ACCURACY
        af[0].modifier = -1
        af[0].duration = 2
        af[0].bitvector = AffFlag.BLIND
        to_room = "$n seems to be dazzled!"
        to_vict = "You have been dazzled!"
    elif spellnum == Spell.FIRE_SHIELD:
        af[0].duration = level * 5
        af[0].bitvector = AffFlag.FIRE_SHIELD
        to_room = "$n is engulfed in a firey shield!"
        to_vict = "You are engulfed in a firey shield!"

    if _refused(g, ch, victim, spellnum, af, accum_duration or accum_affect):
        return

    if to_vict:
        act(g, to_vict, False, victim, None, ch, act_target(act_to.actor))
    if to_room:
        act(g, to_room, True, victim, None, ch, act_target(act_to.room))
