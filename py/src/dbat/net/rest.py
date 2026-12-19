"""The REST API, /api/v1 on the web port (PORT_HISTORY.md §6.3, §9.2 S5): registering, logging in, what an account has,
and play tickets. Its description, for programs, is at /api/v1/openapi.json.

Nothing here touches the game. A request is checked, then what it needs of the game is asked of it
(net/web_port.py's GameSide) and answered by a pass, by the rules the menus have (net/account_service.py). Passwords are
hashed and compared on another thread.

A client that logs in is given an access token, good for ACCESS_TIME, to send with each request
("Authorization: Bearer ..."), and a refresh token, to be exchanged for a new pair of them once. The access token is a
JWT, signed with a key made at each start and kept nowhere; a refresh token is in the database, by its hash, and so
outlives a restart. A new password ends them all."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import math
import secrets
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Annotated, Any

import jwt
from fastapi import APIRouter, Depends, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, SecretStr

from dbat.net import account_service
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.connection import greeting
from dbat.net.passwords import Passwords
from dbat.net.protocol import GameText
from dbat.net.tickets import TICKET_TIME
from dbat.net.web_port import GameClosed, GameSide
from dbat.structs import GameWorld

__all__ = [
    "ACCESS_TIME",
    "ACCOUNT_GUESSES",
    "GUESSES",
    "GUESS_TIME",
    "NAMES",
    "OPENAPI",
    "REFRESH_TIME",
    "Attempts",
    "RestApi",
    "plain_address",
]

API = "/api/v1"
OPENAPI = f"{API}/openapi.json"
ACCESS_TIME = 15 * 60  # seconds
REFRESH_TIME = 30 * 24 * 3600
GUESSES = 10  # the wrong passwords an address may give in GUESS_TIME
ACCOUNT_GUESSES = 100  # ... and that may be given for an account: many, or anyone could keep its player out
GUESS_TIME = 15 * 60
REGISTRATIONS = 10  # the accounts an address may make in GUESS_TIME
NAMES = 100  # the names it may ask about


def plain_address(host: str) -> str:
    """An address as bans are written, so that one matches either: IPv4 that came in IPv6 form
    (::ffff:1.2.3.4) is turned back. What isn't an address (a proxy may say anything) is "unknown"."""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "unknown"
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return str(ip)


def _address(request: Request) -> str:
    return plain_address(request.client.host if request.client is not None else "")


def _network(address: str) -> str:
    """What an address is counted as: one with IPv6 has a whole /64 to itself."""
    if ":" not in address:
        return address
    return str(ipaddress.ip_network((address.partition("%")[0], 64), strict=False))


# ---- what goes over it ----


class ErrorBody(BaseModel):
    """Why a request was refused."""

    error: str = Field(description="Which rule, for programs")
    message: str = Field(description="For people")


class NewAccount(BaseModel):
    name: str = Field(max_length=100, description="3 to 10 letters")
    email: str = Field(max_length=100)
    password: SecretStr = Field(max_length=200, description="At most 30 characters, with no spaces")


class GreetingBody(BaseModel):
    text: GameText = Field(description="What a new client is shown, with colour codes")
    address: str = Field(description="Where the server takes the client to be")


class NameBody(BaseModel):
    available: bool = Field(description="Whether a new account may have it: if not, there is one")


class Login(BaseModel):
    name: str = Field(max_length=100)
    password: SecretStr = Field(max_length=200)


class RefreshToken(BaseModel):
    refresh_token: SecretStr = Field(max_length=200)


class NewSession(BaseModel):
    character: int | None = Field(description="Whom to play, by id; null for the account's menu")


class Ticket(BaseModel):
    ticket: str = Field(description="For the hello of a WebSocket at /play, once")
    expires_in: int = Field(description="The seconds it is good for")


