"""Reading scene files: the format is described in libs/dbat/tests/scene_lang.hpp, and this reads it the same way.

A file is lines. Blank lines and lines starting with '#' are ignored. A scene starts with a header at the start of a
line, `scene "name" "line" [fighting] [by_mob] [seeds=N]`, and its setup statements follow on indented lines. A
`for`, `if`, `elif` or `else` takes the more indented lines after it as its block:

    let a = nullptr                       a local
    for c in others_of(att)               a loop over a list or one of the game's ranges
        if char_is_npc(c) || !char_get_desc(c)
            continue
        if !a
            a = c                         a local set again
    room_get_dir_option(ARENA, NORTH).exit_info = exit_flag::isdoor | exit_flag::closed
    world.time_info.day = 3               a field of the world, by its path
    carry(att, {.name = "case", .values = {{0, 100}}})    a record, and lists

Expressions have C's operators: || && | (flags joined) == != < <= > >= + - * / % ! and unary -.

Names aren't resolved here: that needs the registry of functions and constants, which comes with the ported game.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

type Expr = Literal | Name | Call | Binary | Unary | ListOf | Record


@dataclass(frozen=True, slots=True)
class Literal:
    value: int | float | str | bool | None


@dataclass(frozen=True, slots=True)
class Name:
    """A local, a role (att, victim, helper, android, chest, world) or a constant (POS_SLEEPING, aff_flag::zanzoken)."""

    name: str


@dataclass(frozen=True, slots=True)
class Call:
    function: str
    args: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Binary:
    op: str  # || && | == != < <= > >= + - * / %, with C's integer semantics
    left: Expr
    right: Expr


@dataclass(frozen=True, slots=True)
class Unary:
    op: str  # - or !
    operand: Expr


@dataclass(frozen=True, slots=True)
class ListOf:
    items: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Record:
    fields: tuple[tuple[str, Expr], ...]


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
class SetLocal:
    name: str
    expr: Expr
    line: int


@dataclass(frozen=True, slots=True)
class Assign:
    target: Expr
    field: str  # a field, or a path of them: "time_info.day"
    expr: Expr
    line: int


@dataclass(frozen=True, slots=True)
class For:
    name: str
    iterable: Expr
    body: tuple[Statement, ...]
    line: int


@dataclass(frozen=True, slots=True)
class If:
    branches: tuple[tuple[Expr, tuple[Statement, ...]], ...]  # the if, then each elif
    orelse: tuple[Statement, ...] | None
    line: int


@dataclass(frozen=True, slots=True)
class Break:
    line: int


@dataclass(frozen=True, slots=True)
class Continue:
    line: int


type Statement = Eval | Let | SetLocal | Assign | For | If | Break | Continue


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


@dataclass(slots=True)
class _Head:
    """One line's statement, before its block is read: what the C++ reader's parse_statement() makes."""

    kind: str  # eval let set assign for if elif else break continue
    name: str = ""
    expr: Expr | None = None
    target: Expr | None = None
    path: str = ""


class _Parser:
    def __init__(self, text: str, where: str, locals_: set[str]) -> None:
        self.s = text
        self.pos = 0
        self.where = where
        self.locals = locals_

    def error(self, wanted: str) -> SceneError:
        return SceneError(f"{self.where}: wanted {wanted} at {self.s[self.pos :]!r}")

    def peek(self) -> str:
        return self.s[self.pos] if self.pos < len(self.s) else ""

    def ahead(self, w: str) -> bool:
        return self.s.startswith(w, self.pos)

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
        if start < len(self.s) and self.s[start].isdigit():
            return ""
        while self.pos < len(self.s):
            if _is_name_char(self.s[self.pos]):
                self.pos += 1
            elif self.s.startswith("::", self.pos):
                self.pos += 2
            else:
                break
        return self.s[start : self.pos]

    def head(self) -> _Head:
        self.skip()
        h: _Head
        if self.word_ahead("let"):
            self.pos += 3
            name = self.identifier()
            if not name:
                raise self.error("a name after let")
            self.expect("=")
            h = _Head("let", name=name, expr=self.expr())
            self.locals.add(name)
        elif self.word_ahead("for"):
            self.pos += 3
            name = self.identifier()
            self.skip()
            if not name or not self.word_ahead("in"):
                raise self.error("for NAME in LIST")
            self.pos += 2
            self.locals.add(name)
            h = _Head("for", name=name, expr=self.expr())
        elif self.word_ahead("if") or self.word_ahead("elif"):
            kind = "if" if self.word_ahead("if") else "elif"
            self.pos += len(kind)
            h = _Head(kind, expr=self.expr())
        elif self.word_ahead("else"):
            self.pos += 4
            h = _Head("else")
        elif self.word_ahead("break"):
            self.pos += 5
            h = _Head("break")
        elif self.word_ahead("continue"):
            self.pos += 8
            h = _Head("continue")
        else:
            start = self.pos
            name = self.identifier()
            self.skip()
            if name and name in self.locals and self.peek() == "=" and not self.ahead("=="):
                self.pos += 1
                h = _Head("set", name=name, expr=self.expr())
            else:
                self.pos = start
                e = self.expr()
                self.skip()
                if self.peek() == ".":
                    parts: list[str] = []
                    while self.peek() == ".":
                        self.pos += 1
                        part = self.identifier()
                        if not part:
                            raise self.error("a field name after '.'")
                        parts.append(part)
                        self.skip()
                    self.expect("=")
                    h = _Head("assign", target=e, path=".".join(parts), expr=self.expr())
                else:
                    h = _Head("eval", expr=e)
        self.skip()
        if self.pos != len(self.s):
            raise self.error("the end of the statement")
        return h

    # lowest first: || && | comparisons + - * / % unary
    def expr(self) -> Expr:
        left = self.and_()
        while True:
            self.skip()
            if not self.ahead("||"):
                return left
            self.pos += 2
            left = Binary("||", left, self.and_())

    def and_(self) -> Expr:
        left = self.bitor()
        while True:
            self.skip()
            if not self.ahead("&&"):
                return left
            self.pos += 2
            left = Binary("&&", left, self.bitor())

    def bitor(self) -> Expr:
        left = self.comparison()
        while True:
            self.skip()
            if self.peek() != "|" or self.ahead("||"):
                return left
            self.pos += 1
            left = Binary("|", left, self.comparison())

    def comparison(self) -> Expr:
        left = self.sum()
        self.skip()
        for op in ("==", "!=", "<=", ">=", "<", ">"):
            if self.ahead(op):
                self.pos += len(op)
                return Binary(op, left, self.sum())
        return left

    def sum(self) -> Expr:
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
        c = self.peek()
        if c == "-" or (c == "!" and not self.ahead("!=")):
            self.pos += 1
            return Unary(c, self.unary())
        return self.primary()

    def items(self, close: str) -> tuple[Expr, ...]:
        out: list[Expr] = []
        self.skip()
        if self.peek() != close:
            while True:
                out.append(self.expr())
                self.skip()
                if self.peek() == ",":
                    self.pos += 1
                    continue
                break
        self.expect(close)
        return tuple(out)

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
        if c == "{":
            self.pos += 1
            self.skip()
            if self.peek() == ".":
                fields: list[tuple[str, Expr]] = []
                while True:
                    self.expect(".")
                    name = self.identifier()
                    if not name:
                        raise self.error("a field name")
                    self.expect("=")
                    fields.append((name, self.expr()))
                    self.skip()
                    if self.peek() == ",":
                        self.pos += 1
                        continue
                    break
                self.expect("}")
                return Record(tuple(fields))
            return ListOf(self.items("}"))
        if c.isascii() and c.isdigit():
            return self.number()
        name = self.identifier()
        if not name:
            raise self.error("a value")
        self.skip()
        if self.peek() == "(":
            self.pos += 1
            return Call(name, self.items(")"))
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


@dataclass(frozen=True, slots=True)
class _Line:
    indent: int
    text: str
    line: int
    where: str


def _block(lines: list[_Line], i: int, indent: int, locals_: set[str]) -> tuple[list[Statement], int]:
    """The statements from lines[i] at this indent, and where they end."""
    out: list[Statement] = []
    while i < len(lines) and lines[i].indent >= indent:
        ln = lines[i]
        if ln.indent > indent:
            raise SceneError(f"{ln.where}: indented more than the line before allows")
        h = _Parser(ln.text, ln.where, locals_).head()
        i += 1

        def nested(i: int = i, ln: _Line = ln) -> tuple[list[Statement], int]:
            if i >= len(lines) or lines[i].indent <= indent:
                raise SceneError(f"{ln.where}: a block was wanted after this line")
            return _block(lines, i, lines[i].indent, locals_)

        match h.kind:
            case "elif" | "else":
                last = out[-1] if out else None
                if not isinstance(last, If) or last.orelse is not None:
                    raise SceneError(f"{ln.where}: {h.kind} without an if before it")
                body, i = nested()
                if h.kind == "elif":
                    assert h.expr is not None
                    out[-1] = If((*last.branches, (h.expr, tuple(body))), None, last.line)
                else:
                    out[-1] = If(last.branches, tuple(body), last.line)
            case "if":
                assert h.expr is not None
                body, i = nested()
                out.append(If(((h.expr, tuple(body)),), None, ln.line))
            case "for":
                assert h.expr is not None
                body, i = nested()
                out.append(For(h.name, h.expr, tuple(body), ln.line))
            case "let":
                assert h.expr is not None
                out.append(Let(h.name, h.expr, ln.line))
            case "set":
                assert h.expr is not None
                out.append(SetLocal(h.name, h.expr, ln.line))
            case "assign":
                assert h.expr is not None and h.target is not None
                out.append(Assign(h.target, h.path, h.expr, ln.line))
            case "break":
                out.append(Break(ln.line))
            case "continue":
                out.append(Continue(ln.line))
            case _:
                assert h.expr is not None
                out.append(Eval(h.expr, ln.line))
    return out, i


type Word = str | int | float | bool | Name


@dataclass(slots=True)
class Entry:
    """An entry of a data file: its kind, then its words ("strings", numbers, and bare names: a bare name is a
    constant if one is called that, else a flag, which the registry decides), its options (name=value), and its setup,
    if it has indented lines."""

    kind: str
    words: list[Word] = field(default_factory=list[Word])
    options: dict[str, Word] = field(default_factory=dict[str, Word])
    setup: list[Statement] = field(default_factory=list[Statement])
    where: str = ""

    def names(self) -> set[str]:
        """The bare names among its words: its flags, and any constants."""
        return {w.name for w in self.words if isinstance(w, Name)}


def _word(text: str, quoted: bool) -> Word:
    if quoted:
        return text
    if text in ("true", "false"):
        return text == "true"
    body = text[1:] if text.startswith("-") else text
    if body[:1].isdigit():
        return float(text) if "." in text else int(text)
    return Name(text)


def _header(text: str, where: str) -> tuple[str, list[Word], dict[str, Word]]:
    words: list[Word] = []
    options: dict[str, Word] = {}
    raw: list[tuple[str, bool]] = []
    i = 0
    while i < len(text):
        if text[i] in " \t":
            i += 1
        elif text[i] == '"':
            p = _Parser(text[i:], where, set())
            raw.append((p.string(), True))
            i += p.pos
        else:
            j = i
            while j < len(text) and text[j] not in " \t":
                j += 1
            raw.append((text[i:j], False))
            i = j
    kind = raw[0][0]
    for t, quoted in raw[1:]:
        if not quoted and "=" in t and not t.startswith("="):
            name, value = t.split("=", 1)
            is_string = len(value) >= 2 and value[0] == value[-1] == '"'
            options[name] = _word(value[1:-1] if is_string else value, is_string)
        else:
            words.append(_word(t, quoted))
    return kind, words, options


def load_entries(path: Path, inputs: tuple[str, ...] = ()) -> list[Entry]:
    """The entries of one file, in order. inputs are names the setups may use, given when each is run."""
    entries: list[Entry] = []
    lines: list[_Line] = []

    def finish() -> None:
        if lines:
            entries[-1].setup, _ = _block(lines, 0, lines[0].indent, set(inputs))
            lines.clear()

    # latin-1: one character per byte, as the C++ reads it
    with path.open(encoding="latin-1", newline="") as fh:
        for n, raw in enumerate(fh, start=1):
            text = raw.removesuffix("\n").removesuffix("\r")
            where = f"{path}:{n}"
            stripped = text.lstrip(" \t")
            if not stripped or stripped.startswith("#"):
                continue
            if len(stripped) == len(text):  # a header starts the line
                finish()
                kind, words, options = _header(text, where)
                entries.append(Entry(kind, words, options, where=where))
                continue
            if not entries:
                raise SceneError(f"{where}: a setup line before any entry")
            lines.append(_Line(len(text) - len(stripped), stripped, n, where))
    finish()
    return entries


def load_scenes(path: Path) -> list[Scene]:
    """The scenes of one file, in order."""
    scenes: list[Scene] = []
    for e in load_entries(path):
        strings = [w for w in e.words if isinstance(w, str)]
        flags = e.names()
        if e.kind != "scene" or len(strings) != 2 or len(e.words) != 2 + len(flags):
            raise SceneError(f'{e.where}: wanted scene "name" "line" [fighting] [by_mob] [seeds=N]')
        if flags - {"fighting", "by_mob"}:
            raise SceneError(f"{e.where}: unknown flag {sorted(flags - {'fighting', 'by_mob'})[0]}")
        seeds = e.options.get("seeds", 0)
        if not isinstance(seeds, int) or set(e.options) - {"seeds"}:
            raise SceneError(f"{e.where}: unknown option")
        scenes.append(Scene(strings[0], strings[1], "fighting" in flags, "by_mob" in flags, seeds, e.setup, e.where))
    return scenes
