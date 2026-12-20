"""The game's tables in the admin panel (PYTHON_PORT.md, "Admin mode"): help entries, socials and assemblies, each a
kind of net/admin_kinds.py's, its document storage/game_json.py's.

Who may edit them is who may use their telnet editors: help an Immortal or higher (hedit), socials a Builder (aedit),
assemblies a God (assedit). A document is put into the game as its editor's save puts it, and saved:

- a help entry into the help table, which is written out and read back (so its keywords each find it again);
- a social into the socials, the command table made again (its socials sorted), and the socials written out;
- an assembly made again from its components, and the assemblies written out.

What the editors refuse is refused (net/admin_rules.py). While anyone has hedit or aedit open, help or the socials
aren't changed here: those editors hold their entry by its place in the table, which a change here would move. None of
the three editors deletes; here each may be (and made again from the history)."""

from __future__ import annotations

from typing import cast

from pydantic import BaseModel

from dbat.commands.socials import create_command_list
from dbat.consts import AEDIT_PERMISSION, HEDIT_PERMISSION, AdminLevel, SaveKind
from dbat.entities.assemblies import assemblyAddComponent, assemblyCreate, assemblyDestroy
from dbat.net import admin_rules, staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import PanelKind, register
from dbat.olc.aedit import SocialEditor, find_named_command
from dbat.olc.assedit import AssemblyEditor
from dbat.olc.hedit import HelpEditor, save_help_to_disk
from dbat.storage import history
from dbat.storage.etc import save_assemblies
from dbat.storage.game_json import (
    AssemblyDocument,
    HelpDocument,
    SocialDocument,
    assembly_product,
    assembly_type,
    first_keyword,
    help_text,
    social_from_document,
)
from dbat.storage.game_keys import help_entries, help_entry, socials_keyed
from dbat.storage.text import save_socials
from dbat.storage.world_json import BadDocument
from dbat.structs import GameWorld, HelpEntry
from dbat.util.asserts import nn
from dbat.vnum import obj_vnum

__all__ = ["Assemblies", "AssemblyListed", "Help", "HelpListed", "SocialListed", "Socials"]


class HelpListed(BaseModel):
    key: str
    keywords: str
    min_level: int
    editable: bool


class SocialListed(BaseModel):
    command: str
    sort_as: str
    min_level: int
    editable: bool


class AssemblyListed(BaseModel):
    number: int  # the product's
    name: str
    type: str
    components: int
    editable: bool


def _at_least(account: Account, level: AdminLevel, who: str) -> None:
    if staff.level_of(account) < level:
        raise Refused("not_allowed", f"{who} are edited by {level.name.replace('_', ' ').title()}s and above.")


def _may(account: Account, level: AdminLevel) -> bool:
    return staff.level_of(account) >= level


def _matches(q: str | None, *texts: str) -> bool:
    return q is None or any(q.strip().lower() in text.lower() for text in texts)


def _check(g: GameWorld, kind: history.Thing, number: history.Key, document: BaseModel) -> None:
    now = history.document_of(g, kind, number)
    typed = cast("HelpDocument | SocialDocument | AssemblyDocument", document)
    admin_rules.must_be_better(
        admin_rules.game_problems(g, cast("HelpDocument | SocialDocument | AssemblyDocument", now))
        if now is not None
        else set(),
        admin_rules.game_problems(g, typed),
    )


def _bad(e: BadDocument) -> Refused:
    return Refused("bad_document", str(e)[:1].upper() + str(e)[1:] + ".")


def _whose_editor(g: GameWorld, editor: type) -> str | None:
    for d in g.each_connection():
        if isinstance(d.olc, editor) and d.character is not None:
            return d.character.name
    return None


def _base(key: str) -> str:
    """A key without its "~2" (a help entry's whose first keyword another's has too)."""
    name, mark, n = key.rpartition("~")
    return name if mark and n.isdigit() else key


@register
class Help(PanelKind[str]):
    thing = "help"
    route = "help"
    singular = "help entry"
    model = HelpDocument
    listed = HelpListed
    key_type = str

    def number_of(self, document: BaseModel) -> str:
        return first_keyword(cast("HelpDocument", document).keywords)

    def keeps_number(self, document: BaseModel, number: str) -> bool:
        return self.number_of(document) == _base(number)

    def may_edit(self, g: GameWorld, account: Account, number: str) -> None:
        _at_least(account, AdminLevel.IMMORTAL, "Help entries")

    def editing(self, g: GameWorld, number: str) -> str | None:
        """Anyone in hedit: it holds the entry it edits by its place in the table."""
        return _whose_editor(g, HelpEditor) or ("Someone" if g.HEDITS else None)

    def write(self, g: GameWorld, account: Account, number: str, document: BaseModel, new: bool) -> None:
        assert isinstance(document, HelpDocument)
        _check(g, "help", number, document)
        if new:
            g.help_table.append(HelpEntry(keywords=number, entry=help_text(document), min_level=document.min_level))
        else:
            entry = nn(help_entry(g, number))
            entry.entry, entry.min_level = help_text(document), document.min_level
        g.send_to_imm(f"@gHedit@D: @w{account.user}@G has just edited and saved, @Y{document.keywords}@G.@n")
        g.mark_unsaved(HEDIT_PERMISSION, SaveKind.HLP)
        save_help_to_disk(g)  # (as hedit: the table written out, and read back)

    def remove(self, g: GameWorld, account: Account, number: str) -> None:
        entry = nn(help_entry(g, number))
        g.help_table.remove(entry)
        g.mark_unsaved(HEDIT_PERMISSION, SaveKind.HLP)
        save_help_to_disk(g)

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        editable = _may(account, AdminLevel.IMMORTAL)
        out: list[BaseModel] = []
        for key, entry in help_entries(g).items():
            keywords = entry.entry.partition("\r\n")[0]
            if _matches(q, key, keywords):
                out.append(HelpListed(key=key, keywords=keywords, min_level=entry.min_level, editable=editable))
            if len(out) >= limit:
                break
        return out


