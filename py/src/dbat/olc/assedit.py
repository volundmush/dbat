"""The assembly editor, as libs/dbat/src/olc/assedit.cpp: one assembly, what it's assembled from and how; saved
however the builder leaves."""

from __future__ import annotations

import dataclasses

from dbat.consts import AssemblyType, ConnectionState
from dbat.entities.assemblies import assemblyAddComponent, assemblyCreate, assemblyDestroy
from dbat.olc.editor import Editor
from dbat.olc.fields import Field, FieldKind, fields
from dbat.storage import history
from dbat.storage.etc import save_assemblies
from dbat.structs import Assembly, AssemblyComponent, obj_vnum
from dbat.util.asserts import nn
from dbat.util.stringutils import parse_int
lazy from dbat.net.session import GameSession

__all__ = ["AssemblyEditor", "start_assembly_editor"]

_VNUM, _TYPE, _COMPONENTS = fields(
    Assembly,
    Field("lVnum", FieldKind.VNUM, "Assembly Number"),
    Field("uchAssemblyType", FieldKind.CHOICE, "Assembly Type", choices=AssemblyType),
    Field("components", FieldKind.LIST, "Components"),
)


def _component_number(line: str) -> int:
    """A component's number in the menu, if the line is one: from 1"""
    return parse_int(line) if line[:1].isdigit() else 0


class AssemblyEditor(Editor):
    """The assembly editor: one assembly, saved however the builder leaves"""

    def __init__(self, d: GameSession) -> None:
        super().__init__(d)
        self.vnum = obj_vnum(0)  # the object assembled
        self.type = AssemblyType.MAKE
        self.components: list[AssemblyComponent] = []
        self.editing = 0  # the component being edited

    def log_leave(self) -> None:
        self.log_stops_editing(None)

    def menu(self) -> None:
        g = self.world
        ch = self.ch
        ch.send(
            f"Assembly Number: @c{self.vnum}@n\r\nAssembly Name  : "
            f"@y{nn(g.obj_proto(self.vnum)).short_description}@n\r\nAssembly Type  : @y{self.type.label}@n\r\n"
            "Components:\r\n"
        )
        if not self.components:
            ch.send("   < NONE > \r\n")
        for i, part in enumerate(self.components):
            proto = g.obj_proto(part.lVnum)
            if proto is not None:
                ch.send(
                    f"@g{i + 1:>2}@n) [@c{part.lVnum:>5}@n] {proto.short_description:<20.20}  In room: "
                    f"@c{'Yes' if part.bInRoom else 'No':<3.3}@n    Extract: "
                    f"@y{'Yes' if part.bExtract else 'No':<3.3}@n\r\n"
                )
            else:
                ch.send(f"@g{i + 1:>2}@n) @y ERROR --- Contact an Implementor @n\r\n ")
        ch.send(
            "@gA@n) Add a new component.\r\n@gE@n) Edit a component.\r\n@gD@n) Delete a component.\r\n"
            "@gT@n) Change Assembly Type.\r\n@gQ@n) Quit.\r\n\r\nEnter your choice : "
        )
        self.ask(self.main_choice)

    def main_choice(self, line: str) -> None:
        g = self.world
        ch = self.ch
        match line[:1]:
            case "q" | "Q":
                # due to the infrequent use of this code and restricted use, I decided to copy over changes regardless.
                before = history.snapshot(g, "assembly", self.vnum.value)
                assemblyDestroy(g, self.vnum)
                assemblyCreate(g, self.vnum, self.type)
                for part in self.components:
                    assemblyAddComponent(g, self.vnum, part.lVnum, part.bExtract, part.bInRoom)
                ch.send("\r\nSaving all assemblies\r\n")
                save_assemblies(g)
                history.record(g, self.who(), "assembly", self.vnum.value, before)
                self.leave()
            case "t" | "T":
                self.type_menu()
            case "a" | "A":
                ch.send("\r\nWhat is the vnum of the new component?")
                self.ask(self.add_component)
            case "e" | "E":
                ch.send("\r\nEdit which component? ")
                self.ask(self.edit_component)
            case "d" | "D":
                ch.send("\r\nWhich component do you wish to remove?")
                self.ask(self.delete_component)
            case _:
                self.menu()

    def type_menu(self) -> None:
        for kind in AssemblyType:
            self.ch.send(f"@g{kind.id + 1:>2}@n) {kind.label:<20.20} {'\r\n' if kind.id % 2 else ''}")
        self.ch.send("Enter the assembly type : ")
        self.ask(self.set_type)

    def set_type(self, line: str) -> None:
        if not line[:1].isdigit():
            self.menu()
        elif (kind := AssemblyType.by_id(_component_number(line) - 1)) is not None:
            self.type = kind
            self.menu()
        else:
            self.type_menu()

    def add_component(self, line: str) -> None:
        if not line[:1].isdigit() or self.world.obj_proto(obj_vnum(_component_number(line))) is None:
            self.ch.send("That object does not exist. Please try again\r\n")
            self.menu()
            return
        self.components.append(AssemblyComponent(bExtract=True, bInRoom=False, lVnum=obj_vnum(_component_number(line))))
        self.menu()

    def edit_component(self, line: str) -> None:
        number = _component_number(line)
        if 1 <= number <= len(self.components):
            self.editing = number - 1
            self.ch.send("Is the item to be extracted when the assembly is created? (Y/N):")
            self.ask(self.set_extract)
        else:
            self.menu()

    def delete_component(self, line: str) -> None:
        number = _component_number(line)
        if 1 <= number <= len(self.components):
            del self.components[number - 1]
        self.menu()

    def set_extract(self, line: str) -> None:
        if line[:1] not in ("y", "Y", "n", "N"):
            self.ch.send("Is the item to be extracted when the assembly is created? (Y/N)")
            return
        self.components[self.editing].bExtract = line[:1] in ("y", "Y")
        self.ch.send("Should the object be in the room when assembly is created (n = in inventory)?")
        self.ask(self.set_in_room)

    def set_in_room(self, line: str) -> None:
        if line[:1] not in ("y", "Y", "n", "N"):
            self.ch.send("Object in the room when assembly is created? (n =  in inventory):")
            return
        self.components[self.editing].bInRoom = line[:1] in ("y", "Y")
        self.menu()


def start_assembly_editor(d: GameSession, vnum: obj_vnum) -> None:
    """The end of do_assedit(): the assembly copied into the editor, and its menu."""
    g = d.world
    editor = AssemblyEditor(d)
    editor.attach()
    existing = g.assembly(vnum)
    if existing is None:
        editor.ch.send("That assembly does not exist\r\n")
        editor.leave()
        return
    editor.vnum = existing.lVnum
    editor.type = existing.uchAssemblyType
    editor.components = [dataclasses.replace(p) for p in existing.components]
    if g.obj_proto(editor.vnum) is None:
        editor.ch.send("Assembled item may not exist, check the vnum and assembles (show assemblies). \r\n")
        editor.leave()  # for right now we just get out!
        return
    editor.open(ConnectionState.ASSEDIT)
    editor.menu()
