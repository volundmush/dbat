"""Sets an account's staff level for the admin panel, from the command line: for the first Implementor, when no account
was given that level at the first boot (from its characters), and for putting one right if no Implementor is left:
    python -m dbat.staff_level DATA_DIR ACCOUNT LEVEL [--database FILE]
LEVEL is a name (builder, implementor...) or a number (0 to 6). The database is dbat.sqlite3 in DATA_DIR, or the one the
settings name (dbat/settings.py), or --database's. The change is recorded in the panel's history as the command line's.
After the first Implementor, change levels in the panel's API (PUT /api/v1/admin/accounts/NAME/level), which checks who
may. The game itself doesn't read this level: characters keep their own."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from dbat.consts import AdminLevel
from dbat.database.accounts import SqlAccounts
from dbat.database.changes import SqlChanges
from dbat.database.engine import DATABASE_FILE, DatabaseError, open_database
from dbat.settings import SettingsError, load_settings

__all__ = ["main", "read_level"]

WHO = "(command line)"  # who the history says made the change


def read_level(text: str) -> AdminLevel | None:
    """A level by its number or name (any case, spaces or underscores alike); None if there's none such."""
    if text.strip().lstrip("-").isdigit():
        try:
            return AdminLevel(int(text))
        except ValueError:
            return None
    name = text.strip().upper().replace(" ", "_")
    return AdminLevel.__members__.get(name)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m dbat.staff_level", description=(__doc__ or "").split(":")[0])
    parser.add_argument("data_dir", type=Path)
    parser.add_argument("account")
    parser.add_argument("level")
    parser.add_argument("--database", type=Path)
    args = parser.parse_args(argv)
    level = read_level(args.level)
    if level is None:
        names = ", ".join(f"{m.name.lower()} ({int(m)})" for m in AdminLevel)
        print(f"There is no level {args.level!r}: it is one of {names}.", file=sys.stderr)
        return 1
    try:
        database = args.database or load_settings().database
        engine = open_database(str(Path(database) if database else args.data_dir / DATABASE_FILE))
    except (DatabaseError, SettingsError) as e:
        print(f"Nothing was changed: {e}.", file=sys.stderr)
        return 1
    try:
        accounts = SqlAccounts(engine)
        account = accounts.find(args.account)
        if account is None:
            print(f"Nothing was changed: there is no account {args.account!r}.", file=sys.stderr)
            return 1
        before = account.superuser_level
        accounts.set_superuser_level(account, level)
        SqlChanges(engine).record(
            WHO, int(time.time()), "account", account.user, "change",
            json.dumps({"superuser_level": None if before is None else int(before)}),
            json.dumps({"superuser_level": int(level)}),
        )  # fmt: skip
    finally:
        engine.dispose()
    was = "not set" if before is None else before.name.lower()
    print(f"{account.user}'s staff level is now {level.name.lower()} ({int(level)}); it was {was}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
