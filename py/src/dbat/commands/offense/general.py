"""The general offense commands, as libs/dbat/src/commands/offense/general.cpp: charge, powerup, rescue, assist, kill,
flee."""


from __future__ import annotations

from dbat.commands.act_movement import do_simple_move
from dbat.commands.command import ported
from dbat.consts import (
    NUM_OF_DIRS,
    POS_RESTING,
    PULSE_2SEC,
    SKILL_ABSORB,
    SKILL_SPIRITCONTROL,
    abbr_dirs,
    act_to,
    admin_flag,
    aff_flag,
    aura_types,
    dirs,
    find_flag,
    mob_flag,
    player_flag,
    room_flag,
)
from dbat.entities.accessors import (
    char_get_absorbby,
    char_get_absorbing,
    char_get_fighting,
    char_get_grappled,
    char_get_grappling,
    char_set_absorbby,
    char_set_absorbing,
    obj_get_kicharge,
    obj_get_user,
)
from dbat.entities.character_utils import (
    block_calc,
    char_adm_flagged,
    char_aff_flagged,
    char_can_go,
    char_can_see,
    char_get_exit,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_speedi,
    char_is_android,
    char_is_npc,
    char_mob_set,
    char_plr_flagged,
    char_plr_set,
    decCurKI,
    getCurKI,
    getCurPL,
    getEffMaxPL,
    getMaxKI,
    incCurKI,
    null_affect,
    reveal_hiding,
    send_to_char,
)
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_flagged
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, obj_vnum, room_vnum
from dbat.systems.combat import hurt
from dbat.systems.fight import raw_kill, set_fighting, stop_fighting
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import take_arg
from dbat.util.cint import cdiv, int32, nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, parse_int, search_block, str_eq_nocase

__all__ = ["do_assist", "do_charge", "do_flee", "do_kill", "do_powerup", "do_rescue"]


def _aura_gone(g: GameWorld, ch: char_data) -> None:
    r = rand_number(g, 1, 3)
    if r == 1:
        act(g, "$n@w's aura disappears.@n", True, ch, None, None, act_target(act_to.room))
    elif r == 2:
        act(g, "$n@w's aura fades.@n", True, ch, None, None, act_target(act_to.room))
    elif r == 3:
        act(g, "$n@w's aura flickers brightly before disappearing.@n", True, ch, None, None, act_target(act_to.room))
    else:
        act(g, "$n@w's aura disappears.@n", True, ch, None, None, act_target(act_to.room))


