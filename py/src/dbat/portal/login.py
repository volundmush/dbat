"""Logging in through the Portal: the greeting, the account's name and password, and making a new account, as the game's
own menus have them (net/login.py), asked of the player here and of the game over REST. The rules are the game's; the
email's and the password's are known here too, so each can be refused as it's typed."""

from __future__ import annotations

import asyncio

from dbat.net.account_rules import email_problem, password_problem
from dbat.net.input import clean_line
from dbat.portal.game import Game, Refusal
from dbat.portal.telnet import Terminal

__all__ = ["Gone", "log_in"]

IDLE: float = 60.0  # the seconds a question may wait before the player is warned, and then before they're let go
MAX_BAD_PASSWORDS = 3


class Gone(Exception):
    """The client has hung up, or is to be let go: it has been told why."""


def _plain(text: str) -> str:
    """What someone typed, or the API said, with no colour codes in it"""
    return text.replace("@", "@@")


class _Login:
    def __init__(self, terminal: Terminal, game: Game) -> None:
        self.terminal = terminal
        self.game = game
        self.host = terminal.host
        self.bad_passwords = 0

    # ---- asking ----

    def _leave(self, why: str) -> Gone:
        self.terminal.say(f"{why}\n")
        return Gone(why)

    async def _answer(self, secret: bool) -> str:
        for waited in (False, True):
            self.terminal.ask("", secret=secret)
            try:
                async with asyncio.timeout(IDLE):
                    line = await self.terminal.read_line()
            except TimeoutError:
                if not waited:
                    self.terminal.say("\nYou are about to be disconnected due to inactivity in 60 seconds.\n")
                continue
            if line is None:
                raise Gone("hung up")
            # (as the game takes a line, which doubles each $)
            return clean_line(line)[0].replace("$$", "$").lstrip(" ")
        raise self._leave("\nTimed out... goodbye.")

    async def _ask(self, question: str, *, secret: bool = False) -> str:
        self.terminal.say(question)
        return await self._answer(secret)

    # ---- the questions ----

    async def run(self) -> str:
        question = "\n" + await self.game.greeting(self.host)
        while True:
            name, known = await self._name(question)
            if known:
                ticket = await self._password(name)
                question = "Username?\n"
            elif await self._confirmed(name):
                ticket = await self._register(name)
                question = "That username has just been taken. Username?\n"
            else:
                ticket = None
                question = "Enter Username: \n"
            if ticket is not None:
                return ticket

    async def _name(self, question: str) -> tuple[str, bool]:
        """An account's name, and whether there is such an account"""
        while True:
            name = await self._ask(question)
            if not name:
                question = "Enter your desired username or the username you have already made.\nUsername?\n"
                continue
            try:
                free = await self.game.name_free(self.host, name)
            except Refusal as e:
                if e.code != "bad_name":
                    raise
                question = f"{_plain(e.text)} Username?\n"
                continue
            return name[0].upper() + name[1:], not free

    async def _password(self, name: str) -> str | None:
        """The ticket the right password gets; None for another username"""
        question = "Password: \n"
        while True:
            password = await self._ask(question, secret=True)
            if not password:
                question = "Enter Password or Return:\n(Return will ask for a different username)\n"
                continue
            if password.lower() == "return":
                return None
            try:
                return await self.game.log_in(self.host, name, password)
            except Refusal as e:
                if e.code != "wrong_password":
                    raise
            self.bad_passwords += 1
            if self.bad_passwords >= MAX_BAD_PASSWORDS:
                raise self._leave("Too many wrong passwords. Disconnecting.")
            question = "Password is wrong. Password or Return?\n(Return will ask for a different username)\n"

    async def _confirmed(self, name: str) -> bool:
        while True:
            answer = (await self._ask(f"You want your user name to be, {name}?\nYes or no: \n")).lower()
            if answer in ("yes", "y"):
                return True
            if answer in ("no", "n"):
                return False

    async def _register(self, name: str) -> str | None:
        """The ticket for the new account; None if someone else has just made one by that name"""
        question = (
            f"User Account, {name}, created.\nEnter Email:\nRemember your email must be valid and matching the example "
            "given.\n[Example: iovan@@advent-truth.com]\n"
        )
        while True:
            email = await self._ask(question)
            problem = email_problem(email) if email else ""
            if problem is None:
                break
            question = f"{problem} Email?\n".lstrip(" ")
        question = f"Your email is: {_plain(email)}\nPassword: \n"
        while True:
            password = await self._ask(question, secret=True)
            problem = password_problem(password) if password else ""
            if problem is None:
                break
            question = f"{problem} Password?\n".lstrip(" ")
        try:
            await self.game.register(self.host, name, email, password)
        except Refusal as e:
            if e.code != "name_taken":
                raise
            return None
        self.terminal.say("Your password and user account have been fully saved.\n")
        return await self.game.log_in(self.host, name, password)


async def log_in(terminal: Terminal, game: Game) -> str:
    """The play ticket of the account the player logs in to, or makes. Gone if they leave, or are let go; Away if the
    game server can't be reached."""
    login = _Login(terminal, game)
    try:
        return await login.run()
    except Refusal as e:  # one that nothing typed here would change: a ban, the wizlock, too many attempts
        terminal.say(f"{_plain(e.text)}\n")
        raise Gone(e.text) from e
