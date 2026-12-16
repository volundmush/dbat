"""The accounts kept in files, as the C++ keeps them: user/<bucket>/<name>.usr, and the customs beside them in .cus
(their formats are dbat.legacy.accounts'). The harness plays with these, so that what a journey leaves can be compared
with the references byte for byte."""

from __future__ import annotations

import contextlib
import copy
import os

from dbat.legacy import accounts
from dbat.load_error import LoadError
from dbat.net.accounts import CUSTOMS_HEADING, Account
from dbat.storage import files
from dbat.storage.paths import PlayerFile, player_file
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP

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

    __slots__ = ()

    passwords = PlainPasswords()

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
        return True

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
        return a if self.read_into(name, a) else None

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
        self._write(account.user, account)

    def delete(self, name: str) -> bool:
        """(The customs file stays.)"""
        path = player_file(PlayerFile.ACCOUNT, name)
        if path is None:
            return False
        with contextlib.suppress(OSError):
            os.remove(path)
        return True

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
