"""C integer semantics, for code ported from the C++ (PYTHON_PORT.md §0, "Integer arithmetic").

Python's integers never overflow, `//` and `%` round toward minus infinity, and `/` gives a float. The C++ truncates
toward zero and keeps a fixed width. Step 1 uses these wherever the difference could show:

- every signed `/` and `%` becomes `cdiv()` and `cmod()` (plain `//` and `%` only where both sides are unsigned);
- a value stored into a narrower type goes through `int32()`, `uint32()` and the rest, which keep the low bits as two's
  complement does;
- every float stored into an integer goes through `int()`, which truncates toward zero as C does.
"""

from __future__ import annotations

__all__ = [
    "INT32_MAX",
    "INT32_MIN",
    "INT64_MAX",
    "INT64_MIN",
    "UINT32_MAX",
    "UINT64_MAX",
    "cdiv",
    "cmod",
    "int8",
    "int16",
    "int32",
    "int64",
    "nn",
    "uint8",
    "uint16",
    "uint32",
    "uint64",
]

INT32_MIN = -(2**31)
INT32_MAX = 2**31 - 1
UINT32_MAX = 2**32 - 1
INT64_MIN = -(2**63)
INT64_MAX = 2**63 - 1
UINT64_MAX = 2**64 - 1


def cdiv(a: int, b: int) -> int:
    """a / b as C divides integers: the quotient truncated toward zero (Python's // floors). Raises
    ZeroDivisionError where the C++ would trap."""
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def cmod(a: int, b: int) -> int:
    """a % b as C takes it: the remainder of cdiv(), with a's sign (Python's % has b's)."""
    return a - b * cdiv(a, b)


def int8(v: int) -> int:
    """v stored in a (signed) char: its low 8 bits, two's complement."""
    return (v + 0x80) % 0x100 - 0x80


def uint8(v: int) -> int:
    """v stored in a uint8_t (an unsigned char): its low 8 bits."""
    return v & 0xFF


def uint16(v: int) -> int:
    """v stored in a uint16_t: its low 16 bits."""
    return v & 0xFFFF


def int16(v: int) -> int:
    """v stored in an int16_t: its low 16 bits, two's complement."""
    return (v + 0x8000) % 0x10000 - 0x8000


def int32(v: int) -> int:
    """v stored in an int: its low 32 bits, two's complement."""
    return (v + 0x8000_0000) % 0x1_0000_0000 - 0x8000_0000


def uint32(v: int) -> int:
    """v stored in an unsigned int: its low 32 bits."""
    return v & UINT32_MAX


def int64(v: int) -> int:
    """v stored in an int64_t (or a long, on Linux): its low 64 bits, two's complement."""
    return (v + 0x8000_0000_0000_0000) % 0x1_0000_0000_0000_0000 - 0x8000_0000_0000_0000


def uint64(v: int) -> int:
    """v stored in a uint64_t (or an unsigned long, on Linux): its low 64 bits."""
    return v & UINT64_MAX


def nn[T](v: T | None) -> T:
    """v, which the C++ uses as a pointer it has already checked: asserted not to be None."""
    assert v is not None
    return v
