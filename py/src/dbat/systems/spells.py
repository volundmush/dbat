"""Spells and skills, as libs/dbat/src/systems/spells.cpp: the manual spells and the skill rolls."""

from __future__ import annotations

from dbat.consts import (
    VAL_ARMOR_APPLYAC,
    VAL_DRINKCON_CAPACITY,
    VAL_DRINKCON_HOWFULL,
    VAL_DRINKCON_LIQUID,
    VAL_FOOD_POISON,
    VAL_PORTAL_DEST,
    VAL_PORTAL_HEALTH,
    VAL_PORTAL_MAXHEALTH,
    VAL_SCROLL_SPELL1,
    VAL_SCROLL_SPELL2,
    VAL_SCROLL_SPELL3,
    VAL_WAND_CHARGES,
    VAL_WAND_MAXCHARGES,
    VAL_WAND_SPELL,
    VAL_WEAPON_DAMDICE,
    VAL_WEAPON_DAMSIZE,
    AdminLevel,
    AffFlag,
    Apply,
    ExtraFlag,
    ItemType,
    Liquid,
    LogLevel,
    MobFlag,
    Mutation,
    PlayerFlag,
    PrefFlag,
    RoomFlag,
    Sex,
    SkillFlag,
    ZoneFlag,
    portal_object,
)
from dbat.entities import Character, Object
from dbat.entities.affect import Affect
from dbat.entities.flags import has_flag, set_flag
from dbat.races import Race
from dbat.skills import Skill, Spell, label_of
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import fname, upper_first
from dbat.vnum import raw_or_none
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.commands.objects import name_from_drinkcon, name_to_drinkcon, weight_change_object
lazy from dbat.dg import events
lazy from dbat.entities.relocate import char_to_room, obj_to_room
lazy from dbat.entities.room_utils import room_get_name
lazy from dbat.net.messages import To, act
lazy from dbat.systems.magic import mag_newsaves
lazy from dbat.systems.search import isname
lazy from dbat.systems.spell_parser import skill_name

__all__ = [
    "roll_resisted",
    "roll_skill",
    "spell_charm",
    "spell_create_water",
    "spell_detect_poison",
    "spell_enchant_weapon",
    "spell_identify",
    "spell_locate_object",
    "spell_portal",
    "spell_recall",
    "spell_summon",
    "spell_teleport",
]


def roll_skill(ch: Character, snum: Skill) -> int:
    g = ch.world
    from dbat.systems.class_ import ability_mod_value, dex_mod_capped

    skval = 0
    if not ch.is_npc():
        skval = ch.skill(snum)
        if snum == Skill.SPOT:
            if ch.has_mutation(Mutation.INFRAVISION):
                skval += 5
        elif snum == Skill.HIDE:
            if has_flag(ch, AffFlag.LIQUEFIED):
                skval += 5
            elif ch.has_mutation(Mutation.NATURAL_CAMO):
                skval += 10
    else:
        numb = 0
        for top, lo, hi in ((10, 15, 30), (20, 20, 40), (30, 40, 60), (60, 60, 80), (80, 70, 90), (90, 80, 95),
                            (100, 90, 100)):  # fmt: skip
            if ch.total_level() <= top:  # each that applies rolls again (quirk: so the last such roll counts)
                numb = rand_number(g, lo, hi)
        skval = numb
    if snum == Skill.SPOT and ch.skill(Skill.LISTEN):
        skval += ch.skill(Skill.LISTEN) // 10
    # (only skills come here: the spells' branch, and the log for neither, went with the table)
    info = snum
    if not skval and SkillFlag.NEEDTRAIN in info.flags:
        return -1
    roll = skval
    if SkillFlag.STRMOD in info.flags:
        roll += ability_mod_value(ch.aff_abils.str)
    if SkillFlag.DEXMOD in info.flags:
        roll += dex_mod_capped(ch)
    if SkillFlag.CONMOD in info.flags:
        roll += ability_mod_value(ch.aff_abils.con)
    if SkillFlag.INTMOD in info.flags:
        roll += ability_mod_value(ch.aff_abils.intel)
    if SkillFlag.WISMOD in info.flags:
        roll += ability_mod_value(ch.aff_abils.wis)
    if SkillFlag.CHAMOD in info.flags:
        roll += ability_mod_value(ch.aff_abils.cha)
    return roll + rand_number(g, 1, 20)


def roll_resisted(actor: Character, sact: Skill, resistor: Character, sres: Skill) -> bool:
    return roll_skill(actor, sact) >= roll_skill(resistor, sres)


# Special spells appear below. Each takes (g, level, ch, victim, obj, arg), as the C++'s ASPELL() does. ch is never
# None (call_magic()'s caster), so the C++'s tests of it are left out.


