"""Racial and special abilities, as libs/dbat/src/commands/other/abilities.cpp (split from act.other.c): willpower,
infuse, paralyze, taisha, kuraiiro, candy, future, suppress, hasshuken, implant, fury, majinize, spit, absorb,
regenerate, kaioken, zanzoken, eyec, solar flare, heal, barrier, instant transmission, transform, aid and aura.

Starting a fight (set_fighting) or a death (die) raises until fighting is ported (P5h)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.combat.death import die
from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import find_char, reject
from dbat.commands.movement import handle_teleport
from dbat.consts import (
    PULSE_1SEC,
    PULSE_2SEC,
    PULSE_3SEC,
    PULSE_4SEC,
    AdminLevel,
    AffFlag,
    Apply,
    BonusTrait,
    ExtraFlag,
    FindFlag,
    Limb,
    MobFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    act_to,
)
from dbat.db.players.pfile import save_char
from dbat.dg.messages import send_to_zone
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_people
from dbat.entities.objects import obj_get_vnum, read_object
from dbat.entities.room_utils import (
    room_get_gravity,
    room_get_light,
    room_of,
    room_set_light,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.olc.genzon import find_zone_by_thing
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell
from dbat.structs import GameWorld, affected_type, obj_vnum, room_vnum
from dbat.systems.broadcast import send_to_scouter, send_to_sense
from dbat.systems.class_ import level_exp
from dbat.systems.fight import set_fighting
from dbat.systems.races import (
    race_check_can_transform,
    race_check_trans_unlock,
    race_current_form,
    race_display_forms,
    race_display_trans_req,
    race_echo_revert,
    race_echo_transform,
    race_find_form,
    race_flag_to_tier,
)
from dbat.systems.search import get_char_vis, search_target
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, parse_int, str_eq_nocase
from dbat.vnum import opt_ge, opt_le, raw_or_none
lazy from dbat.commands.offense.general import CmdCharge

__all__ = [
    "CmdAbsorb",
    "CmdAid",
    "CmdAura",
    "CmdBarrier",
    "CmdCandy",
    "CmdCloseeyes",
    "CmdFury",
    "CmdFuture",
    "CmdHasshuken",
    "CmdHeal",
    "CmdImplant",
    "CmdInfuse",
    "CmdInstant",
    "CmdKaioken",
    "CmdKuraiiro",
    "CmdMajinize",
    "CmdParalyze",
    "CmdRegenerate",
    "CmdSolarflare",
    "CmdSpit",
    "CmdSuppress",
    "CmdTaisha",
    "CmdTransform",
    "CmdWill",
    "CmdZanzoken",
]


class CmdWill(Command):
    names = (Name("will", "wil"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if ch.majinize <= 0:
            ch.send("You are not majinized and have no need to reclaim full control of your own will.\r\n")
            return
        # each that's lacking is said
        fail = False
        if ch.practice_points < (200 if ch.total_level() >= 100 else 100):
            ch.send("You do not have enough PS to focus your attempt to break free.\r\n")
            fail = True
        if ch.exp < level_exp(ch, ch.total_level() + 1) and ch.total_level() < 100:
            ch.send("You need a full level's worth of experience stored up to try and break free.\r\n")
            fail = True
        if fail:
            return

        def pay() -> None:
            ch.exp = 0
            ch.practice_points = ch.practice_points - (200 if ch.total_level() >= 100 else 100)

        pay()
        failed = rand_number(g, 10, 100) - ch.aff_abils.intel > 60
        if failed:
            ch.reveal_hiding(0)  # which rolls dice of its own, so after the roll
            act(
                g,
                "@WYou focus all your knowledge and will on breaking free. Dark purple energy swirls around your body and the M on your forehead burns brightly. After a few moments you give up, having failed to overcome the majinization!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@W$n focuses hard with $s eyes closed. Dark purple energy swirls around $s body and the M on $s head burns brightly. After a few moments $n seems to give up and the commotion dies down.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        pay()  # quirk: success costs it all again
        ch.reveal_hiding(0)
        act(
            g,
            "@WYou focus all your knowledge and will on breaking free. Dark purple energy swirls around your body and the M on your forehead burns brightly. After a few moments the ground splits beneath you and while letting out a piercing scream the M disappears from your forehead! You are free while still keeping the boost you had recieved from the majinization!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@W$n focuses hard with $s eyes closed. Dark purple energy swirls around $s body and the M on $s head burns brightly. After a few moments the ground beneath $n splits and $e lets out a piercing scream. The M on $s forehead disappears!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.majinize = 3


class CmdInfuse(Command):
    names = (Name("infuse", "infus"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.knows_skill(Skill.INFUSE):
            return
        if has_flag(ch, AffFlag.INFUSE):
            act(g, "You stop infusing ki into your attacks.", True, ch, None, None, act_target(act_to.actor))
            act(g, "$n stops infusing ki into $s attacks.", True, ch, None, None, act_target(act_to.room))
            set_flag(ch, AffFlag.INFUSE, False)
            return
        if ch.current_ki() < ch.maximum_ki() // 100:
            ch.send("You don't have enough ki to infuse into your attacks!\r\n")
            return
        ch.reveal_hiding(0)
        act(g, "You start infusing ki into your attacks.", True, ch, None, None, act_target(act_to.actor))
        act(g, "$n starts infusing ki into $s attacks.", True, ch, None, None, act_target(act_to.room))
        set_flag(ch, AffFlag.INFUSE, True)
        ch.lose_ki(ch.maximum_ki() // 100, 0)


class CmdParalyze(Command):
    names = (Name("paralyze", "paralyz"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.knows_skill(Skill.PARALYZE):
            return
        if not arg:
            ch.send("Who are you wanting to paralyze?\r\n")
            return
        if not ch.limbs_usable(0):
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "That target isn't here.\r\n")
        if self.reject(vict):
            return
        if not ch.can_kill(vict, None, 0):
            return
        if has_flag(vict, AffFlag.PARA):
            ch.send("They are already partially paralyzed!\r\n")
            return
        if ch.current_ki() < vict.current_power_level() // 10 + ch.maximum_ki() // 20:
            ch.send("You realize you can't paralyze them. You don't have enough ki to restrain them!\r\n")
            return

        prob, perc = ch.skill(Skill.PARALYZE), axion_dice(g, 0)
        if ch.speed() * 2 < vict.speed():
            prob -= 10
        if ch.speed() + ch.speed() / 2 < vict.speed():
            prob -= 5
        cost = vict.current_power_level() // 6 + ch.maximum_ki() // 20

        if vict.has_bonus(BonusTrait.INSOMNIAC):
            ch.lose_ki(cost, 0)
            act_triple(
                g,
                act_msgs(
                    "@RYou focus ki and point both your arms at @r$N@R. However $N seems to shake off your paralysis attack!@n",
                    "@r$n @Rfocuses ki and points both $s arms at YOU! Your insomnia makes you immune to $s feeble paralysis attempt.@n",
                    "@r$n @Rfocuses ki and points both $s arms at @r$N@R. However $N seems to shake off $s paralysis attack!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            return
        ch.reveal_hiding(0)
        if prob < perc:
            act_triple(
                g,
                act_msgs(
                    "@RYou focus ki and point both your arms at @r$N@R. However $E manages to avoid your attempt to paralyze $M!@n",
                    "@r$n @Rfocuses ki and points both $s arms at YOU! You manage to avoid $s technique though...@n",
                    "@r$n @Rfocuses ki and points both $s arms at @r$N@R. However $E manages to avoid @r$n's@R attempted technique...@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
        else:
            act_triple(
                g,
                act_msgs(
                    "@RYou focus ki and point both your arms at @r$N@R. Your ki flows into $S body and partially paralyzes $M!@n",
                    "@r$n @Rfocuses ki and points both $s arms at YOU! You are caught in $s paralysis technique and now can barely move!@n",
                    "@r$n @Rfocuses ki and points both $s arms at @r$N@R. @r$n's@R ki flows into @r$N@R body and partially paralyzes $M!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            vict.assign_affect(AffFlag.PARA, Skill.PARALYZE, ch.aff_abils.intel // 15, 0, 0, 0, 0, 0, 0)
        ch.lose_ki(cost, 0)
        ch.improve_skill(Skill.PARALYZE, 0)


class CmdTaisha(Command):
    names = (Name("taisha", "taish"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc() or not ch.knows_skill(Skill.TAISHA_REIKI):
            return
        refusal = ""
        if has_flag(room_of(g, ch.in_room), RoomFlag.AURA):
            refusal = "This area already has an aura of regeneration around it.\r\n"
        elif room_get_gravity(g, ch.in_room) > 0:
            refusal = "This area's gravity is too hostile to an aura.\r\n"
        elif ch.current_ki() < ch.maximum_ki() // 3:
            refusal = "You don't have enough ki.\r\n"
        if refusal:
            ch.send(refusal)
            return
        prob, perc = ch.skill(Skill.TAISHA_REIKI), axion_dice(g, 0)
        ch.lose_ki(ch.maximum_ki() // 3, 0)
        ch.reveal_hiding(0)
        if prob < perc:
            act(
                g,
                "@WYou hold up your hands while channeling ki. Your technique fails to produce an aura though....@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@g$n@W holds up $s hands while channeling ki. $s technique fails to produce an aura though....",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.improve_skill(Skill.TAISHA_REIKI, 1)
            return
        act(
            g,
            "@WYou hold up your hands while channeling ki. Suddenly a @wburst@W of calming @Cblue@W light covers the surrounding area!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n holds up $s hands while channeling ki. Suddenly a @wburst@W of calming @Cblue@W light covers the surrounding area!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.improve_skill(Skill.TAISHA_REIKI, 1)
        set_flag(room_of(g, ch.in_room), RoomFlag.AURA, True)


class CmdKuraiiro(Command):
    names = (Name("kuraiiro", "kuraiir"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.knows_skill(Skill.KURAIIRO_SEIKI):
            return
        if ch.current_ki() >= ch.maximum_ki():
            ch.send("Your ki is already maxed out!\r\n")
            return
        arg, _ = take_arg(argument)
        if not arg:
            ch.send("Syntax: kuraiiro (1-100).\r\n")
            return
        num, skill = parse_int(arg), ch.skill(Skill.KURAIIRO_SEIKI)
        if num > skill:
            ch.send("The number can not be greater than your skill.\r\n")
            return
        if num <= 0:
            ch.send("The number can not be less than 1.\r\n")
            return
        cost = ch.maximum_ki() // 100 * num
        if ch.current_stamina() < cost:
            ch.send("You do not have enough stamina for that high a number.\r\n")
            return
        failed = skill <= axion_dice(g, 0)
        ch.lose_stamina(cost, 0)
        if not failed:
            ch.gain_ki(cost, True)
        ch.reveal_hiding(0)
        if failed:
            act(
                g,
                "You crouch down and scream as your eyes turn red. You attempt to tap into your dark energies but you fail!",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@w crouches down and screams as $s eyes turn red and $e attempts to tap into dark energies but fails!",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        else:
            act(
                g,
                "You crouch down and scream as your eyes turn red. You attempt to tap into your dark energies and succeed as a rush of energy explodes around you!",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@c$n@w crouches down and screams as $s eyes turn red. Suddenly $e manages to tap into dark energies and a rush of energy explodes around $m!",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        ch.improve_skill(Skill.KURAIIRO_SEIKI, 0)
        ch.wait = PULSE_2SEC


class CmdCandy(Command):
    names = (Name("candy", "cand"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.race is not Race.MAJIN:
            ch.send("You are not a majin, how can you do that?\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "Turn who into candy?\r\n")
        if self.reject(vict):
            return
        if not ch.can_kill(vict, None, 0):
            return
        ch_max, vict_max = ch.maximum_power_level_in_form(), vict.maximum_power_level_in_form()
        refusal = ""
        if not vict.is_npc():
            refusal = "You can't turn them into candy.\r\n"
        elif vict_max > ch_max * 2:
            refusal = "They are too powerful.\r\n"
        elif (vict_max < ch_max * 0.25 and ch.total_level() < 100) or (
            vict_max < ch_max * 0.09 and ch.total_level() == 100
        ):
            refusal = "They are too weak.\r\n"
        elif ch.current_ki() < ch_max // 15:
            refusal = "You do not have enough ki.\r\n"
        if refusal:
            ch.send(refusal)
            return
        dodged = rand_number(g, 1, 6) == 6
        ch.lose_ki(ch.maximum_ki() // 15, 0)
        ch.reveal_hiding(0)
        if dodged:
            act_triple(
                g,
                act_msgs(
                    "@cYou aim your forelock at @R$N@c and fire a beam of energy but it is dodged!@n",
                    "",
                    "@C$n@c aims $s forelock at @R$N@c and fires a beam of energy but the beam is dodged!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            if not ch.fighting:
                set_fighting(g, ch, vict)
            if not vict.fighting:
                set_fighting(g, vict, ch)
            ch.wait = PULSE_3SEC
            return
        act_triple(
            g,
            act_msgs(
                "@cYou aim your forelock at @R$N@c and fire a beam of energy that envelopes $S entire body and changes $M into candy!@n",
                "",
                "@C$n@c aims $s forelock at @R$N@c and fires a beam of energy that envelopes $S entire body and changes $M into candy!@n ",
                True,
            ),
            ch,
            None,
            vict,
        )
        # the better the candy, the stronger they were
        candy = obj_vnum(
            95
            if vict_max >= ch_max * 1.5
            else 94
            if vict_max >= ch_max
            else 93
            if vict_max >= ch_max * (0.5 if ch.total_level() < 100 else 0.1)
            else 53
        )
        ch.send("You grab the candy as it falls.\r\n")
        ch.inventory.add(nn(read_object(g, candy)))
        set_flag(vict, MobFlag.HUSK, True)
        die(vict, ch)


class CmdFuture(Command):
    names = (Name("future", "futu"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc() or ch.race is not Race.KANASSAN:
            ch.send("You are incapable of this ability.\r\n")
            return
        if not arg:
            ch.send("Bestow advance future sight on who?\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "Bestow advance future sight on who?\r\n")
        if self.reject(vict):
            return
        self = vict is ch
        refusal = ""
        if has_flag(vict, AffFlag.FUTURE):
            refusal = "They already can see the future.\r\n"
        elif vict.is_npc():
            refusal = "You can't target them, there would be no point.\r\n"
        elif ch.current_ki() < ch.maximum_ki() // 40:
            refusal = "You do not have enough ki.\r\n"
        elif ch.practice_points < 100:
            refusal = "You do not have enough PS to activate or pass on this ability.\r\n"
        elif vict.real_abils.cha + 5 > 70 and vict.has_bonus(BonusTrait.SLOW):
            refusal = (
                "You can't handle having your speed increased beyond 70.\r\n"
                if self
                else "They can't handle having their speed increased beyond 70.\r\n"
            )
        elif vict.real_abils.intel + 2 > 70 and vict.has_bonus(BonusTrait.DULL):
            refusal = (
                "You can't handle having your intelligence increased beyond 70.\r\n"
                if self
                else "They can't handle having their intelligence increased beyond 70.\r\n"
            )
        if refusal:
            ch.send(refusal)
            return
        ch.lose_ki(ch.maximum_ki() // 40, 0)
        ch.practice_points = ch.practice_points - 100
        ch.reveal_hiding(0)
        if self:
            act_triple(
                g,
                act_msgs(
                    "@CYou focus your energy into your mind and awaken your latent Future Sight powers!@n",
                    "@C$n focuses $s energy while closing $s eyes for a moment.@n",
                    "@C$n focuses $s energy while closing $s eyes for a moment.@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
        else:
            act_triple(
                g,
                act_msgs(
                    "@CYou focus your energy into your fingers before stabbing your claws into $N and bestowing the power of Future Sight upon $M. Shortly after $E passes out.@n",
                    "@C$n focuses $s energy into $s fingers before stabbing $s claws into YOUR neck and bestowing the power of Future Sight upon you! Soon after you pass out!@n",
                    "@C$n focuses $s energy into $s fingers before stabbing $s claws into $N's neck and bestowing the power of Future Sight upon $M! Soon after $E passes out!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
        set_flag(vict, AffFlag.FUTURE, True)
        vict.real_abils.cha = vict.real_abils.cha + 5
        vict.real_abils.intel = vict.real_abils.intel + 2
        vict.position = Position.SLEEPING
        save_char(g, vict)


class CmdSuppress(Command):
    names = (Name("suppress", "suppres"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.is_npc():
            return
        refusal = ""
        if ch.race is Race.ANDROID:
            refusal = "You are unable to suppress your powerlevel.\r\n"
        elif ch.has_bonus(BonusTrait.ARROGANT):
            refusal = "You are far too arrogant to hide your strength.\r\n"
        elif has_flag(ch, PlayerFlag.POWERUP):
            refusal = "You are currently powering up, can't suppress.\r\n"
        elif ch.kaioken:
            refusal = "You are currently concentrating on kaioken!\r\n"
        elif not arg:
            refusal = "Suppress to what percent?\r\nSyntax: suppress (1 - 99 | release)\r\n"
        if refusal:
            ch.send(refusal)
            return
        if str_eq_nocase(arg, "release"):
            if not ch.suppression:
                ch.send("You are not suppressing!\r\n")
                return
            ch.reveal_hiding(0)
            act(g, "@GYou stop suppressing your current powerlevel!@n", True, ch, None, None, act_target(act_to.actor))
            act(
                g,
                "@G$n smiles as a rush of power erupts around $s body briefly.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.suppression = 0
            return
        num = parse_int(arg)
        if num > 99 or num <= 0:
            ch.send("Out of suppression range.\r\nSyntax: suppress (1 - 99 | release)\r\n")
            return
        ch.reveal_hiding(0)
        act(
            g,
            "@GYou alter your suppression level!@n"
            if ch.suppression != 0
            else "@GYou suppress your current powerlevel!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(g, "@G$n seems to concentrate for a moment.@n", True, ch, None, None, act_target(act_to.room))
        ch.suppression = num


class CmdHasshuken(Command):
    names = (Name("hasshuken", "hasshuke"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.check_skill(Skill.HASSHUKEN):
            return
        if ch.current_stamina() < ch.maximum_stamina() // 30:
            ch.send("You do not have enough stamina.\r\n")
            return
        perc, prob = ch.skill_for_attempt(Skill.HASSHUKEN), axion_dice(g, 0)
        ch.reveal_hiding(0)
        if perc < prob:
            act(
                g,
                "@WYou try to move your arms at incredible speeds but screw up and waste some of your stamina.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W tries to move $s arms at incredible speeds but screws up and wastes some of $s stamina.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        else:
            act(
                g,
                "@WYou concentrate and start to move your arms at incredible speeds.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W concentrates and starts to move $s arms at incredible speeds.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.assign_affect(AffFlag.HASS, Skill.HASSHUKEN, perc // 15, 0, 0, 0, 0, 0, 0)
        ch.lose_stamina(ch.maximum_stamina() // 30, 0)
        ch.improve_skill(Skill.HASSHUKEN, 0)


# The limbs implant replaces: its word, the limb's index, the flag it gets, and what it's called
_IMPLANTS = (
    ("rarm", Limb.RIGHT_ARM, PlayerFlag.CRARM, "right arm"),
    ("larm", Limb.LEFT_ARM, PlayerFlag.CLARM, "left arm"),
    ("rleg", Limb.RIGHT_LEG, PlayerFlag.CRLEG, "right leg"),
    ("lleg", Limb.LEFT_LEG, PlayerFlag.CLLEG, "left leg"),
)


def _sound_kit(g: GameWorld, ch: Character, vnum: int) -> Object | None:
    """The first of ch's things of this number that's neither broken nor fake"""
    return next(
        (
            obj
            for obj in ch.inventory
            if obj_get_vnum(g, obj) == obj_vnum(vnum)
            and not has_flag(obj, ExtraFlag.BROKEN)
            and not has_flag(obj, ExtraFlag.FORGED)
        ),
        None,
    )


class CmdImplant(Command):
    names = (Name("implant", "implan"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not ch.limbs_usable(0):
            return
        if not arg:
            ch.send("Syntax: implant (rarm | larm | rleg | lleg) (target)\r\n")
            return
        vict = ch
        if arg2:
            found = self.find_char(search_target(arg2), FindFlag.CHAR_ROOM, "That person isn't here.\r\n")
            if self.reject(found):
                return
            vict = found
        limb = _sound_kit(g, ch, 66)
        if limb is None:
            ch.send("You do not have a cybernetic limb to implant.\r\n")
            return
        implant = next((i for i in _IMPLANTS if arg == i[0]), None)
        if implant is None:
            ch.send("Syntax: implant (rarm | larm | rleg | rleg)\r\n")
            return
        _, index, flag, name = implant
        if vict.limb(index) >= 1:
            ch.send("{} already have a {}!\r\n", "You" if vict is ch else "They", name)
            return
        ch.reveal_hiding(0)
        if vict is not ch:
            act_triple(
                g,
                act_msgs(
                    str_format(
                        "@WYou place the $p@W up to @c$N@W's body. It automaticly adjusts itself, becoming a new {}!@n",
                        name,
                    ),
                    str_format(
                        "@C$n@W places a $p@W up to your body. It automaticly adjusts itself, becoming a new {}!@n",
                        name,
                    ),
                    str_format(
                        "@C$n@W places a $p@W up to @c$N@W's body. It automaticly adjusts itself, becoming a new {}!@n",
                        name,
                    ),
                    True,
                ),
                ch,
                limb,
                vict,
            )
        else:
            act(
                g,
                str_format(
                    "@WYou place the $p@W up to your body. It automaticly adjusts itself, becoming a new {}!@n", name
                ),
                True,
                ch,
                limb,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                str_format(
                    "@C$n@W places the $p@W up to $s body. It automaticly adjusts itself, becoming a new {}!@n", name
                ),
                True,
                ch,
                limb,
                None,
                act_target(act_to.room),
            )
        set_flag(vict, flag, True)
        limb.leave()
        limb.extract()


class CmdFury(Command):
    """do_fury for halfbreeds to release their raaaage, rawrg!"""

    names = ("fury",)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        refusal = ""
        if ch.race is not Race.HALFBREED or ch.is_npc():
            refusal = "You are furious, but you'll get over it.\r\n"
        elif has_flag(ch, PlayerFlag.FURY):
            refusal = "You are already furious, your next attack will devestate, hurry use it!\r\n"
        elif ch.fury < 100:
            refusal = "You do not have enough anger to release your fury upon your foes!\r\n"
        elif arg and not str_eq_nocase(arg, "attack"):
            refusal = "Syntax: fury (attack) <--- this will not use up your LF to restore PL.\n        fury <--- fury by itself will do both LF to PL restore and attack boost.\r\n"
        if refusal:
            ch.send(refusal)
            return
        if not arg:  # life force to powerlevel, too
            if ch.current_power_level() < ch.effective_maximum_power_level():
                if ch.current_life_force() >= ch.maximum_life_force() * 0.2:
                    ch.restore_health(False)
                    ch.lose_life_force_percent(0.2, 0)
                else:
                    ch.gain_health(ch.current_life_force(), True)
                    ch.lose_life_force_percent(2, -1)
            ch.fury = 0
        else:
            ch.fury = 50
        ch.reveal_hiding(0)
        act(
            g,
            "You release your fury! Your very next attack is guaranteed to rip your foes a new one!",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "$n screams furiously as a look of anger appears on $s face!",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        set_flag(ch, PlayerFlag.FURY, True)


class CmdMajinize(Command):
    names = (Name("majinize", "majini"),)
    priority = 10
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if ch.race is not Race.MAJIN:
            ch.send("You are not a majin and can not majinize anyone.\r\n")
            return
        if not arg:
            ch.send("Who do you want to majinize?\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "That target isn't here.\r\n")
        if self.reject(vict):
            return
        alignment_total = ch.alignment - vict.alignment
        ours = vict.majinize > 0 and vict.majinize == ch.id
        refusal = ""
        if vict.is_npc():
            refusal = "Why would you waste your time majinizing them?\r\n"
        elif vict is ch:
            refusal = "You can't majinize yourself.\r\n"
        elif has_flag(vict, PlayerFlag.PR):
            refusal = "You can't majinize them their potential has been released!\r\n"
        elif vict.majinize > 0 and not ours:
            refusal = "They are already majinized before by someone else.\r\n"
        elif vict.master is not ch:
            refusal = "They must be following you in order for you to majinize them.\r\n"
        elif alignment_total < -1500 or alignment_total > 1500:
            refusal = "Their alignment is so opposed to your's that they resist your attempts to enslave them!\r\n"
        elif vict.effective_maximum_power_level() > ch.effective_maximum_power_level() * 4:
            refusal = "Their powerlevel is so much higher than yours they resist your attempts to enslave them!\r\n"
        if refusal:
            ch.send(refusal)
            return
        if ours:  # undone, taking back what it gave
            ch.reveal_hiding(0)
            act_triple(
                g,
                act_msgs(
                    "You remove $N's majinization, freeing them from your influence, but also weakening them.",
                    "$n removes your majinization, freeing you from their influence, and weakening you!",
                    "$n waves a hand at $N, and instantly the glowing M on $S forehead disappears!",
                    True,
                ),
                ch,
                None,
                vict,
            )
            vict.majinize = 0
            ch.boosts = ch.boosts + 1
            if vict.majinizer == 0:
                vict.majinizer = int(vict.basepl * 0.4)
            vict.lose_base_power_level(vict.majinizer, False)
            return
        if ch.boosts == 0:
            ch.send("You are incapable of majinizing{}.\r\n", " right now" if ch.total_level() < 100 else " anymore")
            if ch.total_level() < 100:
                ch.send("Your next available majinize will be at level {:d}\r\n", (ch.total_level() // 25 + 1) * 25)
            return
        ch.reveal_hiding(0)
        act_triple(
            g,
            act_msgs(
                "You focus your power into $N, influencing their mind and increasing their strength! After the struggle ends in $S mind a glowing purple M forms on $S forehead.",
                "$n focuses power into you, influencing your mind and increasing your strength! After the struggle in your mind ends a glowing purple M forms on your forehead.",
                "$n focuses power into $N, influencing their mind and increasing their strength! After the struggle ends in $S mind a glowing purple M forms on $S forehead.",
                True,
            ),
            ch,
            None,
            vict,
        )
        vict.majinize = ch.id
        ch.boosts = ch.boosts - 1
        vict.majinizer = int(vict.basepl * 0.4)
        vict.gain_base_power_level_percent(0.4, True)


class CmdSpit(Command):
    names = (Name("spit", "spi"), Name("stone", "ston"))
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.knows_skill(Skill.STONE_SPIT):
            return
        if ch.fighting:
            ch.send("You can't manage to spit in this fight!\r\n")
            return
        if not arg:
            ch.send("Yes but who do you want to petrify?\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "That target isn't here.\r\n")
        if self.reject(vict):
            return
        if not ch.can_kill(vict, None, 0):
            return
        if has_flag(vict, AffFlag.PARALYZE):
            act(g, "$N has already been turned to stone.", True, ch, None, vict, act_target(act_to.actor))
            return
        if vict.fighting:
            vict.send("You can't manage to spit on them, they are moving around too much!\r\n")  # quirk: told to vict
            return
        cost = ch.maximum_ki() // max(ch.skill(Skill.STONE_SPIT) // 4, 1) + ch.maximum_ki() // 100
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to petrifiy with your spit!\r\n")
            return
        if ch.skill(Skill.STONE_SPIT) < axion_dice(g, 0):
            ch.lose_ki(cost, 0)
            ch.reveal_hiding(0)
            act_triple(
                g,
                act_msgs(
                    "@WGathering spit you concentrate ki into a wicked loogie and let it loose, but it falls short of hitting @c$N@W!@n",
                    "@C$n@W seems to focus ki before hawking a loogie at you! Fortunatly the loogie falls short.@n",
                    "@C$n@W seems to focus ki before hawking a loogie at @c$N@W! Fortunatly for @c$N@W the loogie falls short.@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            ch.improve_skill(Skill.STONE_SPIT, 1)
            ch.wait = PULSE_2SEC
            return
        if has_flag(vict, AffFlag.ZANZOKEN) and vict.current_stamina() >= 1 and vict.position != Position.SLEEPING:
            ch.lose_ki(cost, 0)
            ch.reveal_hiding(0)
            act_triple(
                g,
                act_msgs(
                    "@C$N@c disappears, avoiding your spit before reappearing!@n",
                    "@cYou disappear, avoiding @C$n's@c @rstone spit@c before reappearing!@n",
                    "@C$N@c disappears, avoiding @C$n's@c @rstone spit@c before reappearing!@n",
                ),
                ch,
                None,
                vict,
            )
            set_flag(vict, AffFlag.ZANZOKEN, False)
            ch.wait = PULSE_2SEC
            ch.improve_skill(Skill.STONE_SPIT, 1)
            return
        af = affected_type()
        af.type = Spell.STONE
        af.duration = rand_number(g, 1, 2)
        af.location = Apply.NONE
        af.bitvector = AffFlag.PARALYZE
        vict.join_affect(af, False, False, False, False)
        ch.lose_ki(cost, 0)
        ch.reveal_hiding(0)
        act_triple(
            g,
            act_msgs(
                "@WGathering spit you concentrate ki into a wicked loogie and let it loose, and it smacks into @c$N@W turning $M into stone!@n",
                "@C$n@W seems to focus ki before hawking a loogie at you! It manages to hit and you instantly turn to stone!@n",
                "@C$n@W seems to focus ki before hawking a loogie at @c$N@W! It manages to hit and $E instantly turns to stone!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        ch.improve_skill(Skill.STONE_SPIT, 1)
        ch.wait = PULSE_2SEC


_ABSORB_AVOIDED = act_msgs(
    "@WYou rush at @c$N@W and try to absorb from them, but $E manages to avoid you!@n",
    "@C$n@W rushes at you and tries to grab you, but you manage to avoid $m!@n",
    "@C$n@w rushes at @c$N@W and tries to grab $M, but @c$N@W manages to avoid @c$n@W!@n",
    True,
)


def _fight_each_other(g: GameWorld, ch: Character, vict: Character) -> None:
    if not ch.fighting:
        set_fighting(g, ch, vict)
    if not vict.fighting:
        set_fighting(g, vict, ch)


def _android_absorb(g: GameWorld, ch: Character, vict: Character) -> None:
    """An android grabbing on to drain vict"""
    if not ch.is_npc() and not has_flag(ch, PlayerFlag.ABSORB):
        ch.send("You are not an absorbtion model.\r\n")
        return
    if not ch.can_kill(vict, None, 0):
        return
    absorbby = vict.absorbby
    if absorbby is not None:
        ch.send("{} is already absorbing from them!", absorbby.display_name())
        return
    refusal = ""
    if vict.effective_maximum_power_level() > ch.effective_maximum_power_level() * 2:
        refusal = "They are too strong for you to absorb from.\r\n"
    elif vict.effective_maximum_power_level() * 20 < ch.effective_maximum_power_level():
        refusal = "They are too weak for you to bother absorbing from.\r\n"
    elif vict.current_stamina() < vict.maximum_stamina() // 20 and vict.current_ki() < vict.maximum_ki() // 20:
        refusal = "They have nothing to absorb right now, they are drained...\r\n"
    if refusal:
        ch.send(refusal)
        return
    ch.reveal_hiding(0)
    if ch.skill_for_attempt(Skill.ABSORB) < axion_dice(g, 0):
        act_triple(g, _ABSORB_AVOIDED, ch, None, vict)
        ch.improve_skill(Skill.ABSORB, 1)
        if vict.is_npc() and vict.is_humanoid() and rand_number(g, 1, 3) == 3:
            _fight_each_other(g, ch, vict)
    else:
        act_triple(
            g,
            act_msgs(
                "@WYou rush at @c$N@W and try to absorb from them, and manage to grab on!@n",
                "@C$n@W rushes at you and tries to grab you, and manages to grab on!@n",
                "@C$n@w rushes at @c$N@W and tries to grab $M, and manages to grab on!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        ch.improve_skill(Skill.ABSORB, 1)
        ch.absorbing = vict
        vict.absorbby = ch
    ch.wait = PULSE_3SEC


def _bio_swallow(g: GameWorld, ch: Character, vict: Character) -> None:
    """A bio-android swallowing vict whole with its tail"""
    absorbby = vict.absorbby
    if absorbby is not None:
        ch.send("{} is already absorbing from them!", absorbby.display_name())
        return
    if not ch.can_kill(vict, None, 0):
        return
    if ch.absorbs < 1:
        ch.send("You already have already absorbed 3 people.\r\n")
        return
    if vict.effective_maximum_power_level() >= ch.basepl * 3:
        ch.send("You are too weak to absorb them into your cellular structure!\r\n")
        return
    ch.reveal_hiding(0)
    if ch.skill(Skill.ABSORB) < axion_dice(g, 0):
        act_triple(g, _ABSORB_AVOIDED, ch, None, vict)
        ch.improve_skill(Skill.ABSORB, 1)
        _fight_each_other(g, ch, vict)
        ch.wait = PULSE_3SEC
        return
    act_triple(
        g,
        act_msgs(
            "@WYou rush at @c$N@W and your tail engulfs $M! You quickly suck $S squirming body into your tail, absorbing $m!@n",
            "@C$n@W rushes at you and $s tail engulfs you! $e quickly sucks your squirming body into $s tail, absorbing you!@n",
            "@C$n@w rushes at @c$N@W and $s tail engulfs $M! You quickly suck $S squirming body into your tail, absorbing @c$N@W!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    ch.absorbs = ch.absorbs - 1
    stam, ki, pl = vict.basest // 5, vict.baseki // 5, vict.basepl // 5
    ch.gain_base_power_level(pl, True)
    ch.gain_base_stamina(stam, True)
    ch.gain_base_ki(ki, True)
    if not vict.is_npc() and not ch.is_npc():
        send_to_imm(
            g,
            str_format(
                "[PK] {} killed {} at room [{:d}]\r\n",
                ch.display_name(),
                vict.display_name(),
                raw_or_none(vict.in_room),
            ),
        )
        set_flag(vict, PlayerFlag.ABSORBED, True)
    ch.send(
        "@D[@gABSORB@D] @rPL@W: @D(@y{}@D) @cKi@W: @D(@y{}@D) @gSt@W: @D(@y{}@D)@n\r\n",
        add_commas(pl),
        add_commas(ki),
        add_commas(stam),
    )
    ch.improve_skill(Skill.ABSORB, 1)
    die(vict, None)


def _bio_extract(g: GameWorld, ch: Character, vict: Character) -> None:
    """A bio-android draining a mob's bio extract, leaving a husk"""
    failthresh = rand_number(g, 1, 125)
    if vict.total_level() > 99:
        failthresh += (vict.total_level() - 95) * 2
    absorbby = vict.absorbby
    if absorbby is not None:
        ch.send("{} is already absorbing from them!", absorbby.display_name())
        return
    if not ch.can_kill(vict, None, 0):
        return
    refusal = ""
    if vict.effective_maximum_power_level() >= ch.effective_maximum_power_level():
        refusal = "You are too weak to absorb them into your cellular structure!\r\n"
    elif vict.effective_maximum_power_level() < ch.effective_maximum_power_level() // 5:
        refusal = "They would be worthless to you at your strength!\r\n"
    elif not vict.is_npc():
        refusal = "You can't absorb their bio extract, you need to swallow them with your tail!\r\n"
    elif ch.at_soft_cap(0, 1.0):
        refusal = "You can not handle any more bio extract at your current level.\r\n"
    if refusal:
        ch.send(refusal)
        return
    if ch.skill(Skill.ABSORB) < failthresh:
        act_triple(g, _ABSORB_AVOIDED, ch, None, vict)
        ch.improve_skill(Skill.ABSORB, 0)
        _fight_each_other(g, ch, vict)
        ch.wait = PULSE_4SEC
        return
    act_triple(
        g,
        act_msgs(
            "@WYou rush at @c$N@W and stab them with your tail! You quickly suck out all the bio extract you need and leave the empty husk behind!",
            "",
            "@C$n@w rushes at @c$N@W and stabs $M with $s tail! $e quickly sucks out all the bio extract and leaves the empty husk of @c$N@W behind!@n",
            True,
        ),
        ch,
        None,
        vict,
    )
    stam, ki, pl = vict.basest // 2000, vict.baseki // 2000, vict.basepl // 2000
    stam += rand_number(g, ch.total_level(), ch.total_level() * 2)
    pl += rand_number(g, ch.total_level(), ch.total_level() * 2)
    ki += rand_number(g, ch.total_level(), ch.total_level() * 2)
    stam, ki, pl = min(stam, 1500000), min(ki, 1500000), min(pl, 1500000)
    ch.gain_base_power_level(pl, True)
    ch.gain_base_stamina(stam, True)
    ch.gain_base_ki(ki, True)
    ch.gain_life_force_percent(0.05, True)
    ch.send(
        "@D[@gABSORB@D] @rPL@W: @D(@y{}@D) @cKi@W: @D(@y{}@D) @gSt@W: @D(@y{}@D)@n\r\n",
        add_commas(pl),
        add_commas(ki),
        add_commas(stam),
    )
    ch.improve_skill(Skill.ABSORB, 0)
    ch.wait = PULSE_4SEC
    set_flag(vict, MobFlag.HUSK, True)
    die(vict, ch)


