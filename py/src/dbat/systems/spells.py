"""Spells and skills, as libs/dbat/src/systems/spells.cpp: the manual spells and the skill rolls."""

# ruff: noqa: E501, SIM108 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    APPLY_ACCURACY,
    APPLY_DAMAGE,
    APPLY_FEAT,
    APPLY_NONE,
    APPLY_SKILL,
    CLASS_KABITO,
    ITEM_ARMOR,
    ITEM_DRINKCON,
    ITEM_FOOD,
    ITEM_FOUNTAIN,
    ITEM_POTION,
    ITEM_SCROLL,
    ITEM_STAFF,
    ITEM_WAND,
    ITEM_WEAPON,
    LIQ_SLIME,
    LIQ_WATER,
    LOG_BRF,
    MAX_OBJ_AFFECT,
    NUM_CLASSES,
    SEX_MALE,
    SKILL_HIDE,
    SKILL_LISTEN,
    SKILL_SPOT,
    SKILL_TABLE_SIZE,
    SPELL_CHARM,
    SPELL_SUMMON,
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
    act_to,
    aff_flag,
    apply_types,
    extra_flag,
    item_types,
    mob_flag,
    player_flag,
    portal_object,
    pref_flag,
    room_flag,
    skill_flag,
    skill_kind,
    zone_flag,
)
from dbat.flag_set import flag_names
from dbat.name_table import type_name
from dbat.structs import GameWorld, affected_type, char_data, obj_data
from dbat.util.cfloat import float32
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import fname, parse_int, upper_first
from dbat.vnum import raw_or_none
lazy from dbat.commands.act_item import name_from_drinkcon, name_to_drinkcon, weight_change_object
lazy from dbat.commands.command import acmd
lazy from dbat.commands.informative.look import look_at_room
lazy from dbat.dg.dg_triggers import entry_memory_mtrigger, greet_memory_mtrigger, greet_mtrigger
lazy from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_aff_abils_cha,
    char_get_aff_abils_intel,
    char_get_idnum,
    char_get_in_room,
    char_get_master,
    char_get_sex,
    char_set_master_id,
    obj_get_bitvector,
    obj_get_carried_by,
    obj_get_cost,
    obj_get_cost_per_day,
    obj_get_extra_flags,
    obj_get_in_obj,
    obj_get_in_room,
    obj_get_level,
    obj_get_name,
    obj_get_short_description,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
    obj_get_worn_by,
    obj_set_timer,
    obj_set_value,
)
lazy from dbat.entities.affect import affect_to_char
lazy from dbat.entities.character_utils import (
    add_follower,
    char_aff_flagged,
    char_get_class_ranks,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_is_evil,
    char_is_good,
    char_is_mutant,
    char_is_npc,
    char_is_saiyan,
    char_mob_flagged,
    char_mob_set,
    char_pers,
    char_plr_flagged,
    char_prf_flagged,
    circle_follow,
    send_to_char,
    stop_follower,
)
lazy from dbat.entities.iterate import each_obj
lazy from dbat.entities.object_utils import obj_extra_flagged, obj_extra_set
lazy from dbat.entities.objects import add_unique_id, read_object
lazy from dbat.entities.relocate import char_from_room, char_to_room, obj_to_room
lazy from dbat.entities.room_utils import room_flagged, room_get_dir_option, room_get_name, room_of
lazy from dbat.entities.zone_utils import zone_flagged
lazy from dbat.net.messages import act, act_target
lazy from dbat.olc.genolc import can_edit_zone
lazy from dbat.systems.magic import mag_newsaves
lazy from dbat.systems.search import isname
lazy from dbat.systems.spell_parser import skill_name

