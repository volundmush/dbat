"""A trigger's script, read once into its lines and parsed into a tree of blocks, as libs/dbat/src/dg/lex.cpp and
parse.cpp.

The grammar is strict: each block keyword must close or continue the block it belongs to, every block is closed,
and else, end, done, break and default stand alone on their lines. A script that breaks these rules is kept, so
that trigedit can show and save it, but it has errors and no tree, and never runs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from dbat.dg.expr import compile_expression, compile_template, expression, max_expression_depth, text_template
from dbat.util.args import skip_spaces
from dbat.util.ctype import is_alpha, is_digit, is_space, lower
from dbat.util.stringutils import compare_nocase_n

__all__ = [
    "block",
    "break_node",
    "command_node",
    "diagnostic",
    "if_node",
    "keyword",
    "keyword_name",
    "lex",
    "line",
    "parse",
    "program",
    "readable_wait",
    "switch_node",
    "while_node",
]


class keyword(Enum):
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
    ("if", keyword.if_),
    ("elseif", keyword.elseif_),
    ("else", keyword.else_),
    ("end", keyword.end_),
    ("while", keyword.while_),
    ("done", keyword.done_),
    ("switch", keyword.switch_),
    ("case", keyword.case_),
    ("default", keyword.default_),
    ("break", keyword.break_),
)


def keyword_name(kw: keyword) -> str:
    """The keyword's name, as a script writes it."""
    for name, k in _KEYWORDS:
        if k is kw:
            return name
    return "comment" if kw is keyword.comment else "blank line" if kw is keyword.blank else "command"


@dataclass(slots=True)
class line:
    number: int = 0  # in the script as written, from 1, blank lines counted
    text: str = ""  # as written, without the line break
    indent: int = 0  # where the statement starts, past the leading spaces
    kw: keyword = keyword.command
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
class command_node:
    """A line that runs: a DG command or the owner's own, after substitution."""

    line: int = 0
    command: text_template = field(default_factory=text_template)  # the line without its indentation


@dataclass(slots=True)
class branch:
    line: int = 0
    tests: bool = False  # False for else
    condition: expression = field(default_factory=expression)
    body: block = field(default_factory=lambda: list[node]())


@dataclass(slots=True)
class if_node:
    """if, any elseifs and elses, end. A branch without a condition is an else; the first one ends the choosing, so
    anything after it is never reached, as before."""

    branches: list[branch] = field(default_factory=list[branch])
    end: int = 0  # the "end" line


@dataclass(slots=True)
class while_node:
    line: int = 0
    condition: expression = field(default_factory=expression)
    body: block = field(default_factory=lambda: list[node]())
    done: int = 0  # the "done" line, where the condition is tested again


@dataclass(slots=True)
class label:
    line: int = 0
    is_default: bool = False
    value: str = ""  # a case's, as written: it is never substituted (quirk)
    at: int = 0  # the body's node after the label


@dataclass(slots=True)
class switch_node:
    """The labels are the case and default lines directly in the body, in order; they are not nodes, so a run falls
    through them."""

    line: int = 0
    subject: expression = field(default_factory=expression)
    body: block = field(default_factory=lambda: list[node]())
    labels: list[label] = field(default_factory=list[label])
    done: int = 0


@dataclass(slots=True)
class break_node:
    """Leaves the innermost while or switch."""

    line: int = 0


type node = command_node | if_node | while_node | switch_node | break_node
type block = list[node]


@dataclass(slots=True)
class diagnostic:
    """Why a script does not compile."""

    line: int = 0  # in program.lines
    message: str = ""


@dataclass(slots=True)
class program:
    lines: list[line] = field(default_factory=list[line])  # never empty
    body: block = field(default_factory=lambda: list[node]())  # empty if there are errors
    errors: list[diagnostic] = field(default_factory=list[diagnostic])  # by line

    def runs(self) -> bool:
        return not self.errors

    def script(self) -> str:
        """The script as trigedit shows it: each line followed by "\\r\\n"."""
        return "".join(f"{ln.text}\r\n" for ln in self.lines)


def _classify(ln: line) -> None:
    """Sorts a line into its kind, and finds a keyword's argument."""
    s = ln.text
    ln.indent = 0
    while ln.indent < len(s) and is_space(s[ln.indent]):
        ln.indent += 1
    ln.arg = len(s)
    if ln.indent == len(s):
        ln.kw = keyword.blank
        return
    if s[ln.indent] == "*":
        ln.kw = keyword.comment
        return
    n = len(s)
    while is_space(s[n - 1]):  # there is something else, so this stops
        n -= 1
    end = ln.indent
    while end < n and (is_alpha(s[end]) or s[end] == "_"):
        end += 1
    ln.kw = keyword.command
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


