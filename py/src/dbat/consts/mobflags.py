"""Generated from dbat/consts/mobflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["action_bits", "mob_flag"]

action_bits: Final = name_table(
    (
        "SPEC",
        "SENTINEL",
        "NOSCAVENGER",
        "ISNPC",
        "AWARE",
        "AGGR",
        "STAY-ZONE",
        "WIMPY",
        "AGGR_EVIL",
        "AGGR_GOOD",
        "AGGR_NEUTRAL",
        "MEMORY",
        "HELPER",
        "NO_CHARM",
        "NO_SUMMN",
        "NO_SLEEP",
        "AUTOBALANCE",
        "NO_BLIND",
        "NO_KILL",
        "DEAD",
        "MOUNTABLE",
        "Right Arm",
        "Left Arm",
        "Right Leg",
        "Left Leg",
        "Head",
        "JUST_DESC",
        "HUSK",
        "SPAR",
        "DUMMY",
        "ABSORB",
        "REPAIR",
        "NOPOISON",
        "KNOWKAIO",
        "POWERINGUP",
    )
)


class mob_flag(flag_family):
    spec = 0
    sentinel = 1
    noscavenger = 2
    isnpc = 3
    aware = 4
    aggressive = 5
    stay_zone = 6
    wimpy = 7
    aggr_evil = 8
    aggr_good = 9
    aggr_neutral = 10
    memory = 11
    helper = 12
    nocharm = 13
    nosummon = 14
    nosleep = 15
    autobalance = 16
    noblind = 17
    nokill = 18
    notdeadyet = 19
    mountable = 20
    rarm = 21
    larm = 22
    rleg = 23
    lleg = 24
    head = 25
    justdesc = 26
    husk = 27
    spar = 28
    dummy = 29
    absorb = 30
    repair = 31
    nopoison = 32
    knowkaio = 33
    powerup = 34
    count_ = 35


flag_traits(mob_flag, action_bits)
