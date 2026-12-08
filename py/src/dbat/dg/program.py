"""A trigger's script, read once into its lines and parsed into a tree of blocks, as libs/dbat/src/dg/lex.cpp and
parse.cpp.

The grammar is strict: each block keyword must close or continue the block it belongs to, every block is closed,
and else, end, done, break and default stand alone on their lines. A script that breaks these rules is kept, so
that trigedit can show and save it, but it has errors and no tree, and never runs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from dbat.dg.expressions import Expression, Template, compile_expression, compile_template, max_expression_depth
from dbat.util.args import skip_spaces
from dbat.util.ctype import is_alpha, is_digit, is_space, lower
from dbat.util.stringutils import compare_nocase_n

__all__ = [
    "BreakNode",
    "CommandNode",
    "Diagnostic",
    "IfNode",
    "Keyword",
    "Line",
    "Program",
    "SwitchNode",
    "WhileNode",
    "block",
    "keyword_name",
    "lex",
    "parse",
    "readable_wait",
]


class Keyword(Enum):
    """What a line is, read by the strict grammar: a keyword is the line's whole first word, in any case, ending at
    a space or "("."""

    command = 0  # anything else: a DG command, or the owner's own
    comment = 1  # starts with "*"
    blank = 2  # only spaces
    if_ = 3
    elseif_ = 4
    else_ = 5
    end_ = 6
    while_ = 7
    done_ = 8
    switch_ = 9
    case_ = 10
    default_ = 11
    break_ = 12


_KEYWORDS = (
    ("if", Keyword.if_),
    ("elseif", Keyword.elseif_),
    ("else", Keyword.else_),
    ("end", Keyword.end_),
    ("while", Keyword.while_),
    ("done", Keyword.done_),
    ("switch", Keyword.switch_),
    ("case", Keyword.case_),
    ("default", Keyword.default_),
    ("break", Keyword.break_),
)


def keyword_name(kw: Keyword) -> str:
    """The keyword's name, as a script writes it."""
    for name, k in _KEYWORDS:
        if k is kw:
            return name
    return "comment" if kw is Keyword.comment else "blank line" if kw is Keyword.blank else "command"


@dataclass(slots=True)
class Line:
    number: int = 0  # in the script as written, from 1, blank lines counted
    text: str = ""  # as written, without the line break
    indent: int = 0  # where the statement starts, past the leading spaces
    kw: Keyword = Keyword.command
    arg: int = 0  # where the keyword's argument starts, past the spaces after it; len(text) if none

    def body(self) -> str:
        """The line without its indentation."""
        return self.text[self.indent :]

    def argument(self) -> str:
        """For a keyword, what follows it, without the spaces either side."""
        s = self.text[self.arg :]
        end = len(s)
        while end > 0 and is_space(s[end - 1]):
            end -= 1
        return s[:end]

    def tail(self) -> str:
        """For a keyword, what follows it, to the end of the line, as the expression code reads it."""
        return self.text[self.arg :]


# The tree. Each node names its line by its index in program.lines.


@dataclass(slots=True)
class CommandNode:
    """A line that runs: a DG command or the owner's own, after substitution."""

    line: int = 0
    command: Template = field(default_factory=Template)  # the line without its indentation


@dataclass(slots=True)
class Branch:
    line: int = 0
    tests: bool = False  # False for else
    condition: Expression = field(default_factory=Expression)
    body: block = field(default_factory=lambda: list[node]())


@dataclass(slots=True)
class IfNode:
    """if, any elseifs and elses, end. A branch without a condition is an else; the first one ends the choosing, so
    anything after it is never reached, as before."""

    branches: list[Branch] = field(default_factory=list[Branch])
    end: int = 0  # the "end" line


@dataclass(slots=True)
class WhileNode:
    line: int = 0
    condition: Expression = field(default_factory=Expression)
    body: block = field(default_factory=lambda: list[node]())
    done: int = 0  # the "done" line, where the condition is tested again


@dataclass(slots=True)
class Label:
    line: int = 0
    is_default: bool = False
    value: str = ""  # a case's, as written: it is never substituted (quirk)
    at: int = 0  # the body's node after the label


@dataclass(slots=True)
class SwitchNode:
    """The labels are the case and default lines directly in the body, in order; they are not nodes, so a run falls
    through them."""

    line: int = 0
    subject: Expression = field(default_factory=Expression)
    body: block = field(default_factory=lambda: list[node]())
    labels: list[Label] = field(default_factory=list[Label])
    done: int = 0


@dataclass(slots=True)
class BreakNode:
    """Leaves the innermost while or switch."""

    line: int = 0


