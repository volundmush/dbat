"""The social editor, as libs/dbat/src/olc/aedit.cpp: one social, found by what it abbreviates, or new."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import copy

from dbat.commands.act_social import create_command_list
from dbat.commands.informative.help import sort_commands
from dbat.consts import (
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    AEDIT_PERMISSION,
    CON_AEDIT,
    LOG_BRF,
    LOG_CMP,
    POS_DEAD,
    POS_STANDING,
    SL_ACT,
    position_types,
)
from dbat.db.text.socials import save_socials
from dbat.entities.accessors import char_get_olc_zone
from dbat.entities.character_utils import char_get_name, send_to_char
from dbat.net.output import write_to_output
from dbat.olc.genolc import add_to_save_list, remove_from_save_list
from dbat.olc.session import begin_editing, leave_olc, olc_session, open_session
from dbat.structs import GameWorld, descriptor_data, social_messg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import delete_doubledollar, is_abbrev, parse_int
from dbat.vnum import raw_or_none

__all__ = ["social_editor", "start_social_editor"]

# A social's messages, in the order the menu and astat list them: (key, label, prompt, the social_messg field)
_MESSAGES = (
    ("a", "Char    [NO ARG]", "Enter social shown to the Character when there is no argument supplied.", "char_no_arg"),
    ("b", "Others  [NO ARG]", "Enter social shown to Others when there is no argument supplied.", "others_no_arg"),
    ("c", "Char [NOT FOUND]", "Enter text shown to the Character when his victim isnt found.", "not_found"),
    ("d", "Char  [ARG SELF]", "Enter social shown to the Character when it is its own victim.", "char_auto"),
    ("e", "Others[ARG SELF]", "Enter social shown to Others when the Char is its own victim.", "others_auto"),
    ("f", "Char      [VICT]", "Enter normal social shown to the Character when the victim is found.", "char_found"),
    ("g", "Others    [VICT]", "Enter normal social shown to Others when the victim is found.", "others_found"),
    ("h", "Victim    [VICT]", "Enter normal social shown to the Victim when the victim is found.", "vict_found"),
    (
        "i",
        "Char  [BODY PRT]",
        "Enter 'body part' social shown to the Character when the victim is found.",
        "char_body_found",
    ),
    (
        "j",
        "Others[BODY PRT]",
        "Enter 'body part' social shown to Others when the victim is found.",
        "others_body_found",
    ),
    (
        "k",
        "Victim[BODY PRT]",
        "Enter 'body part' social shown to the Victim when the victim is found.",
        "vict_body_found",
    ),
    (
        "l",
        "Char       [OBJ]",
        "Enter 'object' social shown to the Character when the object is found.",
        "char_obj_found",
    ),
    ("m", "Others     [OBJ]", "Enter 'object' social shown to the Room when the object is found.", "others_obj_found"),
)

(
    _CONFIRM_SAVE,
    _CONFIRM_EDIT,
    _CONFIRM_ADD,
    _MAIN_MENU,
    _NAME,
    _SORT_AS,
    _MIN_CHAR_POS,
    _MIN_VICT_POS,
    _MIN_LEVEL,
    _MESSAGE,
) = range(10)


def find_named_command(g: GameWorld, txt: str) -> int:
    """The command (other than a social) the text names, by abbreviating what it's sorted as or being it; -1 for none"""
    cmd = 1
    while g.complete_cmd_info[cmd].command != "\n":
        if g.complete_cmd_info[cmd].sort_as.startswith(txt) or g.complete_cmd_info[cmd].command == txt:
            return cmd
        cmd += 1
    return -1


def _save_to_disk(g: GameWorld) -> None:
    if save_socials(g):  # otherwise still listed as unsaved
        remove_from_save_list(g, AEDIT_PERMISSION, SL_ACT)


