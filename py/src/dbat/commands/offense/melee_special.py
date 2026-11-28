"""The special strikes, as libs/dbat/src/commands/offense/melee_special.cpp."""

# ruff: noqa: E501 - made from the C++ one for one


from __future__ import annotations

from dbat.commands.command import ported
from dbat.commands.offense.ki_attack import ki_attack, ki_shot, perform_ki_attack
from dbat.commands.offense.strike import perform_strike, strike_attack, strike_needs, strike_shot
from dbat.consts import (
    BONUS_SOFT,
    POS_FIGHTING,
    POS_SITTING,
    POS_STANDING,
    SECT_INSIDE,
    SECT_UNDERWATER,
    SECT_WATER_NOSWIM,
    SECT_WATER_SWIM,
    SKILL_BLOCK,
    SKILL_DODGE,
    SKILL_HEELDROP,
    SKILL_PARRY,
    SKILL_POISON,
    SKILL_PUNCH,
    SKILL_ROGAFUFUKEN,
    SKILL_SLAM,
    SKILL_STYLE,
    SKILL_TAILWHIP,
    act_to,
    aff_flag,
    find_flag,
    mob_flag,
    room_flag,
)
from dbat.entities.accessors import (
    char_get_aff_abils_con,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_bonuses,
    char_get_defender,
    char_get_fighting,
    char_get_genome,
    char_get_position,
    char_set_poisonby,
    char_set_position,
)
from dbat.entities.character_utils import (
    assign_affect,
    can_grav,
    can_kill,
    chance_to_hit,
    char_aff_flagged,
    char_get_level,
    char_get_skill,
    char_get_skills_base,
    char_is_bardock,
    char_is_humanoid,
    char_is_mutant,
    char_is_npc,
    char_is_piccolo,
    char_mob_flagged,
    check_points,
    getCurPL,
    getCurST,
    getEffMaxPL,
    handle_speed,
    improve_skill,
    init_skill,
    pcost,
    send_to_char,
    setStatusKnockedOut,
)
from dbat.entities.room_utils import (
    room_contents_slot,
    room_flagged,
    room_get_dmg,
    room_get_geffect,
    room_sect,
    room_set_dmg,
    room_set_geffect,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.structs import GameWorld, char_data, id_list, room_vnum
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
from dbat.util.cfloat import long_double_times
from dbat.util.cint import cdiv, nn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["do_bite", "do_heeldrop", "do_rogafufuken", "do_slam", "do_tailwhip"]


def heeldrop_cooldown(s: strike_shot) -> int:
    return 7 if char_is_piccolo(s.ch) and char_get_skills_base(s.ch, SKILL_STYLE) >= 75 else 9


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
    if not char_is_npc(nn(s.vict)):
        pry = handle_parry(s.g, nn(s.vict))
        blk = char_get_skill(nn(s.vict), SKILL_BLOCK)
        dge = char_get_skill(nn(s.vict), SKILL_DODGE)
        return pry, blk, dge
    for level, lo, hi in mobs:
        if char_get_level(s.ch) > level:
            continue
        if char_is_humanoid(nn(s.vict)):
            pry = rand_number(s.g, lo, hi)
            blk = rand_number(s.g, lo, hi)
        dge = rand_number(s.g, lo, hi)
        return pry, blk, dge
    return pry, blk, dge


def heeldrop_crashdown(s: strike_shot, where: int) -> None:
    if where == 1 or where == 2:
        tech_handle_crashdown(s.g, s.ch, nn(s.vict))


def slam_cooldown(s: strike_shot) -> int:
    return 7 if char_is_bardock(s.ch) and char_get_skills_base(s.ch, SKILL_STYLE) >= 75 else 9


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

    def sect() -> int:
        return room_sect(g, here())

    if where != 2:
        return
    if not char_aff_flagged(vict, aff_flag.knocked) and (
        rand_number(g, 1, 4) >= 3
        and (getCurPL(g, vict) > cdiv(getCurPL(g, s.ch), 5))
        and not char_aff_flagged(vict, aff_flag.sanctuary)
    ):
        act_triple(
            g,
            act_msgs("@C$N@W is knocked out!@n", "@WYou are knocked out!@n", "@C$N@W is knocked out!@n", True),
            s.ch,
            None,
            vict,
        )
        setStatusKnockedOut(vict)
    elif (char_get_position(vict) == POS_STANDING or char_get_position(vict) == POS_FIGHTING) and not char_aff_flagged(
        vict, aff_flag.knocked
    ):
        char_set_position(vict, POS_SITTING)
    if room_get_dmg(g, here()) > 95 or room_flagged(g, here(), room_flag.space):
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
    if (
        sect() != SECT_INSIDE
        and sect() != SECT_UNDERWATER
        and sect() != SECT_WATER_SWIM
        and sect() != SECT_WATER_NOSWIM
    ):
        impact_sound(g, s.ch, "@wA loud roar is heard nearby!@n\r\n")
        roll = rand_number(g, 1, 8)
        if roll != 2:
            show(s, outdoors[roll - 1])
        elif rand_number(g, 1, 4) == 4 and room_get_geffect(g, here()) == 0:
            room_set_geffect(g, here(), 1)
            show(s, outdoors[1])
    if sect() == SECT_UNDERWATER:
        show(s, underwater[rand_number(g, 1, 3) - 1])
    if sect() == SECT_WATER_SWIM or sect() == SECT_WATER_NOSWIM:
        show(s, water[rand_number(g, 1, 3) - 1])
    if sect() == SECT_INSIDE:
        impact_sound(g, s.ch, "@wA loud roar is heard nearby!@n\r\n")
        show(s, inside[rand_number(g, 1, 8) - 1])
    room_set_dmg(g, here(), room_get_dmg(g, here()) + 5)


def tailwhip_knockdown(s: strike_shot, where: int) -> None:
    if (
        where <= 3
        and not char_aff_flagged(nn(s.vict), aff_flag.flying)
        and char_get_position(nn(s.vict)) == POS_STANDING
        and rand_number(s.g, 1, 8) >= (6 if where == 2 else 7)
    ):
        handle_knockdown(s.g, nn(s.vict))


def rogafufuken_counterblow(s: ki_shot) -> None:
    g = s.g
    improve_skill(g, nn(s.vict), SKILL_PARRY, 0)
    pcost(g, s.ch, 0, cdiv(getEffMaxPL(g, nn(s.vict)), 300))
    pcost(g, nn(s.vict), 0, cdiv(getEffMaxPL(g, nn(s.vict)), 500))
    s.dmg = damtype(g, nn(s.vict), -2, s.skill, s.attperc)
    s.dmg = int(long_double_times(s.dmg, calc_critical(g, s.ch, 1)))
    hurt(g, 0, 0, nn(s.vict), s.ch, None, s.dmg, -1)


def rogafufuken_fireshield(s: ki_shot) -> None:
    tech_handle_fireshield(s.g, s.ch, nn(s.vict), "hands and feet")


HEELDROP = strike_attack(
    skill=SKILL_HEELDROP,
    name="Heeldrop",
    damtype=8,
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
    skill=SKILL_SLAM,
    name="slam",
    damtype=6,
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
    skill=SKILL_TAILWHIP,
    name="tailwhip",
    damtype=56,
    cooldown=7,
    stamina_share=120,
    improve_mode=1,
    needs=strike_needs.tail,
    not_while_singing=True,
    keeps_combo=True,
    block_damtype=3,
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
    skill=SKILL_ROGAFUFUKEN,
    name="Rogafufuken",
    damtype=23,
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

# Where a bite lands, by roll_hitloc(): (the messages, calc_critical()'s argument, dam_eq_loc()'s)
BITES = (
    (
        act_msgs("@WYou bite @C$N's@W face!@n", "@C$n@W bites your face!@n", "@c$n@W bites into $N's face!@n", True),
        2,
        3,
    ),
    (act_msgs("@WYou bite @C$N@W!@n", "@C$n@W bites you!@n", "@C$n@W bites @c$N@W!@n", True), 0, 4),
    (
        act_msgs(
            "@WYou bite @C$N's@W body!@n",
            "@C$n@W bites you on the body, sending blood flying!@n",
            "@C$n@W bites @c$N@W on the body, sending blood flying!@n",
            True,
        ),
        2,
        4,
    ),
    (
        act_msgs(
            "@WYou bite @C$N's@W arm!@n", "@C$n@W bites you on the arm!@n", "@C$n@W bites @c$N@W on the arm!@n", True
        ),
        1,
        1,
    ),
    (
        act_msgs(
            "@WYou bite @C$N's@W leg!@n", "@C$n@W bites into your leg!@n", "@c$n@W bites into @c$N's@W leg!@n", True
        ),
        1,
        2,
    ),
)


def bite_victim(g: GameWorld, ch: char_data, vict: char_data, skill: int, stcost: int) -> None:
    pry = 2
    dge = 2
    blk = 2
    dmg = 0
    if not can_kill(g, ch, vict, None, 0):
        return
    if handle_defender(g, vict, ch):
        vict = nn(char_get_defender(g, vict))
    index = check_def(g, vict)
    prob = roll_accuracy(g, ch, skill, True)
    perc = chance_to_hit(g, ch)
    index -= handle_speed(g, ch, vict)
    avo = cdiv(index, 4)
    pry, blk, dge = handle_defense(g, vict)
    prob -= avo
    pry, blk, dge, prob = tech_handle_posmodifier(vict, pry, blk, dge, prob)
    if not tech_handle_zanzoken(g, ch, vict, "bite"):
        pcost(g, ch, 0, cdiv(stcost, 2))
        pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 200))
        return
    if prob < perc - 20:
        if getCurST(g, vict) <= 0:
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
            pcost(g, ch, 0, cdiv(stcost, 2))
            hurt(g, 0, 0, ch, vict, None, 0, 0)
            return
        if pry > rand_number(g, 1, 140) and (not char_is_npc(vict) or not char_mob_flagged(vict, mob_flag.dummy)):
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
            improve_skill(g, vict, SKILL_PARRY, 0)
            pcost(g, ch, 0, cdiv(stcost, 2))
            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 500))
            dmg = damtype(g, vict, -1, skill, 0)
            dmg = int(long_double_times(dmg, calc_critical(g, ch, 1)))
            hurt(g, 0, 0, vict, ch, None, dmg, -1)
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
            improve_skill(g, vict, SKILL_BLOCK, 0)
            pcost(g, ch, 0, cdiv(stcost, 2))
            pcost(g, vict, 0, cdiv(getEffMaxPL(g, vict), 500))
            dmg = cdiv(damtype(g, ch, 6, skill, 0), 4)
            hurt(g, 0, 0, ch, vict, None, dmg, 0)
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
            improve_skill(g, vict, SKILL_DODGE, 0)
            pcost(g, ch, 0, cdiv(stcost, 2))
            hurt(g, 0, 0, ch, vict, None, 0, 0)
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
        pcost(g, ch, 0, cdiv(stcost, 2))
        hurt(g, 0, 0, ch, vict, None, 0, 0)
        return
    dmg = damtype(g, ch, 8, skill, 0)
    if not char_is_npc(ch):
        dmg = damtype(g, ch, 0, skill, 0)
    dmg = int(dmg + dmg * 0.25)
    where = roll_hitloc(g, ch, vict, skill)
    if where >= 1 and where <= 5:
        bite_msgs, bite_crit, bite_eq = BITES[where - 1]
        act_triple(g, bite_msgs, ch, None, vict)
        if bite_crit != 2:
            dmg = int(long_double_times(dmg, calc_critical(g, ch, bite_crit)))
        elif char_get_bonuses(ch, BONUS_SOFT):
            dmg = int(long_double_times(dmg, calc_critical(g, ch, 2)))
        hurt(g, 0, 0, ch, vict, None, dmg, 0)
        dam_eq_loc(g, vict, bite_eq)
    if not char_is_npc(ch) and axion_dice(g, 0) > char_get_aff_abils_con(vict) and rand_number(g, 1, 5) == 5:
        act(g, "@R$N@r was poisoned by your bite!@n", True, ch, None, vict, act_target(act_to.actor))
        act(g, "@rYou were poisoned by the bite!@n", True, ch, None, vict, act_target(act_to.vict))
        char_set_poisonby(vict, ch)
        duration = cdiv(char_get_aff_abils_intel(ch), 50) + 1
        assign_affect(g, vict, aff_flag.poison, SKILL_POISON, duration, 0, 0, 0, 0, 0, 0)
    pcost(g, ch, 0, stcost)


