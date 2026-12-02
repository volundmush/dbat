"""The context sensitive help for OLC, as libs/dbat/src/db/context_help.cpp: booting it, and "help" typed in an
editor's state (an editor's own context comes with OLC, P7)."""

from __future__ import annotations

import sys

from dbat.commands.command import acmd
from dbat.consts import CONTEXT_HELP_FILE, CONTEXT_HELP_STRING, MAX_INPUT_LENGTH, NUM_CONTEXTS
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import fields, text_reader
from dbat.net.output import write_to_output
from dbat.olc.session import olc_session
from dbat.structs import GameWorld, descriptor_data
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log

__all__ = ["NO_HELP", "boot_context_help", "context_help"]

NO_HELP = "No help available (yet)!\r\n"


def boot_context_help(g: GameWorld) -> None:
    """The context help file, text/contexthelp: "#<context>" and its text up to a "~", for each context that has
    one."""
    g.context_help_list = [NO_HELP] * NUM_CONTEXTS  # init to "no help" string
    try:
        reader = text_reader.open(CONTEXT_HELP_FILE)
    except load_error:
        mud_log("No context help found : {}", why_unreadable(CONTEXT_HELP_FILE))
        return
    while (line := reader.line()) is not None:
        if not line.startswith("#"):
            continue
        f = fields(line[1:])
        num = f.number(0)
        if not f.count or num < 0 or num >= NUM_CONTEXTS:
            continue
        try:
            text = reader.tilde_string("Context sensitive help")
        except load_error as e:
            mud_log("SYSERR: {}", e.text())
            sys.exit(1)
        if not text:  # an empty one is no help, as it was (it was a null, which showing it would crash on)
            continue
        g.context_help_list[num] = text


FIND_HELP_CHAR = "*"


def context_help(g: GameWorld, d: descriptor_data, arg: str) -> bool:
    """ "help" typed in an editor's state: the help on the topic after it, or the editor's context's help. False if
    the line isn't asking for help."""
    most = MAX_INPUT_LENGTH - 1  # of the topic, as the line it was read into held
    context: int | None = None
    # skip if context help isn't wanted
    if not arg.startswith(CONTEXT_HELP_STRING):
        return False
    _, topic = take_arg(arg)  # the totally useless 'help' string..
    topic = skip_spaces(topic)
    if not topic and isinstance(d.olc, olc_session):
        context = d.olc.help_context(d)
    if context is not None and context < NUM_CONTEXTS and g.context_help_list[context]:
        help_ = g.context_help_list[context]
        if help_[0] == FIND_HELP_CHAR:
            acmd("do_help")(g, nn(d.character), help_[1 : 1 + most], None, 0)
        else:
            write_to_output(g, d, str_format("\r\n{}\r\n>  ", help_))
        return True
    acmd("do_help")(g, nn(d.character), topic[:most], None, 0)
    return True
