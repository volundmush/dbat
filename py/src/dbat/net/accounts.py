"""User accounts, as libs/dbat/src/net/accounts.cpp: so far loading and saving one."""

from __future__ import annotations

import copy

from dbat.consts import USER_FILE
from dbat.db.fileop import player_path
from dbat.db.players.accounts import read_account_file, write_account
from dbat.structs import account, descriptor_data
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP

__all__ = ["load_account", "save_account", "userLoad"]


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