@ported("do_rogafufuken")
def do_rogafufuken(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_ki_attack(g, ch, argument, ROGAFUFUKEN)


@ported("do_heeldrop")
def do_heeldrop(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, HEELDROP)


@ported("do_bite")
def do_bite(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    stcost = 20 + (cdiv(getEffMaxPL(g, ch), 500))
    arg, _ = take_arg(argument)
    vict = None
    obj = None
    if not char_is_npc(ch) and (
        not char_is_mutant(ch) or (char_get_genome(ch, 0) != 7 and char_get_genome(ch, 1) != 7)
    ):
        send_to_char(g, ch, "You don't want to put that in your mouth, you don't know where it has been!\r\n")
        return
    if not can_grav(g, ch):
        return
    if (not arg) and not char_get_fighting(g, ch):
        return
    if not check_points(g, ch, 0, cdiv(getEffMaxPL(g, ch), 200)):
        return
    skill = init_skill(g, ch, SKILL_PUNCH)
    if skill <= 0:
        skill = 60
    # whoever is named, or else whoever ch is fighting here, or else something here
    if not arg or (vict := get_char_vis(g, ch, search_target(arg), find_flag.char_room)) is None:
        foe = char_get_fighting(g, ch)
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
    if not can_kill(g, ch, None, obj, 0):
        return
    dmg = cdiv(getCurPL(g, ch), 10000) + char_get_aff_abils_str(ch)
    act(
        g, "@C$n@W bites $p@W extremely hard!@n", True, ch, obj, None, act_target(act_to.room)
    )  # quirk: the biter isn't told
    hurt(g, 0, 0, ch, None, obj, dmg, 0)
    pcost(g, ch, 0, stcost)


@ported("do_slam")
def do_slam(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, SLAM)


@ported("do_tailwhip")
def do_tailwhip(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    perform_strike(g, ch, argument, TAILWHIP)