@ported("do_charge")
def do_charge(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """This handles charging for energy attacks"""
    arg, _ = take_arg(argument)

    if char_plr_flagged(ch, player_flag.auralight):
        send_to_char(g, ch, "@WYou are concentrating too much on your aura to be able to charge.")
        return
    if char_plr_flagged(ch, player_flag.healt):
        send_to_char(g, ch, "You are inside a healing tank!\r\n")
        return
    if char_aff_flagged(ch, aff_flag.mbreak):
        send_to_char(g, ch, "Your mind is still strained from psychic attacks...\r\n")
        return
    if char_aff_flagged(ch, aff_flag.poison):
        send_to_char(g, ch, "You feel too sick from the poison to concentrate.\r\n")
        return
    if not arg:
        send_to_char(g, ch, "Charge, yes. How much percent though?\r\n")
        send_to_char(g, ch, "[ 1 - 100 | cancel | release]\r\n")
        return
    if str_eq_nocase("release", arg) and char_plr_flagged(ch, player_flag.charge) and ch.charge <= 0:
        send_to_char(g, ch, "Try cancel instead, you have nothing charged up yet!\r\n")
        return
    if str_eq_nocase("release", arg) and char_plr_flagged(ch, player_flag.charge) and ch.charge > 0:
        send_to_char(g, ch, "You stop charging and release your pent up energy.\r\n")
        _aura_gone(g, ch)
        incCurKI(g, ch, ch.charge, True)
        ch.charge = 0
        ch.chargeto = 0
        char_plr_set(ch, player_flag.charge, False)
        return
    if str_eq_nocase("release", arg) and ch.charge > 0:
        send_to_char(g, ch, "You release your pent up energy.\r\n")
        _aura_gone(g, ch)
        incCurKI(g, ch, ch.charge, True)
        ch.charge = 0
        ch.chargeto = 0
        return
    if str_eq_nocase("cancel", arg) and char_plr_flagged(ch, player_flag.charge):
        send_to_char(g, ch, "You stop charging.\r\n")
        _aura_gone(g, ch)
        char_plr_set(ch, player_flag.charge, False)
        ch.chargeto = 0
        return
    if str_eq_nocase("cancel", arg) and not char_plr_flagged(ch, player_flag.charge):
        send_to_char(g, ch, "You are not even charging!\r\n")
        return
    if getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 100):
        send_to_char(g, ch, "You don't even have enough ki!\r\n")
        return
    amt = parse_int(arg)
    if amt > 0:
        if amt >= 101:
            send_to_char(g, ch, "You have set it too high!\r\n")
            return
        if char_aff_flagged(ch, aff_flag.spiritcontrol):
            diff = 0
            if getCurKI(g, ch) < ((getMaxKI(g, ch) * 0.01) * amt) + 1:
                diff = int((((getMaxKI(g, ch) * 0.01) * amt) + 1) - getCurKI(g, ch))
            chance = 15
            chance -= cdiv(char_get_skill(ch, SKILL_SPIRITCONTROL), 10)
            if chance < 10:
                chance = 10
            elif chance > 15:
                chance = 15

            if chance > rand_number(g, 1, 100):
                send_to_char(
                    g, ch, "The rush of ki that you try to pool temporarily overwhelms you and you lose control!\r\n"
                )
                null_affect(g, ch, aff_flag.spiritcontrol)
                return
            spiritcost = int(getMaxKI(g, ch) * 0.05)
            if char_get_skill(ch, SKILL_SPIRITCONTROL) >= 100:
                spiritcost = int(getMaxKI(g, ch) * 0.01)
            reveal_hiding(g, ch, 0)
            send_to_char(
                g,
                ch,
                "Your {} colored aura flashes up around you as you instantly take control of the ki you needed!\r\n",
                aura_types[ch.aura],
            )
            send_to_char(g, ch, "@D[@RCost@D: @r{}@D]@n\r\n", add_commas(spiritcost))
            bloom = str_format("@wA {} aura flashes up brightly around $n@w!@n", aura_types[ch.aura])
            act(g, bloom, True, ch, None, None, act_target(act_to.room))
            ch.charge = int((((getMaxKI(g, ch) * 0.01) * amt) + 1) - diff)
            decCurKI(g, ch, int((((getMaxKI(g, ch) * 0.01) * amt) + 1) - diff + spiritcost), 0)
        else:
            reveal_hiding(g, ch, 0)
            send_to_char(
                g,
                ch,
                "You begin to charge some energy, as a {} aura begins to burn around you!\r\n",
                aura_types[ch.aura],
            )
            bloom = str_format("@wA {} aura flashes up brightly around $n@w!@n", aura_types[ch.aura])
            act(g, bloom, True, ch, None, None, act_target(act_to.room))
            ch.chargeto = int(((getMaxKI(g, ch) * 0.01) * amt) + 1)
            ch.charge += 1
            char_plr_set(ch, player_flag.charge, True)
    elif amt < 1 and ch.in_room != room_vnum(1562):
        send_to_char(g, ch, "You have set it too low!\r\n")
        return
    else:
        send_to_char(g, ch, "That is an invalid argument.\r\n")


