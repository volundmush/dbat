"""Oasis style OLC for DG scripts, as libs/dbat/src/dg/dg_olc.cpp: the trigger editor, a copy of one trigger with its
script as text, compiled and put into the world on saving; and formatting a script in the text editor. (Parts by Chris
Jacobson, Mark A. Heilpern, egreen and Welcor.)"""

from __future__ import annotations

from dbat.consts import (
    MAX_CMD_LENGTH,
    NUM_TRIG_TYPE_FLAGS,
    AdminLevel,
    ConnectionState,
    ContextHelp,
    LogLevel,
    MobTrig,
    ObjTrig,
    ScriptType,
    WldTrig,
)
from dbat.dg.diagnostics import report_compile_errors
from dbat.dg.program import lex
from dbat.dg.triggers import Trigger, TriggerPrototype
from dbat.dg.wizard import type_names
from dbat.entities import Zone
from dbat.name_table import name_table
from dbat.olc.editor import Editor
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.genolc import text_or_undefined
from dbat.olc.session import log_stops_editing
from dbat.olc.text_editor import TextEditor, TextSlot, smash_tilde
from dbat.olc.widgets import FlagMenu
from dbat.storage.world import save_triggers
from dbat.structs import descriptor_data, trig_vnum
from dbat.util.args import skip_spaces
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import compare_nocase_n, parse_int, search_replace
from dbat.vnum import raw_or_none
lazy from dbat.commands.wizard.comm import CmdWiznet