__all__ = [
    "art_abundant_step",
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


# Special spells appear below. Each takes (g, level, ch, victim, obj, arg), as the C++'s ASPELL() does. ch is never
# None (call_magic()'s caster), so the C++'s tests of it are left out.


def spell_create_water(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    if obj is None:
        return
    if obj_get_type_flag(obj) == ITEM_DRINKCON:
        if obj_get_value(obj, VAL_DRINKCON_LIQUID) != LIQ_WATER and obj_get_value(obj, VAL_DRINKCON_HOWFULL) != 0:
            name_from_drinkcon(g, obj)
            obj_set_value(obj, VAL_DRINKCON_LIQUID, LIQ_SLIME)
            name_to_drinkcon(g, obj, LIQ_SLIME)
        else:
            water = max(obj_get_value(obj, VAL_DRINKCON_CAPACITY) - obj_get_value(obj, VAL_DRINKCON_HOWFULL), 0)
            if water > 0:
                if obj_get_value(obj, VAL_DRINKCON_HOWFULL) >= 0:
                    name_from_drinkcon(g, obj)
                obj_set_value(obj, VAL_DRINKCON_LIQUID, LIQ_WATER)
                obj_set_value(obj, VAL_DRINKCON_HOWFULL, obj_get_value(obj, VAL_DRINKCON_HOWFULL) + water)
                name_to_drinkcon(g, obj, LIQ_WATER)
                weight_change_object(g, obj, water)
                act(g, "$p is filled.", False, ch, obj, None, act_target(act_to.actor))


def _arrive(g: GameWorld, victim: char_data) -> None:
    look_at_room(g, char_get_in_room(victim), victim, 0)
    entry_memory_mtrigger(g, victim)
    greet_mtrigger(g, victim, -1)
    greet_memory_mtrigger(g, victim)


def spell_recall(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    if victim is None or char_is_npc(victim):
        return
    act(g, "$n disappears.", True, victim, None, None, act_target(act_to.room))
    char_from_room(g, victim)
    char_to_room(g, victim, g.r_mortal_start_room)
    act(g, "$n appears in the middle of the room.", True, victim, None, None, act_target(act_to.room))
    _arrive(g, victim)


def spell_teleport(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    if victim is None or char_is_npc(victim):
        return
    while True:
        to_room = g.rooms.nth(rand_number(g, 0, len(g.rooms) - 1))
        # quirk: reads room_flag.house alone, meant room_flag.private_, room_flag.death or room_flag.godroom: their
        # numbers or-ed as bits, 9 | 1 | 10 is 11, so teleport may land in a death trap
        if not room_flagged(g, to_room, room_flag.house):
            break
    act(g, "$n slowly fades out of existence and is gone.", False, victim, None, None, act_target(act_to.room))
    char_from_room(g, victim)
    char_to_room(g, victim, to_room)
    act(g, "$n slowly fades into existence.", False, victim, None, None, act_target(act_to.room))
    _arrive(g, victim)


SUMMON_FAIL = "You failed.\r\n"


def spell_summon(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    if victim is None:
        return
    if char_get_level(victim) > level + 3:
        send_to_char(g, ch, SUMMON_FAIL)
        return

    if not g.config_info.play.pk_allowed:
        if char_mob_flagged(victim, mob_flag.aggressive):
            act(g, "As the words escape your lips and $N travels\r\n"
                "through time and space towards you, you realize that $E is\r\n"
                "aggressive and might harm you, so you wisely send $M back.",
                False, ch, None, victim, act_target(act_to.actor))  # fmt: skip
            return
        if (
            not char_is_npc(victim)
            and not char_prf_flagged(g, victim, pref_flag.summonable)
            and not char_plr_flagged(victim, player_flag.killer)
        ):
            send_to_char(g, victim, str_format(
                "{} just tried to summon you to: {}.\r\n{} failed because you have summon protection on.\r\nType "
                "NOSUMMON to allow other players to summon you.\r\n",
                char_get_name(ch), room_get_name(g, char_get_in_room(ch)),
                "He" if char_get_sex(ch) == SEX_MALE else "She"))  # fmt: skip
            send_to_char(g, ch, str_format("You failed because {} has summon protection on.\r\n",
                                           char_get_name(victim)))  # fmt: skip
            mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, str_format("{} failed summoning {} to {}.", char_get_name(ch),
                   char_get_name(victim), room_get_name(g, char_get_in_room(ch))))  # fmt: skip
            return

    if char_mob_flagged(victim, mob_flag.nosummon) or (
        char_is_npc(victim) and mag_newsaves(ch, victim, SPELL_SUMMON, level, char_get_aff_abils_intel(ch))
    ):
        send_to_char(g, ch, SUMMON_FAIL)
        return

    act(g, "$n disappears suddenly.", True, victim, None, None, act_target(act_to.room))
    char_from_room(g, victim)
    char_to_room(g, victim, char_get_in_room(ch))
    act(g, "$n arrives suddenly.", True, victim, None, None, act_target(act_to.room))
    act(g, "$n has summoned you!", False, ch, None, victim, act_target(act_to.vict))
    _arrive(g, victim)


def spell_locate_object(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    # FIXME: This is broken. The spell parser routines took the argument the player gave to the spell and located an
    # object with that keyword. Since we're passed the object and not the keyword we can only guess at what the player
    # originally meant to search for. -gg
    if obj is None:
        send_to_char(g, ch, "You sense nothing.\r\n")
        return

    name = fname(obj_get_name(obj))
    j = cdiv(level, 2)
    for i in each_obj(g):
        if not j > 0:
            break
        if not isname(name, obj_get_name(i)):
            continue
        send_to_char(g, ch, upper_first(obj_get_short_description(i)))
        carrier = obj_get_carried_by(i)
        worn = obj_get_worn_by(i)
        inside = obj_get_in_obj(i)
        if carrier is not None:
            send_to_char(g, ch, str_format(" is being carried by {}.\r\n", char_pers(g, carrier, ch)))
        elif obj_get_in_room(i) is not None:
            send_to_char(g, ch, str_format(" is in {}.\r\n", room_get_name(g, obj_get_in_room(i))))
        elif inside is not None:
            send_to_char(g, ch, str_format(" is in {}.\r\n", obj_get_short_description(inside)))
        elif worn is not None:
            send_to_char(g, ch, str_format(" is being worn by {}.\r\n", char_pers(g, worn, ch)))
        else:
            send_to_char(g, ch, "'s location is uncertain.\r\n")
        j -= 1

    if j == cdiv(level, 2):
        send_to_char(g, ch, "You sense nothing.\r\n")


def spell_charm(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    if victim is None:
        return

    if victim is ch:
        send_to_char(g, ch, "You like yourself even better!\r\n")
    elif not char_is_npc(victim) and not char_prf_flagged(g, victim, pref_flag.summonable):
        send_to_char(g, ch, "You fail because SUMMON protection is on!\r\n")
    elif char_aff_flagged(victim, aff_flag.sanctuary):
        send_to_char(g, ch, "Your victim is protected by sanctuary!\r\n")
    elif char_mob_flagged(victim, mob_flag.nocharm):
        send_to_char(g, ch, "Your victim resists!\r\n")
    elif char_aff_flagged(ch, aff_flag.charm):
        send_to_char(g, ch, "You can't have any followers of your own!\r\n")
    elif char_aff_flagged(victim, aff_flag.charm) or level < char_get_level(victim):
        send_to_char(g, ch, "You fail.\r\n")
    # player charming another player - no legal reason for this
    elif not g.config_info.play.pk_allowed and not char_is_npc(victim):
        send_to_char(g, ch, "You fail - shouldn't be doing it anyway.\r\n")
    elif char_is_saiyan(victim) and rand_number(g, 1, 100) <= 90:
        send_to_char(g, ch, "Your victim resists!\r\n")
    elif circle_follow(g, victim, ch):
        send_to_char(g, ch, "Sorry, following in circles cannot be allowed.\r\n")
    elif mag_newsaves(ch, victim, SPELL_CHARM, level, char_get_aff_abils_intel(ch)):
        send_to_char(g, ch, "Your victim resists!\r\n")
    else:
        if char_get_master(g, victim) is not None:
            stop_follower(g, victim)
        add_follower(g, victim, ch)
        char_set_master_id(victim, char_get_idnum(ch))

        af = affected_type()
        af.type = SPELL_CHARM
        af.duration = 24 * 2
        if char_get_aff_abils_cha(ch):
            af.duration = af.duration * char_get_aff_abils_cha(ch)
        if char_get_aff_abils_intel(victim):
            af.duration = cdiv(af.duration, char_get_aff_abils_intel(victim))
        af.modifier = 0
        af.location = 0
        af.bitvector = aff_flag.charm
        affect_to_char(g, victim, af)

        act(g, "Isn't $n just such a nice fellow?", False, ch, None, victim, act_target(act_to.vict))
        if char_is_npc(victim):
            char_mob_set(victim, mob_flag.spec, False)


def spell_identify(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    if obj is None:
        return
    kind = obj_get_type_flag(obj)
    bitbuf = type_name(item_types, kind)
    send_to_char(g, ch, str_format("You feel informed:\r\nObject '{}', Item type: {}\r\n",
                                   obj_get_short_description(obj), bitbuf))  # fmt: skip

    # quirk: tested the affects array's address, which is never null, so this always shows
    bitbuf = flag_names(obj_get_bitvector(obj))
    send_to_char(g, ch, str_format("Item will give you following abilities:  {}\r\n", bitbuf))

    bitbuf = flag_names(obj_get_extra_flags(obj))
    send_to_char(g, ch, str_format("Item is: {}\r\n", bitbuf))

    send_to_char(g, ch, str_format("Weight: {:d}, Value: {:d}, Rent: {:d}, Min Level: {:d}\r\n", obj_get_weight(obj),
                                   obj_get_cost(obj), obj_get_cost_per_day(obj), obj_get_level(obj)))  # fmt: skip

    if kind in (ITEM_SCROLL, ITEM_POTION):
        bitbuf = ""  # the spells, each after a space
        for val in (VAL_SCROLL_SPELL1, VAL_SCROLL_SPELL2, VAL_SCROLL_SPELL3):
            if obj_get_value(obj, val) >= 1:
                bitbuf += str_format(" {}", skill_name(g, obj_get_value(obj, val)))
        send_to_char(g, ch, str_format("This {} casts: {}\r\n", item_types[kind], bitbuf))
    elif kind in (ITEM_WAND, ITEM_STAFF):
        send_to_char(g, ch, str_format(
            "This {} casts: {}\r\nIt has {:d} maximum charge{} and {:d} remaining.\r\n", item_types[kind],
            skill_name(g, obj_get_value(obj, VAL_WAND_SPELL)), obj_get_value(obj, VAL_WAND_MAXCHARGES),
            "" if obj_get_value(obj, VAL_WAND_MAXCHARGES) == 1 else "s", obj_get_value(obj, VAL_WAND_CHARGES)))  # fmt: skip
    elif kind == ITEM_WEAPON:
        send_to_char(g, ch, str_format(
            "Damage Dice is '{:d}D{:d}' for an average per-round damage of {:.1f}.\r\n",
            obj_get_value(obj, VAL_WEAPON_DAMDICE), obj_get_value(obj, VAL_WEAPON_DAMSIZE),
            ((obj_get_value(obj, VAL_WEAPON_DAMSIZE) + 1) / 2.0) * obj_get_value(obj, VAL_WEAPON_DAMDICE)))  # fmt: skip
    elif kind == ITEM_ARMOR:
        send_to_char(g, ch, str_format("AC-apply is {:.1f}\r\n",
                                       float32(float32(obj_get_value(obj, VAL_ARMOR_APPLYAC)) / 10)))  # fmt: skip

    found = False
    for i in range(MAX_OBJ_AFFECT):
        aff = obj.affected[i]
        if aff.location != APPLY_NONE and aff.modifier != 0:
            if not found:
                send_to_char(g, ch, "Can affect you as :\r\n")
                found = True
            bitbuf = type_name(apply_types, aff.location)
            if aff.location == APPLY_FEAT:
                buf2 = str_format(" ({})", g.feat_list[aff.specific].name)
            elif aff.location == APPLY_SKILL:
                buf2 = str_format(" ({})", g.spell_info[aff.specific].name)
            else:
                buf2 = ""
            send_to_char(g, ch, str_format("   Affects: {}{} By {:d}\r\n", bitbuf, buf2, aff.modifier))


def spell_enchant_weapon(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    """Cannot use this spell on an equipped object or it will mess up the wielding character's hit/dam totals."""
    if obj is None:
        return
    # Either already enchanted or not a weapon.
    if obj_get_type_flag(obj) != ITEM_WEAPON or obj_extra_flagged(obj, extra_flag.magic):
        return
    # Make sure no other affections.
    for i in range(MAX_OBJ_AFFECT):
        if obj.affected[i].location != APPLY_NONE:
            return

    obj_extra_set(obj, extra_flag.magic, True)
    for i in range(MAX_OBJ_AFFECT):
        if obj.affected[i].location == APPLY_NONE:
            obj.affected[i].location = APPLY_ACCURACY
            obj.affected[i].modifier = 1 + int(level >= 18)
            break
    for i in range(MAX_OBJ_AFFECT):
        if obj.affected[i].location == APPLY_NONE:
            obj.affected[i].location = APPLY_DAMAGE
            obj.affected[i].modifier = 1 + int(level >= 20)
            break

    if char_is_good(ch):
        obj_extra_set(obj, extra_flag.anti_evil, True)
        act(g, "$p glows blue.", False, ch, obj, None, act_target(act_to.actor))
    elif char_is_evil(ch):
        obj_extra_set(obj, extra_flag.anti_good, True)
        act(g, "$p glows red.", False, ch, obj, None, act_target(act_to.actor))
    else:
        act(g, "$p glows yellow.", False, ch, obj, None, act_target(act_to.actor))


def spell_detect_poison(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    if victim is not None:
        if victim is ch:
            if char_aff_flagged(victim, aff_flag.poison):
                send_to_char(g, ch, "You can sense poison in your blood.\r\n")
            else:
                send_to_char(g, ch, "You feel healthy.\r\n")
        elif char_aff_flagged(victim, aff_flag.poison):
            act(g, "You sense that $E is poisoned.", False, ch, None, victim, act_target(act_to.actor))
        else:
            act(g, "You sense that $E is healthy.", False, ch, None, victim, act_target(act_to.actor))

    if obj is not None:
        if obj_get_type_flag(obj) in (ITEM_DRINKCON, ITEM_FOUNTAIN, ITEM_FOOD):
            if obj_get_value(obj, VAL_FOOD_POISON):
                act(g, "You sense that $p has been contaminated.", False, ch, obj, None, act_target(act_to.actor))
            else:
                act(g, "You sense that $p is safe for consumption.", False, ch, obj, None,
                    act_target(act_to.actor))  # fmt: skip
        else:
            send_to_char(g, ch, "You sense that it should not be consumed.\r\n")


def spell_portal(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    rm = nn(room_of(g, char_get_in_room(nn(victim))))  # read before the check, as the C++ does
    if victim is None:
        return

    zone = rm.zone
    if not can_edit_zone(g, ch, zone) and zone_flagged(g, nn(zone), zone_flag.quest):
        send_to_char(g, ch, "That target is in a quest zone.\r\n")
        return
    if zone_flagged(g, nn(zone), zone_flag.closed) and char_get_admlevel(ch) < ADMLVL_IMMORT:
        send_to_char(g, ch, "That target is in a closed zone.\r\n")
        return
    if zone_flagged(g, nn(zone), zone_flag.noimmort) and char_get_admlevel(ch) < ADMLVL_GRGOD:
        send_to_char(g, ch, "That target is in a zone closed to all.\r\n")
        return

    # create the portal
    portal = nn(read_object(g, portal_object))
    obj_set_value(portal, VAL_PORTAL_DEST, raw_or_none(char_get_in_room(victim)))
    obj_set_value(portal, VAL_PORTAL_HEALTH, 100)
    obj_set_value(portal, VAL_PORTAL_MAXHEALTH, 100)
    obj_set_timer(portal, cdiv(level, 10))
    add_unique_id(g, portal)
    obj_to_room(g, portal, char_get_in_room(ch))
    act(g, "$n opens a portal in thin air.", True, ch, None, None, act_target(act_to.room))
    act(g, "You open a portal out of thin air.", True, ch, None, None, act_target(act_to.actor))
    # create the portal at the other end
    tportal = nn(read_object(g, portal_object))
    obj_set_value(tportal, VAL_PORTAL_DEST, raw_or_none(char_get_in_room(ch)))
    obj_set_value(tportal, VAL_PORTAL_HEALTH, 100)
    obj_set_value(tportal, VAL_PORTAL_MAXHEALTH, 100)
    obj_set_timer(tportal, cdiv(level, 10))
    add_unique_id(g, portal)  # quirk: the first portal again, so the second has no unique id
    obj_to_room(g, tportal, char_get_in_room(victim))
    act(g, "A shimmering portal appears out of thin air.", True, victim, None, None, act_target(act_to.room))
    act(g, "A shimmering portal opens here for you.", True, victim, None, None, act_target(act_to.actor))


def art_abundant_step(
    g: GameWorld, level: int, ch: char_data, victim: char_data | None, obj: obj_data | None, arg: str
) -> None:
    steps = 0
    i = 0
    r = char_get_in_room(ch)
    max_ = 10 + cdiv(char_get_class_ranks(ch, CLASS_KABITO), 2)
    p = arg
    do_move = acmd("do_move")

    def digit_next() -> bool:
        return bool(p) and p[0] in "0123456789"

    def alpha_next() -> bool:
        return bool(p) and ("a" <= p[0] <= "z" or "A" <= p[0] <= "Z")

    def skip_to_word() -> None:
        nonlocal p
        while p and not digit_next() and not alpha_next():
            p = p[1:]

    skip_to_word()
    if not p:
        send_to_char(g, ch, "You must give directions from your current location. Examples:\r\n  w w nw n e\r\n  2w nw n e\r\n")  # fmt: skip
        return

    while p:
        skip_to_word()
        if digit_next():
            rep = parse_int(p)
            while digit_next():
                p = p[1:]
        else:
            rep = 1
        # quirk: with no word left (something after the last one), i is the last direction, taken once more
        if alpha_next():
            word = ""
            while alpha_next():
                word += p[0].lower()
                p = p[1:]
            i = 1
            while g.complete_cmd_info[i].command_pointer is do_move and g.complete_cmd_info[i].sort_as != word:
                i += 1
            if g.complete_cmd_info[i].command_pointer is do_move:
                i = g.complete_cmd_info[i].subcmd - 1
            else:
                i = -1
        if i > -1:
            while rep != 0:
                rep -= 1
                steps += 1
                if steps > max_:
                    break
                exit_ = room_get_dir_option(g, r, i)
                if exit_ is None:
                    send_to_char(g, ch, "Invalid step. Skipping.\r\n")
                    break
                nextroom = exit_.to_room
                if nextroom is None:
                    break
                r = nextroom
        if steps > max_:
            break

    send_to_char(g, ch, "Your will bends reality as you travel through the ethereal plane.\r\n")
    act(g, "$n is suddenly absent.", True, ch, None, None, act_target(act_to.room))
    char_from_room(g, ch)
    char_to_room(g, ch, r)
    act(g, "$n is suddenly present.", True, ch, None, None, act_target(act_to.room))
    look_at_room(g, char_get_in_room(ch), ch, 0)
