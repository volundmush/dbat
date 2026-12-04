"""Attacks on everyone in the room: bakuhatsuha, hell spear, kakusanha, star nova, light grenade."""

from __future__ import annotations

from dbat.combat.accuracy import cool_down
from dbat.combat.arith import tier
from dbat.combat.damage import attack_damage
from dbat.combat.defence import dodge_roll
from dbat.combat.engine.area import AreaAttack, fair_game, ungrouped, vanishes
from dbat.combat.hit import Hit
from dbat.combat.kinds import AttackKind, DamageSort
from dbat.commands.base import Name
from dbat.commands.offense.texts import areas as texts
from dbat.consts import AffFlag, FindFlag, MobFlag, Position, RoomFlag
from dbat.entities import Character
from dbat.entities.flags import has_flag
from dbat.entities.iterate import room_people
from dbat.entities.room_utils import room_get_dmg, room_of, room_set_dmg
from dbat.net.messages import send_to_room
from dbat.skills import Skill
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.techniques import tech_impact_scenery
from dbat.util.args import take_arg
from dbat.util.rng import axion_dice

__all__ = ["CmdBakuhatsuha", "CmdHellspear", "CmdKakusanha", "CmdLight", "CmdNova"]


class CmdBakuhatsuha(AreaAttack):
    names = (Name("bakuhatsuha", "baku"),)
    priority = 10
    min_position = Position.FIGHTING
    skill = Skill.BAKUHATSUHA
    kind = AttackKind.BAKUHATSUHA
    told = texts.BAKUHATSUHA
    share = 0.15
    least = 0.05
    cooldown = 6
    dodge_low = -15
    vanish_hurts = True
    knockdown_odds = 1

    def worth(self, vict: Character) -> bool:
        return ungrouped(self.ch, vict)

    def catches(self, vict: Character) -> bool:
        """(nor one under the same leader)"""
        if has_flag(vict, AffFlag.GROUP) and vict.master is self.ch.master:
            return False
        return ungrouped(self.ch, vict)

    def bonus_damage(self) -> None:
        share = self.by_skill(0.08, 0.04, 0.02)
        if share is not None:
            self.dmg = int(self.dmg + self.ch.effective_maximum_power_level() * share)
        percent = tier(self.count, ((4, 25), (3, 50), (2, 75)))
        if percent is not None:
            self.dmg = self.dmg // 100 * percent


class CmdHellspear(AreaAttack):
    names = (Name("hellspear", "hellspea"),)
    min_position = Position.FIGHTING
    skill = Skill.HELL_SPEAR_BLAST
    kind = AttackKind.HELL_SPEAR_BLAST
    told = texts.HELL_SPEAR
    share = 0.3
    least = 0.1
    cooldown_last = 5
    dodge_low = -10
    knockdown_odds = 4


class CmdKakusanha(AreaAttack):
    names = (Name("kakusanha", "kakusan"),)
    min_position = Position.FIGHTING
    skill = Skill.KAKUSANHA
    kind = AttackKind.KAKUSANHA
    told = texts.KAKUSANHA
    share = 0.3
    least = 0.10
    cooldown = 5
    cooldown_early = True
    cooldown_last = 5
    in_peace = True
    dodge_low = -10
    dodge_improves_first = True
    vanish_hurts = True
    most = 5

    def worth(self, vict: Character) -> bool:
        if vict.current_power_level() <= 0:
            return False
        ch = self.ch
        if (
            has_flag(vict, AffFlag.GROUP)
            and not vict.is_npc()
            and (vict.master == ch or ch.master == vict or vict.master == ch.master)
        ):
            return False
        return fair_game(vict)

    def catches(self, vict: Character) -> bool:
        return ungrouped(self.ch, vict) and vict.current_power_level() > 0

    def bonus_damage(self) -> None:
        percent = tier(self.count, ((3, 40), (2, 60)))
        if percent is not None:
            self.dmg = self.dmg // 100 * percent

    def after_hit(self) -> None:
        """The beams nobody was there for."""
        g, here = self.g, self.ch.in_room
        missed = 5 - self.count
        if missed <= 0 or has_flag(room_of(g, here), RoomFlag.SPACE):
            return
        send_to_room(g, here, "The rest of the beams slam into the ground!@n\r\n")
        send_to_room(g, here, "@wBright explosions erupt from the impacts!\r\n")
        tech_impact_scenery(g, self.ch, None, here, 5, True)
        if room_get_dmg(g, here) <= 100 - missed * 5:
            room_set_dmg(g, here, room_get_dmg(g, here) + missed * 5)


