"""The social editor, as libs/dbat/src/olc/aedit.cpp: one social, found by what it abbreviates, or new."""

from __future__ import annotations

import copy

from dbat.commands.socials import create_command_list
from dbat.consts import (
    AEDIT_PERMISSION,
    AdminLevel,
    ConnectionState,
    LogLevel,
    Position,
    SaveKind,
)
from dbat.olc.editor import Editor
from dbat.olc.fields import REFUSED, Field, FieldKind, fields
from dbat.storage import history
from dbat.storage.game_keys import social_key
from dbat.storage.text import save_socials
from dbat.structs import GameWorld, SocialMessages
from dbat.util.log import mudlog
from dbat.util.stringutils import delete_doubledollar, is_abbrev
from dbat.vnum import raw_or_none
lazy from dbat.net.session import GameSession

__all__ = ["SocialEditor", "start_social_editor"]

# A social's messages, in the order the menu and astat list them: (key, label, prompt, the SocialMessages field)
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

_COMMAND, _SORT_AS, _MIN_CHAR_POS, _MIN_VICT_POS, _MIN_LEVEL, _HIDE, *_MESSAGE_FIELDS = fields(
    SocialMessages,
    Field("command", FieldKind.TEXT, "Command", one_word=True),
    Field("sort_as", FieldKind.TEXT, "Sort as Command", one_word=True),
    Field("min_char_position", FieldKind.CHOICE, "Min Position[CH]", choices=Position),
    Field("min_victim_position", FieldKind.CHOICE, "Min Position[VT]", choices=Position),
    Field("min_level_char", FieldKind.NUMBER, "Min Level   [CH]", low=0),
    Field("hide", FieldKind.TOGGLE, "Show if Invisible"),
    *(
        Field(attr, FieldKind.TEXT, label, empty_is_none=True, clean=delete_doubledollar)
        for _, label, _, attr in _MESSAGES
    ),
)
_BY_KEY = {key: (prompt, field) for (key, _, prompt, _), field in zip(_MESSAGES, _MESSAGE_FIELDS, strict=True)}


def find_named_command(g: GameWorld, txt: str) -> str | None:
    """The name of the first command or social, by name, that the text names by abbreviating what it's sorted as or
    by being it; None for none."""
    for e in sorted(g.commands.entries, key=lambda e: e.name):
        if e.sort_as.startswith(txt) or e.name == txt:
            return e.name
    return None


def _save_to_disk(g: GameWorld) -> None:
    if save_socials(g):  # otherwise still listed as unsaved
        g.mark_saved(AEDIT_PERMISSION, SaveKind.ACT)


