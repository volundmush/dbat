"""Play tickets (PORT_HISTORY.md §6.3): what a client that has logged in over REST says hello with
(net/message_link.py), to be in the game, or at its account's menu, without giving its password again. A ticket is
good once, for TICKET_TIME."""

from __future__ import annotations

import secrets
from dataclasses import dataclass

__all__ = ["TICKET_TIME", "PlayTicket", "PlayTickets"]

TICKET_TIME = 30  # seconds


@dataclass(frozen=True, slots=True)
class PlayTicket:
    account: str  # its name
    password: str  # as it was kept when the ticket was given: a new one ends the ticket
    character: int | None  # whom to play, by id; None: the account's menu
    expires: int


class PlayTickets:
    """The tickets given and not yet used (GameWorld.tickets): none outlives the server."""

    __slots__ = ("_given",)

    def __init__(self) -> None:
        self._given: dict[str, PlayTicket] = {}

    def give(self, account: str, password: str, character: int | None, now: int) -> str:
        """A new ticket's token."""
        self._given = {token: t for token, t in self._given.items() if t.expires > now}
        token = secrets.token_urlsafe(32)
        self._given[token] = PlayTicket(account, password, character, now + TICKET_TIME)
        return token

    def use(self, token: str, now: int) -> PlayTicket | None:
        """The ticket with that token, which is spent; None if there's none, or it's too late."""
        ticket = self._given.pop(token, None)
        return ticket if ticket is not None and ticket.expires > now else None
