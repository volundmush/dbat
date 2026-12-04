"""The ki blasts."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.combat.arith import tier
from dbat.combat.engine.ki import Absorbed, KiAttack, Scatter
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, HitSpot, Outcome
from dbat.commands.base import Name
from dbat.commands.offense.area import (
    EXPLOSION_ESCAPE,
    EXPLOSION_HIT,
    EXPLOSION_VANISH,
    AreaAttack,
    area_attack,
    area_fair_game_no_group,
    area_fair_game_ungrouped,
    area_knockdown,
    area_shot,
)
from dbat.commands.offense.texts import kiblasts as texts
from dbat.consts import (
    AffFlag,
    Position,
    act_to,
)
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.systems.class_ import level_exp
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import add_commas

__all__ = [
    "CmdBakuhatsuha",
    "CmdBalefire",
    "CmdBigbang",
    "CmdEraser",
    "CmdHellflash",
    "CmdHspiral",
    "CmdKiblast",
    "CmdMalice",
    "CmdShogekiha",
    "CmdStarbreaker",
    "CmdSunder",
]


def bakuhatsuha_damage(s: area_shot) -> None:
    if s.ch.skill(Skill.BAKUHATSUHA) >= 100:
        s.dmg = int(s.dmg + s.ch.effective_maximum_power_level() * 0.08)
    elif s.ch.skill(Skill.BAKUHATSUHA) >= 60:
        s.dmg = int(s.dmg + s.ch.effective_maximum_power_level() * 0.04)
    elif s.ch.skill(Skill.BAKUHATSUHA) >= 40:
        s.dmg = int(s.dmg + s.ch.effective_maximum_power_level() * 0.02)
    if s.count == 2:
        s.dmg = s.dmg // 100 * 75
    elif s.count == 3:
        s.dmg = s.dmg // 100 * 50
    elif s.count > 3:
        s.dmg = s.dmg // 100 * 25


BAKUHATSUHA = area_attack(
    skill=Skill.BAKUHATSUHA,
    kind=AttackKind.BAKUHATSUHA,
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


class CmdBakuhatsuha(AreaAttack):
    names = (Name("bakuhatsuha", "baku"),)
    priority = 10
    min_position = Position.FIGHTING
    attack = BAKUHATSUHA


class CmdEraser(KiAttack):
    names = (Name("eraser", "eras"),)
    min_position = Position.FIGHTING
    skill = Skill.ERASER_CANNON
    kind = AttackKind.ERASER_CANNON
    title = "Eraser Cannon"
    text = texts.ERASER
    share = 0.125
    least = 0.1
    cooldown = 6
    not_while_singing = True
    needs_arms = False
    absorbed_costs = Absorbed.ONE

    def paid(self, outcome: Outcome) -> None:
        """It takes some of their ki too."""
        share = self.by_skill(0.15, 0.1, 0.05)
        if share is not None:
            self.ch.lose_ki(int((self.ch.maximum_ki() * self.uses) * share), 0)


class CmdBigbang(KiAttack):
    names = (Name("bigbang", "bigban"),)
    min_position = Position.FIGHTING
    skill = Skill.BIG_BANG
    kind = AttackKind.BIG_BANG
    title = "Big Bang"
    text = texts.BIG_BANG
    share = 0.3
    least = 0.15
    cooldown = 8
    kill_mode = 3
    limb_chance = 170
    scatter = Scatter(damage=20, cap=80)

    def locate(self) -> int:
        return rand_number(self.g, 1, 6)


class CmdBalefire(KiAttack):
    names = (Name("balefire", "balef"),)
    min_position = Position.FIGHTING
    skill = Skill.BALEFIRE
    kind = AttackKind.BALEFIRE
    title = "Balefire"
    text = texts.BALEFIRE
    share = 0.3
    least = 0.15
    kill_mode = 3
    limb_chance = 170
    scatter = Scatter(damage=20, cap=80, explosion="@wBright explosions erupts from the impact!\r\n")

    def cooldown_time(self) -> int:
        if self.ch.sensei is not Sensei.PICCOLO:
            return 8
        return tier(self.ch.skill_base(Skill.FIGHTING_ARTS), ((100, 5), (75, 6), (40, 7))) or 8

    def aim(self) -> None:
        super().aim()
        self.chance += rand_number(self.g, 10, 20)


class CmdHellflash(KiAttack):
    names = (Name("hellflash", "hellflas"),)
    min_position = Position.FIGHTING
    skill = Skill.HELL_FLASH
    kind = AttackKind.HELL_FLASH
    title = "Hell Flash"
    text = texts.HELL_FLASH
    share = 0.2
    least = 0.10
    cooldown = 7
    perfections = True
    limb_chance = 170

    def bonus_damage(self) -> None:
        """It tears at a barrier, down to 1."""
        if self.vict.barrier > 0:
            self.vict.barrier -= self.dmg
            if self.vict.barrier <= 0:
                self.vict.barrier = 1


class CmdShogekiha(KiAttack):
    names = (Name("shogekiha", "shog"),)
    min_position = Position.STANDING
    skill = Skill.SHOGEKIHA
    kind = AttackKind.BEAM
    title = "Shogekiha"
    text = texts.SHOGEKIHA
    share = 0.125
    least = 0.05
    cooldown = 5
    limb_chance = 0
    hurts_legs = False
    soft_critical = False
    scatter = None

    mastered: bool

    def aim(self) -> None:
        super().aim()
        roll = rand_number(self.g, 1, 100)
        self.mastered = (tier(self.roll, ((100, 20), (75, 10), (50, 5))) or 0) >= roll

    def bonus_damage(self) -> None:
        if self.ch.sensei is Sensei.KABITO:
            self.refund(0.15)

    def after_hit(self) -> None:
        if self.mastered:
            self.tell(texts.SHOGEKIHA_DISSIPATES)
            self.vict.charge = int(self.vict.charge - self.vict.charge * 0.25)

    def strike_object(self) -> None:
        """At a ball in flight, it's their charge against the ball's. (quirk: the same is neither)"""
        ch, ball = self.ch, nn(self.obj)
        if ball.kicharge <= 0 or ch.charge == ball.kicharge:
            super().strike_object()
            return
        shatters = ch.charge > ball.kicharge
        to_char, to_room = texts.SHOGEKIHA_SHATTERS if shatters else texts.SHOGEKIHA_WEAKENS
        act(self.g, to_char, True, ch, ball, None, act_target(act_to.actor))
        act(self.g, to_room, True, ch, ball, None, act_target(act_to.room))
        ball.kicharge -= ch.charge
        if not shatters:
            ch.charge = 0
            Hit(nn(ball.user), ch, ball.kicharge).deal()
        ball.extract()


class CmdKiblast(KiAttack):
    names = (Name("kiblast", "kiblas"),)
    min_position = Position.FIGHTING
    skill = Skill.KIBLAST
    kind = AttackKind.KIBLAST
    title = "kiblast"
    text = texts.KIBLAST
    share = 0.075
    least = 0.01
    cooldown = 5
    needs_free_hand = True
    block_improves = True
    limb_chance = 195
    obj_kind = AttackKind.BEAM
    absorbed_costs = Absorbed.ONE
    scatter = Scatter(explosion="")

    mastered: bool

    def aim(self) -> None:
        super().aim()
        roll = rand_number(self.g, 1, 100)
        self.mastered = roll <= (tier(self.roll, ((100, 30), (75, 20), (50, 15))) or 0)

    def bonus_damage(self) -> None:
        if self.ch.race is Race.ANDROID:
            self.add_by_skill(0.15, 0.10, 0.05)

    def after_hit(self) -> None:
        vict = self.vict
        lost = self.power_before - vict.current_power_level()
        if (
            self.mastered
            and lost > 0
            and lost > vict.effective_maximum_power_level() * 0.025
            and not has_flag(vict, AffFlag.KNOCKED)
            and not has_flag(vict, AffFlag.SANCTUARY)
        ):
            self.knocked_out()


class CmdSunder(KiAttack):
    names = (Name("sunder", "sunde"),)
    min_position = Position.STANDING
    skill = Skill.SUNDERING_FORCE
    kind = AttackKind.SUNDERING_FORCE
    title = "Sundering Force"
    text = texts.SUNDER
    share = 0.25
    least = 0.05
    cooldown = 6
    avoid_die = 130
    blockable = False
    obj_kind = AttackKind.BEAM
    scatter = None

    wrench: int  # what of the body it wrenches

    def to_hit(self) -> int:
        return axion_dice(self.g, 0)

    def before_landing(self) -> None:
        self.wrench = rand_number(self.g, 2, 12)

    def strike(self) -> None:
        self.critical()
        # (a limb at a limb, and perhaps at the body)
        arm = self.spot is HitSpot.ARM or (self.spot is HitSpot.BODY and self.wrench >= 10)
        leg = self.spot is HitSpot.LEG or (self.spot is HitSpot.BODY and 8 <= self.wrench < 10)
        Hit(self.ch, self.vict, self.dmg, DamageSort.KI, limb_chance=160 if arm or leg else 0, leg=leg).deal()
        # quirk: an arm's damages what is worn on the legs, and a leg's on the arms
        worn = {HitSpot.ARM: HitSpot.LEG, HitSpot.LEG: HitSpot.ARM}
        self.damage_worn(worn.get(self.spot, self.spot))


class CmdMalice(KiAttack):
    names = (Name("malice", "malic"),)
    min_position = Position.FIGHTING
    skill = Skill.MALICE_BREAKER
    kind = AttackKind.BIG_BANG
    title = "Malice Breaker"
    text = texts.MALICE
    share = 0.3
    least = 0.15
    cooldown = 8
    kill_mode = 3
    avoid_die = 130
    not_while_singing = True
    limb_chance = 170
    scatter = Scatter(damage=20, cap=80)

    def aim(self) -> None:
        super().aim()
        hours = self.g.time_info.hours
        if hours <= 15 or hours > 22:
            self.chance += 5

    def bonus_damage(self) -> None:
        hours = self.g.time_info.hours
        if hours <= 15:
            self.dmg = int(self.dmg * 1.25)
        elif hours <= 22:
            self.dmg = int(self.dmg * 1.4)

    def locate(self) -> int:
        return (1, 2, 2, 3, 4, 5)[rand_number(self.g, 1, 6) - 1]


class CmdHspiral(KiAttack):
    names = (Name("hspiral", "hspira"),)
    min_position = Position.FIGHTING
    skill = Skill.HELL_SPIRAL
    kind = AttackKind.HELL_SPIRAL
    title = "Hell Spiral"
    text = texts.HELL_SPIRAL
    share = 0.3
    least = 0.15
    cooldown = 6
    avoid_die = 130
    blockable = False
    limb_chance = 120
    worn_first = True
    scatter = None


class CmdStarbreaker(KiAttack):
    names = (Name("starbreaker", "starbr"),)
    min_position = Position.FIGHTING
    skill = Skill.STAR_BREAKER
    kind = AttackKind.STAR_BREAKER
    title = "Star Breaker"
    text = texts.STAR_BREAKER
    share = 0.14
    least = 0.05
    cooldown = 6
    avoid_die = 130
    block_tires = False
    block_kind = AttackKind.BEAM
    dodge_improves = False
    limb_chance = 180
    worn_first = True

    stolen: int  # of the victim's experience

    def bonus_damage(self) -> None:
        vict = self.vict
        above = self.ch.total_level() - vict.total_level()
        if above > 30:
            self.stolen = 1
        else:
            share = tier(above, ((21, 1000), (11, 100), (0, 50), (-10, 500), (-20, 1000)))
            self.stolen = vict.exp // (share if share is not None else 2000)
        vict.exp -= self.stolen

    def after_hit(self) -> None:
        ch = self.ch
        if level_exp(ch, ch.total_level() + 1) - ch.exp > 0 or ch.total_level() >= 100:
            self.send(
                "The returning Eldritch energy blesses you with some experience. @D[@G{}@D]@n\r\n",
                add_commas(self.stolen),
            )
            ch.exp += self.stolen * 2
