"""The sword techniques, as libs/dbat/src/commands/offense/slashes.cpp."""

# ruff: noqa: E501 - made from the C++ one for one


from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.command import acmd, ported
from dbat.commands.offense.ki_attack import ki_act, ki_attack, ki_outcome, ki_shot, perform_ki_attack
from dbat.consts import (
    BONUS_FIREPRONE,
    BONUS_FIREPROOF,
    BONUS_SOFT,
    DTYPE_HEAD,
    SKILL_DDSLASH,
    SKILL_KIENZAN,
    SKILL_PSLASH,
    SKILL_REGENERATE,
    SKILL_SOLARF,
    SKILL_TSLASH,
    SKILL_ZEN,
    WEAR_WIELD1,
    act_to,
    aff_flag,
    extra_flag,
    pref_flag,
)
from dbat.entities.accessors import (
    char_get_bonuses,
    char_get_equipment,
    char_get_limb_condition,
    char_set_death_type,
    char_set_limb_condition,
)
from dbat.entities.character_utils import (
    assign_affect,
    char_aff_flagged,
    char_aff_set,
    char_get_skill,
    char_has_tail,
    char_is_bio,
    char_is_majin,
    char_is_npc,
    char_lose_tail,
    char_prf_flagged,
    decCurKI,
    getCurKI,
    getEffMaxPL,
    getMaxKI,
    is_sparring,
    pcost,
)
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import obj_get_vnum
from dbat.net.messages import act, act_msgs, act_target
from dbat.structs import GameWorld, char_data, obj_vnum
from dbat.systems.combat import calc_critical, check_ruby, dam_eq_loc, damtype, hurt
from dbat.systems.fight import die, group_gain, remove_limb, solo_gain
from dbat.systems.techniques import tech_handle_burn
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, nn
from dbat.util.rng import rand_number

__all__ = ["do_ddslash", "do_kienzan", "do_pslash", "do_tslash", "do_zen"]


def slay(s: ki_shot) -> None:
    g = s.g
    ch = s.ch
    vict = nn(s.vict)
    die(g, vict, ch)
    if char_aff_flagged(ch, aff_flag.group):
        group_gain(g, ch, vict)
    else:
        solo_gain(g, ch, vict)
    if not char_is_npc(ch) and (ch is not vict) and char_prf_flagged(g, ch, pref_flag.autogold):
        acmd("do_get")(g, ch, "all.zenni corpse", 0, 0)
    if not char_is_npc(ch) and (ch is not vict) and char_prf_flagged(g, ch, pref_flag.autoloot):
        acmd("do_get")(g, ch, "all corpse", 0, 0)


@dataclass(slots=True, frozen=True, eq=False)
class cut_msgs:
    kills: act_msgs
    regenerates: act_msgs
    beheads: bool = False  # the head comes off: DTYPE_HEAD


def cleave(s: ki_shot, m: cut_msgs) -> bool:
    g = s.g
    vict = nn(s.vict)
    if s.dmg > cdiv(getEffMaxPL(g, vict), 5) and (not char_is_majin(vict) and not char_is_bio(vict)):
        ki_act(s, m.kills)
        if m.beheads:
            char_set_death_type(vict, DTYPE_HEAD)
            remove_limb(g, vict, 0)
        slay(s)
    elif s.dmg > cdiv(getEffMaxPL(g, vict), 5) and (char_is_majin(vict) or char_is_bio(vict)):
        if char_get_skill(vict, SKILL_REGENERATE) > rand_number(g, 1, 101) and (getCurKI(g, vict)) >= cdiv(
            getMaxKI(g, vict), 40
        ):
            ki_act(s, m.regenerates)
            decCurKI(g, vict, cdiv(getMaxKI(g, vict), 40), 0)
            hurt(g, 0, 0, s.ch, vict, None, s.dmg, 1)
        else:
            ki_act(s, m.kills)
            if m.beheads:
                char_set_death_type(vict, DTYPE_HEAD)
            slay(s)
    else:
        hurt(g, 0, 0, s.ch, vict, None, s.dmg, 1)
        return True
    return False


