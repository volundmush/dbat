"""The attacks of act.attack, as libs/dbat/src/commands/act.attack.cpp: the strikes and ki attacks it defines with the
offense engines (sunder, malice, nova, head, bash, seishou...), the beasts' attacks, combine, throw, self destruct and
the rest."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.combat.accuracy import accuracy, cool_down, critical, roll_place, speed_edge
from dbat.combat.damage import attack_damage
from dbat.combat.death import die
from dbat.combat.defence import Defences, defences, defender_intercepts, dodge_roll, evasion
from dbat.combat.engine.ki import charge_share
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, GroupAttack, HitSpot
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
from dbat.systems.combat import (
    combine_attacks,
    dam_eq_loc,
    handle_knockdown,
    handle_spiral,
)
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, search_target
from dbat.systems.techniques import (
    tech_handle_burn,
    tech_handle_charge,
    tech_handle_zanzoken,
)
from dbat.util.args import take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import str_eq_nocase

__all__ = [
    "CmdCombine",
    "CmdEnergize",
    "CmdLight",
    "CmdNova",
    "CmdSelfdestruct",
    "CmdSpiral",
    "CmdThrow",
    "do_breath",
    "do_ram",
    "do_strike",
]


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
    cooldown: int = 0  # cool_down()
    kill_mode: int = 0  # can_kill()'s last argument, at a victim
    accuracy: int = 0  # added to the roll to hit
    blocked: Callable[[int], int] | None = None  # a block's damage, from a slam's
    landed: Callable[[int], int] | None = None  # a hit's, from a heeldrop's, before where it lands
    limb_hurt: int = 0  # a Hit's limb_chance, on an arm or a leg
    hurts_legs: bool = False  # a hit on a leg can hurt one (quirk: if not, an arm)
    parries: bool = False  # the victim can parry it with a counterblow
    parry: act_msgs = _NO_MSGS
    block: act_msgs = _NO_MSGS
    dodge: act_msgs = _NO_MSGS
    miss: act_msgs = _NO_MSGS
    hits: tuple[act_msgs, ...] = ()  # by where roll_place() says it landed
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
    if defender_intercepts(vict, ch):
        vict = nn(vict.defender)
    index = evasion(vict)
    prob = accuracy(ch, skill, ki=True)
    perc = ch.chance_to_hit()
    index -= speed_edge(ch, vict)
    avo = index // 4
    pry, blk, dge = defences(vict)
    prob -= avo
    (pry, blk, dge), prob = Defences(pry, blk, dge).placed(vict, prob)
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
                dmg = attack_damage(vict, AttackKind.COUNTER, skill)
                dmg = int(dmg * critical(ch, HitSpot.ARM))
                Hit(vict, ch, dmg, DamageSort.COUNTER).deal()
                return
            if blk > axion_dice(g, 10):
                act_triple(g, atk.block, ch, None, vict)
                vict.improve_skill(Skill.BLOCK, 0)
                ch.pay_points(0, stcost // 2)
                vict.pay_points(0, vict.effective_maximum_power_level() // 500)
                dmg = nn(atk.blocked)(attack_damage(ch, AttackKind.SLAM, skill))
                if atk.on_block is not None:
                    atk.on_block(g, ch, vict)
                Hit(ch, vict, dmg).deal()
                return
            if dge > axion_dice(g, 10):
                act_triple(g, atk.dodge, ch, None, vict)
                vict.improve_skill(Skill.DODGE, 0)
                ch.pay_points(0, stcost // 2)
                Hit(ch, vict, 0).deal()
                return
        act_triple(g, atk.miss, ch, None, vict)
        ch.pay_points(0, stcost // 2)
        Hit(ch, vict, 0).deal()
        return
    dmg = nn(atk.landed)(attack_damage(ch, AttackKind.HEELDROP, skill))
    where = roll_place(ch, vict, skill)
    if where >= 1 and where <= 5:
        act_triple(g, atk.hits[where - 1], ch, None, vict)
        if where == 2:
            dmg = int(dmg * critical(ch, HitSpot.HEAD))
        elif where >= 4:
            dmg = int(dmg * critical(ch, HitSpot.ARM))
        elif ch.has_bonus(BonusTrait.SOFT):
            dmg = int(dmg * critical(ch, HitSpot.BODY))
        Hit(ch, vict, dmg, limb_chance=atk.limb_hurt if where >= 4 else 0, leg=atk.hurts_legs and where == 5).deal()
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
    cool_down(ch, atk.cooldown)
    if vict:
        beast_at_victim(g, ch, vict, atk, skill, stcost)
        return
    if not ch.can_kill(None, obj, 0):
        return
    dmg = ch.current_power_level() // 10000 + ch.aff_abils.str
    act(g, atk.obj_to_room, True, ch, obj, None, act_target(act_to.room))
    Hit(ch, obj, dmg).deal()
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
    hurts_legs=True,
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
            attperc = charge_share(ch)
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
        dmg = attack_damage(ch, AttackKind.LIGHT_GRENADE, skill, attperc)
        for vict in room_people(g, ch.in_room):
            if vict == ch or has_flag(vict, MobFlag.NOKILL):
                continue
            if has_flag(vict, AffFlag.GROUP) and (vict.master == ch or ch.master == vict or ch.master == vict.master):
                if vict == targ:
                    ch.send("Leave the group if you want to murder them.\r\n")
                continue
            if not area_fair_game(g, ch, vict):
                continue
            dge = dodge_roll(vict)
            if area_vanishes(g, ch, vict, EXPLOSION_VANISH):
                if vict == targ:
                    ch.pay_points(attperc, 0)
                    cool_down(ch, 9)
                    return
                continue
            if dge > axion_dice(g, int(skill * 0.5)) and vict is targ:
                ch.send("DGE: {:d}\n", dge)
                act_triple(g, dodged, ch, None, vict)
                Hit(ch, vict, 0, DamageSort.KI).deal()
                vict.improve_skill(Skill.DODGE, 0)
                ch.pay_points(attperc, 0)
                cool_down(ch, 9)
                return
            if dge > axion_dice(g, int(skill * 0.5)) and vict is not targ:
                act_triple(g, EXPLOSION_ESCAPE, ch, None, vict)
                Hit(ch, vict, 0, DamageSort.KI).deal()
                vict.improve_skill(Skill.DODGE, 0)
                continue
            act_triple(g, hit if vict is targ else caught, ch, None, vict)
            if not has_flag(vict, AffFlag.FLYING) and vict.position == Position.STANDING and rand_number(g, 1, 4) == 4:
                handle_knockdown(g, vict)
            if vict == targ:
                Hit(ch, vict, dmg, DamageSort.KI).deal()
            else:
                Hit(ch, vict, int(dmg * 0.5), DamageSort.KI).deal()
        ch.pay_points(attperc, 0)
        ch.improve_skill(Skill.LIGHT_GRENADE, 0)
        cool_down(ch, 9)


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


class CmdNova(Command):
    names = (Name("nova", "nov"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        perform_area_attack(g, ch, argument, STAR_NOVA)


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
    cool_down(ch, 5)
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
        Hit(ch, vict, 0).deal()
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
        damage = int(damage * critical(ch, HitSpot.HEAD))
    if has_flag(obj, ExtraFlag.HOT) and vict.race is not Race.DEMON and not vict.has_bonus(BonusTrait.FIREPROOF):
        act_triple(g, THROWN_BURNS, ch, None, vict)
        set_flag(vict, AffFlag.BURNED, True)
        damage = int(damage + damage * 0.4)
    if ch.preference == FightPreference.KI:
        damage = int(damage - damage * 0.20)
    if obj_get_vnum(g, obj) in (obj_vnum(5899), obj_vnum(5898)):
        damage = int(damage * 0.35)
    Hit(ch, vict, damage).deal()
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
        Hit(ch, tch, 0).deal()
        cool_down(ch, 5)
        ch.lose_stamina(ch.effective_maximum_power_level() // 200 + tch.pc_weight(), 0)
        return
    cool_down(ch, 5)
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
    Hit(ch, vict, damage if hits else 0).deal()
    throw_banner(g, ch, vict, tch)
    Hit(ch, tch, damage if hits else 0).deal()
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
        if defender_intercepts(vict, ch):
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
            Hit(ch, held, dmg, DamageSort.KI).deal()
            set_flag(ch, PlayerFlag.SELFD, False)
            set_flag(ch, PlayerFlag.SELFD2, False)
            if has_flag(ch, PlayerFlag.IMMORTAL):
                ch.con_sdcooldown = 600
            if (ch.race is Race.MAJIN or ch.race is Race.BIO) and ch.life > 0.5:
                ch.lose_life_force_percent(2, -1)
                set_flag(ch, PlayerFlag.GOOP, True)
                ch.gooptime = 70
            else:
                die(ch, None)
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
            Hit(ch, vict, dmg, DamageSort.KI).deal()
        if has_flag(ch, PlayerFlag.IMMORTAL):
            ch.con_sdcooldown = 600
        die(ch, None)  # quirk: before the flags are cleared, unlike above
        set_flag(ch, PlayerFlag.SELFD, False)
        set_flag(ch, PlayerFlag.SELFD2, False)
        selfd_learns(g, ch)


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
        if defender_intercepts(vict, ch):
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
        cool_down(ch, 8)
