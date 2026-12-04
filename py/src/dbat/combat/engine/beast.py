"""Beasts' attacks: much like strikes, but for how they aim, what they hurt, and that a zanzoken doesn't end a combo."""

from __future__ import annotations

from typing import ClassVar, Final

from dbat.combat.engine.attack import Attack
from dbat.combat.engine.strike import Strike
from dbat.combat.kinds import AttackKind, HitSpot
from dbat.consts import FindFlag
from dbat.entities.room_utils import room_contents_slot
from dbat.skills import Skill
from dbat.structs import id_list
lazy from dbat.systems.search import get_char_vis, get_obj_in_list_vis, search_target

__all__ = ["BeastAttack"]

# quirk: what is worn where a hit lands, by its place, isn't where it's told to land
_WORN: Final = (HitSpot.HEAD, HitSpot.BODY, HitSpot.BODY, HitSpot.ARM, HitSpot.LEG)


class BeastAttack(Strike):
    required = (*Attack.required, "stamina_share", "needs_share")
    skill = Skill.KNEE
    kind = AttackKind.HEELDROP
    block_kind = AttackKind.SLAM
    ki_aim = True

    needs_share: ClassVar[int]  # it costs a 1/stamina_share of the user's power level in stamina, and needs a 1/this
    surer: ClassVar[int] = 0  # added to the chance
    can_parry: ClassVar[bool] = False  # the victim can, with a counterblow

    @classmethod
    def key(cls) -> str:
        return cls.name_list()[0].text if cls.names else cls.title

    # ---- before it is made ----

    def prepare(self) -> bool:
        ch = self.ch
        self.stcost = self.stamina_cost()
        if not self.able() or (not self.word and not ch.fighting):
            return False
        if not ch.has_points_for(0, ch.effective_maximum_power_level() // self.needs_share):
            return False
        self.roll = self.skill_roll()
        return self.find_target()

    def stamina_cost(self) -> int:
        return self.ch.effective_maximum_power_level() // self.stamina_share

    def able(self) -> bool:
        return self.ch.is_npc() and self.ch.can_bear_gravity()

    def skill_roll(self) -> int:
        return self.ch.skill_for_attempt(self.skill)

    def find_target(self) -> bool:
        """(saying nothing if there is none)"""
        g, ch = self.g, self.ch
        self.obj = None
        vict = get_char_vis(g, ch, search_target(self.word), FindFlag.CHAR_ROOM) if self.word else None
        if vict is None:
            foe = ch.fighting
            vict = foe if foe is not None and foe.in_room == ch.in_room else None
        if vict is not None:
            self.vict = vict
            return True
        self.obj = get_obj_in_list_vis(g, ch, search_target(self.word), room_contents_slot(g, ch.in_room) or id_list())
        return self.obj is not None

    # ---- at someone ----

    def practise(self) -> None:
        """They don't."""

    def to_hit(self) -> int:
        return self.ch.chance_to_hit()

    def aim(self) -> None:
        super().aim()
        self.chance += self.surer

    def vanished(self) -> None:
        self.pay(self.stcost // 2)
        self.tire_victim(200)

    def parries(self) -> bool:
        return self.can_parry and super().parries()

    def landed(self) -> None:
        self.land()
        self.pay(self.stcost)
        self.after_hit()

    def worn_spot(self) -> HitSpot:
        return _WORN[self.place - 1]