@dataclass(slots=True, frozen=True, eq=False)
class sever_msgs:
    """Sometimes a cut takes off a player's left or right arm (limbs 2 and 1) or leg (4 and 3)"""

    left: act_msgs
    right: act_msgs
    told_to_vict: bool = False  # quirk: the third message goes to the victim again rather than to the room


def sever(s: ki_shot, m: sever_msgs, left_limb: int, right_limb: int, odds: int = 70) -> None:
    g = s.g
    vict = nn(s.vict)

    def say(a: act_msgs) -> None:
        act(g, a.to_char, True, s.ch, None, vict, act_target(act_to.actor))
        act(g, a.to_vict, True, s.ch, None, vict, act_target(act_to.vict))
        act(g, a.to_room, True, s.ch, None, vict, act_target(act_to.vict if m.told_to_vict else act_to.notvict))

    if rand_number(g, 1, 100) >= odds and not char_is_npc(vict) and not char_aff_flagged(vict, aff_flag.sanctuary):
        if char_get_limb_condition(vict, left_limb - 1) > 0 and not is_sparring(s.ch) and rand_number(g, 1, 2) == 2:
            say(m.left)
            char_set_limb_condition(vict, left_limb - 1, 0)
            remove_limb(g, vict, left_limb)
        elif char_get_limb_condition(vict, right_limb - 1) > 0 and not is_sparring(s.ch):
            say(m.right)
            char_set_limb_condition(vict, right_limb - 1, 0)
            remove_limb(g, vict, right_limb)


def cut_tail(s: ki_shot, m: act_msgs) -> None:
    if char_has_tail(nn(s.vict)):
        ki_act(s, m)
        char_lose_tail(s.g, nn(s.vict))


def twin_slash_weapon(s: ki_shot) -> None:
    wobj = nn(char_get_equipment(s.ch, WEAR_WIELD1))
    wlvl = 0
    if obj_extra_flagged(wobj, extra_flag.weaplvl1):
        wlvl = 1
    elif obj_extra_flagged(wobj, extra_flag.weaplvl2):
        wlvl = 2
    elif obj_extra_flagged(wobj, extra_flag.weaplvl3):
        wlvl = 3
    elif obj_extra_flagged(wobj, extra_flag.weaplvl4):
        wlvl = 4
    elif obj_extra_flagged(wobj, extra_flag.weaplvl5):
        wlvl = 5
    if char_get_skill(s.ch, SKILL_TSLASH) >= 100:
        s.dmg = int(s.dmg + (s.dmg * 0.05) * wlvl)
    elif char_get_skill(s.ch, SKILL_TSLASH) >= 60:
        s.dmg = int(s.dmg + (s.dmg * 0.02) * wlvl)
    elif char_get_skill(s.ch, SKILL_TSLASH) >= 40:
        s.dmg = int(s.dmg + (s.dmg * 0.01) * wlvl)


TWIN_SLASH_TAIL = act_msgs("@rYou cut off $S tail!@n", "@rYour tail is cut off!@n", "@R$N@r's tail is cut off!@n", True)

TWIN_SLASH_HEAD = cut_msgs(
    act_msgs(
        "@R$N@r has $S head cut off by the attack!@n",
        "@rYou have your head cut off by the attack!@n",
        "@R$N@r has $S head cut off by the attack!@n",
        True,
    ),
    act_msgs(
        "@R$N@r has $S head cut off by the attack but regenerates a moment later!@n",
        "@rYou have your head cut off by the attack but regenerate a moment later!@n",
        "@R$N@r has $S head cut off by the attack but regenerates a moment later!@n",
        True,
    ),
    True,
)

