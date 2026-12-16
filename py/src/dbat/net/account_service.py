"""What anyone may do with an account, however they ask: the menus (net/login.py) and the REST API (net/rest.py) go by
the same rules. Each function here touches the game, so it runs in a pass; what it won't do, it raises Refused for."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import MAX_ACCOUNT_SLOTS, MAX_PWD_LENGTH, Ban, PindexFlag
from dbat.net.accounts import Account
from dbat.storage.players import locked_out
from dbat.structs import GameWorld
from dbat.systems.bans import Valid_Name, isbanned
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP
lazy from dbat.net.session import GameSession

__all__ = [
    "CharacterSlot",
    "Refused",
    "account_allowed",
    "character_slots",
    "check_new_account",
    "check_site",
    "email_problem",
    "log_in",
    "make_account",
    "name_free",
    "name_problem",
    "password_problem",
    "password_wrong",
    "play_ticket",
    "playable",
    "ticket_holder",
]

MAX_EMAIL_LENGTH = 64  # as typed; stored with each @ as <AT>, read back into 100 bytes
_WIZLOCK = 101  # circle_restrict: no mortals at all


class Refused(Exception):
    """Something that may not be done: code says which rule, for programs, and text for people."""

    def __init__(self, code: str, text: str) -> None:
        super().__init__(text)
        self.code = code
        self.text = text


# ---- what may be typed ----


def name_problem(g: GameWorld, name: str, asking: GameSession | None) -> str | None:
    """What's wrong with name as an account's, or None. (asking is the session giving it, if one is.)"""
    if not Valid_Name(g, name, asking):
        return "Invalid name."
    if not all(("a" <= c <= "z") or ("A" <= c <= "Z") for c in name):
        return "Letters only: no spaces, numbers or punctuation."
    if len(name) < 3:
        return "Name must at least be 3 characters long"
    if len(name) > 10:
        return "Name must be at most 10 characters long"
    return None


def _one_word(value: str, max_length: int) -> bool:
    """Whether value is one word of what telnet can send, short enough, and not a comment line of the old files."""
    return not value.startswith("*") and len(value) <= max_length and all("!" <= c <= "~" for c in value)


def email_problem(email: str) -> str | None:
    if ".com" not in email and ".net" not in email and ".org" not in email:
        return "Improper email format missing '.com' or '.net' or '.org'."
    if not _one_word(email, MAX_EMAIL_LENGTH):
        return f"Emails can be at most {MAX_EMAIL_LENGTH} characters, with no spaces, and can't start with '*'."
    return None


def password_problem(password: str) -> str | None:
    if len(password) > MAX_PWD_LENGTH:
        return "Password is too long."
    if not _one_word(password, MAX_PWD_LENGTH):
        return "Passwords can't contain spaces or start with '*'."
    return None


# ---- registering and logging in, for a client that isn't a session ----


def check_site(g: GameWorld, host: str) -> None:
    """Refused if host is banned outright."""
    if isbanned(g, host) is Ban.ALL:
        raise Refused("banned", "You have been banned.")


def account_allowed(g: GameWorld, host: str, account: Account) -> None:
    """Refused if account may not be used from host, or not now."""
    check_site(g, host)
    if account.level == 0:
        _check_open(g)


def name_free(g: GameWorld, host: str, name: str) -> bool:
    """Whether a new account may have that name; False if there is one that has. Refused if none may, or not now."""
    check_site(g, host)
    _check_name(g, name)
    if g.accounts.exists(name):
        return False
    _check_open(g)
    return True


def _check_open(g: GameWorld) -> None:
    if g.circle_restrict == _WIZLOCK:
        raise Refused("locked", "The mud is locked for mortals at this time.")


def _check_name(g: GameWorld, name: str) -> None:
    problem = "Invalid name." if name.lower() == "index" else name_problem(g, name, None)
    if problem is not None:
        raise Refused("bad_name", problem.removesuffix(".") + ".")


def check_new_account(g: GameWorld, host: str, name: str, email: str, password: str) -> None:
    """Refused unless an account may be made as asked."""
    check_site(g, host)
    _check_open(g)
    _check_name(g, name)
    if (problem := email_problem(email)) is not None:
        raise Refused("bad_email", problem)
    if (problem := password_problem(password) if password else "The password is empty.") is not None:
        raise Refused("bad_password", problem)
    if g.accounts.exists(name):
        raise Refused("name_taken", "That username is taken.")


def make_account(g: GameWorld, host: str, name: str, email: str, password: str, kept: str) -> Account:
    """The account check_new_account() passed, made (if it still passes), its password as it is to be kept."""
    check_new_account(g, host, name, email, password)
    made = g.accounts.create(name, email.replace("@", "<AT>"), kept)
    if made is None:
        raise Refused("not_saved", "Your account couldn't be saved. Please try again later.")
    g.send_to_imm(f"Username, {made.user}, created from [{host}].")
    return made


def log_in(g: GameWorld, host: str, name: str, kept: str) -> Account | None:
    """The account called name, whose password was right when it was kept as kept; None if it has changed since."""
    account = g.accounts.find(name)
    if account is None or account.password != kept:
        return None
    account_allowed(g, host, account)
    mud_log(f"Username, {account.user}, logged in to the API from [{host}].")
    return account


def password_wrong(g: GameWorld, host: str, name: str) -> None:
    """Says so to the staff. (Not the name, if there's no such account: it may be a password typed in its place.)"""
    if g.accounts.exists(name):
        g.send_to_imm(f"Username, {CAP(name)}, password failure!")
        mud_log(f"{CAP(name)} BAD PASSWORD from [{host}]")
    else:
        mud_log(f"BAD PASSWORD from [{host}], for no account there is")


# ---- characters ----


@dataclass(frozen=True, slots=True)
class CharacterSlot:
    """One of an account's character slots, and what its character is, if it has one."""

    slot: int  # from 1
    name: str | None = None  # None: empty, and so is the rest
    id: int | None = None  # the character's; None if it's missing
    level: int | None = None
    locked_out: bool = False  # for breaking the rules
    in_game: bool = False

    @property
    def missing(self) -> bool:
        """The slot names a character there isn't."""
        return self.name is not None and self.id is None


def character_slots(g: GameWorld, account: Account) -> list[CharacterSlot]:
    """The slots the account may use, as its menu shows them."""
    return [_slot(g, account, n) for n in range(1, MAX_ACCOUNT_SLOTS + 1) if n <= 3 or account.total >= n]


def playable(g: GameWorld, account: Account, id_: int) -> CharacterSlot:
    """The slot of the account's character with that id; Refused if it has none, or may not play it."""
    slot = next((slot for slot in character_slots(g, account) if slot.id == id_), None)
    if slot is None:
        raise Refused("no_such_character", "Your account has no such character.")
    if slot.locked_out:
        raise Refused("locked_out", "That character has been locked out for rule violations. Play another character.")
    return slot


def play_ticket(g: GameWorld, account: Account, character: int | None) -> str:
    """A ticket to play the account's character with that id, or (None) for the account's menu."""
    if character is not None:
        playable(g, account, character)
    return g.tickets.give(account.user, account.password, character, g.now())


def ticket_holder(g: GameWorld, host: str, token: str) -> tuple[Account, str | None]:
    """The account a ticket lets in from host, and the name of the character it is for, if it's for one. The ticket is
    spent. Refused if it's no longer good, or they may not come in."""
    ticket = g.tickets.use(token, g.now())
    account = g.accounts.find(ticket.account) if ticket is not None else None
    if ticket is None or account is None or account.password != ticket.password:
        raise Refused("bad_ticket", "That play ticket has expired, or has been used.")
    account_allowed(g, host, account)
    return account, None if ticket.character is None else playable(g, account, ticket.character).name


def _slot(g: GameWorld, account: Account, n: int) -> CharacterSlot:
    name = account.slots[n - 1]
    if not name or name.lower() == "empty":
        return CharacterSlot(n)
    barred = account.level <= 0 and locked_out(name)
    at = g.player_index(name)
    if at < 0 or PindexFlag.DELETED in g.player_table[at].flags:
        return CharacterSlot(n, name, locked_out=barred)
    entry = g.player_table[at]
    return CharacterSlot(n, name, entry.id, entry.level, barred, g.characters.find(entry.id) is not None)
