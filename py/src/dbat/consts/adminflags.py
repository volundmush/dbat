"""Generated from dbat/consts/adminflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["admin_bits", "admin_flag"]

admin_bits: Final = name_table(
    (
        "TELLALL",
        "SEEINV",
        "SEESECRET",
        "KNOWWEATHER",
        "FULLWHERE",
        "MONEY",
        "EATANYTHING",
        "NOPOISON",
        "WALKANYWHERE",
        "NOKEYS",
        "INSTANTKILL",
        "NOSTEAL",
        "TRANSALL",
        "SWITCHMORTAL",
        "FORCEMASS",
        "ALLHOUSES",
        "NODAMAGE",
        "ALLSHOPS",
        "CEDIT",
    )
)


class admin_flag(flag_family):
    tellall = 0
    seeinv = 1
    seesecret = 2
    knowweather = 3
    fullwhere = 4
    money = 5
    eatanything = 6
    nopoison = 7
    walkanywhere = 8
    nokeys = 9
    instantkill = 10
    nosteal = 11
    transall = 12
    switchmortal = 13
    forcemass = 14
    allhouses = 15
    nodamage = 16
    allshops = 17
    cedit = 18
    count_ = 19


flag_traits(admin_flag, admin_bits)
