"""selfdestruct."""

from __future__ import annotations

from dbat.combat.death import die
from dbat.combat.hit import Hit
from dbat.combat.kinds import DamageSort
from dbat.commands.base import Command, Name
from dbat.commands.offense.texts import selfdestruct as texts
from dbat.consts import AffFlag, MobFlag, PlayerFlag, Position, act_to
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_people
from dbat.net.messages import act, act_target, act_triple
from dbat.races import Race
from dbat.skills import Skill
from dbat.util.rng import rand_number

__all__ = ["CmdSelfdestruct"]


class CmdSelfdestruct(Command):
    """The first time, starts to glow; the next, calms down, unless primed (PlayerFlag.SELFD2), when it explodes on
    whoever is grappled, or else on everyone around."""

    names = (Name("selfdestruct", "selfdest"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        ch = self.ch
        if not self.can():
            return
        if not ch.skill(Skill.SELF_DESTRUCT):
            ch.set_skill_base(Skill.SELF_DESTRUCT, rand_number(self.g, 10, 20))
        held = ch.grappling
        if not has_flag(ch, PlayerFlag.SELFD):
            self.tell(texts.GLOWS)
            set_flag(ch, PlayerFlag.SELFD, True)
        elif not has_flag(ch, PlayerFlag.SELFD2):
            self.calm_down()
        elif held is None:
            self.explode()
        elif ch.can_kill(held, None, 3):
            self.explode_on(held)
        else:
            self.calm_down("You can't kill them, the immortals won't allow it!\r\n")

    def can(self) -> bool:
        ch = self.ch
        if ch.is_npc():
            return False
        why = ""
        if ch.in_arena():
            why = "You can not use self destruct in the arena.\r\n"
        elif has_flag(ch, AffFlag.SPIRIT):
            why = "You are already dead!\r\n"
        elif ch.total_level() < 9:
            why = "You can't self destruct while protected by the newbie shield!\r\n"
        elif ch.con_sdcooldown > 0:
            why = "Your body is still recovering from the last self destruct!\r\n"
        if why:
            self.send(why)
        return not why

    def tell(self, texts: tuple[str, str]) -> None:
        act(self.g, texts[0], True, self.ch, None, None, act_target(act_to.actor))
        act(self.g, texts[1], True, self.ch, None, None, act_target(act_to.room))

    def calm_down(self, why: str = "") -> None:
        self.tell(texts.CALMS)
        if why:
            self.send(why)
        set_flag(self.ch, PlayerFlag.SELFD, False)

    def blast(self, *, wide: bool) -> int:
        """The blast: the charge, 60% of the base PL and the base ST (half again for a wide one), all spent."""
        ch = self.ch
        damage = int(ch.charge + ch.basepl * 0.6) + ch.basest
        ch.charge = 0
        if wide:
            damage = int(damage * 1.5)
        ch.lose_health_percent(1, 1)
        ch.set_suppressed(0)
        ch.suppression = 0
        return damage

    def explode_on(self, held: Character) -> None:
        ch = self.ch
        damage = self.blast(wide=False)
        act_triple(self.g, texts.ON_ONE, ch, None, held)
        Hit(ch, held, damage, DamageSort.KI).deal()
        self.spent()
        self.recovers_slowly()
        if (ch.race is Race.MAJIN or ch.race is Race.BIO) and ch.life > 0.5:
            ch.lose_life_force_percent(2, -1)
            set_flag(ch, PlayerFlag.GOOP, True)
            ch.gooptime = 70
        else:
            die(ch, None)
        self.learn()

    def explode(self) -> None:
        g, ch = self.g, self.ch
        damage = self.blast(wide=True)
        self.tell(texts.EXPLODES)
        for vict in room_people(g, ch.in_room):
            if vict is ch or not ch.can_kill(vict, None, 3) or has_flag(vict, MobFlag.NOKILL):
                continue
            act_triple(g, texts.CAUGHT, ch, None, vict)
            Hit(ch, vict, damage, DamageSort.KI).deal()
        self.recovers_slowly()
        die(ch, None)  # quirk: before the flags are cleared, unlike above
        self.spent()
        self.learn()

    def spent(self) -> None:
        set_flag(self.ch, PlayerFlag.SELFD, False)
        set_flag(self.ch, PlayerFlag.SELFD2, False)

    def recovers_slowly(self) -> None:
        if has_flag(self.ch, PlayerFlag.IMMORTAL):
            self.ch.con_sdcooldown = 600

    def learn(self) -> None:
        """Each teaches it: quirk: it becomes the skill and a roll, unless twice the skill and the roll is more than
        100, when it becomes 100."""
        skill = self.ch.skill(Skill.SELF_DESTRUCT)
        num = rand_number(self.g, 10, 20) + skill
        self.ch.set_skill_base(Skill.SELF_DESTRUCT, num if skill + num <= 100 else 100)
