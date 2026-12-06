"""Bulletin boards, as libs/dbat/src/db/boards.cpp: their files, loaded at boot and saved; reading, removing and
starting to write messages. (Writing the text needs the editor, P6.)

Any ITEM_BOARD object is a board; its file etc/boards/<vnum> is created the first time it is looked at:

  Board File
  <read level> <write level> <remove level> <messages> <version>
  #<n>
  <poster>
  <timestamp>
  <subject>
  <text>~
  ...
  S<slot> <reader> <timestamp>      a message someone has read, in one of BOARD_MEMORY_SLOTS lists
"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    BOARD_MEMORY_SLOTS,
    MAX_MESSAGE_LENGTH,
    AdminLevel,
    ConnectionState,
    ExtraFlag,
    NewsBoard,
    PlayerFlag,
    PrefFlag,
    StringAdd,
    act_to,
)
from dbat.entities import Character, Object, ObjectTemplate
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.storage.players import save_player
from dbat.structs import GameWorld, board_info, board_memory, board_msg
from dbat.util.args import skip_spaces
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP, asctime_text, delete_doubledollar, until_nul
from dbat.vnum import obj_vnum, raw_or_none
lazy from dbat.net.session import GameSession
lazy from dbat.olc.text_editor import TextEditor, TextSlot
lazy from dbat.storage.boards import create_board, save_board

__all__ = [
    "board_discard_message",
    "board_display_msg",
    "board_login_notices",
    "board_respond",
    "board_vnum_of",
    "memory_slot",
    "message_saveable",
    "remove_board_msg",
    "show_board",
    "write_board_message",
]


def memory_slot(g: GameWorld, msg: board_msg) -> int:
    """The memory[] bucket for a message. A deleted poster has id -1, which can make the sum negative."""
    slot = (msg.timestamp % BOARD_MEMORY_SLOTS + g.player_id(msg.name) % BOARD_MEMORY_SLOTS) % BOARD_MEMORY_SLOTS
    return slot + BOARD_MEMORY_SLOTS if slot < 0 else slot


def message_being_written(g: GameWorld, msg: board_msg) -> bool:
    """True if a player's editor is currently writing into this message."""
    for _, d in g.descriptors.visit():
        if (
            d.connected is ConnectionState.PLAYING
            and d.text_editor is not None
            and d.text_editor.target.is_(msg, "data")
        ):
            return True
    return False


def message_saveable(g: GameWorld, msg: board_msg) -> bool:
    """Saved messages: finished ones. Unfinished ones are written when their author saves them."""
    return bool(msg.data) and not message_being_written(g, msg)


def _remember(board: board_info, slot: int, reader: str, timestamp: int) -> None:
    board.memory.setdefault(slot, []).insert(0, board_memory(name=reader, timestamp=timestamp))


def board_vnum_of(obj: Object) -> obj_vnum:
    """The board obj is, by its vnum (-1 for one with no prototype)."""
    from dbat.entities.objects import obj_get_vnum

    v = obj_get_vnum(obj)
    return v if v is not None else obj_vnum(-1)


# Boards whose new posts are announced, and whose last look is kept: the vnum, which it is, and whether only admins are
# told.
_SPECIAL_BOARDS: tuple[tuple[obj_vnum, NewsBoard, bool], ...] = (
    (obj_vnum(3092), NewsBoard.MORTAL, False),
    (obj_vnum(3098), NewsBoard.IMMORTAL, True),
    (obj_vnum(3099), NewsBoard.PUNISHMENT, True),
    (obj_vnum(3090), NewsBoard.BUILDER, True),
)


def _find_special_board(vnum: obj_vnum) -> tuple[obj_vnum, NewsBoard, bool] | None:
    return next((sb for sb in _SPECIAL_BOARDS if sb[0] == vnum), None)


def _mark_board_visited(ch: Character, vnum: obj_vnum) -> None:
    """Records that ch has just looked at a special board."""
    g = ch.world
    sb = _find_special_board(vnum)
    if sb is not None:
        ch.set_last_read(sb[1], g.now())


