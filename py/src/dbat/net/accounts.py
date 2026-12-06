"""User accounts, as libs/dbat/src/net/accounts.cpp: loading and saving one, finger, and rewarding one offline."""

from __future__ import annotations

import copy

from dbat.consts import MAX_ACCOUNT_SLOTS, AdminLevel
from dbat.entities import Character
from dbat.net.output import write_to_output
from dbat.storage.players import account_path, create_customs, delete_account, read_account, read_customs, write_account
from dbat.structs import Account, GameWorld
from dbat.systems.player_index import remove_player
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP, str_eq_nocase
lazy from dbat.net.session import GameSession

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


def load_account(name: str, a: Account) -> bool:
    """Reads name's account over a, saying so in the log if its file can't be read."""
    got = read_account(name, a)
    if got is None:
        return False
    if not got:
        mud_log("ERROR: could not load user, {}, from filename, {}.", name, account_path(name) or "")
        return False
    return True


def userLoad(d: GameSession, name: str) -> None:
    load_account(name, d.account)


def save_account(d: GameSession | None) -> None:
    """Writes d's account, its name capitalised and its empty slots "Empty"."""
    if d is None or not d.account.user:
        return
    saved = copy.copy(d.account)
    saved.slots = [slot or "Empty" for slot in d.account.slots]
    saved.user = CAP(saved.user)
    if write_account(d.account.user, saved):
        d.account.user = saved.user


def fingerUser(ch: Character, name: str) -> None:
    """What finger shows of a user account."""
    a = Account()
    got = read_account(name, a)
    if got is None:
        ch.send("That user doesn't exist.\r\n")
        return
    if not got:
        ch.send("That user is bugged! Report to Iovan.\r\n")
        return

    ch.send("@D[@gUsername   @D: @w{:<30}@D]@n\r\n", a.user)
    ch.send("@D[@gEmail      @D: @w{:<30}@D]@n\r\n", a.email)
    if ch.admlevel >= AdminLevel.GREATER_GOD:
        ch.send("@D[@gPass       @D: @w{:<30}@D]@n\r\n", a.password)
    elif ch.admlevel >= AdminLevel.IMMORTAL:
        ch.send("@D[@gPass       @D: @w{:<30}@D]@n\r\n", "??????????")
    ch.send("@D[@gTotal Slots@D: @w{:<30d}@D]@n\r\n", a.total)
    ch.send("@D[@gRP Points  @D: @w{:<30d}@D]@n\r\n", a.rpp)
    if ch.admlevel >= AdminLevel.IMMORTAL:
        ch.send("@D[@gRP Bank    @D: @w{:<30d}@D]@n (unused!)\r\n", a.rbank)
        for n in range(1, MAX_ACCOUNT_SLOTS + 1):
            ch.send("@D[@gCh. Slot {:d} @D: @w{:<30}@D]@n\r\n", n, a.slots[n - 1])
        ch.send("\n")
        if (customs := read_customs(name, True)) is not None:
            nn(nn(ch.desc).character).send(customs)


def reward_offline_user(g: GameWorld, name: str, amt: int) -> None:
    """Adds amt RPP to the file of an account no one is logged in to, unless it would go below 0."""
    a = Account()
    if not load_account(name, a):
        return
    canceled = amt != 0 and a.rpp + amt < 0
    if not canceled:
        a.rpp += amt
    if write_account(name, a) and canceled:
        g.send_to_imm("RPP would be below 0, reward canceled.")


def empty_account_slots_named(d: GameSession, name: str) -> None:
    """Empties every slot holding name (used when a character is deleted or missing)."""
    d.account.slots = ["Empty" if str_eq_nocase(name, slot) else slot for slot in d.account.slots]


def userCreate(d: GameSession) -> None:
    """Writes a new account's file: three slots, all empty, and no RPP."""
    a = d.account
    made = Account(user=a.user, email=a.email, password=a.password, total=3, rpp=0, slots=["Empty"] * 5, level=0,
                   customfile=True, rbank=0)  # fmt: skip
    made.user = CAP(made.user)
    if not write_account(d.account.user, made):
        return
    # quirk: the level and customs written aren't taken; create_customs() then makes the customs file
    d.account.user = made.user
    d.account.total = made.total
    d.account.rpp = made.rpp
    d.account.rbank = made.rbank
    d.account.slots = list(made.slots)
    create_customs(d)


def userDelete(d: GameSession) -> None:
    """Delete A User Account."""
    g = d.world
    if account_path(d.account.user) is None:
        write_to_output(d, "Error. Your user file doesn't even exist!\n")
        return
    for slot in d.account.slots:
        if not str_eq_nocase(slot, "Empty"):
            player_i = g.player_index(slot)
            if player_i >= 0:
                remove_player(g, player_i)
    delete_account(d.account.user)


def userRead(d: GameSession) -> None:
    """The account menu."""
    write_to_output(d, "                 @RUser Menu@n\n")
    write_to_output(d, "@D=============================================@n\r\n")
    write_to_output(d, str_format("@D|@gUser Account  @D: @w{:<27}@D|@n\n", d.account.user))
    write_to_output(d, str_format("@D|@gEmail Address @D: @w{:<27}@D|@n\n", d.account.email))
    write_to_output(d, str_format("@D|@gMax Characters@D: @w{:<27d}@D|@n\n", d.account.total))
    write_to_output(d, str_format("@D|@gRP Points     @D: @w{:<27d}@D|@n\n", d.account.rpp))
    write_to_output(d, "@D=============================================@n\r\n\r\n")
    write_to_output(d, "      @D[@y----@YSelect A Character Slot@y----@D]@n\n")
    for n in range(1, MAX_ACCOUNT_SLOTS + 1):
        if n <= 3 or d.account.total >= n:
            write_to_output(d, str_format("                @B(@W{:d}@B) @C{}@n\n", n, d.account.slots[n - 1]))
    write_to_output(d, "\n")
    write_to_output(d, "      @D[@y---- @YSelect Another Option @y----@D]@n\n")
    write_to_output(d, "                @B(@WB@B) @CBuy New C. Slot @D(@R15 RPP@D)@n\n")
    write_to_output(d, "                @B(@WC@B) @CUser's Customs\n")
    write_to_output(d, "                @B(@WD@B) @RDelete User@n\n")
    write_to_output(d, "                @B(@WE@B) @CEmail@n\n")
    write_to_output(d, "                @B(@WP@B) @CNew Password@n\n")
    write_to_output(d, "                @B(@WQ@B) @CQuit@n\n")
    write_to_output(d, "\r\nMake your choice: \n")
