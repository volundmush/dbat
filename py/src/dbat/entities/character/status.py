"""Character methods: status (PORT_HISTORY.md §8.8). A mixin: Character (or MobTemplate, for the
*Template class) inherits it; its methods annotate self as that class, which pyright allows only
with reportGeneralTypeIssues off here."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

from dbat.consts import AdminLevel, BonusTrait, Condition, LogLevel, NewsBoard, Position, Stat
from dbat.entities.location import NOWHERE, Location
from dbat.sparse import set_or_drop
lazy from dbat.consts import (
    SHADOW_DRAGON1_VNUM,
    SHADOW_DRAGON2_VNUM,
    SHADOW_DRAGON3_VNUM,
    SHADOW_DRAGON4_VNUM,
    SHADOW_DRAGON5_VNUM,
    SHADOW_DRAGON6_VNUM,
    SHADOW_DRAGON7_VNUM,
    MobFlag,
    PlayerFlag,
    PrefFlag,
)
lazy from dbat.entities import Character, MobTemplate, Zone
lazy from dbat.entities.character import PlayerSpecials
lazy from dbat.entities.character_utils import DEFAULT_ADMIN_FLAGS
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.senseis import Sensei
lazy from dbat.systems.aliases import Alias
lazy from dbat.systems.search import is_name
lazy from dbat.util.log import mud_log, mudlog
lazy from dbat.vnum import mob_vnum, raw_or_none

__all__ = ["Status", "StatusTemplate"]


class Status:
    __slots__ = ()

    def can_edit_zone(self: Character, zone: Zone | None) -> bool:
        """(oasis.cpp) Whether this builder may edit the zone: a high enough admin, one of its builders, or its
        assigned builder."""
        # no access if called with bad arguments
        if self.desc is None or self.is_npc() or zone is None:
            return False
        # always access if ch is high enough level
        if self.admlevel >= AdminLevel.GREATER_GOD:
            return True
        # always access if a player helped build the zone in the first place
        if is_name(self.display_name(), zone.builders):
            return True
        own = self.olc_zone
        # no access if you haven't been assigned a zone
        if own is None:
            return False
        # no access if you're not at least LVL_BUILDER
        if self.admlevel < AdminLevel.BUILDER:
            return False
        # always access if you're assigned to this zone
        return self.world.zones.find(own) is zone

    def can_edit_prototype(self: Character) -> bool:
        """Whether this builder may edit mobs, objects, triggers, shops and guilds: any of them, being a Builder or
        higher (they belong to no zone)."""
        return self.desc is not None and not self.is_npc() and self.admlevel >= AdminLevel.BUILDER

    def send(self: Character, text: str) -> int:
        """Sends ch the text: nothing for a character with no session."""
        if self.desc is not None and text:
            return self.desc.send(text)
        return 0

    def clear_screen(self: Character) -> None:
        """Clears ch's screen: nothing for a character with no session."""
        if self.desc is not None:
            self.desc.clear_screen()

    def sensei_ranks(self: Character, whichclass: Sensei | int) -> int:
        """Every class's ranks are the character's level: kept, as prestige classes are off."""
        return self.total_level()

    def is_dead(self: Character) -> bool:
        return has_flag(self, PlayerFlag.NOTDEADYET) or has_flag(self, MobFlag.NOTDEADYET)

    def is_newbie(self: Character) -> bool:
        return self.total_level() < 9

    def is_assassin(self: Character) -> bool:
        return self.total_level() > 0  # (every class's ranks are the level: see char_get_class_ranks)

    def has_class_ranks(self: Character) -> bool:
        return self.total_level() > 0  # (every class's ranks are the level: see char_get_class_ranks)

    def _is_shadow_dragon_vnum(self: Character, vnum: mob_vnum) -> bool:
        return self.is_npc() and self.mob_vnum() == vnum

    def is_shadow_dragon(self: Character, n: int) -> bool:
        """Whether this is shadow dragon n, 1 to 7 (char_is_shadow_dragon1() ... 7())."""
        vnums = (SHADOW_DRAGON1_VNUM, SHADOW_DRAGON2_VNUM, SHADOW_DRAGON3_VNUM, SHADOW_DRAGON4_VNUM,
                 SHADOW_DRAGON5_VNUM, SHADOW_DRAGON6_VNUM, SHADOW_DRAGON7_VNUM)  # fmt: skip
        return self._is_shadow_dragon_vnum(vnums[n - 1])

    def player_flags(self: Character) -> PlayerFlag:
        """A PC's player flags; an NPC's read as none (and what's written to them is lost, as the C++'s static is)."""
        ps = self.player_data("player_flags")
        return ps.player_flags if ps is not None else PlayerFlag(0)

    def set_player_flag(self: Character, flag: PlayerFlag, on: bool) -> None:
        """Sets or clears a PC's player flag; an NPC's is lost (logged), as char_get_player_flags() reads it."""
        ps = self.player_data("player_flags")
        if ps is not None:
            ps.player_flags = ps.player_flags.with_flag(flag, on)

    def preferences(self: Character) -> PrefFlag:
        """A PC's preferences; an NPC's read as none (and what's written to them is lost)."""
        ps = self.player_data("pref")
        return ps.pref if ps is not None else PrefFlag(0)

    def racial_preference(self: Character) -> int:
        return self.player_specials.racial_pref if self.player_specials is not None else 0

    def aliases(self: Character) -> list[Alias] | None:
        ps = self.player_data("aliases")
        return ps.aliases if ps is not None else None

    def special_procedure(self: Character) -> object | None:
        """The special procedure of ch's prototype, if ch is a mob."""
        g = self.world
        if not self.is_mob():
            return None
        ix = g.mob_proto(self.nr)
        assert ix is not None
        return ix.func

    def set_admin_level(self: Character, value: AdminLevel) -> None:
        """ch promoted or demoted to admin level value, a level at a time, with each level's flags."""
        g = self.world
        from dbat.systems.local_limits import run_autowiz

        orig = self.admlevel
        if self.admlevel == value:
            return
        if self.admlevel < value:  # Promotion
            mudlog(
                g,
                LogLevel.BRIEF,
                max(AdminLevel.IMMORTAL, self.invis_level),
                True,
                f"{self.display_name()} promoted from {self.admlevel.label} to {value.label}",
            )
            while self.admlevel < value:
                self.admlevel = AdminLevel(self.admlevel + 1)
                for f in DEFAULT_ADMIN_FLAGS[self.admlevel]:
                    set_flag(self, f, True)
            run_autowiz(g)
            if orig < AdminLevel.IMMORTAL <= value:
                for f in (PrefFlag.LOG2, PrefFlag.HOLYLIGHT, PrefFlag.ROOMFLAGS, PrefFlag.AUTOEXIT):
                    set_flag(self, f, True)
            if self.admlevel >= AdminLevel.IMMORTAL:
                for i in Condition:
                    self.set_condition(i, -1)
                set_flag(self, PrefFlag.HOLYLIGHT, True)
            return
        # Demotion
        mudlog(
            g,
            LogLevel.BRIEF,
            max(AdminLevel.IMMORTAL, self.invis_level),
            True,
            f"{self.display_name()} demoted from {self.admlevel.label} to {value.label}",
        )
        while self.admlevel > value:
            for f in DEFAULT_ADMIN_FLAGS[self.admlevel]:
                set_flag(self, f, False)
            self.admlevel = AdminLevel(self.admlevel - 1)
        run_autowiz(g)
        if orig >= AdminLevel.IMMORTAL > value:
            for f in (PrefFlag.LOG1, PrefFlag.LOG2, PrefFlag.NOHASSLE, PrefFlag.HOLYLIGHT, PrefFlag.ROOMFLAGS):
                set_flag(self, f, False)

    def unlink_from_affect_list(self: Character) -> None:
        g = self.world
        g.affect_list.remove(self.id, self)

    def is_playing_song(self: Character) -> bool:
        """Whether ch is playing a song, telling them so."""
        if self.song is not None:
            self.send("You are currently playing a song! Enter the song command in order to stop!\r\n")
            return True
        return False


