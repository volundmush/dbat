"""Balls of ki charged over the user's head before they're thrown: what they do is the ball's (systems.combat's
huge_update())."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from dbat.combat.accuracy import cool_down
from dbat.combat.damage import attack_damage
from dbat.combat.defence import defender_intercepts
from dbat.combat.engine.ki import KiAttack
from dbat.consts import FindFlag, act_to
from dbat.entities.objects import read_object
from dbat.entities.relocate import obj_to_room
from dbat.net.messages import act, act_msgs, act_target
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import rand_number
from dbat.vnum import obj_vnum
lazy from dbat.systems.search import get_char_vis, search_target

__all__ = ["BallText", "ChargedBall"]


@dataclass(slots=True, frozen=True, eq=False, kw_only=True)
class BallText:
    fail: tuple[str, str]  # to the user, to the room
    formed: act_msgs


class ChargedBall(KiAttack):
    required = ("skill", "kind", "ball", "told")
    share = 0.5
    least = 0.4
    kill_mode = 3

    ball: ClassVar[obj_vnum]
    told: ClassVar[BallText]

    @classmethod
    def check(cls) -> None:
        pass

    def execute(self) -> None:
        g, ch = self.g, self.ch
        self.uses, self.minimum = self.share, self.least
        self.word, self.rest = take_arg(self.args)
        if not self.able() or not self.body_ready() or not self.someone_named() or not self.charged():
            return
        if not self.find_target() or not self.may_attack():
            return
        if defender_intercepts(self.vict, ch):
            self.vict = nn(self.vict.defender)
        self.roll = ch.skill_for_attempt(self.skill)
        if self.roll < rand_number(g, 1, 115) - 20:
            self.failed()
        else:
            self.form()
        if self.cooldown:
            cool_down(ch, self.cooldown)
        ch.improve_skill(self.skill, 2)

    def find_target(self) -> bool:
        ch = self.ch
        vict = get_char_vis(self.g, ch, search_target(self.word), FindFlag.CHAR_ROOM) if self.word else None
        if vict is None:
            vict = ch.fighting
            if vict is None or vict.in_room != ch.in_room:
                self.send("No one around here by that name.\r\n")
                return False
        self.vict = vict
        return True

    def failed(self) -> None:
        to_char, to_room = self.told.fail
        act(self.g, to_char, True, self.ch, None, None, act_target(act_to.actor))
        act(self.g, to_room, True, self.ch, None, None, act_target(act_to.room))
        self.hit_for_nothing()
        self.ch.pay_points(self.uses, 0)

    def form(self) -> None:
        g, ch = self.g, self.ch
        self.gather()
        ball = nn(read_object(g, self.ball))
        obj_to_room(g, ball, self.vict.in_room)
        self.swell()
        ball.target = self.vict
        ball.kicharge = attack_damage(ch, self.kind, self.roll, self.uses)
        ball.kitype = self.skill
        ball.user = ch
        ball.distance = int(15 - (ch.aff_abils.intel * 0.1)) - (self.by_skill(3, 2, 1) or 0)
        ch.pay_points(self.uses, 0)
        self.tell(self.told.formed)

    def gather(self) -> None:
        """Before it forms."""

    def swell(self) -> None:
        """Once it's there, before how strong it is is known."""