def _announce_new_post(g: GameWorld, vnum: obj_vnum) -> None:
    """Records a new post on a special board and tells everyone who hasn't seen it yet."""
    from dbat.storage.etc import save_time

    sb = _find_special_board(vnum)
    if sb is not None:
        setattr(g, sb[1].newest, g.now())
    save_time(g, g.time_info)
    if sb is None:
        return
    _, board, admin_only = sb
    for d in g.each_connection():
        if not desc_is_playing(d):
            continue
        tch = nn(d.character)
        if has_flag(tch, PlayerFlag.WRITING):
            continue
        if admin_only and tch.admlevel < AdminLevel.IMMORTAL:
            continue
        if getattr(g, board.newest) > tch.last_read(board):
            tch.send("\r\n@GThere is a new {} Board Post.@n\r\n", board.label)


def board_login_notices(ch: Character) -> None:
    """The new posts ch is told of as they come into the game."""
    g = ch.world
    admin = ch.admlevel >= AdminLevel.IMMORTAL
    if admin and ch.last_read(NewsBoard.IMMORTAL) < g.BOARDNEWIMM:
        ch.send("\r\n@GMake sure to check the immortal board, there is a new post there.@n\r\n")
    if admin and ch.last_read(NewsBoard.REQUEST) < g.BOARDNEWCOD:
        ch.send("\r\n@GMake sure to check the request file, it has been updated.@n\r\n")
    if admin and ch.last_read(NewsBoard.BUILDER) < g.BOARDNEWBUI:
        ch.send("\r\n@GMake sure to check the builder board, there is a new post there.@n\r\n")
    if admin and ch.last_read(NewsBoard.PUNISHMENT) < g.BOARDNEWDUO:
        ch.send("\r\n@GMake sure to check punishment board, there is a new post there.@n\r\n")
    if ch.last_read(NewsBoard.MORTAL) < g.BOARDNEWMORT:
        ch.send("\r\n@GThere is a new bulletin board post.@n\r\n")


def _nth_message(board: board_info, n: int, from_oldest: bool) -> board_msg | None:
    """The n'th message (1-based), counted from the newest, or from the oldest if from_oldest."""
    if not 1 <= n <= len(board.messages):
        return None
    return board.messages[-n if from_oldest else n - 1]


def _new_message(ch: Character, subject: str) -> board_msg:
    g = ch.world
    return board_msg(name=ch.display_name(), timestamp=g.now(), subject=subject)


def _has_read(board: board_info, msg: board_msg, ch: Character) -> bool:
    g = ch.world
    return any(
        mem.name == ch.display_name() and mem.timestamp == msg.timestamp
        for mem in board.memory.get(memory_slot(g, msg), ())
    )


def _mark_read(board: board_info, msg: board_msg, ch: Character) -> bool:
    """Records that ch has read msg. Returns True if that is new."""
    g = ch.world
    if _has_read(board, msg, ch):
        return False
    _remember(board, memory_slot(g, msg), ch.display_name(), msg.timestamp)
    return True


def _locate_or_create_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    board = g.board(board_vnum)
    if board is None:
        mud_log("Creating new board - board #{:d}", raw_or_none(board_vnum))
        board = create_board(g, board_vnum)
    return board


_USAGE = (
    "     @D[@GX@D] means you have read the message, @D[@RX@D] means you have not.\r\n"
    "     @WUsage@D:@CREAD@D/@cREMOVE @D<@Wmessg #@D>@W, @CRESPOND @D<@Wmessg #@D>@W, @CWRITE @D<@Wheader@D>@W.@n\r\n"
    "     @CVieworder@W, this changes the order in which posts are listed to you.@n\r\n"
)


def _send_board_banner(ch: Character, obj: ObjectTemplate | None, board_vnum: obj_vnum) -> None:
    if obj is None:
        mud_log("SYSERR: DEFUNCT BOARD VNUM {:d}.", raw_or_none(board_vnum))
        ch.send("@W                  This is a bulletin board.\r\n")
        ch.send("@rO@b============================================================================@rO@n\n")
        ch.send(_USAGE)
        return
    ch.send("@W                  This is the {:>20}\r\n", obj.short_description)
    ch.send(
        "@rO@b============================================================================@rO@n\n"
        + _USAGE
        + "     @D----------------------------------------------------------------\n"
    )


