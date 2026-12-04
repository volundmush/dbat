"""The barrages."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.combat.arith import tier
from dbat.combat.engine.ki import Absorbed, KiAttack, Scatter
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Flight, Outcome
from dbat.commands.base import Name
from dbat.commands.offense.area import (
    AreaAttack,
    area_attack,
    area_fair_game,
    area_fair_game_ungrouped,
    area_shot,
)
from dbat.commands.offense.special_beams import shock_mind
from dbat.commands.offense.texts import barrages as texts
from dbat.consts import (
    AffFlag,
    Position,
    RoomFlag,
    act_to,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_get_dmg, room_of, room_set_dmg
from dbat.net.messages import act, act_msgs, act_target, send_to_room
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.techniques import tech_impact_scenery
from dbat.util.rng import rand_number

__all__ = ["CmdBarrage", "CmdKakusanha", "CmdRenzokou", "CmdScatter", "CmdTsuihidan"]


def kakusanha_worth(g: GameWorld, ch: Character, vict: Character) -> bool:
    if vict.current_power_level() <= 0:
        return False
    if (
        has_flag(vict, AffFlag.GROUP)
        and not vict.is_npc()
        and (vict.master == ch or ch.master == vict or vict.master == ch.master)
    ):
        return False
    return area_fair_game(g, ch, vict)


def kakusanha_caught(g: GameWorld, ch: Character, vict: Character) -> bool:
    return area_fair_game_ungrouped(g, ch, vict) and vict.current_power_level() > 0


def kakusanha_damage(s: area_shot) -> None:
    if s.count >= 3:
        s.dmg = s.dmg // 100 * 40
    elif s.count > 1:
        s.dmg = s.dmg // 100 * 60


def kakusanha_impacts(s: area_shot) -> None:
    here = s.ch.in_room
    missed = 5 - s.count
    if s.count >= 5 or has_flag(room_of(s.g, here), RoomFlag.SPACE):
        return
    send_to_room(s.g, here, "The rest of the beams slam into the ground!@n\r\n")
    send_to_room(s.g, here, "@wBright explosions erupt from the impacts!\r\n")
    tech_impact_scenery(s.g, s.ch, None, here, 5, True)
    if room_get_dmg(s.g, here) <= 100 - missed * 5:
        room_set_dmg(s.g, here, room_get_dmg(s.g, here) + missed * 5)


KAKUSANHA = area_attack(
    skill=Skill.KAKUSANHA,
    kind=AttackKind.KAKUSANHA,
    attperc=0.3,
    minimum=0.10,
    in_peace=True,
    worth=kakusanha_worth,
    caught=kakusanha_caught,
    cooldown_first=5,
    cooldown_last=5,
    cooldown_first_early=True,
    dodge_low=-10,
    dodge_improves_first=True,
    vanish_hurts=True,
    max_hits=5,
    fail=act_msgs(
        "@WYou pour your charged ki into your hands and bring them both forward quickly. @yG@Yo@Wl@wden@W orbs of energy form at the extent of your palms. You fire one massive beam of @yg@Yo@Wl@wden @Wenergy from combining both orbs. The beam flies forward a short distance before you swing your arms upward and the beam follows suit. The beam flies off harmlessly through the air as you lose control over it!@n",
        "",
        "@C$n@W pours $s charged ki into $s hands and brings them both forward quickly. @yG@Yo@Wl@wden@W orbs of energy form at the extent of $s palms. @C$n@W fires one massive beam of @yg@Yo@Wl@wden @Wenergy from combining both orbs. The beam flies forward a short distance before $e swings $s arms upward and the beam follows suit. The beam flies off harmlessly through the air as $e loses control over it!@n",
    ),
    launch=act_msgs(
        "@WYou pour your charged ki into your hands and bring them both forward quickly. @yG@Yo@Wl@wden@W orbs of energy form at the extent of your palms. You fire one massive beam of @yg@Yo@Wl@wden @Wenergy from combining both orbs. The beam flies forward a short distance before you swing your arms upward and the beam follows suit. Above your targets the beam breaks apart into five seperate pieces that follow their victims!@n",
        "",
        "@C$n@W pours $s charged ki into $s hands and brings them both forward quickly. @yG@Yo@Wl@wden@W orbs of energy form at the extent of $s palms. @C$n@W fires one massive beam of @yg@Yo@Wl@wden @Wenergy from combining both orbs. The beam flies forward a short distance before $e swings $s arms upward and the beam follows suit. Above you the beam breaks apart into five seperate pieces that follow their victims!@n",
    ),
    vanish=act_msgs(
        "@C$N@c disappears, avoiding the beam chasing $M!@n",
        "@cYou disappear, avoiding the beam chasing you!@n",
        "@C$N@c disappears, avoiding the beam chasing $M!@n",
    ),
    escape=act_msgs(
        "@c$N@W manages to escape the attack!@n",
        "@WYou manage to escape the attack!@n",
        "@c$N@W manages to escape the attack!@n",
        True,
    ),
    hit=act_msgs(
        "@R$N@r is slammed by one of the beams!@n",
        "@RYou are slammed by one of the beams!@n",
        "@R$N@r is slammed by one of the beams!@n",
        True,
    ),
    damage=kakusanha_damage,
    after=kakusanha_impacts,
)


class CmdKakusanha(AreaAttack):
    names = (Name("kakusanha", "kakusan"),)
    min_position = Position.FIGHTING
    attack = KAKUSANHA


class CmdBarrage(KiAttack):
    names = ("barrage",)
    min_position = Position.FIGHTING
    skill = Skill.PSYCHIC_BARRAGE
    kind = AttackKind.PSYCHIC_BARRAGE
    title = "Psychic Barrage"
    text = texts.PSYCHIC_BARRAGE
    share = 0.2
    least = 0.15
    cooldown = 7

    def after_hit(self) -> None:
        g, vict = self.g, self.vict
        if not has_flag(vict, AffFlag.MBREAK) and rand_number(g, 1, 4) == 4 and not has_flag(vict, AffFlag.SANCTUARY):
            act(g, "@mYour mind's eye has been shattered, you can't charge ki until you recover!@n", True, vict, None,
                None, act_target(act_to.actor))  # fmt: skip
            act(g, "@M$n@m's mind has been damaged by the attack!@n", True, vict, None, None, act_target(act_to.room))
            set_flag(vict, AffFlag.MBREAK, True)
        else:
            shock_mind(self)


class CmdScatter(KiAttack):
    names = (Name("scatter", "scatte"),)
    min_position = Position.FIGHTING
    skill = Skill.SCATTER_SHOT
    kind = AttackKind.BALEFIRE
    title = "Scatter Shot"
    text = texts.SCATTER_SHOT
    share = 0.3
    least = 0.15
    kill_mode = 3
    limb_chance = 170
    scatter = Scatter(damage=20, cap=80, explosion="@wBright explosions erupts from the impacts!\r\n")

    def cooldown_time(self) -> int:
        if self.ch.sensei is not Sensei.PICCOLO:
            return 8
        return tier(self.ch.skill_base(Skill.FIGHTING_ARTS), ((100, 5), (75, 6), (40, 7))) or 8

    def aim(self) -> None:
        super().aim()
        self.chance += rand_number(self.g, 10, 20)


class CmdRenzokou(KiAttack):
    names = (Name("renzokou", "renzo"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.RENZOKOU_ENERGY_DAN
    kind = AttackKind.RENZOKOU
    title = "Renzokou Energy Dan"
    text = texts.RENZOKOU
    share = 0.125
    least = 0.05
    cooldown = 5
    targets_first = True
    absorbed_costs = Absorbed.ONE
    scatter = None

    cheaper: float  # the share of the cost that mastery leaves
    count: int  # how many of them hit

    def aim(self) -> None:
        super().aim()
        roll = rand_number(self.g, 1, 100)
        self.cheaper = 1
        if roll <= (tier(self.roll, ((100, 10), (50, 5))) or 0):
            self.cheaper = 0.25
            self.send("@GYour mastery of the technique has made your use of energy more efficient!@n\r\n")
        elif roll <= (tier(self.roll, ((100, 20), (75, 10), (50, 5))) or 0):
            self.cheaper = 0.5
            self.send("@GYour mastery of the technique has made your use of energy as efficient as possible!@n\r\n")

    def cost(self, outcome: Outcome) -> float:
        return self.uses * self.cheaper if self.cheaper != 1 else self.uses

    def gets_through(self) -> bool:
        """How many of them do, by how far off the aim is. (quirk: none, for one a little off)"""
        short = self.needed - self.chance
        self.count = 0
        for more_than, count in ((20, 0), (15, 10), (10, 25), (5, 50)):
            if short > more_than:
                self.count = count
                break
        else:
            if short < 0:
                self.count = 100
        if self.count > 0:
            if self.ch.sensei is Sensei.NAIL:
                self.count += self.by_skill(200, 100, 40) or 0
            if rand_number(self.g, 1, 5) >= 5:
                self.count += rand_number(self.g, -15, 25)
        return self.count != 0

    def deflected(self) -> None:
        """They go nowhere."""

    def locate(self) -> int:
        """Where doesn't matter: how many is what is told."""
        return tier(self.count, ((100, 1), (75, 2), (50, 3), (25, 4), (10, 5))) or 0

    def strike(self) -> None:
        self.dmg = self.dmg // 100 if self.place == 5 else int(self.dmg * 0.01)
        self.dmg *= self.count
        Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()


