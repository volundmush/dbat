"""The toggles: each command turns one flag (or setting) over and says how it is now."""

from __future__ import annotations

from typing import ClassVar

from dbat.commands.base import Command, Name
from dbat.consts import (
    AdminLevel,
    AffFlag,
    FightPreference,
    LogLevel,
    PlayerFlag,
    Position,
    PrefFlag,
    act_to,
)
from dbat.db.etc.mail_file import has_mail
from dbat.entities.flags import has_flag, toggle_flag
from dbat.net.messages import act, act_target
from dbat.skills import Skill
from dbat.systems.guild import slot_count
from dbat.util.log import mudlog
from dbat.util.rng import rand_number
from dbat.vnum import raw_or_none


class Toggle(Command):
    """Flips one flag and reports the new state, off or on."""

    priority = 10
    flag: ClassVar[PrefFlag | AffFlag]
    off: ClassVar[str] = ""
    on: ClassVar[str] = ""

    def refused(self) -> bool:
        """Whether it can't be flipped now (having said why)."""
        return False

    def flip(self) -> bool:
        """Turns it over: whether it's on now."""
        return toggle_flag(self.ch, self.flag)

    def announce(self) -> None:
        """What more is done once it has flipped, before the new state is reported."""

    def execute(self) -> None:
        if self.ch.is_npc() or self.refused():
            return
        on = self.flip()
        self.announce()
        self.ch.send("{}", self.on if on else self.off)


class CmdAfk(Toggle):
    names = ("afk",)
    flag = PrefFlag.AFK
    off = "AFK flag is now off.\r\n"
    on = "AFK flag is now on.\r\n"

    def announce(self) -> None:
        g, ch = self.g, self.ch
        if has_flag(ch, PrefFlag.AFK):
            act(g, "$n has gone AFK.", True, ch, None, None, act_target(act_to.room))
            return
        act(g, "$n has come back from AFK.", True, ch, None, None, act_target(act_to.room))
        if has_mail(g, ch.idnum):
            ch.send("You have mail waiting.\r\n")


class CmdAutogold(Toggle):
    names = (Name("autogold", "autogo"),)
    flag = PrefFlag.AUTOGOLD
    off = "Autogold disabled.\r\n"
    on = "Autogold enabled.\r\n"


class CmdAutoloot(Toggle):
    names = (Name("autoloot", "autolo"),)
    flag = PrefFlag.AUTOLOOT
    off = "Autoloot disabled.\r\n"
    on = "Autoloot enabled.\r\n"


class CmdAutosplit(Toggle):
    names = (Name("autosplit", "autosp"),)
    min_admin = AdminLevel.IMMORTAL
    flag = PrefFlag.AUTOSPLIT
    off = "Autosplit disabled.\r\n"
    on = "Autosplit enabled.\r\n"


class CmdBrief(Toggle):
    names = (Name("brief", "br"),)
    flag = PrefFlag.BRIEF
    off = "Brief mode off.\r\n"
    on = "Brief mode on.\r\n"


class CmdBuildwalk(Toggle):
    names = ("buildwalk",)
    min_position = Position.STANDING
    min_admin = AdminLevel.IMMORTAL
    flag = PrefFlag.BUILDWALK
    off = "Buildwalk Off.\r\n"
    on = "Buildwalk On.\r\n"

    def refused(self) -> bool:
        if self.ch.admlevel >= AdminLevel.IMMORTAL:
            return False
        self.ch.send("Immortals only, sorry.\r\n")
        return True

    def announce(self) -> None:
        ch = self.ch
        mudlog(
            self.g,
            LogLevel.COMPLETE,
            ch.total_level(),
            True,
            "OLC: {} turned buildwalk {}. Allowed zone {:d}",
            ch.display_name(),
            "on" if has_flag(ch, PrefFlag.BUILDWALK) else "off",
            raw_or_none(ch.olc_zone),
        )


class CmdCarve(Toggle):
    names = (Name("carve", "carv"),)
    min_position = Position.SLEEPING
    flag = PrefFlag.CARVE
    off = "You will no longer worry about acquiring steaks from animals.\r\n"
    on = "You will now acquire steaks from animal if you can.\r\n"


class CmdClsolc(Toggle):
    names = ("clsolc",)
    min_admin = AdminLevel.BUILDER
    flag = PrefFlag.CLS
    off = "Will no longer clear screen in OLC.\r\n"
    on = "Will now clear screen in OLC.\r\n"


class CmdCompact(Toggle):
    names = ("compact",)
    flag = PrefFlag.COMPACT
    off = "Compact mode off.\r\n"
    on = "Compact mode on.\r\n"


