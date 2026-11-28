"""C's float: 32 bits (PYTHON_PORT.md §0). Python has only double, so a value the C++ keeps in a float is rounded
to float32() wherever the C++ stores one. For +, -, * and / of two floats, rounding the double result is exactly what
C gets (a double holds enough bits that rounding twice can't differ). Reading one from text must round once, from
the exact decimal: strtof() does (dbat.io.reader.scan_float)."""

from __future__ import annotations

import math
import struct
from fractions import Fraction

__all__ = ["FLT_MAX", "float32", "float32_of", "long_double_div", "long_double_times"]

FLT_MAX = float.fromhex("0x1.fffffep+127")


def float32(v: float) -> float:
    """v stored in a float: rounded to nearest, ties to even; infinity past FLT_MAX's range."""
    if math.isnan(v) or math.isinf(v):
        return v
    try:
        return struct.unpack("f", struct.pack("f", v))[0]
    except OverflowError:
        return math.copysign(math.inf, v)


def float32_of(exact: Fraction, negative: bool = False) -> float:
    """The float nearest an exact value (ties to even), as strtof() rounds what it reads: once, from the exact
    number, so never one unit off as rounding through a double can be."""
    if exact == 0:
        return -0.0 if negative else 0.0
    assert exact > 0
    e = exact.numerator.bit_length() - exact.denominator.bit_length()
    if Fraction(2) ** e > exact:
        e -= 1
    # the spacing of floats near exact: 2^(e - 23) for normal ones, 2^-149 for subnormals
    quantum = Fraction(2) ** max(e - 23, -149)
    scaled = exact / quantum
    n = math.floor(scaled)
    rest = scaled - n
    if rest > Fraction(1, 2) or (rest == Fraction(1, 2) and n % 2 == 1):
        n += 1
    value = n * quantum
    result = math.inf if value > Fraction(FLT_MAX) else float(value)
    return -result if negative else result


def _round_bits(exact: Fraction, bits: int) -> Fraction:
    """exact rounded to `bits` significant bits, to nearest, ties to even (no exponent limits: an 80-bit long
    double's range is far past any value the game makes)."""
    if exact == 0:
        return exact
    negative = exact < 0
    a = -exact if negative else exact
    e = a.numerator.bit_length() - a.denominator.bit_length()
    if Fraction(2) ** e > a:
        e -= 1
    quantum = Fraction(2) ** (e - bits + 1)
    scaled = a / quantum
    n = math.floor(scaled)
    rest = scaled - n
    if rest > Fraction(1, 2) or (rest == Fraction(1, 2) and n % 2 == 1):
        n += 1
    r = n * quantum
    return -r if negative else r


def long_double_times(a: int | Fraction, m: float | Fraction) -> Fraction:
    """a * m as x86-64's long double works it out: a and m held exactly (64 significant bits hold any int64, and a
    Fraction is a long double already), the product rounded to 64 significant bits. Convert to an integer with
    int(), which truncates as C does."""
    return _round_bits(Fraction(a) * Fraction(m), 64)


def long_double_div(a: int, b: int) -> Fraction:
    """(long double)a / (long double)b, rounded to 64 significant bits (b is not 0)."""
    return _round_bits(Fraction(a, b), 64)