# How a powerup shakes the area, by the max PL below which it does: (below, to the user, to the room)
_POWERUP_STARTS = (
    (
        50000,
        "@RYou begin to powerup, and air billows outward around you!@n",
        "@R$n begins to powerup, and air billows outward around $m!@n",
    ),
    (
        500000,
        "@RYou begin to powerup, and loose objects are lifted into the air!@n",
        "@R$n begins to powerup, and loose objects are lifted into the air!@n",
    ),
    (
        5000000,
        "@RYou begin to powerup, and torrents of energy crackle around you!@n",
        "@R$n begins to powerup, and torrents of energy crackle around $m!@n",
    ),
    (
        50000000,
        "@RYou begin to powerup, and the entire area begins to shudder!@n",
        "@R$n begins to powerup, and the entire area begins to shudder!@n",
    ),
    (
        100000000,
        "@RYou begin to powerup, and massive cracks begin to form beneath you!@n",
        "@R$n begins to powerup, and massive cracks begin to form beneath $m!@n",
    ),
    (
        300000000,
        "@RYou begin to powerup, and everything around you shudders from the power!@n",
        "@R$n begins to powerup, and everything around $m shudders from the power!@n",
    ),
)
_POWERUP_TOP = (
    "@RYou begin to powerup, and the very air around you begins to burn!@n",
    "@R$n begins to powerup, and the very air around $m begins to burn!@n",
)


def _powerup_begins(g: GameWorld, ch: char_data) -> None:
    pl = getEffMaxPL(g, ch)
    to_char, to_room = next(((c, r) for below, c, r in _POWERUP_STARTS if pl < below), _POWERUP_TOP)
    act(g, to_char, True, ch, None, None, act_target(act_to.actor))
    act(g, to_room, True, ch, None, None, act_target(act_to.room))


