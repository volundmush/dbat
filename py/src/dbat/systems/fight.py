"""Fighting, as libs/dbat/src/systems/fight.cpp: so far update_pos() and stop_fighting(), which the script commands
need. The rest is P5."""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import (
    ITEM_OTHER,
    NUM_OF_DIRS,
    POS_DEAD,
    POS_INCAP,
    POS_MORTALLYW,
    POS_SITTING,
    POS_STANDING,
    POS_STUNNED,
    aff_flag,
    extra_flag,
    player_flag,
    wear_flag,
)
from dbat.entities.accessors import (
    char_get_fighting,
    char_get_in_room,
    char_get_master,
    obj_set_cost_per_day,
    obj_set_description,
    obj_set_in_room,
    obj_set_item_number,
    obj_set_name,
    obj_set_short_description,
    obj_set_type_flag,
    obj_set_value,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_can_go,
    char_get_name,
    char_is_andsix,
    char_is_bardock,
    char_is_dabura,
    char_is_frieza,
    char_is_jinto,
    char_is_kabito,
    char_is_krane,
    char_is_kurzak,
    char_is_nail,
    char_is_piccolo,
    char_is_roshi,
    char_is_tapion,
    char_is_tsuna,
    char_plr_flagged,
    char_plr_set,
    char_true_race_name,
    getCurPL,
    incCurLFPercent,
    send_to_char,
)
from dbat.entities.object_utils import obj_extra_set, obj_wear_set
from dbat.entities.objects import add_unique_id, create_obj
from dbat.entities.relocate import obj_to_room
from dbat.entities.room_utils import room_get_dir_option
from dbat.structs import GameWorld, char_data
from dbat.util.cint import nn
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number

__all__ = [
    "death_cry",
    "group_bonus",
    "remove_limb",
    "stop_fighting",
    "update_pos",
]


def update_pos(g: GameWorld, victim: char_data) -> None:
    """victim's position as their PL has it: standing, stunned, incapacitated, mortally wounded or dead."""
    if char_aff_flagged(victim, aff_flag.knocked):
        return
    if getCurPL(g, victim) > 0 and victim.position > POS_STUNNED:
        return
    if victim.position == POS_SITTING and char_get_fighting(g, victim) is not None:
        return
    if getCurPL(g, victim) > 0:
        victim.position = POS_STANDING
    elif getCurPL(g, victim) <= -11:
        victim.position = POS_DEAD
    elif getCurPL(g, victim) <= -6:
        victim.position = POS_MORTALLYW
    elif getCurPL(g, victim) <= -3:
        victim.position = POS_INCAP
    else:
        victim.position = POS_STUNNED


