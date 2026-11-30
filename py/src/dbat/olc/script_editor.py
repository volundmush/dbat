"""The script editor, as libs/dbat/src/olc/script_editor.cpp: the submenu of redit, oedit and medit that lists the
triggers a room, object or mobile starts with, and adds and removes them. It edits its own copy of the list, which the
owning editor puts into the world when it saves, so leaving without saving leaves the prototype as it was. (Once
dg_olc.c's dg_script_menu() and dg_script_edit_parse(), by Chris Jacobson, Mark Heilpern and Welcor.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import CONTEXT_SCRIPT_DEL_TRIGGER, CONTEXT_SCRIPT_MAIN_MENU, CONTEXT_SCRIPT_NEW_TRIGGER
from dbat.dg.dg_scripts import find_trigger
from dbat.net.output import write_to_output
from dbat.olc.oasis import clear_screen
from dbat.structs import GameWorld, descriptor_data, trig_vnum
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import parse_int

__all__ = ["script_editor"]

_MAIN_MENU, _NEW_TRIGGER, _DELETE_TRIGGER = 0, 1, 2


def _scan_int(s: str) -> tuple[int | None, str]:
    """A number as sscanf()'s %d reads one: blanks, a sign and at least one digit; and what follows it"""
    i = 0
    while i < len(s) and s[i] in " \t\n\v\f\r":
        i += 1
    start = i
    if i < len(s) and s[i] in "+-":
        i += 1
    digits = i
    while i < len(s) and s[i].isdigit():
        i += 1
    if i == digits:
        return None, s
    return parse_int(s[start:i]), s[i:]


def _position_and_vnum(line: str) -> tuple[int, trig_vnum]:
    """ "position, vnum", or a vnum alone for the end of the list: what sscanf(line, "%d, %d") read"""
    first, line = _scan_int(line)
    if first is None:
        return 0, trig_vnum(-1)  # which aborts the entry
    if line.startswith(","):
        second, _ = _scan_int(line[1:])
        if second is not None:
            return first, trig_vnum(second)
    return 999, trig_vnum(first)


class script_editor:
    def __init__(self, attach_type: int) -> None:
        self.attach_type = attach_type  # MOB_TRIGGER, OBJ_TRIGGER or WLD_TRIGGER: what the triggers should be for
        self.triggers: list[trig_vnum] = []  # the list being edited
        self.asking = _MAIN_MENU

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        """Shows the list and its menu, and waits for a choice from it."""
        self.asking = _MAIN_MENU
        clear_screen(g, d)
        write_to_output(g, d, "     Script Editor\r\n\r\n     Trigger List:\r\n")
        for i, vnum in enumerate(self.triggers, 1):
            proto = nn(nn(find_trigger(g, vnum)).proto)
            write_to_output(g, d, str_format("     {:>2d}) [@c{:d}@n] @c{}@n", i, vnum, proto.name))
            write_to_output(
                g, d, "   @g** Mis-matched Trigger Type **@n\r\n" if proto.attach_type != self.attach_type else "\r\n"
            )
        if not self.triggers:
            write_to_output(g, d, "     <none>\r\n")
        write_to_output(
            g,
            d,
            "\r\n @gN@n)  New trigger for this script\r\n @gD@n)  Delete a trigger in this script\r\n @gX@n)  Exit Script Editor\r\n\r\n     Enter choice :",
        )

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> bool:
        """A line typed at the submenu; False when the builder leaves it, for the owner's menu."""
        if self.asking == _MAIN_MENU:
            c = line[:1].lower()
            if c == "x":
                return False
            if c == "n":
                write_to_output(g, d, "\r\nPlease enter position, vnum   (ex: 1, 200):")
                self.asking = _NEW_TRIGGER
            elif c == "d":
                write_to_output(g, d, "     Which entry should be deleted?  0 to abort :")
                self.asking = _DELETE_TRIGGER
            else:
                self.menu(g, d)
            return True
        if self.asking == _NEW_TRIGGER:
            pos, vnum = _position_and_vnum(line)
            if pos > 0 and vnum != trig_vnum(0):  # anything else aborts a new trigger entry
                if find_trigger(g, vnum) is None:
                    write_to_output(g, d, "Invalid Trigger VNUM!\r\nPlease enter position, vnum   (ex: 1, 200):")
                    return True
                # quirk: position 1 is the first, but any other n goes after the nth, or at the end
                self.triggers.insert(0 if pos == 1 else min(pos, len(self.triggers)), vnum)
        else:
            pos = parse_int(line)
            if 0 < pos <= len(self.triggers):
                del self.triggers[pos - 1]
        self.menu(g, d)
        return True

    def help_context(self) -> int:
        """The context help for what is being asked (a CONTEXT_* number)."""
        return (CONTEXT_SCRIPT_MAIN_MENU, CONTEXT_SCRIPT_NEW_TRIGGER, CONTEXT_SCRIPT_DEL_TRIGGER)[self.asking]