type node = CommandNode | IfNode | WhileNode | SwitchNode | BreakNode
type block = list[node]


@dataclass(slots=True)
class Diagnostic:
    """Why a script does not compile."""

    line: int = 0  # in program.lines
    message: str = ""


@dataclass(slots=True)
class Program:
    lines: list[Line] = field(default_factory=list[Line])  # never empty
    body: block = field(default_factory=lambda: list[node]())  # empty if there are errors
    errors: list[Diagnostic] = field(default_factory=list[Diagnostic])  # by line

    def runs(self) -> bool:
        return not self.errors

    def script(self) -> str:
        """The script as trigedit shows it: each line followed by "\\r\\n"."""
        return "".join(f"{ln.text}\r\n" for ln in self.lines)


def _classify(ln: Line) -> None:
    """Sorts a line into its kind, and finds a keyword's argument."""
    s = ln.text
    ln.indent = 0
    while ln.indent < len(s) and is_space(s[ln.indent]):
        ln.indent += 1
    ln.arg = len(s)
    if ln.indent == len(s):
        ln.kw = Keyword.blank
        return
    if s[ln.indent] == "*":
        ln.kw = Keyword.comment
        return
    n = len(s)
    while is_space(s[n - 1]):  # there is something else, so this stops
        n -= 1
    end = ln.indent
    while end < n and (is_alpha(s[end]) or s[end] == "_"):
        end += 1
    ln.kw = Keyword.command
    if end < n and s[end] not in " \t(":
        return  # more of the same word, as in "ending" or "if%x%"
    word = lower(s[ln.indent : end])
    for name, kw in _KEYWORDS:
        if word == name:
            ln.kw = kw
            while end < n and is_space(s[end]):
                end += 1
            ln.arg = end if end < n else len(ln.text)
            return


def lex(script: str, if_empty: str) -> Program:
    """Reads a script into its lines, split at "\\n" and "\\r", empty ones dropped, as the old loader did; a script
    with no lines at all becomes the one line if_empty. Then parses it."""
    made = Program()
    number = 1
    at = 0
    while at < len(script):
        stop = at
        while stop < len(script) and script[stop] not in "\r\n":
            stop += 1
        if stop > at:
            ln = Line(number, script[at:stop])
            _classify(ln)
            made.lines.append(ln)
        if stop < len(script) and script[stop] == "\n":
            number += 1
        at = stop + 1
    if not made.lines:
        ln = Line(1, if_empty)
        _classify(ln)
        made.lines.append(ln)
    parse(made)
    return made


def _starts_with_number(s: str) -> bool:
    """Whether s starts with a number, as sscanf()'s %ld reads one: whitespace, a sign, then a digit."""
    s = skip_spaces(s)
    if s[:1] in ("+", "-"):
        s = s[1:]
    return bool(s) and is_digit(s[0])


def readable_wait(arg: str) -> bool:
    """Whether the wait command can read arg, the text after "wait"."""
    if not arg:
        return False
    if not compare_nocase_n(arg, "until ", 6):
        return arg.startswith("until") and _starts_with_number(arg[5:])  # quirk: "until" only in lower case
    return _starts_with_number(arg)