class CmdHealth(Toggle):
    names = (Name("health", "hea"),)
    flag = PrefFlag.GHEALTH
    off = "You will no longer view group health.\r\n"
    on = "You will now view group health.\r\n"


class CmdHide(Toggle):
    names = ("hide",)
    min_position = Position.RESTING
    min_level = 1
    flag = AffFlag.HIDE
    off = "You will no longer attempt to stay hidden.\r\n"
    on = "You will try to stay hidden.\r\n"

    def refused(self) -> bool:
        g, ch = self.g, self.ch
        ki_user = ch.preference == FightPreference.KI
        if (
            (ch.charge > 0 and not ki_user)
            or (ch.charge > ch.maximum_ki() * 0.1 and ki_user)
            or has_flag(ch, PlayerFlag.POWERUP)
            or has_flag(ch, AffFlag.FLYING)
        ):
            ch.send("You stand out too much to hide right now!\r\n")
            return True
        if has_flag(ch, PlayerFlag.HEALT):
            ch.send("You are inside a healing tank!\r\n")
            return True
        if ch.skill(Skill.HIDE):
            return False
        if slot_count(ch) + 1 > ch.skill_slots:
            ch.send("@RYou need more skill slots in order to learn this skill.@n\r\n")
            return True
        ch.send("@GYou learn the very minimal basics to hiding.@n\r\n")
        ch.set_skill_base(Skill.HIDE, rand_number(g, 1, 5))
        return False


class CmdHints(Toggle):
    names = ("hints",)
    flag = PrefFlag.HINTS
    off = "You will no longer receive automatic hints.\r\n"
    on = "You will now receive automatic hints.\r\n"


class CmdHolylight(Toggle):
    names = (Name("holylight", "holy"),)
    min_admin = AdminLevel.IMMORTAL
    flag = PrefFlag.HOLYLIGHT
    off = "HolyLight mode off.\r\n"
    on = "HolyLight mode on.\r\n"


class CmdIhealth(Toggle):
    names = (Name("ihealth", "ihea"),)
    flag = PrefFlag.IHEALTH
    off = "You will no longer view item health.\r\n"
    on = "You will now view item health.\r\n"


class CmdInstruct(Toggle):
    names = (Name("instruct", "instruc"),)
    min_position = Position.STANDING
    flag = PrefFlag.INSTRUCT
    off = "You will no longer instruct those you spar with.\r\n"
    on = "You will now instruct those you spar with.\r\n"


class CmdLkeep(Toggle):
    names = (Name("lkeep", "lkee"),)
    flag = PrefFlag.LKEEP
    off = "You will no longer keep cybernetic limbs with death.\r\n"
    on = "You will now keep cybernetic limbs with death.\r\n"


class CmdNocompress(Toggle):
    names = ("nocompress",)
    flag = PrefFlag.NOCOMPRESS
    off = "Compression will be used if your client supports it.\r\n"
    on = "Compression will not be used even if your client supports it.\r\n"

    def refused(self) -> bool:
        if self.g.config_info.play.enable_compression:
            return False
        self.ch.send("Sorry, compression is globally disabled.\r\n")
        return True


class CmdNoeq(Toggle):
    names = ("noeq",)
    flag = PrefFlag.NOEQSEE
    off = "You will now see equipment when looking at someone.\r\n"
    on = "You will no longer see equipment when looking at someone.\r\n"


class CmdNolin(Toggle):
    names = ("nolin",)
    flag = PrefFlag.NODEC
    off = "Screen Reader Friendly Mode Deactivated.\r\n"
    on = "Screen Reader Friendly Mode Activated..\r\n"


class CmdNomusic(Toggle):
    names = (Name("nomusic", "nomusi"),)
    priority = 15
    flag = PrefFlag.NOMUSIC
    off = "You will now listen to the music channel.\r\n"
    on = "You will no longer listen to the music channel.\r\n"


class CmdNoooc(Toggle):
    names = ("noooc",)
    flag = PrefFlag.NOGOSS
    off = "You can now hear ooc.\r\n"
    on = "You are now deaf to ooc.\r\n"


class CmdNogive(Toggle):
    names = (Name("nogive", "nogiv"),)
    flag = PrefFlag.NOGIVE
    off = "You will now accept things being given to you.\r\n"
    on = "You will no longer accept things being given to you.\r\n"


class CmdNograts(Toggle):
    names = ("nograts",)
    flag = PrefFlag.NOGRATZ
    off = "You can now hear the congratulation messages.\r\n"
    on = "You are now deaf to the congratulation messages.\r\n"