class CmdTsuihidan(KiAttack):
    names = (Name("tsuihidan", "tsuihida"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.TSUIHIDAN
    kind = AttackKind.TSUIHIDAN
    title = "Tsuihidan"
    text = texts.TSUIHIDAN
    share = 0.1
    least = 0.05
    cooldown = 5
    parry_title = "tsuihidan"
    steers = Flight.HOMING
    limb_chance = 195
    soft_critical = False
    absorbed_costs = Absorbed.ONE
    scatter = None

    mastered: bool

    def aim(self) -> None:
        super().aim()
        roll = rand_number(self.g, 1, 100)
        self.mastered = (tier(self.roll, ((100, 20), (75, 10), (50, 5))) or 0) >= roll

    def vanished(self) -> None:
        self.tire_victim(200)
        self.goes_on(Flight.HOMING)
        self.hit_for_nothing()
        self.pay(Outcome.ZANZOKEN)

    def missed_spent(self) -> None:
        """quirk: hurts for nothing before it is paid for, and again after"""
        self.tell(self.text.spent)
        self.steer()
        self.hit_for_nothing()
        self.pay_shot(Outcome.SPENT)
        self.hit_for_nothing()

    def after_hit(self) -> None:
        if self.mastered:
            self.vict.lose_stamina(self.dmg, 0)
            self.tell(texts.TSUIHIDAN_SAPS)
