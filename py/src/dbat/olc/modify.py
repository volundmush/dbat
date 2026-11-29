"""The text editor, and modifying characters, as libs/dbat/src/olc/modify.cpp: string_add() runs each line typed into
the editor (a descriptor whose str is set), and skillset."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    ADMLVL_IMMORT,
    BOARD_MAGIC,
    CON_CEDIT,
    CON_EXDESC,
    CON_HEDIT,
    CON_IEDIT,
    CON_MEDIT,
    CON_MENU,
    CON_NEWSEDIT,
    CON_OEDIT,
    CON_PLAYING,
    CON_REDIT,
    CON_TEDIT,
    CON_TRIGEDIT,
    LOG_BRF,
    SKILL_TABLE_SIZE,
    STRINGADD_ABORT,
    STRINGADD_ACTION,
    STRINGADD_OK,
    STRINGADD_SAVE,
    find_flag,
    player_flag,
    skill_kind,
    unused_spellname,
)
from dbat.db.boards import board_discard_message, locate_board, save_board
from dbat.db.mail import notify_if_playing, store_mail
from dbat.entities.accessors import char_get_idnum
from dbat.entities.character_utils import (
    char_get_name,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    char_set_skills_base,
    send_to_char,
)
from dbat.net.output import write_to_output
from dbat.olc.improved_edit import improved_editor_execute
from dbat.olc.tedit import news_string_cleanup
from dbat.structs import GameWorld, char_data, descriptor_data, flag_set, obj_vnum
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.spell_parser import find_skill_num
from dbat.util.args import skip_spaces, take_arg
from dbat.util.cint import nn
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import delete_doubledollar, parse_int
lazy from dbat.systems.guild import print_skills_by_type

__all__ = ["do_skillset", "smash_tilde", "string_add", "string_edit_begin", "string_write", "text_slot"]


def do_skillset(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    name, rest = take_arg(argument)

    if not name:  # no arguments. print an informative text
        send_to_char(g, ch, "Syntax: skillset <name> '<skill>' <value>\r\nSkill being one of the following:\r\n")
        qend = 0
        for i in range(SKILL_TABLE_SIZE):
            if g.spell_info[i].name == unused_spellname:  # This is valid.
                continue
            send_to_char(g, ch, "{:>18}", g.spell_info[i].name)
            if qend % 4 == 3:
                send_to_char(g, ch, "\r\n")
            qend += 1
        if qend % 4 != 0:
            send_to_char(g, ch, "\r\n")
        return

    vict = get_char_vis(g, ch, search_target(name), find_flag.char_world)
    if vict is None:
        send_to_char(g, ch, g.config_info.play.NOPERSON)
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "NPCs don't have skills.\r\n")
        return
    rest = skip_spaces(rest)

    # If there is no chars in argument
    if not rest:
        text = "\r\nSkills:\r\n"
        text += print_skills_by_type(g, vict, flag_set(skill_kind, [skill_kind.skill]), "")
        text += "\r\nSpells:\r\n"
        text += print_skills_by_type(g, vict, flag_set(skill_kind, [skill_kind.spell]), "")
        if g.config_info.play.enable_languages:
            text += "\r\nLanguages:\r\n"
            text += print_skills_by_type(g, vict, flag_set(skill_kind, [skill_kind.skill, skill_kind.lang]), "")
        send_to_char(g, ch, text)
        return

    if rest[0] != "'":
        send_to_char(g, ch, "Skill must be enclosed in: ''\r\n")
        return
    # Locate the closing quote; the magic words between are lowercased
    close = rest.find("'", 1)
    if close == -1:
        send_to_char(g, ch, "Skill must be enclosed in: ''\r\n")
        return
    skillname = rest[1:close].lower()
    skill = find_skill_num(g, skillname, flag_set(skill_kind, [skill_kind.skill]))
    if skill <= 0:
        send_to_char(g, ch, "Unrecognized skill.\r\n")
        return
    rest = rest[close + 1 :]  # skip to next parameter
    buf, rest = take_arg(rest)

    if not buf:
        send_to_char(g, ch, "Learned value expected.\r\n")
        return
    value = parse_int(buf)
    if value < 0:
        send_to_char(g, ch, "Minimum value for learned is 0.\r\n")
        return

    # find_skill_num() guarantees a valid spell_info[] index, or -1, and we checked for the -1 above so we are safe here.
    char_set_skills_base(vict, skill, value)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "skillset: {} changed {}'s '{}' to {:d}.", char_get_name(ch),
           char_get_name(vict), g.spell_info[skill].name, value)  # fmt: skip
    send_to_char(g, ch, "You change {}'s {} to {:d}.\r\n", char_get_name(vict), g.spell_info[skill].name, value)


# ---- the text editor ----


@dataclass(frozen=True, slots=True, eq=False)
class text_slot:
    """The string the text editor writes into (the C++'s std::string *): owner's attribute attr."""

    owner: object
    attr: str

    def get(self) -> str:
        return getattr(self.owner, self.attr)

    def set(self, text: str) -> None:
        setattr(self.owner, self.attr, text)

    def is_(self, owner: object, attr: str) -> bool:
        """Is this slot owner's attr (the pointers compared)?"""
        return self.owner is owner and self.attr == attr


def smash_tilde(s: str) -> str:
    """Every ~ in s made a space: the world files end their texts with one"""
    return s.replace("~", " ")


def string_edit_begin(d: descriptor_data, target: text_slot, length: int) -> None:
    """Starts the editor on target, with the text there now, which is also kept to put back if the edit is aborted."""
    d.str = target
    d.edit_text = target.get()
    d.backstr = target.get()
    d.max_str = length


def string_write(d: descriptor_data, writeto: text_slot, length: int, mailto: int) -> None:
    """Starts writing to writeto: string_edit_begin(), as a player who is writing (mailto is the letter's recipient)."""
    if d.character is not None and not char_is_npc(d.character):
        char_plr_set(d.character, player_flag.writing, True)
    string_edit_begin(d, writeto, length)
    d.mail_to = mailto


# The editors whose aborted text is put back as it was
_RESTORING = (CON_CEDIT, CON_TEDIT, CON_NEWSEDIT, CON_REDIT, CON_MEDIT, CON_OEDIT, CON_IEDIT, CON_EXDESC, CON_TRIGEDIT,
              CON_HEDIT)  # fmt: skip


def string_add(g: GameWorld, d: descriptor_data, typed: str) -> None:
    """A line typed into the text editor (d.str): text to add, an editor command, or "@" alone to end it"""
    line = smash_tilde(delete_doubledollar(typed)).replace("#", " ")  # a world file's records start with one

    action = STRINGADD_SAVE if line == "@" else improved_editor_execute(g, d, line)
    if action == STRINGADD_ACTION:
        return

    slot = d.str
    assert isinstance(slot, text_slot)
    if action != STRINGADD_OK:
        pass  # nothing to add
    elif not d.edit_text:
        if len(line) + 3 > d.max_str:  # \r\n\0
            send_to_char(g, nn(d.character), "String too long - Truncated.\r\n")
            d.edit_text = line[: d.max_str - 3] + "\r\n"
        else:
            d.edit_text = line
    elif len(line) + len(d.edit_text) + 3 > d.max_str:  # \r\n\0
        send_to_char(g, nn(d.character), "String too long.  Last line skipped.\r\n")
        action = STRINGADD_ACTION  # No appending \r\n\0, but still let them save.
    else:
        d.edit_text += line

    # Common cleanup code.
    if action == STRINGADD_ABORT:
        if d.connected in _RESTORING:
            slot.set(d.backstr)  # what was there before
            d.backstr = ""
            d.str = None
        elif d.connected == CON_PLAYING:
            pass  # all CON_PLAYING are handled below in playing_string_cleanup
        else:
            mud_log("SYSERR: string_add: Aborting write from unknown origin.")
    elif action == STRINGADD_SAVE:
        if not d.edit_text:
            d.edit_text = "Nothing.\r\n"
        slot.set(d.edit_text)  # the cleanup below may read it from there
        d.backstr = ""

    # Ok, now final cleanup.
    if action in (STRINGADD_SAVE, STRINGADD_ABORT):
        # the editor that opened the text editor goes on from it; so does whatever opened it outside an editor
        if d.olc is not None:
            raise NotImplementedError("an editor going on from the text editor (olc_session::text_done()): P7")
        done = _NOT_EDITORS.get(d.connected)
        if done is not None:
            done(g, d, action, slot)
        # Common post cleanup code.
        d.str = None
        d.edit_text = ""
        d.mail_to = 0
        d.max_str = 0
        if d.character is not None and not char_is_npc(d.character):
            char_plr_set(d.character, player_flag.mailing, False)
            char_plr_set(d.character, player_flag.writing, False)
    elif action != STRINGADD_ACTION and len(d.edit_text) + 3 <= d.max_str:  # 3 = \r\n\0
        d.edit_text += "\r\n"


def _playing_string_cleanup(g: GameWorld, d: descriptor_data, action: int, slot: text_slot) -> None:
    ch = nn(d.character)
    if char_plr_flagged(ch, player_flag.mailing):
        if action == STRINGADD_SAVE and d.edit_text:
            store_mail(g, d.mail_to, char_get_idnum(ch), d.edit_text)
            write_to_output(g, d, "Message sent!\r\n")
            notify_if_playing(g, ch, d.mail_to)
        else:
            write_to_output(g, d, "Mail aborted.\r\n")
        d.draft = ""  # store_mail() keeps its own copy

    if char_plr_flagged(ch, player_flag.writing) and d.mail_to >= BOARD_MAGIC:
        board = locate_board(g, obj_vnum(d.mail_to - BOARD_MAGIC))
        if action == STRINGADD_ABORT:
            if board_discard_message(board, slot):
                write_to_output(g, d, "Post aborted.\r\n")
            else:
                write_to_output(g, d, "Unable to find your message to delete it!\r\n")
        else:
            write_to_output(g, d, "\r\nPost saved.\r\n")
            save_board(g, board)
    # hm... I wonder what happens when you can't finish writing a note


def _exdesc_string_cleanup(g: GameWorld, d: descriptor_data, action: int, slot: text_slot) -> None:
    if action == STRINGADD_ABORT:
        write_to_output(g, d, "Description aborted.\r\n")
    write_to_output(g, d, g.config_info.operation.MENU)
    d.connected = CON_MENU


def _news_string_cleanup(g: GameWorld, d: descriptor_data, action: int, slot: text_slot) -> None:
    news_string_cleanup(g, d, action)


_NOT_EDITORS: dict[int, Callable[[GameWorld, descriptor_data, int, text_slot], None]] = {
    CON_EXDESC: _exdesc_string_cleanup,
    CON_PLAYING: _playing_string_cleanup,
    CON_NEWSEDIT: _news_string_cleanup,
}
