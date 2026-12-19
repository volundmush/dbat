"""OasisOLC, guilds, as libs/dbat/src/olc/gedit.cpp: the guild editor, a copy of one guild put into the world when
saved."""

from __future__ import annotations

from collections.abc import Iterable
from enum import Enum

from dbat.consts import (
    NUM_FEATS_DEFINED,
    NUM_TRADERS,
    AdminLevel,
    ConnectionState,
    ContextHelp,
    LogLevel,
    TradeFlag,
    guild_default_no_gold,
    guild_default_no_skill,
)
from dbat.entities import Guild, Zone
from dbat.olc.editor import Answer, Editor, yes_or_no
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.text_editor import smash_tilde
from dbat.skills import Skill
from dbat.storage import history
from dbat.storage.world import save_guilds
from dbat.structs import guild_vnum, mob_vnum
from dbat.systems.spec_procs import guild as guild_proc
from dbat.util.asserts import nn
from dbat.util.cscan import scan_float
from dbat.util.log import mudlog
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none
lazy from dbat.net.session import GameSession

__all__ = ["GuildEditor", "start_guild_editor"]


class _Teaching(Enum):
    """The three lists a guild teaches from, each toggled by number"""

    FEATS = ("Feats known:\r\n", "\r\nEnter feat num, 0 to quit:  ", None)  # no help: there is none
    SKILLS = ("Skills known:\r\n", "\r\nEnter skill num, 0 to quit:  ", ContextHelp.GEDIT_SELECT_SKILLS)
    LANGUAGES = ("Skills known:\r\n", "\r\nEnter skill num, 0 to quit:  ", ContextHelp.GEDIT_SELECT_LANGS)

    def __init__(self, heading: str, prompt: str, help: ContextHelp | None) -> None:
        self.heading = heading
        self.prompt = prompt
        self.help = help

    def skills(self) -> Iterable[Skill]:
        """The skills the list holds, in order (no entry was ever a language)"""
        return Skill if self is _Teaching.SKILLS else ()


_GM, _NO_SKILL, _NO_CASH, _OPEN, _CLOSE, _CHARGE, _MIN_LEVEL, _WITH_WHO, _FEATS, _SKILLS = fields(
    Guild,
    Field("gm", FieldKind.VNUM, "Guild Master", ContextHelp.GEDIT_TRAINER),
    Field("no_such_skill", FieldKind.TEXT, "Doesn't know skill", ContextHelp.GEDIT_NO_SKILL),
    Field("not_enough_gold", FieldKind.TEXT, "Player no gold", ContextHelp.GEDIT_NO_CASH),
    Field("open", FieldKind.NUMBER, "Open", ContextHelp.GEDIT_OPEN, low=0, high=28),
    Field("close", FieldKind.NUMBER, "Close", ContextHelp.GEDIT_CLOSE, low=0, high=28),
    Field("charge", FieldKind.DECIMAL, "Charge", ContextHelp.GEDIT_CHARGE),
    Field("minlvl", FieldKind.NUMBER, "Minlvl", ContextHelp.GEDIT_MINLVL, low=0),
    Field("with_who", FieldKind.FLAGS, "Who to Train", ContextHelp.GEDIT_NO_TRAIN, choices=TradeFlag),
    Field("feats", FieldKind.LIST, "Feats Menu"),
    Field("skills", FieldKind.LIST, "Skills Menu", ContextHelp.GEDIT_SELECT_SKILLS),
)


_HOUR = "When does this shop {} (a day has 28 hours) ? \r\nEnter new value : "


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


