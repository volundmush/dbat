"""The tokens that take a session up again (PORT_HISTORY.md §6.4). A client that comes in with a play ticket is given
one in its welcome (net/message_link.py). If its connection is lost, or the server restarts or dies, it says hello with
the token and is back where it was (net/login.py's enter_again()): its character in its room, or its account's menu.

A token is kept in the database by its hash (net/accounts.py), with who was being played and where, so it outlives the
server. It is good once, for RESUME_TIME after the connection is lost or the server is back. Leaving, being sent away,
a new password and another login to the account each end it."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass, field

from dbat.consts import ConnectionState
from dbat.entities import Character
from dbat.entities.characters import desc_is_playing
from dbat.entities.location import Location
from dbat.net.accounts import ResumePoint
from dbat.net.link import LeaveReason
from dbat.structs import GameWorld
from dbat.vnum import room_vnum
lazy from dbat.net.session import GameSession

__all__ = [
    "RESUME_TIME",
    "Resumable",
    "end_resume_tokens",
    "may_resume_after",
    "new_resume_token",
    "note_resume_point",
    "note_resume_rooms",
    "place_to_return_to",
    "player_of",
    "resume_hash",
    "session_ending",
    "start_resume_clock",
]

RESUME_TIME = 5 * 60  # seconds


@dataclass(slots=True, eq=False)
class Resumable:
    """A session that may be taken up again: its token's hash, and what the database has beside it"""

    token_hash: str
    point: ResumePoint = field(default_factory=lambda: ResumePoint())
    connection_lost: bool = False  # its client went without a word


def resume_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def player_of(d: GameSession) -> Character | None:
    """Whoever a session's player in the game really is: someone switched into a mob is still themselves."""
    player = d.original if d.original is not None else d.character
    return player if player is not None and not player.is_npc() and desc_is_playing(d) else None


def place_to_return_to(player: Character) -> Location:
    """Where a player is to be when the game is back: where they are, or were before they idled into the void."""
    for place in (player.location, player.was_in_room):
        if place and place.vnum not in (room_vnum(0), room_vnum(1)):
            return place
    return player.world.at(300)


def _point_of(d: GameSession) -> ResumePoint:
    player = player_of(d)
    if player is None:
        return ResumePoint(d.account.user)
    editing = d.text_editor is not None or d.state != ConnectionState.PLAYING
    return ResumePoint(d.account.user, player.idnum, str(place_to_return_to(player)), editing)


def new_resume_token(d: GameSession) -> str:
    """The token that takes d, which is logged in, up again."""
    token = secrets.token_urlsafe(32)
    d.resumable = Resumable(resume_hash(token), _point_of(d))
    d.world.accounts.add_resume_token(d.resumable.token_hash, d.resumable.point)
    return token


def _note(d: GameSession, resumable: Resumable, point: ResumePoint) -> None:
    if point != resumable.point:
        resumable.point = point
        d.world.accounts.move_resume_token(resumable.token_hash, point)


def note_resume_point(d: GameSession) -> None:
    """Keeps up with whom d is playing, and whether they are editing something. Their room alone, which changes all the
    time, waits for note_resume_rooms()."""
    if d.resumable is None:
        return
    now, before = _point_of(d), d.resumable.point
    if (now.character, now.editing) != (before.character, before.editing):
        _note(d, d.resumable, now)


def note_resume_rooms(g: GameWorld) -> None:
    """Where everyone is: at an autosave, and before the server goes."""
    for d in g.each_connection():
        if d.resumable is not None:
            _note(d, d.resumable, _point_of(d))


def may_resume_after(d: GameSession, reason: LeaveReason) -> bool:
    """Whether d, closed by the server for reason, may be taken up again."""
    return d.resumable is not None and reason in ("restart", "shutdown") and not d.world.staying_down


def session_ending(d: GameSession, reason: LeaveReason) -> None:
    """d is closing: its token's time begins if its connection was lost, and waits for the server to be back if it's
    the server that is going; else it ends."""
    resumable = d.resumable
    if resumable is None:
        return
    accounts = d.world.accounts
    if not may_resume_after(d, reason):
        leaving = d.state in (ConnectionState.CLOSE, ConnectionState.DISCONNECT)
        if resumable.connection_lost and not leaving:
            accounts.expire_resume_token(resumable.token_hash, d.world.now() + RESUME_TIME)
        else:
            accounts.end_resume_token(resumable.token_hash)
    d.resumable = None


def end_resume_tokens(g: GameWorld, name: str) -> None:
    """Someone has logged in to the account called name: what was left to take up no longer is."""
    for d in g.each_connection():
        if d.resumable is not None and d.account.user.lower() == name.lower():
            d.resumable = None
    g.accounts.end_resume_tokens(name)


def start_resume_clock(g: GameWorld) -> None:
    """The server is back (or never went): the tokens of sessions that aren't here are good for RESUME_TIME."""
    here = {d.resumable.token_hash for d in g.each_connection() if d.resumable is not None}
    g.accounts.start_resume_clock(g.now(), g.now() + RESUME_TIME, here)