__all__ = ["TriggerEditor", "format_script", "start_trigger_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


def _types_for(attach_type: ScriptType) -> name_table:
    """The trigger types of what it is meant for"""
    if attach_type == ScriptType.ROOM:
        return WldTrig.labels()
    if attach_type == ScriptType.OBJECT:
        return ObjTrig.labels()
    return MobTrig.labels()


fields(
    Trigger,
    Field("name", FieldKind.TEXT, "Name", ContextHelp.TRIGEDIT_NAME),
    Field("attach_type", FieldKind.CHOICE, "Intended for", ContextHelp.TRIGEDIT_INTENDED, choices=ScriptType),
    Field("trigger_type", FieldKind.FLAGS, "Trigger types", ContextHelp.TRIGEDIT_TYPES),
    Field("narg", FieldKind.NUMBER, "Numeric Arg", ContextHelp.TRIGEDIT_NARG, low=0, high=100),
    Field("arglist", FieldKind.TEXT, "Arguments", ContextHelp.TRIGEDIT_ARGUMENT),
    Field("program", FieldKind.TEXT_BLOCK, "Commands", ContextHelp.TRIGEDIT_COMMANDS, limit=MAX_CMD_LENGTH),
)


class TriggerEditor(Editor):
    """The trigger editor: a copy of one trigger, with its script as text, compiled and put into the world on saving"""

    def __init__(self, d: descriptor_data) -> None:
        super().__init__(d)
        self.vnum = trig_vnum(0)
        self.zone: Zone | None = None
        self.trig = Trigger()
        self.script = ""  # its commands, as the text editor edits them
        self.changed = False
        self.types = FlagMenu(
            self, (), NUM_TRIG_TYPE_FLAGS, 2,
            footer=lambda: str_format("\r\nCurrent types : @c{}@n\r\nEnter type (0 to quit) : ",
                                      type_names(self.trig.attach_type, self.trig.trigger_type)),
            toggle=self.toggle_type, then=self.menu, invalid=None, help=ContextHelp.TRIGEDIT_TYPES, gap="  ",
        )  # fmt: skip

    def log_leave(self) -> None:
        log_stops_editing(self.d, nn(self.zone).number)

    def edit_new(self) -> None:
        self.trig.name = "new trigger"
        self.trig.trigger_type = MobTrig.GREET.word(0)
        self.trig.narg = 100
        self.script = "%echo% This trigger commandlist is not complete!\r\n"
        self.changed = False

    def edit_copy_of(self, proto: TriggerPrototype) -> None:
        """quirk: copying another trigger copies which prototype it counts as too, which saving then gives this
        trigger's prototype (TriggerPrototype.instances_of)"""
        self.trig.copy_from(proto)
        self.script = nn(self.trig.program).script()  # read again when the trigger is saved
        self.changed = False

    def menu(self) -> None:
        trig = self.trig
        attach = {ScriptType.OBJECT: "Objects", ScriptType.ROOM: "Rooms"}.get(trig.attach_type, "Mobiles")
        self.clear_screen()
        self.send(
            "Trigger Editor [@c{:d}@n]\r\n\r\n"
            "@g1@n) Name         : @y{}\r\n"
            "@g2@n) Intended for : @y{}\r\n"
            "@g3@n) Trigger types: @y{}\r\n"
            "@g4@n) Numeric Arg  : @y{:d}\r\n"
            "@g5@n) Arguments    : @y{}\r\n"
            "@g6@n) Commands:\r\n@c{}\r\n"
            "@gW@n) Copy Trigger\r\n@gZ@n) Wiznet\r\n@gQ@n) Quit\r\nEnter Choice :",
            self.vnum, trig.name, attach, type_names(trig.attach_type, trig.trigger_type), trig.narg, trig.arglist,
            self.script,
        )  # fmt: skip
        self.ask(self.main_choice, help=ContextHelp.TRIGEDIT_MAIN_MENU)

    def show_types(self) -> None:
        self.types.names = _types_for(self.trig.attach_type)
        self.types.show()

    def toggle_type(self, i: int) -> None:
        if 0 < i <= NUM_TRIG_TYPE_FLAGS:
            self.trig.trigger_type ^= 1 << (i - 1)  # the word, read as what the trigger is for
        self.changed = True  # quirk: a number out of range too

    def main_choice(self, line: str) -> None:
        match line[:1].lower():
            case "q":
                if not self.changed:
                    self.leave()
                    return
                if not self.trig.trigger_type:
                    self.send("Invalid Trigger Type! Answer a to abort quit!\r\n")
                self.ask(
                    self.confirm_save, "Do you wish to save your changes? : ", ContextHelp.TRIGEDIT_CONFIRM_SAVESTRING
                )
            case "1":
                self.ask(self.set_name, "Name: ", ContextHelp.TRIGEDIT_NAME)
            case "2":
                self.ask(self.set_intended, "0: Mobiles, 1: Objects, 2: Rooms: ", ContextHelp.TRIGEDIT_INTENDED)
            case "3":
                self.show_types()
            case "4":
                self.ask(self.set_narg, "Numeric argument: ", ContextHelp.TRIGEDIT_NARG)
            case "5":
                self.ask(self.set_argument, "Argument: ", ContextHelp.TRIGEDIT_ARGUMENT)
            case "6":
                self.send("Enter trigger commands: (/s saves /h for help)\r\n\r\n")
                self.send(self.script)
                self.edit_text(TextSlot(self, "script"), MAX_CMD_LENGTH, lambda _: self.menu(),
                               ContextHelp.TRIGEDIT_COMMANDS, writing=False)  # fmt: skip
                self.changed = True
            case "w":
                self.ask(self.copy_from, "Copy what trigger? ")
            case "z":
                message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
                CmdWiznet.run(self.ch, message)
            case _:
                self.menu()

    def confirm_save(self, line: str) -> None:
        g = self.world
        match line[:1].lower():
            case "y":
                ch = self.ch
                self.save()
                level = max(AdminLevel.BUILDER, ch.invis_level)
                mudlog(g, LogLevel.COMPLETE, level, True, "OLC: {} edits trigger {:d}", ch.display_name(), self.vnum)
                self.leave()
            case "n":
                self.leave()
            case "a":  # a aborts quitting
                self.menu()
            case _:
                self.send("Invalid choice!\r\n")
                self.send("Do you wish to save the trigger? : ")

    def set_name(self, line: str) -> None:
        self.trig.name = text_or_undefined(smash_tilde(line))
        self.changed = True
        self.menu()

    def set_intended(self, line: str) -> None:
        kind = ScriptType.by_id(parse_int(line))
        if kind is None:  # (the C++ took any number, as a mobile's)
            self.send("Invalid choice!\r\n")
            self.menu()
            return
        self.trig.attach_type = kind
        self.changed = True
        self.menu()

    def set_narg(self, line: str) -> None:
        self.trig.narg = _limit(parse_int(line), 0, 100)
        self.changed = True
        self.menu()

    def set_argument(self, line: str) -> None:
        self.trig.arglist = smash_tilde(line)
        self.changed = True
        self.menu()

    def copy_from(self, line: str) -> None:
        index = self.world.trigger_prototypes.find(trig_vnum(parse_int(line)))
        if index is not None:
            self.edit_copy_of(index)
        else:
            self.send("That trigger does not exist.\r\n")
        self.menu()

    def save(self) -> None:
        """Puts the trigger into the index, or the prototype there, and every live copy of it, takes the edited
        trigger. The zone's triggers are written to disk at once, not left for the builder to save: a trigger lost
        after being given to a mobile or object makes SYSERRs at the next boot."""
        g = self.world
        trig = self.trig
        trig.program = lex(self.script, "* No script")
        index = g.trigger_prototypes.find(self.vnum)
        if index is not None:
            proto = index
            proto.copy_from(trig)
            # Every live copy takes the new script for its next run. One that is running or waiting finishes on the
            # script it started, which its run holds, with its variables; tstat shows which those are.
            for _, live in g.triggers.visit():
                if live.prototype is index:
                    live.arglist = proto.arglist
                    live.name = proto.name
                    live.program = proto.program
                    live.trigger_type = proto.trigger_type
                    live.attach_type = proto.attach_type
                    live.narg = proto.narg
                    live.data_type = proto.data_type
        else:
            added = g.trigger_prototypes.emplace(self.vnum)
            trig.prototype = added
            added.vnum = self.vnum
            added.copy_from(trig)
        report_compile_errors(nn(g.trigger_prototypes.find(self.vnum)), self.d)
        saved = save_triggers(nn(self.zone))
        self.send(
            "Trigger saved to disk.\r\n" if saved else "Could not write the trigger file; nothing was changed.\r\n"
        )


def _begins(line: str, word: str) -> bool:
    """The start of a line of script, in either case"""
    return len(line) >= len(word) and compare_nocase_n(line, word, len(word)) == 0


def start_trigger_editor(d: descriptor_data, editor: TriggerEditor, number: trig_vnum) -> None:
    """The end of do_oasis_trigedit(): the trigger (or a new one) copied into the editor, and its menu."""
    g = d.world
    ch = editor.ch
    editor.vnum = number
    index = g.trigger_prototypes.find(number)
    if index is not None:
        editor.edit_copy_of(index)
    else:
        editor.edit_new()
    editor.menu()
    editor.open(ConnectionState.TRIGEDIT)
    mudlog(g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, True,
           "OLC: {} starts editing zone {:d} [trigger](allowed zone {:d})", ch.display_name(), nn(editor.zone).number,
           raw_or_none(ch.olc_zone))  # fmt: skip


def format_script(ed: TextEditor) -> bool:
    """Indents the script in the text editor by its blocks: False, leaving it as it was, for one that doesn't nest"""
    if not ed.text:
        return False
    text = ed.text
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
                ed.send(str_format("Unmatched 'end' or 'done' (line {:d})!\r\n", line_num))
                return False
            indent -= 1
            indent_next = False
        elif _begins(t, "else"):
            if not indent:
                ed.send(str_format("Unmatched 'else' (line {:d})!\r\n", line_num))
                return False
            indent -= 1
            indent_next = True
        elif _begins(t, "case") or _begins(t, "default"):
            if not indent:
                ed.send(str_format("Case/default outside switch (line {:d})!\r\n", line_num))
                return False
            if not found_case:  # so we don't indent multiple case statements without a break
                indent_next = True
            found_case = True
        elif _begins(t, "break"):
            if not found_case or not indent:
                ed.send(str_format("Break not in case (line {:d})!\r\n", line_num))
                return False
            found_case = False
            indent -= 1

        line = " " * (2 * indent) + t + "\r\n"
        if len(formatted) + len(line) > ed.limit - 1:
            ed.send("String too long, formatting aborted\r\n")
            return False
        formatted += line
        if indent_next:
            indent += 1
            indent_next = False

    if indent:
        ed.send("Unmatched if, while or switch ignored.\r\n")
    ed.text = formatted
    return True
