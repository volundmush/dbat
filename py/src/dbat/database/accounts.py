"""The accounts in the database: the AccountStore (net/accounts.py) a server has."""

from __future__ import annotations

from sqlalchemy import Connection, Engine, delete, exists, func, insert, select, update
from sqlalchemy.exc import SQLAlchemyError

from dbat.database.tables import account_customs, account_slots, accounts, refresh_tokens
from dbat.net.accounts import MAX_REFRESH_TOKENS, Account
from dbat.net.passwords import Argon2Passwords
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP

__all__ = ["SqlAccounts", "add_account", "find_account"]

_AT = "<AT>"  # an email's @ in the game, where an @ begins a colour code


def _slots(connection: Connection, id_: int) -> dict[int, str]:
    rows = connection.execute(
        select(account_slots.c.slot, account_slots.c.character).where(account_slots.c.account_id == id_)
    )
    return {slot: character for slot, character in rows}


def _used_slots(account: Account) -> dict[int, str]:
    return {n: name for n, name in enumerate(account.slots, 1) if name and name.lower() != "empty"}


def _add_slots(connection: Connection, id_: int, slots: dict[int, str]) -> None:
    if slots:
        rows = [{"account_id": id_, "slot": slot, "character": name} for slot, name in slots.items()]
        connection.execute(insert(account_slots), rows)


def add_account(connection: Connection, account: Account) -> int:
    """A new account as it is; its id."""
    made = connection.execute(
        insert(accounts).values(
            key=account.user.lower(),
            name=CAP(account.user),
            email=account.email.replace(_AT, "@"),
            password_hash=account.password,
            password_any_case=account.password_any_case,
            total=account.total,
            rpp=account.rpp,
            level=account.level,
            rbank=account.rbank,
        )
    ).inserted_primary_key
    assert made is not None
    id_: int = made[0]
    _add_slots(connection, id_, _used_slots(account))
    return id_


def find_account(connection: Connection, name: str) -> Account | None:
    row = connection.execute(select(accounts).where(accounts.c.key == name.lower())).first()
    if row is None:
        return None
    found = Account(
        row.name,
        row.email.replace("@", _AT),
        row.password_hash,
        row.password_any_case,
        total=row.total,
        rpp=row.rpp,
        level=row.level,
        rbank=row.rbank,
    )
    slots = _slots(connection, row.id)
    found.slots = [slots.get(n, "Empty") for n in range(1, len(found.slots) + 1)]
    return found


