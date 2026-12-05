"""The context sensitive help for OLC, as libs/dbat/src/db/context_help.cpp: booting it, and "help" typed in an
editor's state (an editor's own context comes with OLC, P7)."""

from __future__ import annotations

from dbat.consts import CONTEXT_HELP_STRING, MAX_INPUT_LENGTH, ContextHelp
from dbat.net.output import write_to_output
from dbat.olc.session import olc_session
from dbat.structs import descriptor_data
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
lazy from dbat.commands.informative.help import CmdHelp

__all__ = ["context_help"]


FIND_HELP_CHAR = "*"


def context_help(d: descriptor_data, arg: str) -> bool:
    """ "help" typed in an editor's state: the help on the topic after it, or the editor's context's help. False if
    the line isn't asking for help."""
    g = d.world
    most = MAX_INPUT_LENGTH - 1  # of the topic, as the line it was read into held
    context: ContextHelp | None = None
    # skip if context help isn't wanted
    if not arg.startswith(CONTEXT_HELP_STRING):
        return False
    _, topic = take_arg(arg)  # the totally useless 'help' string..
    topic = skip_spaces(topic)
    if not topic and isinstance(d.olc, olc_session):
        context = d.olc.help_context(d)
    if context is not None and g.context_help_list[context.id]:
        help_ = g.context_help_list[context.id]
        if help_[0] == FIND_HELP_CHAR:
            CmdHelp.run(nn(d.character), help_[1 : 1 + most])
        else:
            write_to_output(d, str_format("\r\n{}\r\n>  ", help_))
        return True
    CmdHelp.run(nn(d.character), topic[:most])
    return True
