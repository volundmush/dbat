"""Text file editing, as libs/dbat/src/olc/tedit.cpp: so far the news entry written with newsedit (the text file
editor itself is an OLC session: P7)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.command import acmd
from dbat.consts import (
    ADMLVL_IMPL,
    CON_PLAYING,
    LOG_CMP,
    NEWS_FILE,
    STRINGADD_ABORT,
    STRINGADD_SAVE,
    act_to,
    player_flag,
)
from dbat.db.etc.time_file import save_mud_time
from dbat.entities.accessors import char_get_lastpl
from dbat.entities.character_utils import char_get_name, char_plr_flagged, send_to_char
from dbat.entities.characters import desc_is_playing
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc
from dbat.io.writer import append_file
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, descriptor_data
from dbat.util.cint import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import asctime_text

__all__ = ["news_string_cleanup"]


def news_string_cleanup(g: GameWorld, d: descriptor_data, terminator: int) -> None:
    """The news entry written: appended to the news file, with everyone playing told; or aborted."""
    storage = NEWS_FILE
    ch = nn(d.character)
    if terminator == STRINGADD_SAVE:
        if not d.draft:
            mudlog(g, LOG_CMP, ADMLVL_IMPL, True, "SYSERR: Can't write file '{}'.", storage)
        else:
            tmstr = asctime_text(game_now(g))
            draft = d.draft.replace("\r", "")
            entry = str_format("#{:d} {}\n@cUpdated By@D: @C{:<13} @cDate@D: @Y{}@n\n{}\n", g.TOP_OF_NEWS, d.newsbuf,
                               char_get_name(ch), tmstr, draft)  # fmt: skip
            if not append_file(storage, entry):
                mudlog(g, LOG_CMP, ADMLVL_IMPL, True, "SYSERR: Can't write file '{}'.", storage)
                write_to_output(g, d, "The news file couldn't be opened; your entry was not saved.\r\n")
            else:
                d.newsbuf = ""
                g.NEWSUPDATE = game_now(g)
                save_mud_time(g, g.time_info)
                for i in each_desc(g):
                    if not desc_is_playing(i):
                        continue
                    ich = nn(i.character)
                    if char_plr_flagged(ich, player_flag.writing):
                        continue
                    if char_get_lastpl(ich) < g.NEWSUPDATE:
                        send_to_char(g, ich, "\r\n@GA news entry has been made by {}, type 'news {:d}' to see it.@n\r\n",
                                     char_get_name(ch), g.TOP_OF_NEWS)  # fmt: skip
                acmd("do_reboot")(g, ch, "news", 0, 0)
    elif terminator == STRINGADD_ABORT:
        write_to_output(g, d, "Edit aborted.\r\n")
        act(g, "$n stops editing the news.", True, ch, None, None, act_target(act_to.room))
    else:
        mud_log("SYSERR: news_string_cleanup: Unknown terminator status.")

    # Common cleanup code.
    d.draft = ""
    d.connected = CON_PLAYING
