"""Limits and gains, as libs/dbat/src/systems/local_limits.cpp: so far set_title() and run_autowiz(), which making a
player uses."""

from __future__ import annotations

from dbat.consts import ADMLVL_IMMORT, DRUNK, HUNGER, LOG_BRF, THIRST, WEAR_SH, act_to, aff_flag, player_flag, room_flag
from dbat.db.players.aliases import write_aliases
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_class_level,
    char_get_conditions,
    char_get_equipment,
    char_get_exp,
    char_get_invis_level,
    char_get_linker,
    char_get_mindlink,
    char_set_class_level,
    char_set_conditions,
    char_set_exp,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_get_class,
    char_get_level,
    char_get_name,
    char_in_arena,
    char_is_android,
    char_is_demon,
    char_is_halfbreed,
    char_is_human,
    char_is_kanassan,
    char_is_npc,
    char_plr_flagged,
    gainBaseKI,
    gainBasePL,
    gainBaseST,
    send_to_char,
)
from dbat.entities.iterate import each_char, room_people
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_flagged, room_get_timed, room_set_timed
from dbat.structs import GameWorld, char_data, obj_vnum, room_vnum
from dbat.systems.class_ import advance_level, level_exp
from dbat.systems.fight import death_cry
from dbat.util.cint import int32, nn
from dbat.util.log import log_death_trap, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import add_commas
from dbat.vnum import opt_le

__all__ = [
    "gain_condition",
    "gain_exp",
    "gain_exp_regardless",
    "gain_level",
    "run_autowiz",
    "set_title",
    "timed_dt",
]


def set_title(g: GameWorld, ch: char_data | None, title: str) -> None:
    """quirk: titles are disabled, and setting one only says so."""
    if ch is not None:
        send_to_char(
            g, ch, "Title is disabled for the time being while Iovan works on a brand new and fancier title system.\r\n"
        )


def run_autowiz(g: GameWorld) -> None:
    """Rewrites the wizlist and immlist with the autowiz program, if the config says to."""
    if g.config_info.autowiz.use_autowiz:
        raise NotImplementedError("running autowiz (an outside program) and rebooting the wizlists")


def timed_dt(g: GameWorld, ch: char_data | None) -> None:
    """With no ch, every room's death-trap timer counted down and each player in a timed death trap checked (BY
    -WELCOR); with ch, ch's room's timer started, or its people killed if it has run out."""
    from dbat.entities.extract import extract_char  # extract reaches the limits

    if ch is None:
        for rrnum in g.rooms.vnums():
            room_set_timed(g, rrnum, room_get_timed(g, rrnum) - (room_get_timed(g, rrnum) != -1))
        for vict in each_char(g):
            if char_is_npc(vict) or vict.in_room is None or not room_flagged(g, vict.in_room, room_flag.timed_dt):
                continue
            timed_dt(g, vict)
        return

    if room_get_timed(g, ch.in_room) < 0:
        room_set_timed(g, ch.in_room, rand_number(g, 2, 5))
        return

    if room_get_timed(g, ch.in_room) == 0:
        for vict in room_people(g, ch.in_room):
            if char_is_npc(vict) or char_get_admlevel(vict) >= ADMLVL_IMMORT:
                continue
            if char_plr_flagged(vict, player_flag.notdeadyet):  # the dead already: extract_char() just sets it
                continue
            log_death_trap(g, vict)
            death_cry(g, vict)
            extract_char(g, vict)


def _mind_read(g: GameWorld, ch: char_data, gain: int, wide: bool) -> tuple[int, int]:
    """Some of ch's gain taken by whoever reads ch's mind, if their levels are near enough: the gain left, and the
    amount read (0 for none). The read is held to an int at under level 100, as the C++ holds it."""
    from dbat.net.messages import act, act_target

    reader = nn(char_get_mindlink(g, ch))
    if char_get_level(ch) + 20 < char_get_level(reader) or char_get_level(ch) - 20 > char_get_level(reader):
        send_to_char(g, reader, "The level difference between the two of you is too great to gain from mind read.\r\n")
        return gain, 0
    act(g, "@GYou've absorbed some new experiences from @W$n@G!@n", False, ch, None, reader, act_target(act_to.vict))
    read = int(gain * 0.12) if wide else int32(int(gain * 0.12))
    gain -= read
    given = read if read != 0 else 1
    gain_exp(g, reader, given)
    act(
        g,
        "@RYou sense that @W$N@R has stolen some of your experiences with $S mind!@n",
        False,
        ch,
        None,
        reader,
        act_target(act_to.actor),
    )
    return gain, read


