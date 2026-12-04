"""The charged balls: genki dama and genocide."""

from __future__ import annotations

from dbat.combat.engine.charged import ChargedBall
from dbat.combat.kinds import AttackKind
from dbat.commands.base import Name
from dbat.commands.offense.texts import charged as texts
from dbat.consts import AffFlag, Position
from dbat.entities.flags import has_flag
from dbat.entities.iterate import room_people
from dbat.skills import Skill
from dbat.vnum import obj_vnum

__all__ = ["CmdGenkidama", "CmdGenocide"]


class CmdGenocide(ChargedBall):
    names = (Name("genocide", "genocid"),)
    min_position = Position.FIGHTING
    skill = Skill.GENOCIDE
    kind = AttackKind.GENOCIDE
    told = texts.GENOCIDE
    ball = obj_vnum(83)

    def swell(self) -> None:
        self.ch.charge += self.ch.effective_maximum_power_level() // 10


class CmdGenkidama(ChargedBall):
    names = (Name("genkidama", "genkidam"),)
    priority = 20
    min_position = Position.FIGHTING
    skill = Skill.GENKI_DAMA
    kind = AttackKind.GENKI_DAMA
    told = texts.GENKI_DAMA
    ball = obj_vnum(82)
    cooldown = 10

    def gather(self) -> None:
        """Everyone in the group who is there gives some. (quirk: it's the user's own)"""
        ch = self.ch
        for friend in room_people(self.g, ch.in_room):
            if (
                friend != ch
                and has_flag(friend, AffFlag.GROUP)
                and (friend.master == ch or ch.master == friend or friend.master == ch.master)
            ):
                ch.charge += ch.current_ki() // 10
                ch.lose_ki(ch.current_ki() // 20, 0)