def lex(script: str, if_empty: str) -> program:
    """Reads a script into its lines, split at "\\n" and "\\r", empty ones dropped, as the old loader did; a script
    with no lines at all becomes the one line if_empty. Then parses it."""
    made = program()
    number = 1
    at = 0
    while at < len(script):
        stop = at
        while stop < len(script) and script[stop] not in "\r\n":
            stop += 1
        if stop > at:
            ln = line(number, script[at:stop])
            _classify(ln)
            made.lines.append(ln)
        if stop < len(script) and script[stop] == "\n":
            number += 1
        at = stop + 1
    if not made.lines:
        ln = line(1, if_empty)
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
    def __init__(self, p: program) -> None:
        self.p = p
        self.at = 0  # the line being read
        self.open: list[tuple[keyword, int]] = []  # the open blocks, innermost last

    def run(self) -> None:
        body = self.parse_block(None)
        self.p.errors.sort(key=lambda d: d.line)  # stable, as the C++'s stable_sort
        if not self.p.errors:
            self.p.body = body

    def here(self) -> line:
        return self.p.lines[self.at]

    def error(self, at: int, message: str) -> None:
        self.p.errors.append(diagnostic(at, message))

    def open_note(self) -> str:
        """ " (the open block is the 'while' at line 8)", or "" at the top."""
        if not self.open:
            return ""
        kw, at = self.open[-1]
        return f" (the open block is the '{keyword_name(kw)}' at line {self.p.lines[at].number:d})"

    @staticmethod
    def condition(ln: line) -> expression:
        """The expression after an if, elseif, while or switch: read as written, before any substitution."""
        return compile_expression(ln.tail(), max_expression_depth)

    def innermost_is(self, kw: keyword) -> bool:
        return bool(self.open) and self.open[-1][0] is kw

    def in_loop_or_switch(self) -> bool:
        return any(kw in (keyword.while_, keyword.switch_) for kw, _ in self.open)

    def check_argument(self, ln: line) -> None:
        """A keyword either needs something after it, or must stand alone."""
        if ln.kw in (keyword.if_, keyword.elseif_, keyword.while_, keyword.switch_, keyword.case_):
            if not ln.argument():
                self.error(self.at, f"'{keyword_name(ln.kw)}' with nothing to test")
        elif ln.kw in (keyword.else_, keyword.end_, keyword.done_, keyword.break_, keyword.default_) and ln.argument():
            self.error(self.at, f"text after '{keyword_name(ln.kw)}': {ln.argument()[:40]}")

    def check_wait(self, ln: line) -> None:
        """A wait whose time is written out must be one the wait command can read."""
        s = ln.body()
        if len(s) < 5 or compare_nocase_n(s, "wait ", 5) or "%" in s:
            return
        if not readable_wait(skip_spaces(s[5:])):
            self.error(self.at, "'wait' needs a time it can read, such as 'wait 5 s' or 'wait until 14:30'")

    def parse_block(self, switch_of: switch_node | None) -> block:
        """The nodes up to the line that closes or continues the innermost open block, or to the end of the script.
        switch_of is the switch whose own body this is, which its case and default lines label."""
        body: block = []
        lines = self.p.lines
        while self.at < len(lines):
            ln = self.here()
            self.check_argument(ln)
            kw = ln.kw
            if kw is keyword.comment:
                self.at += 1
            elif kw in (keyword.blank, keyword.command):  # quirk: a blank one runs as an empty command
                self.check_wait(ln)
                body.append(command_node(self.at, compile_template(ln.body())))
                self.at += 1
            elif kw is keyword.if_:
                body.append(self.parse_if())
            elif kw is keyword.while_:
                body.append(self.parse_while())
            elif kw is keyword.switch_:
                body.append(self.parse_switch())
            elif kw in (keyword.elseif_, keyword.else_):
                if self.innermost_is(keyword.if_):
                    return body
                self.error(self.at, f"'{keyword_name(kw)}' with no 'if' open{self.open_note()}")
                self.at += 1
            elif kw is keyword.end_:
                if self.innermost_is(keyword.if_):
                    return body
                self.error(self.at, "'end' closes nothing" + self.open_note())
                self.at += 1
            elif kw is keyword.done_:
                if self.innermost_is(keyword.while_) or self.innermost_is(keyword.switch_):
                    return body
                self.error(self.at, "'done' closes nothing" + self.open_note())
                self.at += 1
            elif kw in (keyword.case_, keyword.default_):
                if switch_of is not None and self.innermost_is(keyword.switch_):
                    switch_of.labels.append(label(self.at, kw is keyword.default_, ln.tail(), len(body)))
                else:
                    self.error(self.at, f"'{keyword_name(kw)}' outside a switch's own lines")
                self.at += 1
            else:  # break
                if self.in_loop_or_switch():
                    body.append(break_node(self.at))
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

    def parse_if(self) -> if_node:
        n = if_node()
        opened = self.at
        self.open.append((keyword.if_, opened))
        tests = True
        while True:
            b = branch(self.at, tests, self.condition(self.here()) if tests else expression())
            self.at += 1
            b.body = self.parse_block(None)
            n.branches.append(b)
            if not self.closed(opened):
                break
            if self.here().kw is keyword.end_:
                n.end = self.at
                self.at += 1
                break
            tests = self.here().kw is keyword.elseif_
        self.open.pop()
        return n

    def parse_while(self) -> while_node:
        n = while_node(self.at, self.condition(self.here()))
        self.open.append((keyword.while_, self.at))
        self.at += 1
        n.body = self.parse_block(None)
        if self.closed(n.line):
            n.done = self.at
            self.at += 1
        self.open.pop()
        return n

    def parse_switch(self) -> switch_node:
        n = switch_node(self.at, self.condition(self.here()))
        self.open.append((keyword.switch_, self.at))
        self.at += 1
        n.body = self.parse_block(n)
        if self.closed(n.line):
            n.done = self.at
            self.at += 1
        self.open.pop()
        return n


def parse(p: program) -> None:
    """Parses p's lines into its body, or its errors."""
    _parser(p).run()