def show_board(board_vnum: obj_vnum, ch: Character) -> None:
    """The list of a board's messages, newest first (or oldest, by ch's view order)."""
    g = ch.world
    oldest_first = has_flag(ch, PrefFlag.VIEWORDER)

    if ch.is_npc():
        ch.send("Gosh.. now .. if only mobs could read.. you'd be doing good.\r\n")
        return
    board = _locate_or_create_board(g, board_vnum)
    if board is None:
        ch.send("Error: Your board could not be found. Please report.\n")
        return
    if ch.admlevel < board.read_lvl:
        ch.send("You try but fail to understand the holy words.\r\n")
        return

    obj = g.board_proto(board_vnum)
    _send_board_banner(ch, obj, board_vnum)

    if not board.messages:
        ch.send("                  @WThe board is empty.@n\r\n")
        return
    one = len(board.messages) == 1
    ch.send(
        "                  @WThere {} {:d} {} on the board.@n\r\n",
        "is" if one else "are",
        len(board.messages),
        "message" if one else "messages",
    )

    for count, msg in enumerate(reversed(board.messages) if oldest_first else board.messages, 1):
        ch.send(
            "@D[{}] (@C{:>2d}@D) : @W{:>6.10} @D(@G{:<10}@D) ::@w {:<45}\r\n",
            "@GX@D" if _has_read(board, msg, ch) else "@RX@D",
            count,
            asctime_text(msg.timestamp),
            CAP(msg.name),
            msg.subject,
        )
    ch.send("@rO@b============================================================================@rO@n\n")

    if obj is not None:
        _mark_board_visited(ch, board_vnum)
    save_player(ch)


def board_display_msg(board_vnum: obj_vnum, ch: Character, arg: int) -> None:
    """A board's message, by its number."""
    g = ch.world
    if ch.is_npc():
        ch.send("Silly mob - reading is for pcs!\r\n")
        return
    board = _locate_or_create_board(g, board_vnum)
    if board is None:
        ch.send("Error: Your board could not be found. Please report.\n")
        return
    if ch.admlevel < board.read_lvl:
        ch.send("You try but fail to understand the holy words.\r\n")
        return
    if not board.messages:
        ch.send("The board is empty!\r\n")
        return
    if g.board_proto(board_vnum) is None:
        g.send_to_imm(str_format("Error with {:d} board, object doesn't exist.", raw_or_none(board_vnum)))

    if arg < 1:
        ch.send("You must specify the (positive) number of the message to be read!\r\n")
        return
    msg = _nth_message(board, arg, has_flag(ch, PrefFlag.VIEWORDER))
    if msg is None:
        ch.send("That message exists only in your imagination.\r\n")
        return

    added = _mark_read(board, msg, ch)
    ch.send(
        "@r_____________________________________________________________________________@n\r\n\r\n@gMessage @W[@Y{:>2d}@W] @D: @c{:>6.10} @D(@C{}@D)\r\n@GTopic        @D: @w{}\r\n@r-------------------------------------------------------------------------@n\r\n\r\n{}\n@r_____________________________________________________________________________@n\r\n",
        arg,
        asctime_text(msg.timestamp),
        CAP(msg.name),
        msg.subject,
        until_nul(msg.data) if msg.data else "Looks like this message is empty.",
    )

    if g.board_proto(board_vnum) is not None:
        _mark_board_visited(ch, board_vnum)
    # really it's not so important to save after each view even if something WAS updated
    if added:
        save_board(g, board)


def _start_post(board: board_info, msg: board_msg, ch: Character) -> None:
    """Shared by write and respond: puts msg on the board and opens the editor on its text."""
    g = ch.world
    board.messages.insert(0, msg)
    set_flag(ch, PlayerFlag.WRITING, True)
    d = nn(ch.desc)
    slot = TextSlot(msg, "data")
    TextEditor.open(d, slot, MAX_MESSAGE_LENGTH, restores=False,
                    done=lambda action: _post_written(d, board.vnum, slot, action))  # fmt: skip
    _announce_new_post(g, board.vnum)


def _post_written(d: GameSession, board_vnum: obj_vnum, slot: TextSlot, action: StringAdd) -> None:
    """The post finished: the board saved, or the post taken off it again"""
    g = d.world
    board = g.board(board_vnum)
    if action == StringAdd.ABORT:
        if board_discard_message(board, slot):
            write_to_output(d, "Post aborted.\r\n")
        else:
            write_to_output(d, "Unable to find your message to delete it!\r\n")
    else:
        write_to_output(d, "\r\nPost saved.\r\n")
        save_board(g, board)