class CmdAbsorb(Command):
    names = (Name("absorb", "absor"),)
    priority = 10
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not ch.check_skill(Skill.ABSORB):
            return
        if ch.race is Race.ANDROID and not ch.limbs_usable(0):
            return
        if not ch.is_npc() and ch.race is Race.BIO and not has_flag(ch, PlayerFlag.TAIL):
            ch.send("You have no tail!\r\n")
            return
        if ch.race is not Race.ANDROID and ch.race is not Race.BIO:
            ch.send("You shouldn't have this skill, you are incapable of absorbing.\r\n")
            send_to_imm(
                g, str_format("ERROR: Absorb skill on {} when they are not a bio or android.", ch.display_name())
            )
            return
        refusal = ""
        if ch.fighting and ch.race is not Race.ANDROID:
            refusal = "You are too busy fighting!\r\n"
        elif ch.grappled:
            refusal = "You are currently being grappled with! Try 'escape'!\r\n"
        elif ch.grappling:
            refusal = "You are currently grappling with someone!\r\n"
        if refusal:
            ch.send(refusal)
            return
        drained = ch.absorbing
        if drained is not None:
            act_triple(
                g,
                act_msgs(
                    "@WYou stop absorbing from @c$N@W!@n",
                    "$n stops absorbing from you!",
                    "$n stops absorbing from $N!",
                    True,
                ),
                ch,
                None,
                drained,
            )
            if drained.is_npc() and not drained.fighting:
                set_fighting(g, drained, ch)
            drained.absorbby = None
            ch.absorbing = None

        # an android names whom to absorb from; a bio-android how, then whom
        android = ch.race is Race.ANDROID
        if not arg:
            ch.send("Who do you want to absorb?\r\n" if android else "Syntax: absorb (swallow | extract) (target)\r\n")
            return
        vict = self.find_char(
            search_target(arg if android else arg2),
            FindFlag.CHAR_ROOM,
            "Absorb from who?\r\n" if android else "Syntax: absorb (swallow | extract) (target)\r\n",
        )
        if self.reject(vict):
            return
        if has_flag(vict, AffFlag.SANCTUARY):
            ch.send("You can't absorb them, they have a barrier!\r\n")
            return
        if android:
            _android_absorb(g, ch, vict)
        elif arg == "swallow":
            _bio_swallow(g, ch, vict)
        elif arg == "extract":
            _bio_extract(g, ch, vict)
        else:
            ch.send("Syntax: absorb (extract | swallow) (target)\r\n")


