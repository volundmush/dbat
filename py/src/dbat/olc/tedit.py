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
)
from dbat.entities import Character
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act
from dbat.olc.editor import Editor
from dbat.olc.improved_edit import send_editor_help
from dbat.storage import history
from dbat.storage.etc import save_time
from dbat.storage.files import TextFile
from dbat.storage.text import PAGES, add_news, page_keyword, save_page
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.util.stringutils import asctime_text
lazy from dbat.commands.wizard.server import CmdReload
lazy from dbat.net.session import GameSession
lazy from dbat.olc.text_editor import TextEditor, TextSlot

__all__ = ["TEDIT_FILES", "TEDIT_LEVELS", "TextFileEditor", "news_string_cleanup", "start_text_file_editor",
           "write_text_page"]  # fmt: skip


def news_string_cleanup(d: GameSession, terminator: StringAdd) -> None:
    """The news entry written: appended to the news file, with everyone playing told; or aborted."""
    g = d.world
    storage = NEWS_FILE
    ch = nn(d.character)
    if terminator == StringAdd.SAVE:
        if not d.draft:
            mudlog(g, LogLevel.COMPLETE, AdminLevel.IMPLEMENTOR, True, f"SYSERR: Can't write file '{storage}'.")
        else:
            tmstr = asctime_text(g.now())
            draft = d.draft.replace("\r", "")
            entry = (
                f"#{g.TOP_OF_NEWS} {d.news_title}\n@cUpdated By@D: @C{ch.display_name():<13} @cDate@D: "
                f"@Y{tmstr}@n\n{draft}\n"
            )
            if not add_news(g, entry):
                mudlog(g, LogLevel.COMPLETE, AdminLevel.IMPLEMENTOR, True, f"SYSERR: Can't write file '{storage}'.")
                ch.send("The news file couldn't be opened; your entry was not saved.\r\n")
            else:
                d.news_title = ""
                g.NEWSUPDATE = g.now()
                save_time(g, g.time_info)
                for i in g.each_connection():
                    if not desc_is_playing(i):
                        continue
                    ich = nn(i.character)
                    if has_flag(ich, PlayerFlag.WRITING):
                        continue
                    if ich.lastpl < g.NEWSUPDATE:
                        ich.send(
                            f"\r\n@GA news entry has been made by {ch.display_name()}, type 'news {g.TOP_OF_NEWS}' to "
                            "see it.@n\r\n"
                        )
                CmdReload.run(ch, "news")
    else:
        ch.send("Edit aborted.\r\n")
        act("$n stops editing the news.", ch)

    # Common cleanup code.
    d.draft = ""
    d.state = ConnectionState.PLAYING


class TextFileEditor(Editor):
    """Editing one of the text files: the text editor does it all, and this writes the file out when it's saved"""

    def __init__(self, d: GameSession, path: str) -> None:
        super().__init__(d)
        self.file = path  # where the text is written
        # its page (by tedit's name, not the news), and its document when opened, for the history: the text editor
        # changes the game's copy as it goes
        self.page = next((name for name, (attr, _, at) in TEDIT_FILES.items() if at == path and attr != "news"), None)
        self.before = None if self.page is None else history.snapshot(d.world, "text", self.page)

    def log_leave(self) -> None:
        mudlog(
            self.world,
            LogLevel.BRIEF,
            AdminLevel.IMMORTAL,
            True,
            f"OLC: {self.ch.display_name()} stops editing text files.",
        )

    def save(self, slot: TextSlot) -> bool:
        """Saves the text as its file would have it (the news with a heading), into the database; False, and the
        builder told, if it couldn't"""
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
                fl.print(f"\n{rule}@Y{stamp} @cUpdated By@D: @C{ch.display_name()}@n\r\n{rule}{text}\n")
            else:
                fl.write(text)
        if not save_page(g, next(keyword for keyword, path, *_ in PAGES if path == self.file), fl.text):
            self.send("Could not write the file; nothing was changed.\r\n")
            return False
        mudlog(g, LogLevel.COMPLETE, AdminLevel.GOD, True, f"OLC: {ch.display_name()} saves '{self.file}'.")
        self.send("Saved.\r\n")
        if self.page is not None:
            history.record(g, self.who(), "text", self.page, self.before)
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
            act("$n stops editing some scrolls.", self.ch)
        self.leave()
        self.d.state = ConnectionState.PLAYING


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


# Who may edit each (do_tedit()'s levels: edit them to your own needs)
TEDIT_LEVELS: dict[str, int] = {
    "credits": AdminLevel.IMPLEMENTOR,
    "donottouch": 6,
    "motd": AdminLevel.IMPLEMENTOR,
    "imotd": AdminLevel.IMPLEMENTOR,
    "help": AdminLevel.GREATER_GOD,
    "info": AdminLevel.GREATER_GOD,
    "background": AdminLevel.IMPLEMENTOR,
    "handbook": AdminLevel.IMPLEMENTOR,
    "update": AdminLevel.IMPLEMENTOR,
    "ihelp": AdminLevel.GREATER_GOD,
}


def write_text_page(g: GameWorld, name: str, text: str) -> bool:
    """A text page (not the news) saved, as tedit's save writes it (into the database, as its file would have it), and
    then the game's copy changed; False, with nothing changed, if it couldn't be saved."""
    attr, _, _ = TEDIT_FILES[name]
    text = text.replace("\r", "")
    if not save_page(g, page_keyword(attr), text):
        return False
    setattr(g, attr, text)
    return True


def start_text_file_editor(ch: Character, which: str) -> None:
    """The end of do_tedit(): the text file named by which, opened in the text editor."""
    g = ch.world
    d = nn(ch.desc)
    attr, size, filename = TEDIT_FILES[which]
    send_editor_help(d)
    ch.send("Edit file below:\r\n\r\n")
    editor = TextFileEditor(d, filename)
    editor.attach("do_tedit")
    buffer = getattr(g, attr)
    if buffer:
        ch.send(buffer)
    slot = TextSlot(g, attr)
    TextEditor.open(d, slot, size, restores=True, done=lambda action: editor.text_closed(slot, action))
    act("$n begins editing a text file.", ch)
    set_flag(ch, PlayerFlag.WRITING, True)
    d.state = ConnectionState.TEDIT
