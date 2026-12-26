"""The accounts kept in files, as the C++ keeps them: user/<bucket>/<name>.usr, and the customs beside them in .cus
(their formats are dbat.legacy.accounts'). The harness plays with these, so that what a journey leaves can be compared
with the references byte for byte. Given the game's database, each is a row in its accounts table too (without its
password), kept as its file is: a player is their account's there, by a foreign key (dbat.database.state)."""

from __future__ import annotations

import contextlib
import copy
import os
from pathlib import Path
from typing import TYPE_CHECKING

from dbat.consts import AdminLevel
from dbat.legacy import accounts
from dbat.load_error import LoadError
from dbat.net.accounts import CUSTOMS_HEADING, MAX_REFRESH_TOKENS, Account, ResumePoint
from dbat.storage import files
from dbat.storage.paths import PlayerFile, player_file
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP

if TYPE_CHECKING:
    from sqlalchemy import Engine

__all__ = ["FileAccounts", "PlainPasswords"]


class PlainPasswords:
    """Passwords kept as they were typed, in any case, as the C++ has them."""

    __slots__ = ()

    def kept(self, password: str) -> str:
        return password

    def match(self, kept: str, typed: str, any_case: bool) -> bool:
        return kept.lower() == typed.lower()


class FileAccounts:
    """dbat.net.accounts.AccountStore, in the current directory's files."""

    __slots__ = ("_levels", "_refresh_tokens", "_resume_tokens", "_rows")

    passwords = PlainPasswords()

    def __init__(self, rows: Engine | None = None) -> None:
        self._rows = rows  # the database whose accounts table has a row for each
        self._refresh_tokens: dict[str, tuple[str, int]] = {}  # (the files have no place for them)
        self._resume_tokens: dict[str, tuple[ResumePoint, int | None]] = {}
        self._levels: dict[str, AdminLevel] = {}  # superuser levels, by the name in lower case (nor for these)

    def _read(self, name: str) -> str | None:
        path = player_file(PlayerFile.ACCOUNT, name)
        if path is None:
            return None
        try:
            return files.read(path)
        except OSError:
            return None

    def _write(self, name: str, a: Account) -> bool:
        """a into name's file, its name capitalised and its empty slots "Empty"; False, and logged, if it couldn't."""
        path = player_file(PlayerFile.ACCOUNT, name)
        if path is None:
            return False
        saved = copy.copy(a)
        saved.slots = [slot or "Empty" for slot in a.slots]
        saved.user = CAP(a.user)
        if not files.replace(path, accounts.dumps(saved), True):
            mud_log(f"ERROR: could not save user, {name}, to filename, {path}.")
            return False
        a.user = saved.user
        self._keep_row(saved)
        return True

    def _keep_row(self, a: Account) -> None:
        if self._rows is None:
            return
        from sqlalchemy.dialects.sqlite import insert as upsert

        from dbat.database.tables import accounts as table

        row = {"key": a.user.lower(), "name": a.user, "email": a.email, "password_hash": "", "password_any_case": False,
               "total": a.total, "rpp": a.rpp, "level": a.level, "rbank": a.rbank}  # fmt: skip
        from sqlalchemy import delete, insert, select

        from dbat.database.tables import account_slots

        with self._rows.begin() as connection:
            made = upsert(table).values(row)
            connection.execute(made.on_conflict_do_update(index_elements=["key"], set_=row))
            id_ = connection.execute(select(table.c.id).where(table.c.key == row["key"])).scalar_one()
            connection.execute(delete(account_slots).where(account_slots.c.account_id == id_))
            slots = [{"account_id": id_, "slot": n, "character": name} for n, name in enumerate(a.slots, 1)
                     if name and name.lower() != "empty"]  # fmt: skip
            if slots:
                connection.execute(insert(account_slots), slots)

    def keep_rows_in(self, rows: Engine) -> None:
        """Their rows kept in rows from now on (a forked case's own database)."""
        self._rows = rows

    def keep_rows(self) -> None:
        """A row for each account file there is (the fixture's, before its players are put in the database)."""
        for path in sorted(Path("user").glob("*/*.usr")):
            if (a := self.find(path.stem)) is not None:
                self._keep_row(a)

    def exists(self, name: str) -> bool:
        return self._read(name) is not None

    def read_into(self, name: str, a: Account) -> bool:
        """name's file read over a, which keeps what a file that ends early doesn't have."""
        text = self._read(name)
        if text is None:
            return False
        accounts.loads(text, a)
        return True

    def find(self, name: str) -> Account | None:
        a = Account()
        a.set_empty()
        if not self.read_into(name, a):
            return None
        a.superuser_level = self._levels.get(name.lower())
        return a

    def set_superuser_level(self, account: Account, level: AdminLevel) -> None:
        account.superuser_level = self._levels[account.user.lower()] = level

    def without_superuser_level(self) -> list[Account]:
        names = sorted(path.stem for path in Path("user").glob("*/*.usr"))
        return [a for name in names if name.lower() not in self._levels and (a := self.find(name)) is not None]

    def create(self, name: str, email: str, password: str) -> Account | None:
        made = Account(CAP(name), email, password, total=3, slots=["Empty"] * 5)
        if not self._write(name, made):
            return None
        self._make_customs(made)  # (the account's file says so from its next save)
        return made

    def save(self, account: Account) -> None:
        if not account.user:
            return
        kept = Account()
        saved = copy.copy(account)
        if self.read_into(account.user, kept):
            saved.email, saved.password = kept.email, kept.password
        if self._write(account.user, saved):
            account.user = saved.user

    def set_email(self, account: Account, email: str) -> None:
        account.email = email
        self._write(account.user, account)

    def set_password(self, account: Account, password: str) -> None:
        account.password = password
        self._end_refresh_tokens(account.user, 0)
        self.end_resume_tokens(account.user)
        self._write(account.user, account)

    def delete(self, name: str) -> bool:
        """(The customs file stays.)"""
        path = player_file(PlayerFile.ACCOUNT, name)
        if path is None:
            return False
        self._end_refresh_tokens(name, 0)
        self.end_resume_tokens(name)
        self._levels.pop(name.lower(), None)
        with contextlib.suppress(OSError):
            os.remove(path)
        if self._rows is not None:
            from sqlalchemy import delete

            from dbat.database.tables import accounts as table

            with self._rows.begin() as connection:
                connection.execute(delete(table).where(table.c.key == name.lower()))
        return True

    # ---- refresh tokens ----

    def _end_refresh_tokens(self, name: str, keep: int) -> None:
        """Ends name's, but for the newest, as many as keep."""
        its = [token for token, (owner, _) in self._refresh_tokens.items() if owner.lower() == name.lower()]
        for token in its[: max(0, len(its) - keep)]:
            del self._refresh_tokens[token]

    def add_refresh_token(self, name: str, token_hash: str, expires: int) -> None:
        self._refresh_tokens[token_hash] = (CAP(name), expires)
        self._end_refresh_tokens(name, MAX_REFRESH_TOKENS)

    def refresh_token_owner(self, token_hash: str, now: int) -> str | None:
        owner, expires = self._refresh_tokens.get(token_hash, ("", 0))
        return owner if expires > now else None

    def end_refresh_token(self, token_hash: str) -> None:
        self._refresh_tokens.pop(token_hash, None)

    # ---- resume tokens ----

    def add_resume_token(self, token_hash: str, point: ResumePoint) -> None:
        self._resume_tokens[token_hash] = (point, None)

    def move_resume_token(self, token_hash: str, point: ResumePoint) -> None:
        if token_hash in self._resume_tokens:
            self._resume_tokens[token_hash] = (point, self._resume_tokens[token_hash][1])

    def expire_resume_token(self, token_hash: str, expires: int) -> None:
        if token_hash in self._resume_tokens:
            self._resume_tokens[token_hash] = (self._resume_tokens[token_hash][0], expires)

    def end_resume_token(self, token_hash: str) -> None:
        self._resume_tokens.pop(token_hash, None)

    def end_resume_tokens(self, name: str) -> None:
        for token, (point, _) in list(self._resume_tokens.items()):
            if point.account.lower() == name.lower():
                del self._resume_tokens[token]

    def start_resume_clock(self, now: int, expires: int, here: set[str]) -> None:
        for token, (point, ends) in list(self._resume_tokens.items()):
            if ends is not None and ends <= now:
                del self._resume_tokens[token]
            elif ends is None and token not in here:
                self._resume_tokens[token] = (point, expires)

    def use_resume_token(self, token_hash: str, now: int) -> ResumePoint | None:
        point, ends = self._resume_tokens.pop(token_hash, (None, None))
        return point if ends is None or ends > now else None

    # ---- customs ----

    def _make_customs(self, account: Account) -> None:
        path = player_file(PlayerFile.CUSTOMS, account.user)
        if path is None:
            return
        account.customfile = True
        if not files.replace(path, f"{CUSTOMS_HEADING}\n", True):
            mud_log("ERROR: could not create custom file.")

    def prepare_customs(self, account: Account) -> None:
        if not account.customfile:
            self._make_customs(account)
            self.save(account)

    def customs(self, name: str) -> list[str] | None:
        path = player_file(PlayerFile.CUSTOMS, name)
        if path is None:
            mud_log("ERROR: Custom unable to be read from user file!")
            return None
        try:
            lines = accounts.customs(files.open_text(path))
        except LoadError:
            mud_log("ERROR: Custom file unable to be read!")
            return None
        return lines[1:] if lines[:1] == [CUSTOMS_HEADING] else lines

    def add_custom(self, name: str, short_description: str) -> None:
        """(Without the lines that repeat the one before, which go as the file is rewritten.)"""
        path = player_file(PlayerFile.CUSTOMS, name)
        if path is None:
            mud_log("ERROR: Custom unable to be saved to user file!")
            return
        try:
            reader = files.open_text(path)
        except LoadError:
            reader = None
        files.replace(path, accounts.customs_with(reader, short_description), True)
