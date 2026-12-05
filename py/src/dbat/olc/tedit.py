"""Text file editing, as libs/dbat/src/olc/tedit.cpp: tedit's text file editor, and the news entry written with
newsedit."""

from __future__ import annotations

import time

from dbat.consts import (
    BACKGROUND_FILE,
    CREDITS_FILE,
    HANDBOOK_FILE,
    HELP_PAGE_FILE,
    IHELP_PAGE_FILE,
    IMOTD_FILE,
    INFO_FILE,
    MOTD_FILE,
    NEWS_FILE,
    POLICIES_FILE,
    AdminLevel,
    ConnectionState,
    LogLevel,
    PlayerFlag,
    StringAdd,
    act_to,
)
from dbat.entities import Character
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.olc.editor import Editor
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.session import open_session
from dbat.storage.etc import save_time
from dbat.storage.files import TextFile
from dbat.storage.files import append as append_file
from dbat.structs import descriptor_data
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import asctime_text, until_nul
lazy from dbat.commands.wizard.server import CmdReload
lazy from dbat.olc.text_editor import TextEditor, TextSlot

__all__ = ["TEDIT_FILES", "TextFileEditor", "news_string_cleanup", "start_text_file_editor"]


def news_string_cleanup(d: descriptor_data, terminator: StringAdd) -> None:
    """The news entry written: appended to the news file, with everyone playing told; or aborted."""
    g = d.world
    storage = NEWS_FILE
    ch = nn(d.character)
    if terminator == StringAdd.SAVE:
        if not d.draft:
            mudlog(g, LogLevel.COMPLETE, AdminLevel.IMPLEMENTOR, True, "SYSERR: Can't write file '{}'.", storage)
        else:
            tmstr = asctime_text(g.now())
            draft = d.draft.replace("\r", "")
            entry = str_format("#{:d} {}\n@cUpdated By@D: @C{:<13} @cDate@D: @Y{}@n\n{}\n", g.TOP_OF_NEWS, d.newsbuf,
                               ch.display_name(), tmstr, draft)  # fmt: skip
            if not append_file(storage, entry):
                mudlog(g, LogLevel.COMPLETE, AdminLevel.IMPLEMENTOR, True, "SYSERR: Can't write file '{}'.", storage)
                ch.send("The news file couldn't be opened; your entry was not saved.\r\n")
            else:
                d.newsbuf = ""
                g.NEWSUPDATE = g.now()
                save_time(g, g.time_info)
                for i in g.each_connection():
                    if not desc_is_playing(i):
                        continue
                    ich = nn(i.character)
                    if has_flag(ich, PlayerFlag.WRITING):
                        continue
                    if ich.lastpl < g.NEWSUPDATE:
                        ich.send("\r\n@GA news entry has been made by {}, type 'news {:d}' to see it.@n\r\n",
                                 ch.display_name(), g.TOP_OF_NEWS)  # fmt: skip
                CmdReload.run(ch, "news")
    else:
        ch.send("Edit aborted.\r\n")
        act("$n stops editing the news.", True, ch, None, None, act_target(act_to.room))

    # Common cleanup code.
    d.draft = ""
    d.connected = ConnectionState.PLAYING


class TextFileEditor(Editor):
    """Editing one of the text files: the text editor does it all, and this writes the file out when it's saved"""

    def __init__(self, d: descriptor_data, path: str) -> None:
        super().__init__(d)
        self.file = path  # where the text is written

    def log_leave(self) -> None:
        mudlog(self.world, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, "OLC: {} stops editing text files.",
               self.ch.display_name())  # fmt: skip

    def save(self, slot: TextSlot) -> bool:
        """Writes the text to the file (the news with a heading); False, and the builder told, if it couldn't"""
        g = self.world
        ch = self.ch
        news = self.file == "text/news"
        fl = TextFile(self.file)
        text = slot.get()
        if text:
            text = text.replace("\r", "")  # strip_cr(), in the game's copy too
            slot.set(text)
            if news:
                stamp = time.asctime(time.localtime(g.now()))
                rule = "-----------------------------------------------\n"
                fl.print("\n{}@Y{} @cUpdated By@D: @C{}@n\r\n{}{}\n", rule, stamp, ch.display_name(), rule, text)
            else:
                fl.write(until_nul(text))
        if not fl.commit():
            self.send("Could not write the file; nothing was changed.\r\n")
            return False
        mudlog(g, LogLevel.COMPLETE, AdminLevel.GOD, True, "OLC: {} saves '{}'.", ch.display_name(), self.file)
        self.send("Saved.\r\n")
        if news:
            g.NEWSUPDATE = g.now()
            save_time(g, g.time_info)
            for i in g.each_connection():
                ich = i.character
                if (
                    desc_is_playing(i)
                    and ich is not None
                    and not has_flag(ich, PlayerFlag.WRITING)
                    and ich.lastpl < g.NEWSUPDATE
                ):
                    ich.send("\r\n@GThe NEWS file has been updated, type 'news' to see it.@n\r\n")
            CmdReload.run(ch, "all")
        return True

    def text_closed(self, slot: TextSlot, action: StringAdd) -> None:
        if action == StringAdd.SAVE:
            self.save(slot)
        else:
            self.send("Edit aborted.\r\n")
            act("$n stops editing some scrolls.", True, self.ch, None, None, act_target(act_to.room))
        self.leave()
        self.d.connected = ConnectionState.PLAYING


# What tedit edits: (the game's text, how long it may be, its file), by do_tedit()'s fields
TEDIT_FILES = {
    "credits": ("credits", 24000, CREDITS_FILE),
    "donottouch": ("news", 24000, NEWS_FILE),
    "motd": ("motd", 24000, MOTD_FILE),
    "imotd": ("imotd", 24000, IMOTD_FILE),
    "help": ("help", 24000, HELP_PAGE_FILE),
    "info": ("info", 24000, INFO_FILE),
    "background": ("background", 24000, BACKGROUND_FILE),
    "handbook": ("handbook", 24000, HANDBOOK_FILE),
    "update": ("policies", 24000, POLICIES_FILE),
    "ihelp": ("ihelp", 24000, IHELP_PAGE_FILE),
}


def start_text_file_editor(ch: Character, which: str) -> None:
    """The end of do_tedit(): the text file named by which, opened in the text editor."""
    g = ch.world
    d = nn(ch.desc)
    attr, size, filename = TEDIT_FILES[which]
    send_editor_help(d)
    ch.send("Edit file below:\r\n\r\n")
    editor = TextFileEditor(d, filename)
    open_session(d, editor, "do_tedit")
    buffer = getattr(g, attr)
    if buffer:
        ch.send("{}", until_nul(buffer))
    slot = TextSlot(g, attr)
    TextEditor.open(d, slot, size, restores=True, done=lambda action: editor.text_closed(slot, action))
    act("$n begins editing a text file.", True, ch, None, None, act_target(act_to.room))
    set_flag(ch, PlayerFlag.WRITING, True)
    d.connected = ConnectionState.TEDIT
