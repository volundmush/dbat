"""User accounts, as libs/dbat/src/net/accounts.cpp: loading and saving one, finger, and rewarding one offline."""

from __future__ import annotations

import copy

from dbat.consts import MAX_ACCOUNT_SLOTS, USER_FILE
from dbat.db.fileop import player_path
from dbat.db.players.accounts import customRead, read_account_file, write_account
from dbat.entities.accessors import char_get_admlevel, char_get_desc
from dbat.entities.character_utils import send_to_char, send_to_imm
from dbat.structs import GameWorld, account, char_data, descriptor_data
from dbat.util.cint import nn
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP

__all__ = [
    "fingerUser",
    "load_account",
    "reward_offline_user",
    "save_account",
    "userLoad",
]


def load_account(name: str, a: account) -> bool:
    """Reads name's account over a, saying so in the log if its file can't be read."""
    path = player_path(USER_FILE, name)
    if path is None:
        return False
    if not read_account_file(path, a):
        mud_log("ERROR: could not load user, {}, from filename, {}.", name, path)
        return False
    return True


def userLoad(d: descriptor_data, name: str) -> None:
    load_account(name, d.acct)


def save_account(d: descriptor_data | None) -> None:
    """Writes d's account, its name capitalised and its empty slots "Empty"."""
    if d is None or not d.acct.user:
        return
    saved = copy.copy(d.acct)
    saved.slots = [slot or "Empty" for slot in d.acct.slots]
    saved.user = CAP(saved.user)
    if write_account(d.acct.user, saved):
        d.acct.user = saved.user


def fingerUser(g: GameWorld, ch: char_data, name: str) -> None:
    """What finger shows of a user account."""
    a = account()
    path = player_path(USER_FILE, name)

    if path is None:
        send_to_char(g, ch, "That user doesn't exist.\r\n")
        return
    if not read_account_file(path, a):
        send_to_char(g, ch, "That user is bugged! Report to Iovan.\r\n")
        return

    send_to_char(g, ch, "@D[@gUsername   @D: @w{:<30}@D]@n\r\n", a.user)
    send_to_char(g, ch, "@D[@gEmail      @D: @w{:<30}@D]@n\r\n", a.email)
    if char_get_admlevel(ch) > 4:
        send_to_char(g, ch, "@D[@gPass       @D: @w{:<30}@D]@n\r\n", a.pass_)
    elif char_get_admlevel(ch) > 0:
        send_to_char(g, ch, "@D[@gPass       @D: @w{:<30}@D]@n\r\n", "??????????")
    send_to_char(g, ch, "@D[@gTotal Slots@D: @w{:<30d}@D]@n\r\n", a.total)
    send_to_char(g, ch, "@D[@gRP Points  @D: @w{:<30d}@D]@n\r\n", a.rpp)
    if char_get_admlevel(ch) > 0:
        send_to_char(g, ch, "@D[@gRP Bank    @D: @w{:<30d}@D]@n (unused!)\r\n", a.rbank)
        for n in range(1, MAX_ACCOUNT_SLOTS + 1):
            send_to_char(g, ch, "@D[@gCh. Slot {:d} @D: @w{:<30}@D]@n\r\n", n, a.slots[n - 1])
        send_to_char(g, ch, "\n")
        customRead(g, nn(char_get_desc(ch)), 1, name)


def reward_offline_user(g: GameWorld, name: str, amt: int) -> None:
    """Adds amt RPP to the file of an account no one is logged in to, unless it would go below 0."""
    a = account()
    if not load_account(name, a):
        return
    canceled = amt != 0 and a.rpp + amt < 0
    if not canceled:
        a.rpp += amt
    if write_account(name, a) and canceled:
        send_to_imm(g, "RPP would be below 0, reward canceled.")
