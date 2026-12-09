"""User accounts, as libs/dbat/src/net/accounts.cpp: finger, and rewarding one offline. (Loading, saving, creating and
deleting one are Account's own; the account menu is login.py's.)"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from dbat.consts import MAX_ACCOUNT_SLOTS, AdminLevel
from dbat.entities import Character
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP
lazy from dbat.storage.players import read_account, read_customs, write_account

__all__ = ["Account", "finger_account", "reward_offline_user"]


@dataclass(slots=True, eq=False)
class Account:
    """A user account: its name, email and password, its character slots, and its RPP (dbat/account.hpp)."""

    user: str = ""
    email: str = ""
    password: str = ""
    total: int = 0
    rpp: int = 0
    slots: list[str] = field(default_factory=lambda: [""] * 5)
    level: int = 0
    customfile: bool = False
    rbank: int = 0

    def set_empty(self) -> None:
        """What a session holds before it has logged in to an account."""
        self.user = "Empty"
        self.password = "Empty"
        self.email = "Empty"
        self.slots = ["Empty"] * len(self.slots)

    def load(self, name: str) -> bool:
        """name's account file read over this one; False if there's none, or it can't be read (which is logged)."""
        from dbat.storage.players import account_path, read_account

        got = read_account(name, self)
        if got is None:
            return False
        if not got:
            mud_log("ERROR: could not load user, {}, from filename, {}.", name, account_path(name) or "")
            return False
        return True

    def save(self) -> None:
        """Writes the account (none without a name), its name capitalised and its empty slots "Empty"; the name is
        capitalised here too once it's written."""
        from dbat.storage.players import write_account

        if not self.user:
            return
        saved = copy.copy(self)
        saved.slots = [slot or "Empty" for slot in self.slots]
        saved.user = CAP(saved.user)
        if write_account(self.user, saved):
            self.user = saved.user

    def create(self) -> bool:
        """Writes a new account's file, with three slots, all empty, and no RPP, and takes those; False if it
        couldn't be written."""
        from dbat.storage.players import write_account

        made = Account(user=CAP(self.user), email=self.email, password=self.password, total=3, rpp=0,
                       slots=["Empty"] * 5, level=0, customfile=False, rbank=0)  # fmt: skip
        if not write_account(self.user, made):
            return False
        # (no customs file yet: entering the game first makes one)
        self.user = made.user
        self.total = made.total
        self.rpp = made.rpp
        self.rbank = made.rbank
        self.slots = list(made.slots)
        self.level = made.level
        self.customfile = made.customfile
        return True

    def delete(self, g: GameWorld) -> bool:
        """Removes the account's file and its characters from the player index; False if it has no file."""
        from dbat.storage.players import account_path, delete_account
        from dbat.systems.player_index import remove_player

        if account_path(self.user) is None:
            return False
        for slot in self.slots:
            if slot.lower() != "empty":
                player_i = g.player_index(slot)
                if player_i >= 0:
                    remove_player(g, player_i)
        delete_account(self.user)
        return True

    def empty_slots_named(self, name: str) -> None:
        """Empties every slot holding name (a character deleted or missing)."""
        self.slots = ["Empty" if name.lower() == slot.lower() else slot for slot in self.slots]


def finger_account(ch: Character, name: str) -> None:
    """What finger shows of a user account."""
    a = Account()
    got = read_account(name, a)
    if got is None:
        ch.send("That user doesn't exist.\r\n")
        return
    if not got:
        ch.send("That user's account file can't be read.\r\n")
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