@ported("do_powerup")
def do_powerup(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        char_mob_set(ch, mob_flag.powerup, True)
        _powerup_begins(g, ch)
        return
    if char_plr_flagged(ch, player_flag.auralight):
        send_to_char(g, ch, "@WYou are concentrating too much on your aura to be able to power up.")
        return
    if char_is_android(ch):
        send_to_char(g, ch, "@WYou are an android, you do not powerup.@n")
        return
    if ch.suppression > 0:
        send_to_char(g, ch, "@WYou currently have your powerlevel suppressed to {:d} percent.@n", ch.suppression)
        return
    if char_plr_flagged(ch, player_flag.powerup):
        send_to_char(g, ch, "@WYou stop powering up.@n")
        char_plr_set(ch, player_flag.powerup, False)
        return
    if getCurPL(g, ch) >= getEffMaxPL(g, ch):
        send_to_char(g, ch, "@WYou are already at max!@n")
        return
    if getCurKI(g, ch) < cdiv(getMaxKI(g, ch), 20):
        send_to_char(g, ch, "@WYou do not have enough ki to powerup!@n")
        return
    reveal_hiding(g, ch, 0)
    _powerup_begins(g, ch)
    char_plr_set(ch, player_flag.powerup, True)


@ported("do_rescue")
def do_rescue(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Whom do you wish to rescue?\r\n")
        return
    helpee = get_char_vis(g, ch, search_target(arg), find_flag.char_room)
    if helpee is None:
        send_to_char(g, ch, g.config_info.play.NOPERSON)
    elif helpee is ch:
        send_to_char(g, ch, "You can't help yourself any more than this!\r\n")
    elif char_get_fighting(g, helpee) is None:
        send_to_char(g, ch, "They are not fighting anyone!\r\n")
    elif char_get_fighting(g, ch) is not None and not char_is_npc(ch):
        send_to_char(g, ch, "You are a little too busy fighting for yourself!\r\n")
    else:
        opponent = nn(char_get_fighting(g, helpee))
        mobbonus = 0

        if char_is_npc(ch):
            mobbonus = int32(int(char_get_speedi(g, ch) * 0.2))
        if char_get_speedi(g, ch) + mobbonus < char_get_speedi(g, opponent) and rand_number(g, 1, 3) != 3:
            act(
                g,
                "@GYou leap towards @g$N@G and try to rescue $M but are too slow!@n",
                True,
                ch,
                None,
                helpee,
                act_target(act_to.actor),
            )
            act(
                g,
                "@g$n@G leaps towards you! $n is too slow and fails to rescue you!@n",
                True,
                ch,
                None,
                helpee,
                act_target(act_to.vict),
            )
            act(
                g,
                "@g$n@G leaps towards @g$N@G and tries to rescue $M but is too slow!@n",
                True,
                ch,
                None,
                helpee,
                act_target(act_to.notvict),
            )
            return
        act(g, "@GYou leap in front of @g$N@G and rescue $M!@n", True, ch, None, helpee, act_target(act_to.actor))
        act(g, "@g$n@G leaps in front of you! You are rescued!@n", True, ch, None, helpee, act_target(act_to.vict))
        act(g, "@g$n@G leaps in front of @g$N@G and rescues $M!@n", True, ch, None, helpee, act_target(act_to.notvict))
        stop_fighting(g, opponent)
        hurt(g, 0, 0, ch, opponent, None, rand_number(g, 1, char_get_level(ch)), 1)
        hurt(g, 0, 0, opponent, ch, None, rand_number(g, 1, char_get_level(ch)), 1)


@ported("do_assist")
def do_assist(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_fighting(g, ch) is not None:
        send_to_char(g, ch, "You're already fighting!  How can you assist someone else?\r\n")
        return
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Whom do you wish to assist?\r\n")
        return
    helpee = get_char_vis(g, ch, search_target(arg), find_flag.char_room)
    if helpee is None:
        send_to_char(g, ch, g.config_info.play.NOPERSON)
    elif helpee is ch:
        send_to_char(g, ch, "You can't help yourself any more than this!\r\n")
    else:
        # Hit the same enemy the person you're helping is.
        opponent = char_get_fighting(g, helpee)
        if opponent is None:
            opponent = next((c for c in room_people(g, ch.in_room) if char_get_fighting(g, c) is helpee), None)

        if opponent is None:
            act(g, "But nobody is fighting $M!", True, ch, None, helpee, act_target(act_to.actor))
        elif not char_can_see(g, ch, opponent):
            act(g, "You can't see who is fighting $M!", True, ch, None, helpee, act_target(act_to.actor))
        # prevent accidental pkill
        else:
            reveal_hiding(g, ch, 0)
            send_to_char(g, ch, "You join the fight!\r\n")
            act(g, "$N assists you!", False, helpee, None, ch, act_target(act_to.actor))
            act(g, "$n assists $N.", True, ch, None, helpee, act_target(act_to.notvict))
            if char_get_fighting(g, ch) is None:
                set_fighting(g, ch, opponent)
            if char_get_fighting(g, opponent) is None:
                set_fighting(g, opponent, ch)


@ported("do_kill")
def do_kill(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch) or not char_adm_flagged(ch, admin_flag.instantkill):
        return
    arg, _ = take_arg(argument)

    if not arg:
        send_to_char(g, ch, "Kill who?\r\n")
        return
    vict = get_char_vis(g, ch, search_target(arg), find_flag.char_room)
    if vict is None:
        send_to_char(g, ch, "They aren't here.\r\n")
    elif ch is vict:
        send_to_char(g, ch, "Your mother would be so sad.. :(\r\n")
    else:
        act(g, "You chop $M to pieces!  Ah!  The blood!", True, ch, None, vict, act_target(act_to.actor))
        act(g, "$N chops you to pieces!", True, vict, None, ch, act_target(act_to.actor))
        act(g, "$n brutally slays $N!", True, ch, None, vict, act_target(act_to.notvict))
        raw_kill(g, vict, ch)


@ported("do_flee")
def do_flee(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if ch.position < POS_RESTING:
        send_to_char(g, ch, "You are in pretty bad shape, unable to flee!\r\n")
        return

    if char_get_grappling(g, ch) is not None:
        send_to_char(g, ch, "You are grappling with someone!\r\n")
        return

    if char_get_grappled(g, ch) is not None:
        send_to_char(g, ch, "You are grappling with someone!\r\n")
        return

    if char_get_absorbing(g, ch) is not None:
        send_to_char(g, ch, "You are absorbing from someone!\r\n")
        return

    if char_get_absorbby(g, ch) is not None:
        send_to_char(g, ch, "You are being absorbed from by someone!\r\n")
        return

    if not char_is_npc(ch):
        fail = False
        for obj in room_contents(g, ch.in_room):
            if obj_get_kicharge(obj) > 0 and obj_get_user(g, obj) is ch:
                fail = True
        if fail:
            send_to_char(g, ch, "You are too busy controlling your attack!\r\n")
            return

    for _ in range(12):
        if arg:
            if search_block(arg, dirs, False) > -1:
                attempt = search_block(arg, dirs, False)
            elif search_block(arg, abbr_dirs, False) > -1:
                attempt = search_block(arg, abbr_dirs, False)
            else:
                attempt = rand_number(g, 0, NUM_OF_DIRS - 1)  # Select a random direction
        else:
            attempt = rand_number(g, 0, NUM_OF_DIRS - 1)  # Select a random direction
        if char_can_go(g, ch, attempt) and not room_flagged(
            g, nn(char_get_exit(g, ch, attempt)).to_room, room_flag.death
        ):
            act(g, "$n panics, and attempts to flee!", True, ch, None, None, act_target(act_to.room))
            if char_is_npc(ch) and room_flagged(g, nn(char_get_exit(g, ch, attempt)).to_room, room_flag.nomob):
                return

            for wall in room_contents(g, ch.in_room):
                if obj_get_vnum(g, wall) == obj_vnum(79) and wall.cost == attempt:
                    send_to_char(g, ch, "That direction has a glacial wall blocking it.\r\n")
                    return

            if not block_calc(g, ch):
                return

            absorbing = char_get_absorbing(g, ch)
            if absorbing is not None:
                send_to_char(g, ch, "You are busy absorbing from {}!\r\n", char_get_name(absorbing))
                return
            absorbby = char_get_absorbby(g, ch)
            if absorbby is not None:
                # quirk: reads the skill of whoever ch absorbs, who is no one here (the C++ crashes)
                if axion_dice(g, 0) < char_get_skill(nn(char_get_absorbing(g, ch)), SKILL_ABSORB):
                    send_to_char(
                        g, ch, "You are being held by {}, they are absorbing you!\r\n", char_get_name(absorbby)
                    )
                    send_to_char(g, absorbby, "{} struggles in your grasp!\r\n", char_get_name(ch))
                    ch.wait = PULSE_2SEC
                    return
                act(
                    g,
                    "@c$N@W manages to break loose of @C$n's@W hold!@n",
                    True,
                    absorbby,
                    None,
                    ch,
                    act_target(act_to.notvict),
                )
                act(
                    g,
                    "@WYou manage to break loose of @C$n's@W hold!@n",
                    True,
                    absorbby,
                    None,
                    ch,
                    act_target(act_to.vict),
                )
                act(
                    g,
                    "@c$N@W manages to break loose of your hold!@n",
                    True,
                    absorbby,
                    None,
                    ch,
                    act_target(act_to.actor),
                )
                char_set_absorbing(absorbby, None)
                char_set_absorbby(ch, None)
            if do_simple_move(g, ch, attempt, True):
                send_to_char(g, ch, "You flee head over heels.\r\n")
                ch.wait = PULSE_2SEC
            else:
                act(g, "$n tries to flee, but can't!", True, ch, None, None, act_target(act_to.room))
                ch.wait = PULSE_2SEC
            return
    send_to_char(g, ch, "PANIC!  You couldn't escape!\r\n")