class _parser:
    def __init__(self, p: Program) -> None:
        self.p = p
        self.at = 0  # the line being read
        self.open: list[tuple[Keyword, int]] = []  # the open blocks, innermost last

    def run(self) -> None:
        body = self.parse_block(None)
        self.p.errors.sort(key=lambda d: d.line)  # stable, as the C++'s stable_sort
        if not self.p.errors:
            self.p.body = body

    def here(self) -> Line:
        return self.p.lines[self.at]

    def error(self, at: int, message: str) -> None:
        self.p.errors.append(Diagnostic(at, message))

    def open_note(self) -> str:
        """ " (the open block is the 'while' at line 8)", or "" at the top."""
        if not self.open:
            return ""
        kw, at = self.open[-1]
        return f" (the open block is the '{keyword_name(kw)}' at line {self.p.lines[at].number:d})"

    @staticmethod
    def condition(ln: Line) -> Expression:
        """The expression after an if, elseif, while or switch: read as written, before any substitution."""
        return compile_expression(ln.tail(), max_expression_depth)

    def innermost_is(self, kw: Keyword) -> bool:
        return bool(self.open) and self.open[-1][0] is kw

    def in_loop_or_switch(self) -> bool:
        return any(kw in (Keyword.while_, Keyword.switch_) for kw, _ in self.open)

    def check_argument(self, ln: Line) -> None:
        """A keyword either needs something after it, or must stand alone."""
        if ln.kw in (Keyword.if_, Keyword.elseif_, Keyword.while_, Keyword.switch_, Keyword.case_):
            if not ln.argument():
                self.error(self.at, f"'{keyword_name(ln.kw)}' with nothing to test")
        elif ln.kw in (Keyword.else_, Keyword.end_, Keyword.done_, Keyword.break_, Keyword.default_) and ln.argument():
            self.error(self.at, f"text after '{keyword_name(ln.kw)}': {ln.argument()[:40]}")

    def check_wait(self, ln: Line) -> None:
        """A wait whose time is written out must be one the wait command can read."""
        s = ln.body()
        if len(s) < 5 or compare_nocase_n(s, "wait ", 5) or "%" in s:
            return
        if not readable_wait(skip_spaces(s[5:])):
            self.error(self.at, "'wait' needs a time it can read, such as 'wait 5 s' or 'wait until 14:30'")

    def parse_block(self, switch_of: SwitchNode | None) -> block:
        """The nodes up to the line that closes or continues the innermost open block, or to the end of the script.
        switch_of is the switch whose own body this is, which its case and default lines label."""
        body: block = []
        lines = self.p.lines
        while self.at < len(lines):
            ln = self.here()
            self.check_argument(ln)
            kw = ln.kw
            match kw:
                case Keyword.comment:
                    self.at += 1
                case Keyword.blank | Keyword.command:  # quirk: a blank one runs as an empty command
                    self.check_wait(ln)
                    body.append(CommandNode(self.at, compile_template(ln.body())))
                    self.at += 1
                case Keyword.if_:
                    body.append(self.parse_if())
                case Keyword.while_:
                    body.append(self.parse_while())
                case Keyword.switch_:
                    body.append(self.parse_switch())
                case Keyword.elseif_ | Keyword.else_:
                    if self.innermost_is(Keyword.if_):
                        return body
                    self.error(self.at, f"'{keyword_name(kw)}' with no 'if' open{self.open_note()}")
                    self.at += 1
                case Keyword.end_:
                    if self.innermost_is(Keyword.if_):
                        return body
                    self.error(self.at, "'end' closes nothing" + self.open_note())
                    self.at += 1
                case Keyword.done_:
                    if self.innermost_is(Keyword.while_) or self.innermost_is(Keyword.switch_):
                        return body
                    self.error(self.at, "'done' closes nothing" + self.open_note())
                    self.at += 1
                case Keyword.case_ | Keyword.default_:
                    if switch_of is not None and self.innermost_is(Keyword.switch_):
                        switch_of.labels.append(Label(self.at, kw is Keyword.default_, ln.tail(), len(body)))
                    else:
                        self.error(self.at, f"'{keyword_name(kw)}' outside a switch's own lines")
                    self.at += 1
                case _:  # break
                    if self.in_loop_or_switch():
                        body.append(BreakNode(self.at))
                    else:
                        self.error(self.at, "'break' outside a while or switch")
                    self.at += 1
        return body

    def closed(self, opened: int) -> bool:
        """Whether the block opened at line `opened` reached its closer; False if the script ends first."""
        if self.at < len(self.p.lines):
            return True
        self.error(opened, f"'{keyword_name(self.p.lines[opened].kw)}' never closed")
        return False

    def parse_if(self) -> IfNode:
        n = IfNode()
        opened = self.at
        self.open.append((Keyword.if_, opened))
        tests = True
        while True:
            b = Branch(self.at, tests, self.condition(self.here()) if tests else Expression())
            self.at += 1
            b.body = self.parse_block(None)
            n.branches.append(b)
            if not self.closed(opened):
                break
            if self.here().kw is Keyword.end_:
                n.end = self.at
                self.at += 1
                break
            tests = self.here().kw is Keyword.elseif_
        self.open.pop()
        return n

    def parse_while(self) -> WhileNode:
        n = WhileNode(self.at, self.condition(self.here()))
        self.open.append((Keyword.while_, self.at))
        self.at += 1
        n.body = self.parse_block(None)
        if self.closed(n.line):
            n.done = self.at
            self.at += 1
        self.open.pop()
        return n

    def parse_switch(self) -> SwitchNode:
        n = SwitchNode(self.at, self.condition(self.here()))
        self.open.append((Keyword.switch_, self.at))
        self.at += 1
        n.body = self.parse_block(n)
        if self.closed(n.line):
            n.done = self.at
            self.at += 1
        self.open.pop()
        return n


def parse(p: Program) -> None:
    """Parses p's lines into its body, or its errors."""
    _parser(p).run()