class social_editor(olc_session):
    """The social editor: one social, found by what it abbreviates or new"""

    def __init__(self, asked: str) -> None:
        self.asking = _CONFIRM_EDIT
        self.keyword = asked  # what the builder asked to edit
        self.index = 0  # the social in g.soc_mess_list, or past its end for a new one
        self.action = social_messg()  # the social as it's being edited
        self.message: tuple[str, str, str, str] | None = None  # the message being asked for
        self.changed = False

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        ch = nn(d.character)
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} stops editing zone {:d} allowed zone {:d}", char_get_name(ch), -1,
               raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        a = self.action
        messages = "".join(str_format("@g{}@n) {}: @c{}\r\n", key, label, getattr(a, field) if getattr(a, field) is not None else "<Null>")
                           for key, label, _, field in _MESSAGES)  # fmt: skip
        write_to_output(g, d, str_format(
            "@n-- Action editor\r\n@gn@n) Command         : @y{:<15.15}@n @g1@n) Sort as Command  : @y{:<15.15}@n\r\n@g2@n) Min Position[CH]: @c{:<8.8}        @g3@n) Min Position [VT]: @c{:<8.8}\r\n@g4@n) Min Level   [CH]: @c{:<3d}             @g5@n) Show if Invisible: @c{}\r\n{}@gq@n) Quit\r\nEnter Choice:",
            a.command, a.sort_as, position_types[a.min_char_position], position_types[a.min_victim_position], a.min_level_char,
            "HIDDEN" if a.hide else "NOT HIDDEN", messages))  # fmt: skip
        self.asking = _MAIN_MENU

    def find_from(self, g: GameWorld, first: int) -> bool:
        """Finds the first social from `first` on that the keyword abbreviates: True if there is one"""
        self.index = first
        while self.index <= g.top_of_socialt:
            if is_abbrev(self.keyword, g.soc_mess_list[self.index].command):
                return True
            self.index += 1
        return False

    def ask(self, g: GameWorld, d: descriptor_data) -> None:
        """Asks whether to edit the social found, or to add a new one"""
        if self.index > g.top_of_socialt:
            write_to_output(g, d, str_format("Do you wish to add the '{}' action? ", self.keyword))
            self.asking = _CONFIRM_ADD
        else:
            write_to_output(
                g, d, str_format("Do you wish to edit the '{}' action? ", g.soc_mess_list[self.index].command)
            )
            self.asking = _CONFIRM_EDIT

    def setup_new(self) -> None:
        a = self.action
        a.command = self.keyword
        a.sort_as = self.keyword
        a.min_victim_position = POS_STANDING
        a.min_char_position = POS_STANDING
        a.char_no_arg = "This action is unfinished."
        a.others_no_arg = "This action is unfinished."

    def save(self, g: GameWorld) -> None:
        """Puts the social into the table and writes the socials out"""
        if self.index > g.top_of_socialt:
            g.top_of_socialt += 1
            if len(g.soc_mess_list) > g.top_of_socialt:
                g.soc_mess_list[g.top_of_socialt] = self.action
            else:
                g.soc_mess_list.append(self.action)
        else:
            self.action.act_nr = g.soc_mess_list[self.index].act_nr
            g.soc_mess_list[self.index] = self.action
        self.action = social_messg()  # the table's now
        create_command_list(g)
        sort_commands(g)
        add_to_save_list(g, AEDIT_PERMISSION, SL_ACT)
        _save_to_disk(g)  # autosave by Rumble

    def ask_position(self, g: GameWorld, d: descriptor_data, whose: str, following: int) -> None:
        write_to_output(
            g, d, str_format("Enter the minimum position the {} has to be in to activate social:\r\n", whose)
        )
        for i in range(POS_DEAD, POS_STANDING + 1):
            write_to_output(g, d, str_format("   {:d}) {}\r\n", i, position_types[i]))
        write_to_output(g, d, "Enter choice: ")
        self.asking = following

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        answer = line[:1]
        text = line
        a = self.asking
        action = self.action
        ch = nn(d.character)
        if a == _CONFIRM_SAVE:
            if answer in ("y", "Y"):
                command = action.command
                self.save(g)
                mudlog(g, LOG_CMP, ADMLVL_IMPL, True, "OLC: {} edits action {}", char_get_name(ch), command)
                leave_olc(g, d)
                write_to_output(g, d, "Action saved to disk.\r\n")
            elif answer in ("n", "N"):
                leave_olc(g, d)
            else:
                write_to_output(g, d, "Invalid choice!\r\nDo you wish to save your changes? : ")
            return
        if a == _CONFIRM_EDIT:
            if answer in ("y", "Y"):
                self.action = copy.deepcopy(g.soc_mess_list[self.index])  # setup_existing()
                self.changed = False
                self.menu(g, d)
            elif answer in ("q", "Q"):
                leave_olc(g, d)
            elif answer in ("n", "N"):
                if not self.find_from(g, self.index + 1) and find_named_command(g, self.keyword) != -1:
                    leave_olc(g, d)
                    return
                self.ask(g, d)
            else:
                write_to_output(
                    g,
                    d,
                    str_format(
                        "Invalid choice!\r\nDo you wish to edit the '{}' action? ", g.soc_mess_list[self.index].command
                    ),
                )
            return
        if a == _CONFIRM_ADD:
            if answer in ("y", "Y"):
                self.setup_new()
                self.menu(g, d)
                self.changed = False
            elif answer in ("n", "N", "q", "Q"):
                leave_olc(g, d)
            else:
                write_to_output(
                    g, d, str_format("Invalid choice!\r\nDo you wish to add the '{}' action? ", self.keyword)
                )
            return
        if a == _MAIN_MENU:
            if answer in ("q", "Q"):
                if self.changed:
                    write_to_output(g, d, "Do you wish to save your changes? : ")
                    self.asking = _CONFIRM_SAVE
                else:
                    leave_olc(g, d)
            elif answer == "n":  # quirk: not 'N'
                write_to_output(g, d, "Enter action name: ")
                self.asking = _NAME
            elif answer == "1":
                write_to_output(g, d, "Enter sort info for this action (for the command listing): ")
                self.asking = _SORT_AS
            elif answer == "2":
                self.ask_position(g, d, "Character", _MIN_CHAR_POS)
            elif answer == "3":
                self.ask_position(g, d, "Victim", _MIN_VICT_POS)
            elif answer == "4":
                write_to_output(g, d, "Enter new minimum level for social: ")
                self.asking = _MIN_LEVEL
            elif answer == "5":
                action.hide = 0 if action.hide else 1
                self.menu(g, d)
                self.changed = True
            else:
                row = next((r for r in _MESSAGES if r[0] == answer.lower()), None) if answer else None
                if row is not None:
                    old = getattr(action, row[3])
                    write_to_output(
                        g, d, str_format("{}\r\n[OLD]: {}\r\n[NEW]: ", row[2], old if old is not None else "NULL")
                    )
                    self.message = row
                    self.asking = _MESSAGE
                    return
                self.menu(g, d)
            return
        if a in (_NAME, _SORT_AS):
            if not text or " " in text:
                self.menu(g, d)
                return
            if a == _NAME:
                action.command = text
            else:
                action.sort_as = text
        elif a in (_MIN_CHAR_POS, _MIN_VICT_POS):
            position = parse_int(text)
            if not text or position < POS_DEAD or position > POS_STANDING:
                self.menu(g, d)
                return
            if a == _MIN_CHAR_POS:
                action.min_char_position = position
            else:
                action.min_victim_position = position
        elif a == _MIN_LEVEL:
            level = parse_int(text)
            if not text or level < 0:
                self.menu(g, d)
                return
            action.min_level_char = level
        elif a == _MESSAGE:
            setattr(action, nn(self.message)[3], delete_doubledollar(text) if text else None)
        self.changed = True
        self.menu(g, d)


def start_social_editor(g: GameWorld, d: descriptor_data, arg: str) -> None:
    """The end of do_oasis_aedit(): the social found (or the question of a new one), as the editor opens."""
    ch = nn(d.character)
    editor = social_editor(arg)
    open_session(g, d, editor, "do_oasis")
    if not editor.find_from(g, 0):
        i = find_named_command(g, arg)
        if i != -1:
            send_to_char(g, ch, "The '{}' command already exists ({}).\r\n", arg, g.complete_cmd_info[i].command)
            leave_olc(g, d)
            return
    editor.ask(g, d)
    begin_editing(g, d, CON_AEDIT)
    mudlog(g, LOG_CMP, ADMLVL_IMMORT, True, "OLC: {} starts editing actions.", char_get_name(ch))
