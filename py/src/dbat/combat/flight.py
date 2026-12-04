"""Balls of ki in flight: how one that was dodged or parried goes on, and what each in the air does as time passes.

A ball is an object whose kicharge is its strength, with the one it is after (target) and whose it is (user). What one
of each kind does is a Projectile's tick(), made for the moment around the object."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Final

from dbat.combat.arith import add_share, tier
from dbat.combat.damage import attack_damage
from dbat.combat.defence import dodge_roll, parry_roll
from dbat.combat.engine.area import vanishes
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Flight
from dbat.combat.rewards import slay
from dbat.commands.offense.texts import flight as texts
from dbat.consts import AffFlag, ExtraFlag, MobFlag, RoomFlag, Sector, act_to
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.room_utils import (
    room_get_dmg,
    room_get_geffect,
    room_of,
    room_sect,
    room_set_dmg,
    room_set_geffect,
)
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_room
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.rng import axion_dice, rand_number
from dbat.vnum import obj_vnum, room_vnum
lazy from dbat.dg.messages import send_to_zone
lazy from dbat.entities.objects import obj_get_vnum, read_object
lazy from dbat.entities.relocate import obj_to_room
lazy from dbat.olc.genzon import find_zone_by_thing
lazy from dbat.systems.fight import impact_sound
lazy from dbat.systems.techniques import tech_impact_scenery

__all__ = ["charged_balls_tick", "deflected", "goes_on", "homing_balls_tick"]

HOMING_BALL: Final = obj_vnum(80)
GUIDED_BALL: Final = obj_vnum(81)
KIENZAN: Final = obj_vnum(84)
CHARGED_BALLS: Final = (obj_vnum(82), obj_vnum(83))
AUCTION_ROOM: Final = room_vnum(80)
AUCTION_TIME: Final = 604800


def _scar(g: GameWorld, room: room_vnum | None) -> None:
    """A room takes the damage of a stray blast."""
    if room_get_dmg(g, room) <= 95:
        room_set_dmg(g, room, room_get_dmg(g, room) + 5)


def _shake_zone(ch: Character, text: str) -> None:
    g = ch.world
    zone = find_zone_by_thing(g, ch.in_room)
    if zone is not None:
        send_to_zone(g, text, zone)


# ---- once parried ----


def deflected(ch: Character, vict: Character, title: str, kind: AttackKind, roll: int, share: float) -> None:
    """ch's attack, which vict parried, hits someone else, something or the ground."""
    g = ch.world

    def told(text: str) -> str:
        return text.replace("{}", title)

    for other in room_people(g, ch.in_room):
        if other is ch or other is vict or not ch.can_kill(other, None, 1) or rand_number(g, 1, 101) < 90:
            continue
        if parry_roll(other) > rand_number(g, 1, 140):
            msgs = texts.DEFLECTED_AGAIN
            act_triple(g, act_msgs(told(msgs.to_char), told(msgs.to_vict), told(msgs.to_room), True), ch, None, other)
            continue
        msgs = texts.DEFLECTED_AT_SOMEONE
        act_triple(g, act_msgs(told(msgs.to_char), told(msgs.to_vict), told(msgs.to_room), True), vict, None, other)
        Hit(ch, other, attack_damage(ch, kind, roll, share), DamageSort.KI).deal()
        return
    for obj in room_contents(g, ch.in_room):
        if not has_flag(obj, ExtraFlag.UNBREAKABLE) and rand_number(g, 1, 101) >= 80:
            to_char, to_room = texts.DEFLECTED_AT_SOMETHING
            act(g, told(to_char), True, vict, obj, None, act_target(act_to.actor))
            act(g, told(to_room), True, vict, obj, None, act_target(act_to.room))
            Hit(ch, obj, 25, DamageSort.KI).deal()
            return
    if has_flag(room_of(g, vict.in_room), RoomFlag.SPACE):
        return
    to_char, to_room = texts.DEFLECTED_AT_GROUND
    act(g, told(to_char), True, vict, None, None, act_target(act_to.actor))
    act(g, told(to_room), True, vict, None, None, act_target(act_to.room))
    tech_impact_scenery(g, ch, vict, vict.in_room, 1)
    _scar(g, ch.in_room)
    _shake_zone(ch, "An explosion shakes the entire area!\r\n")


# ---- once dodged ----


