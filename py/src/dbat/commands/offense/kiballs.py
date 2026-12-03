"""The ki balls, as libs/dbat/src/commands/offense/kiballs.cpp."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from dbat.combat.accuracy import cool_down, critical
from dbat.combat.damage import attack_damage
from dbat.combat.defence import defender_intercepts
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Flight, HitSpot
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
from dbat.commands.offense.ki_attack import KiAttack, charge_share, ki_absorb, ki_attack, ki_shot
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
from dbat.structs import GameWorld, obj_vnum
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.techniques import tech_handle_charge, tech_handle_crashdown
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import rand_number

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


def crusher_crashdown(s: ki_shot) -> None:
    if rand_number(s.g, 1, 3) == 3:
        tech_handle_crashdown(s.g, s.ch, nn(s.vict))


def blessed_hammer_steady(s: ki_shot, prob: int) -> int:
    prob += 15
    return prob


def blessed_hammer_sanctuary(s: ki_shot) -> None:
    if has_flag(nn(s.vict), AffFlag.SANCTUARY):
        s.dmg = int(s.dmg * critical(s.ch, HitSpot.ARM))


def blessed_hammer_burn(s: ki_shot) -> None:
    if not has_flag(nn(s.vict), AffFlag.BURNED) and rand_number(s.g, 1, 4) == 3 and nn(s.vict).race is not Race.DEMON:
        nn(s.vict).send("@RYou are burned by the attack!@n\r\n")
        s.ch.send("@RThey are burned by the attack!@n\r\n")
        set_flag(nn(s.vict), AffFlag.BURNED, True)


def deathball_steady(s: ki_shot, prob: int) -> int:
    prob -= rand_number(s.g, 8, 10)
    return prob


def kiball_volley(s: ki_shot, prob: int) -> int:
    mult_roll = rand_number(s.g, 1, 100)
    mult_chance = 0
    if s.skill >= 100:
        mult_chance = 30
    elif s.skill >= 75:
        mult_chance = 15
    elif s.skill >= 50:
        mult_chance = 10
    if mult_roll <= mult_chance:
        s.landings = rand_number(s.g, 2, 3)
    return prob


def kiball_volley_message(s: ki_shot) -> None:
    if s.landings > 1:
        act(
            s.g,
            "@CYour expertise has allowed you to fire multiple shots in a row!@n",
            True,
            s.ch,
            None,
            nn(s.vict),
            act_target(act_to.actor),
        )
        act(
            s.g,
            "@C$n's@C expertise has allowed $m to fire multiple shots in a row!@n",
            True,
            s.ch,
            None,
            nn(s.vict),
            act_target(act_to.room),
        )


CRUSHER = ki_attack(
    skill=Skill.CRUSHER_BALL,
    name="Crusher Ball",
    kind=AttackKind.CRUSHER_BALL,
    attperc=0.2,
    minimum=0.10,
    cooldown=7,
    perfection=True,
    dodge_dmg_cap=90,
    dodge_dmg=10,
    limb_hurt=180,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your crusher ball!@n",
        "@WYou move quickly and block @C$n's@W crusher ball!@n",
        "@C$N@W moves quickly and blocks @c$n's@W crusher ball!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your crusher ball, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W crusher ball, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W crusher ball, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your crusher ball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a crusher ball at you, but misses!@n ",
        "@c$n@W fires a crusher ball at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your crusher ball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a crusher ball at you, but misses!@n",
        "@c$n@W fires a crusher ball at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S body!@n",
            "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR body!@n",
            "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S face!@n",
            "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR face!@n",
            "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S gut!@n",
            "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR gut!@n",
            "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S arm!@n",
            "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR arm!@n",
            "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou zoom up into the air higher than @c$N@W and raise your hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W you slam your hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into $S leg!@n",
            "@C$n@W zooms up into the air higher than you and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on YOU $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into YOUR leg!@n",
            "@C$n@W zooms up into the air higher than @c$N@W and raises $s hand. Charged @rred@W ki pools above that hand in a large blazing ball. Looking down on @c$N@W $e slams $s hand into the ball of energy while shouting '@rC@Rr@Wu@wsher @rB@Ra@Wl@wl!@W' Moments later the ball of energy slams into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a crusher ball at $p@W!@n",
    obj_to_room="@C$n@W fires a crusher ball at $p@W!@n",
    after_hit=crusher_crashdown,
)

BLESSED_HAMMER = ki_attack(
    skill=Skill.BLESSED_HAMMER,
    name="@WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@C",
    kind=AttackKind.KOUSENGAN,
    attperc=0.05,
    minimum=0.01,
    cooldown=5,
    needs_arms=False,
    powerhit_crit=True,
    dodge_kind=AttackKind.DEATHBEAM,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@n!@n",
        "@WYou move quickly and block @C$n's@W @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@n!@n",
        "@C$N@W moves quickly and blocks @c$n's@W @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@n!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W misses, flying through the air harmlessly!@n",
        "@C$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W at you, but misses!@n ",
        "@c$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W misses, flying through the air harmlessly!@n",
        "@C$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W at you, but misses!@n",
        "@c$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@W at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer before hurling it with all your might into their chest!@n",
            "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at you with all their @Rmight@W into YOUR chest!@n",
            "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at @c$N@W with all their might into @c$N@W's chest!@n",
            True,
        ),
        act_msgs(
            "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer before hurling it with all your might into their face!@n",
            "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at you with all their @Rmight@W into YOUR face!@n",
            "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at @c$N@W with all their might into @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer before hurling it with all your might into their gut!@n",
            "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at you with all their @Rmight@W into YOUR gut!@n",
            "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at @c$N@W with all their might into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer before hurling it with all your might into their arm!@n",
            "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at you with all their @Rmight@W into YOUR arm!@n",
            "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at @c$N@W with all their might into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WFocusing your attention on @R$N@W, you reach back and form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer before hurling it with all your might into their leg!@n",
            "@C$n@W narrows $s eyes and focuses $s energy. They reach back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at you with all their @Rmight@W into YOUR leg!@n",
            "@C$n@W narrows their eyes at @c$N@W. $n reaches back to form an @ne@Dt@nh@De@nr@De@na@Dl @Whammer which they hurl at @c$N@W with all their might into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr at $p@W!@n",
    obj_to_room="@C$n@W fires a @WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr at $p@W!@n",
    steady=blessed_hammer_steady,
    bonus_damage=blessed_hammer_sanctuary,
    after_hit=blessed_hammer_burn,
)

DEATHBALL = ki_attack(
    skill=Skill.DEATHBALL,
    name="Deathball",
    kind=AttackKind.DEATHBALL,
    attperc=0.3,
    minimum=0.15,
    cooldown=8,
    kill_mode=3,
    dodge_dmg_cap=80,
    dodge_dmg=20,
    limb_hurt=170,
    head_mult=4,
    arm_crit=HitSpot.HEAD,
    blockable=False,
    dodge=act_msgs(
        "@C$N@W manages to dodge your deathball, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W deathball, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W deathball, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your deathball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a deathball at you, but misses!@n ",
        "@c$n@W fires a deathball at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your deathball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a deathball at you, but misses!@n",
        "@c$n@W fires a deathball at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S body before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes into YOUR body before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at @c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and crushes into $S body before exploding into a massive blast!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S head before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes into YOUR head before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at @c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and crushes into $S head before exploding into a massive blast!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S gut before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes into YOUR gut before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at @c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and crushes into $S gut before exploding into a massive blast!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S arm before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes into YOUR arm before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at @c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and crushes into $S arm before exploding into a massive blast!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand with its index finger extended upwards. Your charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as you look down on @c$N@W. You move the hand that formed the attack and point at $M as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above you follows the movement! It descends on $M and crushes into $S leg before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on YOU. @C$n@W moves the hand that formed the attack and points at YOU as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on YOU and crushes into YOUR leg before exploding into a massive blast!@n",
            "@C$n@W raises $s hand with its index finger extended upwards. @C$n@W's charged ki begins to pool above that finger, forming a small @rred@W orb of energy. The orb of energy quickly grows to an enormous size as $e looks down on @c$N@W. @C$n@W moves the hand that formed the attack and points at @c$N@W as the @rD@Re@Da@rt@Rh@Db@ra@Rl@Dl@W above $m follows the movement! It descends on @c$N@W and crushes into $S leg before exploding into a massive blast!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a deathball at $p@W!@n",
    obj_to_room="@C$n@W fires a deathball at $p@W!@n",
    steady=deathball_steady,
)

SPIRITBALL = ki_attack(
    skill=Skill.SPIRIT_BALL,
    name="Spirit Ball",
    parry_name="spiritball",
    kind=AttackKind.SPIRIT_BALL,
    attperc=0.25,
    minimum=0.20,
    cooldown=8,
    kill_mode=3,
    limb_hurt=170,
    steers=Flight.GUIDED,
    guided=True,
    dodge_scatters=False,
    parry=act_msgs(
        "@C$N@W deflects your Spirit Ball, sending it flying away!@n",
        "@WYou deflect @C$n's@W Spirit Ball sending it flying away!@n",
        "@C$N@W deflects @c$n's@W Spirit Ball sending it flying away!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks the Spirit Ball!@n",
        "@WYou move quickly and block @C$n's@W Spirit Ball!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Spirit Ball!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Spirit Ball, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Spirit Ball, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Spirit Ball, letting it slam into the surroundings!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your spirit ball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a spirit ball at you, but misses!@n ",
        "@c$n@W fires a spirit ball at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your spirit ball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a spirit ball at you, but misses!@n",
        "@c$n@W fires a spirit ball at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to creep up your arm and form a large glowing orb of energy above your upraised palm. With your @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S body, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR body, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's body, and explodes with a load roar!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to creep up your arm and form a large glowing orb of energy above your upraised palm. With your @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S head, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR head, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's head, and explodes with a load roar!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to creep up your arm and form a large glowing orb of energy above your upraised palm. With your @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S gut, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR gut, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's gut, and explodes with a load roar!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to creep up your arm and form a large glowing orb of energy above your upraised palm. With your @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S arm, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR arm, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's arm, and explodes with a load roar!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your palm upward with your arm bent in front of you. Your charged ki slowly begins to creep up your arm and form a large glowing orb of energy above your upraised palm. With your @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted you move your hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into $S leg, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at YOU! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at you, slamming into YOUR leg, and explodes with a load roar!@n",
            "@C$n@W raises $s palm upward with $s arm bent in front of $m. @C$n@W's charged ki slowly begins to creep up $s arm and form a large glowing orb of energy above $s upraised palm. With $s @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wcompleted $e moves $s hand with index and middle fingers pointing at @c$N@W! The @yS@Yp@Wi@wri@yt @YB@Wa@wll @Wflies at $M, slamming into @c$N@W's leg, and explodes with a load roar!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a spirit ball at $p@W!@n",
    obj_to_room="@C$n@W fires a spirit ball at $p@W!@n",
)

KIBALL = ki_attack(
    skill=Skill.KIBALL,
    name="kiball",
    kind=AttackKind.KIBALL,
    attperc=0.05,
    minimum=0.01,
    cooldown=5,
    absorb=ki_absorb.costs_one,
    block_improves=True,
    dodge_dmg_cap=98,
    dodge_dmg=2,
    limb_hurt=195,
    needs_free_hand=True,
    dodge_explosion="",
    parry=act_msgs(
        "@C$N@W deflects your kiball, sending it flying away!@n",
        "@WYou deflect @C$n's@W kiball sending it flying away!@n",
        "@C$N@W deflects @c$n's@W kiball sending it flying away!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks kiball!@n",
        "@WYou move quickly and block @C$n's@W kiball!@n",
        "@C$N@W moves quickly and blocks @c$n's@W kiball!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your kiball, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kiball, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kiball, letting it slam into the surroundings!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your kiball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow kiball at you, but misses!@n",
        "@c$n@W fires a bright yellow kiball at @C$N@W, but somehow misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your kiball misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow kiball at you, but misses!@n",
        "@c$n@W fires a bright yellow kiball at @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball slams into $M quickly and explodes with roaring light!@n",
            "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball slams into you quickly and explodes with roaring light!@n",
            "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball slams into $M quickly and explodes with roaring light!@n",
            True,
        ),
        act_msgs(
            "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball slams into $S face and explodes, shrouding $S head with smoke!@n",
            "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball slams into your face and explodes, leaving you choking on smoke!@n",
            "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball slams into $S face and explodes, shrouding $S head with smoke!@n",
            True,
        ),
        act_msgs(
            "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball slams into $S body and explodes with a loud roar!@n",
            "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball slams into your body and explodes with a loud roar!@n",
            "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball slams into $S body and explodes with a loud roar!@n",
            True,
        ),
        act_msgs(
            "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball grazes $S arm and explodes shortly after!@n",
            "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball grazes your arm and explodes shortly after!@n",
            "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball grazes $S arm and explodes shortly after!@n",
            True,
        ),
        act_msgs(
            "@WYou hold out your hand towards @C$N@W, and fire a bright yellow kiball! The kiball grazes $S leg and explodes shortly after!@n",
            "@c$n@W holds out $s hand towards you, and fires a bright yellow kiball! The kiball grazes your leg and explodes shortly after!@n",
            "@c$n@W holds out $s hand towards @C$N@W, and fires a bright yellow kiball! The kiball grazes $S leg and explodes shortly after!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a kiball at $p@W!@n",
    obj_to_room="@C$n@W fires a kiball at $p@W!@n",
    obj_hide=True,
    steady=kiball_volley,
    before_landing=kiball_volley_message,
)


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
        attperc = charge_share(g, ch)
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


class CmdSpiritball(KiAttack):
    names = ("spiritball",)
    min_position = Position.FIGHTING
    attack = SPIRITBALL


class CmdDeathball(KiAttack):
    names = (Name("deathball", "deathbal"),)
    min_position = Position.FIGHTING
    attack = DEATHBALL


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
    attack = CRUSHER


class CmdBlessedhammer(KiAttack):
    names = (Name("blessedhammer", "bham"),)
    min_position = Position.FIGHTING
    attack = BLESSED_HAMMER


class CmdKiball(KiAttack):
    names = (Name("kiball", "kibal"),)
    min_position = Position.FIGHTING
    attack = KIBALL