class SqlAccounts:
    """A write that fails is logged, and the game goes on, as it does when a file can't be written."""

    __slots__ = ("_engine", "passwords")

    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self.passwords = Argon2Passwords()

    def close(self) -> None:
        """The last connection closed, SQLite brings everything into the one file."""
        self._engine.dispose()

    def count(self) -> int:
        with self._engine.begin() as connection:
            return connection.execute(select(func.count()).select_from(accounts)).scalar_one()

    def exists(self, name: str) -> bool:
        with self._engine.begin() as connection:
            return bool(connection.execute(select(exists().where(accounts.c.key == name.lower()))).scalar())

    def find(self, name: str) -> Account | None:
        with self._engine.begin() as connection:
            return find_account(connection, name)

    def create(self, name: str, email: str, password: str) -> Account | None:
        made = Account(CAP(name), email, password, total=3, slots=["Empty"] * 5)
        try:
            with self._engine.begin() as connection:
                add_account(connection, made)
        except SQLAlchemyError as e:
            _log_failure("make", name, e)
            return None
        return made

    def save(self, account: Account) -> None:
        if not account.user:
            return
        key = account.user.lower()
        now = (account.total, account.rpp, account.level, account.rbank)
        slots = _used_slots(account)
        a = accounts.c
        try:
            with self._engine.begin() as connection:
                row = connection.execute(select(a.id, a.total, a.rpp, a.level, a.rbank).where(a.key == key)).first()
                if row is None:  # deleted, while it was in use
                    return
                id_, *before = row
                if (*before,) != now:
                    values = dict(zip(("total", "rpp", "level", "rbank"), now, strict=True))
                    connection.execute(update(accounts).where(a.id == id_).values(values))
                if _slots(connection, id_) != slots:
                    connection.execute(delete(account_slots).where(account_slots.c.account_id == id_))
                    _add_slots(connection, id_, slots)
        except SQLAlchemyError as e:
            _log_failure("save", account.user, e)

    def set_email(self, account: Account, email: str) -> None:
        account.email = email
        self._set(account, email=email.replace(_AT, "@"))

    def set_password(self, account: Account, password: str) -> None:
        """(Its refresh tokens end: whoever has one must log in again, with the new password.)"""
        account.password, account.password_any_case = password, False
        self._set(account, password_hash=password, password_any_case=False)

    def _set(self, account: Account, **values: object) -> None:
        its = accounts.c.key == account.user.lower()
        try:
            with self._engine.begin() as connection:
                connection.execute(update(accounts).where(its).values(values))
                if "password_hash" in values:
                    owner = select(accounts.c.id).where(its).scalar_subquery()
                    connection.execute(delete(refresh_tokens).where(refresh_tokens.c.account_id == owner))
        except SQLAlchemyError as e:
            _log_failure("save", account.user, e)

    def delete(self, name: str) -> bool:
        """(With its slots, customs and refresh tokens.)"""
        if not name:
            return False
        try:
            with self._engine.begin() as connection:
                connection.execute(delete(accounts).where(accounts.c.key == name.lower()))
        except SQLAlchemyError as e:
            _log_failure("delete", name, e)
        return True

    # ---- refresh tokens ----

    def add_refresh_token(self, name: str, token_hash: str, expires: int) -> None:
        t = refresh_tokens.c
        with self._engine.begin() as connection:
            id_ = connection.execute(select(accounts.c.id).where(accounts.c.key == name.lower())).scalar()
            if id_ is None:
                return
            connection.execute(insert(refresh_tokens).values(account_id=id_, token_hash=token_hash, expires=expires))
            newest = select(t.id).where(t.account_id == id_).order_by(t.id.desc()).limit(MAX_REFRESH_TOKENS)
            connection.execute(delete(refresh_tokens).where(t.account_id == id_, t.id.not_in(newest)))

    def refresh_token_owner(self, token_hash: str, now: int) -> str | None:
        t = refresh_tokens.c
        with self._engine.begin() as connection:
            wanted = select(accounts.c.name).join(refresh_tokens).where(t.token_hash == token_hash, t.expires > now)
            return connection.execute(wanted).scalar()

    def end_refresh_token(self, token_hash: str) -> None:
        with self._engine.begin() as connection:
            connection.execute(delete(refresh_tokens).where(refresh_tokens.c.token_hash == token_hash))

    # ---- customs ----

    def prepare_customs(self, account: Account) -> None:
        """(Nothing: a custom is a row.)"""

    def customs(self, name: str) -> list[str] | None:
        c = account_customs.c
        wanted = select(c.short_description).join(accounts).where(accounts.c.key == name.lower()).order_by(c.id)
        with self._engine.begin() as connection:
            return list(connection.execute(wanted).scalars())

    def add_custom(self, name: str, short_description: str) -> None:
        try:
            with self._engine.begin() as connection:
                id_ = connection.execute(select(accounts.c.id).where(accounts.c.key == name.lower())).scalar()
                if id_ is not None:
                    connection.execute(
                        insert(account_customs).values(account_id=id_, short_description=short_description)
                    )
        except SQLAlchemyError as e:
            _log_failure("save a custom of", name, e)


def _log_failure(doing: str, name: str, problem: SQLAlchemyError) -> None:
    mud_log(f"SYSERR: could not {doing} the account {name}: {problem.__cause__ or problem}")