def write_board_message(board_vnum: obj_vnum, ch: Character, arg: str) -> None:
    """A new message begun on the board, with the subject given."""
    g = ch.world
    if ch.is_npc():
        ch.send("Orwellian police thwart your attempt at free speech.\r\n")
        return
    if ch.desc is None:
        return
    board = g.board(board_vnum)
    if board is None:
        ch.send("Error: Your board could not be found. Please report.\n")
        mud_log("Error in write_board_msg - board #{:d}", raw_or_none(board_vnum))
        return
    if ch.admlevel < board.write_lvl:
        ch.send("You are not holy enough to write on this board.\r\n")
        return

    subject = skip_spaces(arg)
    if len(subject) > 45:
        ch.send("Your subject can only be 45 characters long(including colorcode).\r\n")
        return
    act("@C$n@w starts writing on the board.@n", True, ch, None, None, act_target(act_to.room))
    subject = delete_doubledollar(subject)

    ch.send("Write your message.  (/s saves /h for help)\r\n")
    _start_post(board, _new_message(ch, until_nul(subject) if subject else "No Subject"), ch)


def board_respond(board_vnum: obj_vnum, ch: Character, mnum: int) -> None:
    """A new message begun on the board, quoting the one numbered so."""
    g = ch.world
    if ch.desc is None:
        return
    board = g.board(board_vnum)
    if board is None:
        ch.send("Error: Your board could not be found. Please report.\n")
        mud_log("Error in board_respond - board #{:d}", raw_or_none(board_vnum))
        return
    if ch.admlevel < board.write_lvl:
        ch.send("You are not holy enough to write on this board.\r\n")
        return
    if ch.admlevel < board.read_lvl:
        ch.send("You are not holy enough to respond to this board.\r\n")
        return
    if has_flag(ch, PrefFlag.VIEWORDER):
        mnum = (len(board.messages) - mnum) + 1
    other = _nth_message(board, mnum, False)
    if other is None:
        ch.send("You can only respond to an actual message.\r\n")
        return

    # a subject longer than a board file line can hold would not load back
    msg = _new_message(ch, until_nul(str_format("Re: {}", other.subject)))

    ch.send("Write your message.  (/s saves /h for help)\r\n\r\n")
    act("@C$n@w starts writing on the board.@n", True, ch, None, None, act_target(act_to.room))

    msg.data = str_format(
        "\t@D------- @cQuoted message @D-------@w\r\n{}\t@D   ------- @cEnd Quote @D-------@w\r\n", other.data
    )
    write_to_output(nn(ch.desc), msg.data)
    _start_post(board, msg, ch)


def remove_board_msg(board_vnum: obj_vnum, ch: Character, arg: int) -> None:
    """A board's message, by its number, taken off: one's own, or anyone's for those allowed."""
    g = ch.world
    if ch.is_npc():
        ch.send("Nuts.. looks like you forgot your eraser back in mobland...\r\n")
        return
    board = g.board(board_vnum)
    if board is None:
        ch.send("Error: Your board could not be found. Please report.\n")
        mud_log("Error in Board_remove_msg - board #{:d}", raw_or_none(board_vnum))
        return
    if arg < 1:
        ch.send("You must specify the (positive) number of the message to be read!\r\n")
        return
    if has_flag(ch, PrefFlag.VIEWORDER):
        arg = len(board.messages) - arg + 1
    msg = _nth_message(board, arg, False)
    if msg is None:
        ch.send("That message exists only in your imagination.\r\n")
        return
    obj = g.board_proto(board_vnum)
    if obj is None:
        mud_log("Board doesn't exists! Weird.")
        return
    if not has_flag(obj, ExtraFlag.CBOARD) and ch.admlevel < board.remove_lvl and msg.name != ch.display_name():
        ch.send("You can't remove other people's messages.\r\n")
        return
    if message_being_written(g, msg):
        ch.send("At least wait until the author is finished before removing it!\r\n")
        return

    board.messages.remove(msg)
    ch.send("Message removed.\r\n")
    act(str_format("$n just removed message {:d}.", arg), False, ch, None, None, act_target(act_to.room))
    save_board(g, board)


def board_discard_message(board: board_info | None, data: TextSlot) -> bool:
    """The message whose text the editor was writing taken off the board (its post aborted)."""
    if board is None:
        return False
    msg = next((msg for msg in board.messages if data.is_(msg, "data")), None)
    if msg is None:
        return False
    board.messages.remove(msg)
    return True
