"""The help editor, as libs/dbat/src/olc/hedit.cpp: one help entry, found by a keyword or new. Only one builder edits
help at a time, from opening the editor to leaving it however they leave (g.HEDITS)."""

# ruff: noqa: E501 - made from the C++ one for one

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
    StringAdd,
)
from dbat.db.text.help import save_help
from dbat.db.world.boot import index_boot
from dbat.entities.character_utils import send_to_imm
from dbat.net.output import write_to_output
from dbat.olc.genolc import add_to_save_list, remove_from_save_list
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.modify import string_write, text_slot
from dbat.olc.oasis import clear_screen
from dbat.olc.session import begin_editing, leave_olc, olc_session, open_session
from dbat.structs import GameWorld, descriptor_data, help_index_element
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import is_abbrev, parse_int, until_nul

__all__ = ["help_editor", "save_help_to_disk", "start_help_editor"]

_CONFIRM_SAVE, _CONFIRM_EDIT, _CONFIRM_ADD, _MAIN_MENU, _ENTRY, _KEYWORDS, _MIN_LEVEL = range(7)


def save_help_to_disk(g: GameWorld) -> None:
    if not save_help(g):
        return  # still listed as unsaved
    remove_from_save_list(g, HEDIT_PERMISSION, SaveKind.HLP)
    # Reboot the help files.
    g.help_table.clear()
    index_boot(g, BootMode.HLP)