# How regeneration's healing looks, by how much it was: the first it's less than (in tenths of full)
_REGENERATIONS = (
    (
        10,
        "You concentrate your ki and regenerate your body a little.",
        "$n concentrates and regenerates $s body a little.",
    ),
    (5, "You concentrate your ki and regenerate your body some.", "$n concentrates and regenerates $s body some."),
    (
        2,
        "You concentrate your ki and regenerate your body a great deal.",
        "$n concentrates and regenerates $s body a great deal.",
    ),
)

# The limbs regeneration regrows or mends, in its order; quirk: some are set before they're told of, some after
# (limb, name, whether a regrown one is set before the messages, whether a mended one is)
_REGROWN = (
    (Limb.RIGHT_ARM, "right arm", False, False),
    (Limb.LEFT_ARM, "left arm", True, False),
    (Limb.LEFT_LEG, "left leg", True, False),
    (Limb.RIGHT_LEG, "right leg", True, True),
)


def _regrow_limbs(g: GameWorld, ch: Character) -> None:
    for limb, name, regrown_first, mended_first in _REGROWN:
        condition = ch.limb(limb)
        regrown, mended = condition <= 0, 0 < condition < 50
        if not regrown and not mended:
            continue
        set_first = regrown_first if regrown else mended_first
        if set_first:
            ch.set_limb(limb, 100)
        if regrown:
            act(g, str_format("You regrow your {}!", name), True, ch, None, None, act_target(act_to.actor))
            act(g, str_format("$n regrows $s {}!", name), True, ch, None, None, act_target(act_to.room))
        else:
            act(g, str_format("Your broken {} mends itself!", name), True, ch, None, None, act_target(act_to.actor))
            act(g, str_format("$n regenerates $s broken {}!", name), True, ch, None, None, act_target(act_to.room))
        if not set_first:
            ch.set_limb(limb, 100)


