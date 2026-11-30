"""The ki blasts, as libs/dbat/src/commands/offense/kiblasts.cpp."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.command import ported
from dbat.commands.offense.area import (
    EXPLOSION_ESCAPE,
    EXPLOSION_HIT,
    EXPLOSION_VANISH,
    area_attack,
    area_fair_game_no_group,
    area_fair_game_ungrouped,
    area_knockdown,
    area_shot,
    perform_area_attack,
)
from dbat.commands.offense.ki_attack import (
    ki_absorb,
    ki_attack,
    ki_outcome,
    ki_refund,
    ki_shot,
    ki_spot,
    perform_ki_attack,
)
from dbat.consts import (
    SKILL_BAKUHATSUHA,
    SKILL_BALEFIRE,
    SKILL_BIGBANG,
    SKILL_ERASER,
    SKILL_HELLFLASH,
    SKILL_KIBLAST,
    SKILL_SHOGEKIHA,
    SKILL_STYLE,
    AffFlag,
    act_to,
)
from dbat.entities.accessors import (
    char_get_barrier,
    char_get_charge,
    char_set_barrier,
    char_set_charge,
    obj_get_kicharge,
    obj_get_user,
    obj_set_kicharge,
)
from dbat.entities.character_utils import (
    char_get_skill,
    char_get_skills_base,
    decCurKI,
    getCurPL,
    getEffMaxPL,
    getMaxKI,
    setStatusKnockedOut,
)
from dbat.entities.extract import extract_obj
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.structs import GameWorld, char_data
from dbat.systems.combat import hurt
from dbat.util.asserts import nn
from dbat.util.rng import rand_number

__all__ = ["do_baku", "do_balefire", "do_bigbang", "do_eraser", "do_hellflash", "do_kiblast", "do_shogekiha"]


HEAD_TWICE = (ki_spot.body, ki_spot.head, ki_spot.head, ki_spot.arm, ki_spot.leg, ki_spot.body)
BIG_BANG_SPOTS = (ki_spot.body, ki_spot.head, ki_spot.head, ki_spot.body, ki_spot.arm, ki_spot.leg)


def eraser_drain(s: ki_shot, how: ki_outcome) -> None:
    if char_get_skill(s.ch, SKILL_ERASER) >= 100:
        decCurKI(s.g, s.ch, int((getMaxKI(s.g, s.ch) * s.attperc) * 0.15), 0)
    elif char_get_skill(s.ch, SKILL_ERASER) >= 60:
        decCurKI(s.g, s.ch, int((getMaxKI(s.g, s.ch) * s.attperc) * 0.1), 0)
    elif char_get_skill(s.ch, SKILL_ERASER) >= 40:
        decCurKI(s.g, s.ch, int((getMaxKI(s.g, s.ch) * s.attperc) * 0.05), 0)


def big_bang_locate(s: ki_shot) -> int:
    return rand_number(s.g, 1, 6)


def balefire_cooldown(s: ki_shot) -> int:
    cool = 8
    if s.ch.sensei is Sensei.PICCOLO:
        if char_get_skills_base(s.ch, SKILL_STYLE) >= 100:
            cool -= 3
        elif char_get_skills_base(s.ch, SKILL_STYLE) >= 75:
            cool -= 2
        elif char_get_skills_base(s.ch, SKILL_STYLE) >= 40:
            cool -= 1
    if cool < 1:
        cool = 1
    return cool


def balefire_steady(s: ki_shot, prob: int) -> int:
    prob += rand_number(s.g, 10, 20)
    return prob


def hell_flash_barrier(s: ki_shot) -> None:
    if char_get_barrier(nn(s.vict)) > 0:
        char_set_barrier(nn(s.vict), char_get_barrier(nn(s.vict)) - (s.dmg))
        if char_get_barrier(nn(s.vict)) <= 0:
            char_set_barrier(nn(s.vict), 1)


def shogekiha_mastery(s: ki_shot, prob: int) -> int:
    master_roll = rand_number(s.g, 1, 100)
    master_chance = 0
    if s.skill >= 100:
        master_chance = 20
    elif s.skill >= 75:
        master_chance = 10
    elif s.skill >= 50:
        master_chance = 5
    s.mastery = master_chance >= master_roll
    return prob


def shogekiha_refund(s: ki_shot) -> None:
    if s.ch.sensei is Sensei.KABITO:
        ki_refund(s, 0.15)


def shogekiha_dissipate(s: ki_shot) -> None:
    if s.mastery:
        act(
            s.g,
            "@CYour skillful shogekiha disipated some of @c$N's@C charged ki!@n",
            True,
            s.ch,
            None,
            nn(s.vict),
            act_target(act_to.actor),
        )
        act(
            s.g,
            "@C$n@C's skillful shogekiha disipated some of YOUR charged ki!@n",
            True,
            s.ch,
            None,
            nn(s.vict),
            act_target(act_to.vict),
        )
        act(
            s.g,
            "@C$n@C's skillful shogekiha disipated some of @c$N's@C charged ki!",
            True,
            s.ch,
            None,
            nn(s.vict),
            act_target(act_to.notvict),
        )
        char_set_charge(nn(s.vict), int(char_get_charge(nn(s.vict)) - char_get_charge(nn(s.vict)) * 0.25))


def shogekiha_at_object(s: ki_shot) -> bool:
    g = s.g
    ch = s.ch
    obj = nn(s.obj)
    if obj_get_kicharge(obj) > 0 and char_get_charge(ch) > obj_get_kicharge(obj):
        act(
            g,
            "@WYou leap at $p@W with your arms spread out to your sides. As you are about to make contact with $p@W you scream and shatter the attack with your ki!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W leaps out at $p@W with $s arms spead out to $s sides. As $e is about to make contact with $p@W $e screams and shatters the attack with $s ki!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        obj_set_kicharge(obj, obj_get_kicharge(obj) - (char_get_charge(ch)))
        extract_obj(g, obj)
        return True
    if obj_get_kicharge(obj) > 0 and char_get_charge(ch) < obj_get_kicharge(obj):
        act(
            g,
            "@WYou leap at $p@W with your arms spread out to your sides. As you are about to make contact with $p@W you scream and weaken the attack with your ki before taking the rest of the attack in the chest!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W leaps out at $p@W with $s arms spead out to $s sides. As $e is about to make contact with $p@W $e screams and weakens the attack with $s ki before taking the rest of the attack in the chest!@n",
            True,
            ch,
            obj,
            None,
            act_target(act_to.room),
        )
        obj_set_kicharge(obj, obj_get_kicharge(obj) - (char_get_charge(ch)))
        char_set_charge(ch, 0)
        s.dmg = obj_get_kicharge(obj)
        hurt(g, 0, 0, nn(obj_get_user(g, obj)), ch, None, s.dmg, 0)
        extract_obj(g, obj)
        return True
    return False


def kiblast_mastery(s: ki_shot, prob: int) -> int:
    mastery = rand_number(s.g, 1, 100)
    chance = 0
    if s.skill >= 100:
        chance = 30
    elif s.skill >= 75:
        chance = 20
    elif s.skill >= 50:
        chance = 15
    s.mastery = mastery <= chance
    return prob


def kiblast_android(s: ki_shot) -> None:
    if s.ch.race is Race.ANDROID:
        if char_get_skill(s.ch, SKILL_KIBLAST) >= 100:
            s.dmg = int(s.dmg + s.dmg * 0.15)
        elif char_get_skill(s.ch, SKILL_KIBLAST) >= 60:
            s.dmg = int(s.dmg + s.dmg * 0.10)
        elif char_get_skill(s.ch, SKILL_KIBLAST) >= 40:
            s.dmg = int(s.dmg + s.dmg * 0.05)


def kiblast_knockout(s: ki_shot) -> None:
    g = s.g
    vict = nn(s.vict)
    if (
        s.mastery
        and s.pl_before > getCurPL(g, vict)
        and (s.pl_before - getCurPL(g, vict) > (getEffMaxPL(g, vict)) * 0.025)
    ):
        if not has_flag(vict, AffFlag.KNOCKED) and not has_flag(vict, AffFlag.SANCTUARY):
            act(g, "@C$N@W is knocked out!@n", True, s.ch, None, vict, act_target(act_to.actor))
            act(g, "@WYou are knocked out!@n", True, s.ch, None, vict, act_target(act_to.vict))
            act(g, "@C$N@W is knocked out!@n", True, s.ch, None, vict, act_target(act_to.notvict))
            setStatusKnockedOut(vict)


ERASER = ki_attack(
    skill=SKILL_ERASER,
    name="Eraser Cannon",
    damtype=18,
    attperc=0.125,
    minimum=0.1,
    cooldown=6,
    not_while_singing=True,
    needs_arms=False,
    absorb=ki_absorb.costs_one,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your eraser cannon!@n",
        "@WYou move quickly and block @C$n's@W eraser cannon!@n",
        "@C$N@W moves quickly and blocks @c$n's@W eraser cannon!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your eraser cannon, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W eraser cannon, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W eraser cannon, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your eraser cannon misses, flying through the air harmlessly!@n",
        "@C$n@W fires a eraser cannon at you, but misses!@n ",
        "@c$n@W fires a eraser cannon at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your eraser cannon misses, flying through the air harmlessly!@n",
        "@C$n@W fires a eraser cannon at you, but misses!@n",
        "@c$n@W fires a eraser cannon at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's body!@n",
            "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into your body!@n",
            "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's face!@n",
            "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into your face!@n",
            "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's face!@n",
            "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into your face!@n",
            "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's arm!@n",
            "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into your arm!@n",
            "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou face @c$N@W quickly and open your mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in your throat, growing brighter as it rises up and out your mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's leg!@n",
            "@C$n @Wfaces you quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into your leg!@n",
            "@C$n @Wfaces @c$N@W quickly and opens $s mouth wide. A @Yg@yo@Yl@yd@Ye@yn@W glow forms from deep in $s throat, growing brighter as it rises up and out $s mouth. Suddenly a powerful Eraser Cannon erupts and slams into @c$N@W's leg!@n",
            True,
        ),
    ),
    spots=HEAD_TWICE,
    obj_to_char="@WYou fire a eraser cannon at $p@W!@n",
    obj_to_room="@C$n@W fires a eraser cannon at $p@W!@n",
    after_paying=eraser_drain,
)

BIG_BANG = ki_attack(
    skill=SKILL_BIGBANG,
    name="Big Bang",
    damtype=36,
    attperc=0.3,
    minimum=0.15,
    cooldown=8,
    kill_mode=3,
    dodge_dmg_cap=80,
    dodge_dmg=20,
    limb_hurt=170,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your Big Bang!@n",
        "@WYou move quickly and block @C$n's@W Big Bang!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Big Bang!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Big Bang, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Big Bang, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Big Bang, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Big Bang misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Big Bang at you, but misses!@n ",
        "@c$n@W fires a Big Bang at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Big Bang misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Big Bang at you, but misses!@n",
        "@c$n@W fires a Big Bang at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's body, and explodes leaving behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into YOUR body, and explodes leading behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's body, and explodes leading behind a mushroom cloud shortly after!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's head, and explodes leaving behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into YOUR head, and explodes leading behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's head, and explodes leading behind a mushroom cloud shortly after!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's head, and explodes leaving behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into YOUR head, and explodes leading behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's head, and explodes leading behind a mushroom cloud shortly after!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's gut, and explodes leaving behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into YOUR gut, and explodes leading behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's gut, and explodes leading behind a mushroom cloud shortly after!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's arm, and explodes leaving behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into YOUR arm, and explodes leading behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's arm, and explodes leading behind a mushroom cloud shortly after!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at @c$N@W palm flat up at a ninety degree angle. Your charged ki pools there rapidly before a massive ball of energy explodes from your palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's leg, and explodes leaving behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at YOU palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into YOUR leg, and explodes leading behind a mushroom cloud shortly after!@n",
            "@C$n@W aims $s hand at @c$N@W palm flat up at a ninety degree angle. @C$n@W's charged ki pools there rapidly before a massive ball of energy explodes from $s palm! The @yB@Yi@wg @yB@Ya@wn@yg @Wattack crosses the distance rapidly, slams into @c$N@W's leg, and explodes leading behind a mushroom cloud shortly after!@n",
            True,
        ),
    ),
    spots=BIG_BANG_SPOTS,
    obj_to_char="@WYou fire a Big Bang at $p@W!@n",
    obj_to_room="@C$n@W fires a Big Bang at $p@W!@n",
    locate=big_bang_locate,
)

BALEFIRE = ki_attack(
    skill=SKILL_BALEFIRE,
    name="Balefire",
    damtype=35,
    attperc=0.3,
    minimum=0.15,
    kill_mode=3,
    dodge_dmg_cap=80,
    dodge_dmg=20,
    limb_hurt=170,
    dodge_explosion="@wBright explosions erupts from the impact!\r\n",
    block=act_msgs(
        "@C$N@W moves quickly and blocks every kiball of your scatter shot!@n",
        "@WYou move quickly and block every kiball of @C$n's@W scatter shot!@n",
        "@C$N@W moves quickly and blocks every kiball of @c$n's@W scatter shot!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your balefire, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W balefire, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W balefire, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but all the kiballs of your scatter shot miss, flying through the air harmlessly!@n",
        "@C$n@W fires scatter shot kiballs at you, but they miss!@n ",
        "@c$n@W fires scatter shot kiballs at @C$N@W, but somehow they miss!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but all of your balefire misses, flying through the air harmlessly!@n",
        "@C$n@W fires balefire at you, but they miss!@n ",
        "@c$n@W fires balefire at @C$N@W, but somehow they miss!@n ",
    ),
    hits=(
        act_msgs(
            "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just the right amounts of each! Your innate talent finishes the final weave and a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the distance quickly and slams into @C$N@W's body!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into YOUR body!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into @C$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just the right amounts of each! Your innate talent finishes the final weave and a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the distance quickly and slams into @C$N@W's head!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into YOUR head!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into @C$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just the right amounts of each! Your innate talent finishes the final weave and a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the distance quickly and slams into @C$N@W's gut!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into YOUR gut!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into @C$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just the right amounts of each! Your innate talent finishes the final weave and a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the distance quickly and slams into @C$N@W's arm!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into YOUR arm!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into @C$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou open yourself to the source and begin tracing weaves, the most complex combination, with just the right amounts of each! Your innate talent finishes the final weave and a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from your hands! Your @WB@Ra@Yl@Wef@Yi@Rr@We@W crosses the distance quickly and slams into @C$N@W's leg!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into YOUR leg!@n",
            "@C$n@W begins to glow with a soft, white aura! Their hands begin manipulating something unseen when suddenly a giant bar of @WB@Ra@Yl@Wef@Yi@Rr@We@W lances out from $s hands, crossing the distance and slamming into @C$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire balefire at $p@W!@n",
    obj_to_room="@C$n@W fires balefire at $p@W!@n",
    cooldown_for=balefire_cooldown,
    steady=balefire_steady,
)

HELL_FLASH = ki_attack(
    skill=SKILL_HELLFLASH,
    name="Hell Flash",
    damtype=32,
    attperc=0.2,
    minimum=0.10,
    cooldown=7,
    perfection=True,
    limb_hurt=170,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your Hell Flash!@n",
        "@WYou move quickly and block @C$n's@W Hell Flash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Hell Flash!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Hell Flash, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Hell Flash, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Hell Flash, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Hell Flash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Hell Flash at you, but misses!@n ",
        "@c$n@W fires a Hell Flash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Hell Flash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Hell Flash at you, but misses!@n",
        "@c$n@W fires a Hell Flash at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and slam into @c$N@W's body!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into YOUR body!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and slam into @c$N@W's head!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into YOUR head!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into @c$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and slam into @c$N@W's gut!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into YOUR gut!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and slam into @c$N@W's arm!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into YOUR arm!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou stick one of your hands in each of your armpits and by twisting you remove them. Then you aim your exposed wrist cannons at @c$N@W as your charged energy begins to be channeled into the cannons. Shouting '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' two large blasts of energy explode from the cannons and slam into @c$N@W's leg!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at YOU as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into YOUR leg!@n",
            "@C$n@W sticks one of $s hands in each of $s armpits and by twisting $e removes them. Then $e aims $s exposed wrist cannons at @c$N@W as $s charged energy begins to be channeled into the cannons. @C$n@W shouts '@YH@re@Rl@Yl @rF@Rl@Ya@rs@Rh@W' as two large blasts of energy explode from the cannons and slam into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a Hell Flash at $p@W!@n",
    obj_to_room="@C$n@W fires a Hell Flash at $p@W!@n",
    bonus_damage=hell_flash_barrier,
)

SHOGEKIHA = ki_attack(
    skill=SKILL_SHOGEKIHA,
    name="Shogekiha",
    damtype=10,
    attperc=0.125,
    minimum=0.05,
    cooldown=5,
    limb_hurt=0,
    soft_crit=False,
    leg_flag=0,
    dodge_scatters=False,
    block=act_msgs(
        "@C$N@W moves quickly and blocks shogekiha!@n",
        "@WYou move quickly and block @C$n's@W shogekiha!@n",
        "@C$N@W moves quickly and blocks @c$n's@W shogekiha!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your shogekiha, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W shogekiha, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W shogekiha, letting it slam into the surroundings!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your shogekiha misses, flying through the air harmlessly!@n",
        "@C$n@W aims $s hand and releases a shogekiha at you, but misses!@n ",
        "@c$n@W aims $s hand and releases a shogekiha at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your shogekiha misses, flying through the air harmlessly!@n",
        "@C$n@W aims $s hand and releases a shogekiha at you, but misses!@n",
        "@c$n@W aims $s hand and releases a shogekiha at @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly you unleash a large shogekiha that slams into $S chest!@n",
            "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into your chest!@n",
            "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into $N@W's chest!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly you unleash a large shogekiha that slams into $S face!@n",
            "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into your face!@n",
            "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into $N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly you unleash a large shogekiha that slams into $S gut!@n",
            "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into your gut!@n",
            "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into $N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly you unleash a large shogekiha that slams into $S arm!@n",
            "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into your arm!@n",
            "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into $N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly you unleash a large shogekiha that slams into $S leg!@n",
            "@W$n@W aims $s hand at you, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into your leg!@n",
            "@W$n@W aims $s hand at $N@W, and nearby loose objects begin to be pushed out by an invisible force. Suddenly $e unleashes a large shogekiha that slams into $N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a shogekiha at $p@W!@n",
    obj_to_room="@C$n@W fires a shogekiha at $p@W!@n",
    obj_hide=True,
    steady=shogekiha_mastery,
    bonus_damage=shogekiha_refund,
    after_hit=shogekiha_dissipate,
    on_object=shogekiha_at_object,
)

KIBLAST = ki_attack(
    skill=SKILL_KIBLAST,
    name="kiblast",
    damtype=9,
    attperc=0.075,
    minimum=0.01,
    cooldown=5,
    absorb=ki_absorb.costs_one,
    block_improves=True,
    limb_hurt=195,
    obj_damtype=10,
    needs_free_hand=True,
    dodge_explosion="",
    parry=act_msgs(
        "@C$N@W deflects your kiblast, sending it flying away!@n",
        "@WYou deflect @C$n's@W kiblast sending it flying away!@n",
        "@C$N@W deflects @c$n's@W kiblast sending it flying away!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks kiblast!@n",
        "@WYou move quickly and block @C$n's@W kiblast!@n",
        "@C$N@W moves quickly and blocks @c$n's@W kiblast!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your kiblast, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kiblast, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kiblast, letting it slam into the surroundings!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your kiblast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow kiblast at you, but misses!@n ",
        "@c$n@W fires a bright yellow kiblast at @C$N@W, but somehow misses!@n ",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your kiblast misses, flying through the air harmlessly!@n",
        "@C$n@W fires a bright yellow kiblast at you, but misses!@n",
        "@c$n@W fires a bright yellow kiblast at @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large kiblast that slams into $S chest!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into your chest!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into $N@W's chest!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large kiblast that slams into $S face!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into your face!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into $N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large kiblast that slams into $S gut!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into your gut!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into $N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large kiblast that slams into $S arm!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into your arm!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into $N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly you unleash a large kiblast that slams into $S leg!@n",
            "@W$n@W aims $s hand at you, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into your leg!@n",
            "@W$n@W aims $s hand at $N@W, and bright @Yyellow@W energy begins to pool there. Suddenly $e unleashes a large kiblast that slams into $N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a kiblast at $p@W!@n",
    obj_to_room="@C$n@W fires a kiblast at $p@W!@n",
    obj_hide=True,
    steady=kiblast_mastery,
    bonus_damage=kiblast_android,
    after_hit=kiblast_knockout,
)


@ported("do_eraser")
def do_eraser(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, ERASER)


@ported("do_bigbang")
def do_bigbang(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, BIG_BANG)


@ported("do_balefire")
def do_balefire(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, BALEFIRE)


@ported("do_hellflash")
def do_hellflash(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, HELL_FLASH)


def bakuhatsuha_damage(s: area_shot) -> None:
    if char_get_skill(s.ch, SKILL_BAKUHATSUHA) >= 100:
        s.dmg = int(s.dmg + getEffMaxPL(s.g, s.ch) * 0.08)
    elif char_get_skill(s.ch, SKILL_BAKUHATSUHA) >= 60:
        s.dmg = int(s.dmg + getEffMaxPL(s.g, s.ch) * 0.04)
    elif char_get_skill(s.ch, SKILL_BAKUHATSUHA) >= 40:
        s.dmg = int(s.dmg + getEffMaxPL(s.g, s.ch) * 0.02)
    if s.count == 2:
        s.dmg = s.dmg // 100 * 75
    elif s.count == 3:
        s.dmg = s.dmg // 100 * 50
    elif s.count > 3:
        s.dmg = s.dmg // 100 * 25


BAKUHATSUHA = area_attack(
    skill=SKILL_BAKUHATSUHA,
    damtype=24,
    attperc=0.15,
    minimum=0.05,
    worth=area_fair_game_ungrouped,
    caught=area_fair_game_no_group,
    cooldown_first=6,
    dodge_low=-15,
    vanish_hurts=True,
    knockdown=area_knockdown.always,
    fail=act_msgs(
        "@WYou raise your hand with index and middle fingers extended upwards. You try releasing your charged ki in a @yB@Ya@Wk@wuh@ya@Yt@Ws@wuh@ya@W but mess up and waste the ki!@n",
        "",
        "@C$n@W raises $s hand with index and middle fingers extended upwards. @C$n@W tries releasing $s charged ki in a @yB@Ya@Wk@wuh@ya@Yt@Ws@wuh@ya@W but messes up and wastes the ki!@n",
    ),
    launch=act_msgs(
        "@WYou raise your hand with index and middle fingers extended upwards. A sudden burst rushes up from the ground as your charged ki explodes in the form of a @yB@Ya@Wk@wuh@ya@Yt@Ws@wuh@ya@W!@n",
        "",
        "@C$n@W raises $s hand with index and middle fingers extended upwards. A sudden burst rushes up from the ground as $s charged ki explodes in the form of a @yB@Ya@Wk@wuh@ya@Yt@Ws@wuh@ya@W!@n",
    ),
    vanish=EXPLOSION_VANISH,
    escape=EXPLOSION_ESCAPE,
    hit=EXPLOSION_HIT,
    damage=bakuhatsuha_damage,
)


@ported("do_baku")
def do_baku(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_area_attack(g, ch, argument, BAKUHATSUHA)


@ported("do_shogekiha")
def do_shogekiha(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, SHOGEKIHA)


@ported("do_kiblast")
def do_kiblast(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, KIBLAST)
