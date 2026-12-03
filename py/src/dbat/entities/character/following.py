"""Character methods: following (PYTHON_PORT.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false
# ruff: noqa: E501 - made from the C++ one for one (as character_utils.py was)

from __future__ import annotations

from typing import TYPE_CHECKING

from dbat.consts import ConnectionState
lazy from dbat.consts import AffFlag, act_to
lazy from dbat.entities import Character
lazy from dbat.entities.character_utils import PARTY_EXCOL, PARTY_EXHAUST, PARTY_PLCOL, party_member
lazy from dbat.entities.flags import has_flag
lazy from dbat.util.formatting import str_format
lazy from dbat.util.log import mud_log
lazy from dbat.util.stringutils import add_commas

if TYPE_CHECKING:
    pass

__all__ = ["Following"]


class Following:
    __slots__ = ()

    def follow(self: Character, leader: Character) -> None:
        """ch follows leader. Do NOT call this before having checked if a circle of followers will arise."""
        g = self.world
        from dbat.net.messages import act, act_target

        if self.master is not None:
            mud_log("SYSERR: Assertion failed at add_follower()!")  # the C++'s core_dump()
            return

        self.master = leader
        leader.follower_ids.add(self.id)

        act(g, "You now follow $N.", False, self, None, leader, act_target(act_to.actor))
        if self.in_room is not None and leader.in_room is not None and leader.can_see(self):
            act(g, "$n starts following you.", True, self, None, leader, act_target(act_to.vict))
            act(g, "\r\n$n starts to follow $N.", True, self, None, leader, act_target(act_to.notvict))

    def stop_following(self: Character) -> None:
        """Called when stop following persons, or stopping charm. This will NOT do if a character quits/dies!!"""
        g = self.world
        from dbat.net.messages import act, act_target

        master = self.master
        if master is None:
            mud_log("SYSERR: Assertion failed at stop_follower()!")  # the C++'s core_dump()
            return

        act(g, "You stop following $N.", False, self, None, master, act_target(act_to.actor))
        act(g, "$n stops following $N.", True, self, None, master, act_target(act_to.notvict))
        if not (master.is_dead() or (master.desc is not None and master.desc.connected == ConnectionState.MENU)):
            act(g, "$n stops following you.", True, self, None, master, act_target(act_to.vict))

        if self.has_group():
            self.combatexpertise = 0

        master.follower_ids.remove(self.id)
        self.master = None

    def drop_followers(self: Character) -> None:
        """Called when a character that follows/is followed dies."""

        if self.master is not None:
            self.stop_following()
        for fol in self.followers:
            fol.stop_following()

    def would_follow_in_circle(self: Character, victim: Character) -> bool:
        """Whether ch following victim would make a circle."""

        k: Character | None = victim
        while k is not None:
            if k is self:
                return True
            k = k.master
        return False

    def has_group(self: Character) -> bool:
        if not has_flag(self, AffFlag.GROUP):
            return False
        if self.follower_ids:
            return any(has_flag(fol, AffFlag.GROUP) for fol in self.followers)
        master = self.master
        if master is not None:
            return has_flag(master, AffFlag.GROUP)
        return False

    def party_health_report(self: Character) -> str:
        """The group's health, four members across, for the prompt."""
        g = self.world
        if not has_flag(self, AffFlag.GROUP):
            return ""
        if not self.follower_ids and self.master is None:
            return ""

        party: list[Character] = []
        health: list[tuple[int, int, int, int]] = []

        def add(member: Character) -> None:
            party.append(member)
            health.append(party_member(g, member))

        if self.follower_ids:
            heading = str_format("@D[@BG@D]-------@mF@D------- -------@mF@D------- -------@mF@D------- -------@mF@D-------[@BG@D] <@RV@Y{}@R>@n\n",
                                 add_commas(self.combatexpertise))  # fmt: skip
            count = 0
            for fol in self.followers:
                if not has_flag(fol, AffFlag.GROUP):
                    continue
                if fol is not self:
                    count += 1
                    if count <= 4:
                        add(fol)
        else:
            master = self.master
            if master is None or not has_flag(master, AffFlag.GROUP):
                return ""
            heading = (
                "@D[@BG@D]-------@YL@D------- -------@mF@D------- -------@mF@D------- -------@mF@D-------[@BG@D]@n\n"
            )
            add(master)
            count = 1
            for foll in master.followers:
                if not has_flag(foll, AffFlag.GROUP):
                    continue
                if foll is not self:
                    count += 1
                    if count <= 4:
                        add(foll)

        names = [self.introduced_name(party[i]) if i < len(party) else "Empty" for i in range(4)]
        stats = [health[i] if i < len(health) else (0, 4, 0, 8) for i in range(4)]
        result2 = str_format("@D[@BR@D]@C{:<15} {:<15} {:<15} {:<15}@D[@BR@D]@n\n", *names)
        result3 = str_format("@D[@BO@D]@RPL@D:{}{:>11d}@w{} @RPL@D:{}{:>11d}@w{} @RPL@D:{}{:>11d}@w{} @RPL@D:{}{:>11d}@w{}@D[@BO@D]@n\n",
                             *[x for p, c, _, _ in stats for x in (PARTY_PLCOL[c], p, "%")])  # fmt: skip
        result4 = str_format("@D[@BU@D]@cCharge@D:@B{:>7d}@w{} @cCharge@D:@B{:>7d}@w{} @cCharge@D:@B{:>7d}@w{} @cCharge@D:@B{:>7d}@w{}@D[@BU@D]@n\n",
                             *[x for _, _, k, _ in stats for x in (k, "%")])  # fmt: skip
        result5 = str_format("@D[@BP@D]@gSt@D:{}{:>12} @gSt@D:{}{:>12} @gSt@D:{}{:>12} @gSt@D:{}{:>12}@D[@BP@D]@n",
                             *[x for _, _, _, st in stats for x in (PARTY_EXCOL[st], PARTY_EXHAUST[st])])  # fmt: skip
        self.temp_prompt = str_format("{}{}{}{}{}\n", heading, result2, result3, result4, result5)
        return self.temp_prompt
