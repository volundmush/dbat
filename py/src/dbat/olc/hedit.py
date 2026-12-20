"""The help editor, as libs/dbat/src/olc/hedit.cpp: one help entry, found by a keyword or new. Only one builder edits
help at a time, from opening the editor to leaving it however they leave (g.HEDITS)."""

from __future__ import annotations

import copy

from dbat.commands.informative.help import search_help
from dbat.consts import (
    HEDIT_PERMISSION,
    MAX_HELP_KEYWORDS,
    MAX_MESSAGE_LENGTH,
    AdminLevel,
    BootMode,
    ConnectionState,
    LogLevel,
    SaveKind,
)
from dbat.olc.editor import Editor
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.text_editor import TextSlot
from dbat.storage import history
from dbat.storage.game_keys import help_key
from dbat.storage.text import save_help
from dbat.storage.world import index_boot
from dbat.structs import GameWorld, HelpEntry
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.util.stringutils import is_abbrev, parse_int
lazy from dbat.net.session import GameSession

__all__ = ["HelpEditor", "save_help_to_disk", "start_help_editor"]

_KEYWORDS, _ENTRY, _MIN_LEVEL = fields(
    HelpEntry,
    Field("keywords", FieldKind.TEXT, "Keywords", limit=MAX_HELP_KEYWORDS - 1),
    Field("entry", FieldKind.TEXT_BLOCK, "Entry", limit=MAX_MESSAGE_LENGTH),
    Field("min_level", FieldKind.NUMBER, "Min Level", low=0, high=AdminLevel.IMPLEMENTOR),
)


def save_help_to_disk(g: GameWorld) -> None:
    if not save_help(g):
        return  # still listed as unsaved
    g.mark_saved(HEDIT_PERMISSION, SaveKind.HLP)
    # Reboot the help files.
    g.help_table.clear()
    index_boot(g, BootMode.HLP)


