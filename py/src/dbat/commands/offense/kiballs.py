"""The ki balls, as libs/dbat/src/commands/offense/kiballs.cpp."""

# ruff: noqa: E501 - made from the C++ one for one


from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.command import ported
from dbat.commands.offense.area import (
    EXPLOSION_ESCAPE,
    EXPLOSION_HIT,
    EXPLOSION_VANISH,
    area_attack,
    area_fair_game,
    area_knockdown,
    perform_area_attack,
)
from dbat.commands.offense.ki_attack import charge_share, ki_absorb, ki_attack, ki_shot, perform_ki_attack
from dbat.consts import (
    SKILL_BLESSEDHAMMER,
    SKILL_CRUSHER,
    SKILL_DEATHBALL,
    SKILL_GENKIDAMA,
    SKILL_GENOCIDE,
    SKILL_HELLSPEAR,
    SKILL_KIBALL,
    SKILL_SPIRITBALL,
    act_to,
    aff_flag,
    find_flag,
)
from dbat.entities.accessors import (
    char_get_aff_abils_intel,
    char_get_charge,
    char_get_defender,
    char_get_fighting,
    char_get_in_room,
    char_get_master,
    char_set_charge,
    obj_set_distance,
    obj_set_kicharge,
    obj_set_kitype,
    obj_set_target,
    obj_set_user,
)
from dbat.entities.character_utils import (
    can_grav,
    can_kill,
    char_aff_flagged,
    char_aff_set,
    char_get_skill,
    char_is_demon,
    check_points,
    check_skill,
    decCurKI,
    getCurKI,
    getEffMaxPL,
    getMaxKI,
    improve_skill,
    init_skill,
    limb_ok,
    pcost,
    send_to_char,
)
from dbat.entities.iterate import room_people
from dbat.entities.objects import read_object
from dbat.entities.relocate import obj_to_room
from dbat.net.messages import act, act_msgs, act_target
from dbat.structs import GameWorld, char_data, obj_vnum
from dbat.systems.combat import calc_critical, damtype, handle_cooldown, handle_defender, hurt
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.techniques import tech_handle_charge, tech_handle_crashdown
from dbat.util.args import take_arg
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, nn
from dbat.util.rng import rand_number

__all__ = [
    "do_blessedhammer",
    "do_crusher",
    "do_deathball",
    "do_genki",
    "do_geno",
    "do_hellspear",
    "do_kiball",
    "do_spiritball",
]


def crusher_crashdown(s: ki_shot) -> None:
    if rand_number(s.g, 1, 3) == 3:
        tech_handle_crashdown(s.g, s.ch, nn(s.vict))


def blessed_hammer_steady(s: ki_shot, prob: int) -> int:
    prob += 15
    return prob


def blessed_hammer_sanctuary(s: ki_shot) -> None:
    if char_aff_flagged(nn(s.vict), aff_flag.sanctuary):
        s.dmg = int(long_double_times(s.dmg, calc_critical(s.g, s.ch, 1)))


def blessed_hammer_burn(s: ki_shot) -> None:
    if (
        not char_aff_flagged(nn(s.vict), aff_flag.burned)
        and rand_number(s.g, 1, 4) == 3
        and not char_is_demon(nn(s.vict))
    ):
        send_to_char(s.g, nn(s.vict), "@RYou are burned by the attack!@n\r\n")
        send_to_char(s.g, s.ch, "@RThey are burned by the attack!@n\r\n")
        char_aff_set(nn(s.vict), aff_flag.burned, True)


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
    skill=SKILL_CRUSHER,
    name="Crusher Ball",
    damtype=29,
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
    skill=SKILL_BLESSEDHAMMER,
    name="@WB@Dl@We@Ds@Ws@De@Wd @DH@Wa@Dm@Wm@De@Wr@C",
    damtype=42,
    attperc=0.05,
    minimum=0.01,
    cooldown=5,
    needs_arms=False,
    powerhit_crit=True,
    dodge_damtype=17,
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
    skill=SKILL_DEATHBALL,
    name="Deathball",
    damtype=38,
    attperc=0.3,
    minimum=0.15,
    cooldown=8,
    kill_mode=3,
    dodge_dmg_cap=80,
    dodge_dmg=20,
    limb_hurt=170,
    head_mult=4,
    arm_crit=0,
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
    skill=SKILL_SPIRITBALL,
    name="Spirit Ball",
    parry_name="spiritball",
    damtype=39,
    attperc=0.25,
    minimum=0.20,
    cooldown=8,
    kill_mode=3,
    limb_hurt=170,
    steers=2,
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
    skill=SKILL_KIBALL,
    name="kiball",
    damtype=7,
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
    skill: int = 0
    damtype: int = 0
    vnum: obj_vnum = _NO_BALL  # the ball
    cooldown: int = 0  # handle_cooldown() when made, if not 0
    charge_bonus: bool = False  # the user gains a tenth of their power level as charge
    gather: Callable[[GameWorld, char_data], None] | None = None  # before it forms
    fail_to_char: str = ""
    fail_to_room: str = ""
    formed: act_msgs = _NO_MSGS


