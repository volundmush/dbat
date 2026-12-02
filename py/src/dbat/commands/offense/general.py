"""The general offense commands, as libs/dbat/src/commands/offense/general.cpp: charge, powerup, rescue, assist, kill,
flee."""

from __future__ import annotations

from dbat.commands.act_movement import do_simple_move
from dbat.commands.base import Command, Name
from dbat.consts import (
    ADMLVL_IMMORT,
    NUM_OF_DIRS,
    POS_FIGHTING,
    POS_RESTING,
    POS_STANDING,
    PULSE_2SEC,
    AdminFlag,
    AffFlag,
    FindFlag,
    MobFlag,
    PlayerFlag,
    RoomFlag,
    abbr_dirs,
    act_to,
    aura_types,
    dirs,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import room_of
from dbat.net.messages import act, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld, obj_vnum, room_vnum
from dbat.systems.combat import hurt
from dbat.systems.fight import raw_kill, set_fighting, stop_fighting
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, parse_int, search_block, str_eq_nocase

__all__ = ["CmdAssist", "CmdCharge", "CmdFlee", "CmdKill", "CmdPowerup", "CmdRescue"]


def _aura_gone(g: GameWorld, ch: Character) -> None:
    r = rand_number(g, 1, 3)
    if r == 1:
        act(g, "$n@w's aura disappears.@n", True, ch, None, None, act_target(act_to.room))
    elif r == 2:
        act(g, "$n@w's aura fades.@n", True, ch, None, None, act_target(act_to.room))
    elif r == 3:
        act(g, "$n@w's aura flickers brightly before disappearing.@n", True, ch, None, None, act_target(act_to.room))
    else:
        act(g, "$n@w's aura disappears.@n", True, ch, None, None, act_target(act_to.room))


class CmdCharge(Command):
    """This handles charging for energy attacks"""

    names = (Name("charge", "char"),)
    min_position = POS_FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if has_flag(ch, PlayerFlag.AURALIGHT):
            ch.send("@WYou are concentrating too much on your aura to be able to charge.")
            return
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return
        if has_flag(ch, AffFlag.MBREAK):
            ch.send("Your mind is still strained from psychic attacks...\r\n")
            return
        if has_flag(ch, AffFlag.POISON):
            ch.send("You feel too sick from the poison to concentrate.\r\n")
            return
        if not arg:
            ch.send("Charge, yes. How much percent though?\r\n")
            ch.send("[ 1 - 100 | cancel | release]\r\n")
            return
        if str_eq_nocase("release", arg) and has_flag(ch, PlayerFlag.CHARGE) and ch.charge <= 0:
            ch.send("Try cancel instead, you have nothing charged up yet!\r\n")
            return
        if str_eq_nocase("release", arg) and has_flag(ch, PlayerFlag.CHARGE) and ch.charge > 0:
            ch.send("You stop charging and release your pent up energy.\r\n")
            _aura_gone(g, ch)
            ch.gain_ki(ch.charge, True)
            ch.charge = 0
            ch.chargeto = 0
            set_flag(ch, PlayerFlag.CHARGE, False)
            return
        if str_eq_nocase("release", arg) and ch.charge > 0:
            ch.send("You release your pent up energy.\r\n")
            _aura_gone(g, ch)
            ch.gain_ki(ch.charge, True)
            ch.charge = 0
            ch.chargeto = 0
            return
        if str_eq_nocase("cancel", arg) and has_flag(ch, PlayerFlag.CHARGE):
            ch.send("You stop charging.\r\n")
            _aura_gone(g, ch)
            set_flag(ch, PlayerFlag.CHARGE, False)
            ch.chargeto = 0
            return
        if str_eq_nocase("cancel", arg) and not has_flag(ch, PlayerFlag.CHARGE):
            ch.send("You are not even charging!\r\n")
            return
        if ch.current_ki() < ch.maximum_ki() // 100:
            ch.send("You don't even have enough ki!\r\n")
            return
        amt = parse_int(arg)
        if amt > 0:
            if amt >= 101:
                ch.send("You have set it too high!\r\n")
                return
            if has_flag(ch, AffFlag.SPIRITCONTROL):
                diff = 0
                if ch.current_ki() < ((ch.maximum_ki() * 0.01) * amt) + 1:
                    diff = int((((ch.maximum_ki() * 0.01) * amt) + 1) - ch.current_ki())
                chance = 15
                chance -= ch.skill(Skill.SPIRIT_CONTROL) // 10
                if chance < 10:
                    chance = 10
                elif chance > 15:
                    chance = 15

                if chance > rand_number(g, 1, 100):
                    ch.send("The rush of ki that you try to pool temporarily overwhelms you and you lose control!\r\n")
                    ch.remove_empty_affects_setting(AffFlag.SPIRITCONTROL)
                    return
                spiritcost = int(ch.maximum_ki() * 0.05)
                if ch.skill(Skill.SPIRIT_CONTROL) >= 100:
                    spiritcost = int(ch.maximum_ki() * 0.01)
                ch.reveal_hiding(0)
                ch.send(
                    "Your {} colored aura flashes up around you as you instantly take control of the ki you "
                    "needed!\r\n",
                    aura_types[ch.aura],
                )
                ch.send("@D[@RCost@D: @r{}@D]@n\r\n", add_commas(spiritcost))
                bloom = str_format("@wA {} aura flashes up brightly around $n@w!@n", aura_types[ch.aura])
                act(g, bloom, True, ch, None, None, act_target(act_to.room))
                ch.charge = int((((ch.maximum_ki() * 0.01) * amt) + 1) - diff)
                ch.lose_ki(int((((ch.maximum_ki() * 0.01) * amt) + 1) - diff + spiritcost), 0)
            else:
                ch.reveal_hiding(0)
                ch.send(
                    "You begin to charge some energy, as a {} aura begins to burn around you!\r\n", aura_types[ch.aura]
                )
                bloom = str_format("@wA {} aura flashes up brightly around $n@w!@n", aura_types[ch.aura])
                act(g, bloom, True, ch, None, None, act_target(act_to.room))
                ch.chargeto = int(((ch.maximum_ki() * 0.01) * amt) + 1)
                ch.charge += 1
                set_flag(ch, PlayerFlag.CHARGE, True)
        elif amt < 1 and ch.in_room != room_vnum(1562):
            ch.send("You have set it too low!\r\n")
            return
        else:
            ch.send("That is an invalid argument.\r\n")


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


def _powerup_begins(g: GameWorld, ch: Character) -> None:
    pl = ch.effective_maximum_power_level()
    to_char, to_room = next(((c, r) for below, c, r in _POWERUP_STARTS if pl < below), _POWERUP_TOP)
    act(g, to_char, True, ch, None, None, act_target(act_to.actor))
    act(g, to_room, True, ch, None, None, act_target(act_to.room))


class CmdPowerup(Command):
    names = (Name("powerup", "poweru"),)
    min_position = POS_FIGHTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            set_flag(ch, MobFlag.POWERUP, True)
            _powerup_begins(g, ch)
            return
        if has_flag(ch, PlayerFlag.AURALIGHT):
            ch.send("@WYou are concentrating too much on your aura to be able to power up.")
            return
        if ch.race is Race.ANDROID:
            ch.send("@WYou are an android, you do not powerup.@n")
            return
        if ch.suppression > 0:
            ch.send("@WYou currently have your powerlevel suppressed to {:d} percent.@n", ch.suppression)
            return
        if has_flag(ch, PlayerFlag.POWERUP):
            ch.send("@WYou stop powering up.@n")
            set_flag(ch, PlayerFlag.POWERUP, False)
            return
        if ch.current_power_level() >= ch.effective_maximum_power_level():
            ch.send("@WYou are already at max!@n")
            return
        if ch.current_ki() < ch.maximum_ki() // 20:
            ch.send("@WYou do not have enough ki to powerup!@n")
            return
        ch.reveal_hiding(0)
        _powerup_begins(g, ch)
        set_flag(ch, PlayerFlag.POWERUP, True)


class CmdRescue(Command):
    names = (Name("rescue", "rescu"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not arg:
            ch.send("Whom do you wish to rescue?\r\n")
            return
        helpee = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)
        if helpee is None:
            ch.send(g.config_info.play.NOPERSON)
        elif helpee is ch:
            ch.send("You can't help yourself any more than this!\r\n")
        elif helpee.fighting is None:
            ch.send("They are not fighting anyone!\r\n")
        elif ch.fighting is not None and not ch.is_npc():
            ch.send("You are a little too busy fighting for yourself!\r\n")
        else:
            opponent = nn(helpee.fighting)
            mobbonus = 0

            if ch.is_npc():
                mobbonus = int(ch.speed() * 0.2)
            if ch.speed() + mobbonus < opponent.speed() and rand_number(g, 1, 3) != 3:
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
            act(
                g,
                "@g$n@G leaps in front of @g$N@G and rescues $M!@n",
                True,
                ch,
                None,
                helpee,
                act_target(act_to.notvict),
            )
            stop_fighting(g, opponent)
            hurt(g, 0, 0, ch, opponent, None, rand_number(g, 1, ch.total_level()), 1)
            hurt(g, 0, 0, opponent, ch, None, rand_number(g, 1, ch.total_level()), 1)


class CmdAssist(Command):
    names = (Name("assist", "assis"),)
    min_position = POS_STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.fighting is not None:
            ch.send("You're already fighting!  How can you assist someone else?\r\n")
            return
        arg, _ = take_arg(argument)

        if not arg:
            ch.send("Whom do you wish to assist?\r\n")
            return
        helpee = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)
        if helpee is None:
            ch.send(g.config_info.play.NOPERSON)
        elif helpee is ch:
            ch.send("You can't help yourself any more than this!\r\n")
        else:
            # Hit the same enemy the person you're helping is.
            opponent = helpee.fighting
            if opponent is None:
                opponent = next((c for c in room_people(g, ch.in_room) if c.fighting is helpee), None)

            if opponent is None:
                act(g, "But nobody is fighting $M!", True, ch, None, helpee, act_target(act_to.actor))
            elif not ch.can_see(opponent):
                act(g, "You can't see who is fighting $M!", True, ch, None, helpee, act_target(act_to.actor))
            # prevent accidental pkill
            else:
                ch.reveal_hiding(0)
                ch.send("You join the fight!\r\n")
                act(g, "$N assists you!", False, helpee, None, ch, act_target(act_to.actor))
                act(g, "$n assists $N.", True, ch, None, helpee, act_target(act_to.notvict))
                if ch.fighting is None:
                    set_fighting(g, ch, opponent)
                if opponent.fighting is None:
                    set_fighting(g, opponent, ch)


class CmdKill(Command):
    names = (Name("kill", "kil"),)
    min_position = POS_FIGHTING
    min_admin = ADMLVL_IMMORT

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc() or not has_flag(ch, AdminFlag.INSTANTKILL):
            return
        arg, _ = take_arg(argument)

        if not arg:
            ch.send("Kill who?\r\n")
            return
        vict = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)
        if vict is None:
            ch.send("They aren't here.\r\n")
        elif ch is vict:
            ch.send("Your mother would be so sad.. :(\r\n")
        else:
            act(g, "You chop $M to pieces!  Ah!  The blood!", True, ch, None, vict, act_target(act_to.actor))
            act(g, "$N chops you to pieces!", True, vict, None, ch, act_target(act_to.actor))
            act(g, "$n brutally slays $N!", True, ch, None, vict, act_target(act_to.notvict))
            raw_kill(g, vict, ch)