@register
class Socials(PanelKind[str]):
    thing = "social"
    route = "socials"
    singular = "social"
    model = SocialDocument
    listed = SocialListed
    key_type = str

    def number_of(self, document: BaseModel) -> str:
        return cast("SocialDocument", document).command

    def keeps_number(self, document: BaseModel, number: str) -> bool:
        return self.number_of(document) == _base(number)

    def may_edit(self, g: GameWorld, account: Account, number: str) -> None:
        _at_least(account, AdminLevel.BUILDER, "Socials")

    def editing(self, g: GameWorld, number: str) -> str | None:
        """Anyone in aedit: it holds the social it edits by its place in the table."""
        return _whose_editor(g, SocialEditor)

    def write(self, g: GameWorld, account: Account, number: str, document: BaseModel, new: bool) -> None:
        assert isinstance(document, SocialDocument)
        _check(g, "social", number, document)
        if new and (named := find_named_command(g, document.command)) is not None:
            raise Refused("exists", f"The '{document.command}' command already exists ({named}).")
        try:
            social = social_from_document(document)
        except BadDocument as e:
            raise _bad(e) from None
        if new:  # (as aedit adds one: after the last)
            g.top_of_socialt += 1
            if len(g.soc_mess_list) > g.top_of_socialt:
                g.soc_mess_list[g.top_of_socialt] = social
            else:
                g.soc_mess_list.append(social)
        else:
            old = socials_keyed(g)[number]
            social.act_nr = old.act_nr
            g.soc_mess_list[g.soc_mess_list.index(old)] = social
        _save_socials(g)

    def remove(self, g: GameWorld, account: Account, number: str) -> None:
        del g.soc_mess_list[g.soc_mess_list.index(socials_keyed(g)[number])]
        g.top_of_socialt -= 1
        _save_socials(g)

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        editable = _may(account, AdminLevel.BUILDER)
        out: list[BaseModel] = []
        for key, s in socials_keyed(g).items():
            if _matches(q, key, s.sort_as):
                out.append(SocialListed(command=key, sort_as=s.sort_as, min_level=s.min_level_char, editable=editable))
            if len(out) >= limit:
                break
        return out


def _save_socials(g: GameWorld) -> None:
    """As aedit's save: the command table made again (its socials sorted), and the socials written out."""
    create_command_list(g)
    g.mark_unsaved(AEDIT_PERMISSION, SaveKind.ACT)
    if save_socials(g):  # (otherwise still listed as unsaved)
        g.mark_saved(AEDIT_PERMISSION, SaveKind.ACT)


@register
class Assemblies(PanelKind[int]):
    thing = "assembly"
    route = "assemblies"
    singular = "assembly"
    model = AssemblyDocument
    listed = AssemblyListed

    def number_of(self, document: BaseModel) -> int:
        return cast("AssemblyDocument", document).product

    def may_edit(self, g: GameWorld, account: Account, number: int) -> None:
        _at_least(account, AdminLevel.GOD, "Assemblies")

    def editing(self, g: GameWorld, number: int) -> str | None:
        for d in g.each_connection():
            if isinstance(d.olc, AssemblyEditor) and d.olc.vnum == obj_vnum(number) and d.character is not None:
                return d.character.name
        return None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
        assert isinstance(document, AssemblyDocument)
        _check(g, "assembly", number, document)
        try:
            kind = assembly_type(document)
        except BadDocument as e:
            raise _bad(e) from None
        vnum = assembly_product(document)
        # As assedit's quitting: made again
        if g.assembly(vnum) is not None:
            assemblyDestroy(g, vnum)
        assemblyCreate(g, vnum, kind)
        for c in document.components:
            assemblyAddComponent(g, vnum, obj_vnum(c.object), c.extract, c.in_the_room)
        save_assemblies(g)

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        assemblyDestroy(g, obj_vnum(number))
        save_assemblies(g)

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        editable = _may(account, AdminLevel.GOD)
        out: list[BaseModel] = []
        for a in g.assemblies:
            proto = g.obj_proto(a.lVnum)
            name = proto.short_description if proto is not None else ""
            if _matches(q, str(a.lVnum.value), name):
                out.append(AssemblyListed(number=a.lVnum.value, name=name, type=a.uchAssemblyType.name.lower(),
                                          components=len(a.components), editable=editable))  # fmt: skip
            if len(out) >= limit:
                break
        return out
