"""The sword techniques."""

from __future__ import annotations

from typing import Final

from dbat.combat.engine.ki import Cutter, Scatter, SwordAttack
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort, Flight, Outcome
from dbat.commands.base import Name
from dbat.commands.offense.special_beams import in_flames
from dbat.commands.offense.texts import slashes as texts
from dbat.consts import (
    AffFlag,
    ExtraFlag,
    Limb,
    Position,
    WearSlot,
    act_to,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.objects import obj_get_vnum
from dbat.net.messages import act, act_target
from dbat.skills import Skill
from dbat.systems.techniques import tech_handle_burn
from dbat.util.asserts import nn
from dbat.util.rng import rand_number
from dbat.vnum import obj_vnum

__all__ = ["CmdDarkness", "CmdKienzan", "CmdPhoenix", "CmdTwinslash", "CmdZen"]


WEAPON_LEVELS: Final = (
    ExtraFlag.WEAPLVL1, ExtraFlag.WEAPLVL2, ExtraFlag.WEAPLVL3, ExtraFlag.WEAPLVL4, ExtraFlag.WEAPLVL5,
)  # fmt: skip
GLACIER_WALL: Final = obj_vnum(79)


class TwinCut(Cutter, SwordAttack):
    """A pair of cuts with the sword."""

    sword_first = True

    def strike(self) -> None:
        match self.place:
            case 1:
                self.critical()
                Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()
                self.damage_worn(self.spot)
                self.cut_tail(texts.TWIN_SLASH_TAIL)
            case 2:
                self.critical()
                self.cleave(texts.TWIN_SLASH_HEAD)
                self.critical()  # (a roll that comes to nothing)
                self.damage_worn(self.spot)
            case 4:
                self.critical()
                self.sever(texts.TWIN_SLASH_ARMS, Limb.LEFT_ARM, Limb.RIGHT_ARM)
                Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()
                self.damage_worn(self.spot)
            case 5:
                self.critical()
                self.sever(texts.TWIN_SLASH_LEGS, Limb.LEFT_LEG, Limb.RIGHT_LEG)
                Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()
                self.damage_worn(self.spot)
            case _:
                super().strike()


class CmdTwinslash(TwinCut):
    names = (Name("twinslash", "twins"),)
    min_position = Position.FIGHTING
    skill = Skill.TWIN_SLASH
    kind = AttackKind.TWIN_SLASH
    title = "Twin Slash"
    text = texts.TWIN_SLASH
    share = 0.125
    least = 0.1
    cooldown = 6
    sword_first = True
    perfections = True

    def bonus_damage(self) -> None:
        """What the sword's level adds, by their skill."""
        sword = nn(self.ch.equipment[WearSlot.WIELD])
        level = next((n for n, flag in enumerate(WEAPON_LEVELS, 1) if has_flag(sword, flag)), 0)
        share = self.by_skill(0.05, 0.02, 0.01)
        if share is not None:
            self.dmg = int(self.dmg + (self.dmg * share) * level)


class CmdPhoenix(SwordAttack):
    names = (Name("phoenix", "phoeni"),)
    min_position = Position.FIGHTING
    skill = Skill.PHOENIX_SLASH
    kind = AttackKind.PHOENIX_SLASH
    title = "Phoenix Slash"
    text = texts.PHOENIX_SLASH
    share = 0.3
    least = 0.15
    cooldown = 8
    kill_mode = 3
    limb_chance = 170
    scatter = None

    def bonus_damage(self) -> None:
        in_flames(self)

    def after_hit(self) -> None:
        tech_handle_burn(self.g, self.ch, self.vict, 4)

    def paid(self, outcome: Outcome) -> None:
        if outcome is Outcome.HIT:
            set_flag(self.vict, AffFlag.ASHED, False)

    def object_damage(self) -> int:
        return super().object_damage() * (3 if obj_get_vnum(self.g, self.obj) == GLACIER_WALL else 1)


class CmdDarkness(SwordAttack):
    names = (Name("darkness", "darknes"),)
    min_position = Position.FIGHTING
    skill = Skill.DARKNESS_DRAGON_SLASH
    kind = AttackKind.DARKNESS_DRAGON_SLASH
    title = "Darkness Dragon Slash"
    text = texts.DARKNESS_DRAGON_SLASH
    share = 0.2
    least = 0.10
    cooldown = 7
    limb_chance = 180
    scatter = None

    def bonus_damage(self) -> None:
        self.add_by_skill(0.15, 0.10, 0.05)

    def after_hit(self) -> None:
        g, vict = self.g, self.vict
        if rand_number(g, 1, 3) == 3 and not has_flag(vict, AffFlag.BLIND):
            act(g, "@mYou are struck blind temporarily!@n", True, vict, None, None, act_target(act_to.actor))
            act(g, "@c$n@m is struck blind by the attack!@n", True, vict, None, None, act_target(act_to.room))
            vict.assign_affect(AffFlag.BLIND, Skill.SOLAR_FLARE, 1, 0, 0, 0, 0, 0, 0)


class CmdKienzan(Cutter):
    names = (Name("kienzan", "kienza"),)
    min_position = Position.FIGHTING
    skill = Skill.KIENZAN
    kind = AttackKind.KIENZAN
    title = "Kienzan"
    text = texts.KIENZAN
    share = 0.125
    least = 0.05
    cooldown = 7
    blockable = False
    dodge_flight = Flight.GUIDED
    steers = Flight.GUIDED
    scatter = Scatter(explosion="@wThe kienzan expands, cutting through everything in its path!\r\n")

    def bonus_damage(self) -> None:
        self.add_by_skill(0.25, 0.15, 0.05)

    def strike(self) -> None:
        match self.place:
            case 1:
                if self.cleave(texts.KIENZAN_BODY):
                    self.cut_tail(texts.KIENZAN_TAIL)
            case 2:
                self.critical()
                self.cleave(texts.KIENZAN_HEAD)
            case 4:
                self.critical()
                self.sever(texts.KIENZAN_ARMS, Limb.LEFT_ARM, Limb.RIGHT_ARM)
                Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()
            case 5:
                self.critical()
                self.sever(texts.KIENZAN_LEGS, Limb.LEFT_LEG, Limb.RIGHT_LEG)
                Hit(self.ch, self.vict, self.dmg, DamageSort.KI).deal()
            case _:
                super().strike()
                return
        self.damage_worn(self.spot)


class CmdZen(TwinCut):
    names = (Name("zen", "ze"),)
    priority = 20
    min_position = Position.FIGHTING
    skill = Skill.ZEN_BLADE_STRIKE
    kind = AttackKind.ZEN_BLADE_STRIKE
    title = "Zen Blade Strike"
    text = texts.ZEN
    share = 0.2
    least = 0.1
    cooldown = 6
    avoid_die = 130
    sword_first = True
    perfections = True
    dodge_kind = AttackKind.TWIN_SLASH
    obj_kind = AttackKind.TWIN_SLASH

    sever_odds = 80