class CmdFlee(Command):
    names = (Name("flee", "fl"),)
    min_position = POS_FIGHTING
    min_level = 1

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.position < POS_RESTING:
            ch.send("You are in pretty bad shape, unable to flee!\r\n")
            return

        if ch.grappling is not None:
            ch.send("You are grappling with someone!\r\n")
            return

        if ch.grappled is not None:
            ch.send("You are grappling with someone!\r\n")
            return

        if ch.absorbing is not None:
            ch.send("You are absorbing from someone!\r\n")
            return

        if ch.absorbby is not None:
            ch.send("You are being absorbed from by someone!\r\n")
            return

        if not ch.is_npc():
            fail = False
            for obj in room_contents(g, ch.in_room):
                if obj.kicharge > 0 and obj.user is ch:
                    fail = True
            if fail:
                ch.send("You are too busy controlling your attack!\r\n")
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
            if ch.can_go(attempt) and not has_flag(room_of(g, nn(ch.exit(attempt)).to_room), RoomFlag.DEATH):
                act(g, "$n panics, and attempts to flee!", True, ch, None, None, act_target(act_to.room))
                if ch.is_npc() and has_flag(room_of(g, nn(ch.exit(attempt)).to_room), RoomFlag.NOMOB):
                    return

                for wall in room_contents(g, ch.in_room):
                    if obj_get_vnum(g, wall) == obj_vnum(79) and wall.cost == attempt:
                        ch.send("That direction has a glacial wall blocking it.\r\n")
                        return

                if not ch.gets_past_blockers():
                    return

                absorbing = ch.absorbing
                if absorbing is not None:
                    ch.send("You are busy absorbing from {}!\r\n", absorbing.display_name())
                    return
                absorbby = ch.absorbby
                if absorbby is not None:
                    # quirk: reads the skill of whoever ch absorbs, who is no one here (the C++ crashes)
                    if axion_dice(g, 0) < nn(ch.absorbing).skill(Skill.ABSORB):  # pyright: ignore[reportUnknownMemberType]
                        ch.send("You are being held by {}, they are absorbing you!\r\n", absorbby.display_name())
                        absorbby.send("{} struggles in your grasp!\r\n", ch.display_name())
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
                    absorbby.absorbing = None
                    ch.absorbby = None
                if do_simple_move(g, ch, attempt, True):
                    ch.send("You flee head over heels.\r\n")
                    ch.wait = PULSE_2SEC
                else:
                    act(g, "$n tries to flee, but can't!", True, ch, None, None, act_target(act_to.room))
                    ch.wait = PULSE_2SEC
                return
        ch.send("PANIC!  You couldn't escape!\r\n")