class CmdNohassle(Toggle):
    names = ("nohassle",)
    min_admin = AdminLevel.IMMORTAL
    flag = PrefFlag.NOHASSLE
    off = "Nohassle disabled.\r\n"
    on = "Nohassle enabled.\r\n"


class CmdNomail(Toggle):
    names = ("nomail",)
    flag = PrefFlag.NMWARN
    off = "You will now be told that you have mail on prompt.\r\n"
    on = "You will no longer be told that you have mail on prompt.\r\n"


class CmdNonewbie(Toggle):
    names = ("nonewbie",)
    flag = PrefFlag.NOAUCT
    off = "You can now hear newbie.\r\n"
    on = "You are now deaf to newbie.\r\n"


class CmdNoparry(Toggle):
    names = (Name("noparry", "noparr"),)
    flag = PrefFlag.NOPARRY
    off = "You will now parry attacks.\r\n"
    on = "You will no longer parry attacks.\r\n"


class CmdNorepeat(Toggle):
    names = ("norepeat",)
    flag = PrefFlag.NOREPEAT
    off = "You will now have your communication repeated.\r\n"
    on = "You will no longer have your communication repeated.\r\n"


class CmdNoshout(Toggle):
    names = ("noshout",)
    min_position = Position.SLEEPING
    min_level = 1
    flag = PrefFlag.DEAF
    off = "You can now hear shouts.\r\n"
    on = "You are now deaf to shouts.\r\n"


class CmdNosummon(Toggle):
    names = ("nosummon",)
    min_level = 1
    flag = PrefFlag.SUMMONABLE
    off = "You are now safe from summoning by other players.\r\n"
    on = "You may now be summoned by other players.\r\n"


class CmdNotell(Toggle):
    names = ("notell",)
    min_level = 1
    flag = PrefFlag.NOTELL
    off = "You can now hear tells.\r\n"
    on = "You are now deaf to tells.\r\n"


class CmdNowiz(Toggle):
    names = ("nowiz",)
    min_admin = AdminLevel.IMMORTAL
    flag = PrefFlag.NOWIZ
    off = "You can now hear the Wiz-channel.\r\n"
    on = "You are now deaf to the Wiz-channel.\r\n"


class CmdRoomflags(Toggle):
    names = (Name("roomflags", "roomf"),)
    min_admin = AdminLevel.IMMORTAL
    flag = PrefFlag.ROOMFLAGS
    off = "You will no longer see the room flags.\r\n"
    on = "You will now see the room flags.\r\n"


class CmdSlowns(Toggle):
    names = ("slowns",)
    min_admin = AdminLevel.IMPLEMENTOR
    off = "Nameserver_is_slow changed to NO; IP addresses will now be resolved.\r\n"
    on = "Nameserver_is_slow changed to YES; sitenames will no longer be resolved.\r\n"

    def flip(self) -> bool:
        op = self.g.config_info.operation
        op.nameserver_is_slow = not op.nameserver_is_slow
        return op.nameserver_is_slow


class CmdSneak(Toggle):
    names = ("sneak",)
    min_position = Position.STANDING
    min_level = 1
    flag = AffFlag.SNEAK
    off = "You will no longer attempt to be sneaky.\r\n"
    on = "You will try to move as silently as you can.\r\n"


class CmdTest(Toggle):
    names = ("test",)
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        ch = self.ch
        if ch.is_npc():
            return
        if ch.admlevel < AdminLevel.IMMORTAL:
            ch.send("You are not an immortal.\r\n")
            return
        toggle_flag(ch, PrefFlag.TEST)
        ch.send("Okay. Testing is now: {}\r\n", "On" if has_flag(ch, PrefFlag.TEST) else "Off")
        if has_flag(ch, PrefFlag.TEST):
            ch.send("Make sure to remove nohassle as well.\r\n")


class CmdTrackthru(Toggle):
    names = ("trackthru",)
    min_admin = AdminLevel.IMPLEMENTOR
    off = "Will no longer track through doors.\r\n"
    on = "Will now track through doors.\r\n"

    def flip(self) -> bool:
        play = self.g.config_info.play
        play.track_through_doors = not play.track_through_doors
        return play.track_through_doors


class CmdVieworder(Toggle):
    names = (Name("vieworder", "view"),)
    flag = PrefFlag.VIEWORDER
    off = "Viewing newest board messages at top of list.\r\n"
    on = "Viewing newest board messages at bottom of list.\r\n"


class CmdWhohide(Toggle):
    names = ("whohide",)
    flag = PrefFlag.HIDE
    off = "You are no longer hidden from view on the who list and public channels.\r\n"
    on = "You are now hidden from view on the who list and public channels.\r\n"
