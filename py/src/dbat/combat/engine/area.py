"""Attacks on everyone in the room. Each of those caught can vanish from it (a zanzoken, or an icer's speed), escape it,
or be hit."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from dbat.combat.accuracy import cool_down
from dbat.combat.damage import attack_damage
from dbat.combat.defence import dodge_roll
from dbat.combat.engine.ki import KiAttack
from dbat.combat.engine.text import NO_MSGS
from dbat.combat.hit import Hit
from dbat.combat.kinds import DamageSort, Outcome
from dbat.consts import AffFlag, MobFlag, Position, RoomFlag, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_people
from dbat.entities.room_utils import room_of
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.races import Race
from dbat.skills import Skill
from dbat.util.rng import rand_number
lazy from dbat.systems.combat import handle_knockdown

__all__ = ["AreaAttack", "AreaText", "fair_game", "ungrouped", "vanishes"]


@dataclass(slots=True, frozen=True, eq=False, kw_only=True)
class AreaText:
    fail: act_msgs = NO_MSGS  # to the attacker and the room: their skill fails them
    launch: act_msgs = NO_MSGS  # to the attacker and the room
    vanish: act_msgs = NO_MSGS
    escape: act_msgs = NO_MSGS
    hit: act_msgs = NO_MSGS


def fair_game(vict: Character) -> bool:
    """Anyone but a player's spirit, a player under the newbie shield or a mob no one may kill."""
    if not vict.is_npc() and (has_flag(vict, AffFlag.SPIRIT) or vict.total_level() <= 8):
        return False
    return not has_flag(vict, MobFlag.NOKILL)


def ungrouped(ch: Character, vict: Character) -> bool:
    """... nor one grouped with ch who leads them or whom they lead."""
    if has_flag(vict, AffFlag.GROUP) and (vict.master is ch or ch.master is vict):
        return False
    return fair_game(vict)


def vanishes(ch: Character, vict: Character, msgs: act_msgs) -> bool:
    """Whether vict vanishes from it with a zanzoken, or as a fast icer might, paying for it."""
    g = ch.world
    if (
        not (
            (not vict.is_npc() and vict.race is Race.ICER and rand_number(g, 1, 30) >= 28)
            or has_flag(vict, AffFlag.ZANZOKEN)
        )
        or vict.current_stamina() < 1
        or vict.position == Position.SLEEPING
    ):
        return False
    act_triple(g, msgs, ch, None, vict)
    set_flag(vict, AffFlag.ZANZOKEN, False)
    vict.pay_points(0, vict.effective_maximum_power_level() // 200)
    return True


class AreaAttack(KiAttack):
    """... the share is of max ki, unless they say."""

    required = ("skill", "kind", "share", "least", "told")

    told: ClassVar[AreaText]
    cooldown_last: ClassVar[int] = 0  # once it has been made, as cooldown is once there is someone to catch
    cooldown_early: ClassVar[bool] = False  # quirk: cooldown comes before the roll to hit, not after
    in_peace: ClassVar[bool] = False  # quirk: it can be made in a peaceful room
    dodge_low: ClassVar[int] = 0  # escaping it is dodge_roll() + rand_number(this, 5) beating the skill
    dodge_improves_first: ClassVar[bool] = False  # quirk: an escape improves dodge before it hurts, not after
    vanish_hurts: ClassVar[bool] = False  # a vanish hurts (for nothing), as starting a fight
    knockdown_odds: ClassVar[int] = 0  # one in so many of those standing is knocked down; 0 for none
    most: ClassVar[int] = 0  # it catches at most this many, if any

    count: int  # how many were worth aiming at

    @classmethod
    def check(cls) -> None:
        pass

    def execute(self) -> None:
        g, ch = self.g, self.ch
        self.uses, self.minimum, self.rest = self.share, self.least, self.args
        if not self.able() or not self.body_ready() or not self.charged() or not self.at_war():
            return
        self.roll = ch.skill_for_attempt(self.skill)
        if self.perfection() == 2:
            self.roll += 5
        self.count = sum(1 for vict in room_people(g, ch.in_room) if vict is not ch and self.worth(vict))
        if self.count <= 0:
            self.send("There is no one worth targeting around.\r\n")
            return
        if self.cooldown and self.cooldown_early:
            cool_down(ch, self.cooldown)
        self.needed = ch.chance_to_hit()
        self.before_roll()
        if self.cooldown and not self.cooldown_early:
            cool_down(ch, self.cooldown)
        if self.roll < self.needed:
            self.tell_all(self.told.fail)
            self.pay(Outcome.MISSED)
            ch.improve_skill(self.skill, 0)
            return
        self.tell_all(self.told.launch)
        self.dmg = attack_damage(ch, self.kind, self.roll, self.uses)
        self.bonus_damage()
        self.catch_everyone()
        self.after_hit()
        self.pay(Outcome.HIT)
        ch.improve_skill(self.skill, 0)
        if self.cooldown_last:
            cool_down(ch, self.cooldown_last)

    def at_war(self) -> bool:
        if not self.in_peace and has_flag(room_of(self.g, self.ch.in_room), RoomFlag.PEACEFUL):
            self.send("This room just has such a peaceful, easy feeling...\r\n")
            return False
        return True

    def worth(self, vict: Character) -> bool:
        """Whether vict is worth making it for."""
        return fair_game(vict)

    def catches(self, vict: Character) -> bool:
        """Whether it then catches vict."""
        return fair_game(vict)

    def before_roll(self) -> None:
        """Once there is someone to catch, before the skill is tested."""

    def catch_everyone(self) -> None:
        """Each it catches vanishes, escapes or is hit."""
        g, ch = self.g, self.ch
        caught = 0
        for vict in room_people(g, ch.in_room):
            if vict is ch or not self.catches(vict) or (self.most and caught >= self.most):
                continue
            caught += 1
            self.vict = vict
            dodge = dodge_roll(vict)
            if vanishes(ch, vict, self.told.vanish):
                if self.vanish_hurts:
                    self.hit_for_nothing()
            elif dodge + rand_number(g, self.dodge_low, 5) > self.roll:
                self.escaped()
            else:
                self.caught()

    def escaped(self) -> None:
        self.tell(self.told.escape)
        if self.dodge_improves_first:
            self.vict.improve_skill(Skill.DODGE, 0)
        self.hit_for_nothing()
        if not self.dodge_improves_first:
            self.vict.improve_skill(Skill.DODGE, 0)

    def caught(self) -> None:
        self.tell(self.told.hit)
        self.knock_down()
        Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()

    def knock_down(self) -> None:
        vict = self.vict
        if (
            self.knockdown_odds
            and not has_flag(vict, AffFlag.FLYING)
            and vict.position == Position.STANDING
            and (self.knockdown_odds == 1 or rand_number(self.g, 1, self.knockdown_odds) == self.knockdown_odds)
        ):
            handle_knockdown(self.g, vict)

    def tell_all(self, msgs: act_msgs) -> None:
        """The attacker, and then the room."""
        act(self.g, msgs.to_char, True, self.ch, None, None, act_target(act_to.actor))
        act(self.g, msgs.to_room, True, self.ch, None, None, act_target(act_to.room))
