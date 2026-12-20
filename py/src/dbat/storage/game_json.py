"""The game's tables the admin panel edits, as documents: help entries, socials and assemblies (as hedit, aedit and
assedit edit them). They are still saved in their own files' forms (storage/text.py, storage/etc.py); these are what
the panel reads and writes, and what the history keeps.

A help entry is known by its first keyword, a social by its command (storage/game_keys.py); an assembly by the object
it makes."""

from __future__ import annotations

from dbat.consts import AssemblyType, Position
from dbat.storage.world_json import FileModel, file_text, member_named, name_of
from dbat.structs import Assembly, HelpEntry, SocialMessages
from dbat.util.args import take_quoted
from dbat.vnum import obj_vnum

__all__ = [
    "MESSAGES",
    "AssemblyDocument",
    "ComponentFile",
    "HelpDocument",
    "SocialDocument",
    "assembly_document",
    "assembly_product",
    "assembly_type",
    "first_keyword",
    "help_document",
    "help_text",
    "social_document",
    "social_from_document",
]

# A social's messages, by their fields' names (each None if it hasn't one)
MESSAGES = ("char_no_arg", "others_no_arg", "not_found", "char_auto", "others_auto", "char_found", "others_found",
            "vict_found", "char_body_found", "others_body_found", "vict_body_found", "char_obj_found",
            "others_obj_found")  # fmt: skip


class HelpDocument(FileModel):
    keywords: str  # its keywords line: words, or "words in quotes" as one; the first is what it's known by
    text: str = ""  # what follows that line
    min_level: int = 0


class SocialDocument(FileModel):
    command: str
    sort_as: str = ""
    hide: bool = False  # shown even to whom can't see who does it
    min_char_position: str = "dead"
    min_victim_position: str = "dead"
    min_level_char: int = 0
    char_no_arg: str | None = None
    others_no_arg: str | None = None
    not_found: str | None = None
    char_auto: str | None = None
    others_auto: str | None = None
    char_found: str | None = None
    others_found: str | None = None
    vict_found: str | None = None
    char_body_found: str | None = None
    others_body_found: str | None = None
    vict_body_found: str | None = None
    char_obj_found: str | None = None
    others_obj_found: str | None = None


class ComponentFile(FileModel):
    object: int
    extract: bool = True  # used up in the making
    in_the_room: bool = False  # in the room, not carried


class AssemblyDocument(FileModel):
    product: int  # the object made
    type: str = "make"
    components: list[ComponentFile] = []


# ---- help ----


def first_keyword(keywords: str) -> str:
    """The first of a keywords line's words (or of its "words in quotes")."""
    word, _ = take_quoted(keywords)
    return word


def help_document(entry: HelpEntry) -> HelpDocument:
    keywords, _, text = entry.entry.partition("\r\n")
    return HelpDocument(keywords=file_text(keywords), text=file_text(text), min_level=entry.min_level)


def help_text(document: HelpDocument) -> str:
    """The entry's text as the table holds it: its keywords line first, and "\r\n" line ends, the last line ended too
    (the file's level line, "#0", must start a line of its own)."""
    text = document.text.replace("\r\n", "\n").replace("\n", "\r\n")
    if text and not text.endswith("\r\n"):
        text += "\r\n"
    return f"{document.keywords.strip()}\r\n{text}"


# ---- socials ----


def social_document(s: SocialMessages) -> SocialDocument:
    messages = {name: None if getattr(s, name) is None else file_text(getattr(s, name)) for name in MESSAGES}
    return SocialDocument(command=s.command, sort_as=s.sort_as, hide=bool(s.hide),
                          min_char_position=name_of(s.min_char_position),
                          min_victim_position=name_of(s.min_victim_position), min_level_char=s.min_level_char,
                          **messages)  # fmt: skip


def social_from_document(document: SocialDocument) -> SocialMessages:
    """The social as the document has it; BadDocument if it can't be."""
    s = SocialMessages(
        command=document.command,
        sort_as=document.sort_as or document.command,
        hide=int(document.hide),
        min_level_char=document.min_level_char,
        min_char_position=member_named(Position, document.min_char_position, "position"),
        min_victim_position=member_named(Position, document.min_victim_position, "position"),
    )
    for name in MESSAGES:
        setattr(s, name, getattr(document, name) or None)  # (nothing is none, as aedit takes it)
    return s


# ---- assemblies ----


def assembly_document(a: Assembly) -> AssemblyDocument:
    return AssemblyDocument(product=a.lVnum.value, type=name_of(a.uchAssemblyType),
                            components=[ComponentFile(object=c.lVnum.value, extract=c.bExtract, in_the_room=c.bInRoom)
                                        for c in a.components])  # fmt: skip


def assembly_type(document: AssemblyDocument) -> AssemblyType:
    return member_named(AssemblyType, document.type, "assembly type")


def assembly_product(document: AssemblyDocument) -> obj_vnum:
    return obj_vnum(document.product)
