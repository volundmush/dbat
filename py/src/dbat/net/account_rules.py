"""What an account's email and password may be. Nothing here knows of the game, so the Portal, which asks for them
itself, has these rules too."""

from __future__ import annotations

from dbat.consts import MAX_PWD_LENGTH

__all__ = ["email_problem", "password_problem"]

MAX_EMAIL_LENGTH = 64  # as typed; stored with each @ as <AT>, read back into 100 bytes


def _one_word(value: str, max_length: int) -> bool:
    """Whether value is one word of what telnet can send, short enough, and not a comment line of the old files."""
    return not value.startswith("*") and len(value) <= max_length and all("!" <= c <= "~" for c in value)


def email_problem(email: str) -> str | None:
    if ".com" not in email and ".net" not in email and ".org" not in email:
        return "Improper email format missing '.com' or '.net' or '.org'."
    if not _one_word(email, MAX_EMAIL_LENGTH):
        return f"Emails can be at most {MAX_EMAIL_LENGTH} characters, with no spaces, and can't start with '*'."
    return None


def password_problem(password: str) -> str | None:
    if len(password) > MAX_PWD_LENGTH:
        return "Password is too long."
    if not _one_word(password, MAX_PWD_LENGTH):
        return "Passwords can't contain spaces or start with '*'."
    return None