TWIN_SLASH_ARMS = sever_msgs(
    act_msgs(
        "@RYour attack severs $N's left arm!@n",
        "@R$n's attack severs your left arm!@n",
        "@R$N's left arm is severered in the attack!@n",
        True,
    ),
    act_msgs(
        "@RYour attack severs $N's right arm!@n",
        "@R$n's attack severs your right arm!@n",
        "@R$N's right arm is severered in the attack!@n",
        True,
    ),
    True,
)

TWIN_SLASH_LEGS = sever_msgs(
    act_msgs(
        "@RYour attack severs $N's left leg!@n",
        "@R$n's attack severs your left leg!@n",
        "@R$N's left leg is severered in the attack!@n",
        True,
    ),
    act_msgs(
        "@RYour attack severs $N's right leg!@n",
        "@R$n's attack severs your right leg!@n",
        "@R$N's right leg is severered in the attack!@n",
        True,
    ),
    True,
)


def twin_slash_hit(s: ki_shot, where: int, sever_odds: int) -> bool:
    g = s.g
    _sw1 = where
    if _sw1 == 1:
        if char_get_bonuses(s.ch, BONUS_SOFT):
            s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 2)))
        hurt(g, 0, 0, s.ch, nn(s.vict), None, s.dmg, 1)
        dam_eq_loc(g, nn(s.vict), 4)
        cut_tail(s, TWIN_SLASH_TAIL)
        return True
    elif _sw1 == 2:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 0)))
        cleave(s, TWIN_SLASH_HEAD)
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 0)))
        dam_eq_loc(g, nn(s.vict), 3)
        return True
    elif _sw1 == 4:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 1)))
        sever(s, TWIN_SLASH_ARMS, 2, 1, sever_odds)
        hurt(g, 0, 0, s.ch, nn(s.vict), None, s.dmg, 1)
        dam_eq_loc(g, nn(s.vict), 1)
        return True
    elif _sw1 == 5:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 1)))
        sever(s, TWIN_SLASH_LEGS, 4, 3, sever_odds)
        hurt(g, 0, 0, s.ch, nn(s.vict), None, s.dmg, 1)
        dam_eq_loc(g, nn(s.vict), 2)
        return True
    return False


def twin_slash_strike(s: ki_shot, where: int) -> bool:
    return twin_slash_hit(s, where, 70)


def zen_strike(s: ki_shot, where: int) -> bool:
    return twin_slash_hit(s, where, 80)


def phoenix_slash_fire(s: ki_shot) -> None:
    if check_ruby(s.g, s.ch) == 1:
        s.dmg = int(s.dmg + s.dmg * 0.2)
    if char_get_bonuses(nn(s.vict), BONUS_FIREPROOF):
        s.dmg = int(s.dmg - s.dmg * 0.4)
    elif char_get_bonuses(nn(s.vict), BONUS_FIREPRONE):
        s.dmg = int(s.dmg + s.dmg * 0.4)
    char_aff_set(nn(s.vict), aff_flag.ashed, True)


def phoenix_slash_burn(s: ki_shot) -> None:
    tech_handle_burn(s.g, s.ch, nn(s.vict), 4)


def phoenix_slash_settle(s: ki_shot, how: ki_outcome) -> None:
    if how == ki_outcome.hit:
        char_aff_set(nn(s.vict), aff_flag.ashed, False)


def phoenix_slash_at_object(s: ki_shot) -> bool:
    if obj_get_vnum(s.g, s.obj) != obj_vnum(79):
        return False
    s.dmg = damtype(s.g, s.ch, s.attack.damtype, s.skill, s.attperc)
    s.dmg = cdiv(s.dmg, 10)
    s.dmg *= 3
    act(s.g, s.attack.obj_to_char, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.actor))
    act(s.g, s.attack.obj_to_room, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.room))
    hurt(s.g, 0, 0, s.ch, None, s.obj, s.dmg, 0)
    pcost(s.g, s.ch, s.attperc, 0)
    return True


