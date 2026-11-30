"""User accounts, as libs/dbat/src/net/accounts.cpp: loading and saving one, finger, and rewarding one offline."""

from __future__ import annotations

import contextlib
import copy
import os

from dbat.consts import MAX_ACCOUNT_SLOTS, USER_FILE
from dbat.db.fileop import player_path
from dbat.db.players.accounts import customRead, read_account_file, write_account
from dbat.db.players.index import get_ptable_by_name, remove_player
from dbat.entities import Character
from dbat.entities.accessors import char_get_admlevel, char_get_desc
from dbat.entities.character_utils import send_to_char, send_to_imm
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, account, descriptor_data
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP, str_eq_nocase

__all__ = [
    "empty_account_slots_named",
    "fingerUser",
    "load_account",
    "reward_offline_user",
    "save_account",
    "userCreate",
    "userDelete",
    "userLoad",
    "userRead",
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


def fingerUser(g: GameWorld, ch: Character, name: str) -> None:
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


def empty_account_slots_named(d: descriptor_data, name: str) -> None:
    """Empties every slot holding name (used when a character is deleted or missing)."""
    d.acct.slots = ["Empty" if str_eq_nocase(name, slot) else slot for slot in d.acct.slots]


def userCreate(d: descriptor_data) -> None:
    """Writes a new account's file: three slots, all empty, and no RPP."""
    from dbat.net.nanny import customCreate

    made = account(user=d.acct.user, email=d.acct.email, pass_=d.acct.pass_, total=3, rpp=0, slots=["Empty"] * 5,
                   level=0, customfile=True, rbank=0)  # fmt: skip
    made.user = CAP(made.user)
    if not write_account(d.acct.user, made):
        return
    # quirk: the level and customs written aren't taken; customCreate() then makes the customs file
    d.acct.user = made.user
    d.acct.total = made.total
    d.acct.rpp = made.rpp
    d.acct.rbank = made.rbank
    d.acct.slots = list(made.slots)
    customCreate(d)


def userDelete(g: GameWorld, d: descriptor_data) -> None:
    """Delete A User Account."""
    path = player_path(USER_FILE, d.acct.user)
    if path is None:
        write_to_output(g, d, "Error. Your user file doesn't even exist!\n")
        return
    for slot in d.acct.slots:
        if not str_eq_nocase(slot, "Empty"):
            player_i = get_ptable_by_name(g, slot)
            if player_i >= 0:
                remove_player(g, player_i)
    with contextlib.suppress(OSError):
        os.remove(path)


def userRead(g: GameWorld, d: descriptor_data) -> None:
    """The account menu."""
    write_to_output(g, d, "                 @RUser Menu@n\n")
    write_to_output(g, d, "@D=============================================@n\r\n")
    write_to_output(g, d, str_format("@D|@gUser Account  @D: @w{:<27}@D|@n\n", d.acct.user))
    write_to_output(g, d, str_format("@D|@gEmail Address @D: @w{:<27}@D|@n\n", d.acct.email))
    write_to_output(g, d, str_format("@D|@gMax Characters@D: @w{:<27d}@D|@n\n", d.acct.total))
    write_to_output(g, d, str_format("@D|@gRP Points     @D: @w{:<27d}@D|@n\n", d.acct.rpp))
    write_to_output(g, d, "@D=============================================@n\r\n\r\n")
    write_to_output(g, d, "      @D[@y----@YSelect A Character Slot@y----@D]@n\n")
    for n in range(1, MAX_ACCOUNT_SLOTS + 1):
        if n <= 3 or d.acct.total >= n:
            write_to_output(g, d, str_format("                @B(@W{:d}@B) @C{}@n\n", n, d.acct.slots[n - 1]))
    write_to_output(g, d, "\n")
    write_to_output(g, d, "      @D[@y---- @YSelect Another Option @y----@D]@n\n")
    write_to_output(g, d, "                @B(@WB@B) @CBuy New C. Slot @D(@R15 RPP@D)@n\n")
    write_to_output(g, d, "                @B(@WC@B) @CUser's Customs\n")
    write_to_output(g, d, "                @B(@WD@B) @RDelete User@n\n")
    write_to_output(g, d, "                @B(@WE@B) @CEmail@n\n")
    write_to_output(g, d, "                @B(@WP@B) @CNew Password@n\n")
    write_to_output(g, d, "                @B(@WQ@B) @CQuit@n\n")
    write_to_output(g, d, "\r\nMake your choice: \n")