def gain_exp(g: GameWorld, ch: char_data, gain: int) -> None:
    """Experience gained (or lost): capped, shared with a mind reader, and at level 100 turned into PL, ki and
    stamina instead."""
    gain = min(gain, 20000000)

    if char_in_arena(g, ch):
        send_to_char(g, ch, "EXP CANCEL: You can not gain experience from the arena.\r\n")
        return

    if char_aff_flagged(ch, aff_flag.wunjo):
        gain = int(gain + gain * 0.15)
    if char_plr_flagged(ch, player_flag.immortal):
        gain = int(gain * 0.95)

    diff = int(gain * 0.15)

    if not char_is_npc(ch) and char_get_level(ch) < 1:
        return

    if char_is_npc(ch):
        # A kill pays at least 1, which can be more than the mob had.
        char_set_exp(ch, max(0, char_get_exp(ch) + gain))
        return

    if gain > 0:
        gain = min(g.config_info.play.max_exp_gain, gain)  # put a cap on the max gain per kill
        obj = char_get_equipment(ch, WEAR_SH)
        if obj is not None and obj_get_vnum(g, obj) == obj_vnum(1127):
            spar = gain
            gain = int(gain + gain * 2.5)
            spar = gain - spar
            send_to_char(g, ch, "@D[@BBooster EXP@W: @G+{}@D]\r\n", add_commas(spar))
        if char_get_level(ch) < 100:
            if char_get_mindlink(g, ch) is not None and gain > 0 and not char_get_linker(ch):
                gain, _ = _mind_read(g, ch, gain, False)
            difff = level_exp(ch, char_get_level(ch) + 1) * 5
            if (
                char_get_level(ch) <= 90
                and (
                    level_exp(ch, char_get_level(ch) + 1) - (char_get_exp(ch) + gain)
                    <= (level_exp(ch, char_get_level(ch) + 1) - difff)
                )
            ) or (char_get_level(ch) >= 91 and level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) <= -1):
                send_to_char(g, ch, "@WYou -@RNEED@W- to @ylevel@W you can't hold any more experience.@n\r\n")
            else:
                char_set_exp(ch, char_get_exp(ch) + gain)
        if char_get_level(ch) < 100 and char_get_exp(ch) >= level_exp(ch, char_get_level(ch) + 1):
            send_to_char(g, ch, "@rYou have earned enough experience to gain a @ylevel@r.@n\r\n")

        if char_get_level(ch) == 100 and char_get_admlevel(ch) < 1:
            if char_is_kanassan(ch) or char_is_demon(ch):
                diff = int(diff * 1.3)
            if char_is_android(ch):
                diff = int(diff * 1.2)
            if char_get_mindlink(g, ch) is not None and gain > 0 and not char_get_linker(ch):
                gain, read = _mind_read(g, ch, gain, True)
                diff = int(diff - read * 0.15)
            if rand_number(g, 1, 5) >= 2:
                gainBasePL(ch, int(diff * 0.8) if char_is_human(ch) else diff, False)
                send_to_char(g, ch, "@D[@G+@Y{} @RPL@D]@n ", add_commas(diff))
            if rand_number(g, 1, 5) >= 2:
                gainBaseST(ch, int(diff * 0.85) if char_is_halfbreed(ch) else diff, False)
                send_to_char(g, ch, "@D[@G+@Y{} @gSTA@D]@n ", add_commas(diff))
            if rand_number(g, 1, 5) >= 2:
                gainBaseKI(ch, diff, False)
                send_to_char(g, ch, "@D[@G+@Y{} @CKi@D]@n", add_commas(diff))
    elif gain < 0:
        gain = max(-g.config_info.play.max_exp_loss, gain)  # Cap max exp lost per death
        char_set_exp(ch, char_get_exp(ch) + gain)
        if char_get_exp(ch) < 0:
            char_set_exp(ch, 0)


