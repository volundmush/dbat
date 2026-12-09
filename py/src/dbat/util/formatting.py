"""The two printf shapes Python's own formatting doesn't have a spec for."""

from __future__ import annotations

__all__ = ["as_pointer", "printf_digits"]


def printf_digits(v: int, digits: int) -> str:
    """v as printf's %.Nd prints it: at least digits digits after the sign (none at all for 0 with no digits)."""
    if digits == 0 and v == 0:
        return ""
    return ("-" if v < 0 else "") + str(abs(v)).rjust(digits, "0")


def as_pointer(p: object | None) -> str:
    """A pointer as the logs print it: "(nil)" for none. (The C++ prints an address, which no two runs share; this
    prints the object's id.)"""
    return f"0x{id(p):x}" if p is not None else "(nil)"
