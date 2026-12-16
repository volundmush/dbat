"""Passwords as an account store keeps them: how one is hashed, and one typed compared with it. Both are slow on
purpose, so a session has them done off the tick (GameSession.wait_for)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from pwdlib import PasswordHash

__all__ = ["Argon2Passwords", "Passwords"]


class Passwords(Protocol):
    def kept(self, password: str) -> str:
        """password as it is to be kept."""
        ...

    def match(self, kept: str, typed: str, any_case: bool) -> bool:
        """Whether typed is the password kept; any_case if it is one from before they were hashed, whose case never
        counted."""
        ...


@dataclass(slots=True, eq=False)
class Argon2Passwords:
    """Argon2id, with the library's recommended parameters. One that counts in any case is hashed in lower case."""

    _hasher: PasswordHash = field(default_factory=PasswordHash.recommended)

    def kept(self, password: str) -> str:
        return self._hasher.hash(password)

    def kept_for_any_case(self, password: str) -> str:
        return self._hasher.hash(password.lower())

    def match(self, kept: str, typed: str, any_case: bool) -> bool:
        return self._hasher.verify(typed.lower() if any_case else typed, kept)