class GuildEditor(Editor):
    """The guild editor: a copy of one guild, put into the world when saved"""

    def __init__(self, d: GameSession) -> None:
        super().__init__(d)
        self.zone: Zone | None = None
        self.number = guild_vnum(0)  # set before the editor is shown
        self.guild = Guild(d.world)
        self.changed = False

    def log_leave(self) -> None:
        self.log_stops_editing(nn(self.zone).number)

    def edit_new(self) -> None:
        guild = self.guild = Guild(self.world)
        guild.gm = None
        guild.close = 28
        guild.charge = 1.0
        guild.no_such_skill = guild_default_no_skill
        guild.not_enough_gold = guild_default_no_gold

    def done(self) -> None:
        """Something was changed: back to the main menu"""
        self.changed = True
        self.menu()

    def menu(self) -> None:
        g = self.world
        guild = self.guild
        self.clear_screen()
        master = nn(g.mob_proto(guild.gm)) if guild.gm is not None else None
        self.send(
            f"-- Guild Number: [@c{self.number}@n]\r\n"
            f"@g 0@n) Guild Master : [@c{master.vnum.value if master is not None else -1}@n] "
            f"@y{master.short_descr if master is not None else 'None'}\r\n"
            f"@g 1@n) Doesn't know skill:\r\n @y{guild.no_such_skill}\r\n"
            f"@g 2@n) Player no gold:\r\n @y{guild.not_enough_gold}\r\n"
            f"@g 3@n) Open   :  [@c{guild.open}@n]\r\n"
            f"@g 4@n) Close  :  [@c{guild.close}@n]\r\n"
            f"@g 5@n) Charge :  [@c{guild.charge:>3.1f}@n]\r\n"
            f"@g 6@n) Minlvl :  [@c{guild.minlvl}@n]\r\n"
            f"@g 7@n) Who to Train:  @c{guild.with_who.label_list() or 'None '}\r\n"
            "@g 8@n) Feats Menu\r\n@g 9@n) Skills Menu\r\n@g B@n) Languages Menu\r\n@g Q@n) Quit\r\nEnter Choice : "
        )
        self.ask(self.main_choice, help=ContextHelp.GEDIT_MAIN_MENU)

    def main_choice(self, line: str) -> None:
        match line[:1].lower():
            case "0":
                self.ask_number(self.set_trainer, "Enter vnum of guild master : ", _GM.help)
            case "1":
                self.ask(self.set_message(_NO_SKILL), "\r\nEnter new text :\r\n] ", _NO_SKILL.help)
            case "2":
                self.ask(self.set_message(_NO_CASH), "\r\nEnter new text :\r\n] ", _NO_CASH.help)
            case "3":
                self.ask_number(self.set_hour(_OPEN), _HOUR.format("open"), _OPEN.help)
            case "4":
                self.ask_number(self.set_hour(_CLOSE), _HOUR.format("close"), _CLOSE.help)
            case "5":
                self.ask_number(self.set_charge, "\r\nEnter new value : ", _CHARGE.help)
            case "6":
                self.ask_number(self.set_min_level, "Minumum Level will Train: ", _MIN_LEVEL.help)
            case "q":
                if self.changed:
                    self.ask(self.save_answer, "Do you wish to save the changes to the Guild? (y/n) : ",
                             ContextHelp.GEDIT_CONFIRM_SAVESTRING)  # fmt: skip
                else:
                    self.leave()
            case "7":
                self.no_train_menu()
            case "8":
                self.teaching_menu(_Teaching.FEATS)
            case "9":
                self.teaching_menu(_Teaching.SKILLS)
            case "b":
                self.teaching_menu(_Teaching.LANGUAGES)
            case _:
                self.menu()

    def save_answer(self, line: str) -> None:
        g = self.world
        save = yes_or_no(line)
        if save is None:
            self.send("Invalid choice!\r\nDo you wish to save the guild? : ")
            return
        ch = self.ch
        if save:
            ch.send("Saving Guild to memory.\r\n")
            self.guild.vnum = self.number
            before = history.snapshot(g, "guild", self.number.value)
            self.world.put_guild(self.guild)
            history.record(g, self.who(), "guild", self.number.value, before)
            mudlog(
                g,
                LogLevel.COMPLETE,
                max(AdminLevel.BUILDER, ch.invis_level),
                True,
                f"OLC: {ch.display_name()} edits guild {self.number}",
            )
            if g.config_info.operation.auto_save_olc:
                save_guilds(g, g.zone_holding(self.number.value))
                self.send(f"Guild {self.number} saved to disk.\r\n")
            else:
                self.send(f"Guild {self.number} saved to memory.\r\n")
        self.leave()

    def set_message(self, field: Field) -> Answer:
        def answer(line: str) -> None:
            # a '~' would end the message early in the guild file
            field.set(self.guild, self.npc_message(field.get(self.guild), smash_tilde(line), False))
            self.done()

        return answer

    def set_trainer(self, line: str) -> None:
        g = self.world
        if parse_int(line) == -1 and line.startswith("-1"):  # no guild master
            self.guild.gm = None
            self.guild.func = None
            self.done()
            return
        if not line[:1].isdigit():
            self.send("Invalid response.\r\n")
            self.menu()
            return
        vnum = mob_vnum(parse_int(line))
        index = g.mob_proto(vnum)
        if index is None:
            self.send("That mobile does not exist, try again : ")
            return
        self.guild.gm = vnum
        # the master's own special goes behind the guild's
        self.guild.func = index.func if index.func is not guild_proc else None
        index.func = guild_proc
        self.done()

    def set_hour(self, field: Field) -> Answer:
        def answer(line: str) -> None:
            field.set(self.guild, field.clamp(parse_int(line)))
            self.done()

        return answer

    def set_charge(self, line: str) -> None:
        _, self.guild.charge = scan_float(line, self.guild.charge)
        self.done()

    def set_min_level(self, line: str) -> None:
        self.guild.minlvl = _MIN_LEVEL.clamp(parse_int(line))
        self.done()

    def no_train_menu(self) -> None:
        self.clear_screen()
        for i in range(NUM_TRADERS):
            self.send(f"@g{i + 1:>2}@n) {TradeFlag.labels()[i]:<20.20}   {'' if (i + 1) % 2 else '\r\n'}")
        self.send(
            f"\r\nCurrent train flags: @c{self.guild.with_who.label_list() or 'None '}@n\r\nEnter choice, 0 to quit : "
        )
        self.ask_number(self.toggle_trader, help=_WITH_WHO.help)

    def toggle_trader(self, line: str) -> None:
        trader = _limit(parse_int(line), 0, NUM_TRADERS)
        if trader > 0:
            self.guild.with_who ^= nn(TradeFlag.from_bit(trader - 1))  # 0 to NUM_TRADERS - 1
            self.no_train_menu()
            return
        self.done()

    def teaching_menu(self, which: _Teaching) -> None:
        """What the guild teaches of the skills, the languages or the feats, three to a line, to toggle by number"""
        g = self.world
        self.clear_screen()
        self.send(which.heading)
        shown = 0

        def show(i: int, taught: bool, name: str) -> None:
            nonlocal shown
            self.send(f"@n[@c{'YES' if taught else 'NO':<3}@n] {i:<3} {name:<20.20}  ")
            shown += 1
            if shown % 3 == 0:
                self.send("\r\n")

        if which is _Teaching.FEATS:
            for i in range(NUM_FEATS_DEFINED):
                if g.feat_list[i].in_game:
                    show(i, self.guild.teaches_feat(i), g.feat_list[i].name)
        else:
            for skill in which.skills():
                show(skill.id, self.guild.teaches(skill), skill.label)
        self.send(which.prompt)
        self.ask_number(lambda line: self.toggle_taught(which, line), help=which.help)

    def toggle_taught(self, which: _Teaching, line: str) -> None:
        n = parse_int(line)
        if n == 0:
            self.done()
            return
        guild = self.guild
        if which is _Teaching.FEATS:
            if 0 <= n < NUM_FEATS_DEFINED and self.world.feat_list[n].in_game:  # only those listed
                guild.set_teaches_feat(n, not guild.teaches_feat(n))
        else:
            skill = Skill.by_id(n)
            if skill is not None and skill in which.skills():
                guild.set_teaches(skill, not guild.teaches(skill))
        self.teaching_menu(which)


def start_guild_editor(d: GameSession, editor: GuildEditor, number: int) -> None:
    """The end of do_oasis_gedit(): the guild (or a new one) copied into the editor, and its menu."""
    g = d.world
    ch = editor.ch
    editor.number = guild_vnum(number)
    existing = g.guild(editor.number)
    if existing is not None:
        editor.guild.copy_from(existing)
    else:
        editor.edit_new()
    editor.menu()
    editor.open(ConnectionState.GEDIT)
    mudlog(
        g,
        LogLevel.BRIEF,
        AdminLevel.IMMORTAL,
        True,
        f"OLC: {ch.display_name()} starts editing zone {nn(editor.zone).number} allowed zone "
        f"{raw_or_none(ch.olc_zone)}",
    )