def goes_on(ch: Character, vict: Character, flight: Flight, kind: AttackKind, roll: int, skill: Skill) -> None:
    """ch's attack, which vict dodged, goes into the room, or after them."""
    match flight:
        case Flight.STRAIGHT:
            _goes_straight(ch, vict)
        case Flight.HOMING:
            _homes(ch, vict, kind, roll, skill)
        case Flight.GUIDED:
            _is_guided(ch, vict, kind, roll, skill)


def _both(ch: Character, vict: Character, text: str, room_text: str | None = None) -> None:
    """The same message to ch and the room."""
    g = ch.world
    act(g, text, True, ch, None, vict, act_target(act_to.actor))
    act(g, text if room_text is None else room_text, True, ch, None, vict, act_target(act_to.room))


def _goes_straight(ch: Character, vict: Character) -> None:
    g, here = ch.world, vict.in_room
    if has_flag(room_of(g, here), RoomFlag.SPACE):
        return
    if room_sect(g, ch.in_room) != Sector.INSIDE:
        impact_sound(g, ch, "@wA loud roar is heard nearby!@n\r\n")
        roll = rand_number(g, 1, 8)
        if roll == 2:
            if rand_number(g, 1, 4) == 4 and room_get_geffect(g, here) == 0:
                room_set_geffect(g, here, 1)
                _both(ch, vict, texts.LAVA)
        elif roll in texts.OUTSIDE:
            _both(ch, vict, texts.OUTSIDE[roll])
    sector = room_sect(g, here)
    if sector == Sector.UNDERWATER:
        _both(ch, vict, *texts.UNDERWATER[rand_number(g, 1, 3) - 1])
    if sector in (Sector.SHALLOWS, Sector.WATER):
        _both(ch, vict, texts.ON_WATER[rand_number(g, 1, 3) - 1])
    if room_sect(g, ch.in_room) == Sector.INSIDE:
        impact_sound(g, ch, "@wA loud roar is heard nearby!@n\r\n")
        roll = rand_number(g, 1, 8)
        if roll <= 6:
            _both(ch, vict, texts.INSIDE[roll - 1])
    _scar(g, ch.in_room)
    _shake_zone(ch, "An explosion shakes the entire area!\r\n")


def _launch(
    ch: Character, vict: Character, vnum: obj_vnum, kind: AttackKind, roll: int, share: float, skill: Skill
) -> None:
    """A ball after vict."""
    ball = read_object(ch.world, vnum)
    if ball is None:  # a builder deleted it
        return
    obj_to_room(ch.world, ball, ch.in_room)
    ball.target = vict
    ball.kicharge = attack_damage(ch, kind, roll, share)
    ball.kitype = skill
    ball.user = ch


def _homes(ch: Character, vict: Character, kind: AttackKind, roll: int, skill: Skill) -> None:
    if rand_number(ch.world, 1, 3) == 2:
        act_triple(ch.world, texts.FAILS_TO_FOLLOW, ch, None, vict)
        return
    act_triple(ch.world, texts.PURSUES, ch, None, vict)
    _launch(ch, vict, HOMING_BALL, kind, roll, 0.2, skill)


def _is_guided(ch: Character, vict: Character, kind: AttackKind, roll: int, skill: Skill) -> None:
    kienzan = skill is Skill.KIENZAN
    if kienzan:
        if ch.sensei is not Sensei.FRIEZA:
            return
        chance = rand_number(ch.world, 25, 50)
        needed = axion_dice(ch.world, 0)
        more = tier(ch.skill(Skill.KIENZAN), ((100, 0.8), (60, 0.5), (40, 0.25)))
        if more is not None:
            chance = add_share(chance, more)
        if chance < needed:
            return
    act_triple(ch.world, texts.TURNED_AROUND, ch, None, vict)
    _launch(ch, vict, KIENZAN if kienzan else GUIDED_BALL, kind, roll, 0.3, skill)


# ---- in the air ----


@dataclass(slots=True, eq=False)
class Projectile:
    """A ball after someone."""

    ball: Object
    ch: Character
    vict: Character

    @property
    def g(self) -> GameWorld:
        return self.ch.world

    def tick(self) -> None:
        raise NotImplementedError

    def tell(self, msgs: tuple[str, str]) -> None:
        """The one it is after, and the rest of the room."""
        act(self.g, msgs[0], True, self.vict, self.ball, None, act_target(act_to.actor))
        act(self.g, msgs[1], True, self.vict, self.ball, None, act_target(act_to.room))

    def strikes(self) -> None:
        """Once it is at them: they parry it, or it hits."""
        g, ball = self.g, self.ball
        if parry_roll(self.vict) < rand_number(g, 1, 140):
            self.hits()
        elif rand_number(g, 1, 3) > 1:
            self.tell(texts.KNOCKED_AWAY)
            ball.kicharge -= ball.kicharge // 10
        else:
            self.tell(texts.KNOCKED_INTO_SURROUNDINGS)
            _scar(g, self.vict.in_room)
            ball.extract()

    def hits(self) -> None:
        self.tell(texts.SLAMS)
        damage = self.ball.kicharge
        self.ball.extract()
        Hit(self.ch, self.vict, damage, DamageSort.KI).deal()