def genki_gather(g: GameWorld, ch: char_data) -> None:
    for friend_char in room_people(g, char_get_in_room(ch)):
        if friend_char == ch:
            continue
        if char_aff_flagged(friend_char, aff_flag.group) and (
            char_get_master(g, friend_char) == ch
            or char_get_master(g, ch) == friend_char
            or char_get_master(g, friend_char) == char_get_master(g, ch)
        ):
            char_set_charge(ch, char_get_charge(ch) + cdiv(getCurKI(g, ch), 10))
            decCurKI(g, ch, cdiv(getCurKI(g, ch), 20), 0)


GENOCIDE = charged_ball(
    skill=SKILL_GENOCIDE,
    damtype=41,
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
    skill=SKILL_GENKIDAMA,
    damtype=40,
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


def form_charged_ball(g: GameWorld, ch: char_data, argument: str, b: charged_ball) -> None:
    perc = 0
    prob = 0
    attperc = 0.5
    minimum = 0.4
    vict = None
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)
    if not can_grav(g, ch) or not check_skill(g, ch, b.skill) or not limb_ok(g, ch, 0):
        return
    if (not arg) and not char_get_fighting(g, ch):
        send_to_char(g, ch, "Direct it at who?\r\n")
        return
    ok, attperc = tech_handle_charge(g, ch, arg2, minimum, attperc)
    if not ok:
        return
    if getMaxKI(g, ch) * attperc > char_get_charge(ch):
        attperc = charge_share(g, ch)
    if not check_points(g, ch, int(getMaxKI(g, ch) * minimum), 0):
        return
    if not arg or (vict := get_char_vis(g, ch, search_target(arg), find_flag.char_room)) is None:
        foe = char_get_fighting(g, ch)
        if foe is not None and foe.in_room == ch.in_room:
            vict = foe
        else:
            send_to_char(g, ch, "No one around here by that name.\r\n")
            return
    if not can_kill(g, ch, vict, None, 3):
        return
    if handle_defender(g, vict, ch):
        vict = nn(char_get_defender(g, vict))
    prob = init_skill(g, ch, b.skill)
    perc = rand_number(g, 1, 115)
    if prob < perc - 20:
        act(g, b.fail_to_char, True, ch, None, None, act_target(act_to.actor))
        act(g, b.fail_to_room, True, ch, None, None, act_target(act_to.room))
        hurt(g, 0, 0, ch, vict, None, 0, 1)
        pcost(g, ch, attperc, 0)
        if b.cooldown:
            handle_cooldown(g, ch, b.cooldown)
        improve_skill(g, ch, b.skill, 2)
        return
    if b.gather is not None:
        b.gather(g, ch)
    dista = int(15 - (char_get_aff_abils_intel(ch) * 0.1))
    if char_get_skill(ch, b.skill) >= 100:
        dista -= 3
    elif char_get_skill(ch, b.skill) >= 60:
        dista -= 2
    elif char_get_skill(ch, b.skill) >= 40:
        dista -= 1
    obj = nn(read_object(g, b.vnum))
    obj_to_room(g, obj, char_get_in_room(vict))
    if b.charge_bonus:
        char_set_charge(ch, char_get_charge(ch) + cdiv(getEffMaxPL(g, ch), 10))
    obj_set_target(obj, vict)
    obj_set_kicharge(obj, damtype(g, ch, b.damtype, prob, attperc))
    obj_set_kitype(obj, b.skill)
    obj_set_user(obj, ch)
    obj_set_distance(obj, dista)
    pcost(g, ch, attperc, 0)
    act(g, b.formed.to_char, b.formed.hide, ch, None, vict, act_target(act_to.actor))
    act(g, b.formed.to_vict, b.formed.hide, ch, None, vict, act_target(act_to.vict))
    act(g, b.formed.to_room, b.formed.hide, ch, None, vict, act_target(act_to.notvict))
    if b.cooldown:
        handle_cooldown(g, ch, b.cooldown)
    improve_skill(g, ch, b.skill, 2)


@ported("do_geno")
def do_geno(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    form_charged_ball(g, ch, argument, GENOCIDE)


@ported("do_genki")
def do_genki(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    form_charged_ball(g, ch, argument, GENKIDAMA)


@ported("do_spiritball")
def do_spiritball(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, SPIRITBALL)


@ported("do_deathball")
def do_deathball(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, DEATHBALL)


HELL_SPEAR = area_attack(
    skill=SKILL_HELLSPEAR,
    damtype=33,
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


@ported("do_hellspear")
def do_hellspear(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_area_attack(g, ch, argument, HELL_SPEAR)


@ported("do_crusher")
def do_crusher(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, CRUSHER)


@ported("do_blessedhammer")
def do_blessedhammer(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, BLESSED_HAMMER)


@ported("do_kiball")
def do_kiball(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, KIBALL)
