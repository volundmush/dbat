"""The ki balls."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from dbat.combat.accuracy import cool_down, critical
from dbat.combat.arith import tier
from dbat.combat.damage import attack_damage
from dbat.combat.defence import defender_intercepts
from dbat.combat.engine.ki import Absorbed, KiAttack, Scatter, charge_share
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Flight, HitSpot, Outcome
from dbat.commands.base import Command, Name
from dbat.commands.offense.area import (
    EXPLOSION_ESCAPE,
    EXPLOSION_HIT,
    EXPLOSION_VANISH,
    AreaAttack,
    area_attack,
    area_fair_game,
    area_knockdown,
)
from dbat.commands.offense.texts import kiballs as texts
from dbat.consts import (
    AffFlag,
    FindFlag,
    Position,
    act_to,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_people
from dbat.entities.objects import read_object
from dbat.entities.relocate import obj_to_room
from dbat.net.messages import act, act_msgs, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.techniques import tech_handle_charge, tech_handle_crashdown
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import rand_number
from dbat.vnum import obj_vnum

__all__ = [
    "ChargedBall",
    "CmdBlessedhammer",
    "CmdCrusher",
    "CmdDeathball",
    "CmdGenkidama",
    "CmdGenocide",
    "CmdHellspear",
    "CmdKiball",
    "CmdSpiritball",
]


_NO_BALL = obj_vnum(0)
_NO_MSGS = act_msgs()


@dataclass(slots=True, frozen=True, eq=False)
class charged_ball:
    skill: Skill
    kind: AttackKind
    vnum: obj_vnum = _NO_BALL  # the ball
    cooldown: int = 0  # cool_down() when made, if not 0
    charge_bonus: bool = False  # the user gains a tenth of their power level as charge
    gather: Callable[[GameWorld, Character], None] | None = None  # before it forms
    fail_to_char: str = ""
    fail_to_room: str = ""
    formed: act_msgs = _NO_MSGS


def genki_gather(g: GameWorld, ch: Character) -> None:
    for friend_char in room_people(g, ch.in_room):
        if friend_char == ch:
            continue
        if has_flag(friend_char, AffFlag.GROUP) and (
            friend_char.master == ch or ch.master == friend_char or friend_char.master == ch.master
        ):
            ch.charge = ch.charge + ch.current_ki() // 10
            ch.lose_ki(ch.current_ki() // 20, 0)


GENOCIDE = charged_ball(
    skill=Skill.GENOCIDE,
    kind=AttackKind.GENOCIDE,
    vnum=obj_vnum(83),
    charge_bonus=True,
    fail_to_char="@WYou raise one arm above your head and pour your charged ki there. A large swirling pink ball of energy begins to form above your raised hand. You lose concentration and the ball of energy dissipates!@n",
    fail_to_room="@C$n@W raises one arm above $s head and pours $s charged ki there. A large swirling pink ball of energy begins to form above $s raised hand. @C$n@W loses concentration and the ball of energy dissipates!@n",
    formed=act_msgs(
        "@WYou raise one arm above your head and pour your charged ki there. A large swirling pink ball of energy begins to form above your raised hand. You grin viciously as the @mG@Me@wn@mo@Mc@wi@md@Me@W attack is complete and you toss it at @c$N@W!@n",
        "@C$n@W raises one arm above $s head and pours $s charged ki there. A large swirling pink ball of energy begins to form above $s raised hand. @C$n@W grins viciously as the @mG@Me@wn@mo@Mc@wi@md@Me@W attack is complete and $e tosses it at YOU!@n",
        "@C$n@W raises one arm above $s head and pours $s charged ki there. A large swirling pink ball of energy begins to form above $s raised hand. @C$n@W grins viciously as the @mG@Me@wn@mo@Mc@wi@md@Me@W attack is complete and $e tosses it at @c$N@W!@n",
        True,
    ),
)

GENKIDAMA = charged_ball(
    skill=Skill.GENKI_DAMA,
    kind=AttackKind.GENKI_DAMA,
    vnum=obj_vnum(82),
    cooldown=10,
    gather=genki_gather,
    fail_to_char="@WYou raise both your arms upwards and begin to pool your charged ki there. You also start calling on the ki of all living beings in the vicinity who are willing to help. Your concentration wavers though and you waste the energy you have!@n",
    fail_to_room="@C$n@W raises both $s arms upwards and begin to pool $s charged ki there. @C$n@W also starts calling on the ki of all living beings in the vicinity who are willing to help. @C$n@W's concentration wavers though and $e wastes the energy $e has!@n",
    formed=act_msgs(
        "@WYou raise both your arms upwards and begin to pool your charged ki there. You also start calling on the ki of all living beings in the vicinity who are willing to help. A large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W forms above your hands, when it is finished you lob it toward @c$N@W!@n",
        "@C$n@W raises both $s arms upwards and begin to pool $s charged ki there. @C$n@W also starts calling on the ki of all living beings in the vicinity who are willing to help. A large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W forms above $s hands, when it is finished $e lobs it toward YOU!@n",
        "@C$n@W raises both $s arms upwards and begin to pool $s charged ki there. @C$n@W also starts calling on the ki of all living beings in the vicinity who are willing to help. A large @cS@Cp@wi@cr@Ci@wt @cB@Co@wm@cb@W forms above $s hands, when it is finished $e lobs it toward @c$N@W!@n",
        True,
    ),
)


def form_charged_ball(g: GameWorld, ch: Character, argument: str, b: charged_ball) -> None:
    perc = 0
    prob = 0
    attperc = 0.5
    minimum = 0.4
    vict = None
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not ch.can_bear_gravity() or not ch.check_skill(b.skill) or not ch.limbs_usable(0):
        return
    if (not arg) and not ch.fighting:
        ch.send("Direct it at who?\r\n")
        return
    ok, attperc = tech_handle_charge(g, ch, arg2, minimum, attperc)
    if not ok:
        return
    if ch.maximum_ki() * attperc > ch.charge:
        attperc = charge_share(ch)
    if not ch.has_points_for(int(ch.maximum_ki() * minimum), 0):
        return
    if not arg or (vict := get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)) is None:
        foe = ch.fighting
        if foe is not None and foe.in_room == ch.in_room:
            vict = foe
        else:
            ch.send("No one around here by that name.\r\n")
            return
    if not ch.can_kill(vict, None, 3):
        return
    if defender_intercepts(vict, ch):
        vict = nn(vict.defender)
    prob = ch.skill_for_attempt(b.skill)
    perc = rand_number(g, 1, 115)
    if prob < perc - 20:
        act(g, b.fail_to_char, True, ch, None, None, act_target(act_to.actor))
        act(g, b.fail_to_room, True, ch, None, None, act_target(act_to.room))
        Hit(ch, vict, 0, DamageSort.KI).deal()
        ch.pay_points(attperc, 0)
        if b.cooldown:
            cool_down(ch, b.cooldown)
        ch.improve_skill(b.skill, 2)
        return
    if b.gather is not None:
        b.gather(g, ch)
    dista = int(15 - (ch.aff_abils.intel * 0.1))
    if ch.skill(b.skill) >= 100:
        dista -= 3
    elif ch.skill(b.skill) >= 60:
        dista -= 2
    elif ch.skill(b.skill) >= 40:
        dista -= 1
    obj = nn(read_object(g, b.vnum))
    obj_to_room(g, obj, vict.in_room)
    if b.charge_bonus:
        ch.charge = ch.charge + ch.effective_maximum_power_level() // 10
    obj.target = vict
    obj.kicharge = attack_damage(ch, b.kind, prob, attperc)
    obj.kitype = b.skill
    obj.user = ch
    obj.distance = dista
    ch.pay_points(attperc, 0)
    act(g, b.formed.to_char, b.formed.hide, ch, None, vict, act_target(act_to.actor))
    act(g, b.formed.to_vict, b.formed.hide, ch, None, vict, act_target(act_to.vict))
    act(g, b.formed.to_room, b.formed.hide, ch, None, vict, act_target(act_to.notvict))
    if b.cooldown:
        cool_down(ch, b.cooldown)
    ch.improve_skill(b.skill, 2)


class ChargedBall(Command):
    """A ball of ki charged over the user's head before it's thrown: form_charged_ball() with its ball."""

    attack: ClassVar[charged_ball]

    def execute(self) -> None:
        form_charged_ball(self.g, self.ch, self.args, self.attack)


class CmdGenocide(ChargedBall):
    names = (Name("genocide", "genocid"),)
    min_position = Position.FIGHTING
    attack = GENOCIDE


class CmdGenkidama(ChargedBall):
    names = (Name("genkidama", "genkidam"),)
    priority = 20
    min_position = Position.FIGHTING
    attack = GENKIDAMA


HELL_SPEAR = area_attack(
    skill=Skill.HELL_SPEAR_BLAST,
    kind=AttackKind.HELL_SPEAR_BLAST,
    attperc=0.3,
    minimum=0.1,
    worth=area_fair_game,
    caught=area_fair_game,
    cooldown_last=5,
    dodge_low=-10,
    knockdown=area_knockdown.one_in_four,
    fail=act_msgs(
        "@WYou fly up higher in the air while holding your hand up above your head. Your charged ki is condensed and materialized in the grasp of your raised hand forming a spear of energy. The spear disolves as you screw up the technique!@n",
        "",
        "@C$n@W flies up higher in the air while holding $s hand up above $s head. @C$n@W's charged ki is condensed and materialized in the grasp of $s raised hand forming a spear of energy. The spear disolves as $e screws up the technique!@n",
    ),
    launch=act_msgs(
        "@WYou fly up higher in the air while holding your hand above your head. Your charged ki is condensed and materialized in the grasp of your raised hand forming a spear of energy. Grinning evily you aim the spear at the ground below and throw it. As the red spear of energy slams into the ground your laughter rings throughout the area, and the @rH@Re@Dl@Wl @rS@Rp@De@Wa@wr B@rl@Ra@Ds@wt@W erupts with a roar!@n",
        "",
        "@C$n@W flies up higher in the air while holding $s hand above $s head. @C$n@W's charged ki is condensed and materialized in the grasp of $s raised hand forming a spear of energy. Grinning evily $e aims the spear at the ground below and throws it. As the red spear of energy slams into the ground $s laughter rings throughout the area, and the @rH@Re@Dl@Wl @rS@Rp@De@Wa@wr B@rl@Ra@Ds@wt@W erupts with a roar!@n",
    ),
    vanish=EXPLOSION_VANISH,
    escape=EXPLOSION_ESCAPE,
    hit=EXPLOSION_HIT,
)


class CmdHellspear(AreaAttack):
    names = (Name("hellspear", "hellspea"),)
    min_position = Position.FIGHTING
    attack = HELL_SPEAR


class CmdCrusher(KiAttack):
    names = (Name("crusher", "crushe"),)
    min_position = Position.FIGHTING
    skill = Skill.CRUSHER_BALL
    kind = AttackKind.CRUSHER_BALL
    title = "Crusher Ball"
    text = texts.CRUSHER
    share = 0.2
    least = 0.10
    cooldown = 7
    perfections = True
    limb_chance = 180
    scatter = Scatter(damage=10, cap=90)

    def after_hit(self) -> None:
        if rand_number(self.g, 1, 3) == 3:
            tech_handle_crashdown(self.g, self.ch, self.vict)


class CmdBlessedhammer(KiAttack):
    names = (Name("blessedhammer", "bham"),)
    min_position = Position.FIGHTING
    skill = Skill.BLESSED_HAMMER
    kind = AttackKind.KOUSENGAN
    title = "@WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@C"
    text = texts.BLESSED_HAMMER
    share = 0.05
    least = 0.01
    cooldown = 5
    needs_arms = False
    dodge_kind = AttackKind.DEATHBEAM
    power_critical = True
    surer = 15

    def bonus_damage(self) -> None:
        """A barrier weakens it."""
        if has_flag(self.vict, AffFlag.SANCTUARY):
            self.dmg = int(self.dmg * critical(self.ch, HitSpot.ARM))

    def after_hit(self) -> None:
        vict = self.vict
        if not has_flag(vict, AffFlag.BURNED) and rand_number(self.g, 1, 4) == 3 and vict.race is not Race.DEMON:
            vict.send("@RYou are burned by the attack!@n\r\n")
            self.send("@RThey are burned by the attack!@n\r\n")
            set_flag(vict, AffFlag.BURNED, True)


class CmdDeathball(KiAttack):
    names = (Name("deathball", "deathbal"),)
    min_position = Position.FIGHTING
    skill = Skill.DEATHBALL
    kind = AttackKind.DEATHBALL
    title = "Deathball"
    text = texts.DEATHBALL
    share = 0.3
    least = 0.15
    cooldown = 8
    kill_mode = 3
    blockable = False
    limb_chance = 170
    scatter = Scatter(damage=20, cap=80)

    def aim(self) -> None:
        super().aim()
        self.chance -= rand_number(self.g, 8, 10)

    def critical(self) -> None:
        """quirk: an arm counts as the head"""
        match self.spot:
            case HitSpot.HEAD:
                self.dmg *= 4
            case HitSpot.ARM:
                self.dmg = int(self.dmg * critical(self.ch, HitSpot.HEAD))
            case _:
                super().critical()


class CmdSpiritball(KiAttack):
    names = ("spiritball",)
    min_position = Position.FIGHTING
    skill = Skill.SPIRIT_BALL
    kind = AttackKind.SPIRIT_BALL
    title = "Spirit Ball"
    text = texts.SPIRITBALL
    share = 0.25
    least = 0.20
    cooldown = 8
    kill_mode = 3
    parry_title = "spiritball"
    steers = Flight.GUIDED
    limb_chance = 170
    scatter = None

    def vanished(self) -> None:
        self.pay(Outcome.ZANZOKEN)
        self.goes_on(Flight.GUIDED)
        self.hit_for_nothing()
        self.tire_victim(200)

    def missed_spent(self) -> None:
        """quirk: hurts for nothing twice"""
        super().missed_spent()
        self.hit_for_nothing()

    def parried(self) -> None:
        super().parried()
        self.hit_for_nothing()


class CmdKiball(KiAttack):
    names = (Name("kiball", "kibal"),)
    min_position = Position.FIGHTING
    skill = Skill.KIBALL
    kind = AttackKind.KIBALL
    title = "kiball"
    text = texts.KIBALL
    share = 0.05
    least = 0.01
    cooldown = 5
    needs_free_hand = True
    block_improves = True
    limb_chance = 195
    absorbed_costs = Absorbed.ONE
    scatter = Scatter(damage=2, cap=98, explosion="")

    volley: int

    def aim(self) -> None:
        super().aim()
        self.volley = 1
        if rand_number(self.g, 1, 100) <= (tier(self.roll, ((100, 30), (75, 15), (50, 10))) or 0):
            self.volley = rand_number(self.g, 2, 3)

    def before_landing(self) -> None:
        if self.volley > 1:
            g, ch, vict = self.g, self.ch, self.vict
            act(g, "@CYour expertise has allowed you to fire multiple shots in a row!@n", True, ch, None, vict,
                act_target(act_to.actor))  # fmt: skip
            act(g, "@C$n's@C expertise has allowed $m to fire multiple shots in a row!@n", True, ch, None, vict,
                act_target(act_to.room))  # fmt: skip

    def times(self) -> int:
        return self.volley
