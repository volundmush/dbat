"""The attacks of act.attack, as libs/dbat/src/commands/act.attack.cpp: the strikes and ki attacks it defines with the
offense engines (sunder, malice, nova, head, bash, seishou...), the beasts' attacks, combine, throw, self destruct and
the rest."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.combat.kinds import AttackKind, DamageSort, GroupAttack, HitSpot, Outcome
from dbat.commands.base import Command, Name
from dbat.commands.offense.area import (
    EXPLOSION_ESCAPE,
    EXPLOSION_HIT,
    EXPLOSION_VANISH,
    area_attack,
    area_fair_game,
    area_fair_game_ungrouped,
    area_knockdown,
    area_shot,
    area_vanishes,
    perform_area_attack,
)
from dbat.commands.offense.ki_attack import charge_share, ki_attack, ki_refund, ki_shot, perform_ki_attack
from dbat.commands.offense.strike import LEG_THEN_ARM, perform_strike, strike_attack, strike_needs, strike_shot
from dbat.consts import (
    PULSE_3SEC,
    VAL_ALL_HEALTH,
    AffFlag,
    AttackType,
    BonusTrait,
    ExtraFlag,
    FightPreference,
    FindFlag,
    ItemType,
    Material,
    MobFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    WearSlot,
    act_to,
)
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    handle_speed,
)
from dbat.entities.flags import has_flag, set_flag, toggle_flag
from dbat.entities.iterate import room_people
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import obj_to_room
from dbat.entities.room_utils import room_contents_slot, room_get_gravity, room_of
from dbat.net.messages import act, act_msgs, act_target, act_triple, act_triple_vict_last
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, id_list, obj_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.combat import (
    calc_critical,
    check_def,
    combine_attacks,
    dam_eq_loc,
    damtype,
    handle_cooldown,
    handle_defender,
    handle_defense,
    handle_dodge,
    handle_knockdown,
    handle_spiral,
    hurt,
    roll_accuracy,
    roll_hitloc,
)
from dbat.systems.fight import die
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, search_target
from dbat.systems.techniques import (
    tech_handle_burn,
    tech_handle_charge,
    tech_handle_crashdown,
    tech_handle_posmodifier,
    tech_handle_zanzoken,
)
from dbat.util.args import take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas, str_eq_nocase

__all__ = [
    "CmdBash",
    "CmdCombine",
    "CmdEnergize",
    "CmdHeadbutt",
    "CmdHspiral",
    "CmdKoteiru",
    "CmdLight",
    "CmdMalice",
    "CmdNova",
    "CmdSeishou",
    "CmdSelfdestruct",
    "CmdSpiral",
    "CmdStarbreaker",
    "CmdSunder",
    "CmdThrow",
    "CmdWaterrazor",
    "CmdWaterspikes",
    "do_breath",
    "do_ram",
    "do_strike",
]


def headbutt_cooldown(s: strike_shot) -> int:
    return 5 if s.ch.sensei is Sensei.KURZAK and s.ch.skill(Skill.HEADBUTT) >= 100 else 6


def kurzak_headbutt(s: strike_shot) -> None:
    if s.ch.sensei is not Sensei.KURZAK:
        return
    if s.ch.skill(Skill.HEADBUTT) >= 60:
        s.dmg = int(s.dmg + s.dmg * 0.1)
    elif s.ch.skill(Skill.HEADBUTT) >= 40:
        s.dmg = int(s.dmg + s.dmg * 0.05)


def headbutt_knockout(s: strike_shot, where: int) -> None:
    vict = nn(s.vict)
    if where != 2:
        return
    if not has_flag(vict, AffFlag.KNOCKED) and (
        rand_number(s.g, 1, 7) >= 4
        and (vict.current_power_level() > s.ch.current_power_level() // 5)
        and not has_flag(vict, AffFlag.SANCTUARY)
    ):
        act_triple(
            s.g,
            act_msgs("@C$N@W is knocked out!@n", "@WYou are knocked out!@n", "@C$N@W is knocked out!@n", True),
            s.ch,
            None,
            vict,
        )
        vict.knock_out()


def headbutt_crit(s: strike_shot) -> float:
    mult = calc_critical(s.g, s.ch, 0)
    if s.ch.sensei is Sensei.KURZAK and not s.ch.is_npc() and s.ch.skill_base(Skill.FIGHTING_ARTS) >= 75:
        mult += 1
    return mult


def bash_crashdown(s: strike_shot) -> None:
    if nn(s.vict) and rand_number(s.g, 1, 5) >= 4:
        tech_handle_crashdown(s.g, nn(s.vict), s.ch)
    if rand_number(s.g, 1, 5) >= 5:
        tech_handle_crashdown(s.g, s.ch, nn(s.vict))


def sunder_to_hit(s: ki_shot) -> int:
    return axion_dice(s.g, 0)


def sunder_chance(s: ki_shot) -> None:
    s.tally = rand_number(s.g, 2, 12)


def sunder_strike(s: ki_shot, where: int) -> bool:
    g = s.g
    _sw1 = where
    if _sw1 in (1, 3):
        if s.ch.has_bonus(BonusTrait.SOFT):
            s.dmg = int(s.dmg * calc_critical(g, s.ch, 2))
        if s.tally >= 10:
            hurt(g, 0, 160, s.ch, nn(s.vict), None, s.dmg, DamageSort.KI)
        elif s.tally >= 8:
            hurt(g, 1, 160, s.ch, nn(s.vict), None, s.dmg, DamageSort.KI)
        else:
            hurt(g, 0, 0, s.ch, nn(s.vict), None, s.dmg, DamageSort.KI)
        dam_eq_loc(g, nn(s.vict), HitSpot.BODY)
        return True
    elif _sw1 == 2:
        s.dmg = int(s.dmg * calc_critical(g, s.ch, 0))
        hurt(g, 0, 0, s.ch, nn(s.vict), None, s.dmg, DamageSort.KI)
        dam_eq_loc(g, nn(s.vict), HitSpot.HEAD)
        return True
    elif _sw1 == 4:
        s.dmg = int(s.dmg * calc_critical(g, s.ch, 1))
        hurt(g, 0, 160, s.ch, nn(s.vict), None, s.dmg, DamageSort.KI)
        dam_eq_loc(g, nn(s.vict), HitSpot.LEG)
        return True
    elif _sw1 == 5:
        s.dmg = int(s.dmg * calc_critical(g, s.ch, 1))
        hurt(g, 1, 160, s.ch, nn(s.vict), None, s.dmg, DamageSort.KI)
        dam_eq_loc(g, nn(s.vict), HitSpot.ARM)
        return True
    return False


def malice_locate(s: ki_shot) -> int:
    spots = (1, 2, 2, 3, 4, 5)
    return spots[rand_number(s.g, 1, 6) - 1]


def malice_by_night(s: ki_shot, prob: int) -> int:
    if s.g.time_info.hours <= 15 or s.g.time_info.hours > 22:
        prob += 5
    return prob


def malice_after_dark(s: ki_shot) -> None:
    if s.g.time_info.hours <= 15:
        s.dmg = int(s.dmg * 1.25)
    elif s.g.time_info.hours <= 22:
        s.dmg = int(s.dmg * 1.4)


def seishou_cost(s: ki_shot, how: Outcome) -> float:
    return s.attperc if how is Outcome.HIT else s.attperc / 4


def seishou_molted(s: ki_shot) -> None:
    if s.ch.moltlevel >= 150:
        s.dmg *= 2


def seishou_locate(s: ki_shot) -> int:
    spots = (1, 2, 2, 2, 3, 4, 5)
    return spots[rand_number(s.g, 1, 7) - 1]


def has_water(s: ki_shot) -> bool:
    if nn(s.vict).race is Race.ANDROID:
        s.ch.send("There is not a necessary amount of water in cybernetic creatures.\r\n")
        return False
    return True


def aqua_barrier(s: ki_shot) -> None:
    ch = s.ch
    if not has_flag(ch, AffFlag.SANCTUARY):
        return
    if ch.skill(Skill.AQUA_BARRIER) >= 100:
        ch.barrier = int(ch.barrier + s.dmg * 0.1)
    elif ch.skill(Skill.AQUA_BARRIER) >= 60:
        ch.barrier = int(ch.barrier + s.dmg * 0.05)
    elif ch.skill(Skill.AQUA_BARRIER) >= 40:
        ch.barrier = int(ch.barrier + s.dmg * 0.02)
    if ch.barrier > ch.maximum_ki():
        ch.barrier = ch.maximum_ki()


def water_razor_drain(s: ki_shot, how: Outcome) -> None:
    if how is not Outcome.HIT:
        return
    vict = nn(s.vict)
    reduction = s.pl_before - vict.current_power_level()
    if (not vict.is_npc() and not has_flag(vict, AffFlag.SPIRIT)) or (vict.is_npc() and vict.current_power_level() > 0):
        vict.lose_ki(reduction, 0)
        vict.lose_stamina(reduction, 0)


def water_spikes_limb(s: ki_shot, where: int) -> bool:
    if where != 4 and where != 5:
        return False
    dam_eq_loc(s.g, nn(s.vict), HitSpot.ARM if where == 4 else HitSpot.LEG)
    hurt(s.g, (0 if where == 4 else 1), 190, s.ch, nn(s.vict), None, s.dmg, DamageSort.KI)
    return True


def water_spikes_knockout(s: ki_shot) -> None:
    vict = nn(s.vict)
    if (
        s.where == 2
        and not has_flag(vict, AffFlag.KNOCKED)
        and (
            rand_number(s.g, 1, 3) >= 2
            and (vict.current_power_level() > s.ch.current_power_level() // 5)
            and not has_flag(vict, AffFlag.SANCTUARY)
        )
    ):
        act_triple(
            s.g,
            act_msgs("@C$N@W is knocked out!@n", "@WYou are knocked out!@n", "@C$N@W is knocked out!@n", True),
            s.ch,
            None,
            vict,
        )
        vict.knock_out()


def water_spikes_refund(s: ki_shot, how: Outcome) -> None:
    ki_refund(s, 0.3)
    if s.ch.skill_perfection(Skill.WATER_SPIKES) == 3 and not (how is Outcome.HIT and s.where == 4):
        s.ch.wait = PULSE_3SEC


def koteiru_freeze(s: ki_shot, how: Outcome) -> None:
    if how is not Outcome.HIT or nn(s.vict).current_power_level() <= 1:
        return
    vict = nn(s.vict)
    if rand_number(s.g, 1, 4) == 1 and not has_flag(vict, AffFlag.FROZEN) and vict.race is not Race.DEMON:
        act(s.g, "@CYour body completely freezes!@n", True, vict, None, None, act_target(act_to.actor))
        act(s.g, "@c$n's@C body completely freezes!@n", True, vict, None, None, act_target(act_to.room))
        set_flag(vict, AffFlag.FROZEN, True)


def star_breaker_theft(s: ki_shot) -> None:
    ch = s.ch
    vict = nn(s.vict)
    theft = 0
    if ch.total_level() - 30 > vict.total_level():
        theft = 1
    elif ch.total_level() - 20 > vict.total_level():
        theft = vict.exp // 1000
    elif ch.total_level() - 10 > vict.total_level():
        theft = vict.exp // 100
    elif ch.total_level() >= vict.total_level():
        theft = vict.exp // 50
    elif ch.total_level() + 10 >= vict.total_level():
        theft = vict.exp // 500
    elif ch.total_level() + 20 >= vict.total_level():
        theft = vict.exp // 1000
    else:
        theft = vict.exp // 2000
    vict.exp = vict.exp - theft
    s.extra = theft


def star_breaker_blessing(s: ki_shot) -> None:
    ch = s.ch
    if level_exp(ch, ch.total_level() + 1) - (ch.exp) > 0 or ch.total_level() >= 100:
        ch.send("The returning Eldritch energy blesses you with some experience. @D[@G{}@D]@n\r\n", add_commas(s.extra))
        ch.exp = ch.exp + (s.extra * 2)


HEADBUTT = strike_attack(
    skill=Skill.HEADBUTT,
    name="headbutt",
    kind=AttackKind.HEADBUTT,
    stamina_share=100,
    needs=strike_needs.nothing,
    not_while_singing=True,
    block_kind=AttackKind.KNEE,
    avoid_die=130,
    fireshield="head",
    spent_hurts_first=True,
    spent_free=True,
    parry=act_msgs(
        "@C$N@W parries your headbutt with an attack of $S own!@n",
        "@WYou parry @C$n's@W headbutt with an attack of your own!@n",
        "@C$N@W parries @c$n's@W headbutt with an attack of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W blocks your headbutt!@n", "@WYou block @C$n's@W headbutt!@n", "@C$N@W blocks @c$n's@W headbutt!@n", True
    ),
    dodge=act_msgs(
        "@C$N@W dodges your headbutt!@n", "@WYou dodge @C$n's@W headbutt!@n", "@C$N@W dodges @c$n's@W headbutt!@n", True
    ),
    miss=act_msgs(
        "@WYou can't believe it, your headbutt misses!@n",
        "@C$n@W throws a headbutt at you, but thankfully misses!@n",
        "@c$n@W throws a headbutt at @C$N@W, but misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it, your headbutt misses!@n",
        "@C$n@W throws a headbutt at you, but thankfully misses!@n",
        "@c$n@W throws a headbutt at @C$N@W, but misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou grab @c$N@W by the shoulders and slam your head into $S chest!@n",
            "@C$n@W grabs YOU by the shoulders and slams $s head into YOUR chest!@n",
            "@C$n@W grabs @c$N@W by the shoulders and slams $s head into @c$N's@W chest!@n",
            True,
        ),
        act_msgs(
            "@WYou grab @c$N@W by the shoulders and slam your head into $S face!@n",
            "@C$n@W grabs YOU by the shoulders and slams $s head into YOUR face!@n",
            "@C$n@W grabs @c$N@W by the shoulders and slams $s head into @c$N's@W face!@n",
            True,
        ),
        act_msgs(
            "@WYou grab @c$N@W by the shoulders and slam your head into $S chest!@n",
            "@C$n@W grabs YOU by the shoulders and slams $s head into YOUR chest!@n",
            "@C$n@W grabs @c$N@W by the shoulders and slams $s head into @c$N's@W chest!@n",
            True,
        ),
        act_msgs(
            "@WYou grab @c$N@W and barely manage to slam your head into $S leg!@n",
            "@C$n@W grabs YOU and barely manages to slam $s head into YOUR leg!@n",
            "@C$n@W grabs @c$N@W and barely manages to slam $s head into @c$N's@W leg!@n",
            True,
        ),
        act_msgs(
            "@WYou grab @c$N@W and barely manage to slam your head into $S arm!@n",
            "@C$n@W grabs YOU and barely manages to slam $s head into YOUR arm!@n",
            "@C$n@W grabs @c$N@W and barely manages to slam $s head into @c$N's@W arm!@n",
            True,
        ),
    ),
    spots=LEG_THEN_ARM,
    obj_to_char="@WYou headbutt $p@W as hard as you can!@n",
    obj_to_room="@C$n@W headbutt $p@W extremely hard!@n",
    obj_hide=True,
    cooldown_for=headbutt_cooldown,
    bonus_damage=kurzak_headbutt,
    on_spot=headbutt_knockout,
    head_crit=headbutt_crit,
)

BASH = strike_attack(
    skill=Skill.BASH,
    name="bash",
    kind=AttackKind.BASH,
    cooldown=6,
    stamina_share=70,
    needs=strike_needs.nothing,
    not_while_singing=True,
    block_kind=AttackKind.KNEE,
    avoid_die=130,
    fireshield="body",
    spent_hurts_first=True,
    spent_free=True,
    parry=act_msgs(
        "@C$N@W parries your bash with an attack of $S own!@n",
        "@WYou parry @C$n's@W bash with an attack of your own!@n",
        "@C$N@W parries @c$n's@W bash with an attack of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W blocks your bash!@n", "@WYou block @C$n's@W bash!@n", "@C$N@W blocks @c$n's@W bash!@n", True
    ),
    dodge=act_msgs(
        "@C$N@W dodges your bash!@n", "@WYou dodge @C$n's@W bash!@n", "@C$N@W dodges @c$n's@W bash!@n", True
    ),
    miss=act_msgs(
        "@WYou can't believe it, your bash misses!@n",
        "@C$n@W throws a bash at you, but thankfully misses!@n",
        "@c$n@W throws a bash at @C$N@W, but misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it, your bash misses!@n",
        "@C$n@W throws a bash at you, but thankfully misses!@n",
        "@c$n@W throws a bash at @C$N@W, but misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full speed! You slam into $S body with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at full speed! @C$n@W slams into YOUR body with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at full speed! @C$n@W slams into $S body with a crashing impact!@n",
            True,
        ),
        act_msgs(
            "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full speed! You slam into $S head with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at full speed! @C$n@W slams into YOUR head with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at full speed! @C$n@W slams into $S head with a crashing impact!@n",
            True,
        ),
        act_msgs(
            "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full speed! You slam into $S gut with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at full speed! @C$n@W slams into YOUR gut with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at full speed! @C$n@W slams into $S gut with a crashing impact!@n",
            True,
        ),
        act_msgs(
            "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full speed! You slam into $S leg with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at full speed! @C$n@W slams into YOUR leg with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at full speed! @C$n@W slams into $S leg with a crashing impact!@n",
            True,
        ),
        act_msgs(
            "@WBending over slightly you aim your body at @c$N@W and instantly launch yourself toward $M at full speed! You slam into $S arm with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at YOU and then instantly launches $mself toward YOU at full speed! @C$n@W slams into YOUR arm with a crashing impact!@n",
            "@C$n@W bends over slightly aiming $s body at @c$N@W and then instantly launches $mself toward $M at full speed! @C$n@W slams into $S arm with a crashing impact!@n",
            True,
        ),
    ),
    spots=LEG_THEN_ARM,
    obj_to_char="@WYou bash $p@W as hard as you can!@n",
    obj_to_room="@C$n@W bash $p@W extremely hard!@n",
    obj_hide=True,
    after_hit=bash_crashdown,
)

SUNDER = ki_attack(
    skill=Skill.SUNDERING_FORCE,
    name="Sundering Force",
    kind=AttackKind.SUNDERING_FORCE,
    attperc=0.25,
    minimum=0.05,
    cooldown=6,
    blockable=False,
    avoid_die=130,
    dodge_scatters=False,
    obj_kind=AttackKind.BEAM,
    dodge=act_msgs(
        "@C$N@W manages to dodge your Sundering Force, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Sundering Force, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Sundering Force, letting it fly harmlessly by!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Sundering Force misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Sundering Force at you, but misses!@n ",
        "@c$n@W fires a Sundering Force at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Sundering Force misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Sundering Force at you, but misses!@n",
        "@c$n@W fires a Sundering Force at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you move your hands in opposite directions and wrench @c$N's@W body with the force of your energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves $s hands in opposite directions and wrenches YOUR body with the force of $s energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion @C$n@W moves $s hands in opposite directions and wrenches @c$N's@W body with the force of $s energy!@n",
            True,
        ),
        act_msgs(
            "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you move your hands in opposite directions and wrench @c$N's@W head with the force of your energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves $s hands in opposite directions and wrenches YOUR head with the force of $s energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion @C$n@W moves $s hands in opposite directions and wrenches @c$N's@W head with the force of $s energy!@n",
            True,
        ),
        act_msgs(
            "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you move your hands in opposite directions and wrench @c$N's@W body with the force of your energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves $s hands in opposite directions and wrenches YOUR body with the force of $s energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion @C$n@W moves $s hands in opposite directions and wrenches @c$N's@W body with the force of $s energy!@n",
            True,
        ),
        act_msgs(
            "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you move your hands in opposite directions and wrench @c$N's@W arm with the force of your energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves $s hands in opposite directions and wrenches YOUR arm with the force of $s energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion @C$n@W moves $s hands in opposite directions and wrenches @c$N's@W arm with the force of $s energy!@n",
            True,
        ),
        act_msgs(
            "@WYou raise both hands and aim the flats of your palms toward @c$N@W. As you concentrate your charged ki long arcing beams of blue energy shoot out and form a field around $M. With a quick motion you move your hands in opposite directions and wrench @c$N's@W leg with the force of your energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward YOU. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around YOU. With a quick motion $e moves $s hands in opposite directions and wrenches YOUR leg with the force of $s energy!@n",
            "@C$n@W raises both hands and aims the flats of $s palms toward @c$N@W. As $e concentrates $s charged ki long arcing beams of blue energy shoot out and form a field around @c$N@W. With a quick motion @C$n@W moves $s hands in opposite directions and wrenches @c$N's@W leg with the force of $s energy!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a Sundering Force at $p@W!@n",
    obj_to_room="@C$n@W fires a Sundering Force at $p@W!@n",
    obj_hide=True,
    to_hit=sunder_to_hit,
    before_landing=sunder_chance,
    strike=sunder_strike,
)

MALICE = ki_attack(
    skill=Skill.MALICE_BREAKER,
    name="Malice Breaker",
    kind=AttackKind.BIG_BANG,
    attperc=0.3,
    minimum=0.15,
    cooldown=8,
    kill_mode=3,
    not_while_singing=True,
    dodge_dmg_cap=80,
    dodge_dmg=20,
    limb_hurt=170,
    avoid_die=130,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your Malice Breaker!@n",
        "@WYou move quickly and block @C$n's@W Malice Breaker!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Malice Breaker!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Malice Breaker, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Malice Breaker, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Malice Breaker, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Malice Breaker misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Malice Breaker at you, but misses!@n ",
        "@c$n@W fires a Malice Breaker at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Malice Breaker misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Malice Breaker at you, but misses!@n",
        "@c$n@W fires a Malice Breaker at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S chest, you send the charged energy into $S body. A few small explosions seem to hit across $S entire body, forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of your first strike on @c$N@W's chest!@n",
            "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your chest, $e sends the charged energy into your body. A few small explosions seem to hit across your entire body, forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on your chest!@n",
            "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W chest, $e sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at $m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on @c$N@W's chest!@n",
            True,
        ),
        act_msgs(
            "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S head, you send the charged energy into $S body. A few small explosions seem to hit across $S entire body, forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of your first strike on @c$N@W's head!@n",
            "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your head, $e sends the charged energy into your body. A few small explosions seem to hit across your entire body, forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on your head!@n",
            "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W head, $e sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at $m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on @c$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S gut, you send the charged energy into $S body. A few small explosions seem to hit across $S entire body, forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of your first strike on @c$N@W's gut!@n",
            "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your gut, $e sends the charged energy into your body. A few small explosions seem to hit across your entire body, forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on your gut!@n",
            "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W gut, $e sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at $m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S arm, you send the charged energy into $S body. A few small explosions seem to hit across $S entire body, forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of your first strike on @c$N@W's arm!@n",
            "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your arm, $e sends the charged energy into your body. A few small explosions seem to hit across your entire body, forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on your arm!@n",
            "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W arm, $e sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at $m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou rush forward at @c$N@W, building ki into your arm. As you slam an open palm into $S leg, you send the charged energy into $S body. A few small explosions seem to hit across $S entire body, forcing $M to stumble back. Finally, you launch $M into the air, pointing a forefinger at $m like a pistol, and shout '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of your first strike on @c$N@W's leg!@n",
            "@C$n @Wrushes forward at you, building ki into $s arm. As $e slams an open palm into your leg, $e sends the charged energy into your body. A few small explosions seem to hit across your entire body, forcing you to stumble back. Finally, @C$n@W launches you into the air, pointing a forefinger at your body like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on your leg!@n",
            "@C$n@W rushes forward at $N@W, building ki into $s arm. As $e slam an open palm into @c$N's@W leg, $e sends the charged energy into $S body. A few small explosions seem to hit across @c$N's@W entire body, forcing $M to stumble back. Finally, @C$n@W launches $M into the air, pointing a forefinger at $m like a pistol, and shouts '@MM@ma@Dl@wi@Wce Br@we@Dak@me@Mr@W!' as a dark, violet explosion erupts at the epicenter of $s first strike on @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a Malice Breaker at $p@W!@n",
    obj_to_room="@C$n@W fires a Malice Breaker at $p@W!@n",
    steady=malice_by_night,
    bonus_damage=malice_after_dark,
    locate=malice_locate,
)

SEISHOU = ki_attack(
    skill=Skill.SEISHOU_ENKO,
    name="Seishou Enko",
    kind=AttackKind.SEISHOU_ENKO,
    attperc=0.15,
    minimum=0.05,
    cooldown=4,
    not_while_singing=True,
    needs_arms=False,
    limb_hurt=0,
    blockable=False,
    avoid_die=130,
    leg_flag=0,
    dodge_scatters=False,
    obj_kind=AttackKind.BEAM,
    dodge=act_msgs(
        "@C$N@W manages to dodge your Seishou Enko, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Seishou Enko, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Seishou Enko, letting it fly harmlessly by!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Seishou Enko misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Seishou Enko at you, but misses!@n ",
        "@c$n@W fires a Seishou Enko at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Seishou Enko misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Seishou Enko at you, but misses!@n",
        "@c$n@W fires a Seishou Enko at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S body with searing heat!@n",
            "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR body with searing heat!@n",
            "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S body with searing heat!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S head with searing heat!@n",
            "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR head with searing heat!@n",
            "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S head with searing heat!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S gut with searing heat!@n",
            "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR gut with searing heat!@n",
            "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S gut with searing heat!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S arm with searing heat!@n",
            "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR arm with searing heat!@n",
            "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S arm with searing heat!@n",
            True,
        ),
        act_msgs(
            "@WYou aim your mouth at @C$N@W and focus your charged ki. In an instant you fire a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S leg with searing heat!@n",
            "@C$n @Waims $s mouth at YOU and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at YOU! Almost instantly it blasts into YOUR leg with searing heat!@n",
            "@C$n @Waims $s mouth at @c$N@W and seems to focus $s ki. In an instant $e fires a large @Rr@re@Rd@W @rS@Re@Wi@ws@rh@Ro@Wu @wE@rn@Rk@Wo at $M! Almost instantly it blasts into $S leg with searing heat!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a Seishou Enko at $p@W!@n",
    obj_to_room="@C$n@W fires a Seishou Enko at $p@W!@n",
    obj_hide=True,
    cost=seishou_cost,
    bonus_damage=seishou_molted,
    locate=seishou_locate,
)

WATER_RAZOR = ki_attack(
    skill=Skill.WATER_RAZOR,
    name="Water Razor",
    kind=AttackKind.WATER_RAZOR,
    attperc=0.14,
    minimum=0.05,
    cooldown=6,
    limb_hurt=0,
    blockable=False,
    avoid_die=130,
    leg_flag=0,
    dodge_scatters=False,
    damages_eq=False,
    no_objects="You can not hurt an inanimate object with this technique.\r\n",
    dodge=act_msgs(
        "@C$N@W manages to dodge your Water Razor, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Water Razor, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Water Razor, letting it fly harmlessly by!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Water Razor misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Water Razor at you, but misses!@n ",
        "@c$n@W fires a Water Razor at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Water Razor misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Water Razor at you, but misses!@n",
        "@c$n@W fires a Water Razor at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
            "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides!@n",
            "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in @c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides! Blood sprays out in a mist from every pore of $S body!@n",
            "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides! Blood sprays out of your pores into a fine mist!@n",
            "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in @c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides! Blood sprays out of $S pores into a fine mist!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides! Blood sprays out in a mist from every pore of $S body!@n",
            "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides! Blood sprays out of your pores into a fine mist!@n",
            "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in @c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides! Blood sprays out of $S pores into a fine mist!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
            "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides!@n",
            "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in @c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your hand toward @c$N@W with the palm open as if you are ready to grab the air between the two of you. You then focus your ki into $S body and close your hand in an instant! The @Bwater@W in $S body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
            "@C$n@W raises $s hand toward YOU with the palm open as if $e is ready to grab the air between the two of you. $e then focus $s ki into YOUR body and close $s hand in an instant! The @Bwater@W in your body instantly takes the shape of millions of microscopic @Dblades@W that cut up YOUR insides!@n",
            "@C$n@W raises $s hand toward @c$N@W with the palm open as if $e is ready to grab the air between the two of them. $e then focus $s ki into @c$N's@W body and close $s hand in an instant! The @Bwater@W in @c$N's@W body instantly takes the shape of millions of microscopic @Dblades@W that cut up $S insides!@n",
            True,
        ),
    ),
    victim_ok=has_water,
    bonus_damage=aqua_barrier,
    after_paying=water_razor_drain,
)

WATER_SPIKES = ki_attack(
    skill=Skill.WATER_SPIKES,
    name="attack",
    kind=AttackKind.WATER_SPIKES,
    attperc=0.14,
    minimum=0.05,
    cooldown=6,
    perfection=True,
    limb_hurt=190,
    avoid_die=130,
    block_kind=AttackKind.BEAM,
    block_tires=False,
    dodge_improves=False,
    limb_eq_first=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your water spikes!@n",
        "@WYou move quickly and block @C$n's@W water spikes!@n",
        "@C$N@W moves quickly and blocks @c$n's@W water spikes!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your water spikes, letting them slam into the surroundings!@n",
        "@WYou dodge @C$n's@W water spikes, letting them slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W water spikes, letting them slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your water spikes miss, flying through the air harmlessly!@n",
        "@C$n@W fire water spikes at you, but misses!@n ",
        "@c$n@W fire water spikes at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your water spikes miss, flying through the air harmlessly!@n",
        "@C$n@W fires water spikes at you, but misses!@n",
        "@c$n@W fires water spikes at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from your palms and forms into a giant ball of water. You raise your hand above your head with the ball of water. You command the water to form several sharp spikes which freeze upon forming. The spikes then launch at @R$N@C and slam into $S chest!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @RYOU@C and slam into YOUR chest!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @R$N@C and slam into $s chest!@n",
            True,
        ),
        act_msgs(
            "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from your palms and forms into a giant ball of water. You raise your hand above your head with the ball of water. You command the water to form several sharp spikes which freeze upon forming. The spikes then launch at @R$N@C and slam into $S head!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @RYOU@C and slam into YOUR head!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @R$N@C and slam into $s head!@n",
            True,
        ),
        act_msgs(
            "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from your palms and forms into a giant ball of water. You raise your hand above your head with the ball of water. You command the water to form several sharp spikes which freeze upon forming. The spikes then launch at @R$N@C and slam into $S body!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @RYOU@C and slam into YOUR body!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @R$N@C and slam into $s body!@n",
            True,
        ),
        act_msgs(
            "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from your palms and forms into a giant ball of water. You raise your hand above your head with the ball of water. You command the water to form several sharp spikes which freeze upon forming. The spikes then launch at @R$N@C and slam into $S arm!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @RYOU@C and slam into YOUR arm!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @R$N@C and slam into $s arm!@n",
            True,
        ),
        act_msgs(
            "@CYou slam both your hands together in front of you, palms flat. As you pull them apart ki flows from your palms and forms into a giant ball of water. You raise your hand above your head with the ball of water. You command the water to form several sharp spikes which freeze upon forming. The spikes then launch at @R$N@C and slam into $S leg!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @RYOU@C and slam into YOUR leg!@n",
            "@c$n@C slams both $s hands together in front of $mself, palms flat. As $e pulls them apart ki flows from the palms and forms into a giant ball of water. Then $e raises $s hand above $s head with the ball of water. The water forms several sharp spikes which freeze instantly as they take shape. The spikes then launch at @R$N@C and slam into $s leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire water spikes at $p@W!@n",
    obj_to_room="@C$n@W fires water spikes at $p@W!@n",
    bonus_damage=aqua_barrier,
    strike=water_spikes_limb,
    after_hit=water_spikes_knockout,
    after_paying=water_spikes_refund,
)

KOTEIRU = ki_attack(
    skill=Skill.KOTEIRU_BAKUHA,
    name="Koteiru Bakuha",
    kind=AttackKind.KOTEIRU_BAKUHA,
    attperc=0.3,
    minimum=0.1,
    cooldown=7,
    blockable=False,
    avoid_die=130,
    dodge_scatters=False,
    limb_eq_first=True,
    dodge=act_msgs(
        "@C$N@W manages to dodge your Koteiru Bakuha, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Koteiru Bakuha, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Koteiru Bakuha, letting it fly harmlessly by!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Koteiru Bakuha misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Koteiru Bakuha at you, but misses!@n ",
        "@c$n@W fires a Koteiru Bakuha at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Koteiru Bakuha misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Koteiru Bakuha at you, but misses!@n",
        "@c$n@W fires a Koteiru Bakuha at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulant waters that hover around your body. You begin a sort of dance as you control the water more and more until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave slams into $S chest it freezes solid around $M!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave slams into YOUR chest it freezes solid around YOU!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the wave slams into $S chest it freezes solid around @W$N@C!@n",
            True,
        ),
        act_msgs(
            "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulant waters that hover around your body. You begin a sort of dance as you control the water more and more until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave slams into $S head it freezes solid around $M!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave slams into YOUR head it freezes solid around YOU!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the wave slams into $S head it freezes solid around @W$N@C!@n",
            True,
        ),
        act_msgs(
            "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulant waters that hover around your body. You begin a sort of dance as you control the water more and more until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave slams into $S gut it freezes solid around $M!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave slams into YOUR gut it freezes solid around YOU!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the wave slams into $S gut it freezes solid around @W$N@C!@n",
            True,
        ),
        act_msgs(
            "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulant waters that hover around your body. You begin a sort of dance as you control the water more and more until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave slams into $S arm it freezes solid around $M!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave slams into YOUR arm it freezes solid around YOU!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the wave slams into $S arm it freezes solid around @W$N@C!@n",
            True,
        ),
        act_msgs(
            "@CYou hold your hands outstretched in front of your body and with your ki begin to create turbulant waters that hover around your body. You begin a sort of dance as you control the water more and more until you have created a huge floating wave. In an instant you swing the wave at @W$N@C! As the wave slams into $S leg it freezes solid around $M!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at YOU! As the wave slams into YOUR leg it freezes solid around YOU!@n",
            "@c$n@C holds $s hands outstretched in front of $s body and with $s ki begins to create turbulant waters that hover around $s body. @c$n@C begins a sort of dance as $e controls the water more and more until $e has created a huge floating wave. In an instant $e swings the wave at @W$N@C! As the wave slams into $S leg it freezes solid around @W$N@C!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire Koteiru Bakuha at $p@W!@n",
    obj_to_room="@C$n@W fires Koteiru Bakuha at $p@W!@n",
    after_paying=koteiru_freeze,
)

HELL_SPIRAL = ki_attack(
    skill=Skill.HELL_SPIRAL,
    name="Hell Spiral",
    kind=AttackKind.HELL_SPIRAL,
    attperc=0.3,
    minimum=0.15,
    cooldown=6,
    limb_hurt=120,
    blockable=False,
    avoid_die=130,
    dodge_scatters=False,
    limb_eq_first=True,
    dodge=act_msgs(
        "@C$N@W manages to dodge your Hell Spiral, letting it fly harmlessly by!@n",
        "@WYou dodge @C$n's@W Hell Spiral, letting it fly harmlessly by!@n",
        "@C$N@W manages to dodge @c$n's@W Hell Spiral, letting it fly harmlessly by!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Hell Spiral misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Hell Spiral at you, but misses!@n ",
        "@c$n@W fires a Hell Spiral at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Hell Spiral misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Hell Spiral at you, but misses!@n",
        "@c$n@W fires a Hell Spiral at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy begins to pool in the center of your palm. As the large orb of energy swells to about three feet in diameter you move your hand away! You quickly punch the ball of energy and send it flying into @C$N's@W chest where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR chest where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into @c$N's@W chest where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            True,
        ),
        act_msgs(
            "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy begins to pool in the center of your palm. As the large orb of energy swells to about three feet in diameter you move your hand away! You quickly punch the ball of energy and send it flying into @C$N's@W head where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR head where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into @c$N's@W head where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            True,
        ),
        act_msgs(
            "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy begins to pool in the center of your palm. As the large orb of energy swells to about three feet in diameter you move your hand away! You quickly punch the ball of energy and send it flying into @C$N's@W body where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR body where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into @c$N's@W body where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            True,
        ),
        act_msgs(
            "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy begins to pool in the center of your palm. As the large orb of energy swells to about three feet in diameter you move your hand away! You quickly punch the ball of energy and send it flying into @C$N's@W arm where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR arm where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into @c$N's@W arm where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            True,
        ),
        act_msgs(
            "@WYou hold out your hand, palm upward, while looking toward @C$N@W and grinning as @Rred@W energy begins to pool in the center of your palm. As the large orb of energy swells to about three feet in diameter you move your hand away! You quickly punch the ball of energy and send it flying into @C$N's@W leg where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward YOU and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into YOUR leg where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            "@C$n @Wholds out $s hand, palm upward, while looking toward @c$N@W and grinning as @Rred@W energy begins to pool in the center of $s palm. As the large orb of energy swells to about three feet in diameter $e moves $s hand away! Then $e quickly punches the ball of energy and sends it flying into @c$N's@W leg where it @re@Rx@Dp@rl@Ro@Dd@re@Rs@W in a flash of light!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire Hell Spiral at $p@W!@n",
    obj_to_room="@C$n@W fires Hell Spiral at $p@W!@n",
)

STAR_BREAKER = ki_attack(
    skill=Skill.STAR_BREAKER,
    name="Star Breaker",
    kind=AttackKind.STAR_BREAKER,
    attperc=0.14,
    minimum=0.05,
    cooldown=6,
    limb_hurt=180,
    avoid_die=130,
    block_kind=AttackKind.BEAM,
    block_tires=False,
    dodge_improves=False,
    limb_eq_first=True,
    block=act_msgs(
        "@C$N@W moves quickly and blocks your Star Breaker!@n",
        "@WYou move quickly and block @C$n's@W Star Breaker!@n",
        "@C$N@W moves quickly and blocks @c$n's@W Star Breaker!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your Star Breaker, letting it slam into the surroundings!@n",
        "@WYou dodge @C$n's@W Star Breaker, letting it slam into the surroundings!@n",
        "@C$N@W manages to dodge @c$n's@W Star Breaker, letting it slam into the surroundings!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your Star Breaker misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Star Breaker at you, but misses!@n ",
        "@c$n@W fires a Star Breaker at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your Star Breaker misses, flying through the air harmlessly!@n",
        "@C$n@W fires a Star Breaker at you, but misses!@n",
        "@c$n@W fires a Star Breaker at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S chest!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your chest!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S chest!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S head!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your head!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S head!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S body!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your body!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S body!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S arm!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your arm!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S arm!@n",
            True,
        ),
        act_msgs(
            "@WYou raise your right hand above your head with it slightly cupped. Dark @rred@W energy from the Eldritch Star begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by your ki flows up your left arm as you raise it. You slam both of your hands together, combining the energy, and then toss your @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S leg!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then toss a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at YOU! It engulfs your leg!@n",
            "@C$n@W raises $s right hand above $s head with it slightly cupped. Dark @rred@W energy begins to pool there and form a growing orb of energy. At the same time @mpurple@W arcs of electricity formed by $s ki flows up $s left arm as $e raises it. Suddenly $e slams both of $s hands together, combining the energy, and then tosses a @YS@yta@Yr @rB@Rr@De@ra@Rk@De@rr@W at @c$N@W! It engulfs $S leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire Star Breaker at $p@W!@n",
    obj_to_room="@C$n@W fires Star Breaker at $p@W!@n",
    bonus_damage=star_breaker_theft,
    after_hit=star_breaker_blessing,
)


def nova_by_day(s: area_shot) -> None:
    if s.g.time_info.hours <= 15 or s.g.time_info.hours > 22:
        s.skill += 5


def nova_by_evening(s: area_shot) -> None:
    if s.g.time_info.hours <= 15:
        s.dmg = int(s.dmg * 1.25)
    elif s.g.time_info.hours <= 22:
        s.dmg = int(s.dmg * 1.4)


STAR_NOVA = area_attack(
    skill=Skill.STARNOVA,
    kind=AttackKind.STAR_NOVA,
    attperc=0.20,
    minimum=0.1,
    perfections=True,
    worth=area_fair_game_ungrouped,
    caught=area_fair_game_ungrouped,
    cooldown_first=6,
    dodge_low=-15,
    vanish_hurts=True,
    knockdown=area_knockdown.always,
    fail=act_msgs(
        "@WYou gather your charged energy and clench your upheld fists at either side of your body while crouching down. A hot glow of energy begins to form around your body before you lose your concentration and fail to create a @yS@Yt@Wa@wr @cN@Co@Wv@wa@W!@n",
        "",
        "@C$n@W gathers $s charged energy and clenches $s upheld fists at either side of $s body while crouching down. A hot glow of energy begins to form around $s body before $e seems to lose $s concentration and fail to create a @yS@Yt@Wa@wr @cN@Co@Wv@wa@W!@n",
    ),
    launch=act_msgs(
        "@WYou gather your charged energy and clench your upheld fists at either side of your body while crouching down. A hot glow of energy begins to form around your body in the shape of a sphere! Suddenly a shockwave of heat and energy erupts out into the surrounding area as your glorious @yS@Yt@Wa@wr @cN@Co@Wv@wa@W is born!@n",
        "",
        "@C$n@W gathers $s charged energy and clenches $s upheld fists at either side of $s body while crouching down. A hot glow of energy begins to form around $s body in the shape of a sphere! Suddenly a shockwave of heat and energy erupts out into the surrounding area as @C$n's@W glorious @yS@Yt@Wa@wr @cN@Co@Wv@wa@W is born!@n",
    ),
    vanish=EXPLOSION_VANISH,
    escape=EXPLOSION_ESCAPE,
    hit=EXPLOSION_HIT,
    before_roll=nova_by_day,
    damage=nova_by_evening,
)


def beast_dmg_0(dmg: int) -> int:
    return int(dmg * 0.8)


def beast_dmg_1(dmg: int) -> int:
    return dmg + dmg * 2


def beast_dmg_2(dmg: int) -> int:
    return int(dmg - dmg * 0.2)


def beast_dmg_3(dmg: int) -> int:
    return int(dmg + dmg * 1.1)


def beast_dmg_4(dmg: int) -> int:
    return dmg // 4


def beast_dmg_5(dmg: int) -> int:
    return int(dmg + dmg * 0.5)


_NO_MSGS = act_msgs()


@dataclass(slots=True, frozen=True, eq=False)
class beast_attack:
    name: str = ""  # as the zanzoken messages name it
    stamina_share: int = 0  # it costs a 1/this share of the user's max power level in stamina
    needs_share: int = 0  # and needs a 1/this share to be made
    cooldown: int = 0  # handle_cooldown()
    kill_mode: int = 0  # can_kill()'s last argument, at a victim
    accuracy: int = 0  # added to the roll to hit
    blocked: Callable[[int], int] | None = None  # a block's damage, from a slam's
    landed: Callable[[int], int] | None = None  # a hit's, from a heeldrop's, before where it lands
    limb_hurt: int = 0  # hurt()'s limb argument for a hit on an arm or a leg
    leg_flag: int = 0  # hurt()'s first argument for a hit on a leg
    parries: bool = False  # the victim can parry it with a counterblow
    parry: act_msgs = _NO_MSGS
    block: act_msgs = _NO_MSGS
    dodge: act_msgs = _NO_MSGS
    miss: act_msgs = _NO_MSGS
    hits: tuple[act_msgs, ...] = ()  # by where roll_hitloc() says it landed
    obj_to_room: str = ""
    on_block: Callable[[GameWorld, Character, Character], None] | None = None  # before a block hurts
    after_hit: Callable[[GameWorld, Character, Character, int], None] | None = None  # after the user pays for a hit


def beast_at_victim(g: GameWorld, ch: Character, vict: Character, atk: beast_attack, skill: int, stcost: int) -> None:
    equipment = (HitSpot.HEAD, HitSpot.BODY, HitSpot.BODY, HitSpot.ARM, HitSpot.LEG)
    pry = 2
    dge = 2
    blk = 2
    if not ch.can_kill(vict, None, atk.kill_mode):
        return
    if handle_defender(g, vict, ch):
        vict = nn(vict.defender)
    index = check_def(g, vict)
    prob = roll_accuracy(g, ch, skill, True)
    perc = ch.chance_to_hit()
    index -= handle_speed(g, ch, vict)
    avo = index // 4
    pry, blk, dge = handle_defense(g, vict)
    prob -= avo
    pry, blk, dge, prob = tech_handle_posmodifier(vict, pry, blk, dge, prob)
    prob += atk.accuracy
    if not tech_handle_zanzoken(g, ch, vict, atk.name):
        ch.pay_points(0, stcost // 2)
        vict.pay_points(0, vict.effective_maximum_power_level() // 200)
        return
    if prob < perc - 20:
        if vict.current_stamina() > 0:
            if (
                atk.parries
                and pry > rand_number(g, 1, 140)
                and (not vict.is_npc() or not has_flag(vict, MobFlag.DUMMY))
            ):
                act_triple(g, atk.parry, ch, None, vict)
                vict.improve_skill(Skill.PARRY, 0)
                ch.pay_points(0, stcost // 2)
                vict.pay_points(0, vict.effective_maximum_power_level() // 500)
                dmg = damtype(g, vict, AttackKind.COUNTER, skill, 0)
                dmg = int(dmg * calc_critical(g, ch, 1))
                hurt(g, 0, 0, vict, ch, None, dmg, DamageSort.COUNTER)
                return
            if blk > axion_dice(g, 10):
                act_triple(g, atk.block, ch, None, vict)
                vict.improve_skill(Skill.BLOCK, 0)
                ch.pay_points(0, stcost // 2)
                vict.pay_points(0, vict.effective_maximum_power_level() // 500)
                dmg = nn(atk.blocked)(damtype(g, ch, AttackKind.SLAM, skill, 0))
                if atk.on_block is not None:
                    atk.on_block(g, ch, vict)
                hurt(g, 0, 0, ch, vict, None, dmg, DamageSort.PHYSICAL)
                return
            if dge > axion_dice(g, 10):
                act_triple(g, atk.dodge, ch, None, vict)
                vict.improve_skill(Skill.DODGE, 0)
                ch.pay_points(0, stcost // 2)
                hurt(g, 0, 0, ch, vict, None, 0, DamageSort.PHYSICAL)
                return
        act_triple(g, atk.miss, ch, None, vict)
        ch.pay_points(0, stcost // 2)
        hurt(g, 0, 0, ch, vict, None, 0, DamageSort.PHYSICAL)
        return
    dmg = nn(atk.landed)(damtype(g, ch, AttackKind.HEELDROP, skill, 0))
    where = roll_hitloc(g, ch, vict, skill)
    if where >= 1 and where <= 5:
        act_triple(g, atk.hits[where - 1], ch, None, vict)
        if where == 2:
            dmg = int(dmg * calc_critical(g, ch, 0))
        elif where >= 4:
            dmg = int(dmg * calc_critical(g, ch, 1))
        elif ch.has_bonus(BonusTrait.SOFT):
            dmg = int(dmg * calc_critical(g, ch, 2))
        hurt(
            g,
            (atk.leg_flag if where == 5 else 0),
            (atk.limb_hurt if where >= 4 else 0),
            ch,
            vict,
            None,
            dmg,
            DamageSort.PHYSICAL,
        )
        dam_eq_loc(g, vict, equipment[where - 1])
    ch.pay_points(0, stcost)
    if atk.after_hit is not None:
        atk.after_hit(g, ch, vict, dmg)


def perform_beast(g: GameWorld, ch: Character, argument: str, atk: beast_attack) -> None:
    stcost = ch.effective_maximum_power_level() // atk.stamina_share
    arg, _ = take_arg(argument)
    if not ch.is_npc() or not ch.can_bear_gravity():
        return
    if (not arg) and not ch.fighting:
        return
    if not ch.has_points_for(0, ch.effective_maximum_power_level() // atk.needs_share):
        return
    skill = ch.skill_for_attempt(Skill.KNEE)
    vict = None
    obj = None
    if not arg or (vict := get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)) is None:
        foe = ch.fighting
        if foe is not None and foe.in_room == ch.in_room:
            vict = foe
        elif (
            obj := get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, ch.in_room) or id_list())
        ) is None:
            return
    handle_cooldown(g, ch, atk.cooldown)
    if vict:
        beast_at_victim(g, ch, vict, atk, skill, stcost)
        return
    if not ch.can_kill(None, obj, 0):
        return
    dmg = ch.current_power_level() // 10000 + ch.aff_abils.str
    act(g, atk.obj_to_room, True, ch, obj, None, act_target(act_to.room))
    hurt(g, 0, 0, ch, None, obj, dmg, DamageSort.PHYSICAL)
    ch.pay_points(0, stcost)


def breath_burn(g: GameWorld, ch: Character, vict: Character) -> None:
    tech_handle_burn(g, ch, vict, 3)


def breath_burn_after(g: GameWorld, ch: Character, vict: Character, dmg: int) -> None:
    tech_handle_burn(g, ch, vict, 3)


def fang_strike_tires(g: GameWorld, ch: Character, vict: Character, dmg: int) -> None:
    vict.lose_stamina(int(dmg * 0.25), 0)


BREATH = beast_attack(
    name="breath",
    stamina_share=5000,
    needs_share=200,
    cooldown=10,
    kill_mode=1,
    accuracy=15,
    blocked=beast_dmg_0,
    landed=beast_dmg_1,
    block=act_msgs(
        "",
        "@WYou move quickly and block @C$n's@W fiery breath!@n",
        "@C$N@W moves quickly and blocks @c$n's@W fiery breath!@n",
        True,
    ),
    dodge=act_msgs(
        "",
        "@WYou dodge the fiery jets of flames coming from @C$n's@W mouth!@n",
        "@C$N@W manages to dodge the fiery jets of flames coming from @c$n's@W mouth!@n",
        True,
    ),
    miss=act_msgs(
        "",
        "@C$n@W moves to breath flames on you, but misses!@n",
        "@c$n@W moves to breath flames on @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "",
            "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR body!@n",
            "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W body!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR face!@n",
            "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W face!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR body!@n",
            "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W body!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR arm!@n",
            "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W arm!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W aims $s mouth at you and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto YOUR leg!@n",
            "@C$n@W aims $s mouth at @c$N@W and opens it wide slowly. A high pitched sound can be heard as the mouth opens, and as the throat is exposed a bright white flame can be seen burning there. Suddenly @C$n@W breathes a jet of @rf@Ri@Ye@Rr@ry@W flames onto @c$N's@W leg!@n",
            True,
        ),
    ),
    obj_to_room="@C$n@W breathes flames on $p@W!@n",
    on_block=breath_burn,
    after_hit=breath_burn_after,
)

RAM = beast_attack(
    name="ram",
    stamina_share=200,
    needs_share=200,
    cooldown=4,
    accuracy=-5,
    blocked=beast_dmg_2,
    landed=beast_dmg_3,
    limb_hurt=190,
    leg_flag=1,
    block=act_msgs(
        "",
        "@WYou move quickly and block @C$n's@W body as $e tries to ram YOU!@n",
        "@C$N@W moves quickly and blocks @c$n's@W body as $e tries to ram $M!@n",
        True,
    ),
    dodge=act_msgs(
        "", "@WYou dodge @C$n's@W attempted ram!@n", "@C$N@W manages to dodge @c$n's@W attempted ram!@n", True
    ),
    miss=act_msgs(
        "", "@C$n@W moves to ram you, but misses!@n", "@c$n@W moves to ram @C$N@W, but somehow misses!@n", True
    ),
    hits=(
        act_msgs(
            "",
            "@C$n@W aims $s body at YOU and rams into YOUR body!@n",
            "@c$n@W aims $s body at @C$N@W and rams into $S body!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W aims $s body at YOU and rams into YOUR face!@n",
            "@c$n@W aims $s body at @C$N@W and rams into $S face!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W aims $s body at YOU and rams into YOUR body!@n",
            "@c$n@W aims $s body at @C$N@W and rams into $S body!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W aims $s body at YOU and rams into YOUR arm!@n",
            "@c$n@W aims $s body at @C$N@W and rams into $S arm!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W aims $s body at YOU and rams into YOUR leg!@n",
            "@c$n@W aims $s body at @C$N@W and rams into $S leg!@n",
            True,
        ),
    ),
    obj_to_room="@C$n@W rams $p@W extremely hard!@n",
)

FANG_STRIKE = beast_attack(
    name="fang strike",
    stamina_share=400,
    needs_share=400,
    cooldown=4,
    accuracy=5,
    blocked=beast_dmg_4,
    landed=beast_dmg_5,
    parries=True,
    parry=act_msgs(
        "",
        "@WYou parry @C$n's@W fang strike with a punch of your own!@n",
        "@C$N@W parries @c$n's@W fang strike with a punch of $S own!@n",
        True,
    ),
    block=act_msgs(
        "",
        "@WYou move quickly and block @C$n's@W fang strike!@n",
        "@C$N@W moves quickly and blocks @c$n's@W fang strike!@n",
        True,
    ),
    dodge=act_msgs("", "@WYou dodge @C$n's@W fang strike!@n", "@C$N@W manages to dodge @c$n's@W fang strike!@n", True),
    miss=act_msgs(
        "",
        "@C$n@W moves to fang strike you, but misses!@n",
        "@c$n@W moves to fang strike @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "",
            "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR body!@n",
            "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S body!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR face!@n",
            "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S face!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR body!@n",
            "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S body!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR arm!@n",
            "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S arm!@n",
            True,
        ),
        act_msgs(
            "",
            "@C$n@W launches $s body at YOU and sinks $s fang strike into YOUR leg!@n",
            "@c$n@W launches $s body at @C$N@W and sinks $s fang strike into $S leg!@n",
            True,
        ),
    ),
    obj_to_room="@C$n@W fang strikes $p@W extremely hard!@n",
    after_hit=fang_strike_tires,
)


class CmdLight(Command):
    names = (Name("light", "ligh"),)
    priority = 10
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        fail = act_msgs(
            "@WYou quickly bring your hands in front of your body and cup them a short distance from each other. A flash of @Ggreen @Ylight@W can be seen as your ki is condensed between your hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki replaces the green light. Your concentration waivers however and the energy slips away from your control harmlessly!@n",
            "@C$n@W quickly brings $s hands in front of $s body and cups them a short distance from each other. A flash of @Ggreen @Ylight@W can be seen as ki is condensed between $s hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki replaces the green light. Suddenly $s concentration seems to waiver and the energy slips away from $s control harmlessly!@n",
            "@C$n@W quickly brings $s hands in front of $s body and cups them a short distance from each other. A flash of @Ggreen @Ylight@W can be seen as ki is condensed between $s hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki replaces the green light. Suddenly $s concentration seems to waiver and the energy slips away from $s control harmlessly!@n",
            True,
        )
        launch = act_msgs(
            "@WYou quickly bring your hands in front of your body and cup them a short distance from each other. A flash of @Ggreen @Ylight@W can be seen as your ki is condensed between your hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki replaces the green light. You shout @r'@YLIGHT GRENADE@r'@W as the orb launches from your hands at @C$N@W!@n",
            "@C$n@W quickly brings $s hands in front of $s body and cups them a short distance from each other. A flash of @Ggreen @Ylight@W can be seen as ki is condensed between $s hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki replaces the green light. @C$n shouts @r'@YLIGHT GRENADE@r'@W as the orb launches from $s hands at YOU!@n",
            "@C$n@W quickly brings $s hands in front of $s body and cups them a short distance from each other. A flash of @Ggreen @Ylight@W can be seen as ki is condensed between $s hands before a @Yg@yo@Yl@yd@Ye@yn@W orb of ki replaces the green light. @C$n shouts @r'@YLIGHT GRENADE@r'@W as the orb launches from $s hands at @c$N@W!@n",
            True,
        )
        dodged = act_msgs(
            "@c$N@W manages to dodge the light grenade!@n",
            "@WYou manages to dodge the light grenade!@n",
            "@c$N@W manages to dodge the light grenade!@n",
            True,
        )
        hit = act_msgs(
            "@R$N@r is hit by the light grenade which explodes all around $m!@n",
            "@RYou are hit by the light grenade which explodes all around you!@n",
            "@R$N@r is hit by the light grenade which explodes all around $m!@n",
            True,
        )
        caught = act_msgs(
            "@R$N@r is caught by the light grenade's explosion!@n",
            "@RYou are caught by the light grenade's explosion!@n",
            "@R$N@r is caught by the light grenade's explosion!@n",
            True,
        )
        attperc = 0.35
        minimum = 0.15
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)
        targ = None
        if not ch.can_bear_gravity() or not ch.check_skill(Skill.LIGHT_GRENADE) or not ch.limbs_usable(0):
            return
        ok, attperc = tech_handle_charge(g, ch, arg2, minimum, attperc)
        if not ok:
            return
        if ch.maximum_ki() * attperc > ch.charge:
            attperc = charge_share(g, ch)
        if not ch.has_points_for(int(ch.maximum_ki() * minimum), 0):
            return
        if has_flag(room_of(g, ch.in_room), RoomFlag.PEACEFUL):
            ch.send("This room just has such a peaceful, easy feeling...\r\n")
            return
        if not arg or (targ := get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)) is None:
            foe = ch.fighting
            if foe is None or foe.in_room != ch.in_room:
                ch.send("Nobody around here by that name.\r\n")
                return
            targ = foe
        skill = ch.skill_for_attempt(Skill.LIGHT_GRENADE)
        if skill < ch.chance_to_hit():
            act_triple(g, fail, ch, None, targ)
            ch.pay_points(attperc, 0)
            ch.improve_skill(Skill.LIGHT_GRENADE, 0)
            return
        act_triple(g, launch, ch, None, targ)
        dmg = damtype(g, ch, AttackKind.LIGHT_GRENADE, skill, attperc)
        for vict in room_people(g, ch.in_room):
            if vict == ch or has_flag(vict, MobFlag.NOKILL):
                continue
            if has_flag(vict, AffFlag.GROUP) and (vict.master == ch or ch.master == vict or ch.master == vict.master):
                if vict == targ:
                    ch.send("Leave the group if you want to murder them.\r\n")
                continue
            if not area_fair_game(g, ch, vict):
                continue
            dge = handle_dodge(g, vict)
            if area_vanishes(g, ch, vict, EXPLOSION_VANISH):
                if vict == targ:
                    ch.pay_points(attperc, 0)
                    handle_cooldown(g, ch, 9)
                    return
                continue
            if dge > axion_dice(g, int(skill * 0.5)) and vict is targ:
                ch.send("DGE: {:d}\n", dge)
                act_triple(g, dodged, ch, None, vict)
                hurt(g, 0, 0, ch, vict, None, 0, DamageSort.KI)
                vict.improve_skill(Skill.DODGE, 0)
                ch.pay_points(attperc, 0)
                handle_cooldown(g, ch, 9)
                return
            if dge > axion_dice(g, int(skill * 0.5)) and vict is not targ:
                act_triple(g, EXPLOSION_ESCAPE, ch, None, vict)
                hurt(g, 0, 0, ch, vict, None, 0, DamageSort.KI)
                vict.improve_skill(Skill.DODGE, 0)
                continue
            act_triple(g, hit if vict is targ else caught, ch, None, vict)
            if not has_flag(vict, AffFlag.FLYING) and vict.position == Position.STANDING and rand_number(g, 1, 4) == 4:
                handle_knockdown(g, vict)
            if vict == targ:
                hurt(g, 0, 0, ch, vict, None, dmg, DamageSort.KI)
            else:
                hurt(g, 0, 0, ch, vict, None, int(dmg * 0.5), DamageSort.KI)
        ch.pay_points(attperc, 0)
        ch.improve_skill(Skill.LIGHT_GRENADE, 0)
        handle_cooldown(g, ch, 9)


class CmdEnergize(Command):
    names = (Name("energize", "energiz"),)
    min_position = Position.RESTING
    min_level = 1

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if ch.preference != FightPreference.THROWING:
            ch.send("You aren't dedicated to throwing!\r\n")
            return
        if not ch.skill(Skill.ENERGIZE_THROWING):
            if ch.skill(Skill.FOCUS) < 30:
                ch.send("You need a Focus skill level of 30 to figure out the basics of this technique.\r\n")
                return
            ch.set_skill_base(Skill.ENERGIZE_THROWING, rand_number(g, 10, 14))
            ch.send("You learn the basics for energizing thrown weapons! Now use the energize command again.\r\n")
            return
        on = not has_flag(ch, PrefFlag.ENERGIZE)
        ch.send(
            "{}\r\n",
            "You start focusing your latent ki into your fingertips."
            if on
            else "You stop focusing ki into your fingertips.",
        )
        set_flag(ch, PrefFlag.ENERGIZE, on)


def do_breath(g: GameWorld, ch: Character, argument: str) -> None:
    perform_beast(g, ch, argument, BREATH)


def do_ram(g: GameWorld, ch: Character, argument: str) -> None:
    perform_beast(g, ch, argument, RAM)


def do_strike(g: GameWorld, ch: Character, argument: str) -> None:
    perform_beast(g, ch, argument, FANG_STRIKE)


def combine_syntax(g: GameWorld, ch: Character, cancel: str) -> None:
    ch.send("Follower Syntax: combine (attack)\r\n")
    ch.send("Leader Syntax: combine (attack) (target)\r\n")
    ch.send("{} Syntax: combine stop\r\n", cancel)


def tell_group(g: GameWorld, ch: Character, say: Callable[[Character], None]) -> None:
    """say(to) to ch's leader, then to each of the leader's other followers"""
    leader = nn(ch.master)

    say(leader)
    for fol in leader.followers:
        if fol is not ch:
            say(fol)


class CmdCombine(Command):
    """A follower readies an attack, and the leader, aiming, makes it with the attacks readied"""

    names = (Name("combine", "comb"),)
    priority = 20
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, _ = take_arg(rest)
        leader = ch.master

        if not ch.has_group():
            ch.send("You need to be in a group!\r\n")
            return
        if not arg or (leader is None and not arg2):
            combine_syntax(g, ch, "Cancel")
            return
        if str_eq_nocase(arg, "stop"):
            if leader is None:
                ch.send("You do not need to stop as you haven't prepared anything.\r\n")
                return
            if ch.combine is None:
                ch.send("You are not trying to combine any attacks...\r\n")
                return
            ch.send("You stop your preparations to combine your attack with a group attack.\r\n")

            def _tell_1(to: Character) -> None:
                to.send(
                    "@Y{}@C is no longer prepared to combine an attack with the group!@n\r\n", to.introduced_name(ch)
                )

            tell_group(g, ch, _tell_1)
            ch.combine = None
            return

        # quirk: the attack is the first word with its name in it, so those of two words (twin slash and the renzokou
        # energy dan, and with them the sword and Nail's student checks) are never found
        attack = next((a for a in GroupAttack if a.word in arg), None)
        if attack is None:
            combine_syntax(g, ch, "Follower Cancel")
            return
        if attack is GroupAttack.TWIN_SLASH:
            weapon = ch.equipment[WearSlot.WIELD]
            if weapon is None:
                ch.send("You need to wield a sword to use this technique.\r\n")
                return
            if weapon.attack_type() is not AttackType.SLASH:
                ch.send("You are not wielding a sword, you need one to use this technique.\r\n")
                return
        if not ch.skill(attack.skill):
            ch.send("You do not know that skill.\r\n")
            return
        if attack is GroupAttack.RENZOKOU_ENERGY_DAN and ch.sensei is not Sensei.NAIL:
            ch.send("Only students of Nail know how to combine that attack effectively.\r\n")
            return
        charged = ch.charge >= ch.maximum_ki() * 0.05
        if not charged:  # quirk: and goes on
            ch.send("You need to have the minimum of 5{} ki charged to combine.\r\n", "%")

        if leader is None:
            vict = get_char_vis(g, ch, search_target(arg2), FindFlag.CHAR_ROOM)
            if vict is None:
                ch.send("Who will your combined attack be targeting?\r\n")
                return
            if vict is ch:
                ch.send("No targeting yourself...\r\n")
                return
            ch.combine = attack
            readied = any(
                has_flag(fol, AffFlag.GROUP) and fol.combine is not None and fol.charge >= fol.maximum_ki() * 0.05
                for fol in ch.followers
            )
            if readied:
                combine_attacks(g, ch, vict)
            else:
                ch.send(
                    "You do not have any followers who have readied an attack to combine or they do not have enough ki anymore to combine said attack.\r\n"
                )
            return

        if not charged:
            ch.send("You do not have the minimum 5{} ki charged.\r\n", "%")
            return
        act(
            g,
            "@C$n@c appears to be concentrating hard and focusing $s energy!@n\r\n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )

        def _tell_2(to: Character) -> None:
            to.send(
                "@BCOMBINE@c: @Y{}@C has prepared to combine a @c'@G{}@c'@C with the next group attack!@n\r\n",
                to.introduced_name(ch),
                attack.word,
            )

        tell_group(g, ch, _tell_2)
        ch.combine = attack


class CmdSunder(Command):
    names = (Name("sunder", "sunde"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_ki_attack(g, ch, argument, SUNDER)


class CmdMalice(Command):
    names = (Name("malice", "malic"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_ki_attack(g, ch, argument, MALICE)


class CmdNova(Command):
    names = (Name("nova", "nov"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_area_attack(g, ch, argument, STAR_NOVA)


class CmdHeadbutt(Command):
    names = (Name("headbutt", "headbut"),)
    priority = 10
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_strike(g, ch, argument, HEADBUTT)


class CmdBash(Command):
    names = (Name("bash", "bas"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_strike(g, ch, argument, BASH)


class CmdSeishou(Command):
    names = (Name("seishou", "seisho"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_ki_attack(g, ch, argument, SEISHOU)


# A thrown object's weapon level adds a share of its damage, and later a flat amount
THROW_LEVEL_FLAGS = (
    ExtraFlag.WEAPLVL1,
    ExtraFlag.WEAPLVL2,
    ExtraFlag.WEAPLVL3,
    ExtraFlag.WEAPLVL4,
    ExtraFlag.WEAPLVL5,
)
THROW_LEVEL_SHARE = (0.1, 0.2, 0.3, 0.4, 0.5)
THROW_LEVEL_BONUS = (1000, 5000, 10000, 16000, 25000)

# What a thrown object is, by the messages it gets: anything but a weapon, a weapon by its damage type (in this order,
# from 1), or another weapon
THROWN_THING, THROWN_BLASTING, THROWN_OTHER = 0, 5, 6
THROWN_DAMTYPES = (AttackType.PIERCE, AttackType.SLASH, AttackType.CRUSH, AttackType.STAB, AttackType.BLAST)


def thrown_kind(obj: Object) -> int:
    if obj.type_flag != ItemType.WEAPON:
        return THROWN_THING
    damtype = obj.attack_type()
    return 1 + THROWN_DAMTYPES.index(damtype) if damtype in THROWN_DAMTYPES else THROWN_OTHER


# How much a throw wears it, by what it is made of: (low, high)
THROW_WEAR = {
    Material.STEEL: (5, 30),
    Material.IRON: (18, 50),
    Material.MITHRIL: (5, 15),
    Material.KACHIN: (5, 15),
    Material.STONE: (20, 50),
    Material.DIAMOND: (5, 20),
}


def throw_wear(g: GameWorld, obj: Object) -> int:
    material = obj.material()

    if material is Material.ENERGY:
        return 0 if rand_number(g, 1, 2) == 2 else rand_number(g, 1, 3)
    wear = THROW_WEAR.get(material) if material is not None else None
    return rand_number(g, 90, 100) if wear is None else rand_number(g, wear[0], wear[1])


# An object thrown: to_char, to_vict and to_room, which act_triple_vict_last() sends to the victim last
THROWN = (
    act_msgs(
        "You throw $p at $N@n full speed, and watch it smash into $M!",
        "$n@n throws $p at you full speed. You reel as it smashes into your body!",
        "$n@n throws $p at $N@n full speed, and watches it smash into $M!",
        True,
    ),
    act_msgs(
        "You pull out and throw $p at $N@n full speed, and watch it sink into $M!",
        "$n@n pulls out and throws $p at you full speed. You reel as it sink into your body!",
        "$n@n pulls out and throws $p at $N@n full speed, and watches it sink into $M!",
        True,
    ),
    act_msgs(
        "You pull out and throw $p at $N@n full speed, and watch it sink into $M!",
        "$n@n pulls out and throws $p at you full speed. You reel as it sink into your body!",
        "$n@n pulls out and throws $p at $N@n full speed, and watches it sink into $M!",
        True,
    ),
    act_msgs(
        "You swing $p overhead and throw it at $N@n full speed, and watch it slam into $M!",
        "$n@n swings $p overhead and throws it at you full speed. You reel as it slam into your body!",
        "$n@n swings $p overhead and throws it at $N@n full speed, and watches it slam into $M!",
        True,
    ),
    act_msgs(
        "You bring $p over your shoulder and throw it at $N@n full speed, and watch it sink into $M!",
        "$n@n brings $p over $s shoulder and throws $p at you full speed. You reel as it sink into your body!",
        "$n@n brings $p over $s shoulder and throws it at $N@n full speed, and watches it sink into $M!",
        True,
    ),
    act_msgs(
        "You pull out and throw $p at $N@n full speed, and watch it hit $M!",
        "$n@n pulls out and throws $p at you full speed. You reel as it hits your body!",
        "$n@n pulls out and throws $p at $N@n full speed, and watches it hit $M!",
        True,
    ),
    _NO_MSGS,
)
THROWN_ENERGIZED = act_msgs(
    "You charge $p with the energy in your fingertips! As it begins to @Yglow a bright hot @Rred@n you throw $p at $N@n full speed, and watch it smash into $M!",
    "$n@n charges $p with the energy in $s fingertips! As it begins to @Yglow a bright hot @Rred@n $e throws $p at YOU@n full speed, and watches it smash into YOU!!",
    "$n@n charges $p with the energy in $s fingertips! As it begins to @Yglow a bright hot @Rred@n $e throws $p at $N@n full speed, and watches it smash into $M!",
    True,
)
THROWN_MELTS = act_msgs(
    "You throw $p at $N@n, but it melts before touching $M!",
    "$n@n throws $p at you, but it melts before touching you!",
    "$n@n throws $p at $N@n, but it melts before touching $M!",
    True,
)
THROWN_DODGED = act_msgs(
    "You throw $p at $N@n, but $E manages to dodge it easily!",
    "$n@n throws $p at you, but you easily dodge it.",
    "$n@n throws $p at $N@n, but $E manages to dodge it easily!",
    True,
)
THROWN_MISSES = act_msgs(
    "You throw $p at $N@n, but unfortunatly miss!",
    "$n@n throws $p at you, but thankfully misses you.",
    "$n@n throws $p at $N@n, but unfortunatly misses!",
    True,
)
THROWN_BREAKS = act_msgs(
    "You smile as $p breaks on $N's@n face!",
    "$n@n smiles as $p breaks on your face!",
    "$n@n smiles as $p breaks on $N's@n face!",
    True,
)
# and a critical hit, by what it hits (these to_char, to_vict, then to_room)
THROWN_METAL = act_msgs(
    "@RSome pieces of metal are sent flying!@n",
    "@RSome pieces of metal are sent flying!@n",
    "@RSome pieces of metal are sent flying!@n",
    True,
)
THROWN_GOO = act_msgs(
    "@RA wide hole is left in $S gooey flesh!@n",
    "@RA wide hole is left is your gooey flesh!@n",
    "@RA wide hole is left in $N@R's gooey flesh@n",
    True,
)
THROWN_BLOOD = act_msgs(
    "@RBlood flies out from the impact!@n",
    "@RBlood flies out from the impact!@n",
    "@RBlood flies out from the impact!@n",
    True,
)
THROWN_BURNS = act_msgs("@R$N@R is burned by it!@n", "@RYou are burned by it!@n", "@R$N@R is burned by it!@n", True)


def throw_follow_up(
    g: GameWorld,
    ch: Character,
    argument: str,
    vict: Character,
    weight: int,
    perc: int,
    unarmed: int,
    needed: int,
    multithrow: bool,
) -> None:
    """After a throw that didn't vanish: it tires, and if it was thrown well enough (better unarmed), it is thrown
    again, at most the times rolled, by CmdThrow as typed"""
    ch.lose_stamina(ch.effective_maximum_power_level() // 200 + weight, 0)
    if ch.equipment[WearSlot.WIELD] is None and ch.equipment[WearSlot.OFFHAND] is None:
        perc += unarmed
    throws = ch.throws
    if perc + ch.aff_abils.cha >= needed and multithrow and vict.current_power_level() > 1 and throws >= 1:
        CmdThrow.run(ch, argument)
        ch.throws = ch.throws - 1 if throws > 1 else -1
    else:
        ch.throws = 0
    ch.wait = PULSE_3SEC


def throw_object(g: GameWorld, ch: Character, argument: str, obj: Object, vict: Character, how: str) -> None:
    weight = obj.weight
    here = ch.in_room

    if ch.current_stamina() < ch.effective_maximum_power_level() // 200 + weight:
        ch.send("You do not have enough stamina to do it...\r\n")
        return
    if has_flag(obj, ExtraFlag.BROKEN):
        ch.send("That is broken and useless to throw!\r\n")
        return
    if weight + room_get_gravity(g, here) > ch.maximum_carry_weight():
        ch.send("The gravity has made that too heavy for you to throw!\r\n")
        return
    penalty = 0
    chance = axion_dice(g, 0) + axion_dice(g, 0)
    multithrow = True
    handle_cooldown(g, ch, 5)
    ch.improve_skill(Skill.THROW, 0)

    damage = int(
        (weight // 3 * ch.aff_abils.str * (ch.aff_abils.cha // 3)) + (ch.effective_maximum_power_level() * 0.01)
    )
    damage = int(damage + (damage * 0.01) * (room_get_gravity(g, here) // 4))
    if ch.preference == FightPreference.THROWING:
        chance = int(chance - chance * 0.25)
    level = 1  # quirk: one of no level counts as level 1 below, though it gets no share for it here
    for i in range(5):
        if has_flag(obj, THROW_LEVEL_FLAGS[i]):
            damage = int(damage + damage * THROW_LEVEL_SHARE[i])
            level = i + 1
            break
    kind = thrown_kind(obj)
    if kind == THROWN_BLASTING:
        damage = int(
            (weight * ch.aff_abils.str) * (ch.aff_abils.cha // 3) + (ch.effective_maximum_power_level() * 0.01)
        )
        damage += room_get_gravity(g, here) * (room_get_gravity(g, here) // 2)
    odam = throw_wear(g, obj)
    if not has_flag(obj, ExtraFlag.THROW):
        penalty = 15
        multithrow = False
        damage = int(damage * 0.45)
    else:
        odam = rand_number(g, 0, 1)
        damage = int(damage + ch.aff_abils.str * ((ch.current_power_level() * 0.00012) + rand_number(g, 1, 20)))
        damage = int(damage + level * (damage * 0.1))
    damage += THROW_LEVEL_BONUS[level - 1]
    if kind not in (THROWN_THING, THROWN_BLASTING) and odam > 1:
        odam = 1

    perc = ch.skill_for_attempt(Skill.THROW)
    perc2 = vict.skill_for_attempt(Skill.DODGE)
    prob = axion_dice(g, penalty)
    if how:
        if not str_eq_nocase(how, "1") and not str_eq_nocase(how, "single"):
            ch.send(
                "Syntax: throw (obj | character) (target) <-- This will multithrow if able\nSyntax: throw (obj) (target) (1 | single) <-- This will not multi throw)\r\n"
            )
            return
        multithrow = False

    if not tech_handle_zanzoken(g, ch, vict, "$p"):
        ch.combo = None
        ch.combhits = 0
        stcost = ch.effective_maximum_power_level() // 200 + weight  # (an int in the C++)
        set_flag(vict, AffFlag.ZANZOKEN, False)
        ch.pay_points(0, stcost // 2)
        vict.pay_points(0, vict.effective_maximum_power_level() // 200)
        obj.leave()
        obj_to_room(g, obj, vict.in_room)
        return

    if perc - perc2 // 10 < prob:
        if has_flag(obj, ExtraFlag.ICE) and vict.race is Race.DEMON:
            act_triple_vict_last(g, THROWN_MELTS, ch, obj, vict)
            ch.lose_stamina(ch.effective_maximum_power_level() // 100 + weight, 0)
            obj.extract()
            return
        act_triple_vict_last(g, THROWN_DODGED if perc2 > 0 else THROWN_MISSES, ch, obj, vict)
        ch.lose_stamina(ch.effective_maximum_power_level() // 100 + weight, 0)
        if not has_flag(obj, ExtraFlag.UNBREAKABLE):
            obj.value[VAL_ALL_HEALTH] = obj.value[VAL_ALL_HEALTH] - odam // 2
        ch.note_attack(AttackKind.THROW)
        hurt(g, 0, 0, ch, vict, None, 0, DamageSort.PHYSICAL)
        obj.leave()
        obj_to_room(g, obj, vict.in_room)
        throw_follow_up(g, ch, argument, vict, weight, perc, 20, chance + penalty, multithrow)
        return

    if not ch.is_npc() and has_flag(ch, PrefFlag.ENERGIZE) and ch.current_ki() >= ch.maximum_ki() * 0.02:
        damage = int(damage + damage * (0.0016 * ch.skill(Skill.ENERGIZE_THROWING)))
        act_triple_vict_last(g, THROWN_ENERGIZED, ch, obj, vict)
        if ch.maximum_ki() * 0.02 > 0:
            ch.lose_ki(int(ch.maximum_ki() * 0.02), 0)
        else:
            ch.lose_ki(1, 0)
        ch.improve_skill(Skill.ENERGIZE_THROWING, 0)
    else:
        act_triple_vict_last(g, THROWN[kind], ch, obj, vict)
    if not has_flag(obj, ExtraFlag.UNBREAKABLE):
        obj.value[VAL_ALL_HEALTH] = obj.value[VAL_ALL_HEALTH] - odam
    ch.note_attack(AttackKind.THROW)
    # quirk: the wear counts twice here
    if obj.value[VAL_ALL_HEALTH] - odam <= 0 and not has_flag(obj, ExtraFlag.UNBREAKABLE):
        act_triple_vict_last(g, THROWN_BREAKS, ch, obj, vict)
        toggle_flag(obj, ExtraFlag.BROKEN)
    elif ch.aff_abils.dex >= axion_dice(g, 0):
        act_triple(
            g,
            THROWN_METAL
            if vict.race is Race.ANDROID or vict.race is Race.MECHANICAL
            else (THROWN_GOO if vict.race is Race.MAJIN else THROWN_BLOOD),
            ch,
            None,
            vict,
        )
        if has_flag(obj, ExtraFlag.ICE) and vict.race is not Race.ANDROID and vict.race is not Race.ICER:
            vict.lose_stamina(int((vict.maximum_stamina() * 0.005) + weight), 0)
            act(g, "@mYou lose some stamina to the @ccold@m!@n", True, ch, None, vict, act_target(act_to.vict))
            act(g, "@C$N@m loses some stamina to the @ccold@m!@n", True, ch, None, vict, act_target(act_to.actor))
            act(g, "@C$N@m loses some stamina to the @ccold@m!@n", True, ch, None, vict, act_target(act_to.notvict))
        damage = int(damage * calc_critical(g, ch, 0))
    if has_flag(obj, ExtraFlag.HOT) and vict.race is not Race.DEMON and not vict.has_bonus(BonusTrait.FIREPROOF):
        act_triple(g, THROWN_BURNS, ch, None, vict)
        set_flag(vict, AffFlag.BURNED, True)
        damage = int(damage + damage * 0.4)
    if ch.preference == FightPreference.KI:
        damage = int(damage - damage * 0.20)
    if obj_get_vnum(g, obj) in (obj_vnum(5899), obj_vnum(5898)):
        damage = int(damage * 0.35)
    hurt(g, 0, 0, ch, vict, None, damage, DamageSort.PHYSICAL)
    obj.leave()
    obj_to_room(g, obj, vict.in_room)
    throw_follow_up(g, ch, argument, vict, weight, perc, 12, chance + penalty, multithrow)


# Someone thrown at someone else: to_char, to_vict and to_room, as the thrower grabs (or the one thrown), then as the
# one thrown flies (or the target)
THROW_SLIPS = act_msgs(
    "@WYou try to grab @C$N@W and throw them, but they manage to dodge your attempt!@n",
    "@C$n@W tries to @RGRAB@W you and @RTHROW@W you, but you manage to dodge the attempt!@n",
    "@C$n@W tries to @RGRAB@W @c$N@W and @RTHROW@W $M, but $E manages to dodge the attempt!@n",
    True,
)
THROW_GRABS = act_msgs(
    "@WYou grab @C$N@W and spinning around quickly you throw $M!@n",
    "@C$n@W grabs YOU and spinning around quickly $e throws you!@n",
    "@C$n@W grabs @c$N@W and spinning around quickly $e throws $M!@n",
    True,
)
FLUNG_DODGED = act_msgs(
    "@WThrown through the air, YOU fly at @c$N@W, but $E manages to dodge and you manage recover your bearings a moment later!@n",
    "@WThrown through the air, @C$n@W flies at YOU, but you manage to dodge and @C$n@W recovers $s bearings a moment later!@n",
    "@WThrown through the air, @C$n@W flies at @c$N@W, but $E manages to dodge and @C$n@W recovers $s bearingsa moment later!@n",
    True,
)
FLUNG_MISSES = act_msgs(
    "@WThrown through the air, YOU fly at @c$N@W, but the throw is a miss! You manage recover your bearings a moment later!@n",
    "@WThrown through the air, @C$n@W flies at YOU, but the throw is a miss! @C$n@W recovers $s bearings a moment later!@n",
    "@WThrown through the air, @C$n@W flies at @c$N@W, but the throw is a miss! @C$n@W recovers $s bearingsa moment later!@n",
    True,
)
FLUNG_HITS = act_msgs(
    "@WThrown through the air, YOU fly at @c$N@W and smash into $M!@n",
    "@WThrown through the air, @C$n@W flies at YOU and smashes into YOU!@n",
    "@WThrown through the air, @C$n@W flies at @c$N@W and smashes into $M!@n",
    True,
)


def throw_banner(g: GameWorld, a: Character, b: Character, who: Character) -> None:
    """Names who is hurt next, to a and b, and to them"""
    act(g, "@W--@R$N@W--@n", True, a, None, who, act_target(act_to.actor))
    act(g, "@W--@R$N@W--@n", True, b, None, who, act_target(act_to.actor))
    act(g, "@W--@RYOU@W--@n", True, who, None, None, act_target(act_to.actor))


def throw_character(g: GameWorld, ch: Character, tch: Character, vict: Character) -> None:
    if tch is vict:
        ch.send("You can't throw someone at theirself.\r\n")
        return
    if not ch.can_kill(tch, None, 0):
        ch.send("The one you are throwing can't be harmed.\r\n")
        return
    grab = tch.speed() < ch.speed() and rand_number(g, 1, 106) < ch.skill(Skill.THROW)
    if ch.current_stamina() < ch.effective_maximum_power_level() // 100 + tch.pc_weight():
        ch.send("You do not have enough stamina to do it...\r\n")
        return
    if tch.pc_weight() + room_get_gravity(g, ch.in_room) > ch.maximum_carry_weight():
        ch.send("The gravity has made them too heavy for you to throw!\r\n")
        return
    if not grab:
        act_triple(g, THROW_SLIPS, ch, None, tch)
        hurt(g, 0, 0, ch, tch, None, 0, DamageSort.PHYSICAL)
        handle_cooldown(g, ch, 5)
        ch.lose_stamina(ch.effective_maximum_power_level() // 200 + tch.pc_weight(), 0)
        return
    handle_cooldown(g, ch, 5)
    ch.improve_skill(Skill.THROW, 0)
    damage = (tch.pc_weight() * ch.aff_abils.str) * (ch.aff_abils.cha // 3) + ch.effective_maximum_power_level() // 100
    damage += room_get_gravity(g, ch.in_room) * (room_get_gravity(g, ch.in_room) // 2)
    perc = ch.skill_for_attempt(Skill.THROW)
    perc2 = vict.skill_for_attempt(Skill.DODGE)
    prob = rand_number(g, 1, 106)
    hits = perc - perc2 // 10 >= prob

    act_triple(g, THROW_GRABS, ch, None, tch)
    act_triple(g, FLUNG_HITS if hits else (FLUNG_DODGED if perc2 > 0 else FLUNG_MISSES), tch, None, vict)
    if not hits:
        ch.lose_stamina(ch.effective_maximum_power_level() // 100 + tch.pc_weight(), 0)
    throw_banner(g, ch, tch, vict)
    hurt(g, 0, 0, ch, vict, None, damage if hits else 0, DamageSort.PHYSICAL)
    throw_banner(g, ch, vict, tch)
    hurt(g, 0, 0, ch, tch, None, damage if hits else 0, DamageSort.PHYSICAL)
    if not hits:
        return
    ch.lose_stamina(ch.effective_maximum_power_level() // 200 + tch.pc_weight(), 0)
    ch.wait = PULSE_3SEC


class CmdThrow(Command):
    """Throws something carried, or someone in the room, at someone"""

    names = (Name("throw", "thro"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        ch.throws = rand_number(g, 1, 3)  # (set by the interpreter before, for any "throw")
        arg, rest = take_word(argument)
        arg2, rest = take_arg(rest)
        arg3, _ = take_arg(rest)

        if ch.is_playing_song():
            return
        if not arg:
            ch.send("Throw what?\r\n")
            return
        if ch.is_sparring():
            ch.send("You can not spar with throw.\r\n")
            return
        obj = get_obj_in_list_vis(g, ch, search_target(arg), ch.carrying)
        tch = None if obj is not None else get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)
        if obj is None and tch is None:
            ch.send("You do not have that object or character to throw!\r\n")
            return
        vict = get_char_vis(g, ch, search_target(arg2), FindFlag.CHAR_ROOM)
        if vict is None:
            foe = ch.fighting
            if foe is None or foe.in_room != ch.in_room:
                ch.send("Who do you want to target?\r\n")
                return
            vict = foe
        if vict.current_power_level() <= 1 or not ch.can_kill(vict, None, 1):
            return
        if handle_defender(g, vict, ch):
            vict = nn(vict.defender)

        if obj is not None:
            throw_object(g, ch, argument, obj, vict, arg3)
        else:
            throw_character(g, ch, nn(tch), vict)


def selfd_calms(g: GameWorld, ch: Character) -> None:
    act(
        g,
        "@wYour body slowly stops flashing. Steam rises from your skin as you slowly let off the energy you built up in a safe manner.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@w$n's body slowly stops flashing. Steam rises from $s skin as $e slowly lets off the energy $e built up in a safe manner.@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )


def selfd_blast(g: GameWorld, ch: Character, wide: bool) -> int:
    """The blast: the charge, 60% of the base PL and the base ST (half again for a wide one), all spent"""
    dmg = ch.charge

    ch.charge = 0
    dmg = int(dmg + ch.basepl * 0.6)
    dmg += ch.basest
    if wide:
        dmg = int(dmg * 1.5)
    ch.lose_health_percent(1, 1)
    ch.set_suppressed(0)
    ch.suppression = 0
    return dmg


def selfd_learns(g: GameWorld, ch: Character) -> None:
    """Each self destruct teaches it: quirk: it becomes the skill and a roll, unless twice the skill and the roll is
    more than 100, when it becomes 100"""
    num = rand_number(g, 10, 20) + ch.skill(Skill.SELF_DESTRUCT)
    ch.set_skill_base(Skill.SELF_DESTRUCT, num if ch.skill(Skill.SELF_DESTRUCT) + num <= 100 else 100)


SELFD_ON_ONE = act_msgs(
    "@RYou EXPLODE! The explosion concentrates on @r$N@R, engulfing $M in a sphere of deadly energy!@n",
    "@R$n EXPLODES! The explosion concentrates on YOU, engulfing your body in a sphere of deadly energy!@n",
    "@R$n EXPLODES! The explosion concentrates on @r$N@R, engulfing $M in a sphere of deadly energy!@n",
    True,
)
SELFD_CAUGHT = act_msgs(
    "@r$N@R is caught in the explosion!@n",
    "@RYou are caught in the explosion!@n",
    "@r$N@R is caught in the explosion!@n",
    True,
)


class CmdSelfdestruct(Command):
    """The first time, starts to glow; the next, calms down, unless primed (player_flag::selfd2), when it explodes on
    whoever is grappled, or else on everyone around"""

    names = (Name("selfdestruct", "selfdest"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if ch.in_arena():
            ch.send("You can not use self destruct in the arena.\r\n")
            return
        if has_flag(ch, AffFlag.SPIRIT):
            ch.send("You are already dead!\r\n")
            return
        if ch.total_level() < 9:
            ch.send("You can't self destruct while protected by the newbie shield!\r\n")
            return
        if ch.con_sdcooldown > 0:
            ch.send("Your body is still recovering from the last self destruct!\r\n")
            return
        if not ch.skill(Skill.SELF_DESTRUCT):
            ch.set_skill_base(Skill.SELF_DESTRUCT, rand_number(g, 10, 20))

        if not has_flag(ch, PlayerFlag.SELFD):
            act(
                g,
                "@RYour body starts to glow @wwhite@R and flash. The flashes start out slowly but steadilly increase in speed. Your aura begins to burn around your body at the same time in a violent fashion!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@R$n's body starts to glow @wwhite@R and flash. The flashes start out slowly but steadilly increase in speed. $n's aura begins to burn around $s body at the same time in a violent fashion!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            set_flag(ch, PlayerFlag.SELFD, True)
            return
        if not has_flag(ch, PlayerFlag.SELFD2):
            selfd_calms(g, ch)
            set_flag(ch, PlayerFlag.SELFD, False)
            return
        held = ch.grappling
        if held is not None and not ch.can_kill(held, None, 3):
            selfd_calms(g, ch)
            ch.send("You can't kill them, the immortals won't allow it!\r\n")
            set_flag(ch, PlayerFlag.SELFD, False)
            return

        if held is not None:
            dmg = selfd_blast(g, ch, False)
            act_triple(g, SELFD_ON_ONE, ch, None, held)
            hurt(g, 0, 0, ch, held, None, dmg, DamageSort.KI)
            set_flag(ch, PlayerFlag.SELFD, False)
            set_flag(ch, PlayerFlag.SELFD2, False)
            if has_flag(ch, PlayerFlag.IMMORTAL):
                ch.con_sdcooldown = 600
            if (ch.race is Race.MAJIN or ch.race is Race.BIO) and ch.life > 0.5:
                ch.lose_life_force_percent(2, -1)
                set_flag(ch, PlayerFlag.GOOP, True)
                ch.gooptime = 70
            else:
                die(g, ch, None)
            selfd_learns(g, ch)
            return

        dmg = selfd_blast(g, ch, True)
        act(
            g,
            "@RYou EXPLODE! The explosion expands outward burning up all surroundings for a large distance. The explosion takes on the shape of a large energy dome with you at its center!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@R$n EXPLODES! The explosion expands outward burning up all surroundings for a large distance. The explosion takes on the shape of a large energy dome with $n at its center!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        for vict in room_people(g, ch.in_room):
            if vict is ch or not ch.can_kill(vict, None, 3) or has_flag(vict, MobFlag.NOKILL):
                continue
            act_triple(g, SELFD_CAUGHT, ch, None, vict)
            hurt(g, 0, 0, ch, vict, None, dmg, DamageSort.KI)
        if has_flag(ch, PlayerFlag.IMMORTAL):
            ch.con_sdcooldown = 600
        die(g, ch, None)  # quirk: before the flags are cleared, unlike above
        set_flag(ch, PlayerFlag.SELFD, False)
        set_flag(ch, PlayerFlag.SELFD2, False)
        selfd_learns(g, ch)


class CmdWaterrazor(Command):
    names = (Name("waterrazor", "waterraz"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_ki_attack(g, ch, argument, WATER_RAZOR)


class CmdWaterspikes(Command):
    names = (Name("waterspikes", "waterspik"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_ki_attack(g, ch, argument, WATER_SPIKES)


class CmdKoteiru(Command):
    names = ("koteiru",)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_ki_attack(g, ch, argument, KOTEIRU)


class CmdHspiral(Command):
    names = (Name("hspiral", "hspira"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_ki_attack(g, ch, argument, HELL_SPIRAL)


class CmdStarbreaker(Command):
    names = (Name("starbreaker", "starbr"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_ki_attack(g, ch, argument, STAR_BREAKER)


class CmdSpiral(Command):
    names = ("spiral",)
    priority = 10
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)

        if not ch.can_bear_gravity() or not ch.check_skill(Skill.SPIRAL_COMET) or not ch.limbs_usable(0):
            return
        if not arg and ch.fighting is None:
            ch.send("Direct it at who?\r\n")
            return
        if not ch.has_points_for(int(ch.maximum_ki() * 0.5), 0):
            return
        skill = ch.skill_for_attempt(Skill.SPIRAL_COMET)

        vict = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)
        if vict is None and (vict := ch.fighting) is None:
            ch.send("Nothing around here by that name.")
            return
        if not ch.can_kill(vict, None, 3):
            return
        if handle_defender(g, vict, ch):
            vict = nn(vict.defender)

        set_flag(ch, PlayerFlag.SPIRAL, True)
        ch.improve_skill(Skill.SPIRAL_COMET, 0)
        act(
            g,
            "@mFlying to a spot above your intended target you begin to move so fast all that can be seen of you are trails of color. You focus your movements into a vortex and prepare to attack!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@w$n@m flies to a spot above and begins to move so fast all that can be seen of $m are trails of color. Suddenly $e focuses $s movements into a spinning vortex and you lose track of $s movements entirely!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        handle_spiral(g, ch, vict, skill, True)
        handle_cooldown(g, ch, 8)