_HUNGRY = {1: "You are extremely hungry!\r\n", 9: "You are hungry!\r\n", 19: "You could use something to eat.\r\n"}
_THIRSTY = {
    1: "You are extremely thirsty!\r\n",
    9: "Your throat is pretty dry!\r\n",
    19: "You could use something to drink.\r\n",
}


def gain_condition(g: GameWorld, ch: char_data, condition: int, value: int) -> None:
    """A player's hunger, thirst or drunkenness changed by value (held to 0 to 48), and what they feel of it."""
    if char_is_npc(ch) or char_is_android(ch):
        return
    if char_get_conditions(g, ch, condition) < 0:
        return
    if opt_le(ch.in_room, room_vnum(1)):
        return
    if char_plr_flagged(ch, player_flag.writing):
        return

    intoxicated = char_get_conditions(g, ch, DRUNK) > 0
    now = char_get_conditions(g, ch, condition)
    if now >= 0:
        if value > 0:
            char_set_conditions(g, ch, condition, 48 if now + value > 48 else now + value)
        else:
            char_set_conditions(g, ch, condition, 0 if now + value < 0 else now + value)

    now = char_get_conditions(g, ch, condition)
    if condition == HUNGER:
        said = next((says for first, says in _HUNGRY.items() if first <= now <= first + 2), None)
        if said is not None:
            send_to_char(g, ch, said)
    elif condition == THIRST:
        said = next((says for first, says in _THIRSTY.items() if first <= now <= first + 2), None)
        if said is not None:
            send_to_char(g, ch, said)
    elif condition == DRUNK and intoxicated and char_get_conditions(g, ch, DRUNK) <= 0:
        send_to_char(g, ch, "You are now sober.\r\n")


def gain_level(g: GameWorld, ch: char_data, whichclass: int) -> None:
    """ch a level up, if their experience is enough."""
    if whichclass < 0:
        whichclass = char_get_class(ch)
    if char_get_level(ch) < 100 and char_get_exp(ch) >= level_exp(ch, char_get_level(ch) + 1):
        char_set_class_level(ch, char_get_class_level(ch) + 1)
        advance_level(g, ch, whichclass)
        mudlog(g, LOG_BRF, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True, "{} advanced level to level {:d}.",
               char_get_name(ch), char_get_level(ch))  # fmt: skip
        send_to_char(g, ch, "You rise a level!\r\n")
        char_set_exp(ch, char_get_exp(ch) - level_exp(ch, char_get_level(ch)))
        write_aliases(g, ch)
        save_char(g, ch)


def gain_exp_regardless(g: GameWorld, ch: char_data, gain: int) -> None:
    """Experience gained (or lost) past any cap: a player rising as many levels as it makes."""
    is_altered = False
    num_levels = 0

    gain = int(gain * float(g.config_info.play.exp_multiplier))
    char_set_exp(ch, char_get_exp(ch) + gain)
    if char_get_exp(ch) < 0:
        char_set_exp(ch, 0)

    if not char_is_npc(ch):
        while char_get_level(ch) < g.config_info.play.level_cap - 1 and char_get_exp(ch) >= level_exp(
            ch, char_get_level(ch) + 1
        ):
            char_set_class_level(ch, char_get_class_level(ch) + 1)
            num_levels += 1
            advance_level(g, ch, char_get_class(ch))
            is_altered = True

        if is_altered:
            mudlog(g, LOG_BRF, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True,
                   "{} advanced {:d} level{} to level {:d}.", char_get_name(ch), num_levels,
                   "" if num_levels == 1 else "s", char_get_level(ch))  # fmt: skip
            if num_levels == 1:
                send_to_char(g, ch, "You rise a level!\r\n")
            else:
                send_to_char(g, ch, "You rise {:d} levels!\r\n", num_levels)
