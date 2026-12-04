"""An attack: a command whose instance is the attack being made.

    execute()            prepare() what it takes, then at_victim() or at_object()
    at_victim()          guard -> aim() -> zanzoken -> resolve(): land(), or how it was avoided
    at_object()          what it does to something

An attack's class sets what it is (skill, kind, text...) and overrides the steps it does otherwise; the class of its
family (Strike, KiAttack) says what its steps are. A class that lacks something is refused as it is made."""

from __future__ import annotations

from typing import ClassVar

from dbat.combat.accuracy import accuracy, cool_down, speed_edge
from dbat.combat.defence import Defences, defences, defender_intercepts, evasion
from dbat.combat.engine.text import AttackText
from dbat.combat.kinds import AttackKind
from dbat.commands.base import Command
from dbat.consts import act_to
from dbat.entities import Character, Object
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.skills import Skill
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number
lazy from dbat.systems.techniques import tech_handle_targeting, tech_handle_zanzoken

__all__ = ["Attack"]


class Attack(Command):
    skill: ClassVar[Skill]
    kind: ClassVar[AttackKind]
    title: ClassVar[str]  # as the zanzoken messages name it
    text: ClassVar[AttackText]
    cooldown: ClassVar[int] = 0
    improve_mode: ClassVar[int] = 0  # improve_skill()'s last argument for the attacker
    kill_mode: ClassVar[int] = 0  # can_kill()'s last argument
    ki_aim: ClassVar[bool]  # its accuracy is a ki attack's
    avoid_die: ClassVar[int] = 0  # what blocking and dodging it are rolled against, if not axion_dice(10)
    required: ClassVar[tuple[str, ...]] = ("skill", "kind", "title", "text")  # what its class must set

    vict: Character  # whom it is aimed at, if not obj
    obj: Object | None
    word: str  # who or what they named
    rest: str
    roll: int  # of their skill
    chance: int  # to come near
    needed: int  # ... against
    avoiding: Defences
    dmg: int
    place: int  # where it landed, once it has

    def __init_subclass__(cls, **kwargs: object) -> None:
        if cls.__dict__.get("names"):
            missing = [name for name in cls.required if not hasattr(cls, name)]
            if missing:
                raise TypeError(f"{cls.__qualname__} has no {', '.join(missing)}")
            cls.check()
        super().__init_subclass__(**kwargs)

    @classmethod
    def check(cls) -> None:
        """Raises TypeError if what the class sets doesn't fit."""

    # ---- before it is made ----

    def execute(self) -> None:
        self.word, self.rest = take_arg(self.args)
        if not self.prepare():
            return
        cool_down(self.ch, self.cooldown_time())
        if self.obj is not None:
            self.at_object()
        else:
            self.at_victim()

    def prepare(self) -> bool:
        """Whether ch can make it, and there is someone or something to make it at."""
        raise NotImplementedError

    def someone_named(self) -> bool:
        if not self.word and self.ch.fighting is None:
            self.send("Direct it at who?\r\n")
            return False
        return True

    def find_target(self) -> bool:
        found, vict, self.obj = tech_handle_targeting(self.g, self.ch, self.word)
        if vict is not None:
            self.vict = vict
        return found

    def cooldown_time(self) -> int:
        return self.cooldown

    # ---- at someone ----

    def at_victim(self) -> None:
        if not self.ch.can_kill(self.vict, None, self.kill_mode):
            return
        if defender_intercepts(self.vict, self.ch):
            self.vict = nn(self.vict.defender)
        self.ch.improve_skill(self.skill, self.improve_mode)
        self.aim()
        if not tech_handle_zanzoken(self.g, self.ch, self.vict, self.title):
            self.vanished()
        else:
            self.resolve()

    def aim(self) -> None:
        """The attack's chance, what it is against, and the victim's defences."""
        evaded = evasion(self.vict)
        self.chance = self.accuracy()
        self.needed = self.to_hit()
        evaded -= speed_edge(self.ch, self.vict)
        self.avoiding, self.chance = self.defences().placed(self.vict, self.chance - evaded // 4)

    def accuracy(self) -> int:
        return accuracy(self.ch, self.roll, ki=self.ki_aim)

    def to_hit(self) -> int:
        return self.ch.chance_to_hit()

    def defences(self) -> Defences:
        return defences(self.vict)

    def avoids(self, defence: int) -> bool:
        """Whether the victim blocks or dodges it."""
        return defence > (rand_number(self.g, 1, self.avoid_die) if self.avoid_die else axion_dice(self.g, 10))

    def vanished(self) -> None:
        """The victim's zanzoken got them away."""
        raise NotImplementedError

    def resolve(self) -> None:
        raise NotImplementedError

    # ---- at something ----

    def at_object(self) -> None:
        raise NotImplementedError

    # ---- telling ----

    def tell(self, msgs: act_msgs) -> None:
        """The attacker, the victim and the rest of the room."""
        act_triple(self.g, msgs, self.ch, None, self.vict)

    def tell_at_object(self) -> None:
        to_char, to_room = self.text.at_object
        hide = self.text.at_object_hidden
        act(self.g, to_char, hide, self.ch, self.obj, None, act_target(act_to.actor))
        act(self.g, to_room, hide, self.ch, self.obj, None, act_target(act_to.room))