class StatusTemplate:
    __slots__ = ()

    def check_strings(self: MobTemplate) -> None:
        """A prototype's empty string gets "An undefined string." in its place, logged."""
        g = self.world
        index = g.mob_proto(self.nr)
        assert index is not None
        for field, what in (
            ("long_descr", "long description"),
            ("description", "detailed description"),
            ("name", "alias list"),
            ("short_descr", "short description"),
        ):
            if not getattr(self, field):
                mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, f"GenOLC: Mob #{index.vnum} has an invalid {what}.")
                setattr(self, field, "An undefined string.")

    def is_npc(self: MobTemplate) -> bool:
        """No player_specials is what makes a character an NPC (a prototype is one: it has none)."""
        return not isinstance(self, Character) or self.player_specials is None

    def is_mob(self: MobTemplate) -> bool:
        """An NPC with a prototype (a prototype goes only after every copy of it)."""
        return self.is_npc() and self.nr is not None

    def mob_vnum(self: MobTemplate) -> mob_vnum | None:
        return self.nr if self.is_mob() else None

    def total_level(self: MobTemplate) -> int:
        return self.level + self.level_adj + self.race_level

    def is_awake(self: MobTemplate) -> bool:
        return self.position > Position.SLEEPING

    def player_data(self: Character, field: str) -> PlayerSpecials | None:
        """A PC's player_specials; for an NPC, logs which field was wanted and gives None (ps_of(); the C++ logs a
        backtrace too)."""
        if self.player_specials is not None:
            return self.player_specials
        mud_log(f"SYSERR: player-only field '{field}' used on NPC {self.short_descr} (#{raw_or_none(self.nr)})")
        return None

    def has_bonus(self: Character, trait: BonusTrait) -> bool:
        """Whether it has a trait, good or bad."""
        return self.bonuses.get(trait, 0) > 0

    def bonus(self: Character, trait: BonusTrait) -> int:
        """A trait's count: 0 for one it hasn't, 1 for a good one chosen, 2 for a bad one."""
        return self.bonuses.get(trait, 0)

    def set_bonus(self: Character, trait: BonusTrait, count: int) -> None:
        set_or_drop(self.bonuses, trait, count, 0)

    def training(self: Character, stat: Stat) -> int:
        """A player's progress towards a point of an ability; for an NPC, logged, and 0."""
        ps = self.player_data(f"train{stat.short}")
        return ps.training.get(stat, 0) if ps is not None else 0

    def set_training(self: Character, stat: Stat, v: int) -> None:
        ps = self.player_data(f"train{stat.short}")
        if ps is not None:
            set_or_drop(ps.training, stat, v, 0)

    def last_read(self: Character, board: NewsBoard) -> int:
        """When it last looked at a board; 0 for never."""
        return self.news_read.get(board, 0)

    def set_last_read(self: Character, board: NewsBoard, when: int) -> None:
        set_or_drop(self.news_read, board, when, 0)

    def buoy(self: Character, n: int) -> Location:
        """Where its buoy n (1 to 3) floats; NOWHERE for one it hasn't launched."""
        return self.buoys.get(n, NOWHERE)

    def set_buoy(self: Character, n: int, where: Location) -> None:
        set_or_drop(self.buoys, n, where or None)

    def condition(self: Character, i: Condition) -> int:
        """A player's hunger, thirst or drunkenness; an NPC's is 0, logged."""
        ps = self.player_data("conditions")
        return ps.conditions.get(i, 0) if ps is not None else 0

    def set_condition(self: Character, i: Condition, v: int) -> None:
        ps = self.player_data("conditions")
        if ps is not None:
            set_or_drop(ps.conditions, i, v, 0)

    def set_racial_preference(self: Character, v: int) -> None:
        ps = self.player_data("racial_pref")
        if ps is not None:
            ps.racial_pref = v
