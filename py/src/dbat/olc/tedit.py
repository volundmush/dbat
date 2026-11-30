"""Text file editing, as libs/dbat/src/olc/tedit.cpp: tedit's text file editor, and the news entry written with
newsedit."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import time

from dbat.commands.command import acmd
from dbat.consts import (
    ADMLVL_GOD,
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    BACKGROUND_FILE,
    CON_PLAYING,
    CON_TEDIT,
    CREDITS_FILE,
    HANDBOOK_FILE,
    HELP_PAGE_FILE,
    IHELP_PAGE_FILE,
    IMOTD_FILE,
    INFO_FILE,
    LOG_BRF,
    LOG_CMP,
    MOTD_FILE,
    NEWS_FILE,
    POLICIES_FILE,
    STRINGADD_ABORT,
    STRINGADD_SAVE,
    PlayerFlag,
    act_to,
)
from dbat.db.etc.time_file import save_mud_time
from dbat.entities import Character
from dbat.entities.accessors import char_get_desc, char_get_lastpl
from dbat.entities.character_utils import char_get_name, send_to_char
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc
from dbat.io.writer import append_file, text_writer
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.session import leave_olc, olc_session, open_session
from dbat.structs import GameWorld, descriptor_data
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import asctime_text, until_nul
lazy from dbat.olc.modify import string_write, text_slot

__all__ = ["TEDIT_FILES", "news_string_cleanup", "start_text_file_editor", "text_file_editor"]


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
                    if has_flag(ich, PlayerFlag.WRITING):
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


class text_file_editor(olc_session):
    """Editing one of the text files: the text editor does it all, and this writes the file out when it's saved"""

    def __init__(self, path: str) -> None:
        self.file = path  # where the text is written

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        pass  # the text editor has every line

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} stops editing text files.", char_get_name(nn(d.character)))

    def save(self, g: GameWorld, d: descriptor_data, slot: text_slot) -> bool:
        """Writes the text to the file (the news with a heading); False, and the builder told, if it couldn't"""
        ch = nn(d.character)
        news = self.file == "text/news"
        fl = text_writer(self.file)
        text = slot.get()
        if text:
            text = text.replace("\r", "")  # strip_cr(), in the game's copy too
            slot.set(text)
            if news:
                stamp = time.asctime(time.localtime(game_now(g)))
                fl.print("\n-----------------------------------------------\n@Y{} @cUpdated By@D: @C{}@n\r\n-----------------------------------------------\n{}\n",
                         stamp, char_get_name(ch), text)  # fmt: skip
            else:
                fl.write(until_nul(text))
        if not fl.commit():
            write_to_output(g, d, "Could not write the file; nothing was changed.\r\n")
            return False
        mudlog(g, LOG_CMP, ADMLVL_GOD, True, "OLC: {} saves '{}'.", char_get_name(ch), self.file)
        write_to_output(g, d, "Saved.\r\n")
        if news:
            g.NEWSUPDATE = game_now(g)
            save_mud_time(g, g.time_info)
            for i in each_desc(g):
                ich = i.character
                if (
                    desc_is_playing(i)
                    and ich is not None
                    and not has_flag(ich, PlayerFlag.WRITING)
                    and char_get_lastpl(ich) < g.NEWSUPDATE
                ):
                    send_to_char(g, ich, "\r\n@GThe NEWS file has been updated, type 'news' to see it.@n\r\n")
            acmd("do_reboot")(g, ch, "all", 0, 0)
        return True

    def text_done(self, g: GameWorld, d: descriptor_data, action: int) -> None:
        slot = d.str
        if not self.file or not isinstance(slot, text_slot):
            action = STRINGADD_ABORT
        if action == STRINGADD_SAVE:
            self.save(g, d, nn(slot))  # type: ignore[arg-type]
        elif action == STRINGADD_ABORT:
            write_to_output(g, d, "Edit aborted.\r\n")
            act(g, "$n stops editing some scrolls.", True, d.character, None, None, act_target(act_to.room))
        else:
            mud_log("SYSERR: tedit_string_cleanup: Unknown terminator status.")
        leave_olc(g, d)
        d.connected = CON_PLAYING


# What tedit edits: (the game's text, how long it may be, its file), by do_tedit()'s fields
TEDIT_FILES = {
    "credits": ("credits", 24000, CREDITS_FILE), "donottouch": ("news", 24000, NEWS_FILE), "motd": ("motd", 24000, MOTD_FILE),
    "imotd": ("imotd", 24000, IMOTD_FILE), "help": ("help", 24000, HELP_PAGE_FILE), "info": ("info", 24000, INFO_FILE),
    "background": ("background", 24000, BACKGROUND_FILE), "handbook": ("handbook", 24000, HANDBOOK_FILE),
    "update": ("policies", 24000, POLICIES_FILE), "ihelp": ("ihelp", 24000, IHELP_PAGE_FILE),
}  # fmt: skip


def start_text_file_editor(g: GameWorld, ch: Character, which: str) -> None:
    """The end of do_tedit(): the text file named by which, opened in the text editor."""
    d = nn(char_get_desc(ch))
    attr, size, filename = TEDIT_FILES[which]
    send_editor_help(g, d)
    send_to_char(g, ch, "Edit file below:\r\n\r\n")
    open_session(g, d, text_file_editor(filename), "do_tedit")
    buffer = getattr(g, attr)
    if buffer:
        send_to_char(g, ch, "{}", until_nul(buffer))
    string_write(d, text_slot(g, attr), size, 0)
    act(g, "$n begins editing a text file.", True, ch, None, None, act_target(act_to.room))
    set_flag(ch, PlayerFlag.WRITING, True)
    d.connected = CON_TEDIT