class help_editor(olc_session):
    def __init__(self, g: GameWorld, asked: str) -> None:
        self.asking = _CONFIRM_EDIT
        self.keyword = asked  # what the builder asked to edit
        self.index: int | None = None  # the entry in g.help_table being edited, None for a new one
        self.help = help_index_element()  # the entry as it's being edited
        self.changed = False
        g.HEDITS = True

    def release(self, g: GameWorld) -> None:
        g.HEDITS = False

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        mudlog(
            g,
            LogLevel.COMPLETE,
            AdminLevel.IMMORTAL,
            True,
            "OLC: {} stops editing help files.",
            nn(d.character).display_name(),
        )

    def text_done(self, g: GameWorld, d: descriptor_data, action: StringAdd) -> None:
        if self.asking == _ENTRY:
            self.menu(g, d)

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        h = self.help
        write_to_output(g, d, str_format(
            "@n-- Help file editor\r\n@g1@n) Keywords    : @y{}\n@g2@n) Entry       :\r\n@y{}@g3@n) Min Level   : @y{:d}\r\n@gQ@n) Quit\r\nEnter choice : ",
            until_nul(h.keywords) or "<None>", until_nul(h.entry) or "<None>\r\n", h.min_level))  # fmt: skip
        self.asking = _MAIN_MENU

    def start(self, g: GameWorld, d: descriptor_data, frm: help_index_element) -> None:
        """Editing begins from this copy of the entry"""
        self.help = frm
        self.changed = False
        self.menu(g, d)

    def ask_add(self, g: GameWorld, d: descriptor_data) -> None:
        write_to_output(g, d, str_format("Do you wish to add the '{}' help file? ", self.keyword))

    def ask_edit(self, g: GameWorld, d: descriptor_data) -> None:
        write_to_output(
            g, d, str_format("Do you wish to edit the '{}' help file? ", g.help_table[nn(self.index)].keywords)
        )

    def next_match(self, g: GameWorld, d: descriptor_data) -> None:
        """The next entry the keyword abbreviates, if any, to offer instead; otherwise adding one"""
        # quirk: only the entry straight after is looked at: any other ends the search
        following = nn(self.index) + 1  # from the entry the builder chose not to edit
        if following < len(g.help_table) and not is_abbrev(
            until_nul(self.keyword), until_nul(g.help_table[following].keywords)
        ):
            following = len(g.help_table)
        self.index = following
        if following >= len(g.help_table):
            self.index = None  # a new entry
            self.ask_add(g, d)
            self.asking = _CONFIRM_ADD
        else:
            self.ask_edit(g, d)
            self.asking = _CONFIRM_EDIT

    def save(self, g: GameWorld, d: descriptor_data) -> None:
        """Puts the entry into the help table and writes the table out"""
        write_to_output(g, d, "Help saved to disk.\r\n")
        send_to_imm(
            g,
            str_format(
                "@gHedit@D: @w{}@G has just edited and saved, @Y{}@G.@n",
                nn(d.character).name,
                self.help.keywords,
            ),
        )
        if self.index is None:
            g.help_table.append(copy.copy(self.help))
        else:
            g.help_table[self.index] = copy.copy(self.help)
        add_to_save_list(g, HEDIT_PERMISSION, SaveKind.HLP)
        save_help_to_disk(g)

    def set_keywords(self, g: GameWorld, d: descriptor_data, line: str) -> bool:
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
            return True
        clear_screen(g, d)
        write_to_output(g, d, refusal)
        write_to_output(g, d, "Keywords: ")
        return False

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        answer = line[:1]
        a = self.asking
        h = self.help
        if a == _CONFIRM_SAVE:
            if answer in ("y", "Y"):
                if not h.keywords or "undefined" in h.keywords or "<<X<<" in h.keywords:
                    self.menu(g, d)
                    write_to_output(g, d, "\n@RYou must fill in the keywords before you save.@n\r\n")
                    return
                self.save(g, d)
                leave_olc(g, d)
            elif answer in ("n", "N"):
                leave_olc(g, d)
            else:
                write_to_output(g, d, "Invalid choice!\r\nDo you wish to save your changes? : \r\n")
            return
        if a == _CONFIRM_EDIT:
            if answer in ("y", "Y"):
                entry = copy.copy(g.help_table[nn(self.index)])
                if not entry.keywords:
                    entry.keywords = "undefined"
                if not entry.entry:
                    entry.entry = "undefined"
                self.start(g, d, entry)
            elif answer in ("q", "Q"):
                leave_olc(g, d)
            elif answer in ("n", "N"):
                self.next_match(g, d)
            else:
                write_to_output(g, d, "Invalid choice!\r\n")
                self.ask_edit(g, d)
            return
        if a == _CONFIRM_ADD:
            if answer in ("y", "Y"):
                self.start(
                    g,
                    d,
                    help_index_element(
                        keywords="<<X<< Put helpfile keywords here in caps",
                        entry="\r\nThis help file is unfinished.\r\n",
                    ),
                )
            elif answer in ("n", "N", "q", "Q"):
                leave_olc(g, d)
            else:
                write_to_output(g, d, "Invalid choice!\r\n")
                self.ask_add(g, d)
            return
        if a == _MAIN_MENU:
            if answer in ("q", "Q"):
                if self.changed:
                    write_to_output(g, d, "Do you wish to save your changes? : ")
                    self.asking = _CONFIRM_SAVE
                else:
                    write_to_output(g, d, "No changes made.\r\n")
                    leave_olc(g, d)
            elif answer == "1":
                self.asking = _KEYWORDS
                clear_screen(g, d)
                write_to_output(g, d, "Enter help file keywords: ")
            elif answer == "2":
                self.asking = _ENTRY
                clear_screen(g, d)
                send_editor_help(g, d)
                write_to_output(g, d, "Enter help entry: (/s saves /h for help)\r\n")
                if h.entry:
                    write_to_output(g, d, h.entry)
                string_write(d, text_slot(h, "entry"), MAX_MESSAGE_LENGTH, 0)
                self.changed = True
            elif answer == "3":
                write_to_output(g, d, "Enter min level : ")
                self.asking = _MIN_LEVEL
            else:
                write_to_output(g, d, "Invalid choice!\r\n")
                self.menu(g, d)
            return
        if a == _KEYWORDS:
            if not self.set_keywords(g, d, line):
                return
        elif a == _MIN_LEVEL:
            number = parse_int(line)
            if 0 <= number <= AdminLevel.IMPLEMENTOR:
                h.min_level = number
            else:
                write_to_output(g, d, "That is not a valid choice!\r\nEnter min level:-\r\n] ")
                return
        # _ENTRY: the text editor has the line
        # If we get this far, something has been changed.
        self.changed = True
        self.menu(g, d)


def start_help_editor(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """The end of do_oasis_hedit(): the entry found (or the question of a new one), as the editor opens."""
    ch = nn(d.character)
    editor = help_editor(g, arg)
    open_session(g, d, editor, "do_oasis")
    editor.index = search_help(g, arg, AdminLevel.IMPLEMENTOR)
    if editor.index is None:
        editor.ask_add(g, d)
        editor.asking = _CONFIRM_ADD
    else:
        editor.ask_edit(g, d)
        editor.asking = _CONFIRM_EDIT
    begin_editing(g, d, ConnectionState.HEDIT)
    mudlog(g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, True, "OLC: {} starts editing help files.", ch.display_name())
