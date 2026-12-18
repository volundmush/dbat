"""User accounts, as libs/dbat/src/net/accounts.cpp: an account, the store every account is kept in (GameWorld.
accounts), finger, rewarding an account no one is logged in to, and deleting one. (The account menu is login.py's.)

A session has its own copy of its account (GameSession.account), and saves it as the game changes it; save() leaves the
email and the password alone, as another session, or another client, may have changed them since."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from dbat.consts import MAX_ACCOUNT_SLOTS, AdminLevel
from dbat.entities import Character
from dbat.net.passwords import Passwords
from dbat.structs import GameWorld
from dbat.util.asserts import nn
lazy from dbat.systems.player_index import remove_player

__all__ = [
    "CUSTOMS_HEADING",
    "MAX_REFRESH_TOKENS",
    "Account",
    "AccountStore",
    "ResumePoint",
    "customs_shown",
    "delete_account",
    "finger_account",
    "reward_offline_user",
]

MAX_REFRESH_TOKENS = 20
CUSTOMS_HEADING = "@D--@RUser @GC@gustom@Gs@D--@n"


@dataclass(slots=True, eq=False)
class Account:
    """A user account: its name, email and password, its character slots, and its RPP (dbat/account.hpp)."""

    user: str = ""
    email: str = ""
    password: str = ""  # as its store keeps it (passwords.kept())
    password_any_case: bool = False  # one from before they were hashed: its case doesn't count
    total: int = 0
    rpp: int = 0
    slots: list[str] = field(default_factory=lambda: [""] * 5)
    level: int = 0
    customfile: bool = False  # whether its customs file has been made: the file store's own
    rbank: int = 0
    superuser_level: AdminLevel | None = None  # what the admin panel lets it do (net/staff.py); None: not set yet

    def set_empty(self) -> None:
        """What a session holds before it has logged in to an account."""
        self.user = "Empty"
        self.password = "Empty"
        self.email = "Empty"
        self.slots = ["Empty"] * len(self.slots)

    def empty_slots_named(self, name: str) -> None:
        """Empties every slot holding name (a character deleted or missing)."""
        self.slots = ["Empty" if name.lower() == slot.lower() else slot for slot in self.slots]


@dataclass(frozen=True, slots=True)
class ResumePoint:
    """Where a session is, for whoever takes it up again (net/resume.py)."""

    account: str = ""  # its name
    character: int | None = None  # who is being played, by id; None: the account is at its menus
    place: str | None = None  # where they are, as str() writes a Location: "#R300", "#A2:59:399:2"
    editing: bool = False  # they are writing or editing something, which will be lost


class AccountStore(Protocol):
    """Where the accounts are kept. A name is an account's in any case."""

    @property
    def passwords(self) -> Passwords: ...

    def exists(self, name: str) -> bool: ...

    def find(self, name: str) -> Account | None:
        """A copy of the account called name."""
        ...

    def create(self, name: str, email: str, password: str) -> Account | None:
        """A new account, with three slots, all empty, and no RPP, its password as passwords.kept() gives it; None,
        logged, if it couldn't be made."""
        ...

    def save(self, account: Account) -> None:
        """What the game changes of an account (none without a name): its slots, how many it has, its RPP, its level
        and its RP bank. Its name is capitalised here too."""
        ...

    def set_email(self, account: Account, email: str) -> None: ...

    def set_password(self, account: Account, password: str) -> None:
        """(As passwords.kept() gives it.)"""
        ...

    def set_superuser_level(self, account: Account, level: AdminLevel) -> None:
        """(Only the admin panel reads it, and nothing else writes it.)"""
        ...

    def without_superuser_level(self) -> list[Account]:
        """Copies of the accounts whose superuser_level isn't set yet."""
        ...

    def delete(self, name: str) -> bool:
        """False if there can't be one by that name."""
        ...

    def add_refresh_token(self, name: str, token_hash: str, expires: int) -> None:
        """A refresh token (net/rest.py) for the account called name, by its hash, good until expires. An account has
        its newest MAX_REFRESH_TOKENS, and they end when its password is changed. (These three raise what goes
        wrong.)"""
        ...

    def refresh_token_owner(self, token_hash: str, now: int) -> str | None:
        """The name of the account whose token it is, if it is still good."""
        ...

    def end_refresh_token(self, token_hash: str) -> None: ...

    def add_resume_token(self, token_hash: str, point: ResumePoint) -> None:
        """A token (net/resume.py), by its hash, for a session there is at point. It doesn't expire while the session
        is there. They end when the account's password is changed. (Only use_resume_token() raises what goes
        wrong.)"""
        ...

    def move_resume_token(self, token_hash: str, point: ResumePoint) -> None: ...

    def expire_resume_token(self, token_hash: str, expires: int) -> None: ...

    def end_resume_token(self, token_hash: str) -> None: ...

    def end_resume_tokens(self, name: str) -> None:
        """All of the account called name's."""
        ...

    def start_resume_clock(self, now: int, expires: int, here: set[str]) -> None:
        """Those that had no end have one, but for those here; those past theirs are thrown away."""
        ...

    def use_resume_token(self, token_hash: str, now: int) -> ResumePoint | None:
        """What it takes up, if it is still good. It is spent."""
        ...

    def prepare_customs(self, account: Account) -> None:
        """Whatever the store needs made before an account's first custom, as its player enters the game."""
        ...

    def customs(self, name: str) -> list[str] | None:
        """The custom equipment the account called name has bought, oldest first; None, logged, if it can't be read."""
        ...

    def add_custom(self, name: str, short_description: str) -> None: ...


def customs_shown(g: GameWorld, name: str) -> str | None:
    """The customs of the account called name, under their heading, a line each; None if they can't be read."""
    customs = g.accounts.customs(name)
    return None if customs is None else "".join(f"{line}\n" for line in (CUSTOMS_HEADING, *customs))


def delete_account(g: GameWorld, account: Account) -> bool:
    """Deletes an account, and its characters from the player index; False if it can't be there to delete."""
    if not account.user:
        return False
    for slot in account.slots:
        if slot.lower() != "empty":
            player_i = g.player_index(slot)
            if player_i >= 0:
                remove_player(g, player_i)
    return g.accounts.delete(account.user)


def finger_account(ch: Character, name: str) -> None:
    """What finger shows of a user account."""
    a = ch.world.accounts.find(name)
    if a is None:
        ch.send("That user doesn't exist.\r\n")
        return

    ch.send(f"@D[@gUsername   @D: @w{a.user:<30}@D]@n\r\n")
    ch.send(f"@D[@gEmail      @D: @w{a.email:<30}@D]@n\r\n")
    ch.send(f"@D[@gTotal Slots@D: @w{a.total:<30}@D]@n\r\n")
    ch.send(f"@D[@gRP Points  @D: @w{a.rpp:<30}@D]@n\r\n")
    if ch.admlevel >= AdminLevel.IMMORTAL:
        for n in range(1, MAX_ACCOUNT_SLOTS + 1):
            ch.send(f"@D[@gCh. Slot {n} @D: @w{a.slots[n - 1]:<30}@D]@n\r\n")
        ch.send("\n")
        if (customs := customs_shown(ch.world, name)) is not None:
            nn(nn(ch.desc).character).send(customs)


def reward_offline_user(g: GameWorld, name: str, amt: int) -> None:
    """Adds amt RPP to an account no one is logged in to, unless it would go below 0."""
    a = g.accounts.find(name)
    if a is None:
        return
    if amt != 0 and a.rpp + amt < 0:
        g.send_to_imm("RPP would be below 0, reward canceled.")
        return
    a.rpp += amt
    g.accounts.save(a)