class CmdRegenerate(Command):
    names = (Name("regenerate", "regen"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        skill = ch.skill_for_attempt(Skill.REGENERATE)
        if skill < 1:
            ch.send("You are incapable of regenerating.\r\n")
            return
        suppression = ch.suppression
        if suppression > 0:
            skill = suppression
        if not arg:
            ch.send(
                "Regenerate how much PL?\r\nMax percent you can regen: {:d}\r\nSyntax: regenerate (1 - 100)\r\n", skill
            )
            return
        if ch.current_power_level() >= ch.effective_maximum_power_level() or (
            suppression > 0 and ch.current_power_level() >= ch.effective_maximum_power_level() // 100 * suppression
        ):
            ch.send("You do not need to regenerate, you are at full health.\r\n")
            return
        num = parse_int(arg)
        if num <= 0:
            ch.send("What is the point of that?\r\nSyntax: regenerate (1 - 100)\r\n")
            return
        if num > 100 or num > skill or (suppression > 0 and num > suppression):
            ch.send("You can't regenerate that much!\r\nMax you can regen: {:d}\r\n", skill)
            return

        amt = int((ch.effective_maximum_power_level() * 0.01) * num)
        if amt > 1:
            amt = amt // 2
        if ch.race is Race.BIO:
            amt = int(amt * 0.9)
        life, energy = int(ch.current_life_force() - amt * 0.8), int(ch.current_ki() - amt * 0.2)
        if (life <= 0 or energy <= 0) and not ch.is_npc():
            ch.send("Your life force or ki are too low to regenerate that much.\r\n")
            ch.send(
                "@YLF Needed@D: @C{}@w, @YKi Needed@D: @C{}@w.@n\r\n",
                add_commas(int(amt * 0.8)),
                add_commas(int(amt * 0.2)),
            )
            return
        if ch.is_npc() and energy <= 0:
            return

        ch.gain_health(amt * 2, True)
        if not ch.is_npc():
            ch.lose_life_force(int(amt * 0.8), 0)
        ch.lose_ki(int(amt * 0.2), 0)
        ch.reveal_hiding(0)
        if ch.current_power_level() >= ch.effective_maximum_power_level():
            act(
                g,
                "You concentrate your ki and regenerate your body completely.",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(g, "$n concentrates and regenerates $s body completely.", True, ch, None, None, act_target(act_to.room))
        else:
            r = next((each for each in _REGENERATIONS if amt < ch.effective_maximum_power_level() // each[0]), None)
            if r is not None:
                act(g, r[1], True, ch, None, None, act_target(act_to.actor))
                act(g, r[2], True, ch, None, None, act_target(act_to.room))
            else:
                act(
                    g,
                    "You concentrate your ki and regenerate you nearly completely.",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.actor),
                )
                act(
                    g,
                    "$n concentrates and regenerates $s body nearly completely.",
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
        ch.improve_skill(Skill.REGENERATE, 0)
        if has_flag(ch, AffFlag.BURNED):
            ch.send("Your burns are healed now.\r\n")
            act(g, "$n@w's burns are now healed.@n", True, ch, None, None, act_target(act_to.room))
            ch.remove_empty_affects_setting(AffFlag.BURNED)
        if ch.is_npc():
            return
        _regrow_limbs(g, ch)
        if not has_flag(ch, PlayerFlag.TAIL) and ch.race is Race.BIO:
            set_flag(ch, PlayerFlag.TAIL, True)
            act(g, "You regrow your tail!", True, ch, None, None, act_target(act_to.actor))
            act(g, "$n regrows $s tail!", True, ch, None, None, act_target(act_to.room))
        ch.improve_skill(Skill.REGENERATE, 0)  # quirk: a second time, for players


# The health each level of kaioken needs
_KAIOKEN_LEVELS = (
    0,
    0,
    0,
    5000,
    10000,
    15000,
    25000,
    35000,
    50000,
    75000,
    100000,
    150000,
    200000,
    250000,
    300000,
    400000,
    500000,
    600000,
    700000,
    800000,
    1000000,
)


class CmdKaioken(Command):
    names = ("kaioken",)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        axion_dice(g, 0)  # quirk: rolled before anything, and unused
        arg, _ = take_arg(argument)

        if not ch.check_skill(Skill.KAIOKEN):
            return
        refusal = ""
        if ch.alignment <= -50:
            refusal = "Your heart is too corrupt to use that technique!\r\n"
        elif not ch.is_npc() and has_flag(ch, PlayerFlag.HEALT):
            refusal = "You are inside a healing tank!\r\n"
        elif not arg:
            refusal = "What level of kaioken do you want to try and achieve?\r\nSyntax: kaioken 1-20\r\n"
        if refusal:
            ch.send(refusal)
            return
        x = parse_int(arg)
        if x < 0 or x > 20:
            ch.send("That level of kaioken dosn't exist...\r\nSyntax: kaioken 0-20\r\n")
            return
        if x == 0:
            if ch.kaioken > 0:
                ch.remove_kaioken(1)
            else:
                ch.send("You are not in kaioken!\r\n")
            return
        if x == ch.kaioken:
            ch.send("You are already at that kaioken level! To release, try kaioken 0\r\n")
            return
        if not ch.is_npc() and (ch.is_transformed() or (ch.race is Race.HOSHIJIN and ch.starphase > 0)) and x > 5:
            ch.send("You can not manage a kaioken level higher than 5 when transformed.\r\n")
            return
        # it costs nothing to reduce your kaioken level
        cost_unit = ch.maximum_ki() // 50
        cost = 0 if x < ch.kaioken else cost_unit * x - cost_unit * ch.kaioken
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to focus into your body for that level.\r\n")
            return

        roll = rand_number(g, 1, x * 5 + 1)
        ch.reveal_hiding(0)
        ch.lose_ki(cost, 0)
        ch.improve_skill(Skill.KAIOKEN, 1)
        if ch.skill_for_attempt(Skill.KAIOKEN) < roll:
            ch.send("You try to focus your ki into your body but mess up somehow.\r\n")
            act(g, "$n tries to use kaioken but messes up somehow.", True, ch, None, None, act_target(act_to.room))
            ch.wait = PULSE_1SEC
            return
        if ch.maximum_health() < _KAIOKEN_LEVELS[x]:
            act(
                g,
                "@rA blazing red aura bursts up around your body, flashing intensely before your body gives out and you release the kaioken because of the pressure!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@rA blazing red aura bursts up around @R$n's @rbody, flashing intensely before $s body gives out and $e releases the kaioken because of the pressure!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            return
        ch.apply_kaioken(x, True)
        ch.wait = PULSE_1SEC


class CmdZanzoken(Command):
    names = (Name("zanzoken", "zanzo"),)
    priority = 20
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.knows_skill(Skill.ZANZOKEN) and not ch.is_npc():
            return
        if has_flag(ch, AffFlag.ZANZOKEN):
            set_flag(ch, AffFlag.ZANZOKEN, False)
            ch.send("You release the ki you had prepared for a zanzoken.\r\n")
            return
        if ch.grappling or ch.grappled:
            ch.send("You are busy in a grapple!\r\n")
            return
        prob = rand_number(g, 80, 90) if ch.is_npc() else ch.skill(Skill.ZANZOKEN)
        perc = axion_dice(g, 0)
        # the less skilled, the more it costs
        cost = ch.maximum_ki() // 50 * (2 if prob > 75 else 4 if prob > 50 else 8 if prob >= 25 else 10)
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki.\r\n")
            return
        if prob < perc:
            ch.send("You focus your ki in preparation of a zanzoken but mess up and waste your ki!\r\n")
            ch.improve_skill(Skill.ZANZOKEN, 2)
            ch.lose_ki(cost, 0)
        else:
            act(
                g,
                "@wYou focus your ki, preparing to move at super speeds if necessary.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            ch.lose_ki(cost, 0)
            set_flag(ch, AffFlag.ZANZOKEN, True)
            ch.improve_skill(Skill.ZANZOKEN, 2)
        ch.wait = PULSE_2SEC


class CmdCloseeyes(Command):
    names = (Name("closeeyes", "closeey"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        closed = has_flag(ch, PlayerFlag.EYEC)
        set_flag(ch, PlayerFlag.EYEC, not closed)
        act(
            g,
            "@wYou open your eyes.@n" if closed else "@wYou close your eyes.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@w opens $s eyes.@n" if closed else "@C$n@w closes $s eyes.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        ch.wait = PULSE_1SEC


class CmdSolarflare(Command):
    names = ("solarflare",)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not ch.knows_skill(Skill.SOLAR_FLARE) or not ch.limbs_usable(0):
            return
        prob, perc = ch.skill(Skill.SOLAR_FLARE), rand_number(g, 0, 101)
        cost = ch.maximum_ki() // (50 if prob >= 75 else 25 if prob >= 50 else 20 if prob >= 25 else 15)
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki.\r\n")
            return
        prob += ch.aff_abils.intel // 3
        if prob < perc:
            act(
                g,
                "@WYou raise both your hands to either side of your face, while closing your eyes, and shout '@YSolar Flare@W' but nothing happens!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@C$n@W raises both $s hands to either side of $s face, while closing $s eyes, and shouts '@YSolar Flare@W' but nothing happens!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.lose_ki(cost, 0)
            ch.wait = PULSE_3SEC
            ch.improve_skill(Skill.SOLAR_FLARE, 0)
            return
        act(
            g,
            "@WYou raise both your hands to either side of your face, while closing your eyes, and shout '@YSolar Flare@W' as a blinding light fills the area!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W raises both $s hands to either side of $s face, while closing $s eyes, and shouts '@YSolar Flare@W' as a blinding light fills the area!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        # everyone else who can see it is blinded
        for vict in room_people(g, ch.in_room):
            if (
                vict is ch
                or has_flag(vict, PlayerFlag.EYEC)
                or has_flag(vict, AffFlag.BLIND)
                or vict.position == Position.SLEEPING
            ):
                continue
            vict.assign_affect(AffFlag.BLIND, Skill.SOLAR_FLARE, 1, 0, 0, 0, 0, 0, 0)
            act_triple(
                g,
                act_msgs("@W$N@W is @YBLINDED@W!@n", "@RYou are @YBLINDED@R!@n", "@W$N@W is @YBLINDED@W!@n", True),
                ch,
                None,
                vict,
            )
        ch.improve_skill(Skill.SOLAR_FLARE, 0)
        ch.lose_ki(cost, 0)
        ch.wait = PULSE_3SEC


# What healing costs, of the healer's max ki, and heals, of the patient's max powerlevel: the first row skill reaches
_HEALING = ((100, 20, 5), (90, 16, 10), (75, 14, 12), (50, 12, 15), (25, 10, 20), (-(2**31), 6, 20))


def _mend(g: GameWorld, ch: Character, vict: Character, heal: int) -> None:
    """A healing's mending beyond powerlevel, by ch of vict"""
    self = vict is ch
    # nail's students restore stamina too
    if ch.sensei is Sensei.NAIL:
        skill = ch.skill(Skill.HEAL)
        share = 0.4 if skill >= 100 else 0.2 if skill >= 60 else 0.1 if skill >= 40 else 0
        if share > 0:
            vict.gain_stamina(int(heal * share), True)
            vict.send("@GYou feel some of your stamina return as well!@n\r\n")
    vict.remove_empty_affects_setting(AffFlag.POISON)
    vict.remove_empty_affects_setting(AffFlag.BLIND)
    if not self:  # quirk: healing yourself leaves these
        if has_flag(vict, AffFlag.BURNED):
            vict.send("Your burns are healed now.\r\n")
            act(g, "$n@w's burns are now healed.@n", True, vict, None, None, act_target(act_to.room))
            set_flag(vict, AffFlag.BURNED, False)
        if vict.has_affect_setting(AffFlag.HYDROZAP):
            vict.send("You no longer feel a great thirst.\r\n")
            act(
                g,
                "$n@w no longer looks as if they could drink an ocean.@n",
                True,
                vict,
                None,
                None,
                act_target(act_to.room),
            )
            vict.remove_affects_setting(AffFlag.HYDROZAP)
    for limb in Limb:
        vict.set_limb(limb, 100)
    if not has_flag(vict, PlayerFlag.TAIL) and (vict.race is Race.BIO or vict.race is Race.ICER) and not vict.is_npc():
        set_flag(vict, PlayerFlag.TAIL, True)
    if (
        not has_flag(vict, PlayerFlag.STAIL)
        and (vict.race is Race.SAIYAN or vict.race is Race.HALFBREED)
        and not vict.is_npc()
    ):
        set_flag(vict, PlayerFlag.STAIL, True)
    if not self and vict.current_life_force() <= vict.maximum_life_force() * 0.5 and vict.race is not Race.ANDROID:
        vict.gain_life_force(int(vict.maximum_life_force() * 0.35), True)
        vict.send("You feel that your lifeforce has recovered some!\r\n")


class CmdHeal(Command):
    names = (Name("heal", "hea"),)
    priority = 10
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.check_skill(Skill.HEAL) or not ch.limbs_usable(0):
            return
        if not arg:
            ch.send("You want to heal WHO?\r\n")
            return
        vict = self.find_char(search_target(arg), FindFlag.CHAR_ROOM, "You do not see the target here.\r\n")
        if self.reject(vict):
            return
        self = vict is ch

        prob, perc = ch.skill_for_attempt(Skill.HEAL), rand_number(g, 0, 110)
        _, cost_divisor, heal_divisor = next(h for h in _HEALING if prob >= h[0])
        cost, heal = ch.maximum_ki() // cost_divisor, vict.effective_maximum_power_level() // heal_divisor
        if ch.has_bonus(BonusTrait.HEALER):
            heal = int(heal + heal * 0.1)
        if heal < vict.effective_maximum_power_level():
            heal += heal // 100 * (ch.aff_abils.wis // 4)
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki.\r\n")
            return
        if vict.current_power_level() >= vict.effective_maximum_power_level():
            ch.send("You are already at full health.\r\n" if self else "They are already at full health.\r\n")
            return
        if (
            vict.suppression > 0
            and vict.current_power_level() >= vict.effective_maximum_power_level() // 100 * vict.suppression
        ):
            ch.send("They are already at full health.\r\n")  # quirk: even of yourself
            return
        prob += ch.aff_abils.intel // 2 + ch.aff_abils.wis // 3
        if prob < perc:
            if self:
                act_triple(
                    g,
                    act_msgs(
                        "@WYou place your hands on your body, but fail to concentrate to heal yourself!@n",
                        "",
                        "@C$n@W places $s hands on $s body, but nothing happens.",
                        True,
                    ),
                    ch,
                    None,
                    vict,
                )
            else:
                act_triple(
                    g,
                    act_msgs(
                        "@WYou place your hands near @c$N@W, but fail to concentrate enough to heal them!@n",
                        "@C$n@W places $s hands near you, but nothing happens!@n",
                        "@C$n@W places $s hands near @c$N@W, but nothing happens.",
                        True,
                    ),
                    ch,
                    None,
                    vict,
                )
            ch.lose_ki(cost, 0)
            ch.improve_skill(Skill.HEAL, 0)
            ch.wait = PULSE_2SEC
            return

        if ch.has_bonus(BonusTrait.HEALER):
            heal = int(heal + heal * 0.25)
        if self:
            act_triple(
                g,
                act_msgs(
                    "@WYou place your hands on your body and an orange glow surrounds you!@n",
                    "",
                    "@C$n@W places $s hands on $s body and an orange glow surrounds $m.",
                    True,
                ),
                ch,
                None,
                vict,
            )
        else:
            act_triple(
                g,
                act_msgs(
                    "@WYou place your hands near @c$N@W and an orange glow surrounds $M!@n",
                    "@C$n@W places $s hands near you and an orange glow surrounds you!@n",
                    "@C$n@W places $s hands near @c$N@W and an orange glow surrounds $M.",
                    True,
                ),
                ch,
                None,
                vict,
            )
        ch.lose_ki(cost, 0)
        vict.gain_health(heal, True)
        _mend(g, ch, vict, heal)
        ch.improve_skill(Skill.HEAL, 0)
        # a namekian of nail's teaching learns a little from healing a companion who needed it
        if (not self and (vict.master is ch or ch.master is vict or ch.master is vict.master)
                and ch.sensei is Sensei.NAIL and ch.race is Race.NAMEK and level_exp(ch, ch.total_level() + 1) - ch.exp > 0
                and vict.current_power_level() <= vict.effective_maximum_power_level() * 0.85 and rand_number(g, 1, 3) == 3):  # fmt: skip
            ch.exp = int(ch.exp + level_exp(ch, ch.total_level() + 1) * 0.005)
        ch.wait = PULSE_2SEC


class CmdBarrier(Command):
    names = (Name("barrier", "barri"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.knows_skill(Skill.BARRIER) and not ch.skill(Skill.AQUA_BARRIER):
            return
        if not arg:
            ch.send("[Syntax] barrier < 1-75 | release >\r\n")
            return
        shielded = has_flag(ch, AffFlag.SANCTUARY)
        if str_eq_nocase("release", arg):
            if not shielded:
                ch.send("You don't have a barrier.\r\n")
                return
            act(g, "@BYou dispel your barrier, releasing its energy.@n", True, ch, None, None, act_target(act_to.actor))
            act(g, "@B$n@B dispels $s barrier, releasing its energy.@n", True, ch, None, None, act_target(act_to.room))
            ch.barrier = 0
            set_flag(ch, AffFlag.SANCTUARY, False)
            return
        if shielded:
            ch.send("You already have a barrier, try releasing it.\r\n")
            return
        if ch.con_cooldown > 0:
            ch.send("You must wait a short period before concentrating again.\r\n")
            return

        # a ki barrier, or a namekian's of water
        ki_barrier = bool(ch.skill(Skill.BARRIER))
        skill = Skill.BARRIER if ki_barrier else Skill.AQUA_BARRIER
        size = parse_int(arg)
        prob = ch.skill_for_attempt(Skill.BARRIER) if ki_barrier else ch.skill(Skill.AQUA_BARRIER)
        perc = axion_dice(g, 0)
        cost = int((ch.maximum_ki() * 0.01) * (size * 0.5))
        refusal = ""
        if size > prob:
            refusal = "You can not create a barrier that is stronger than your skill in barrier.\r\n"
        elif size < 1:
            refusal = "You have to put at least some ki into the barrier!\r\n"
        elif size > 75:
            refusal = "You can't control a barrier with more than 75 percent!\r\n"
        elif ch.charge < cost:
            refusal = "You do not have enough ki charged up!\r\n"
        if refusal:
            ch.send(refusal)
            return
        if prob < perc:
            act(
                g,
                "@BYou shout as you form a barrier of ki around your body, but you imbalance it and it explodes outward!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@B$n@B shouts as $e forms a barrier of ki around $s body, but it becomes imbalanced and explodes outward!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.charge = ch.charge - cost
            ch.improve_skill(skill, 2)
            ch.con_cooldown = 30
            return
        if ki_barrier:
            act(
                g,
                "@BYou shout as you form a barrier of ki around your body!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@B$n@B shouts as $e forms a barrier of ki around $s body!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        else:
            act(
                g,
                "@BYou shout as you form a barrier of ki and raging waters around your body!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@B$n@B shouts as $e forms a barrier of ki and raging waters around $s body!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
        ch.barrier = ch.maximum_ki() // 100 * size
        ch.charge = ch.charge - cost
        ch.improve_skill(skill, 2)
        set_flag(ch, AffFlag.SANCTUARY, True)
        ch.con_cooldown = 20


# Where instant transmission can take you without a target
_PLANETS_BY_KI = (
    ("planet-earth", 300),
    ("planet-namek", 10222),
    ("planet-frigid", 4017),
    ("planet-vegeta", 2200),
    ("planet-konack", 8006),
    ("planet-aether", 12024),
)

_SELF_TRANSMISSION = (
    "Moving to yourself would be kinda impossible wouldn't it? If not that then it would at least be pointless.\r\n"
)


def _unreachable(g: GameWorld, ch: Character, tar: Character) -> str:
    """Why ch can't reach tar, if they can't"""
    if tar is ch:
        return _SELF_TRANSMISSION
    if ch.grappling and ch.grappling is tar:
        return "You are already in the same room with them and are grappling with them!\r\n"
    if not ch.read_sense_memory(tar):
        return "You've never sensed them up close so you do not have a good bearing on their ki signal.\r\n"
    if tar.admlevel >= AdminLevel.IMMORTAL and ch.admlevel < AdminLevel.IMMORTAL:
        return "That immortal prevents you from reaching them.\r\n"
    if tar.race is Race.ANDROID or tar.current_power_level() < ch.current_power_level() * 0.001 + 1:
        return "You can't sense them well enough.\r\n"
    if (not has_flag(room_of(g, ch.in_room), RoomFlag.AL) and has_flag(room_of(g, tar.in_room), RoomFlag.AL)) or (
        not has_flag(room_of(g, ch.in_room), RoomFlag.RHELL) and has_flag(room_of(g, tar.in_room), RoomFlag.RHELL)
    ):
        return "They are dead and can't be reached.\r\n"
    if has_flag(room_of(g, tar.in_room), RoomFlag.NOINSTANT):
        return "You can not go there as it is a protected area!\r\n"
    return ""


def _cannot_transmit(g: GameWorld, ch: Character) -> str:
    """Why ch can't use instant transmission at all just now, if they can't"""
    room = ch.in_room
    if not ch.skill(Skill.SENSE) and not has_flag(ch, PlayerFlag.SENSEM):
        return "You can't sense them to go to there!\r\n"
    if has_flag(ch, PlayerFlag.PILOTING):
        return "You are busy piloting a ship!\r\n"
    if has_flag(ch, PlayerFlag.HEALT):
        return "You are inside a healing tank!\r\n"
    if opt_ge(room, room_vnum(19800)) and opt_le(room, room_vnum(19899)):
        return "@rYou are in a pocket dimension!@n\r\n"
    if (
        has_flag(room_of(g, room), RoomFlag.RHELL)
        or has_flag(room_of(g, room), RoomFlag.AL)
        or has_flag(room_of(g, room), RoomFlag.HELL)
    ):
        return "You can not leave where you are at!\r\n"
    return ""


class CmdInstant(Command):
    names = (Name("instant", "insta"),)
    priority = 10
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.is_npc() and has_flag(ch, PrefFlag.ARENAWATCH):
            set_flag(ch, PrefFlag.ARENAWATCH, False)
            ch.arenawatch = -1
            ch.send("You stop watching the arena action.\r\n")
        if not ch.knows_skill(Skill.INSTANT_TRANSMISSION):
            return
        why = _cannot_transmit(g, ch)
        if why:
            ch.send(why)
            return
        syntax = "Who or where do you want to instant transmission to? [target | planet-(planet name)]\r\nExample: instant goku\nExample 2: instant planet-earth\r\n"
        if not arg:
            ch.send(syntax)
            return
        skill = ch.skill(Skill.INSTANT_TRANSMISSION)
        # quirk: at exactly 25 it costs nothing
        max_ki = ch.maximum_ki()
        cost = (
            max_ki // 40
            if skill > 75
            else max_ki // 20
            if skill > 50
            else max_ki // 15
            if skill > 25
            else max_ki // 10
            if skill < 25
            else 0
        )
        if ch.current_ki() - cost < 0:
            ch.send("You do not have enough ki to instantaneously move.\r\n")
            return
        perc = axion_dice(g, 0)

        location = room_vnum(0)
        tar: Character | None = None
        planet = next((room for name, room in _PLANETS_BY_KI if str_eq_nocase(arg, name)), None)
        if planet is not None:
            location = room_vnum(planet)
        else:
            tar = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_WORLD)
            if tar is None:
                ch.send("@RThat target was not found.@n\r\n{}", syntax)
                return

        if skill < perc or (ch.fighting and rand_number(g, 1, 2) <= 1):
            if tar is ch:
                ch.send(_SELF_TRANSMISSION)
                return
            ch.send("You prepare to move instantly but mess up the process and waste some of your ki!\r\n")
            ch.lose_ki(cost, 0)
            ch.improve_skill(Skill.INSTANT_TRANSMISSION, 2)
            ch.wait = PULSE_2SEC
            return

        ch.reveal_hiding(0)
        ch.wait = PULSE_2SEC
        if tar is None:
            ch.lose_ki(cost, 0)
            act(
                g,
                "@wPlacing two fingers on your forehead you close your eyes and concentrate. Accelerating to such a speed that you move faster than light and arrive almost instantly at your destination. Having located the planet by its collective population's ki.@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@w$n@w places two fingers on $s forehead and disappears in an instant!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.notvict),
            )
            handle_teleport(g, ch, None, location)
            ch.improve_skill(Skill.INSTANT_TRANSMISSION, 2)
            return
        why = _unreachable(g, ch, tar)
        if why:
            ch.send(why)
            return
        ch.lose_ki(cost, 0)
        act_triple(
            g,
            act_msgs(
                "@wPlacing two fingers on your forehead you close your eyes and concentrate. Accelerating to such a speed that you move through the molecules of the universe faster than the speed of light. You stop as you arrive at $N@w!@n",
                "@w$n@w appears in an instant out of nowhere right next to you!@n",
                "@w$n@w places two fingers on $s forehead and disappears in an instant!@n",
                True,
            ),
            ch,
            None,
            tar,
        )
        set_flag(ch, PlayerFlag.TRANSMISSION, True)
        handle_teleport(g, ch, tar, room_vnum(0))
        ch.improve_skill(Skill.INSTANT_TRANSMISSION, 2)


class CmdTransform(Command):
    names = ("transform",)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not ch.race.can_transform:
            ch.send("You do not have a transformation.\r\n")
            return
        npc = ch.is_npc()
        # R: Hidden transformation stuff following this
        if not npc and ch.basepl < 50000:
            ch.send("@RYou are too weak to comprehend transforming!@n\r\n")
            return
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        # Called with no argument - display transformation information
        if not arg:
            race_display_forms(g, ch)
            if ch.transformation_requirement(1) > 0:
                race_display_trans_req(g, ch)
            return
        cur_form = race_current_form(g, ch)
        can_revert = ch.race.can_revert
        # If we are in kaioken or something weird like that, prevent transforming.
        if not race_check_can_transform(g, ch):
            return

        if str_eq_nocase("revert", arg):
            if not can_revert:
                ch.send("That would be unthinkable.\r\n")
                return
            if cur_form.flag is None:
                ch.send("You are not transformed.\r\n")
                return
            if ch.charge > 0:
                CmdCharge.run(ch, "release")
            race_echo_revert(g, ch, race_flag_to_tier(cur_form.flag))
            set_flag(ch, cur_form.flag, False)
            if arg2:  # revert and transform anew
                CmdTransform.run(ch, arg2)
            return

        trans = race_find_form(ch, arg)
        if trans is None:
            ch.send("You don't have that form.\r\n")
            return
        to_tier = race_flag_to_tier(trans.flag)
        # quirk: reads player_flag.killer (flag 0), meant the form's flag, for a form without one
        trans_flag = trans.flag if trans.flag is not None else PlayerFlag.KILLER
        if has_flag(ch, trans_flag):
            ch.send("You are already in that form! Try 'revert'.\r\n")
            return
        if not npc and ch.basepl < ch.transformation_requirement(to_tier):
            ch.send("You are not strong enough to handle that transformation!\r\n")
            return
        if not npc and ch.current_stamina() <= ch.maximum_stamina() * trans.drain:
            ch.send("You do not have enough stamina!")
            return
        # Pay the price to unlock form if necessary.
        if not npc and not race_check_trans_unlock(g, ch, to_tier):
            return

        if cur_form.flag is not None:
            set_flag(ch, cur_form.flag, False)
        # The stats are applied automatically just by having the flag.
        set_flag(ch, trans_flag, True)
        race_echo_transform(g, ch, to_tier)
        ch.reveal_hiding(0)  # No way is this a stealthy process...
        if ch.race.noisy_transformations:
            zone = find_zone_by_thing(g, ch.in_room)
            if zone is not None:
                send_to_zone(g, "An explosion of power ripples through the surrounding area!\r\n", zone)
        send_to_sense(g, 0, "You sense a nearby power grow unbelievably!", ch)
        send_to_scouter(
            g,
            str_format("@D[@GBlip@D]@r Transformed Powerlevel@D: [@Y{}@D]", add_commas(ch.current_power_level())),
            ch,
            1,
            0,
        )


@dataclass(frozen=True, slots=True)
class _medical_product:
    """What a TCX-Medical Equipment Construction Kit can make, by aid's word for it"""

    word: str
    vnum: int
    skill: int  # the first aid it takes
    difficulty: int  # added to the roll against it
    failed: str
    made: str
    made_seen: str


_MEDICAL_PRODUCTS = (
    _medical_product("adrenex", 381, 65, 15,
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. As you begin to construct an Andrenex Adreneline Injector you screw up and end up breaking the water tight seal. The adreneline leaks out and is wasted.@n",
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. Your knowledge in basic medical devices and treatments helps you as you successfully construct an Adrenex Adreneline Injector@n",
                     "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A moment later $e holds up a completed Adrenex Adreneline Injector!@n"),
    _medical_product("antitoxin", 383, 40, 5,
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. As you complete the Antitoxin Injector you notice that you didn't seal the syringe properly and it all leaks out.@n",
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. Your knowledge in basic medical devices and treatments helps you as you successfully assemble the Antitoxin Injector.@n",
                     "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A moment later $e holds up a completed Antitoxin Injector!@n"),
    _medical_product("salve", 382, 50, 10,
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. As you go to put the salve ingredients into the kit's salve compartment and set the temperature you accidentally set it too high. The salve is burned and ruined. Yes you managed to burn a burn salve.@n",
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. Your knowledge in basic medical devices and treatments helps you as you successfully boil a burn salve to perfection and it is automatically placed in a jar.@n",
                     "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A moment later $e holds up a jar of burn salve!@n"),
    _medical_product("formula-82", 385, 40, 15,
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. As you complete a vial of Formula 82 you notice that you read the mixture measurements wrong. You dispose of the vile vial immediately.@n",
                     "@WYou unlock and open the TCX-M.E.C.K. case. The case hisses as its lid opens. Your knowledge in basic medical devices and treatments helps you as you successfully assemble a vial of Formula 82.@n",
                     "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A moment later $e holds up a completed Vial of Formula 82!@n"),
)  # fmt: skip


def _construct_aid(g: GameWorld, ch: Character, p: _medical_product, kit: Object) -> None:
    """aid (product): one made with a construction kit, which is used up either way"""
    if ch.skill(Skill.FIRST_AID) < p.skill:
        ch.send("You need at least a skill level of {:d} in First Aid.\r\n", p.skill)
        return
    if ch.skill(Skill.FIRST_AID) < axion_dice(g, p.difficulty):
        act(g, p.failed, True, ch, None, None, act_target(act_to.actor))
        act(
            g,
            "@C$n@W holds a steel case up and opens it. The case hisses as its lid opens. @C$n@W wastes no time as $e reaches into the case and begins constructing something. A frown forms on $s face as it appears that $e has failed.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        kit.extract()
    else:
        act(g, p.made, True, ch, None, None, act_target(act_to.actor))
        act(g, p.made_seen, True, ch, None, None, act_target(act_to.room))
        product = nn(read_object(g, obj_vnum(p.vnum)))
        product.add_unique_id()
        ch.inventory.add(product)
        kit.extract()
        ch.improve_skill(Skill.FIRST_AID, 1)
    ch.wait = PULSE_3SEC


def _bandage(g: GameWorld, ch: Character, target: str, bandages: Object) -> None:
    """aid (anything else) (target): bandaging their wounds"""
    vict = find_char(g, ch, search_target(target), FindFlag.CHAR_ROOM, "Apply first aid to who?\r\n")
    if reject(vict, g, ch):
        return
    if vict.is_npc():
        ch.send("What ever for?\r\n")
        return
    if vict.race is Race.ANDROID:
        ch.send("They are an android!\r\n")
        return
    if has_flag(vict, PlayerFlag.BANDAGED) or has_flag(vict, AffFlag.SPIRIT):
        ch.send(
            "They are already bandaged!\r\n"
            if has_flag(vict, PlayerFlag.BANDAGED)
            else "The dead don't need first aid.\r\n"
        )
        ch.wait = PULSE_3SEC
        return
    if vict is not ch:
        ch.send("You attempt to lend first aid to {}.\r\n", vict.display_name())
    act(g, "$n attempts to bandage $N's wounds.", True, ch, None, vict, act_target(act_to.room))
    if ch.skill(Skill.FIRST_AID) + 1 > axion_dice(g, 0):
        ch.send("You bandage {}'s wounds.\r\n", vict.display_name())
        roll = int(
            vict.effective_maximum_power_level() // 100 * (ch.aff_abils.wis // 4)
            + vict.effective_maximum_power_level() * 0.25
        )
        if ch.has_bonus(BonusTrait.HEALER):
            roll = int(roll + roll * 0.1)
        vict.gain_health(roll, True)
        vict.send("Your wounds are bandaged by {}!\r\n", ch.display_name())
        act(g, "$n's wounds are stablized by $N!", True, vict, None, ch, act_target(act_to.notvict))
        set_flag(vict, PlayerFlag.BANDAGED, True)
    elif vict is not ch:
        ch.send("You fail to bandage their wounds properly, wasting the set of bandages...\r\n")
        act(
            g,
            "$N fails to bandage $n's wounds properly, wasting an entire set of bandages...",
            True,
            vict,
            None,
            ch,
            act_target(act_to.notvict),
        )
        act(
            g,
            "$N fails to bandage your wounds properly, wasting an entire set of bandages...",
            True,
            vict,
            None,
            ch,
            act_target(act_to.actor),
        )
    else:
        act(
            g,
            "$N fails to bandage $s wounds properly, wasting an entire set of bandages...",
            True,
            vict,
            None,
            ch,
            act_target(act_to.notvict),
        )
        act(
            g,
            "You fail to bandage your wounds properly, wasting an entire set of bandages...",
            True,
            vict,
            None,
            ch,
            act_target(act_to.vict),
        )
    bandages.extract()
    ch.improve_skill(Skill.FIRST_AID, 1)
    ch.wait = PULSE_3SEC


class CmdAid(Command):
    names = ("aid",)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if ch.is_npc():
            return
        if not arg:
            ch.send(
                "Syntax: aid heal (target)\r\n        aid adrenex\r\n        aid antitoxin\r\n        aid salve\r\n        aid formula-82\r\n"
            )
            return
        # a product made with a construction kit (380), or else bandages (47)
        product = next((p for p in _MEDICAL_PRODUCTS if str_eq_nocase(arg, p.word)), None)
        constructing = product is not None
        supplies = _sound_kit(g, ch, 380 if constructing else 47)
        if supplies is None:
            ch.send(
                "You need a TCX-Medical Equipment Construction Kit.\r\n"
                if constructing
                else "You need bandages to be able to use first aid.\r\n"
            )
            return
        if product is not None:
            _construct_aid(g, ch, product, supplies)
        else:
            _bandage(g, ch, arg2, supplies)


class CmdAura(Command):
    names = ("aura",)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        refusal = ""
        if not arg:
            refusal = "Syntax: aura light\r\n"
        elif ch.charge:
            refusal = "You can't focus enough on this while charging."
        elif has_flag(ch, PlayerFlag.POWERUP):
            refusal = "You are busy powering up!\r\n"
        elif not str_eq_nocase(arg, "light"):
            return
        elif ch.skill(Skill.FOCUS) < 75 or ch.skill(Skill.CONCENTRATION) < 75:
            refusal = "You need at least a skill level of 75 in Focus and Concentration to use this.\r\n"
        if refusal:
            ch.send(refusal)
            return
        if has_flag(ch, PlayerFlag.AURALIGHT):
            ch.send("Your aura fades as you stop shining light.\r\n")
            act(
                g,
                "$n's aura fades as they stop shining light on the area.",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            set_flag(ch, PlayerFlag.AURALIGHT, False)
            room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) - 1)
            return
        if ch.current_ki() <= ch.maximum_ki() * 0.12:
            ch.send("You don't have enough KI to do that.\r\n")
            return
        if ch.in_room is not None:
            room_set_light(g, ch.in_room, room_get_light(g, ch.in_room) + 1)
        ch.reveal_hiding(0)
        ch.lose_ki_percent(0.12, 0)
        ch.send(
            "A bright {} aura begins to burn around you as you provide light to the surrounding area!\r\n",
            ch.aura.label,
        )
        act(
            g,
            str_format(
                "@wA {} aura flashes up brightly around $n@w as they provide light to the area.@n",
                ch.aura.label,
            ),
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        set_flag(ch, PlayerFlag.AURALIGHT, True)
