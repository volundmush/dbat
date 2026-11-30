"""The assembly editor, as libs/dbat/src/olc/assedit.cpp: one assembly, what it's assembled from and how; saved
however the builder leaves."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import dataclasses

from dbat.consts import CON_ASSEDIT, MAX_ASSM, AssemblyTypes
from dbat.entities.assemblies import (
    assemblyAddComponent,
    assemblyCreate,
    assemblyDestroy,
    assemblyGetAssemblyPtr,
    assemblySaveAssemblies,
)
from dbat.entities.character_utils import send_to_char
from dbat.entities.objects import obj_proto_of
from dbat.name_table import type_name
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, olc_session, open_session
from dbat.structs import GameWorld, component_data, descriptor_data, obj_vnum
from dbat.util.asserts import nn
from dbat.util.stringutils import parse_int

__all__ = ["assembly_editor", "start_assembly_editor"]

_MAIN_MENU, _ADD_COMPONENT, _EDIT_COMPONENT, _DELETE_COMPONENT, _EDIT_EXTRACT, _EDIT_INROOM, _EDIT_TYPES = range(7)


def _component_number(line: str) -> int:
    """A component's number in the menu, if the line is one: from 1"""
    return parse_int(line) if line[:1].isdigit() else 0


class assembly_editor(olc_session):
    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.vnum = obj_vnum(0)  # the object assembled
        self.type = 0  # ASSM_xxx
        self.components: list[component_data] = []
        self.editing = 0  # the component being edited

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, None)

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        ch = nn(d.character)
        send_to_char(g, ch, "Assembly Number: @c{:d}@n\r\nAssembly Name  : @y{}@n\r\nAssembly Type  : @y{}@n\r\nComponents:\r\n", self.vnum,
                     nn(obj_proto_of(g, self.vnum)).short_description, type_name(AssemblyTypes, self.type))  # fmt: skip
        if not self.components:
            send_to_char(g, ch, "   < NONE > \r\n")
        for i, part in enumerate(self.components):
            proto = obj_proto_of(g, part.lVnum)
            if proto is not None:
                send_to_char(g, ch, "@g{:>2d}@n) [@c{:>5d}@n] {:<20.20}  In room: @c{:<3.3}@n    Extract: @y{:<3.3}@n\r\n", i + 1, part.lVnum,
                             proto.short_description, "Yes" if part.bInRoom else "No", "Yes" if part.bExtract else "No")  # fmt: skip
            else:
                send_to_char(g, ch, "@g{:>2d}@n) @y ERROR --- Contact an Implementor @n\r\n ", i + 1)
        send_to_char(
            g,
            ch,
            "@gA@n) Add a new component.\r\n@gE@n) Edit a component.\r\n@gD@n) Delete a component.\r\n@gT@n) Change Assembly Type.\r\n@gQ@n) Quit.\r\n\r\nEnter your choice : ",
        )
        self.asking = _MAIN_MENU

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        answer = line[:1]
        number = _component_number(line)
        ch = nn(d.character)
        a = self.asking
        if a == _MAIN_MENU:
            if answer in ("q", "Q"):
                # due to the infrequent use of this code and restricted use, I decided to copy over changes regardless.
                assemblyDestroy(g, self.vnum)
                assemblyCreate(g, self.vnum, self.type)
                for part in self.components:
                    assemblyAddComponent(g, self.vnum, part.lVnum, part.bExtract, part.bInRoom)
                send_to_char(g, ch, "\r\nSaving all assemblies\r\n")
                assemblySaveAssemblies(g)
                leave_olc(g, d)
            elif answer in ("t", "T"):
                for counter in range(MAX_ASSM):
                    send_to_char(
                        g,
                        ch,
                        "@g{:>2d}@n) {:<20.20} {}",
                        counter + 1,
                        AssemblyTypes[counter],
                        "\r\n" if counter % 2 else "",
                    )
                send_to_char(g, ch, "Enter the assembly type : ")
                self.asking = _EDIT_TYPES
            elif answer in ("a", "A"):
                send_to_char(g, ch, "\r\nWhat is the vnum of the new component?")
                self.asking = _ADD_COMPONENT
            elif answer in ("e", "E"):
                send_to_char(g, ch, "\r\nEdit which component? ")
                self.asking = _EDIT_COMPONENT
            elif answer in ("d", "D"):
                send_to_char(g, ch, "\r\nWhich component do you wish to remove?")
                self.asking = _DELETE_COMPONENT
            else:
                self.menu(g, d)
        elif a == _EDIT_TYPES:
            if not answer.isdigit():
                self.menu(g, d)
            elif 1 <= number <= MAX_ASSM:
                self.type = number - 1
                self.menu(g, d)
            # quirk: any other number is ignored, and the type is asked for again without asking
        elif a == _ADD_COMPONENT:
            if not answer.isdigit():
                send_to_char(g, ch, "That object does not exist. Please try again\r\n")
                self.menu(g, d)
                return
            # quirk: whether the object exists isn't checked; the menu says ERROR for one that doesn't
            self.components.append(component_data(bExtract=True, bInRoom=False, lVnum=obj_vnum(number)))
            self.menu(g, d)
        elif a == _EDIT_COMPONENT:
            if 1 <= number <= len(self.components):
                self.editing = number - 1
                send_to_char(g, ch, "Is the item to be extracted when the assembly is created? (Y/N):")
                self.asking = _EDIT_EXTRACT
            else:
                self.menu(g, d)
        elif a == _DELETE_COMPONENT:
            if 1 <= number <= len(self.components):
                del self.components[number - 1]
            self.menu(g, d)
        elif a in (_EDIT_EXTRACT, _EDIT_INROOM):
            extract = a == _EDIT_EXTRACT
            if answer not in ("y", "Y", "n", "N"):
                send_to_char(g, ch, "Is the item to be extracted when the assembly is created? (Y/N)" if extract
                             else "Object in the room when assembly is created? (n =  in inventory):")  # fmt: skip
                return
            yes = answer in ("y", "Y")
            if extract:
                self.components[self.editing].bExtract = yes
                send_to_char(g, ch, "Should the object be in the room when assembly is created (n = in inventory)?")
                self.asking = _EDIT_INROOM
            else:
                self.components[self.editing].bInRoom = yes
                self.menu(g, d)


def start_assembly_editor(g: GameWorld, d: descriptor_data, vnum: obj_vnum) -> None:
    """The end of do_assedit(): the assembly copied into the editor, and its menu."""
    ch = nn(d.character)
    editor = assembly_editor()
    open_session(g, d, editor, "")
    existing = assemblyGetAssemblyPtr(g, vnum)
    if existing is None:
        send_to_char(g, ch, "That assembly does not exist\r\n")
        leave_olc(g, d)
        return
    editor.vnum = existing.lVnum
    editor.type = existing.uchAssemblyType
    editor.components = [dataclasses.replace(p) for p in existing.pComponents[: max(existing.lNumComponents, 0)]]
    if obj_proto_of(g, editor.vnum) is None:
        send_to_char(g, ch, "Assembled item may not exist, check the vnum and assembles (show assemblies). \r\n")
        leave_olc(g, d)  # for right now we just get out!
        return
    begin_editing(g, d, CON_ASSEDIT)
    editor.menu(g, d)
