"""The special strikes: heeldrop, slam, tailwhip, headbutt and bash; and rogafufuken and bite."""

from __future__ import annotations

from typing import ClassVar, Final

from dbat.combat.accuracy import critical
from dbat.combat.arith import add_share
from dbat.combat.damage import attack_damage
from dbat.combat.defence import Defences, parry_roll
from dbat.combat.engine.ki import KiAttack
from dbat.combat.engine.strike import Needs, Strike
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, HitSpot
from dbat.commands.base import Name
from dbat.commands.offense.texts import strikes as texts
from dbat.consts import (
    AffFlag,
    PlayerFlag,
    Position,
    RoomFlag,
    Sector,
    act_to,
)
from dbat.entities.flags import has_flag
from dbat.entities.room_utils import (
    room_get_dmg,
    room_get_geffect,
    room_of,
    room_sect,
    room_set_dmg,
    room_set_geffect,
)
from dbat.net.messages import act, act_target
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.systems.combat import (
    handle_knockdown,
)
from dbat.systems.fight import impact_sound
from dbat.systems.techniques import (
    tech_handle_crashdown,
    tech_handle_fireshield,
)
from dbat.util.rng import rand_number

__all__ = ["CmdBash", "CmdHeadbutt", "CmdHeeldrop", "CmdRogafufuken", "CmdSlam", "CmdTailwhip"]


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


class CmdRogafufuken(KiAttack):
    names = (Name("rogafufuken", "rogafu"),)
    min_position = Position.FIGHTING
    skill = Skill.ROGAFUFUKEN
    kind = AttackKind.ROGAFUFUKEN
    title = "Rogafufuken"
    text = texts.ROGAFUFUKEN
    share = 0.05
    least = 0.01
    cooldown = 7
    ki_aim = False
    limb_chance = 170
    scatter = None

    def stamina_needed(self) -> int:
        return self.ch.effective_maximum_power_level() // 50

    def parried(self) -> None:
        """And answered with a blow."""
        self.tell(self.text.parry)
        self.vict.improve_skill(Skill.PARRY, 0)
        self.ch.pay_points(0, self.vict.effective_maximum_power_level() // 300)
        self.tire_victim(500)
        damage = attack_damage(self.vict, AttackKind.COUNTER, self.roll, self.uses)
        damage = int(damage * critical(self.ch, HitSpot.ARM))
        Hit(self.vict, self.ch, damage, DamageSort.COUNTER).deal()

    def after_hit(self) -> None:
        tech_handle_fireshield(self.g, self.ch, self.vict, "hands and feet")