class SocialEditor(Editor):
    """The social editor: one social, found by what it abbreviates or new"""

    def __init__(self, d: GameSession, asked: str) -> None:
        super().__init__(d)
        self.keyword = asked  # what the builder asked to edit
        self.index = 0  # the social in g.soc_mess_list, or past its end for a new one
        self.action = SocialMessages()  # the social as it's being edited
        self.changed = False

    def log_leave(self) -> None:
        ch, g = self.ch, self.world
        mudlog(
            g,
            LogLevel.BRIEF,
            AdminLevel.IMMORTAL,
            True,
            f"OLC: {ch.display_name()} stops editing zone {-1} allowed zone {raw_or_none(ch.olc_zone)}",
        )

    def menu(self) -> None:
        a = self.action
        messages = "".join(
            f"@g{key}@n) {label}: @c{getattr(a, attr) if getattr(a, attr) is not None else '<Null>'}\r\n"
            for key, label, _, attr in _MESSAGES
        )
        self.send(
            "@n-- Action editor\r\n"
            f"@gn@n) Command         : @y{a.command:<15.15}@n @g1@n) Sort as Command  : @y{a.sort_as:<15.15}@n\r\n"
            f"@g2@n) Min Position[CH]: @c{a.min_char_position.label:<8.8}        @g3@n) Min Position [VT]: "
            f"@c{a.min_victim_position.label:<8.8}\r\n"
            f"@g4@n) Min Level   [CH]: @c{a.min_level_char:<3}             @g5@n) Show if Invisible: "
            f"@c{'HIDDEN' if a.hide else 'NOT HIDDEN'}\r\n"
            f"{messages}@gq@n) Quit\r\nEnter Choice:"
        )
        self.ask(self.main_choice)

    def find_from(self, first: int) -> bool:
        """Finds the first social from `first` on that the keyword abbreviates: True if there is one"""
        g = self.world
        past = max(first, g.top_of_socialt + 1)  # the index when there's none
        found = (i for i in range(first, past) if is_abbrev(self.keyword, g.soc_mess_list[i].command))
        self.index = next(found, past)
        return self.index < past

    def adding(self) -> bool:
        return self.index > self.world.top_of_socialt

    def offer(self) -> None:
        """Asks whether to edit the social found, or to add a new one"""
        if self.adding():
            self.ask(self.confirm_add, f"Do you wish to add the '{self.keyword}' action? ")
        else:
            self.ask(self.confirm_edit, f"Do you wish to edit the '{self.found().command}' action? ")

    def found(self) -> SocialMessages:
        return self.world.soc_mess_list[self.index]

    def confirm_edit(self, line: str) -> None:
        match line[:1]:
            case "y" | "Y":
                self.action = copy.deepcopy(self.found())
                self.changed = False
                self.menu()
            case "q" | "Q":
                self.leave()
            case "n" | "N":
                if not self.find_from(self.index + 1) and find_named_command(self.world, self.keyword) is not None:
                    self.leave()
                    return
                self.offer()
            case _:
                self.send(f"Invalid choice!\r\nDo you wish to edit the '{self.found().command}' action? ")

    def confirm_add(self, line: str) -> None:
        match line[:1]:
            case "y" | "Y":
                a = self.action
                a.command = a.sort_as = self.keyword
                a.min_victim_position = a.min_char_position = Position.STANDING
                a.char_no_arg = a.others_no_arg = "This action is unfinished."
                self.menu()
                self.changed = False
            case "n" | "N" | "q" | "Q":
                self.leave()
            case _:
                self.send(f"Invalid choice!\r\nDo you wish to add the '{self.keyword}' action? ")

    def confirm_save(self, line: str) -> None:
        match line[:1]:
            case "y" | "Y":
                command = self.action.command
                self.save()
                mudlog(
                    self.world,
                    LogLevel.COMPLETE,
                    AdminLevel.IMPLEMENTOR,
                    True,
                    f"OLC: {self.ch.display_name()} edits action {command}",
                )
                self.leave()
                self.send("Action saved to disk.\r\n")
            case "n" | "N":
                self.leave()
            case _:
                self.send("Invalid choice!\r\nDo you wish to save your changes? : ")

    def save(self) -> None:
        """Puts the social into the table and writes the socials out"""
        g = self.world
        saved = self.action
        was = None if self.adding() else social_key(g, self.found())
        before = None if was is None else history.snapshot(g, "social", was)
        if self.adding():
            g.top_of_socialt += 1
            if len(g.soc_mess_list) > g.top_of_socialt:
                g.soc_mess_list[g.top_of_socialt] = self.action
            else:
                g.soc_mess_list.append(self.action)
        else:
            self.action.act_nr = self.found().act_nr
            g.soc_mess_list[self.index] = self.action
        self.action = SocialMessages()  # the table's now
        create_command_list(g)
        g.mark_unsaved(AEDIT_PERMISSION, SaveKind.ACT)
        _save_to_disk(g)  # autosave by Rumble
        # in the history: the social as it was, and as it is now (by its new command, if that changed)
        now = social_key(g, saved)
        if was is not None:
            history.record(g, self.who(), "social", was, before)
        if now is not None and now != was:
            history.record(g, self.who(), "social", now, None)

    def main_choice(self, line: str) -> None:
        answer = line[:1]
        match answer:
            case "q" | "Q":
                if self.changed:
                    self.ask(self.confirm_save, "Do you wish to save your changes? : ")
                else:
                    self.leave()
            case "n" | "N":
                self.ask_field(_COMMAND, "Enter action name: ")
            case "1":
                self.ask_field(_SORT_AS, "Enter sort info for this action (for the command listing): ")
            case "2" | "3":
                whose = "Character" if answer == "2" else "Victim"
                positions = "".join(f"   {p.id}) {p.label}\r\n" for p in Position)
                self.ask_field(
                    _MIN_CHAR_POS if answer == "2" else _MIN_VICT_POS,
                    f"Enter the minimum position the {whose} has to be in to activate social:\r\n{positions}Enter "
                    "choice: ",
                )
            case "4":
                self.ask_field(_MIN_LEVEL, "Enter new minimum level for social: ")
            case "5":
                self.action.hide = 0 if self.action.hide else 1
                self.menu()
                self.changed = True
            case _ if (row := _BY_KEY.get(answer.lower())) is not None:
                prompt, field = row
                old = field.get(self.action)
                self.ask_field(field, f"{prompt}\r\n[OLD]: {old if old is not None else 'NULL'}\r\n[NEW]: ")
            case _:
                self.menu()

    def ask_field(self, field: Field, prompt: str) -> None:
        """Asks for a field: what it won't take goes back to the menu, unchanged"""

        def answer(line: str) -> None:
            value = field.read(line)
            if value is REFUSED:
                self.menu()
                return
            field.set(self.action, value)
            self.changed = True
            self.menu()

        self.ask(answer, prompt)


def start_social_editor(d: GameSession, arg: str) -> None:
    """The end of do_oasis_aedit(): the social found (or the question of a new one), as the editor opens."""
    g = d.world
    editor = SocialEditor(d, arg)
    editor.attach("do_oasis")
    if not editor.find_from(0):
        name = find_named_command(g, arg)
        if name is not None:
            editor.ch.send(f"The '{arg}' command already exists ({name}).\r\n")
            editor.leave()
            return
    editor.offer()
    editor.open(ConnectionState.AEDIT)
    mudlog(g, LogLevel.COMPLETE, AdminLevel.IMMORTAL, True, f"OLC: {editor.ch.display_name()} starts editing actions.")
