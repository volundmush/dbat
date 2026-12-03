"""The sword techniques, as libs/dbat/src/commands/offense/slashes.cpp."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.combat.accuracy import critical
from dbat.combat.damage import attack_damage
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Flight, HitSpot, Outcome
from dbat.commands.base import Name
from dbat.commands.offense.ki_attack import KiAttack, ki_act, ki_attack, ki_shot
from dbat.consts import (
    AffFlag,
    BonusTrait,
    DeathType,
    ExtraFlag,
    Limb,
    Position,
    PrefFlag,
    WearSlot,
    act_to,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import obj_get_vnum
from dbat.net.messages import act, act_msgs, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import obj_vnum
from dbat.systems.combat import check_ruby, dam_eq_loc
from dbat.systems.fight import die, group_gain, remove_limb, solo_gain
from dbat.systems.techniques import tech_handle_burn
from dbat.util.asserts import nn
from dbat.util.rng import rand_number
lazy from dbat.commands.objects import CmdGet

__all__ = ["CmdDarkness", "CmdKienzan", "CmdPhoenix", "CmdTwinslash", "CmdZen"]


def slay(s: ki_shot) -> None:
    g = s.g
    ch = s.ch
    vict = nn(s.vict)
    die(g, vict, ch)
    if has_flag(ch, AffFlag.GROUP):
        group_gain(g, ch, vict)
    else:
        solo_gain(g, ch, vict)
    if not ch.is_npc() and (ch is not vict) and has_flag(ch, PrefFlag.AUTOGOLD):
        CmdGet.run(ch, "all.zenni corpse")
    if not ch.is_npc() and (ch is not vict) and has_flag(ch, PrefFlag.AUTOLOOT):
        CmdGet.run(ch, "all corpse")


@dataclass(slots=True, frozen=True, eq=False)
class cut_msgs:
    kills: act_msgs
    regenerates: act_msgs
    beheads: bool = False  # the head comes off: DTYPE_HEAD


def cleave(s: ki_shot, m: cut_msgs) -> bool:
    g = s.g
    vict = nn(s.vict)
    if s.dmg > vict.effective_maximum_power_level() // 5 and (
        vict.race is not Race.MAJIN and vict.race is not Race.BIO
    ):
        ki_act(s, m.kills)
        if m.beheads:
            vict.death_type = DeathType.HEAD
            remove_limb(g, vict, 0)
        slay(s)
    elif s.dmg > vict.effective_maximum_power_level() // 5 and (vict.race is Race.MAJIN or vict.race is Race.BIO):
        if vict.skill(Skill.REGENERATE) > rand_number(g, 1, 101) and (vict.current_ki()) >= vict.maximum_ki() // 40:
            ki_act(s, m.regenerates)
            vict.lose_ki(vict.maximum_ki() // 40, 0)
            Hit(s.ch, vict, s.dmg, DamageSort.KI).deal()
        else:
            ki_act(s, m.kills)
            if m.beheads:
                vict.death_type = DeathType.HEAD
            slay(s)
    else:
        Hit(s.ch, vict, s.dmg, DamageSort.KI).deal()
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

    if rand_number(g, 1, 100) >= odds and not vict.is_npc() and not has_flag(vict, AffFlag.SANCTUARY):
        if vict.limb(nn(Limb.by_id(left_limb - 1))) > 0 and not s.ch.is_sparring() and rand_number(g, 1, 2) == 2:
            say(m.left)
            vict.set_limb(nn(Limb.by_id(left_limb - 1)), 0)
            remove_limb(g, vict, left_limb)
        elif vict.limb(nn(Limb.by_id(right_limb - 1))) > 0 and not s.ch.is_sparring():
            say(m.right)
            vict.set_limb(nn(Limb.by_id(right_limb - 1)), 0)
            remove_limb(g, vict, right_limb)


def cut_tail(s: ki_shot, m: act_msgs) -> None:
    if nn(s.vict).has_tail():
        ki_act(s, m)
        nn(s.vict).lose_tail()


def twin_slash_weapon(s: ki_shot) -> None:
    wobj = nn(s.ch.equipment[WearSlot.WIELD])
    wlvl = 0
    if has_flag(wobj, ExtraFlag.WEAPLVL1):
        wlvl = 1
    elif has_flag(wobj, ExtraFlag.WEAPLVL2):
        wlvl = 2
    elif has_flag(wobj, ExtraFlag.WEAPLVL3):
        wlvl = 3
    elif has_flag(wobj, ExtraFlag.WEAPLVL4):
        wlvl = 4
    elif has_flag(wobj, ExtraFlag.WEAPLVL5):
        wlvl = 5
    if s.ch.skill(Skill.TWIN_SLASH) >= 100:
        s.dmg = int(s.dmg + (s.dmg * 0.05) * wlvl)
    elif s.ch.skill(Skill.TWIN_SLASH) >= 60:
        s.dmg = int(s.dmg + (s.dmg * 0.02) * wlvl)
    elif s.ch.skill(Skill.TWIN_SLASH) >= 40:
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
        if s.ch.has_bonus(BonusTrait.SOFT):
            s.dmg = int(s.dmg * critical(s.ch, HitSpot.BODY))
        Hit(s.ch, nn(s.vict), s.dmg, DamageSort.KI).deal()
        dam_eq_loc(g, nn(s.vict), HitSpot.BODY)
        cut_tail(s, TWIN_SLASH_TAIL)
        return True
    elif _sw1 == 2:
        s.dmg = int(s.dmg * critical(s.ch, HitSpot.HEAD))
        cleave(s, TWIN_SLASH_HEAD)
        s.dmg = int(s.dmg * critical(s.ch, HitSpot.HEAD))
        dam_eq_loc(g, nn(s.vict), HitSpot.HEAD)
        return True
    elif _sw1 == 4:
        s.dmg = int(s.dmg * critical(s.ch, HitSpot.ARM))
        sever(s, TWIN_SLASH_ARMS, 2, 1, sever_odds)
        Hit(s.ch, nn(s.vict), s.dmg, DamageSort.KI).deal()
        dam_eq_loc(g, nn(s.vict), HitSpot.ARM)
        return True
    elif _sw1 == 5:
        s.dmg = int(s.dmg * critical(s.ch, HitSpot.ARM))
        sever(s, TWIN_SLASH_LEGS, 4, 3, sever_odds)
        Hit(s.ch, nn(s.vict), s.dmg, DamageSort.KI).deal()
        dam_eq_loc(g, nn(s.vict), HitSpot.LEG)
        return True
    return False


def twin_slash_strike(s: ki_shot, where: int) -> bool:
    return twin_slash_hit(s, where, 70)


def zen_strike(s: ki_shot, where: int) -> bool:
    return twin_slash_hit(s, where, 80)


def phoenix_slash_fire(s: ki_shot) -> None:
    if check_ruby(s.g, s.ch) == 1:
        s.dmg = int(s.dmg + s.dmg * 0.2)
    if nn(s.vict).has_bonus(BonusTrait.FIREPROOF):
        s.dmg = int(s.dmg - s.dmg * 0.4)
    elif nn(s.vict).has_bonus(BonusTrait.FIRE_PRONE):
        s.dmg = int(s.dmg + s.dmg * 0.4)
    set_flag(nn(s.vict), AffFlag.ASHED, True)


def phoenix_slash_burn(s: ki_shot) -> None:
    tech_handle_burn(s.g, s.ch, nn(s.vict), 4)


def phoenix_slash_settle(s: ki_shot, how: Outcome) -> None:
    if how is Outcome.HIT:
        set_flag(nn(s.vict), AffFlag.ASHED, False)


def phoenix_slash_at_object(s: ki_shot) -> bool:
    if obj_get_vnum(s.g, s.obj) != obj_vnum(79):
        return False
    s.dmg = attack_damage(s.ch, s.attack.kind, s.skill, s.attperc)
    s.dmg = s.dmg // 10
    s.dmg *= 3
    act(s.g, s.attack.obj_to_char, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.actor))
    act(s.g, s.attack.obj_to_room, s.attack.obj_hide, s.ch, s.obj, None, act_target(act_to.room))
    Hit(s.ch, s.obj, s.dmg).deal()
    s.ch.pay_points(s.attperc, 0)
    return True


def darkness_dragon_slash_bonus(s: ki_shot) -> None:
    if s.ch.skill(Skill.DARKNESS_DRAGON_SLASH) >= 100:
        s.dmg = int(s.dmg + s.dmg * 0.15)
    elif s.ch.skill(Skill.DARKNESS_DRAGON_SLASH) >= 60:
        s.dmg = int(s.dmg + s.dmg * 0.10)
    elif s.ch.skill(Skill.DARKNESS_DRAGON_SLASH) >= 40:
        s.dmg = int(s.dmg + s.dmg * 0.05)


def darkness_dragon_slash_blind(s: ki_shot) -> None:
    if rand_number(s.g, 1, 3) == 3 and not has_flag(nn(s.vict), AffFlag.BLIND):
        act(s.g, "@mYou are struck blind temporarily!@n", True, nn(s.vict), None, None, act_target(act_to.actor))
        act(s.g, "@c$n@m is struck blind by the attack!@n", True, nn(s.vict), None, None, act_target(act_to.room))
        duration = 1
        nn(s.vict).assign_affect(AffFlag.BLIND, Skill.SOLAR_FLARE, duration, 0, 0, 0, 0, 0, 0)


def kienzan_bonus(s: ki_shot) -> None:
    if s.ch.skill(Skill.KIENZAN) >= 100:
        s.dmg = int(s.dmg + s.dmg * 0.25)
    elif s.ch.skill(Skill.KIENZAN) >= 60:
        s.dmg = int(s.dmg + s.dmg * 0.15)
    elif s.ch.skill(Skill.KIENZAN) >= 40:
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
        dam_eq_loc(g, nn(s.vict), HitSpot.BODY)
        return True
    elif _sw2 == 2:
        s.dmg = int(s.dmg * critical(s.ch, HitSpot.HEAD))
        cleave(s, KIENZAN_HEAD)
        dam_eq_loc(g, nn(s.vict), HitSpot.HEAD)
        return True
    elif _sw2 == 4:
        s.dmg = int(s.dmg * critical(s.ch, HitSpot.ARM))
        sever(s, KIENZAN_ARMS, 2, 1)
        Hit(s.ch, nn(s.vict), s.dmg, DamageSort.KI).deal()
        dam_eq_loc(g, nn(s.vict), HitSpot.ARM)
        return True
    elif _sw2 == 5:
        s.dmg = int(s.dmg * critical(s.ch, HitSpot.ARM))
        sever(s, KIENZAN_LEGS, 4, 3)
        Hit(s.ch, nn(s.vict), s.dmg, DamageSort.KI).deal()
        dam_eq_loc(g, nn(s.vict), HitSpot.LEG)
        return True
    return False


TWIN_SLASH = ki_attack(
    skill=Skill.TWIN_SLASH,
    name="Twin Slash",
    kind=AttackKind.TWIN_SLASH,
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
    skill=Skill.PHOENIX_SLASH,
    name="Phoenix Slash",
    kind=AttackKind.PHOENIX_SLASH,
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
    skill=Skill.DARKNESS_DRAGON_SLASH,
    name="Darkness Dragon Slash",
    kind=AttackKind.DARKNESS_DRAGON_SLASH,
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
    skill=Skill.KIENZAN,
    name="Kienzan",
    kind=AttackKind.KIENZAN,
    attperc=0.125,
    minimum=0.05,
    cooldown=7,
    blockable=False,
    dodge_flight=Flight.GUIDED,
    steers=Flight.GUIDED,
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
    skill=Skill.ZEN_BLADE_STRIKE,
    name="Zen Blade Strike",
    kind=AttackKind.ZEN_BLADE_STRIKE,
    attperc=0.2,
    minimum=0.1,
    cooldown=6,
    not_while_singing=True,
    sword=True,
    sword_checked_early=True,
    perfection=True,
    avoid_die=130,
    dodge_kind=AttackKind.TWIN_SLASH,
    obj_kind=AttackKind.TWIN_SLASH,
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


class CmdTwinslash(KiAttack):
    names = (Name("twinslash", "twins"),)
    min_position = Position.FIGHTING
    attack = TWIN_SLASH


class CmdPhoenix(KiAttack):
    names = (Name("phoenix", "phoeni"),)
    min_position = Position.FIGHTING
    attack = PHOENIX_SLASH


class CmdDarkness(KiAttack):
    names = (Name("darkness", "darknes"),)
    min_position = Position.FIGHTING
    attack = DARKNESS_DRAGON_SLASH


class CmdKienzan(KiAttack):
    names = (Name("kienzan", "kienza"),)
    min_position = Position.FIGHTING
    attack = KIENZAN


class CmdZen(KiAttack):
    names = (Name("zen", "ze"),)
    priority = 20
    min_position = Position.FIGHTING
    attack = ZEN