class CmdNova(AreaAttack):
    names = (Name("nova", "nov"),)
    min_position = Position.STANDING
    skill = Skill.STARNOVA
    kind = AttackKind.STAR_NOVA
    told = texts.STAR_NOVA
    share = 0.20
    least = 0.1
    perfections = True
    cooldown = 6
    dodge_low = -15
    vanish_hurts = True
    knockdown_odds = 1

    def worth(self, vict: Character) -> bool:
        return ungrouped(self.ch, vict)

    def catches(self, vict: Character) -> bool:
        return ungrouped(self.ch, vict)

    def before_roll(self) -> None:
        hours = self.g.time_info.hours
        if hours <= 15 or hours > 22:
            self.roll += 5

    def bonus_damage(self) -> None:
        hours = self.g.time_info.hours
        if hours <= 15:
            self.dmg = int(self.dmg * 1.25)
        elif hours <= 22:
            self.dmg = int(self.dmg * 1.4)


class CmdLight(AreaAttack):
    """At someone, and half of it at everyone else."""

    names = (Name("light", "ligh"),)
    priority = 10
    min_position = Position.STANDING
    skill = Skill.LIGHT_GRENADE
    kind = AttackKind.LIGHT_GRENADE
    told = texts.LIGHT
    share = 0.35
    least = 0.15
    cooldown = 9
    knockdown_odds = 4

    aimed_at: Character

    def execute(self) -> None:
        g, ch = self.g, self.ch
        self.uses, self.minimum = self.share, self.least
        self.word, self.rest = take_arg(self.args)
        if not self.able() or not self.body_ready() or not self.charged() or not self.at_war():
            return
        if not self.find_target():
            return
        self.vict = self.aimed_at
        self.roll = ch.skill_for_attempt(self.skill)
        if self.roll < ch.chance_to_hit():
            self.tell(self.told.fail)
            ch.pay_points(self.uses, 0)
            ch.improve_skill(self.skill, 0)
            return
        self.tell(self.told.launch)
        self.dmg = attack_damage(ch, self.kind, self.roll, self.uses)
        for vict in room_people(g, ch.in_room):
            if vict != ch and self.catches(vict):
                self.vict = vict
                if not self.explodes_at():
                    ch.pay_points(self.uses, 0)
                    cool_down(ch, self.cooldown)
                    return
        ch.pay_points(self.uses, 0)
        ch.improve_skill(self.skill, 0)
        cool_down(ch, self.cooldown)

    def find_target(self) -> bool:
        ch = self.ch
        vict = get_char_vis(self.g, ch, search_target(self.word), FindFlag.CHAR_ROOM) if self.word else None
        if vict is None:
            vict = ch.fighting
            if vict is None or vict.in_room != ch.in_room:
                self.send("Nobody around here by that name.\r\n")
                return False
        self.aimed_at = vict
        return True

    def catches(self, vict: Character) -> bool:
        ch = self.ch
        if has_flag(vict, MobFlag.NOKILL):
            return False
        if has_flag(vict, AffFlag.GROUP) and (vict.master == ch or ch.master == vict or ch.master == vict.master):
            if vict == self.aimed_at:
                self.send("Leave the group if you want to murder them.\r\n")
            return False
        return fair_game(vict)

    def explodes_at(self) -> bool:
        """False if whom it was aimed at got away: it ends there."""
        g, vict, direct = self.g, self.vict, self.vict == self.aimed_at
        dodge = dodge_roll(vict)
        if vanishes(self.ch, vict, self.told.vanish):
            return not direct
        if dodge > axion_dice(g, int(self.roll * 0.5)) and direct:
            self.send("DGE: {:d}\n", dodge)  # quirk
            self.tell(texts.LIGHT_DODGED)
            self.hit_for_nothing()
            vict.improve_skill(Skill.DODGE, 0)
            return False
        if dodge > axion_dice(g, int(self.roll * 0.5)) and not direct:  # (two rolls, whoever it is)
            self.escaped()
            return True
        self.tell(self.told.hit if direct else texts.LIGHT_CAUGHT)
        self.knock_down()
        Hit(self.ch, vict, self.dmg if direct else int(self.dmg * 0.5), DamageSort.KI).deal()
        return True
