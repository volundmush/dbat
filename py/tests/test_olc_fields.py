"""The OLC's field tables (dbat.olc.fields, PYTHON_PORT.md §8.16): what each kind's fields read, and their registry."""

from __future__ import annotations

from dbat.consts import AssemblyType, Position
from dbat.olc import aedit, assedit
from dbat.olc.fields import REFUSED, Field, FieldKind, fields_of
from dbat.structs import assembly_data, social_messg


def test_registry() -> None:
    assert aedit is not None and assedit is not None  # (importing them registers their tables)
    social = {f.attr: f for f in fields_of(social_messg)}
    assert social["command"].kind is FieldKind.TEXT
    assert social["min_char_position"].choices is Position
    assert len(social) == 19
    assert [f.attr for f in fields_of(assembly_data)] == ["lVnum", "uchAssemblyType", "components"]
    assert fields_of(int) == ()


def test_read() -> None:
    word = Field("command", FieldKind.TEXT, "Command", one_word=True)
    assert word.read("nod") == "nod"
    assert word.read("two words") is REFUSED
    assert word.read("") is REFUSED
    message = Field("char_no_arg", FieldKind.TEXT, "Message", empty_is_none=True, limit=5)
    assert message.read("") is None
    assert message.read("abcdefgh") == "abcde"
    level = Field("min_level_char", FieldKind.NUMBER, "Level", low=0, high=10)
    assert level.read("7") == 7
    assert level.read("-1") is REFUSED
    assert level.read("11") is REFUSED
    assert level.read("") is REFUSED
    kind = Field("uchAssemblyType", FieldKind.CHOICE, "Type", choices=AssemblyType)
    assert kind.read(str(AssemblyType.MAKE.id)) is AssemblyType.MAKE
    assert kind.read("999") is REFUSED


def test_paths() -> None:
    f = Field("min_char_position", FieldKind.CHOICE, "Position", choices=Position)
    s = social_messg()
    f.set(s, Position.SITTING)
    assert f.get(s) is Position.SITTING