def darkness_dragon_slash_bonus(s: ki_shot) -> None:
    if char_get_skill(s.ch, SKILL_DDSLASH) >= 100:
        s.dmg = int(s.dmg + s.dmg * 0.15)
    elif char_get_skill(s.ch, SKILL_DDSLASH) >= 60:
        s.dmg = int(s.dmg + s.dmg * 0.10)
    elif char_get_skill(s.ch, SKILL_DDSLASH) >= 40:
        s.dmg = int(s.dmg + s.dmg * 0.05)


def darkness_dragon_slash_blind(s: ki_shot) -> None:
    if rand_number(s.g, 1, 3) == 3 and not char_aff_flagged(nn(s.vict), aff_flag.blind):
        act(s.g, "@mYou are struck blind temporarily!@n", True, nn(s.vict), None, None, act_target(act_to.actor))
        act(s.g, "@c$n@m is struck blind by the attack!@n", True, nn(s.vict), None, None, act_target(act_to.room))
        duration = 1
        assign_affect(s.g, nn(s.vict), aff_flag.blind, SKILL_SOLARF, duration, 0, 0, 0, 0, 0, 0)


def kienzan_bonus(s: ki_shot) -> None:
    if char_get_skill(s.ch, SKILL_KIENZAN) >= 100:
        s.dmg = int(s.dmg + s.dmg * 0.25)
    elif char_get_skill(s.ch, SKILL_KIENZAN) >= 60:
        s.dmg = int(s.dmg + s.dmg * 0.15)
    elif char_get_skill(s.ch, SKILL_KIENZAN) >= 40:
        s.dmg = int(s.dmg + s.dmg * 0.05)


KIENZAN_BODY = cut_msgs(
    act_msgs(
        "@R$N@r is cut in half by the attack!@n",
        "@rYou are cut in half by the attack!@n",
        "@R$N@r is cut in half by the attack!@n",
        True,
    ),
    act_msgs(
        "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
        "@rYou are cut in half by the attack but regenerate a moment later!@n",
        "@R$N@r is cut in half by the attack but regenerates a moment later!@n",
        True,
    ),
    False,
)

KIENZAN_TAIL = act_msgs("@rYou cut off $S tail!@n", "@rYour tail is cut off!@n", "@R$N@r's tail is cut off!@n", True)

KIENZAN_HEAD = cut_msgs(
    act_msgs(
        "@R$N@r has $S head cut off by the attack!@n",
        "@rYou have your head cut off by the attack!@n",
        "@R$N@r has $S head cut off by the attack!@n",
        True,
    ),
    act_msgs(
        "@R$N@r has $S head cut off by the attack but regenerates a moment later!@n",
        "@rYou have your head cut off by the attack but regenerate a moment later!@n",
        "@R$N@r has $S head cut off by the attack but regenerates a moment later!@n",
        True,
    ),
    True,
)

KIENZAN_ARMS = sever_msgs(
    act_msgs(
        "@RYour attack severes $N's left arm!@n",
        "@R$n's attack severes your left arm!@n",
        "@R$N's left arm is severed in the attack!@n",
        True,
    ),
    act_msgs(
        "@RYour attack severes $N's right arm!@n",
        "@R$n's attack severes your right arm!@n",
        "@R$N's right arm is severed in the attack!@n",
        True,
    ),
    False,
)

KIENZAN_LEGS = sever_msgs(
    act_msgs(
        "@RYour attack severes $N's left leg!@n",
        "@R$n's attack severes your left leg!@n",
        "@R$N's left leg is severed in the attack!@n",
        True,
    ),
    act_msgs(
        "@RYour attack severes $N's right leg!@n",
        "@R$n's attack severes your right leg!@n",
        "@R$N's right leg is severed in the attack!@n",
        True,
    ),
    False,
)


