"""Reading scene files: the format is described in libs/dbat/tests/scene_lang.hpp, and this reads it the same way.

A file is lines. Blank lines and lines starting with '#' are ignored. A scene starts with a header at the start of a
line, `scene "name" "line" [fighting] [by_mob] [seeds=N]`, and its setup statements follow on indented lines:
calls, `let name = expr`, and `target.field = expr`.

Names aren't resolved here: that needs the registry of functions and constants, which comes with the ported game.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

type Expr = Literal | Name | Call | Binary | Negate


@dataclass(frozen=True, slots=True)
class Literal:
    value: int | float | str | bool | None


@dataclass(frozen=True, slots=True)
class Name:
    """A local, a role (att, victim, helper, android, chest) or a constant (POS_SLEEPING, aff_flag::zanzoken)."""

    name: str


@dataclass(frozen=True, slots=True)
class Call:
    function: str
    args: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Binary:
    op: str  # + - * / %, with C's integer semantics
    left: Expr
    right: Expr


@dataclass(frozen=True, slots=True)
class Negate:
    operand: Expr


@dataclass(frozen=True, slots=True)
class Eval:
    expr: Expr
    line: int


@dataclass(frozen=True, slots=True)
class Let:
    name: str
    expr: Expr
    line: int


@dataclass(frozen=True, slots=True)
class Assign:
    target: Expr
    field: str
    expr: Expr
    line: int


type Statement = Eval | Let | Assign


@dataclass(slots=True)
class Scene:
    name: str
    line: str  # what the attacker types
    fighting: bool = False
    by_mob: bool = False
    seeds: int = 0  # 0: the harness's default
    setup: list[Statement] = field(default_factory=list[Statement])
    where: str = ""


class SceneError(Exception):
    pass


ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "0": "\0", "\\": "\\", '"': '"'}


def _is_name_char(c: str) -> bool:
    return c.isascii() and (c.isalnum() or c == "_")


class _Parser:
    def __init__(self, text: str, where: str) -> None:
        self.s = text
        self.pos = 0
        self.where = where

    def error(self, wanted: str) -> SceneError:
        return SceneError(f"{self.where}: wanted {wanted} at {self.s[self.pos :]!r}")

    def peek(self) -> str:
        return self.s[self.pos] if self.pos < len(self.s) else ""

    def skip(self) -> None:
        while self.pos < len(self.s) and self.s[self.pos] in " \t\r\n\f\v":
            self.pos += 1

    def expect(self, c: str) -> None:
        self.skip()
        if self.peek() != c:
            raise self.error(repr(c))
        self.pos += 1

    def word_ahead(self, w: str) -> bool:
        end = self.pos + len(w)
        return self.s.startswith(w, self.pos) and (end == len(self.s) or not _is_name_char(self.s[end]))

    def identifier(self) -> str:
        self.skip()
        start = self.pos
        while self.pos < len(self.s):
            c = self.s[self.pos]
            if _is_name_char(c):
                self.pos += 1
            elif self.s.startswith("::", self.pos):
                self.pos += 2
            else:
                break
        if start < len(self.s) and self.s[start].isdigit():
            return ""
        return self.s[start : self.pos]

    def statement(self, line: int) -> Statement:
        self.skip()
        st: Statement
        if self.word_ahead("let"):
            self.pos += 3
            name = self.identifier()
            if not name:
                raise self.error("a name after let")
            self.expect("=")
            st = Let(name, self.expr(), line)
        else:
            e = self.expr()
            self.skip()
            if self.peek() == ".":
                self.pos += 1
                fld = self.identifier()
                if not fld:
                    raise self.error("a field after '.'")
                self.expect("=")
                st = Assign(e, fld, self.expr(), line)
            else:
                st = Eval(e, line)
        self.skip()
        if self.pos != len(self.s):
            raise self.error("the end of the statement")
        return st

    def expr(self) -> Expr:
        left = self.term()
        while True:
            self.skip()
            c = self.peek()
            if c not in ("+", "-"):
                return left
            self.pos += 1
            left = Binary(c, left, self.term())

    def term(self) -> Expr:
        left = self.unary()
        while True:
            self.skip()
            c = self.peek()
            if c not in ("*", "/", "%"):
                return left
            self.pos += 1
            left = Binary(c, left, self.unary())

    def unary(self) -> Expr:
        self.skip()
        if self.peek() == "-":
            self.pos += 1
            return Negate(self.unary())
        return self.primary()

    def primary(self) -> Expr:
        self.skip()
        c = self.peek()
        if c == "(":
            self.pos += 1
            e = self.expr()
            self.expect(")")
            return e
        if c == '"':
            return Literal(self.string())
        if c.isascii() and c.isdigit():
            return self.number()
        name = self.identifier()
        if not name:
            raise self.error("a value")
        self.skip()
        if self.peek() == "(":
            self.pos += 1
            args: list[Expr] = []
            self.skip()
            if self.peek() != ")":
                while True:
                    args.append(self.expr())
                    self.skip()
                    if self.peek() == ",":
                        self.pos += 1
                        continue
                    break
            self.expect(")")
            return Call(name, tuple(args))
        if name in ("true", "false"):
            return Literal(name == "true")
        if name == "nullptr":
            return Literal(None)
        return Name(name)

    def number(self) -> Literal:
        start = self.pos
        while self.pos < len(self.s) and (self.s[self.pos].isdigit() or self.s[self.pos] == "."):
            self.pos += 1
        text = self.s[start : self.pos]
        return Literal(float(text) if "." in text else int(text))

    def string(self) -> str:
        self.pos += 1
        out: list[str] = []
        while self.pos < len(self.s) and self.s[self.pos] != '"':
            c = self.s[self.pos]
            self.pos += 1
            if c != "\\":
                out.append(c)
                continue
            if self.pos >= len(self.s):
                raise self.error("an escape")
            e = self.s[self.pos]
            self.pos += 1
            if e == "x":
                out.append(chr(int(self.s[self.pos : self.pos + 2], 16)))
                self.pos += 2
            elif e in ESCAPES:
                out.append(ESCAPES[e])
            else:
                raise self.error("a known escape")
        if self.pos >= len(self.s):
            raise self.error("the closing quote")
        self.pos += 1
        return "".join(out)


def _header_words(text: str, where: str) -> list[str]:
    words: list[str] = []
    i = 0
    while i < len(text):
        if text[i] in " \t":
            i += 1
        elif text[i] == '"':
            p = _Parser(text[i:], where)
            words.append(p.string())
            i += p.pos
        else:
            j = i
            while j < len(text) and text[j] not in " \t":
                j += 1
            words.append(text[i:j])
            i = j
    return words


def load_scenes(path: Path) -> list[Scene]:
    """The scenes of one file, in order."""
    scenes: list[Scene] = []
    # latin-1: one character per byte, as the C++ reads it
    with path.open(encoding="latin-1", newline="") as fh:
        for n, raw in enumerate(fh, start=1):
            text = raw.removesuffix("\n").removesuffix("\r")
            where = f"{path}:{n}"
            stripped = text.lstrip(" \t")
            if not stripped or stripped.startswith("#"):
                continue
            if len(stripped) == len(text):  # a header starts the line
                words = _header_words(text, where)
                if len(words) < 3 or words[0] != "scene":
                    raise SceneError(f'{where}: wanted scene "name" "line" [fighting] [by_mob] [seeds=N]')
                sc = Scene(words[1], words[2], where=where)
                for flag in words[3:]:
                    if flag == "fighting":
                        sc.fighting = True
                    elif flag == "by_mob":
                        sc.by_mob = True
                    elif flag.startswith("seeds="):
                        sc.seeds = int(flag[6:])
                    else:
                        raise SceneError(f"{where}: unknown flag {flag}")
                scenes.append(sc)
                continue
            if not scenes:
                raise SceneError(f"{where}: a setup line before any scene")
            scenes[-1].setup.append(_Parser(stripped, where).statement(n))
    return scenes
