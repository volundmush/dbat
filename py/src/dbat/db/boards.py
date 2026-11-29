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

import contextlib
import os
import time

from dbat.consts import (
    BOARD_DIRECTORY,
    BOARD_MAGIC,
    BOARD_MEMORY_SLOTS,
    CURRENT_BOARD_VER,
    MAX_MESSAGE_LENGTH,
    VAL_BOARD_ERASE,
    VAL_BOARD_READ,
    VAL_BOARD_WRITE,
    act_to,
    extra_flag,
    player_flag,
    pref_flag,
)
from dbat.db.players.index import get_id_by_name
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_desc,
    char_get_lboard,
    char_set_lboard,
    obj_get_short_description,
    obj_get_value,
)
from dbat.entities.character_utils import (
    char_get_name,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    send_to_char,
    send_to_imm,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc
from dbat.entities.object_utils import obj_extra_flagged
from dbat.io.files import encode
from dbat.io.load_error import load_error
from dbat.io.paths import ensure_directory, list_directory
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, board_info, board_memory, board_msg, char_data, obj_data
from dbat.util.args import skip_spaces
from dbat.util.cint import cmod, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP, asctime_text, delete_doubledollar, parse_int, until_nul
from dbat.vnum import obj_vnum, raw_or_none
lazy from dbat.olc.modify import string_write, text_slot

__all__ = [
    "board_discard_message",
    "board_display_msg",
    "board_login_notices",
    "board_respond",
    "board_vnum_of",
    "create_new_board",
    "init_boards",
    "locate_board",
    "remove_board_msg",
    "save_board",
    "show_board",
    "write_board_message",
]

_SPACES = " \t\n\r\v\f"


def board_proto(g: GameWorld, vnum: obj_vnum) -> obj_data | None:
    """The prototype of a board's object, or None if it has none."""
    return g.obj_proto.find(vnum)


def board_path(vnum: obj_vnum) -> str:
    return f"{BOARD_DIRECTORY}{vnum.value}"


def memory_slot(g: GameWorld, msg: board_msg) -> int:
    """The memory[] bucket for a message. A deleted poster has id -1, which can make the sum negative."""
    slot = cmod(
        cmod(msg.timestamp, BOARD_MEMORY_SLOTS) + cmod(get_id_by_name(g, msg.name), BOARD_MEMORY_SLOTS),
        BOARD_MEMORY_SLOTS,
    )
    return slot + BOARD_MEMORY_SLOTS if slot < 0 else slot


def message_being_written(g: GameWorld, msg: board_msg) -> bool:
    """True if a player's editor is currently writing into this message."""
    for _, d in g.descriptors.visit():
        if not d.connected and isinstance(d.str, text_slot) and d.str.is_(msg, "data"):
            return True
    return False


def message_saveable(g: GameWorld, msg: board_msg) -> bool:
    """Saved messages: finished ones. Unfinished ones are written when their author saves them."""
    return bool(msg.data) and not message_being_written(g, msg)


def add_message_tail(board: board_info, msg: board_msg) -> None:
    last = board.messages
    msg.next = None
    if last is None:
        msg.prev = None
        board.messages = msg
        return
    while last.next is not None:
        last = last.next
    last.next = msg
    msg.prev = last


def parse_header(g: GameWorld, line: str, t: list[int], vnum: obj_vnum, path: str) -> None:
    """Reads the "Board File" level line: read write remove count version. Missing fields get defaults."""
    f = fields(line)
    for i in range(5):
        t[i] = f.number(t[i])
        if f.count != i + 1:
            break
    found = f.count
    if found == 5:
        return
    if found == 4:
        mud_log(
            "Parse error on board [vnum: {:d}], file '{}' - attempting to correct [4] args expecting 5.", vnum, path
        )
        t[4] = 1
    else:
        mud_log(
            "Parse error on board [vnum: {:d}], file '{}' - attempting to correct [< 4] args expecting 5.", vnum, path
        )
        t[0] = t[1] = t[2] = g.config_info.play.level_cap
        t[3] = -1
        t[4] = CURRENT_BOARD_VER


def parse_memory_line(g: GameWorld, board: board_info, line: str) -> None:
    """ "S<slot> <reader> <timestamp>": a read record. Kept only if it still matches a loaded message, so messages
    must be loaded first. Records are dropped silently: deleted messages are normal."""
    f = fields(line[1:])
    slot = f.number(0)
    reader = f.word("", 127)
    timestamp = f.number(0)
    if f.count != 3:
        return
    if slot < 0 or slot >= BOARD_MEMORY_SLOTS:
        return
    msg = board.messages
    while msg is not None:
        if msg.timestamp == timestamp and memory_slot(g, msg) == slot:
            break
        msg = msg.next
    if msg is None:
        return
    board.memory[slot] = board_memory(name=reader, timestamp=timestamp, next=board.memory[slot])


def parse_message(in_: text_reader, board: board_info) -> bool:
    """After a "#<n>" line: poster, timestamp, subject, then the text up to '~'. The poster and the timestamp are
    read as fscanf("%s\\n") and fscanf("%ld\\n") read them, so the whitespace after each goes too (quirk: the subject
    loses the spaces it starts with, and blank lines before it)."""
    rest = in_.text[in_.position :]
    f = fields(rest)
    poster = f.word("", 127)
    timestamp = f.number64(0)
    read = f.count == 2
    after = f.rest
    if read:
        after = after.lstrip(_SPACES)
    in_.bytes(len(encode(rest[: len(rest) - len(after)])))
    if not read:
        mud_log("Parse error in message for board [vnum: {:d}].  Skipping.", board.vnum)
        return False
    subject = in_.line() or ""
    data = in_.tilde_string(f"board {board.vnum.value}'s message")
    add_message_tail(board, board_msg(name=poster, timestamp=timestamp, subject=subject, data=data))
    return True


def load_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    """A board's file (see the format above), or None if it can't be loaded; load_error if a message is broken."""
    path = board_path(board_vnum)
    try:
        file = text_reader.open(path)
    except load_error:
        mud_log("Request to open board [vnum {:d}] failed - unable to open file '{}'.", board_vnum, path)
        return None
    if (file.line() or "") != "Board File":
        mud_log("Invalid board file '{}' [vnum: {:d}] - failed to load.", path, board_vnum)
        return None

    # oddly enough, most errors in board files can be ignored, setting defaults
    t = [0] * 5
    parse_header(g, file.line() or "", t, board_vnum, path)
    if t[4] != CURRENT_BOARD_VER:
        mud_log(
            "SYSERR: Board file '{}' [vnum: {:d}] is format version {:d}; only version {:d} is supported. Not loaded.",
            path,
            board_vnum,
            t[4],
            CURRENT_BOARD_VER,
        )
        return None

    board = board_info(vnum=board_vnum)

    # if the object exists, the object trumps the board file settings
    obj = board_proto(g, board_vnum)
    if obj is None:
        mud_log("No associated object exists when attempting to create a board [vnum {:d}].", board_vnum)
        # auto delete only if the file hasn't been modified in the last 7 days
        try:
            modified = os.path.getmtime(path)
        except OSError:
            modified = None
        if modified is not None and time.time() - modified > 7 * 24 * 3600:
            mud_log(
                "Deleting old board file '{}' [vnum {:d}].  7 days without modification & no associated object.",
                path,
                board_vnum,
            )
            with contextlib.suppress(OSError):
                os.remove(path)
            return None
        board.read_lvl = t[0]
        board.write_lvl = t[1]
        board.remove_lvl = t[2]
        board.version = t[4]
        mud_log("Board vnum {:d}, Version {:d}", board.vnum, board.version)
    else:
        if (
            t[0] != obj_get_value(obj, VAL_BOARD_READ)
            or t[1] != obj_get_value(obj, VAL_BOARD_WRITE)
            or t[2] != obj_get_value(obj, VAL_BOARD_ERASE)
        ):
            mud_log(
                "Mismatch in board <-> object read/write/remove settings for board [vnum: {:d}]. Correcting.",
                board_vnum,
            )
        board.read_lvl = obj_get_value(obj, VAL_BOARD_READ)
        board.write_lvl = obj_get_value(obj, VAL_BOARD_WRITE)
        board.remove_lvl = obj_get_value(obj, VAL_BOARD_ERASE)
        board.version = t[4]
    board.num_messages = t[3]

    msg_num = 0
    while (line := file.line()) is not None:
        if line.startswith("S"):
            parse_memory_line(g, board, line)
        elif line.startswith("#"):
            msg_num += parse_message(file, board)

    if msg_num != board.num_messages:
        mud_log(
            "Board [vnum: {:d}] message count ({:d}) not equal to actual message count ({:d}). Correcting.",
            board.vnum,
            board.num_messages,
            msg_num,
        )
        board.num_messages = msg_num
    # rewrite the file, which also repairs anything corrected above
    save_board(g, board)
    return board


def _is_number_name(name: str) -> bool:
    return bool(name) and all("0" <= c <= "9" for c in name)


def init_boards(g: GameWorld) -> None:
    if not ensure_directory(BOARD_DIRECTORY):
        mud_log("Unable to open/create directory '{}' - Exiting", BOARD_DIRECTORY)
        raise SystemExit(1)

    names = list_directory(BOARD_DIRECTORY)
    if names is None:
        mud_log("Funny, no board files found.\n")
        return

    # board files are named by vnum; skip ".cvsignore" and anything else
    for name in names:
        if not _is_number_name(name.split("\0", 1)[0]):
            continue
        try:
            board = load_board(g, obj_vnum(parse_int(name)))
        except load_error as e:
            mud_log("SYSERR: {}", e.text())
            raise SystemExit(1) from None
        if board is not None:
            board.next = g.bboards
            g.bboards = board

    boards = messages = 0
    b = g.bboards
    while b is not None:
        m = b.messages
        while m is not None:
            messages += 1
            m = m.next
        boards += 1
        b = b.next
    mud_log("There are {:d} boards located; {:d} messages", boards, messages)


def create_new_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    """Creates an empty board for an object that has no board file yet, and adds it to bboards."""
    path = board_path(board_vnum)
    if os.path.exists(path):
        mud_log(
            "Preexisting board file when attempting to create new board [vnum: {:d}]. Attempting to correct.",
            board_vnum,
        )
        with contextlib.suppress(OSError):
            os.remove(path)

    board = board_info()
    obj = board_proto(g, board_vnum)
    if obj is None:
        mud_log(
            "Creating board [vnum: {:d}] though no associated object with that vnum can be found. Using defaults.",
            board_vnum,
        )
        cap = g.config_info.play.level_cap
        board.read_lvl = board.write_lvl = board.remove_lvl = cap
    else:
        board.read_lvl = obj_get_value(obj, VAL_BOARD_READ)
        board.write_lvl = obj_get_value(obj, VAL_BOARD_WRITE)
        board.remove_lvl = obj_get_value(obj, VAL_BOARD_ERASE)
    board.vnum = board_vnum
    board.version = CURRENT_BOARD_VER

    if not save_board(g, board):
        mud_log("Hm. Error while creating new board file [vnum: {:d}]. Unable to create new file.", board_vnum)
        return None
    board.next = g.bboards
    g.bboards = board
    return board


def locate_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    board = g.bboards
    while board is not None:
        if board.vnum == board_vnum:
            return board
        board = board.next
    return None


def save_board(g: GameWorld, board: board_info | None) -> bool:
    if board is None:
        return False
    out = text_writer(board_path(board.vnum))
    saved = 0
    msg = board.messages
    while msg is not None:
        if message_saveable(g, msg):
            saved += 1
        msg = msg.next
    out.print(
        "Board File\n{:d} {:d} {:d} {:d} {:d}\n",
        board.read_lvl,
        board.write_lvl,
        board.remove_lvl,
        saved,
        CURRENT_BOARD_VER,
    )
    i = 1
    msg = board.messages
    while msg is not None:
        if message_saveable(g, msg):
            out.print("#{:d}\n{}\n{:d}\n{}\n{}~\n", i, msg.name, msg.timestamp, msg.subject, msg.data)
            i += 1
        msg = msg.next
    for slot in range(BOARD_MEMORY_SLOTS):
        mem = board.memory[slot]
        while mem is not None:
            out.print("S{:d} {} {:d}\n", slot, mem.name, mem.timestamp)
            mem = mem.next
    if not out.commit():
        mud_log(
            "Hm. Error while creating attempting to save board [vnum: {:d}].  Unable to create file '{}'",
            board.vnum,
            out.path,
        )
        return False
    return True


def board_vnum_of(g: GameWorld, obj: obj_data) -> obj_vnum:
    """The board obj is, by its vnum (-1 for one with no prototype)."""
    from dbat.entities.objects import obj_get_vnum

    v = obj_get_vnum(g, obj)
    return v if v is not None else obj_vnum(-1)


# Boards whose new posts are announced, and whose last visit is kept in the player's lboard[]: the vnum, the place in
# lboard[], where in GameWorld the time of the newest post is kept, whether only admins are told, and its label.
_SPECIAL_BOARDS: tuple[tuple[obj_vnum, int, str, bool, str], ...] = (
    (obj_vnum(3092), 0, "BOARDNEWMORT", False, "Mortal"),
    (obj_vnum(3098), 1, "BOARDNEWIMM", True, "Immortal"),
    (obj_vnum(3099), 3, "BOARDNEWDUO", True, "Punishment"),
    (obj_vnum(3090), 4, "BOARDNEWBUI", True, "Builder"),
)


def _find_special_board(vnum: obj_vnum) -> tuple[obj_vnum, int, str, bool, str] | None:
    return next((sb for sb in _SPECIAL_BOARDS if sb[0] == vnum), None)


def _mark_board_visited(g: GameWorld, ch: char_data, vnum: obj_vnum) -> None:
    """Records that ch has just looked at a special board."""
    sb = _find_special_board(vnum)
    if sb is not None:
        char_set_lboard(ch, sb[1], game_now(g))


def _announce_new_post(g: GameWorld, vnum: obj_vnum) -> None:
    """Records a new post on a special board and tells everyone who hasn't seen it yet."""
    from dbat.db.etc.time_file import save_mud_time

    sb = _find_special_board(vnum)
    if sb is not None:
        setattr(g, sb[2], game_now(g))
    save_mud_time(g, g.time_info)
    if sb is None:
        return
    _, lboard, newest, admin_only, label = sb
    for d in each_desc(g):
        if not desc_is_playing(d):
            continue
        tch = nn(d.character)
        if char_plr_flagged(tch, player_flag.writing):
            continue
        if admin_only and char_get_admlevel(tch) < 1:
            continue
        if getattr(g, newest) > char_get_lboard(tch, lboard):
            send_to_char(g, tch, "\r\n@GThere is a new {} Board Post.@n\r\n", label)


def board_login_notices(g: GameWorld, ch: char_data) -> None:
    """The new posts ch is told of as they come into the game."""
    admin = char_get_admlevel(ch) >= 1
    if admin and char_get_lboard(ch, 1) < g.BOARDNEWIMM:
        send_to_char(g, ch, "\r\n@GMake sure to check the immortal board, there is a new post there.@n\r\n")
    if admin and char_get_lboard(ch, 2) < g.BOARDNEWCOD:
        send_to_char(g, ch, "\r\n@GMake sure to check the request file, it has been updated.@n\r\n")
    if admin and char_get_lboard(ch, 4) < g.BOARDNEWBUI:
        send_to_char(g, ch, "\r\n@GMake sure to check the builder board, there is a new post there.@n\r\n")
    if admin and char_get_lboard(ch, 3) < g.BOARDNEWDUO:
        send_to_char(g, ch, "\r\n@GMake sure to check punishment board, there is a new post there.@n\r\n")
    if char_get_lboard(ch, 0) < g.BOARDNEWMORT:
        send_to_char(g, ch, "\r\n@GThere is a new bulletin board post.@n\r\n")


def _add_message_head(board: board_info, msg: board_msg) -> None:
    msg.prev = None
    msg.next = board.messages
    if board.messages is not None:
        board.messages.prev = msg
    board.messages = msg


def _unlink_message(board: board_info, msg: board_msg) -> None:
    """REMOVE_FROM_DOUBLE_LIST(): the head is unlinked from its next; any other from the one before it, if found."""
    if msg is board.messages:
        board.messages = msg.next
        if board.messages is not None:
            board.messages.prev = None
        return
    temp = board.messages
    while temp is not None and temp.next is not msg:
        temp = temp.next
    if temp is not None:
        temp.next = msg.next
        if msg.next is not None:
            msg.next.prev = temp


def _nth_message(board: board_info, n: int, from_oldest: bool) -> board_msg | None:
    """The n'th message (1-based), counted from the newest, or from the oldest if from_oldest."""
    msg = board.messages
    if n < 1 or msg is None:
        return None
    if from_oldest:
        while msg.next is not None:
            msg = msg.next
    while msg is not None and n != 1:
        msg = msg.prev if from_oldest else msg.next
        n -= 1
    return msg


def _new_message(g: GameWorld, ch: char_data, subject: str) -> board_msg:
    return board_msg(name=char_get_name(ch), timestamp=game_now(g), subject=subject)


def _has_read(g: GameWorld, board: board_info, msg: board_msg, ch: char_data) -> bool:
    mem = board.memory[memory_slot(g, msg)]
    while mem is not None:
        if mem.name == char_get_name(ch) and mem.timestamp == msg.timestamp:
            return True
        mem = mem.next
    return False


def _mark_read(g: GameWorld, board: board_info, msg: board_msg, ch: char_data) -> bool:
    """Records that ch has read msg. Returns True if that is new."""
    if _has_read(g, board, msg, ch):
        return False
    slot = memory_slot(g, msg)
    board.memory[slot] = board_memory(name=char_get_name(ch), timestamp=msg.timestamp, next=board.memory[slot])
    return True


def _locate_or_create_board(g: GameWorld, board_vnum: obj_vnum) -> board_info | None:
    board = locate_board(g, board_vnum)
    if board is None:
        mud_log("Creating new board - board #{:d}", raw_or_none(board_vnum))
        board = create_new_board(g, board_vnum)
    return board


_USAGE = (
    "     @D[@GX@D] means you have read the message, @D[@RX@D] means you have not.\r\n"
    "     @WUsage@D:@CREAD@D/@cREMOVE @D<@Wmessg #@D>@W, @CRESPOND @D<@Wmessg #@D>@W, @CWRITE @D<@Wheader@D>@W.@n\r\n"
    "     @CVieworder@W, this changes the order in which posts are listed to you.@n\r\n"
)


def _send_board_banner(g: GameWorld, ch: char_data, obj: obj_data | None, board_vnum: obj_vnum) -> None:
    if obj is None:
        mud_log("SYSERR: DEFUNCT BOARD VNUM {:d}.", raw_or_none(board_vnum))
        send_to_char(g, ch, "@W                  This is a bulletin board.\r\n")
        send_to_char(g, ch, "@rO@b============================================================================@rO@n\n")
        send_to_char(g, ch, _USAGE)
        return
    send_to_char(g, ch, "@W                  This is the {:>20}\r\n", obj_get_short_description(obj))
    send_to_char(
        g,
        ch,
        "@rO@b============================================================================@rO@n\n"
        + _USAGE
        + "     @D----------------------------------------------------------------\n",
    )


def show_board(g: GameWorld, board_vnum: obj_vnum, ch: char_data) -> None:
    """The list of a board's messages, newest first (or oldest, by ch's view order)."""
    oldest_first = char_prf_flagged(g, ch, pref_flag.vieworder)

    if char_is_npc(ch):
        send_to_char(g, ch, "Gosh.. now .. if only mobs could read.. you'd be doing good.\r\n")
        return
    board = _locate_or_create_board(g, board_vnum)
    if board is None:
        send_to_char(g, ch, "Error: Your board could not be found. Please report.\n")
        return
    if char_get_admlevel(ch) < board.read_lvl:
        send_to_char(g, ch, "You try but fail to understand the holy words.\r\n")
        return

    obj = board_proto(g, board_vnum)
    _send_board_banner(g, ch, obj, board_vnum)

    if not board.num_messages or board.messages is None:
        send_to_char(g, ch, "                  @WThe board is empty.@n\r\n")
        return
    one = board.num_messages == 1
    send_to_char(
        g,
        ch,
        "                  @WThere {} {:d} {} on the board.@n\r\n",
        "is" if one else "are",
        board.num_messages,
        "message" if one else "messages",
    )

    count = 0
    msg = _nth_message(board, 1, oldest_first)
    while msg is not None:
        count += 1
        send_to_char(
            g,
            ch,
            "@D[{}] (@C{:>2d}@D) : @W{:>6.10} @D(@G{:<10}@D) ::@w {:<45}\r\n",
            "@GX@D" if _has_read(g, board, msg, ch) else "@RX@D",
            count,
            asctime_text(msg.timestamp),
            CAP(msg.name),
            msg.subject,
        )
        msg = msg.prev if oldest_first else msg.next
    send_to_char(g, ch, "@rO@b============================================================================@rO@n\n")

    if obj is not None:
        _mark_board_visited(g, ch, board_vnum)
    save_char(g, ch)


def board_display_msg(g: GameWorld, board_vnum: obj_vnum, ch: char_data, arg: int) -> None:
    """A board's message, by its number."""
    if char_is_npc(ch):
        send_to_char(g, ch, "Silly mob - reading is for pcs!\r\n")
        return
    board = _locate_or_create_board(g, board_vnum)
    if board is None:
        send_to_char(g, ch, "Error: Your board could not be found. Please report.\n")
        return
    if char_get_admlevel(ch) < board.read_lvl:
        send_to_char(g, ch, "You try but fail to understand the holy words.\r\n")
        return
    if board.messages is None:
        send_to_char(g, ch, "The board is empty!\r\n")
        return
    if board_proto(g, board_vnum) is None:
        send_to_imm(g, str_format("Error with {:d} board, object doesn't exist.", raw_or_none(board_vnum)))

    if arg < 1:
        send_to_char(g, ch, "You must specify the (positive) number of the message to be read!\r\n")
        return
    msg = _nth_message(board, arg, char_prf_flagged(g, ch, pref_flag.vieworder))
    if msg is None:
        send_to_char(g, ch, "That message exists only in your imagination.\r\n")
        return

    added = _mark_read(g, board, msg, ch)
    send_to_char(
        g,
        ch,
        "@r_____________________________________________________________________________@n\r\n\r\n@gMessage @W[@Y{:>2d}@W] @D: @c{:>6.10} @D(@C{}@D)\r\n@GTopic        @D: @w{}\r\n@r-------------------------------------------------------------------------@n\r\n\r\n{}\n@r_____________________________________________________________________________@n\r\n",
        arg,
        asctime_text(msg.timestamp),
        CAP(msg.name),
        msg.subject,
        until_nul(msg.data) if msg.data else "Looks like this message is empty.",
    )

    if board_proto(g, board_vnum) is not None:
        _mark_board_visited(g, ch, board_vnum)
    # really it's not so important to save after each view even if something WAS updated
    if added:
        save_board(g, board)


def _start_post(g: GameWorld, board: board_info, msg: board_msg, ch: char_data) -> None:
    """Shared by write and respond: puts msg on the board and opens the editor on its text."""
    board.num_messages = max(board.num_messages + 1, 1)
    _add_message_head(board, msg)
    char_plr_set(ch, player_flag.writing, True)
    string_write(nn(char_get_desc(ch)), text_slot(msg, "data"), MAX_MESSAGE_LENGTH, board.vnum.value + BOARD_MAGIC)
    _announce_new_post(g, board.vnum)


def write_board_message(g: GameWorld, board_vnum: obj_vnum, ch: char_data, arg: str) -> None:
    """A new message begun on the board, with the subject given."""
    if char_is_npc(ch):
        send_to_char(g, ch, "Orwellian police thwart your attempt at free speech.\r\n")
        return
    if char_get_desc(ch) is None:
        return
    board = locate_board(g, board_vnum)
    if board is None:
        send_to_char(g, ch, "Error: Your board could not be found. Please report.\n")
        mud_log("Error in write_board_msg - board #{:d}", raw_or_none(board_vnum))
        return
    if char_get_admlevel(ch) < board.write_lvl:
        send_to_char(g, ch, "You are not holy enough to write on this board.\r\n")
        return

    subject = skip_spaces(arg)
    if len(subject) > 45:
        send_to_char(g, ch, "Your subject can only be 45 characters long(including colorcode).\r\n")
        return
    act(g, "@C$n@w starts writing on the board.@n", True, ch, None, None, act_target(act_to.room))
    subject = delete_doubledollar(subject)

    send_to_char(g, ch, "Write your message.  (/s saves /h for help)\r\n")
    _start_post(g, board, _new_message(g, ch, until_nul(subject) if subject else "No Subject"), ch)


def board_respond(g: GameWorld, board_vnum: obj_vnum, ch: char_data, mnum: int) -> None:
    """A new message begun on the board, quoting the one numbered so."""
    if char_get_desc(ch) is None:
        return
    board = locate_board(g, board_vnum)
    if board is None:
        send_to_char(g, ch, "Error: Your board could not be found. Please report.\n")
        mud_log("Error in board_respond - board #{:d}", raw_or_none(board_vnum))
        return
    if char_get_admlevel(ch) < board.write_lvl:
        send_to_char(g, ch, "You are not holy enough to write on this board.\r\n")
        return
    if char_get_admlevel(ch) < board.read_lvl:
        send_to_char(g, ch, "You are not holy enough to respond to this board.\r\n")
        return
    if char_prf_flagged(g, ch, pref_flag.vieworder):
        mnum = (board.num_messages - mnum) + 1
    other = _nth_message(board, mnum, False) if 1 <= mnum <= board.num_messages else None
    if other is None:
        send_to_char(g, ch, "You can only respond to an actual message.\r\n")
        return

    # a subject longer than a board file line can hold would not load back
    msg = _new_message(g, ch, until_nul(str_format("Re: {}", other.subject)))

    send_to_char(g, ch, "Write your message.  (/s saves /h for help)\r\n\r\n")
    act(g, "@C$n@w starts writing on the board.@n", True, ch, None, None, act_target(act_to.room))

    msg.data = str_format(
        "\t@D------- @cQuoted message @D-------@w\r\n{}\t@D   ------- @cEnd Quote @D-------@w\r\n", other.data
    )
    write_to_output(g, nn(char_get_desc(ch)), msg.data)
    _start_post(g, board, msg, ch)


def remove_board_msg(g: GameWorld, board_vnum: obj_vnum, ch: char_data, arg: int) -> None:
    """A board's message, by its number, taken off: one's own, or anyone's for those allowed."""
    if char_is_npc(ch):
        send_to_char(g, ch, "Nuts.. looks like you forgot your eraser back in mobland...\r\n")
        return
    board = locate_board(g, board_vnum)
    if board is None:
        send_to_char(g, ch, "Error: Your board could not be found. Please report.\n")
        mud_log("Error in Board_remove_msg - board #{:d}", raw_or_none(board_vnum))
        return
    if arg < 1:
        send_to_char(g, ch, "You must specify the (positive) number of the message to be read!\r\n")
        return
    if char_prf_flagged(g, ch, pref_flag.vieworder):
        arg = board.num_messages - arg + 1
    msg = _nth_message(board, arg, False)
    if msg is None:
        send_to_char(g, ch, "That message exists only in your imagination.\r\n")
        return
    obj = board_proto(g, board_vnum)
    if obj is None:
        mud_log("Board doesn't exists! Weird.")
        return
    if (
        not obj_extra_flagged(obj, extra_flag.cboard)
        and char_get_admlevel(ch) < board.remove_lvl
        and msg.name != char_get_name(ch)
    ):
        send_to_char(g, ch, "You can't remove other people's messages.\r\n")
        return
    if message_being_written(g, msg):
        send_to_char(g, ch, "At least wait until the author is finished before removing it!\r\n")
        return

    _unlink_message(board, msg)
    board.num_messages -= 1
    send_to_char(g, ch, "Message removed.\r\n")
    act(g, str_format("$n just removed message {:d}.", arg), False, ch, None, None, act_target(act_to.room))
    save_board(g, board)


def board_discard_message(board: board_info | None, data: text_slot) -> bool:
    """The message whose text the editor was writing taken off the board (its post aborted)."""
    if board is None:
        return False
    msg = board.messages
    while msg is not None:
        if data.is_(msg, "data"):
            _unlink_message(board, msg)
            board.num_messages -= 1
            return True
        msg = msg.next
    return False
