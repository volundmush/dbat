"""Brings the accounts kept in files (user/*/*.usr, and the customs beside them, *.cus) into the database, once, before
the server first runs with one:

    python -m dbat.import_accounts DATA_DIR [--database FILE]

The database is dbat.sqlite3 in DATA_DIR, or the one the settings name (dbat/settings.py), or --database's. All the
accounts go in, or none; and each is read back and compared with its file. The passwords are hashed, and go on being
right in any case, as they were.

The files are left as they are. To do it again, delete the database (with the -wal and -shm files beside it, if there
are any) and run this again; it won't add to a database that has accounts. Shut the game down first."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import func, insert, select
from sqlalchemy.exc import SQLAlchemyError

from dbat.database.accounts import add_account, find_account
from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
from dbat.database.tables import account_customs, accounts
from dbat.legacy import accounts as legacy
from dbat.net.accounts import CUSTOMS_HEADING, Account
from dbat.net.passwords import Argon2Passwords
from dbat.settings import SettingsError, load_settings
from dbat.storage import files

__all__ = ["ImportFailed", "ImportReport", "import_accounts", "main", "read_accounts"]


class ImportFailed(Exception):
    """Why nothing was imported."""


@dataclass(slots=True)
class ImportReport:
    accounts: int = 0
    customs: int = 0
    left_out: list[str] = field(default_factory=list[str])  # customs files, and why


def _read_account(path: Path) -> Account:
    a = Account()
    a.set_empty()
    legacy.loads(files.read(path), a)
    a.slots = [slot or "Empty" for slot in a.slots]
    if a.user.lower() != path.stem:
        raise ImportFailed(f"{path} is the account of someone else by its first line")
    try:
        "\n".join((a.user, a.email, a.password, *a.slots)).encode()
    except UnicodeEncodeError:
        raise ImportFailed(f"{path} isn't text") from None
    return a


def _read_customs(path: Path) -> list[str] | None:
    """The customs in the file at path; None if it isn't a customs file."""
    lines = legacy.customs(files.open_text(str(path)))
    if lines[:1] != [CUSTOMS_HEADING]:
        return None
    try:
        "\n".join(lines).encode()
    except UnicodeEncodeError:
        return None
    return lines[1:]


def _same(a: Account, b: Account) -> bool:
    def fields(x: Account) -> tuple[object, ...]:
        slots = ["Empty" if slot.lower() == "empty" else slot for slot in x.slots]
        email = x.email.replace("<AT>", "@")
        return (x.user.lower(), email, x.password, x.password_any_case, x.total, x.rpp, slots, x.level, x.rbank)

    return fields(a) == fields(b)


def read_accounts(data_dir: Path) -> list[Account]:
    """The accounts of data_dir's user folder, as their files have them (passwords as the files keep them): ImportFailed
    if there are none, or one can't be read."""
    if not (data_dir / "user").is_dir():
        raise ImportFailed(f"{data_dir} isn't a data folder: it has no user folder")
    found = [_read_account(path) for path in sorted(data_dir.glob("user/*/*.usr"))]
    if not found:
        raise ImportFailed(f"there are no account files in {data_dir / 'user'}")
    if len({a.user.lower() for a in found}) != len(found):
        raise ImportFailed("two files are the same account's")
    return found


def import_accounts(
    data_dir: Path, database: Path | None = None, *, passwords: Callable[[str], str] | None = None
) -> ImportReport:
    """(passwords hashes one; a test may have a quicker one.)"""
    found = read_accounts(data_dir)

    report = ImportReport()
    customs: dict[str, list[str]] = {}
    for path in sorted(data_dir.glob("user/*/*.cus")):
        lines = _read_customs(path)
        if lines is None:
            report.left_out.append(f"{path}: not a customs file")
        elif any(a.user.lower() == path.stem for a in found):
            customs[path.stem] = lines
        elif lines:
            report.left_out.append(f"{path}: no such account")

    # each $ typed at the menus came in as two (net/input.py)
    hashed = passwords or Argon2Passwords().kept_for_any_case
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for a, kept in zip(found, pool.map(hashed, [a.password.replace("$$", "$") for a in found]), strict=True):
            a.password, a.password_any_case = kept, True

    engine = open_database(str(database or data_dir / DATABASE_FILE))
    try:
        with engine.begin() as connection:
            if connection.execute(select(func.count()).select_from(accounts)).scalar_one():
                raise ImportFailed("the database already has accounts")
            for a in found:
                id_ = add_account(connection, a)
                bought = customs.get(a.user.lower(), [])
                if bought:
                    rows = [{"account_id": id_, "short_description": text} for text in bought]
                    connection.execute(insert(account_customs), rows)
                back = find_account(connection, a.user)
                c = account_customs.c
                kept = connection.execute(select(c.short_description).where(c.account_id == id_).order_by(c.id))
                if back is None or not _same(a, back) or list(kept.scalars()) != bought:
                    raise ImportFailed(f"the account {a.user} didn't come back from the database as it is in its file")
                report.accounts += 1
                report.customs += len(bought)
    except SQLAlchemyError as e:
        raise ImportFailed(f"the database refused: {e.__cause__ or e}") from e
    finally:
        engine.dispose()
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.import_accounts", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("--database", type=Path)
    args = parser.parse_args(argv)
    try:
        database = args.database or load_settings().database
        report = import_accounts(args.data_dir, Path(database) if database else None)
    except (ImportFailed, DatabaseError, SettingsError) as e:
        print(f"Nothing was imported: {e}.", file=sys.stderr)
        return 1
    print(f"{report.accounts} accounts imported, with {report.customs} customs.")
    for left in report.left_out:
        print(f"Left out: {left}.")
    print("The .usr files still have everyone's password as it was typed. The server no longer uses them, or the .cus")
    print("files: once you're sure of the database, put them somewhere safe, or delete them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