def spell_create_water(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    if obj is None:
        return
    if obj.type_flag == ItemType.DRINK_CONTAINER:
        if obj.liquid() is not Liquid.WATER and obj.value[VAL_DRINKCON_HOWFULL] != 0:
            name_from_drinkcon(obj)
            obj.value[VAL_DRINKCON_LIQUID] = Liquid.JUICE.id
            name_to_drinkcon(obj, Liquid.JUICE)
        else:
            water = max(obj.value[VAL_DRINKCON_CAPACITY] - obj.value[VAL_DRINKCON_HOWFULL], 0)
            if water > 0:
                if obj.value[VAL_DRINKCON_HOWFULL] >= 0:
                    name_from_drinkcon(obj)
                obj.value[VAL_DRINKCON_LIQUID] = Liquid.WATER.id
                obj.value[VAL_DRINKCON_HOWFULL] = obj.value[VAL_DRINKCON_HOWFULL] + water
                name_to_drinkcon(obj, Liquid.WATER)
                weight_change_object(obj, water)
                act("$p is filled.", ch, obj, to=To.ACTOR)


def _arrive(victim: Character) -> None:
    look_at_room(victim.in_room, victim, 0)
    events.entry_remembered(victim)
    events.greet(victim, None)
    events.greet_remembered(victim)


def spell_recall(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    g = ch.world
    if victim is None or victim.is_npc():
        return
    act("$n disappears.", victim)
    victim.leave()
    char_to_room(victim, g.r_mortal_start_room)
    act("$n appears in the middle of the room.", victim)
    _arrive(victim)


def spell_teleport(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    g = ch.world
    if victim is None or victim.is_npc():
        return
    while True:
        to_room = g.rooms.nth(rand_number(g, 0, len(g.rooms) - 1))
        # quirk: reads room_flag.house alone, meant room_flag.private_, room_flag.death or room_flag.godroom: their
        # numbers or-ed as bits, 9 | 1 | 10 is 11, so teleport may land in a death trap
        if not has_flag(g.room(to_room), RoomFlag.HOUSE):
            break
    act("$n slowly fades out of existence and is gone.", victim, hide_invisible=False)
    victim.leave()
    char_to_room(victim, to_room)
    act("$n slowly fades into existence.", victim, hide_invisible=False)
    _arrive(victim)


SUMMON_FAIL = "You failed.\r\n"


def spell_summon(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    g = ch.world
    if victim is None:
        return
    if victim.total_level() > level + 3:
        ch.send(SUMMON_FAIL)
        return

    if not g.config_info.play.pk_allowed:
        if has_flag(victim, MobFlag.AGGRESSIVE):
            act(
                "As the words escape your lips and $N travels\r\n"
                "through time and space towards you, you realize that $E is\r\n"
                "aggressive and might harm you, so you wisely send $M back.",
                ch,
                vict=victim,
                to=To.ACTOR,
            )
            return
        if (
            not victim.is_npc()
            and not has_flag(victim, PrefFlag.SUMMONABLE)
            and not has_flag(victim, PlayerFlag.KILLER)
        ):
            victim.send(
                f"{ch.display_name()} just tried to summon you to: {room_get_name(g, ch.in_room)}.\r\n"
                f"{'He' if ch.sex == Sex.MALE else 'She'} failed because you have summon protection on.\r\nType "
                "NOSUMMON to allow other players to summon you.\r\n"
            )
            ch.send(f"You failed because {victim.display_name()} has summon protection on.\r\n")
            mudlog(
                g,
                LogLevel.BRIEF,
                AdminLevel.IMMORTAL,
                True,
                f"{ch.display_name()} failed summoning {victim.display_name()} to {room_get_name(g, ch.in_room)}.",
            )
            return

    if has_flag(victim, MobFlag.NOSUMMON) or (
        victim.is_npc() and mag_newsaves(ch, victim, Spell.SUMMON, level, ch.aff_abils.intel)
    ):
        ch.send(SUMMON_FAIL)
        return

    act("$n disappears suddenly.", victim)
    victim.leave()
    char_to_room(victim, ch.in_room)
    act("$n arrives suddenly.", victim)
    act("$n has summoned you!", ch, vict=victim, to=To.VICT)
    _arrive(victim)


def spell_locate_object(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    # FIXME: This is broken. The spell parser routines took the argument the player gave to the spell and located an
    # object with that keyword. Since we're passed the object and not the keyword we can only guess at what the player
    # originally meant to search for. -gg
    g = ch.world
    if obj is None:
        ch.send("You sense nothing.\r\n")
        return

    name = fname(obj.name)
    j = level // 2
    for i in g.each_object():
        if not j > 0:
            break
        if not isname(name, i.name):
            continue
        ch.send(upper_first(i.short_description))
        carrier = i.carried_by
        worn = i.worn_by
        inside = i.in_obj
        if carrier is not None:
            ch.send(f" is being carried by {carrier.name_seen_by(ch)}.\r\n")
        elif i.in_room is not None:
            ch.send(f" is in {room_get_name(g, i.in_room)}.\r\n")
        elif inside is not None:
            ch.send(f" is in {inside.short_description}.\r\n")
        elif worn is not None:
            ch.send(f" is being worn by {worn.name_seen_by(ch)}.\r\n")
        else:
            ch.send("'s location is uncertain.\r\n")
        j -= 1

    if j == level // 2:
        ch.send("You sense nothing.\r\n")


def spell_charm(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    g = ch.world
    if victim is None:
        return

    if victim is ch:
        ch.send("You like yourself even better!\r\n")
    elif not victim.is_npc() and not has_flag(victim, PrefFlag.SUMMONABLE):
        ch.send("You fail because SUMMON protection is on!\r\n")
    elif has_flag(victim, AffFlag.SANCTUARY):
        ch.send("Your victim is protected by sanctuary!\r\n")
    elif has_flag(victim, MobFlag.NOCHARM):
        ch.send("Your victim resists!\r\n")
    elif has_flag(ch, AffFlag.CHARM):
        ch.send("You can't have any followers of your own!\r\n")
    elif has_flag(victim, AffFlag.CHARM) or level < victim.total_level():
        ch.send("You fail.\r\n")
    # player charming another player - no legal reason for this
    elif not g.config_info.play.pk_allowed and not victim.is_npc():
        ch.send("You fail - shouldn't be doing it anyway.\r\n")
    elif victim.race is Race.SAIYAN and rand_number(g, 1, 100) <= 90:
        ch.send("Your victim resists!\r\n")
    elif victim.would_follow_in_circle(ch):
        ch.send("Sorry, following in circles cannot be allowed.\r\n")
    elif mag_newsaves(ch, victim, Spell.CHARM_PERSON, level, ch.aff_abils.intel):
        ch.send("Your victim resists!\r\n")
    else:
        if victim.master is not None:
            victim.stop_following()
        victim.follow(ch)
        victim.master_id = ch.idnum

        af = Affect()
        af.type = Spell.CHARM_PERSON
        af.duration = 24 * 2
        if ch.aff_abils.cha:
            af.duration = af.duration * ch.aff_abils.cha
        if victim.aff_abils.intel:
            af.duration = af.duration // victim.aff_abils.intel
        af.modifier = 0
        af.location = Apply.NONE
        af.bitvector = AffFlag.CHARM
        victim.add_affect(af)

        act("Isn't $n just such a nice fellow?", ch, vict=victim, to=To.VICT)
        if victim.is_npc():
            set_flag(victim, MobFlag.SPEC, False)


def spell_identify(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    g = ch.world
    if obj is None:
        return
    kind = obj.type_flag
    bitbuf = kind.label
    ch.send(f"You feel informed:\r\nObject '{obj.short_description}', Item type: {bitbuf}\r\n")

    # quirk: tested the affects array's address, which is never null, so this always shows
    bitbuf = obj.bitvector.label_list() or "None "
    ch.send(f"Item will give you following abilities:  {bitbuf}\r\n")

    bitbuf = obj.extra_flags.label_list() or "None "
    ch.send(f"Item is: {bitbuf}\r\n")

    ch.send(f"Weight: {obj.weight}, Value: {obj.cost}, Rent: {obj.cost_per_day}, Min Level: {obj.level}\r\n")

    if kind in (ItemType.SCROLL, ItemType.SENSU):
        bitbuf = ""  # the spells, each after a space
        for val in (VAL_SCROLL_SPELL1, VAL_SCROLL_SPELL2, VAL_SCROLL_SPELL3):
            if obj.value[val] >= 1:
                bitbuf += f" {skill_name(obj.value[val])}"
        ch.send(f"This {kind.label} casts: {bitbuf}\r\n")
    elif kind in (ItemType.WAND, ItemType.STAFF):
        ch.send(
            f"This {kind.label} casts: {skill_name(obj.value[VAL_WAND_SPELL])}\r\nIt has "
            f"{obj.value[VAL_WAND_MAXCHARGES]} maximum charge{'' if obj.value[VAL_WAND_MAXCHARGES] == 1 else 's'} and "
            f"{obj.value[VAL_WAND_CHARGES]} remaining.\r\n"
        )
    elif kind == ItemType.WEAPON:
        ch.send(
            f"Damage Dice is '{obj.value[VAL_WEAPON_DAMDICE]}D{obj.value[VAL_WEAPON_DAMSIZE]}' for an average "
            "per-round damage of "
            f"{((obj.value[VAL_WEAPON_DAMSIZE] + 1) / 2.0) * obj.value[VAL_WEAPON_DAMDICE]:.1f}.\r\n"
        )
    elif kind == ItemType.ARMOR:
        ch.send(f"AC-apply is {obj.value[VAL_ARMOR_APPLYAC] / 10:.1f}\r\n")

    found = False
    for aff in obj.affected:
        if aff.location != Apply.NONE and aff.modifier != 0:
            if not found:
                ch.send("Can affect you as :\r\n")
                found = True
            bitbuf = aff.location.label
            if aff.location == Apply.FEAT:
                buf2 = f" ({g.feat_list[aff.specific].name})"
            elif aff.location == Apply.SKILL:
                buf2 = f" ({label_of(aff.specific)})"
            else:
                buf2 = ""
            ch.send(f"   Affects: {bitbuf}{buf2} By {aff.modifier}\r\n")


def spell_enchant_weapon(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    """Cannot use this spell on an equipped object or it will mess up the wielding character's hit/dam totals."""
    if obj is None:
        return
    # Either already enchanted or not a weapon.
    if obj.type_flag != ItemType.WEAPON or has_flag(obj, ExtraFlag.MAGIC):
        return
    # Make sure no other affections.
    if any(aff.location is not Apply.NONE for aff in obj.affected):
        return

    set_flag(obj, ExtraFlag.MAGIC, True)
    obj.set_affect(0, Apply.FISHING, 1 + int(level >= 18))  # (every place being empty)
    obj.set_affect(1, Apply.DAMAGE, 1 + int(level >= 20))

    if ch.is_good():
        set_flag(obj, ExtraFlag.ANTI_EVIL, True)
        act("$p glows blue.", ch, obj, to=To.ACTOR)
    elif ch.is_evil():
        set_flag(obj, ExtraFlag.ANTI_GOOD, True)
        act("$p glows red.", ch, obj, to=To.ACTOR)
    else:
        act("$p glows yellow.", ch, obj, to=To.ACTOR)


def spell_detect_poison(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    if victim is not None:
        if victim is ch:
            if has_flag(victim, AffFlag.POISON):
                ch.send("You can sense poison in your blood.\r\n")
            else:
                ch.send("You feel healthy.\r\n")
        elif has_flag(victim, AffFlag.POISON):
            act("You sense that $E is poisoned.", ch, vict=victim, to=To.ACTOR)
        else:
            act("You sense that $E is healthy.", ch, vict=victim, to=To.ACTOR)

    if obj is not None:
        if obj.type_flag in (ItemType.DRINK_CONTAINER, ItemType.FOUNTAIN, ItemType.FOOD):
            if obj.value[VAL_FOOD_POISON]:
                act("You sense that $p has been contaminated.", ch, obj, to=To.ACTOR)
            else:
                act("You sense that $p is safe for consumption.", ch, obj, to=To.ACTOR)
        else:
            ch.send("You sense that it should not be consumed.\r\n")


def spell_portal(level: int, ch: Character, victim: Character | None, obj: Object | None, arg: str) -> None:
    g = ch.world
    rm = nn(g.room(nn(victim).in_room))  # read before the check, as the C++ does
    if victim is None:
        return

    zone = rm.zone
    if not ch.can_edit_zone(zone) and has_flag(nn(zone), ZoneFlag.QUEST):
        ch.send("That target is in a quest zone.\r\n")
        return
    if has_flag(nn(zone), ZoneFlag.CLOSED) and ch.admlevel < AdminLevel.IMMORTAL:
        ch.send("That target is in a closed zone.\r\n")
        return
    if has_flag(nn(zone), ZoneFlag.NOIMMORT) and ch.admlevel < AdminLevel.GREATER_GOD:
        ch.send("That target is in a zone closed to all.\r\n")
        return

    # create the portal
    portal = nn(g.read_object(portal_object))
    portal.value[VAL_PORTAL_DEST] = raw_or_none(victim.in_room)
    portal.value[VAL_PORTAL_HEALTH] = 100
    portal.value[VAL_PORTAL_MAXHEALTH] = 100
    portal.timer = level // 10
    portal.add_unique_id()
    obj_to_room(portal, ch.in_room)
    act("$n opens a portal in thin air.", ch)
    act("You open a portal out of thin air.", ch, to=To.ACTOR)
    # create the portal at the other end
    tportal = nn(g.read_object(portal_object))
    tportal.value[VAL_PORTAL_DEST] = raw_or_none(ch.in_room)
    tportal.value[VAL_PORTAL_HEALTH] = 100
    tportal.value[VAL_PORTAL_MAXHEALTH] = 100
    tportal.timer = level // 10
    portal.add_unique_id()  # quirk: the first portal again, so the second has no unique id
    obj_to_room(tportal, victim.in_room)
    act("A shimmering portal appears out of thin air.", victim)
    act("A shimmering portal opens here for you.", victim, to=To.ACTOR)