def kienzan_strike(s: ki_shot, where: int) -> bool:
    g = s.g
    _sw2 = where
    if _sw2 == 1:
        if cleave(s, KIENZAN_BODY):
            cut_tail(s, KIENZAN_TAIL)
        dam_eq_loc(g, nn(s.vict), 4)
        return True
    elif _sw2 == 2:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 0)))
        cleave(s, KIENZAN_HEAD)
        dam_eq_loc(g, nn(s.vict), 3)
        return True
    elif _sw2 == 4:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 1)))
        sever(s, KIENZAN_ARMS, 2, 1)
        hurt(g, 0, 0, s.ch, nn(s.vict), None, s.dmg, 1)
        dam_eq_loc(g, nn(s.vict), 1)
        return True
    elif _sw2 == 5:
        s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 1)))
        sever(s, KIENZAN_LEGS, 4, 3)
        hurt(g, 0, 0, s.ch, nn(s.vict), None, s.dmg, 1)
        dam_eq_loc(g, nn(s.vict), 2)
        return True
    return False


TWIN_SLASH = ki_attack(
    skill=SKILL_TSLASH,
    name="Twin Slash",
    damtype=19,
    attperc=0.125,
    minimum=0.1,
    cooldown=6,
    not_while_singing=True,
    sword=True,
    sword_checked_early=True,
    perfection=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your twin slash!@n",
        "@WYou move quickly and block @C$n's@W twin slash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W twin slash!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your twin slash, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W twin slash, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W twin slash, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your twin slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a twin slash at you, but misses!@n ",
        "@c$n@W fires a twin slash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your twin slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a twin slash at you, but misses!@n",
        "@c$n@W fires a twin slash at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with @c$N@W's body as you fly past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR body as $e flies past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with @c$N@W's body as $e flies past, leaving a green after-image behind!@n",
            True,
        ),
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with @c$N@W's face as you fly past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR face as $e flies past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with @c$N@W's face as $e flies past, leaving a green after-image behind!@n",
            True,
        ),
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with @c$N@W's gut as you fly past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR gut as $e flies past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with @c$N@W's gut as $e flies past, leaving a green after-image behind!@n",
            True,
        ),
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with @c$N@W's arm as you fly past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR arm as $e flies past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with @c$N@W's arm as $e flies past, leaving a green after-image behind!@n",
            True,
        ),
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as you draw it up to attack. Two blindingly quick slashes connect with @c$N@W's leg as you fly past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with YOUR leg as $e flies past, leaving a green after-image behind!@n",
            "@C$n @Wchannels $s charged ki into the blade of $s sword. @rF@Rl@Ya@rm@Ri@Yn@rg @gg@Gre@wen@W energy burns around the blade as $e draws it up to attack. Two blindingly quick slashes connect with @c$N@W's leg as $e flies past, leaving a green after-image behind!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a twin slash at $p@W!@n",
    obj_to_room="@C$n@W fires a twin slash at $p@W!@n",
    bonus_damage=twin_slash_weapon,
    strike=twin_slash_strike,
)