class Homing(Projectile):
    def tick(self) -> None:
        g, ball, vict = self.g, self.ball, self.vict
        if not ball.in_room:
            return
        if ball.in_room != vict.in_room:
            self.tell(texts.PURSUES_ON)
            ball.leave()
            obj_to_room(g, ball, vict.in_room)
            return
        self.tell(texts.ROCKETS)
        self.strikes()


class Guided(Projectile):
    def tick(self) -> None:
        if self.ball.in_room != self.vict.in_room:
            act_triple(self.g, texts.LOSES_SIGHT, self.ch, self.ball, self.vict)
            self.ball.extract()
            return
        act_triple(self.g, texts.DIRECTS, self.ch, self.ball, self.vict)
        self.strikes()


class GuidedKienzan(Guided):
    def hits(self) -> None:
        ch, vict = self.ch, self.vict
        damage = self.ball.kicharge
        if damage <= vict.effective_maximum_power_level() // 5:
            self.tell(texts.SLAMS)
            Hit(ch, vict, damage, DamageSort.KI).deal()
        elif (vict.race is Race.MAJIN or vict.race is Race.BIO) and (self.regenerates() or self.regenerates()):
            # (they have two tries at it)
            act_triple(self.g, texts.REGENERATES, ch, None, vict)
            vict.lose_ki(vict.maximum_ki() // 40, 0)
            Hit(ch, vict, damage, DamageSort.KI).deal()
        else:
            act_triple(self.g, texts.CUT_IN_HALF, ch, None, vict)
            slay(ch, vict)
        self.ball.extract()

    def regenerates(self) -> bool:
        vict = self.vict
        return (
            vict.skill(Skill.REGENERATE) > rand_number(self.g, 1, 101) and vict.current_ki() >= vict.maximum_ki() // 40
        )


_AFTER_SOMEONE: Final[dict[obj_vnum | None, type[Projectile]]] = {
    HOMING_BALL: Homing, GUIDED_BALL: Guided, KIENZAN: GuidedKienzan,
}  # fmt: skip


def homing_balls_tick(g: GameWorld) -> None:
    for ball in g.each_object():
        if ball.kicharge <= 0:
            continue
        kind = _AFTER_SOMEONE.get(obj_get_vnum(g, ball))
        if kind is not None and ball.target is not None and ball.user is not None:
            kind(ball, ball.user, ball.target).tick()


@dataclass(slots=True, eq=False)
class Sky:
    """What the charged balls that come down at one time share. (quirk: that they share it)"""

    g: GameWorld
    times: int = 1  # what a target's power level counts for: 2 if the user was there
    caught: int = 0  # how many have been


@dataclass(slots=True, eq=False)
class FallingBall:
    """A charged ball that has come down. (quirk: one whose target or user is gone stops everything: it raises)"""

    sky: Sky
    ball: Object

    skill: ClassVar[Skill]
    told: ClassVar[texts.Falling]
    worth: ClassVar[int]  # what its charge counts for, against the target's power level
    strength: ClassVar[float | None] = None  # what its damage to the target is of its charge, if not all
    vanish_hurts: ClassVar[bool] = False  # a vanish from the explosion hurts (for nothing)

    @property
    def g(self) -> GameWorld:
        return self.sky.g

    @property
    def target(self) -> Character:
        return nn(self.ball.target)

    def falls(self) -> None:
        g, ball = self.g, self.ball
        if self.target.in_room != ball.in_room:
            ch = nn(ball.user)
            send_to_room(g, ball.in_room, self.told.on_area)
            roll = ch.skill_for_attempt(self.skill)
            for vict in room_people(g, ball.in_room):
                if self.in_reach(ch, vict, direct=False):
                    self.engulfs(ch, vict, roll, ball.kicharge // 2, counted=False)
            self.explodes(ch)
            return
        ch = nn(ball.user)
        if ch.in_room == ball.in_room:
            self.sky.times = 2
        self.tell(self.told.on_target)
        send_to_room(g, ball.in_room, "\r\n")
        if self.target.current_power_level() * self.sky.times >= ball.kicharge * self.worth:
            self.tell(texts.OVERPOWERED)
            Hit(ch, self.target, 0, DamageSort.KI).deal()
            self.target.lose_stamina(ball.kicharge // 4, 0)
            ball.extract()
            return
        self.tell(texts.NO_MATCH)
        roll = ch.skill_for_attempt(self.skill)
        damage = ball.kicharge if self.strength is None else int(ball.kicharge * self.strength)
        Hit(ch, self.target, damage, DamageSort.KI).deal()
        for vict in room_people(g, ball.in_room):
            if self.in_reach(ch, vict, direct=True):
                self.engulfs(ch, vict, roll, damage // 2, counted=True)
        self.explodes(ch)

    def tell(self, msgs: tuple[str, str]) -> None:
        act(self.g, msgs[0], True, self.target, None, None, act_target(act_to.actor))
        act(self.g, msgs[1], True, self.target, None, None, act_target(act_to.room))

    def in_reach(self, ch: Character, vict: Character, *, direct: bool) -> bool:
        """Whether the explosion reaches vict. (A direct hit's spares all the group, another's only the one they lead or
        who leads them.)"""
        if vict == ch or (has_flag(vict, AffFlag.SPIRIT) and not vict.is_npc()):
            return False
        if direct and vict == self.target:
            return False
        if has_flag(vict, AffFlag.GROUP) and (
            vict.master == ch or ch.master == vict or (direct and vict.master == ch.master)
        ):
            return False
        return (vict.total_level() > 8 or vict.is_npc()) and not has_flag(vict, MobFlag.NOKILL)

    def engulfs(self, ch: Character, vict: Character, roll: int, damage: int, *, counted: bool) -> None:
        g = self.g
        dodge = dodge_roll(vict)
        if vanishes(ch, vict, texts.VANISHES):
            if self.vanish_hurts:
                Hit(ch, vict, 0, DamageSort.KI).deal()
            return
        if dodge + rand_number(g, -10, 5) > roll:
            act_triple(g, texts.ESCAPES, ch, None, vict)
            Hit(ch, vict, 0, DamageSort.KI).deal()
            vict.improve_skill(Skill.DODGE, 0)
            return
        if counted:
            self.sky.caught += 1
            if vict.is_npc() and self.sky.caught > 10 and vict.current_power_level() < damage:
                less = tier(self.sky.caught, ((30, 0.80), (20, 0.6), (15, 0.4), (10, 0.25)))
                vict.exp = add_share(vict.exp, -nn(less))
        act_triple(g, texts.CAUGHT, ch, None, vict)
        Hit(ch, vict, damage, DamageSort.KI).deal()

    def explodes(self, ch: Character) -> None:
        room_set_dmg(self.g, self.ball.in_room, 100)
        _shake_zone(ch, "A MASSIVE explosion shakes the entire area!\r\n")
        self.ball.extract()


class FallingGenkiDama(FallingBall):
    skill = Skill.GENKI_DAMA
    told = texts.GENKI_DAMA
    worth = 5
    strength = 1.25
    vanish_hurts = True


class FallingGenocide(FallingBall):
    skill = Skill.GENOCIDE
    told = texts.GENOCIDE
    worth = 10


_FALLING: Final[dict[Skill | None, type[FallingBall]]] = {
    Skill.GENKI_DAMA: FallingGenkiDama, Skill.GENOCIDE: FallingGenocide,
}  # fmt: skip


def charged_balls_tick(g: GameWorld) -> None:
    sky = Sky(g)
    for obj in g.each_object():
        if _expires(g, obj) or obj.kicharge <= 0 or obj_get_vnum(g, obj) not in CHARGED_BALLS:
            continue
        if obj.distance > 0:
            act(g, "$p@W descends slowly towards the ground!@n", True, None, obj, None, act_target(act_to.room))
            obj.distance -= 1
            continue
        kind = _FALLING.get(obj.kitype)
        if kind is not None:
            kind(sky, obj).falls()
        else:
            obj.extract()


def _expires(g: GameWorld, obj: Object) -> bool:
    """Whether it was a lot of the auction's, whose time is up; gone. (quirk: here, of all places)"""
    if obj.aucter <= 0 or obj.aucTime + AUCTION_TIME > game_now(g) or obj.in_room != AUCTION_ROOM:
        return False
    set_flag(room_of(g, obj.in_room), RoomFlag.HOUSE_CRASH, False)
    obj.extract()
    return True
