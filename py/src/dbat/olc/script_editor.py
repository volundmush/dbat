"""The script editor, as libs/dbat/src/olc/script_editor.cpp: the submenu of redit, oedit and medit that lists the
triggers a room, object or mobile starts with, and adds and removes them. It edits its own copy of the list, which the
owning editor puts into the world when it saves, so leaving without saving leaves the prototype as it was. (Once
dg_olc.c's dg_script_menu() and dg_script_edit_parse(), by Chris Jacobson, Mark Heilpern and Welcor.)"""

from __future__ import annotations

from collections.abc import Callable

from dbat.consts import ContextHelp, ScriptType
from dbat.olc.editor import Editor
from dbat.structs import trig_vnum
from dbat.util.asserts import nn
from dbat.util.stringutils import parse_int

__all__ = ["ScriptList"]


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


class ScriptList:
    """The script submenu: opened, it asks its owner's questions until the builder leaves it, then calls then()."""

    def __init__(self, owner: Editor, attach_type: ScriptType) -> None:
        self.owner = owner
        self.attach_type = attach_type  # what the triggers should be for
        self.triggers: list[trig_vnum] = []  # the list being edited
        self.then: Callable[[], None] = lambda: None

    def open(self, then: Callable[[], None]) -> None:
        self.then = then
        self.menu()

    def menu(self) -> None:
        """Shows the list and its menu, and waits for a choice from it."""
        e = self.owner
        g = e.world
        e.clear_screen()
        e.send("     Script Editor\r\n\r\n     Trigger List:\r\n")
        for i, vnum in enumerate(self.triggers, 1):
            proto = nn(g.trigger_prototypes.find(vnum))
            e.send("     {:>2d}) [@c{:d}@n] @c{}@n", i, vnum, proto.name)
            e.send("   @g** Mis-matched Trigger Type **@n\r\n" if proto.attach_type != self.attach_type else "\r\n")
        if not self.triggers:
            e.send("     <none>\r\n")
        e.send(
            "\r\n @gN@n)  New trigger for this script\r\n @gD@n)  Delete a trigger in this script\r\n"
            " @gX@n)  Exit Script Editor\r\n\r\n     Enter choice :"
        )
        e.ask(self.choice, help=ContextHelp.SCRIPT_MAIN_MENU)

    def choice(self, line: str) -> None:
        match line[:1].lower():
            case "x":
                self.then()
            case "n":
                self.owner.ask(
                    self.add, "\r\nPlease enter position, vnum   (ex: 1, 200):", ContextHelp.SCRIPT_NEW_TRIGGER
                )
            case "d":
                self.owner.ask(self.delete, "     Which entry should be deleted?  0 to abort :",
                               ContextHelp.SCRIPT_DEL_TRIGGER)  # fmt: skip
            case _:
                self.menu()

    def add(self, line: str) -> None:
        pos, vnum = _position_and_vnum(line)
        if pos > 0 and vnum != trig_vnum(0):  # anything else aborts a new trigger entry
            if self.owner.world.trigger_prototypes.find(vnum) is None:
                self.owner.send("Invalid Trigger VNUM!\r\nPlease enter position, vnum   (ex: 1, 200):")
                return
            # quirk: position 1 is the first, but any other n goes after the nth, or at the end
            self.triggers.insert(0 if pos == 1 else min(pos, len(self.triggers)), vnum)
        self.menu()

    def delete(self, line: str) -> None:
        pos = parse_int(line)
        if 0 < pos <= len(self.triggers):
            del self.triggers[pos - 1]
        self.menu()