PHOENIX_SLASH = ki_attack(
    skill=SKILL_PSLASH,
    name="Phoenix Slash",
    damtype=37,
    attperc=0.3,
    minimum=0.15,
    cooldown=8,
    kill_mode=3,
    not_while_singing=True,
    sword=True,
    limb_hurt=170,
    dodge_scatters=False,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your Phoenix Slash!@n",
        "@WYou move quickly and block @C$n's@W Phoenix Slash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Phoenix Slash!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Phoenix Slash, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Phoenix Slash, letting it letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Phoenix Slash, letting it fly harmlessly by!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Phoenix Slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Phoenix Slash at you, but misses!@n ",
        "@c$n@W fires a Phoenix Slash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Phoenix Slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Phoenix Slash at you, but misses!@n",
        "@c$n@W fires a Phoenix Slash at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the entire sword in the same instant that you pull the blade back and extend it behind your body. Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S body in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR body in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's body in flames a moment later!@n",
            True,
        ),
        act_msgs(
            "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the entire sword in the same instant that you pull the blade back and extend it behind your body. Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S head in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR head in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's head in flames a moment later!@n",
            True,
        ),
        act_msgs(
            "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the entire sword in the same instant that you pull the blade back and extend it behind your body. Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S gut in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR gut in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's gut in flames a moment later!@n",
            True,
        ),
        act_msgs(
            "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the entire sword in the same instant that you pull the blade back and extend it behind your body. Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S arm in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR arm in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's arm in flames a moment later!@n",
            True,
        ),
        act_msgs(
            "@WYou pour your charged ki into your sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surround the entire sword in the same instant that you pull the blade back and extend it behind your body. Suddenly you swing the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs $S leg in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward YOU, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards YOU! The Phoenix Slash engulfs YOUR leg in flames a moment later!@n",
            "@C$n@W pours $s charged ki into $s sword's blade. @YF@ri@Re@Yr@ry @Rf@Yl@ra@Rm@Ye@rs@W surrounds the entire sword in the same instant that $e pulls the blade back and extends it behind $s body. Suddenly $e swings the blade forward toward @c$N@W, unleashing a large wave of flames! The flames take the shape of a large phoenix soaring towards @c$N@W! The Phoenix Slash engulfs @c$N@W's leg in flames a moment later!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a Phoenix Slash at $p@W!@n",
    obj_to_room="@C$n@W fires a Phoenix Slash at $p@W!@n",
    bonus_damage=phoenix_slash_fire,
    after_hit=phoenix_slash_burn,
    after_paying=phoenix_slash_settle,
    on_object=phoenix_slash_at_object,
)

DARKNESS_DRAGON_SLASH = ki_attack(
    skill=SKILL_DDSLASH,
    name="Darkness Dragon Slash",
    damtype=30,
    attperc=0.2,
    minimum=0.10,
    cooldown=7,
    not_while_singing=True,
    sword=True,
    limb_hurt=180,
    dodge_scatters=False,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your Darkness Dragon Slash!@n",
        "@WYou move quickly and block @C$n's@W Darkness Dragon Slash!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Darkness Dragon Slash!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Darkness Dragon Slash, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Darkness Dragon Slash, letting it letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Darkness Dragon Slash, letting it fly harmlessly by!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Darkness Dragon Slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Darkness Dragon Slash at you, but misses!@n ",
        "@c$n@W fires a Darkness Dragon Slash at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Darkness Dragon Slash misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Darkness Dragon Slash at you, but misses!@n",
        "@c$n@W fires a Darkness Dragon Slash at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's body!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR body!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's head!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR head!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's gut!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR gut!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's arm!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR arm!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou channel your charged ki into the blade of your sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging your sword at @c$N@W you unleash a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's leg!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at YOU $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into YOUR leg!@n",
            "@C$n@W channels $s charged ki into the blade of $s sword. The energy takes the form of @md@Ma@Wr@wk@W @mf@Ml@Wa@wmes@W burning along the very blade's edge. Swinging $s sword at @c$N@W $e unleashes a serpentine dragon of @md@Ma@Wr@wk @mf@Ml@Wa@wmes@W! The fiery dragon slams into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a Darkness Dragon Slash at $p@W!@n",
    obj_to_room="@C$n@W fires a Darkness Dragon Slash at $p@W!@n",
    bonus_damage=darkness_dragon_slash_bonus,
    after_hit=darkness_dragon_slash_blind,
)

