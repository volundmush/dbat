"""The basic strikes: uppercut, roundhouse, elbow, kick, knee, punch."""

from __future__ import annotations

from dbat.combat.engine.strike import Needs, Strike
from dbat.combat.kinds import AttackKind, HitSpot
from dbat.commands.base import Name
from dbat.commands.offense.texts import strikes as texts
from dbat.consts import AffFlag, Position
from dbat.entities.flags import has_flag
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.systems.combat import handle_knockdown
from dbat.util.rng import rand_number

__all__ = ["CmdElbow", "CmdKick", "CmdKnee", "CmdPunch", "CmdRoundhouse", "CmdUppercut"]


class CmdUppercut(Strike):
    names = (Name("uppercut", "upperc"),)
    min_position = Position.FIGHTING
    skill = Skill.UPPERCUT
    kind = AttackKind.UPPERCUT
    title = "uppercut"
    text = texts.UPPERCUT
    stamina_share = 200
    improve_mode = 1
    limb_chance = 195
    hurts_legs = True
    burns = "hand"

    def cooldown_time(self) -> int:
        return 5 if self.ch.sensei is Sensei.FRIEZA and self.ch.skill_base(Skill.FIGHTING_ARTS) >= 75 else 7

    def on_landing(self) -> None:
        if self.spot is HitSpot.HEAD:
            self.knock_out(die=8, least=7)


class CmdRoundhouse(Strike):
    names = (Name("roundhouse", "roundhou"),)
    min_position = Position.FIGHTING
    skill = Skill.ROUNDHOUSE
    kind = AttackKind.ROUNDHOUSE
    title = "roundhouse"
    text = texts.ROUNDHOUSE
    stamina_share = 180
    improve_mode = 1
    needs = Needs.LEGS
    limb_chance = 195
    hurts_legs = True
    burns = "leg"

    def cooldown_time(self) -> int:
        return 5 if self.ch.sensei is Sensei.NAIL and self.ch.skill_base(Skill.FIGHTING_ARTS) >= 75 else 7

    def on_landing(self) -> None:
        if (
            self.spot is HitSpot.HEAD
            and not has_flag(self.vict, AffFlag.FLYING)
            and self.vict.position == Position.STANDING
            and rand_number(self.g, 1, 8) >= 7
        ):
            handle_knockdown(self.g, self.vict)


class CmdElbow(Strike):
    names = (Name("elbow", "elb"),)
    min_position = Position.FIGHTING
    skill = Skill.ELBOW
    kind = AttackKind.ELBOW
    title = "elbow"
    text = texts.ELBOW
    cooldown = 6
    stamina_share = 300
    burns = "elbow"
    spent_hurts_first = True
    spent_free = True


class CmdKick(Strike):
    names = (Name("kick", "kic"),)
    min_position = Position.FIGHTING
    skill = Skill.KICK
    kind = AttackKind.KICK
    title = "kick"
    text = texts.KICK
    cooldown = 5
    stamina_share = 400
    needs = Needs.LEGS
    burns = "leg"
    spent_hurts_first = True


class CmdKnee(Strike):
    names = (Name("knee", "kne"),)
    min_position = Position.FIGHTING
    skill = Skill.KNEE
    kind = AttackKind.KNEE
    title = "knee strike"
    text = texts.KNEE
    cooldown = 6
    stamina_share = 250
    needs = Needs.LEGS
    burns = "knee"
    spent_hurts_first = True
    spent_free = True


class CmdPunch(Strike):
    names = (Name("punch", "punc"),)
    min_position = Position.FIGHTING
    skill = Skill.PUNCH
    kind = AttackKind.PUNCH
    title = "punch"
    text = texts.PUNCH
    cooldown = 4
    stamina_share = 500
    burns = "hand"
