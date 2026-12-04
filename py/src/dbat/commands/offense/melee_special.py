"""The special strikes: heeldrop, slam, tailwhip, headbutt and bash; and rogafufuken and bite."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from typing import ClassVar, Final

from dbat.combat.accuracy import accuracy, cool_down, critical, roll_place, speed_edge
from dbat.combat.arith import add_share
from dbat.combat.damage import attack_damage
from dbat.combat.defence import Defences, defences, defender_intercepts, evasion, parry_roll
from dbat.combat.engine.strike import Needs, Strike
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, HitSpot
from dbat.commands.base import Command, Name
from dbat.commands.offense.ki_attack import KiAttack, ki_attack, ki_shot
from dbat.commands.offense.texts import strikes as texts
from dbat.consts import (
    AffFlag,
    BonusTrait,
    FindFlag,
    MobFlag,
    Mutation,
    PlayerFlag,
    Position,
    RoomFlag,
    Sector,
    act_to,
)
from dbat.entities import Character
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
from dbat.structs import GameWorld, id_list
from dbat.systems.combat import (
    dam_eq_loc,
    handle_knockdown,
)
from dbat.systems.fight import impact_sound
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, search_target
from dbat.systems.techniques import (
    tech_handle_crashdown,
    tech_handle_fireshield,
    tech_handle_zanzoken,
)
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number

__all__ = ["CmdBash", "CmdBite", "CmdHeadbutt", "CmdHeeldrop", "CmdRogafufuken", "CmdSlam", "CmdTailwhip"]


def rogafufuken_counterblow(s: ki_shot) -> None:
    nn(s.vict).improve_skill(Skill.PARRY, 0)
    s.ch.pay_points(0, nn(s.vict).effective_maximum_power_level() // 300)
    nn(s.vict).pay_points(0, nn(s.vict).effective_maximum_power_level() // 500)
    s.dmg = attack_damage(nn(s.vict), AttackKind.COUNTER, s.skill, s.attperc)
    s.dmg = int(s.dmg * critical(s.ch, HitSpot.ARM))
    Hit(nn(s.vict), s.ch, s.dmg, DamageSort.COUNTER).deal()


def rogafufuken_fireshield(s: ki_shot) -> None:
    tech_handle_fireshield(s.g, s.ch, nn(s.vict), "hands and feet")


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

# Where a bite lands, by roll_place(): (the messages, what it counts as if critical, what it hits)
BITES = (
    (
        act_msgs("@WYou bite @C$N's@W face!@n", "@C$n@W bites your face!@n", "@c$n@W bites into $N's face!@n", True),
        HitSpot.BODY,
        HitSpot.HEAD,
    ),
    (
        act_msgs("@WYou bite @C$N@W!@n", "@C$n@W bites you!@n", "@C$n@W bites @c$N@W!@n", True),
        HitSpot.HEAD,
        HitSpot.BODY,
    ),
    (
        act_msgs(
            "@WYou bite @C$N's@W body!@n",
            "@C$n@W bites you on the body, sending blood flying!@n",
            "@C$n@W bites @c$N@W on the body, sending blood flying!@n",
            True,
        ),
        HitSpot.BODY,
        HitSpot.BODY,
    ),
    (
        act_msgs(
            "@WYou bite @C$N's@W arm!@n", "@C$n@W bites you on the arm!@n", "@C$n@W bites @c$N@W on the arm!@n", True
        ),
        HitSpot.ARM,
        HitSpot.ARM,
    ),
    (
        act_msgs(
            "@WYou bite @C$N's@W leg!@n", "@C$n@W bites into your leg!@n", "@c$n@W bites into @c$N's@W leg!@n", True
        ),
        HitSpot.ARM,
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
            Hit(ch, vict, 0).deal()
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
            dmg = attack_damage(vict, AttackKind.WEAPON, skill)
            dmg = int(dmg * critical(ch, HitSpot.ARM))
            Hit(vict, ch, dmg, DamageSort.COUNTER).deal()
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
            dmg = attack_damage(ch, AttackKind.SLAM, skill) // 4
            Hit(ch, vict, dmg).deal()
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
            Hit(ch, vict, 0).deal()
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
        Hit(ch, vict, 0).deal()
        return
    dmg = attack_damage(ch, AttackKind.HEELDROP, skill)
    if not ch.is_npc():
        dmg = attack_damage(ch, AttackKind.PUNCH, skill)
    dmg = int(dmg + dmg * 0.25)
    where = roll_place(ch, vict, skill)
    if where >= 1 and where <= 5:
        bite_msgs, bite_crit, bite_eq = BITES[where - 1]
        act_triple(g, bite_msgs, ch, None, vict)
        if bite_crit is not HitSpot.BODY:
            dmg = int(dmg * critical(ch, bite_crit))
        elif ch.has_bonus(BonusTrait.SOFT):
            dmg = int(dmg * critical(ch, HitSpot.BODY))
        Hit(ch, vict, dmg).deal()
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
        cool_down(ch, 4)
        if vict:
            bite_victim(g, ch, vict, skill, stcost)
            return
        if not ch.can_kill(None, obj, 0):
            return
        dmg = ch.current_power_level() // 10000 + ch.aff_abils.str
        act(
            g, "@C$n@W bites $p@W extremely hard!@n", True, ch, obj, None, act_target(act_to.room)
        )  # quirk: the biter isn't told
        Hit(ch, obj, dmg).deal()
        ch.pay_points(0, stcost)


class CmdHeeldrop(Strike):
    names = (Name("heeldrop", "heeldr"),)
    min_position = Position.FIGHTING
    skill = Skill.HEELDROP
    kind = AttackKind.HEELDROP
    title = "Heeldrop"
    text = texts.HEELDROP
    stamina_share = 90
    improve_mode = 1
    needs = Needs.NOTHING
    not_while_singing = True
    counter_spot = HitSpot.HEAD
    limb_chance = 180
    hurts_legs = True
    burns = "leg"

    # What a mob's defences roll, by the attacker's level: (up to this, from, to)
    MOBS_AVOID: ClassVar = (
        (10, 20, 40), (20, 20, 60), (30, 20, 70), (40, 30, 70), (60, 40, 80), (70, 50, 80), (80, 50, 90), (90, 60, 90),
        (100, 70, 100),
    )  # fmt: skip

    def able(self) -> bool:
        """quirk: the skill is checked before gravity"""
        return not self.ch.is_playing_song() and self.ch.check_skill(self.skill) and self.ch.can_bear_gravity()

    def cooldown_time(self) -> int:
        return 7 if self.ch.sensei is Sensei.PICCOLO and self.ch.skill_base(Skill.FIGHTING_ARTS) >= 75 else 9

    def defences(self) -> Defences:
        vict = self.vict
        if not vict.is_npc():
            return Defences(parry_roll(vict), vict.skill(Skill.BLOCK), vict.skill(Skill.DODGE))
        level = self.ch.total_level()
        low, high = next(((low, high) for most, low, high in self.MOBS_AVOID if level <= most), (0, 0))
        if not high:
            return Defences(0, 0, 0)
        parry = block = 0
        if vict.is_humanoid():
            parry = rand_number(self.g, low, high)
            block = rand_number(self.g, low, high)
        return Defences(parry, block, rand_number(self.g, low, high))

    def on_landing(self) -> None:
        if self.place in (1, 2):  # (the face and the head, as it's told)
            tech_handle_crashdown(self.g, self.ch, self.vict)


# What the room shows of an impact: to the attacker, and to the room if that differs; an empty one is nothing
_NOTHING: Final = ("", "")
_OUTDOORS: Final = (
    ("Debris is thrown into the air and showers down thunderously!", ""),
    ("Lava leaks up through cracks in the crater!", ""),
    ("A cloud of dust envelopes the entire area!", ""),
    ("The surrounding area roars and shudders from the impact!", ""),
    ("The ground shatters apart from the stress of the impact!", ""),
    _NOTHING, _NOTHING, _NOTHING,
)  # fmt: skip
_UNDERWATER: Final = (
    ("The water churns violently!", ""),
    ("Large bubbles rise from the movement!", ""),
    ("The water collapses in on the hole created!", "The water collapses in on the hole create!"),
)
_ON_WATER: Final = (
    ("A huge column of water erupts from the impact!", ""),
    ("The impact briefly causes a swirling vortex of water!", ""),
    ("A huge depression forms in the water and erupts into a wave from the impact!", ""),
)
_INSIDE: Final = (
    ("Debris is thrown into the air and showers down thunderously!", ""),
    ("The structure of the surrounding room cracks and quakes from the impact!", ""),
    ("Parts of the ceiling collapse, crushing into the floor!", ""),
    ("The surrounding area roars and shudders from the impact!", ""),
    ("The ground shatters apart from the stress of the impact!", ""),
    ("The walls of the surrounding room crack in the same instant!", ""),
    _NOTHING, _NOTHING,
)  # fmt: skip


class CmdSlam(Strike):
    names = (Name("slam", "sla"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.SLAM
    kind = AttackKind.SLAM
    title = "slam"
    text = texts.SLAM
    stamina_share = 100
    improve_mode = 1
    limb_chance = 195
    hurts_legs = True
    burns = "hands"

    def cooldown_time(self) -> int:
        return 7 if self.ch.sensei is Sensei.BARDOCK and self.ch.skill_base(Skill.FIGHTING_ARTS) >= 75 else 9

    def before_damage(self) -> None:
        """A slam on the head floors them, and leaves a crater."""
        vict = self.vict
        if self.spot is not HitSpot.HEAD:
            return
        if (
            not self.knock_out(die=4, least=3)
            and vict.position in (Position.STANDING, Position.FIGHTING)
            and not has_flag(vict, AffFlag.KNOCKED)
        ):
            vict.position = Position.SITTING
        g, here = self.g, vict.in_room
        if room_get_dmg(g, here) > 95 or has_flag(room_of(g, here), RoomFlag.SPACE):
            return
        self.tell(texts.SLAM_CRATER)
        match room_sect(g, here):
            case Sector.INSIDE:
                impact_sound(g, self.ch, "@wA loud roar is heard nearby!@n\r\n")
                self.show(_INSIDE[rand_number(g, 1, 8) - 1])
            case Sector.UNDERWATER:
                self.show(_UNDERWATER[rand_number(g, 1, 3) - 1])
            case Sector.SHALLOWS | Sector.WATER:
                self.show(_ON_WATER[rand_number(g, 1, 3) - 1])
            case _:
                impact_sound(g, self.ch, "@wA loud roar is heard nearby!@n\r\n")
                roll = rand_number(g, 1, 8)
                if roll != 2:
                    self.show(_OUTDOORS[roll - 1])
                elif rand_number(g, 1, 4) == 4 and room_get_geffect(g, here) == 0:
                    room_set_geffect(g, here, 1)
                    self.show(_OUTDOORS[1])
        room_set_dmg(g, here, room_get_dmg(g, here) + 5)

    def show(self, scenery: tuple[str, str]) -> None:
        to_char, to_room = scenery
        act(self.g, to_char, True, self.ch, None, self.vict, act_target(act_to.actor))
        act(self.g, to_room or to_char, True, self.ch, None, self.vict, act_target(act_to.room))


class CmdTailwhip(Strike):
    names = (Name("tailwhip", "tailw"),)
    min_position = Position.FIGHTING
    skill = Skill.TAILWHIP
    kind = AttackKind.TAILWHIP
    title = "tailwhip"
    text = texts.TAILWHIP
    cooldown = 7
    stamina_share = 120
    improve_mode = 1
    not_while_singing = True
    block_kind = AttackKind.KNEE
    limb_chance = 195
    hurts_legs = True
    burns = "tail"

    def body_ready(self) -> bool:
        if not has_flag(self.ch, PlayerFlag.TAIL) and not self.ch.is_npc():
            self.send("You have no tail!\r\n")
            return False
        return True

    def vanished(self) -> None:
        """quirk: their combo doesn't end"""
        self.pay(self.stcost // 2)
        self.tire_victim(200)

    def on_landing(self) -> None:
        if (
            self.spot in (HitSpot.BODY, HitSpot.HEAD)
            and not has_flag(self.vict, AffFlag.FLYING)
            and self.vict.position == Position.STANDING
            and rand_number(self.g, 1, 8) >= (6 if self.spot is HitSpot.HEAD else 7)
        ):
            handle_knockdown(self.g, self.vict)


class CmdHeadbutt(Strike):
    names = (Name("headbutt", "headbut"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.HEADBUTT
    kind = AttackKind.HEADBUTT
    title = "headbutt"
    text = texts.HEADBUTT
    stamina_share = 100
    needs = Needs.NOTHING
    not_while_singing = True
    block_kind = AttackKind.KNEE
    avoid_die = 130
    burns = "head"
    spent_hurts_first = True
    spent_free = True

    def cooldown_time(self) -> int:
        return 5 if self.ch.sensei is Sensei.KURZAK and self.ch.skill(Skill.HEADBUTT) >= 100 else 6

    def bonus_damage(self) -> None:
        """What Kurzak teaches."""
        if self.ch.sensei is Sensei.KURZAK:
            if self.ch.skill(Skill.HEADBUTT) >= 60:
                self.dmg = add_share(self.dmg, 0.1)
            elif self.ch.skill(Skill.HEADBUTT) >= 40:
                self.dmg = add_share(self.dmg, 0.05)

    def on_landing(self) -> None:
        if self.spot is HitSpot.HEAD:
            self.knock_out(die=7, least=4)

    def critical(self) -> float:
        times = super().critical()
        ch = self.ch
        if (
            self.spot is HitSpot.HEAD
            and ch.sensei is Sensei.KURZAK
            and not ch.is_npc()
            and ch.skill_base(Skill.FIGHTING_ARTS) >= 75
        ):
            times += 1
        return times


class CmdBash(Strike):
    names = (Name("bash", "bas"),)
    min_position = Position.FIGHTING
    skill = Skill.BASH
    kind = AttackKind.BASH
    title = "bash"
    text = texts.BASH
    cooldown = 6
    stamina_share = 70
    needs = Needs.NOTHING
    not_while_singing = True
    block_kind = AttackKind.KNEE
    avoid_die = 130
    burns = "body"
    spent_hurts_first = True
    spent_free = True

    def after_hit(self) -> None:
        """Either may be brought down by it."""
        if rand_number(self.g, 1, 5) >= 4:
            tech_handle_crashdown(self.g, self.vict, self.ch)
        if rand_number(self.g, 1, 5) >= 5:
            tech_handle_crashdown(self.g, self.ch, self.vict)