KIENZAN = ki_attack(
    skill=SKILL_KIENZAN,
    name="Kienzan",
    damtype=25,
    attperc=0.125,
    minimum=0.05,
    cooldown=7,
    blockable=False,
    dodge_kind=2,
    steers=2,
    dodge_explosion="@wThe kienzan expands, cutting through everything in its path!\r\n",
    dodge=act_msgs(
        "@C$N@W manages to dodge your kienzan, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W kienzan, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W kienzan, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your kienzan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kienzan at you, but misses!@n ",
        "@c$n@W fires a kienzan at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your kienzan misses, flying through the air harmlessly!@n",
        "@C$n@W fires a kienzan at you, but misses!@n",
        "@c$n@W fires a kienzan at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete you shout '@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's body!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR body!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete you shout '@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's neck!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR neck!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's neck!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete you shout '@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's gut!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR gut!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete you shout '@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's arm!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR arm!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand above your head and pool your charged ki above your flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete you shout '@yK@Yi@we@yn@Yz@wa@yn@W!' and throw it! You watch as it slices into @c$N@W's leg!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into YOUR leg!@n",
            "@C$n@W raises $s hand above $s head and pools $s charged ki above $s flattened palm. Slowly a golden spinning disk of energy grows from the ki. With the attack complete $e shouts '@yK@Yi@we@yn@Yz@wa@yn@W!' and throws it! @C$n@W watches as it slices into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a kienzan at $p@W!@n",
    obj_to_room="@C$n@W fires a kienzan at $p@W!@n",
    bonus_damage=kienzan_bonus,
    strike=kienzan_strike,
)

ZEN = ki_attack(
    skill=SKILL_ZEN,
    name="Zen Blade Strike",
    damtype=54,
    attperc=0.2,
    minimum=0.1,
    cooldown=6,
    not_while_singing=True,
    sword=True,
    sword_checked_early=True,
    perfection=True,
    avoid_die=130,
    dodge_damtype=19,
    obj_damtype=19,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your Zen Blade Strike!@n",
        "@WYou move quickly and block @C$n's@W Zen Blade Strike!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Zen Blade Strike!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Zen Blade Strike, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Zen Blade Strike, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Zen Blade Strike, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Zen Blade Strike misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Zen Blade Strike at you, but misses!@n ",
        "@c$n@W fires a Zen Blade Strike at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Zen Blade Strike misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Zen Blade Strike at you, but misses!@n",
        "@c$n@W fires a Zen Blade Strike at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as you open your eyes and instantly move past @g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts across $S body!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across YOUR body!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C body!@n",
            True,
        ),
        act_msgs(
            "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as you open your eyes and instantly move past @g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts across $S head!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across YOUR head!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C head!@n",
            True,
        ),
        act_msgs(
            "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as you open your eyes and instantly move past @g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts across $S body!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across YOUR body!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C body!@n",
            True,
        ),
        act_msgs(
            "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as you open your eyes and instantly move past @g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts across $S arm!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across YOUR arm!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C arm!@n",
            True,
        ),
        act_msgs(
            "@CRaising your blade above your head, and closing your eyes, you focus ki into its edge. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as you open your eyes and instantly move past @g$N's@C body while slashing with the pure energy of your resolve! A large explosion of energy erupts across $S leg!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past YOUR body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across YOUR leg!@n",
            "@G$n @Craises $s blade above $s head, and closes $s eyes. The edge of the blade begins to glow a soft blue as the blade begins to throb with excess energy. Peels of lighting begin to arc from the blade in all directions as $e opens $s eyes and instantly moves past @g$N's@C body while slashing with the pure energy of $s resolve! A large explosion of energy erupts across @g$N's@C leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a Zen Blade Strike at $p@W!@n",
    obj_to_room="@C$n@W fires a Zen Blade Strike at $p@W!@n",
    strike=zen_strike,
)


@ported("do_tslash")
def do_tslash(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, TWIN_SLASH)


@ported("do_pslash")
def do_pslash(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, PHOENIX_SLASH)


@ported("do_ddslash")
def do_ddslash(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, DARKNESS_DRAGON_SLASH)


@ported("do_kienzan")
def do_kienzan(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, KIENZAN)


@ported("do_zen")
def do_zen(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, ZEN)
