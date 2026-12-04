"""An attack: a command whose instance is the attack being made.

    execute()            prepare() what it takes, then at_victim() or at_object()
    at_victim()          guard -> aim() -> zanzoken -> resolve(): land(), or how it was avoided
    at_object()          what it does to something

An attack's class sets what it is (skill, kind, text...) and overrides the steps it does otherwise; the class of its
family (Strike, KiAttack) says what its steps are. A class that lacks something is refused as it is made."""

from __future__ import annotations

from typing import ClassVar, Final

from dbat.combat.accuracy import accuracy, cool_down, speed_edge
from dbat.combat.defence import Defences, defences, defender_intercepts, evasion
from dbat.combat.engine.text import AttackText
from dbat.combat.kinds import AttackKind
from dbat.commands.base import Command
from dbat.consts import AffFlag, MobFlag, act_to
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag
from dbat.net.messages import act, act_msgs, act_target, act_triple
from dbat.skills import Skill
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number
lazy from dbat.systems.techniques import tech_handle_targeting, tech_handle_zanzoken

__all__ = ["Attack"]

_KNOCKED_OUT: Final = act_msgs("@C$N@W is knocked out!@n", "@WYou are knocked out!@n", "@C$N@W is knocked out!@n", True)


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
        if not self.may_attack():
            return
        if defender_intercepts(self.vict, self.ch):
            self.vict = nn(self.vict.defender)
        self.practise()
        self.aim()
        if not tech_handle_zanzoken(self.g, self.ch, self.vict, self.title):
            self.vanished()
        else:
            self.resolve()

    def practise(self) -> None:
        self.ch.improve_skill(self.skill, self.improve_mode)

    def may_attack(self) -> bool:
        return bool(self.ch.can_kill(self.vict, None, self.kill_mode))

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

    def parries(self) -> bool:
        vict = self.vict
        return self.avoiding.parry > rand_number(self.g, 1, 140) and (
            not vict.is_npc() or not has_flag(vict, MobFlag.DUMMY)
        )

    def tire_victim(self, share: int) -> None:
        """Avoiding it costs the victim a 1/that share of their max power level in stamina."""
        self.vict.pay_points(0, self.vict.effective_maximum_power_level() // share)

    def knock_out(self, *, die: int, least: int) -> bool:
        """The victim may be knocked out, by a roll of 1 to die; whether they were."""
        vict = self.vict
        if (
            has_flag(vict, AffFlag.KNOCKED)
            or rand_number(self.g, 1, die) < least
            or vict.current_power_level() <= self.ch.current_power_level() // 5
            or has_flag(vict, AffFlag.SANCTUARY)
        ):
            return False
        self.knocked_out()
        return True

    def knocked_out(self) -> None:
        self.tell(_KNOCKED_OUT)
        self.vict.knock_out()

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