class TokenPair(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int = Field(description="The seconds the access token is good for")
    refresh_token: str = Field(description="Good for one exchange, at /auth/refresh")
    refresh_expires_in: int


class AccountBody(BaseModel):
    name: str
    email: str
    slots: int = Field(description="How many characters it may have")
    rpp: int


class CharacterBody(BaseModel):
    """A character slot. One that's empty has only its number."""

    slot: int = Field(description="From 1")
    name: str | None
    id: int | None
    level: int | None
    missing: bool = Field(description="The slot names a character there isn't")
    locked_out: bool = Field(description="It may not be played, for breaking the rules")
    in_game: bool


def _account_body(a: Account) -> AccountBody:
    return AccountBody(name=a.user, email=a.email.replace("<AT>", "@"), slots=a.total, rpp=a.rpp)


# ---- refusals ----

_STATUS = {
    "unauthorized": 401,
    "wrong_password": 401,
    "banned": 403,
    "locked": 403,
    "locked_out": 403,
    "no_such_character": 404,
    "no_such_account": 404,
    "no_such_zone": 404,
    "no_such_room": 404,
    "no_such_area": 404,
    "no_such_prototype": 404,
    "no_such_structure": 404,
    "no_such_change": 404,
    "no_such_thing": 404,  # (one of net/admin_kinds.py's)
    "being_edited": 409,
    "exists": 409,
    "cannot_delete": 409,
    "in_use": 409,
    "changed_since": 409,
    "cannot_undo": 409,
    "changed": 412,
    "if_match_needed": 428,
    "bad_document": 422,
    "not_staff": 403,
    "not_allowed": 403,
    "bad_level": 422,
    "name_taken": 409,
    "bad_name": 422,
    "bad_email": 422,
    "bad_password": 422,
    "not_saved": 503,
}


def _refusal(status: int, code: str, text: str, headers: dict[str, str] | None = None) -> JSONResponse:
    return JSONResponse(ErrorBody(error=code, message=text).model_dump(), status, headers)


async def _refused(request: Request, problem: Exception) -> JSONResponse:
    assert isinstance(problem, Refused)
    status = _STATUS[problem.code]
    return _refusal(status, problem.code, problem.text, {"WWW-Authenticate": "Bearer"} if status == 401 else None)


async def _closed(request: Request, problem: Exception) -> JSONResponse:
    return _refusal(503, "closed", str(problem), {"Retry-After": "5"})


async def _malformed(request: Request, problem: Exception) -> JSONResponse:
    """(Not as FastAPI would say it, which repeats what was sent: a password, say.)"""
    assert isinstance(problem, RequestValidationError)
    first = problem.errors()[0]
    where = ".".join(str(part) for part in first["loc"])
    return _refusal(422, "malformed", f"{where}: {first['msg']}")


class _TooMany(Exception):
    def __init__(self, seconds: int) -> None:
        super().__init__(seconds)
        self.seconds = seconds


async def _too_many(request: Request, problem: Exception) -> JSONResponse:
    assert isinstance(problem, _TooMany)
    text = "Too many attempts. Please try again later."
    return _refusal(429, "too_many_attempts", text, {"Retry-After": str(problem.seconds)})


@dataclass(slots=True, eq=False)
class Attempts:
    """Something each of a set of keys (an address, an account) may do only limit times in GUESS_TIME."""

    limit: int
    _made: dict[str, deque[float]] = field(default_factory=lambda: dict[str, deque[float]]())  # when, oldest first
    _swept: float = 0.0

    def begin(self, keys: tuple[str, ...], now: float) -> None:
        """Counts an attempt against each of keys before it is made, so that many at once are counted too; _TooMany if
        any has made too many."""
        self._sweep(now)
        full = [made[0] for key in keys if (made := self._made.get(key)) is not None and len(made) >= self.limit]
        if full:
            raise _TooMany(max(1, math.ceil(max(full) + GUESS_TIME - now)))
        for key in keys:
            self._made.setdefault(key, deque()).append(now)

    def forget(self, keys: tuple[str, ...], when: float) -> None:
        """The attempt begun at when isn't to count."""
        for key in keys:
            made = self._made.get(key)
            if made is not None and when in made:
                made.remove(when)

    def _sweep(self, now: float) -> None:
        """Forgets the attempts long past: all of them once a second at most."""
        if 0 <= now - self._swept < 1:
            return
        self._swept = now
        for key, made in list(self._made.items()):
            while made and made[0] <= now - GUESS_TIME:
                made.popleft()
            if not made:
                del self._made[key]


# ---- the API ----

_bearer = HTTPBearer(auto_error=False, description="The access token")
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


def _unauthorized() -> Refused:
    return Refused("unauthorized", "Log in first: the access token is missing, or no longer good.")


def _token_hash(token: SecretStr | str) -> str:
    return hashlib.sha256((token if isinstance(token, str) else token.get_secret_value()).encode()).hexdigest()


@dataclass(slots=True, eq=False)
class RestApi:
    """The API's endpoints, for the game it asks."""

    game: GameSide
    clock: Callable[[], float] = time.time
    guesses: Attempts = field(default_factory=lambda: Attempts(GUESSES))
    account_guesses: Attempts = field(default_factory=lambda: Attempts(ACCOUNT_GUESSES))
    registrations: Attempts = field(default_factory=lambda: Attempts(REGISTRATIONS))
    names: Attempts = field(default_factory=lambda: Attempts(NAMES))
    _key: bytes = field(default_factory=lambda: secrets.token_bytes(32), repr=False)
    _hashing: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(1))  # leaves telnet a thread
    _decoy: str = field(default="", repr=False)  # a kept password, to compare with when there's no such account

    def add_to(self, app: FastAPI) -> None:
        app.add_exception_handler(Refused, _refused)
        app.add_exception_handler(GameClosed, _closed)
        app.add_exception_handler(_TooMany, _too_many)
        app.add_exception_handler(RequestValidationError, _malformed)
        said: dict[str, Any] = {"model": ErrorBody}
        routes = APIRouter(prefix=API, responses={403: said, 422: said, 503: said})
        signed_in: dict[int | str, dict[str, Any]] = {401: said}
        guessing: dict[int | str, dict[str, Any]] = {401: said, 429: said}
        routes.add_api_route(
            "/accounts", self.register, methods=["POST"], status_code=201, responses={409: said, 429: said}
        )
        routes.add_api_route("/greeting", self.greeting, methods=["GET"])
        routes.add_api_route("/accounts/available", self.available, methods=["GET"], responses={429: said})
        routes.add_api_route("/accounts/me", self.me, methods=["GET"], responses=signed_in)
        routes.add_api_route("/accounts/me/characters", self.characters, methods=["GET"], responses=signed_in)
        routes.add_api_route("/auth/login", self.log_in, methods=["POST"], responses=guessing)
        routes.add_api_route("/auth/refresh", self.refresh, methods=["POST"], responses=signed_in)
        routes.add_api_route("/auth/logout", self.log_out, methods=["POST"], status_code=204)
        routes.add_api_route(
            "/sessions", self.session, methods=["POST"], status_code=201, responses=signed_in | {404: said}
        )
        from dbat.net.admin import AdminApi  # (it builds on this module)

        AdminApi(self).add_to(routes, signed_in | {404: said})
        app.include_router(routes)

    # ---- accounts ----

    async def register(self, request: Request, new: NewAccount) -> AccountBody:
        """Makes an account."""
        host, password = _address(request), new.password.get_secret_value()

        def check(g: GameWorld) -> Passwords:
            account_service.check_new_account(g, host, new.name, new.email, password)
            return g.accounts.passwords

        passwords = await self.game.ask(check)
        now, keys = self.clock(), (_network(host),)
        self.registrations.begin(keys, now)
        try:
            kept = await self._hashed(lambda: passwords.kept(password))
            made = await self.game.ask(
                lambda g: account_service.make_account(g, host, new.name, new.email, password, kept)
            )
        except BaseException:
            self.registrations.forget(keys, now)
            raise
        return _account_body(made)

    async def greeting(self, request: Request, response: Response) -> GreetingBody:
        """The welcome screen, for a client that has the menus before the game to itself."""
        host = _address(request)

        def greet(g: GameWorld) -> str:
            account_service.check_site(g, host)
            return "".join(greeting(g))

        response.headers["Cache-Control"] = "no-store"
        return GreetingBody(text=await self.game.ask(greet), address=host)

    async def available(self, request: Request, name: Annotated[str, Query(max_length=100)]) -> NameBody:
        """Whether an account's name is free."""
        host = _address(request)
        self.names.begin((_network(host),), self.clock())
        return NameBody(available=await self.game.ask(lambda g: account_service.name_free(g, host, name)))

    async def me(self, request: Request, bearer: Bearer) -> AccountBody:
        """The account logged in to."""
        signed_in = self.signed_in_as(request, bearer)
        return _account_body(await self.game.ask(signed_in))

    async def characters(self, request: Request, bearer: Bearer) -> list[CharacterBody]:
        """The account's character slots."""
        signed_in = self.signed_in_as(request, bearer)
        slots = await self.game.ask(lambda g: account_service.character_slots(g, signed_in(g)))
        return [
            CharacterBody(
                slot=s.slot,
                name=s.name,
                id=s.id,
                level=s.level,
                missing=s.missing,
                locked_out=s.locked_out,
                in_game=s.in_game,
            )
            for s in slots
        ]

    async def session(self, request: Request, response: Response, bearer: Bearer, new: NewSession) -> Ticket:
        """A play ticket: whoever says hello with it plays the character, or is at the account's menu."""
        signed_in = self.signed_in_as(request, bearer)
        ticket = await self.game.ask(lambda g: account_service.play_ticket(g, signed_in(g), new.character))
        response.headers["Cache-Control"] = "no-store"
        return Ticket(ticket=ticket, expires_in=TICKET_TIME)

    # ---- logging in ----

    async def log_in(self, request: Request, response: Response, login: Login) -> TokenPair:
        """An access token and a refresh token, for an account's name and password."""
        host, password = _address(request), login.password.get_secret_value()
        now, address, named = self.clock(), (_network(host),), (login.name.lower(),)
        self.guesses.begin(address, now)
        wrong = False
        try:
            self.account_guesses.begin(named, now)
            passwords, account = await self.game.ask(lambda g: (g.accounts.passwords, g.accounts.find(login.name)))
            if not self._decoy:
                self._decoy = await self._hashed(lambda: passwords.kept(secrets.token_urlsafe()))
            # An account there isn't takes as long to refuse as a wrong password, so neither tells which it was
            kept, any_case = (account.password, account.password_any_case) if account else (self._decoy, False)
            right = await self._hashed(lambda: passwords.match(kept, password, any_case))
            wrong = not right or account is None

            def finish(g: GameWorld) -> TokenPair | None:
                found = None if wrong else account_service.log_in(g, host, login.name, kept)
                if found is None:
                    account_service.password_wrong(g, host, login.name)
                    return None
                return self._tokens(g, found)

            tokens = await self.game.ask(finish)
            wrong = tokens is None
        finally:
            if not wrong:
                self.guesses.forget(address, now)
                self.account_guesses.forget(named, now)
        if tokens is None:
            raise Refused("wrong_password", "The username or the password is wrong.")
        response.headers["Cache-Control"] = "no-store"
        return tokens

    async def refresh(self, request: Request, response: Response, old: RefreshToken) -> TokenPair:
        """A new pair of tokens for a refresh token, which ends."""
        host, token = _address(request), _token_hash(old.refresh_token)

        def exchange(g: GameWorld) -> TokenPair:
            name = g.accounts.refresh_token_owner(token, int(self.clock()))
            account = g.accounts.find(name) if name is not None else None
            if account is None:
                raise Refused("unauthorized", "Log in again: the refresh token is no longer good.")
            account_service.account_allowed(g, host, account)
            g.accounts.end_refresh_token(token)
            return self._tokens(g, account)

        tokens = await self.game.ask(exchange)
        response.headers["Cache-Control"] = "no-store"
        return tokens

    async def log_out(self, old: RefreshToken) -> None:
        """Ends a refresh token, if it's still good. (The access token is good until its time is up.)"""
        token = _token_hash(old.refresh_token)
        await self.game.ask(lambda g: g.accounts.end_refresh_token(token))

    # ---- tokens ----

    async def _hashed[T](self, work: Callable[[], T]) -> T:
        async with self._hashing:
            return await self.game.work(work)

    def _mark(self, account: Account) -> str:
        """What ties an access token to the password (and so the account) it was given for, telling nothing of it."""
        return hmac.digest(self._key, account.password.encode(), "sha256").hex()[:32]

    def _tokens(self, g: GameWorld, account: Account) -> TokenPair:
        """A new pair for account. Run by a pass."""
        now = int(self.clock())
        claims = {"sub": account.user, "mark": self._mark(account), "exp": now + ACCESS_TIME}
        refresh = secrets.token_urlsafe(32)
        g.accounts.add_refresh_token(account.user, _token_hash(refresh), now + REFRESH_TIME)
        return TokenPair(
            access_token=jwt.encode(claims, self._key, "HS256"),  # pyright: ignore[reportUnknownMemberType]
            expires_in=ACCESS_TIME,
            refresh_token=refresh,
            refresh_expires_in=REFRESH_TIME,
        )

    def signed_in_as(self, request: Request, bearer: Bearer) -> Callable[[GameWorld], Account]:
        """What a pass is to call for the account whose access token came with the request. Refused if it's no good."""
        if bearer is None:
            raise _unauthorized()
        try:
            claims = jwt.decode(  # pyright: ignore[reportUnknownMemberType]
                bearer.credentials,
                self._key,
                ["HS256"],
                options={"verify_exp": False, "require": ["sub", "mark", "exp"]},  # (exp by our own clock, below)
            )
        except jwt.InvalidTokenError:
            raise _unauthorized() from None
        if claims["exp"] <= self.clock():
            raise _unauthorized()
        name, mark, host = str(claims["sub"]), str(claims["mark"]), _address(request)

        def find(g: GameWorld) -> Account:
            account = g.accounts.find(name)
            if account is None or not hmac.compare_digest(mark, self._mark(account)):
                raise _unauthorized()
            account_service.account_allowed(g, host, account)
            return account

        return find
