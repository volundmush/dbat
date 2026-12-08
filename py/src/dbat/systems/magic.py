"""The spells' routines, as libs/dbat/src/systems/magic.cpp: affect_update() wearing spells off, and each routine
call_magic() runs (mag_affects(), mag_points() and the rest)."""

# ruff: noqa: SIM102 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.combat.fighting import update_position
from dbat.consts import (
    VAL_FOOD_POISON,
    VAL_WEAPON_DAMSIZE,
    AdminFlag,
    AffFlag,
    Apply,
    Condition,
    ExtraFlag,
    ItemType,
    MagSave,
    MobFlag,
    Position,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.skills import Spell
from dbat.structs import GameWorld, affected_type, obj_vnum
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.rng import dice, rand_number
lazy from dbat.dg import events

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
    for i in g.each_affected():
        affects = list(i.affected)  # only the one at hand is removed, so what follows it stays as listed
        for af, next_ in zip(affects, [*affects[1:], None], strict=True):
            if af.duration >= 1:
                af.duration -= 1
            elif af.duration == 0:
                if af.type is not None and (next_ is None or next_.type != af.type or next_.duration > 0):
                    if isinstance(af.type, Spell) and af.type.wear_off_msg:  # (a skill's says nothing)
                        i.send(str_format("{}\r\n", af.type.wear_off_msg))
                    if i.speedboost > 0 and af.type == Spell.HAYASA:
                        i.speedboost = 0
                i.remove_affect(af)


def mag_newsaves(ch: Character, victim: Character, spellnum: Spell, level: int, cast_stat: int) -> bool:
    return False


def mag_damage(level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> int:
    """Every spell that does damage comes through here. -1 = dead, otherwise the amount of damage done."""
    return 0


def _new_affects(spellnum: Spell) -> list[affected_type]:
    return [
        affected_type(type=spellnum, bitvector=AffFlag.DONTUSE, modifier=0, location=Apply.NONE)
        for _ in range(MAX_SPELL_AFFECTS)
    ]


def _saved(level: int, ch: Character, victim: Character, spellnum: Spell) -> bool:
    if mag_newsaves(ch, victim, spellnum, level, ch.aff_abils.intel):
        if bool(spellnum.save_flags & MagSave.PARTIAL | MagSave.NONE):
            victim.send("@g*save*@y You avoid any lasting affects.@n\r\n")
            return True
    return False


def _refused(ch: Character, victim: Character, spellnum: Spell, af: list[affected_type], accum: bool) -> bool:
    # If this is a mob that has this affect set in its mob file, do not perform the affect. This prevents people from
    # un-sancting mobs by sancting them and waiting for it to fade, for example.
    g = ch.world
    if victim.is_npc() and not victim.is_affected_by(spellnum):
        for a in af:
            if has_flag(victim, a.bitvector):
                ch.send(g.config_info.play.NOEFFECT)
                return True
    # If the victim is already affected by this spell, and the spell does not have an accumulative effect, then fail
    # the spell.
    if victim.is_affected_by(spellnum) and not accum:
        ch.send(g.config_info.play.NOEFFECT)
        return True
    return False


# How long an affect lasts, from the spell's level and its caster
type _Lasting = int | Callable[[int, Character], int]


@dataclass(frozen=True, slots=True)
class _Effect:
    """One affect a spell gives: for how long, what it changes and by how much (a number, or rolled for the caster),
    and the flag it sets."""

    duration: _Lasting
    location: Apply = Apply.NONE
    modifier: int | Callable[[Character], int] = 0
    bitvector: AffFlag = AffFlag.DONTUSE


@dataclass(frozen=True, slots=True)
class _SpellAffect:
    """What a spell's affects are, whether casting it again adds to how long they last and to what they change, and
    what the victim and the room are told."""

    effects: tuple[_Effect, ...]
    accum_duration: bool = False
    accum_affect: bool = False
    to_vict: str = ""
    to_room: str = ""


def _by_level(lasts: int, per: int = 1) -> _Lasting:
    """lasts plus the level (or a per-th of it)"""
    return lambda level, ch: lasts + level // per


def _caster_level(level: int, ch: Character) -> int:
    return ch.total_level()


def _just_level(level: int, ch: Character) -> int:
    return level


_EYES_TINGLE = "Your eyes tingle."
_GLOWS_RED = "$n briefly glows red!"
_UNCOMFORTABLE = "You feel very uncomfortable."

_SPELL_AFFECTS: dict[Spell, _SpellAffect] = {
    Spell.CHILL_TOUCH: _SpellAffect(
        (_Effect(24, Apply.STRENGTH, -1),), accum_duration=True, to_vict="You feel your strength wither!"
    ),
    Spell.MAGE_ARMOR: _SpellAffect(
        (_Effect(_caster_level, Apply.ARMOR, 40),), to_vict="You feel someone protecting you."
    ),
    Spell.BLESSED: _SpellAffect(
        (_Effect(6, Apply.FISHING, 2), _Effect(6, Apply.WILL, 1)), accum_duration=True, to_vict="You feel righteous."
    ),
    Spell.BLINDNESS: _SpellAffect(
        (_Effect(2, Apply.FISHING, -4, AffFlag.BLIND), _Effect(2, Apply.ARMOR, -4, AffFlag.BLIND)),
        to_vict="You have been blinded!",
        to_room="$n seems to be blinded!",
    ),
    Spell.BANE: _SpellAffect(
        (
            _Effect(_by_level(1, 2), Apply.FISHING, -1, AffFlag.CURSE),
            _Effect(_by_level(1, 2), Apply.WILL, -1, AffFlag.CURSE),
        ),
        accum_duration=True,
        accum_affect=True,
        to_vict=_UNCOMFORTABLE,
        to_room=_GLOWS_RED,
    ),
    Spell.BESTOW_CURSE: _SpellAffect(
        (_Effect(-1, Apply.STRENGTH, -6, AffFlag.CURSE), _Effect(-1, Apply.FISHING, -4, AffFlag.CURSE)),
        to_vict=_UNCOMFORTABLE,
        to_room=_GLOWS_RED,
    ),
    Spell.DETECT_ALIGNMENT: _SpellAffect(
        (_Effect(_by_level(12), bitvector=AffFlag.DETECT_ALIGN),), accum_duration=True, to_vict=_EYES_TINGLE
    ),
    Spell.SEE_INVISIBILITY: _SpellAffect(
        (_Effect(_by_level(12), bitvector=AffFlag.DETECT_INVIS),), accum_duration=True, to_vict=_EYES_TINGLE
    ),
    Spell.DETECT_MAGIC: _SpellAffect(
        (_Effect(_by_level(12), bitvector=AffFlag.DETECT_MAGIC),), accum_duration=True, to_vict=_EYES_TINGLE
    ),
    Spell.FAERIE_FIRE: _SpellAffect(
        (_Effect(3, Apply.ARMOR, -1),),  # should make target easier to hit
        to_vict="Your body flickers with a purplish light.",
        to_room="$n's body flickers with with a purplish light.",
    ),
    Spell.DARKVISION: _SpellAffect(
        (_Effect(_by_level(12), bitvector=AffFlag.INFRAVISION),),
        accum_duration=True,
        to_vict="Your eyes glow red.",
        to_room="$n's eyes glow red.",
    ),
    Spell.INVISIBILITY: _SpellAffect(
        (_Effect(_by_level(12, 4), Apply.ARMOR, 4, AffFlag.INVISIBLE),),
        accum_duration=True,
        to_vict="You vanish.",
        to_room="$n slowly fades out of existence.",
    ),
    Spell.POISON: _SpellAffect(
        (_Effect(_just_level, Apply.STRENGTH, -2, AffFlag.POISON),),
        to_vict="You feel very sick.",
        to_room="$n gets violently ill!",
    ),
    Spell.PROTECTION_FROM_EVIL: _SpellAffect(
        (_Effect(24, bitvector=AffFlag.PROTECT_GOOD),), accum_duration=True, to_vict="You feel invulnerable!"
    ),
    Spell.SANCTUARY: _SpellAffect(
        (_Effect(4, bitvector=AffFlag.SANCTUARY),),
        accum_duration=True,
        to_vict="A white aura momentarily surrounds you.",
        to_room="$n is surrounded by a white aura.",
    ),
    Spell.SLEEP: _SpellAffect((_Effect(_by_level(4, 4), bitvector=AffFlag.SLEEP),)),
    Spell.BULL_STRENGTH: _SpellAffect(
        (_Effect(_just_level, Apply.STRENGTH, lambda ch: 1 + rand_number(ch.world, 1, 4)),),
        to_vict="You feel stronger!",
    ),
    Spell.SENSE_LIFE: _SpellAffect(
        (_Effect(_just_level, bitvector=AffFlag.SENSE_LIFE),),
        accum_duration=True,
        to_vict="Your feel your awareness improve.",
    ),
    Spell.WATERWALK: _SpellAffect(
        (_Effect(24, bitvector=AffFlag.WATERWALK),), accum_duration=True, to_vict="You feel webbing between your toes."
    ),
    Spell.STONESKIN: _SpellAffect((_Effect(_caster_level),), to_vict="Your skin hardens into stone!"),
}
_SPELL_AFFECTS[Spell.HAYASA] = _SPELL_AFFECTS[Spell.SLEEP]


def mag_affects(level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> None:
    """Every spell that does an affect comes through here. This determines the effect, whether it is added or
    replacement, whether it is legal or not, etc."""
    if victim is None or ch is None:
        return
    af = _new_affects(spellnum)
    if _saved(level, ch, victim, spellnum):
        return
    if spellnum == Spell.BLINDNESS and has_flag(victim, MobFlag.NOBLIND):
        ch.send("You fail.\r\n")
        return
    if spellnum in (Spell.SLEEP, Spell.HAYASA) and not _falls_asleep(ch, victim):
        return
    spell = _SPELL_AFFECTS.get(spellnum, _SpellAffect(()))
    for a, effect in zip(af, spell.effects, strict=False):
        a.location = effect.location
        a.duration = effect.duration if isinstance(effect.duration, int) else effect.duration(level, ch)
        a.modifier = effect.modifier if isinstance(effect.modifier, int) else effect.modifier(ch)
        if effect.bitvector != AffFlag.DONTUSE:
            a.bitvector = effect.bitvector
    if spellnum in (Spell.SLEEP, Spell.HAYASA) and victim.position > Position.SLEEPING:
        victim.send("You feel very sleepy...  Zzzz......\r\n")
        act("$n goes to sleep.", True, victim, None, None, act_target(act_to.room))
        victim.position = Position.SLEEPING

    if _refused(ch, victim, spellnum, af, spell.accum_duration or spell.accum_affect):
        return

    for a in af:
        if a.bitvector != AffFlag.DONTUSE or a.location != Apply.NONE:
            victim.join_affect(a, spell.accum_duration, False, spell.accum_affect, False)

    if spell.to_vict:
        act(spell.to_vict, False, victim, None, ch, act_target(act_to.actor))
    if spell.to_room:
        act(spell.to_room, True, victim, None, ch, act_target(act_to.room))


def _falls_asleep(ch: Character, victim: Character) -> bool:
    """Whether sleep can take victim: not a player put to sleep by a player where killing players isn't allowed, nor
    a mob that never sleeps."""
    g = ch.world
    if not g.config_info.play.pk_allowed and not ch.is_npc() and not victim.is_npc():
        return False
    return not has_flag(victim, MobFlag.NOSLEEP)


def _perform_mag_groups(level: int, ch: Character, tch: Character, spellnum: Spell) -> None:
    """Provides services to mag_groups(): the one to change to add new group spells."""
    from dbat.systems.spells import spell_recall

    if spellnum == Spell.MASS_HEAL:
        mag_points(level, ch, tch, Spell.HEAL)
    elif spellnum == Spell.GROUP_ARMOR:
        mag_affects(level, ch, tch, Spell.MAGE_ARMOR)
    elif spellnum == Spell.GROUP_RECALL:
        spell_recall(level, ch, tch, None, "")


def mag_groups(level: int, ch: Character | None, spellnum: Spell) -> None:
    """Group spells affect everyone grouped with the caster who is in the room, caster last."""
    if ch is None:
        return
    if not has_flag(ch, AffFlag.GROUP):
        return
    k = ch.master or ch
    for tch in k.followers:
        if tch.in_room != ch.in_room:
            continue
        if not has_flag(tch, AffFlag.GROUP):
            continue
        if ch is tch:
            continue
        _perform_mag_groups(level, ch, tch, spellnum)
    if k is not ch and has_flag(k, AffFlag.GROUP):
        _perform_mag_groups(level, ch, k, spellnum)
    _perform_mag_groups(level, ch, ch, spellnum)


def mag_masses(level: int, ch: Character | None, spellnum: Spell) -> None:
    """Mass spells affect every creature in the room except the caster. No spells of this class currently
    implemented."""
    g = nn(ch).world
    for tch in g.room_people(nn(ch).in_room):
        if tch is ch:
            continue


def mag_areas(level: int, ch: Character | None, spellnum: Spell) -> None:
    """Every spell that affects an area (room) runs through here."""
    to_char = ""
    to_room = ""
    if ch is None:
        return
    g = ch.world
    if spellnum == Spell.EARTHQUAKE:
        to_char = "You gesture and the earth begins to shake all around you!"
        to_room = "$n gracefully gestures and the earth begins to shake violently!"
    if to_char:
        act(to_char, False, ch, None, None, act_target(act_to.actor))
    if to_room:
        act(to_room, False, ch, None, None, act_target(act_to.room))

    for tch in g.room_people(ch.in_room):
        # The skips: 1: the caster, 2: immortals, 3: if no pk on this mud, skips over all players, 4: pets (charmed
        # NPCs)
        if tch is ch:
            continue
        if has_flag(tch, AdminFlag.NODAMAGE):
            continue
        if not g.config_info.play.pk_allowed and not ch.is_npc() and not tch.is_npc():
            continue
        if not ch.is_npc() and tch.is_npc() and has_flag(tch, AffFlag.CHARM):
            continue
        # Doesn't matter if they die here so we don't check. -gg 6/24/98
        mag_damage(level, ch, tch, spellnum)


def mag_points(level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> None:
    """quirk: the healing is worked out and never given."""
    healing = 0
    if victim is None:
        return
    g = victim.world

    if spellnum == Spell.CURE_LIGHT:
        healing = dice(g, 1, 8) + min(level, 5)
        victim.send("You feel better.\r\n")
    elif spellnum == Spell.CURE_CRITIC:
        healing = dice(g, 4, 8) + min(level, 20)
        victim.send("You feel a lot better!\r\n")
    elif spellnum == Spell.HEAL:
        healing = 100 + dice(g, 3, 8)
        victim.send("A warm feeling floods your body.\r\n")
        if has_flag(nn(ch), AffFlag.CDEATH):
            nn(ch).send("Your nerves settle slightly\r\n")
    elif spellnum == Spell.SENSU:
        if victim.condition(Condition.HUNGER) > -1:
            victim.set_condition(Condition.HUNGER, 48)
        victim.restore(True)
    # (the C++'s ART_WHOLENESS_OF_BODY branch: 1001, past the table, never reached)
    del healing
    update_position(victim)


def mag_unaffects(level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> None:
    msg_not_affected = True
    to_room = ""
    if victim is None:
        return
    g = victim.world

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

    if not victim.is_affected_by(spell):
        if msg_not_affected:
            nn(ch).send(g.config_info.play.NOEFFECT)
        return

    victim.remove_affects_of(spell)
    act(to_vict, False, victim, None, ch, act_target(act_to.actor))
    if to_room:
        act(to_room, True, victim, None, ch, act_target(act_to.room))


def mag_alter_objs(level: int, ch: Character | None, obj: Object | None, spellnum: Spell) -> None:
    to_char = ""
    if obj is None:
        return
    g = obj.world

    if spellnum == Spell.BLESSED:
        if not has_flag(obj, ExtraFlag.BLESS) and obj.weight <= 5 * level:
            set_flag(obj, ExtraFlag.BLESS, True)
            to_char = "$p glows briefly."
    elif spellnum == Spell.INVISIBILITY:
        # quirk: reads extra_flag.invisible alone, meant extra_flag.noinvis or extra_flag.invisible: their numbers
        # or-ed as bits, 4 | 5 is 5, so an item that can't be made invisible still can
        if not has_flag(obj, ExtraFlag.INVISIBLE):
            set_flag(obj, ExtraFlag.INVISIBLE, True)
            to_char = "$p vanishes."
    elif spellnum == Spell.POISON:
        if (
            obj.type_flag in (ItemType.DRINK_CONTAINER, ItemType.FOUNTAIN, ItemType.FOOD)
            and not obj.value[VAL_FOOD_POISON]
        ):
            obj.value[VAL_FOOD_POISON] = 1
            to_char = "$p steams briefly."
    elif spellnum == Spell.REMOVE_CURSE:
        if has_flag(obj, ExtraFlag.NODROP):
            set_flag(obj, ExtraFlag.NODROP, False)
            if obj.type_flag == ItemType.WEAPON:
                obj.value[VAL_WEAPON_DAMSIZE] = obj.value[VAL_WEAPON_DAMSIZE] + 1
            to_char = "$p briefly glows blue."
    elif spellnum == Spell.NEUTRALIZE_POISON:
        if obj.type_flag in (ItemType.DRINK_CONTAINER, ItemType.FOUNTAIN, ItemType.FOOD) and obj.value[VAL_FOOD_POISON]:
            obj.value[VAL_FOOD_POISON] = 0
            to_char = "$p steams briefly."

    if not to_char:
        nn(ch).send(g.config_info.play.NOEFFECT)
    else:
        act(to_char, True, ch, obj, None, act_target(act_to.actor))
        act(to_char, True, ch, obj, None, act_target(act_to.room))


def mag_creations(level: int, ch: Character | None, spellnum: Spell) -> None:
    if ch is None:
        return
    g = ch.world

    if spellnum == Spell.CREATE_FOOD:
        z = obj_vnum(10)
    else:
        ch.send("Spell unimplemented, it would seem.\r\n")
        return

    tobj = g.read_object(z)
    if tobj is None:
        ch.send("I seem to have goofed.\r\n")
        mud_log(str_format("SYSERR: spell_creations, spell {:d}, obj {:d}: obj not found", spellnum.id, z))
        return
    tobj.add_unique_id()
    ch.inventory.add(tobj)
    act("$n creates $p.", False, ch, tobj, None, act_target(act_to.room))
    act("You create $p.", False, ch, tobj, None, act_target(act_to.actor))
    events.load(tobj)


def mag_affectsv(level: int, ch: Character | None, victim: Character | None, spellnum: Spell) -> None:
    """quirk: works the affects out and never gives them, only the messages."""
    accum_affect = False
    accum_duration = False
    to_vict = ""
    to_room = ""

    if victim is None or ch is None:
        return
    af = _new_affects(spellnum)
    if _saved(level, ch, victim, spellnum):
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
        af[0].location = Apply.ALL_SAVES
        af[0].modifier = 1
        accum_duration = False
        to_vict = "You glow briefly with a silvery light."
        to_room = "$n glows briefly with a silvery light."
    elif spellnum == Spell.DAZE:
        if victim.race_level < 5:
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
            ch.send("You fail.\r\n")
            return
        af[0].location = Apply.FISHING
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

    if _refused(ch, victim, spellnum, af, accum_duration or accum_affect):
        return

    if to_vict:
        act(to_vict, False, victim, None, ch, act_target(act_to.actor))
    if to_room:
        act(to_room, True, victim, None, ch, act_target(act_to.room))
