"""The accounts in the database: the AccountStore (net/accounts.py) a server has."""

from __future__ import annotations

from sqlalchemy import Connection, Engine, Executable, delete, exists, func, insert, select, update
from sqlalchemy.exc import SQLAlchemyError

from dbat.consts import AdminLevel
from dbat.database.tables import account_customs, account_slots, accounts, refresh_tokens, resume_tokens
from dbat.net.accounts import MAX_REFRESH_TOKENS, Account, ResumePoint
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
            superuser_level=None if account.superuser_level is None else int(account.superuser_level),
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
        superuser_level=None if row.superuser_level is None else AdminLevel(row.superuser_level),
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
        """(Its tokens end: whoever has one must log in again, with the new password.)"""
        account.password, account.password_any_case = password, False
        self._set(account, password_hash=password, password_any_case=False)

    def set_superuser_level(self, account: Account, level: AdminLevel) -> None:
        account.superuser_level = level
        self._set(account, superuser_level=int(level))

    def without_superuser_level(self) -> list[Account]:
        with self._engine.begin() as connection:
            names = connection.execute(select(accounts.c.key).where(accounts.c.superuser_level.is_(None))).scalars()
            return [a for name in names.all() if (a := find_account(connection, name)) is not None]

    def _set(self, account: Account, **values: object) -> None:
        its = accounts.c.key == account.user.lower()
        try:
            with self._engine.begin() as connection:
                connection.execute(update(accounts).where(its).values(values))
                if "password_hash" in values:
                    owner = select(accounts.c.id).where(its).scalar_subquery()
                    for tokens in (refresh_tokens, resume_tokens):
                        connection.execute(delete(tokens).where(tokens.c.account_id == owner))
        except SQLAlchemyError as e:
            _log_failure("save", account.user, e)

    def delete(self, name: str) -> bool:
        """(With its slots, customs and tokens.)"""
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

    # ---- resume tokens ----

    def _resumes(self, statement: Executable) -> None:
        """(A failure only means a login that could have been spared.)"""
        try:
            with self._engine.begin() as connection:
                connection.execute(statement)
        except SQLAlchemyError as e:
            mud_log(f"SYSERR: could not save a resume token: {e.__cause__ or e}")

    def add_resume_token(self, token_hash: str, point: ResumePoint) -> None:
        owner = select(accounts.c.id).where(accounts.c.key == point.account.lower()).scalar_subquery()
        self._resumes(insert(resume_tokens).values(account_id=owner, token_hash=token_hash, **_place(point)))

    def move_resume_token(self, token_hash: str, point: ResumePoint) -> None:
        self._resumes(update(resume_tokens).where(resume_tokens.c.token_hash == token_hash).values(_place(point)))

    def expire_resume_token(self, token_hash: str, expires: int) -> None:
        self._resumes(update(resume_tokens).where(resume_tokens.c.token_hash == token_hash).values(expires=expires))

    def end_resume_token(self, token_hash: str) -> None:
        self._resumes(delete(resume_tokens).where(resume_tokens.c.token_hash == token_hash))

    def end_resume_tokens(self, name: str) -> None:
        owner = select(accounts.c.id).where(accounts.c.key == name.lower()).scalar_subquery()
        self._resumes(delete(resume_tokens).where(resume_tokens.c.account_id == owner))

    def start_resume_clock(self, now: int, expires: int, here: set[str]) -> None:
        t = resume_tokens.c
        self._resumes(delete(resume_tokens).where(t.expires <= now))
        self._resumes(
            update(resume_tokens).where(t.expires.is_(None), t.token_hash.not_in(here)).values(expires=expires)
        )

    def use_resume_token(self, token_hash: str, now: int) -> ResumePoint | None:
        t = resume_tokens.c
        mine = t.token_hash == token_hash
        wanted = select(accounts.c.name, t.character, t.place, t.editing, t.expires).join(accounts).where(mine)
        with self._engine.begin() as connection:
            row = connection.execute(wanted).first()
            connection.execute(delete(resume_tokens).where(mine))
        if row is None or (row.expires is not None and row.expires <= now):
            return None
        return ResumePoint(row.name, row.character, row.place, row.editing)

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


def _place(point: ResumePoint) -> dict[str, object]:
    """A resume token's columns that say where its session was."""
    return {"character": point.character, "place": point.place, "editing": point.editing}


def _log_failure(doing: str, name: str, problem: SQLAlchemyError) -> None:
    mud_log(f"SYSERR: could not {doing} the account {name}: {problem.__cause__ or problem}")
