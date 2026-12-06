"""User accounts, as libs/dbat/src/net/accounts.cpp: finger, and rewarding one offline. (Loading, saving, creating and
deleting one are Account's own; the account menu is login.py's.)"""

from __future__ import annotations

from dbat.consts import MAX_ACCOUNT_SLOTS, AdminLevel
from dbat.entities import Character
from dbat.storage.players import read_account, read_customs, write_account
from dbat.structs import Account, GameWorld
from dbat.util.asserts import nn

__all__ = ["finger_account", "reward_offline_user"]


def finger_account(ch: Character, name: str) -> None:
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
    if not a.load(name):
        return
    canceled = amt != 0 and a.rpp + amt < 0
    if not canceled:
        a.rpp += amt
    if write_account(name, a) and canceled:
        g.send_to_imm("RPP would be below 0, reward canceled.")