class HelpEditor(Editor):
    """The help editor: one entry, found by a keyword or new; only one builder at a time edits help (g.HEDITS)"""

    def __init__(self, d: GameSession, asked: str) -> None:
        super().__init__(d)
        self.keyword = asked  # what the builder asked to edit
        self.index: int | None = None  # the entry in g.help_table being edited, None for a new one
        self.help = HelpEntry()  # the entry as it's being edited
        self.changed = False
        d.world.HEDITS = True

    def release(self) -> None:
        self.world.HEDITS = False

    def log_leave(self) -> None:
        mudlog(
            self.world,
            LogLevel.COMPLETE,
            AdminLevel.IMMORTAL,
            True,
            f"OLC: {self.ch.display_name()} stops editing help files.",
        )

    def done(self) -> None:
        """Something was changed: back to the main menu"""
        self.changed = True
        self.menu()

    def menu(self) -> None:
        h = self.help
        self.send(
            f"@n-- Help file editor\r\n@g1@n) Keywords    : @y{h.keywords or '<None>'}\n@g2@n) Entry       :\r\n"
            f"@y{h.entry or '<None>\r\n'}"
            f"@g3@n) Min Level   : @y{h.min_level}\r\n@gQ@n) Quit\r\nEnter choice : "
        )
        self.ask(self.main_choice)

    def start(self, frm: HelpEntry) -> None:
        """Editing begins from this copy of the entry"""
        self.help = frm
        self.changed = False
        self.menu()

    def offer(self) -> None:
        """Asks whether to edit the entry found, or to add a new one"""
        if self.index is None:
            self.ask(self.confirm_add, f"Do you wish to add the '{self.keyword}' help file? ")
        else:
            self.ask(self.confirm_edit, self.edit_question())

    def edit_question(self) -> str:
        return f"Do you wish to edit the '{self.world.help_table[nn(self.index)].keywords}' help file? "

    def next_match(self) -> None:
        """The next entry the keyword abbreviates, if any, to offer instead; otherwise adding one"""
        g = self.world
        following = range(nn(self.index) + 1, len(g.help_table))  # after the entry the builder chose not to edit
        # None: a new entry
        self.index = next((i for i in following if is_abbrev(self.keyword, g.help_table[i].keywords)), None)
        self.offer()

    def save(self) -> None:
        """Puts the entry into the help table and writes the table out"""
        g = self.world
        self.send("Help saved to disk.\r\n")
        g.send_to_imm(f"@gHedit@D: @w{self.ch.name}@G has just edited and saved, @Y{self.help.keywords}@G.@n")
        was = None if self.index is None else help_key(g, g.help_table[self.index])
        before = None if was is None else history.snapshot(g, "help", was)
        text = self.help.entry
        if self.index is None:
            g.help_table.append(copy.copy(self.help))
        else:
            g.help_table[self.index] = copy.copy(self.help)
        g.mark_unsaved(HEDIT_PERMISSION, SaveKind.HLP)
        save_help_to_disk(g)
        # in the history: the entry as it was, and as it is now (by its new first keyword, if that changed)
        now = help_key(g, text=text)
        if was is not None:
            history.record(g, self.who(), "help", was, before)
        if now is not None and now != was:
            history.record(g, self.who(), "help", now, None)

    def confirm_save(self, line: str) -> None:
        h = self.help
        match line[:1]:
            case "y" | "Y":
                if not h.keywords or "undefined" in h.keywords or "<<X<<" in h.keywords:
                    self.menu()
                    self.send("\n@RYou must fill in the keywords before you save.@n\r\n")
                    return
                self.save()
                self.leave()
            case "n" | "N":
                self.leave()
            case _:
                self.send("Invalid choice!\r\nDo you wish to save your changes? : \r\n")

    def confirm_edit(self, line: str) -> None:
        match line[:1]:
            case "y" | "Y":
                entry = copy.copy(self.world.help_table[nn(self.index)])
                if not entry.keywords:
                    entry.keywords = "undefined"
                if not entry.entry:
                    entry.entry = "undefined"
                self.start(entry)
            case "q" | "Q":
                self.leave()
            case "n" | "N":
                self.next_match()
            case _:
                self.send("Invalid choice!\r\n")
                self.send(self.edit_question())

    def confirm_add(self, line: str) -> None:
        match line[:1]:
            case "y" | "Y":
                self.start(HelpEntry(keywords="<<X<< Put helpfile keywords here in caps",
                                              entry="\r\nThis help file is unfinished.\r\n"))  # fmt: skip
            case "n" | "N" | "q" | "Q":
                self.leave()
            case _:
                self.send("Invalid choice!\r\n")
                self.send(f"Do you wish to add the '{self.keyword}' help file? ")

    def main_choice(self, line: str) -> None:
        match line[:1]:
            case "q" | "Q":
                if self.changed:
                    self.ask(self.confirm_save, "Do you wish to save your changes? : ")
                else:
                    self.send("No changes made.\r\n")
                    self.leave()
            case "1":
                self.clear_screen()
                self.ask(self.set_keywords, "Enter help file keywords: ")
            case "2":
                h = self.help
                self.clear_screen()
                send_editor_help(self.d)
                self.send("Enter help entry: (/s saves /h for help)\r\n")
                if h.entry:
                    self.send(h.entry)
                self.edit_text(TextSlot(h, _ENTRY.attr), nn(_ENTRY.limit), lambda _: self.menu())
                self.changed = True
            case "3":
                self.ask(self.set_min_level, "Enter min level : ")
            case _:
                self.send("Invalid choice!\r\n")
                self.menu()

    def set_keywords(self, line: str) -> None:
        """Takes the keywords if they'll do, putting them at the top of the entry; otherwise says why and asks again"""
        text = line[: MAX_HELP_KEYWORDS - 1] if len(line) > MAX_HELP_KEYWORDS else line
        text = text.replace("\r", "")
        self.help.keywords = text or "undefined"
        refusal = ""
        if "undefined" in self.help.keywords:
            refusal = "@RYou must at least enter SOME keywords.@n\n"
        elif "<<X<<" in self.help.keywords or "<<x<<" in self.help.keywords:
            refusal = "@RLet's not joke around with help files now.@n\n"
        if not refusal:
            self.help.entry = self.help.keywords + "\r\n----------\r\n\r\n" + self.help.entry
            self.done()
            return
        self.clear_screen()
        self.send(refusal)
        self.send("Keywords: ")

    def set_min_level(self, line: str) -> None:
        number = parse_int(line)
        if 0 <= number <= AdminLevel.IMPLEMENTOR:
            self.help.min_level = number
            self.done()
        else:
            self.send("That is not a valid choice!\r\nEnter min level:-\r\n] ")


def start_help_editor(d: GameSession, arg: str) -> None:
    """The end of do_oasis_hedit(): the entry found (or the question of a new one), as the editor opens."""
    g = d.world
    editor = HelpEditor(d, arg)
    editor.attach("do_oasis")
    editor.index = search_help(g, arg, AdminLevel.IMPLEMENTOR)
    editor.offer()
    editor.open(ConnectionState.HEDIT)
    mudlog(
        g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, True, f"OLC: {editor.ch.display_name()} starts editing help files."
    )