def stop_fighting(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.character_utils import char_aff_set, char_is_npc

    if char_is_npc(ch):
        ch.combo = -1
        ch.combhits = 0
    g.combat_list.remove(ch.id, ch)
    ch.fighting_uid = 0
    if char_aff_flagged(ch, aff_flag.position):
        char_aff_set(ch, aff_flag.position, False)
    update_pos(g, ch)


# The senseis whose group bonus each number is (2 up), as group_bonus() of type 2 tells them
_SENSEI_BONUSES: tuple[Callable[[char_data], bool], ...] = (
    char_is_roshi, char_is_krane, char_is_bardock, char_is_nail, char_is_kabito, char_is_andsix, char_is_tapion,
    char_is_frieza, char_is_tsuna, char_is_piccolo, char_is_kurzak, char_is_jinto, char_is_dabura,
)  # fmt: skip


def _sensei_bonus(ch: char_data) -> int:
    return next((n for n, is_ in enumerate(_SENSEI_BONUSES, 2) if is_(ch)), 0)


def group_bonus(g: GameWorld, ch: char_data, type_: int) -> int:
    """What being in a group gives ch: type 0 or 1, a follower's life force swelling at a comrade's death; type 2, the
    number of the leader's sensei's bonus (1 for none, 0 out of a group)."""
    from dbat.entities.iterate import char_followers

    if not char_aff_flagged(ch, aff_flag.group):
        return 0

    if ch.followers:
        for fol in char_followers(g, ch):
            if not char_aff_flagged(fol, aff_flag.group):
                continue
            if type_ in (0, 1):
                incCurLFPercent(g, fol, 0.25 if type_ == 0 else 0.4, True)
                send_to_char(g, fol, "@CIncensed by the death of your comrade your life force swells!@n")
                return 1
            if type_ == 2:
                bonus = _sensei_bonus(ch)
                if bonus:
                    return bonus
            return 0
        return 0
    master = char_get_master(g, ch)
    if master is not None:
        if not char_aff_flagged(master, aff_flag.group):
            return 0
        if type_ == 0:
            group_bonus(g, master, 0)
        elif type_ == 2:
            bonus = _sensei_bonus(master)
            if bonus:
                return bonus
        return 1
    return 0


def death_cry(g: GameWorld, ch: char_data) -> None:
    """The rooms around ch hear them die."""
    from dbat.net.messages import send_to_room

    for door in range(NUM_OF_DIRS):
        if char_can_go(g, ch, door):
            send_to_room(
                g,
                nn(room_get_dir_option(g, ch.in_room, door)).to_room,
                "Your blood freezes as you hear someone's death cry.\r\n",
            )


def remove_limb(g: GameWorld, vict: char_data, num: int) -> None:
    """A body part of vict's (0 head, 1-4 arms and legs, 5 and 6 tails) left lying in their room."""
    body_part = create_obj(g)
    obj_set_item_number(body_part, None)
    obj_set_in_room(body_part, None)
    match num:
        case 0:
            part = str_format("@C{}@w's bloody head@n", char_get_name(vict))
            buf = str_format("{} bloody head", char_get_name(vict))
        case 1:
            part = str_format("@w{} right arm@n", char_true_race_name(vict))
            buf = "right arm"
            if char_plr_flagged(vict, player_flag.crarm):
                char_plr_set(vict, player_flag.crarm, False)
        case 2:
            part = str_format("@w{} left arm@n", char_true_race_name(vict))
            buf = "left arm"
            if char_plr_flagged(vict, player_flag.clarm):
                char_plr_set(vict, player_flag.clarm, False)
        case 3:
            part = str_format("@w{} right leg@n", char_true_race_name(vict))
            buf = "right leg"
            if char_plr_flagged(vict, player_flag.crleg):
                char_plr_set(vict, player_flag.crleg, False)
        case 4:
            part = str_format("@w{} left leg@n", char_true_race_name(vict))
            buf = "left leg"
            if char_plr_flagged(vict, player_flag.clleg):
                char_plr_set(vict, player_flag.clleg, False)
        case 5 | 6:
            part = str_format("@wA {} tail@n", char_true_race_name(vict))
            buf = "tail"
        case _:
            part = str_format("@w{} body part@n", char_true_race_name(vict))
            buf = "body part"
    obj_set_name(body_part, buf)
    buf2 = str_format("@wA {} is lying here@n", part) if num > 0 else str_format("{}@w is lying here@n", part)
    obj_set_description(body_part, buf2)
    obj_set_short_description(body_part, part)
    obj_set_type_flag(body_part, ITEM_OTHER)
    obj_wear_set(body_part, wear_flag.take, True)
    obj_extra_set(body_part, extra_flag.unique_save, True)
    obj_set_value(body_part, 0, 0)
    obj_set_value(body_part, 1, 0)
    obj_set_value(body_part, 2, 0)
    obj_set_value(body_part, 3, 0)
    obj_set_value(body_part, 4, 1)
    obj_set_value(body_part, 5, 1)
    obj_set_weight(body_part, rand_number(g, 4, 10))
    obj_set_cost_per_day(body_part, 0)
    add_unique_id(g, body_part)
    obj_to_room(g, body_part, char_get_in_room(vict))
