"""Oasis style OLC for DG scripts, as libs/dbat/src/dg/dg_olc.cpp: the trigger editor, a copy of one trigger with its
script as text, compiled and put into the world on saving; and formatting a script in the text editor. (Parts by Chris
Jacobson, Mark A. Heilpern, egreen and Welcor.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.command import acmd
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_IMMORT,
    CON_TRIGEDIT,
    CONTEXT_TRIGEDIT_ARGUMENT,
    CONTEXT_TRIGEDIT_COMMANDS,
    CONTEXT_TRIGEDIT_CONFIRM_SAVESTRING,
    CONTEXT_TRIGEDIT_INTENDED,
    CONTEXT_TRIGEDIT_MAIN_MENU,
    CONTEXT_TRIGEDIT_NAME,
    CONTEXT_TRIGEDIT_NARG,
    CONTEXT_TRIGEDIT_TYPES,
    LOG_CMP,
    MAX_CMD_LENGTH,
    NUM_TRIG_TYPE_FLAGS,
    OBJ_TRIGGER,
    WLD_TRIGGER,
    mob_trig,
    otrig_types,
    trig_types,
    wtrig_types,
)
from dbat.db.world.triggers import save_triggers
from dbat.dg.dg_db_scripts import trig_data_copy
from dbat.dg.dg_scripts import find_trigger
from dbat.dg.dg_wizcmd import trig_type_names
from dbat.dg.errors import report_compile_errors
from dbat.dg.program import lex
from dbat.entities.accessors import char_get_invis_level, char_get_olc_zone
from dbat.entities.character_utils import char_get_name
from dbat.name_table import name_table
from dbat.net.output import write_to_output
from dbat.olc.genolc import text_or_undefined
from dbat.olc.modify import smash_tilde, string_edit_begin, text_slot
from dbat.olc.oasis import clear_screen
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, olc_session
from dbat.structs import GameWorld, descriptor_data, flag_set, trig_data, trig_index_data, trig_vnum, zone_data
from dbat.util.args import skip_spaces
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import compare_nocase_n, parse_int, search_replace
from dbat.vnum import raw_or_none

__all__ = ["format_script", "start_trigger_editor", "trigger_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


_MAIN_MENU, _CONFIRM_SAVE, _NAME, _INTENDED, _TYPES, _COMMANDS, _NARG, _ARGUMENT, _COPY = range(9)

_CONTEXTS = {
    _MAIN_MENU: CONTEXT_TRIGEDIT_MAIN_MENU, _CONFIRM_SAVE: CONTEXT_TRIGEDIT_CONFIRM_SAVESTRING, _NAME: CONTEXT_TRIGEDIT_NAME,
    _INTENDED: CONTEXT_TRIGEDIT_INTENDED, _TYPES: CONTEXT_TRIGEDIT_TYPES, _COMMANDS: CONTEXT_TRIGEDIT_COMMANDS,
    _NARG: CONTEXT_TRIGEDIT_NARG, _ARGUMENT: CONTEXT_TRIGEDIT_ARGUMENT,
}  # fmt: skip


def _types_for(attach_type: int) -> name_table:
    """The trigger types of what it is meant for"""
    if attach_type == WLD_TRIGGER:
        return wtrig_types
    if attach_type == OBJ_TRIGGER:
        return otrig_types
    return trig_types


class trigger_editor(olc_session):
    """The trigger editor: a copy of one trigger, with its script as text, compiled and put into the world on saving"""

    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.vnum = trig_vnum(0)
        self.zone: zone_data | None = None
        self.trig = trig_data()
        self.script = ""  # its commands, as the text editor edits them
        self.changed = False

    def text_done(self, g: GameWorld, d: descriptor_data, action: int) -> None:
        if self.asking == _COMMANDS:
            self.menu(g, d)

    def help_context(self, d: descriptor_data) -> int | None:
        return _CONTEXTS.get(self.asking)

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, nn(self.zone).number)

    def edit_new(self) -> None:
        self.trig.name = "new trigger"
        self.trig.trigger_type = flag_set(mob_trig, [mob_trig.greet]).word(0)
        self.trig.narg = 100
        self.script = "%echo% This trigger commandlist is not complete!\r\n"
        self.changed = False

    def edit_copy_of(self, index: trig_index_data) -> None:
        """quirk: copying another trigger copies its index too, which saving then gives this trigger's prototype"""
        trig_data_copy(self.trig, nn(index.proto))
        self.script = nn(self.trig.program).script()  # read again when the trigger is saved
        self.changed = False

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        trig = self.trig
        attach = (
            "Objects" if trig.attach_type == OBJ_TRIGGER else "Rooms" if trig.attach_type == WLD_TRIGGER else "Mobiles"
        )
        clear_screen(g, d)
        write_to_output(g, d, str_format(
            "Trigger Editor [@c{:d}@n]\r\n\r\n@g1@n) Name         : @y{}\r\n@g2@n) Intended for : @y{}\r\n@g3@n) Trigger types: @y{}\r\n@g4@n) Numeric Arg  : @y{:d}\r\n@g5@n) Arguments    : @y{}\r\n@g6@n) Commands:\r\n@c{}\r\n@gW@n) Copy Trigger\r\n@gZ@n) Wiznet\r\n@gQ@n) Quit\r\nEnter Choice :",
            self.vnum, trig.name, attach, trig_type_names(trig.attach_type, trig.trigger_type), trig.narg, trig.arglist, self.script))  # fmt: skip
        self.asking = _MAIN_MENU

    def types_menu(self, g: GameWorld, d: descriptor_data) -> None:
        types = _types_for(self.trig.attach_type)
        clear_screen(g, d)
        for i in range(NUM_TRIG_TYPE_FLAGS):
            write_to_output(
                g, d, str_format("@g{:>2d}@n) {:<20.20}  {}", i + 1, types[i], "" if (i + 1) % 2 else "\r\n")
            )
        write_to_output(
            g,
            d,
            str_format(
                "\r\nCurrent types : @c{}@n\r\nEnter type (0 to quit) : ",
                trig_type_names(self.trig.attach_type, self.trig.trigger_type),
            ),
        )
        self.asking = _TYPES

    def main_menu_choice(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        key = line[:1].lower()
        if key == "q":
            if not self.changed:
                leave_olc(g, d)
                return
            if not self.trig.trigger_type:
                write_to_output(g, d, "Invalid Trigger Type! Answer a to abort quit!\r\n")
            write_to_output(g, d, "Do you wish to save your changes? : ")
            self.asking = _CONFIRM_SAVE
        elif key == "1":
            self.asking = _NAME
            write_to_output(g, d, "Name: ")
        elif key == "2":
            self.asking = _INTENDED
            write_to_output(g, d, "0: Mobiles, 1: Objects, 2: Rooms: ")
        elif key == "3":
            self.types_menu(g, d)
        elif key == "4":
            self.asking = _NARG
            write_to_output(g, d, "Numeric argument: ")
        elif key == "5":
            self.asking = _ARGUMENT
            write_to_output(g, d, "Argument: ")
        elif key == "6":
            self.asking = _COMMANDS
            write_to_output(g, d, "Enter trigger commands: (/s saves /h for help)\r\n\r\n")
            write_to_output(g, d, self.script)
            string_edit_begin(d, text_slot(self, "script"), MAX_CMD_LENGTH)
            d.mail_to = 0
            self.changed = True
        elif key == "w":
            write_to_output(g, d, "Copy what trigger? ")
            self.asking = _COPY
        elif key == "z":
            message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
            acmd("do_wiznet")(g, nn(d.character), message, 0, 0)
        else:
            self.menu(g, d)

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        a = self.asking
        trig = self.trig
        if a == _MAIN_MENU:
            self.main_menu_choice(g, d, line)
            return
        if a == _CONFIRM_SAVE:
            key = line[:1].lower()
            if key == "y":
                ch = nn(d.character)
                self.save(g, d)
                mudlog(
                    g,
                    LOG_CMP,
                    max(ADMLVL_BUILDER, char_get_invis_level(g, ch)),
                    True,
                    "OLC: {} edits trigger {:d}",
                    char_get_name(ch),
                    self.vnum,
                )
                leave_olc(g, d)
                return
            if key == "n":
                leave_olc(g, d)
                return
            if key != "a":  # a aborts quitting
                write_to_output(g, d, "Invalid choice!\r\n")
                write_to_output(g, d, "Do you wish to save the trigger? : ")
                return
        elif a == _NAME:
            trig.name = text_or_undefined(smash_tilde(line))
            self.changed = True
        elif a == _INTENDED:  # quirk: any number is taken
            trig.attach_type = parse_int(line)
            self.changed = True
        elif a == _NARG:
            trig.narg = _limit(parse_int(line), 0, 100)
            self.changed = True
        elif a == _ARGUMENT:
            trig.arglist = smash_tilde(line)
            self.changed = True
        elif a == _TYPES:
            i = parse_int(line)
            if i != 0:
                if 0 < i <= NUM_TRIG_TYPE_FLAGS:
                    trig.trigger_type ^= 1 << (i - 1)  # the word, read as what the trigger is for
                self.changed = True  # quirk: a number out of range too
                self.types_menu(g, d)
                return
        elif a == _COPY:
            index = find_trigger(g, trig_vnum(parse_int(line)))
            if index is not None:
                self.edit_copy_of(index)
            else:
                write_to_output(g, d, "That trigger does not exist.\r\n")
        # _COMMANDS: the text editor has the lines
        self.menu(g, d)

    def save(self, g: GameWorld, d: descriptor_data) -> None:
        """Puts the trigger into the index, or the prototype there, and every live copy of it, takes the edited
        trigger. The zone's triggers are written to disk at once, not left for the builder to save: a trigger lost
        after being given to a mobile or object makes SYSERRs at the next boot."""
        trig = self.trig
        trig.program = lex(self.script, "* No script")
        index = find_trigger(g, self.vnum)
        if index is not None:
            proto = nn(index.proto)
            trig_data_copy(proto, trig)
            # Every live copy takes the new script for its next run. One that is running or waiting finishes on the
            # script it started, which its run holds, with its variables; tstat shows which those are.
            for _, live in g.triggers.visit():
                if live.index is index:
                    live.arglist = proto.arglist
                    live.name = proto.name
                    live.program = proto.program
                    live.trigger_type = proto.trigger_type
                    live.attach_type = proto.attach_type
                    live.narg = proto.narg
                    live.data_type = proto.data_type
        else:
            added = g.trig_index.emplace(self.vnum)
            trig.index = added
            added.vnum = self.vnum
            added.proto = trig_data()
            trig_data_copy(added.proto, trig)
        report_compile_errors(g, nn(nn(find_trigger(g, self.vnum)).proto), d)
        write_to_output(
            g,
            d,
            "Trigger saved to disk.\r\n"
            if save_triggers(g, nn(self.zone))
            else "Could not write the trigger file; nothing was changed.\r\n",
        )


def _begins(line: str, word: str) -> bool:
    """The start of a line of script, in either case"""
    return len(line) >= len(word) and compare_nocase_n(line, word, len(word)) == 0


def start_trigger_editor(g: GameWorld, d: descriptor_data, editor: trigger_editor, number: trig_vnum) -> None:
    """The end of do_oasis_trigedit(): the trigger (or a new one) copied into the editor, and its menu."""
    ch = nn(d.character)
    editor.vnum = number
    index = find_trigger(g, number)
    if index is not None:
        editor.edit_copy_of(index)
    else:
        editor.edit_new()
    editor.menu(g, d)
    begin_editing(g, d, CON_TRIGEDIT)
    mudlog(g, LOG_CMP, ADMLVL_IMMORT, True, "OLC: {} starts editing zone {:d} [trigger](allowed zone {:d})", char_get_name(ch), nn(editor.zone).number,
           raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip


def format_script(g: GameWorld, d: descriptor_data) -> bool:
    """Indents the script in the text editor by its blocks: False, leaving it as it was, for one that doesn't nest"""
    if not d.edit_text:
        return False
    text = d.edit_text
    formatted = ""
    indent = line_num = 0
    indent_next = found_case = False

    # the lines that aren't empty, as strtok() found them
    for piece in text.replace("\r", "\n").split("\n"):
        if not piece:
            continue
        t = skip_spaces(piece)
        line_num += 1
        if _begins(t, "if ") or _begins(t, "switch "):
            indent_next = True
        elif _begins(t, "while "):
            found_case = True  # so you can 'break' a loop without complains
            indent_next = True
        elif _begins(t, "end") or _begins(t, "done"):
            if not indent:
                write_to_output(g, d, str_format("Unmatched 'end' or 'done' (line {:d})!\r\n", line_num))
                return False
            indent -= 1
            indent_next = False
        elif _begins(t, "else"):
            if not indent:
                write_to_output(g, d, str_format("Unmatched 'else' (line {:d})!\r\n", line_num))
                return False
            indent -= 1
            indent_next = True
        elif _begins(t, "case") or _begins(t, "default"):
            if not indent:
                write_to_output(g, d, str_format("Case/default outside switch (line {:d})!\r\n", line_num))
                return False
            if not found_case:  # so we don't indent multiple case statements without a break
                indent_next = True
            found_case = True
        elif _begins(t, "break"):
            if not found_case or not indent:
                write_to_output(g, d, str_format("Break not in case (line {:d})!\r\n", line_num))
                return False
            found_case = False
            indent -= 1

        line = " " * (2 * indent) + t + "\r\n"
        if len(formatted) + len(line) > d.max_str - 1:
            write_to_output(g, d, "String too long, formatting aborted\r\n")
            return False
        formatted += line
        if indent_next:
            indent += 1
            indent_next = False

    if indent:
        write_to_output(g, d, "Unmatched if, while or switch ignored.\r\n")
    d.edit_text = formatted
    return True
