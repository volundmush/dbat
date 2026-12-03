"""The special strikes, as libs/dbat/src/commands/offense/melee_special.cpp."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.combat.kinds import AttackKind, DamageSort, HitSpot
from dbat.commands.base import Command, Name
from dbat.commands.offense.ki_attack import KiAttack, ki_attack, ki_shot
from dbat.commands.offense.strike import Strike, strike_attack, strike_needs, strike_shot
from dbat.consts import (
    AffFlag,
    BonusTrait,
    FindFlag,
    MobFlag,
    Mutation,
    Position,
    RoomFlag,
    Sector,
    act_to,
)
from dbat.entities import Character
from dbat.entities.character_utils import (
    handle_speed,
)
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import (
    room_contents_slot,
    room_get_dmg,
    room_get_geffect,
    room_of,
    room_sect,
    room_set_dmg,
    room_set_geffect,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, id_list, room_vnum
from dbat.systems.combat import (
    calc_critical,
    check_def,
    dam_eq_loc,
    damtype,
    handle_cooldown,
    handle_defender,
    handle_defense,
    handle_knockdown,
    handle_parry,
    hurt,
    roll_accuracy,
    roll_hitloc,
)
from dbat.systems.fight import impact_sound
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, search_target
from dbat.systems.techniques import (
    tech_handle_crashdown,
    tech_handle_fireshield,
    tech_handle_posmodifier,
    tech_handle_zanzoken,
)
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["CmdBite", "CmdHeeldrop", "CmdRogafufuken", "CmdSlam", "CmdTailwhip"]


def heeldrop_cooldown(s: strike_shot) -> int:
    return 7 if s.ch.sensei is Sensei.PICCOLO and s.ch.skill_base(Skill.FIGHTING_ARTS) >= 75 else 9


def heeldrop_defense(s: strike_shot) -> tuple[int, int, int]:
    # (level, lo, hi): the least and most a mob rolls, by the attacker's level. quirk: there was a second, unreachable, entry for 40
    mobs = (
        (10, 20, 40),
        (20, 20, 60),
        (30, 20, 70),
        (40, 30, 70),
        (60, 40, 80),
        (70, 50, 80),
        (80, 50, 90),
        (90, 60, 90),
        (100, 70, 100),
    )
    pry = blk = dge = 0
    if not nn(s.vict).is_npc():
        pry = handle_parry(s.g, nn(s.vict))
        blk = nn(s.vict).skill(Skill.BLOCK)
        dge = nn(s.vict).skill(Skill.DODGE)
        return pry, blk, dge
    for level, lo, hi in mobs:
        if s.ch.total_level() > level:
            continue
        if nn(s.vict).is_humanoid():
            pry = rand_number(s.g, lo, hi)
            blk = rand_number(s.g, lo, hi)
        dge = rand_number(s.g, lo, hi)
        return pry, blk, dge
    return pry, blk, dge


def heeldrop_crashdown(s: strike_shot, where: int) -> None:
    if where == 1 or where == 2:
        tech_handle_crashdown(s.g, s.ch, nn(s.vict))


def slam_cooldown(s: strike_shot) -> int:
    return 7 if s.ch.sensei is Sensei.BARDOCK and s.ch.skill_base(Skill.FIGHTING_ARTS) >= 75 else 9


# What the room shows of an impact: (to_char, to_room if not to_char); an empty one is nothing
def show(s: strike_shot, sc: tuple[str, str]) -> None:
    act(s.g, sc[0], True, s.ch, None, nn(s.vict), act_target(act_to.actor))
    act(s.g, sc[1] or sc[0], True, s.ch, None, nn(s.vict), act_target(act_to.room))


def slam_crater(s: strike_shot, where: int) -> None:
    outdoors = (
        ("Debris is thrown into the air and showers down thunderously!", ""),
        ("Lava leaks up through cracks in the crater!", ""),
        ("A cloud of dust envelopes the entire area!", ""),
        ("The surrounding area roars and shudders from the impact!", ""),
        ("The ground shatters apart from the stress of the impact!", ""),
        ("", ""), ("", ""), ("", ""),
    )  # fmt: skip
    underwater = (
        ("The water churns violently!", ""),
        ("Large bubbles rise from the movement!", ""),
        ("The water collapses in on the hole created!", "The water collapses in on the hole create!"),
    )
    water = (
        ("A huge column of water erupts from the impact!", ""),
        ("The impact briefly causes a swirling vortex of water!", ""),
        ("A huge depression forms in the water and erupts into a wave from the impact!", ""),
    )
    inside = (
        ("Debris is thrown into the air and showers down thunderously!", ""),
        ("The structure of the surrounding room cracks and quakes from the impact!", ""),
        ("Parts of the ceiling collapse, crushing into the floor!", ""),
        ("The surrounding area roars and shudders from the impact!", ""),
        ("The ground shatters apart from the stress of the impact!", ""),
        ("The walls of the surrounding room crack in the same instant!", ""),
        ("", ""), ("", ""),
    )  # fmt: skip
    g = s.g
    vict = nn(s.vict)

    def here() -> room_vnum | None:
        return vict.in_room

    def sect() -> Sector:
        return room_sect(g, here())

    if where != 2:
        return
    if not has_flag(vict, AffFlag.KNOCKED) and (
        rand_number(g, 1, 4) >= 3
        and (vict.current_power_level() > s.ch.current_power_level() // 5)
        and not has_flag(vict, AffFlag.SANCTUARY)
    ):
        act_triple(
            g,
            act_msgs("@C$N@W is knocked out!@n", "@WYou are knocked out!@n", "@C$N@W is knocked out!@n", True),
            s.ch,
            None,
            vict,
        )
        vict.knock_out()
    elif (vict.position == Position.STANDING or vict.position == Position.FIGHTING) and not has_flag(
        vict, AffFlag.KNOCKED
    ):
        vict.position = Position.SITTING
    if room_get_dmg(g, here()) > 95 or has_flag(room_of(g, here()), RoomFlag.SPACE):
        return
    act_triple(
        g,
        act_msgs(
            "@W$N@W slams into the ground forming a large crater with $S body!@n",
            "@WYou slam into the ground forming a large crater with your body!@n",
            "@W$N@W slams into the ground forming a large crater with $S body!@n",
            True,
        ),
        s.ch,
        None,
        vict,
    )
    if sect() != Sector.INSIDE and sect() != Sector.UNDERWATER and sect() != Sector.SHALLOWS and sect() != Sector.WATER:
        impact_sound(g, s.ch, "@wA loud roar is heard nearby!@n\r\n")
        roll = rand_number(g, 1, 8)
        if roll != 2:
            show(s, outdoors[roll - 1])
        elif rand_number(g, 1, 4) == 4 and room_get_geffect(g, here()) == 0:
            room_set_geffect(g, here(), 1)
            show(s, outdoors[1])
    if sect() == Sector.UNDERWATER:
        show(s, underwater[rand_number(g, 1, 3) - 1])
    if sect() == Sector.SHALLOWS or sect() == Sector.WATER:
        show(s, water[rand_number(g, 1, 3) - 1])
    if sect() == Sector.INSIDE:
        impact_sound(g, s.ch, "@wA loud roar is heard nearby!@n\r\n")
        show(s, inside[rand_number(g, 1, 8) - 1])
    room_set_dmg(g, here(), room_get_dmg(g, here()) + 5)


def tailwhip_knockdown(s: strike_shot, where: int) -> None:
    if (
        where <= 3
        and not has_flag(nn(s.vict), AffFlag.FLYING)
        and nn(s.vict).position == Position.STANDING
        and rand_number(s.g, 1, 8) >= (6 if where == 2 else 7)
    ):
        handle_knockdown(s.g, nn(s.vict))


def rogafufuken_counterblow(s: ki_shot) -> None:
    g = s.g
    nn(s.vict).improve_skill(Skill.PARRY, 0)
    s.ch.pay_points(0, nn(s.vict).effective_maximum_power_level() // 300)
    nn(s.vict).pay_points(0, nn(s.vict).effective_maximum_power_level() // 500)
    s.dmg = damtype(g, nn(s.vict), AttackKind.COUNTER, s.skill, s.attperc)
    s.dmg = int(s.dmg * calc_critical(g, s.ch, 1))
    hurt(g, 0, 0, nn(s.vict), s.ch, None, s.dmg, DamageSort.COUNTER)


def rogafufuken_fireshield(s: ki_shot) -> None:
    tech_handle_fireshield(s.g, s.ch, nn(s.vict), "hands and feet")


HEELDROP = strike_attack(
    skill=Skill.HEELDROP,
    name="Heeldrop",
    kind=AttackKind.HEELDROP,
    stamina_share=90,
    improve_mode=1,
    needs=strike_needs.nothing,
    not_while_singing=True,
    skill_before_grav=True,
    parry_crit=0,
    limb_hurt=180,
    leg_flag=1,
    fireshield="leg",
    parry=act_msgs(
        "@C$N@W parries your heeldrop with a punch of $S own!@n",
        "@WYou parry @C$n's@W heeldrop with a punch of your own!@n",
        "@C$N@W parries @c$n's@W heeldrop with a punch of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks your heeldrop!@n",
        "@WYou move quickly and block @C$n's@W heeldrop!@n",
        "@C$N@W moves quickly and blocks @c$n's@W heeldrop!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your heeldrop!@n",
        "@WYou dodge @C$n's@W heeldrop!@n",
        "@C$N@W manages to dodge @c$n's@W heeldrop!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your heeldrop misses!@n",
        "@C$n@W moves to heeldrop you, but misses!@n",
        "@c$n@W moves to heeldrop @C$N@W, but somehow misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your heeldrop misses!@n",
        "@C$n@W moves to heeldrop you, but misses!@n",
        "@c$n@W moves to heeldrop @C$N@W, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou disappear, appearing above @C$N@W you spin and heeldrop $M in the face!@n",
            "@C$n@W disappears, only to appear above you, spinning quickly and heeldropping you in the face!@n",
            "@c$n@W disappears, only to appear above @C$N@W, spinning quickly and heeldropping $M in the face!@n",
            True,
        ),
        act_msgs(
            "@WYou disappear, reappearing in front of @C$N@W, you flip upside down and slam your heel into the top of $S head!@n",
            "@C$n@W disappears, reappearing in front of you, $e flips upside down and slams $s heel into the top of your head!@n",
            "@c$n@W disappears, reappearing in front of @C$N@W, $e flips upside down and slams $s heel into the top of @C$N@W's head!@n",
            True,
        ),
        act_msgs(
            "@WYou fly at @C$N@W, heeldropping $S gut as you fly!@n",
            "@C$n@W flies at you, heeldropping your gut as $e flies!@n",
            "@c$n@W flies at @C$N@W, heeldropping $S gut as $e flies!@n",
            True,
        ),
        act_msgs(
            "@WYou heeldrop @C$N@W, hitting $M in the arm!@n",
            "@C$n@W heeldrops you, hitting you in the arm!@n",
            "@c$n@W heeldrops @C$N@W, hitting $M in the arm!@n",
            True,
        ),
        act_msgs(
            "@WYou heeldrop @C$N's@W leg!@n", "@C$n@W heeldrops your leg!@n", "@c$n@W heeldrops @C$N's@W leg!@n", True
        ),
    ),
    obj_to_char="@WYou heeldrop $p@W as hard as you can!@n",
    obj_to_room="@C$n@W heeldrops $p@W extremely hard!@n",
    obj_hide=True,
    cooldown_for=heeldrop_cooldown,
    defend=heeldrop_defense,
    on_spot=heeldrop_crashdown,
)

SLAM = strike_attack(
    skill=Skill.SLAM,
    name="slam",
    kind=AttackKind.SLAM,
    stamina_share=100,
    improve_mode=1,
    limb_hurt=195,
    leg_flag=1,
    fireshield="hands",
    parry=act_msgs(
        "@C$N@W parries your slam with a punch of $S own!@n",
        "@WYou parry @C$n's@W slam with a punch of your own!@n",
        "@C$N@W parries @c$n's@W slam with a punch of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks your slam!@n",
        "@WYou move quickly and block @C$n's@W slam!@n",
        "@C$N@W moves quickly and blocks @c$n's@W slam!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your slam!@n",
        "@WYou dodge @C$n's@W slam!@n",
        "@C$N@W manages to dodge @c$n's@W slam!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your slam misses!@n",
        "@C$n@W moves to slam you with both $s fists, but misses!@n",
        "@c$n@W moves to slam @C$N@W with both $s fists, but somehow misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your slam misses!@n",
        "@C$n@W moves to slam you with both $s fists, but misses!@n",
        "@c$n@W moves to slam @C$N@W with both $s fists, but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou disappear, appearing above @C$N@W and slam a double fisted blow into $M!@n",
            "@C$n@W disappears, only to appear above you, slamming a double fisted blow into you!@n",
            "@c$n@W disappears, only to appear above @C$N@W, slamming a double fisted blow into $M!@n",
            True,
        ),
        act_msgs(
            "@WYou disappear, reappearing in front of @C$N@W, you grab $M! Spinning you send $M flying into the ground!@n",
            "@C$n@W disappears, reappearing in front of you, and $e grabs you! Spinning quickly $e sends you flying into the ground!@n",
            "@c$n@W disappears, reappearing in front of @C$N@W, and grabs $M! Spinning quickly $e sends $M flying into the ground!@n",
            True,
        ),
        act_msgs(
            "@WYou fly at @C$N@W, slamming both your fists into $S gut as you fly!@n",
            "@C$n@W flies at you, slamming both $s fists into your gut as $e flies!@n",
            "@c$n@W flies at @C$N@W, slamming both $s fists into $S gut as $e flies!@n",
            True,
        ),
        act_msgs(
            "@WYou slam both your fists into @C$N@W, hitting $M in the arm!@n",
            "@C$n@W slams both $s fists into you, hitting you in the arm!@n",
            "@c$n@W slams both $s fists into @C$N@W, hitting $M in the arm!@n",
            True,
        ),
        act_msgs(
            "@WYou slam both your fists into @C$N's@W leg!@n",
            "@C$n@W slams both $s fists into your leg!@n",
            "@c$n@W slams both $s fists into @C$N's@W leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou slam $p@W as hard as you can!@n",
    obj_to_room="@C$n@W slams $p@W extremely hard!@n",
    obj_hide=True,
    cooldown_for=slam_cooldown,
    before_damage=slam_crater,
)

TAILWHIP = strike_attack(
    skill=Skill.TAILWHIP,
    name="tailwhip",
    kind=AttackKind.TAILWHIP,
    cooldown=7,
    stamina_share=120,
    improve_mode=1,
    needs=strike_needs.tail,
    not_while_singing=True,
    keeps_combo=True,
    block_kind=AttackKind.KNEE,
    limb_hurt=195,
    leg_flag=1,
    fireshield="tail",
    parry=act_msgs(
        "@C$N@W parries your tailwhip with a punch of $S own!@n",
        "@WYou parry @C$n's@W tailwhip with a punch of your own!@n",
        "@C$N@W parries @c$n's@W tailwhip with a punch of $S own!@n",
        True,
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks your tailwhip!@n",
        "@WYou move quickly and block @C$n's@W tailwhip!@n",
        "@C$N@W moves quickly and blocks @c$n's@W tailwhip!@n",
        True,
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your tailwhip!@n",
        "@WYou dodge @C$n's@W tailwhip!@n",
        "@C$N@W manages to dodge @c$n's@W tailwhip!@n",
        True,
    ),
    miss=act_msgs(
        "@WYou can't believe it but your tailwhip misses!@n",
        "@C$n@W throws a tailwhip at you but somehow misses!@n",
        "@c$n@W throws a tailwhip at @C$N@W but somehow misses!@n",
        True,
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your tailwhip misses!@n",
        "@C$n@W throws a tailwhip at you but somehow misses!@n",
        "@c$n@W throws a tailwhip at @C$N@W but somehow misses!@n",
        True,
    ),
    hits=(
        act_msgs(
            "@WYou spin to swing your tail and slam it into @c$N@W's body!@n",
            "@C$n@W spins to swing $s tail and slams it into YOUR body!@n",
            "@C$n@W spins to swing $s tail and slams it into @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou flip forward and slam your tail into the top of @c$N@W's head brutally!@n",
            "@C$n@W flips forward and slams $s tail into the top of YOUR head brutally!@n",
            "@C$n@W flips forward and slams $s tail into the top of @c$N@W's head brutally!@n",
            True,
        ),
        act_msgs(
            "@WYou swing your tail and manage to slam it into @c$N@W's gut!@n",
            "@C$n@W swings $s tail and manages to slam it into YOUR gut!@n",
            "@C$n@W swings $s tail and manages to slam it into @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou swing your tail and manage to slam it into @c$N@W's arm!@n",
            "@C$n@W swings $s tail and manages to slam it into YOUR arm!@n",
            "@C$n@W swings $s tail and manages to slam it into @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou swing your tail and manage to slam it into @c$N@W's leg!@n",
            "@C$n@W swings $s tail and manages to slam it into YOUR leg!@n",
            "@C$n@W swings $s tail and manages to slam it into @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou tailwhip $p@W as hard as you can!@n",
    obj_to_room="@C$n@W tailwhips $p@W extremely hard!@n",
    obj_hide=True,
    on_spot=tailwhip_knockdown,
)

ROGAFUFUKEN = ki_attack(
    skill=Skill.ROGAFUFUKEN,
    name="Rogafufuken",
    kind=AttackKind.ROGAFUFUKEN,
    attperc=0.05,
    minimum=0.01,
    cooldown=7,
    stamina_share=50,
    ki_accuracy=False,
    limb_hurt=170,
    dodge_scatters=False,
    parry=act_msgs(
        "@C$N@W parries your rogafufuken with a punch of $s own!@n",
        "@WYou parry @C$n's@W rogafufuken with a punch of your own!@n",
        "@C$N@W parries @c$n's@W rogafufuken with a punch of $s own!@n",
    ),
    block=act_msgs(
        "@C$N@W moves quickly and blocks your rogafufuken!@n",
        "@WYou move quickly and block @C$n's@W rogafufuken!@n",
        "@C$N@W moves quickly and blocks @c$n's@W rogafufuken!@n",
    ),
    dodge=act_msgs(
        "@C$N@W manages to dodge your rogafufuken!@n",
        "@WYou dodge @C$n's@W rogafufuken!@n",
        "@C$N@W manages to dodge @c$n's@W rogafufuken!@n",
    ),
    miss=act_msgs(
        "@WYou can't believe it but your rogafufuken misses!@n",
        "@C$n@W fires a rogafufuken at you, but misses!@n ",
        "@c$n@W fires a rogafufuken at @C$N@W, but somehow misses!@n ",
    ),
    miss_spent=act_msgs(
        "@WYou can't believe it but your rogafufuken misses!@n",
        "@C$n@W fires a rogafufuken at you, but misses!@n",
        "@c$n@W fires a rogafufuken at @C$N@W, but somehow misses!@n",
    ),
    hits=(
        act_msgs(
            "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You unleash a flurry of hand strikes on @c$N@W's body!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on YOUR body!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on @c$N@W's body!@n",
            True,
        ),
        act_msgs(
            "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You unleash a flurry of hand strikes on @c$N@W's face!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on YOUR face!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on @c$N@W's face!@n",
            True,
        ),
        act_msgs(
            "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You unleash a flurry of hand strikes on @c$N@W's gut!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on YOUR gut!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on @c$N@W's gut!@n",
            True,
        ),
        act_msgs(
            "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You unleash a flurry of hand strikes on @c$N@W's arm!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on YOUR arm!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on @c$N@W's arm!@n",
            True,
        ),
        act_msgs(
            "@WYou pour your charged energy into your hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as you leap towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. You unleash a flurry of hand strikes on @c$N@W's leg!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards YOU while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on YOUR leg!@n",
            "@C$n@W pours $s charged energy into $s hands and feet. A @rr@Re@wd@W glow trails behind the movements of either as $e leaps towards @c$N@W while yelling '@cW@Co@Wl@wf @DFang @rFist@W!'. $e unleashes a flurry of hand strikes on @c$N@W's leg!@n",
            True,
        ),
    ),
    obj_to_char="@WYou fire a rogafufuken at $p@W!@n",
    obj_to_room="@C$n@W fires a rogafufuken at $p@W!@n",
    on_parry=rogafufuken_counterblow,
    after_hit=rogafufuken_fireshield,
)

# Where a bite lands, by roll_hitloc(): (the messages, calc_critical()'s argument, the spot)
BITES = (
    (
        act_msgs("@WYou bite @C$N's@W face!@n", "@C$n@W bites your face!@n", "@c$n@W bites into $N's face!@n", True),
        2,
        HitSpot.HEAD,
    ),
    (act_msgs("@WYou bite @C$N@W!@n", "@C$n@W bites you!@n", "@C$n@W bites @c$N@W!@n", True), 0, HitSpot.BODY),
    (
        act_msgs(
            "@WYou bite @C$N's@W body!@n",
            "@C$n@W bites you on the body, sending blood flying!@n",
            "@C$n@W bites @c$N@W on the body, sending blood flying!@n",
            True,
        ),
        2,
        HitSpot.BODY,
    ),
    (
        act_msgs(
            "@WYou bite @C$N's@W arm!@n", "@C$n@W bites you on the arm!@n", "@C$n@W bites @c$N@W on the arm!@n", True
        ),
        1,
        HitSpot.ARM,
    ),
    (
        act_msgs(
            "@WYou bite @C$N's@W leg!@n", "@C$n@W bites into your leg!@n", "@c$n@W bites into @c$N's@W leg!@n", True
        ),
        1,
        HitSpot.LEG,
    ),
)


def bite_victim(g: GameWorld, ch: Character, vict: Character, skill: int, stcost: int) -> None:
    pry = 2
    dge = 2
    blk = 2
    dmg = 0
    if not ch.can_kill(vict, None, 0):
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
    if not tech_handle_zanzoken(g, ch, vict, "bite"):
        ch.pay_points(0, stcost // 2)
        vict.pay_points(0, vict.effective_maximum_power_level() // 200)
        return
    if prob < perc - 20:
        if vict.current_stamina() <= 0:
            act_triple(
                g,
                act_msgs(
                    "",
                    "@C$n@W moves to bite you, but misses!@n",
                    "@c$n@W moves to bite @C$N@W, but somehow misses!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            ch.pay_points(0, stcost // 2)
            hurt(g, 0, 0, ch, vict, None, 0, DamageSort.PHYSICAL)
            return
        if pry > rand_number(g, 1, 140) and (not vict.is_npc() or not has_flag(vict, MobFlag.DUMMY)):
            act_triple(
                g,
                act_msgs(
                    "@C$N@W parries your bite with a punch of their own!@n",
                    "@WYou parry @C$n's@W bite with a punch of your own!@n",
                    "@C$N@W parries @c$n's@W bite with a punch of $S own!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            vict.improve_skill(Skill.PARRY, 0)
            ch.pay_points(0, stcost // 2)
            vict.pay_points(0, vict.effective_maximum_power_level() // 500)
            dmg = damtype(g, vict, AttackKind.WEAPON, skill, 0)
            dmg = int(dmg * calc_critical(g, ch, 1))
            hurt(g, 0, 0, vict, ch, None, dmg, DamageSort.COUNTER)
            return
        if blk > axion_dice(g, 10):
            act_triple(
                g,
                act_msgs(
                    "@C$N@W moves quickly and blocks your bite!@n",
                    "@WYou move quickly and block @C$n's@W bite!@n",
                    "@C$N@W moves quickly and blocks @c$n's@W bite!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            vict.improve_skill(Skill.BLOCK, 0)
            ch.pay_points(0, stcost // 2)
            vict.pay_points(0, vict.effective_maximum_power_level() // 500)
            dmg = damtype(g, ch, AttackKind.SLAM, skill, 0) // 4
            hurt(g, 0, 0, ch, vict, None, dmg, DamageSort.PHYSICAL)
            return
        if dge > axion_dice(g, 10):
            act_triple(
                g,
                act_msgs(
                    "@C$N@W manages to dodge your bite!@n",
                    "@WYou dodge @C$n's@W bite!@n",
                    "@C$N@W manages to dodge @c$n's@W bite!@n",
                    True,
                ),
                ch,
                None,
                vict,
            )
            vict.improve_skill(Skill.DODGE, 0)
            ch.pay_points(0, stcost // 2)
            hurt(g, 0, 0, ch, vict, None, 0, DamageSort.PHYSICAL)
            return
        act_triple(
            g,
            act_msgs(
                "@WYou move to bite @C$N@W, but miss!@n",
                "@C$n@W moves to bite you, but misses!@n",
                "@c$n@W moves to bite @C$N@W, but somehow misses!@n",
                True,
            ),
            ch,
            None,
            vict,
        )
        ch.pay_points(0, stcost // 2)
        hurt(g, 0, 0, ch, vict, None, 0, DamageSort.PHYSICAL)
        return
    dmg = damtype(g, ch, AttackKind.HEELDROP, skill, 0)
    if not ch.is_npc():
        dmg = damtype(g, ch, AttackKind.PUNCH, skill, 0)
    dmg = int(dmg + dmg * 0.25)
    where = roll_hitloc(g, ch, vict, skill)
    if where >= 1 and where <= 5:
        bite_msgs, bite_crit, bite_eq = BITES[where - 1]
        act_triple(g, bite_msgs, ch, None, vict)
        if bite_crit != 2:
            dmg = int(dmg * calc_critical(g, ch, bite_crit))
        elif ch.has_bonus(BonusTrait.SOFT):
            dmg = int(dmg * calc_critical(g, ch, 2))
        hurt(g, 0, 0, ch, vict, None, dmg, DamageSort.PHYSICAL)
        dam_eq_loc(g, vict, bite_eq)
    if not ch.is_npc() and axion_dice(g, 0) > vict.aff_abils.con and rand_number(g, 1, 5) == 5:
        act(g, "@R$N@r was poisoned by your bite!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@rYou were poisoned by the bite!@n", True, ch, None, vict, act_target(act_to.vict))
        vict.poisonby = ch
        duration = ch.aff_abils.intel // 50 + 1
        vict.assign_affect(AffFlag.POISON, Skill.POISON, duration, 0, 0, 0, 0, 0, 0)
    ch.pay_points(0, stcost)


class CmdRogafufuken(KiAttack):
    names = (Name("rogafufuken", "rogafu"),)
    min_position = Position.FIGHTING
    attack = ROGAFUFUKEN


class CmdHeeldrop(Strike):
    names = (Name("heeldrop", "heeldr"),)
    min_position = Position.FIGHTING
    attack = HEELDROP


class CmdBite(Command):
    names = (Name("bite", "bit"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        stcost = 20 + (ch.effective_maximum_power_level() // 500)
        arg, _ = take_arg(argument)
        vict = None
        obj = None
        if not ch.is_npc() and not ch.has_mutation(Mutation.POISONOUS):
            ch.send("You don't want to put that in your mouth, you don't know where it has been!\r\n")
            return
        if not ch.can_bear_gravity():
            return
        if (not arg) and not ch.fighting:
            return
        if not ch.has_points_for(0, ch.effective_maximum_power_level() // 200):
            return
        skill = ch.skill_for_attempt(Skill.PUNCH)
        if skill <= 0:
            skill = 60
        # whoever is named, or else whoever ch is fighting here, or else something here
        if not arg or (vict := get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_ROOM)) is None:
            foe = ch.fighting
            if foe is not None and foe.in_room == ch.in_room:
                vict = foe
            elif (
                obj := get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, ch.in_room) or id_list())
            ) is None:
                return
        handle_cooldown(g, ch, 4)
        if vict:
            bite_victim(g, ch, vict, skill, stcost)
            return
        if not ch.can_kill(None, obj, 0):
            return
        dmg = ch.current_power_level() // 10000 + ch.aff_abils.str
        act(
            g, "@C$n@W bites $p@W extremely hard!@n", True, ch, obj, None, act_target(act_to.room)
        )  # quirk: the biter isn't told
        hurt(g, 0, 0, ch, None, obj, dmg, DamageSort.PHYSICAL)
        ch.pay_points(0, stcost)


class CmdSlam(Strike):
    names = (Name("slam", "sla"),)
    priority = 10
    min_position = Position.FIGHTING
    attack = SLAM


class CmdTailwhip(Strike):
    names = (Name("tailwhip", "tailw"),)
    min_position = Position.FIGHTING
    attack = TAILWHIP
