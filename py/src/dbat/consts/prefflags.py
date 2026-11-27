"""Generated from dbat/consts/prefflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["pref_flag", "preference_bits"]

preference_bits: Final = name_table(
    (
        "BRIEF",
        "COMPACT",
        "DEAF",
        "NO_TELL",
        "D_HP",
        "D_MANA",
        "D_MOVE",
        "AUTOEX",
        "NO_HASS",
        "QUEST",
        "SUMN",
        "NO_REP",
        "LIGHT",
        "COLOR",
        "SPARE",
        "NO_WIZ",
        "L1",
        "L2",
        "NO_AUC",
        "NO_GOS",
        "NO_GTZ",
        "RMFLG",
        "D_AUTO",
        "CLS",
        "BLDWLK",
        "AFK",
        "AUTOLOOT",
        "AUTOGOLD",
        "AUTOSPLIT",
        "FULL_AUTOEX",
        "AUTOSAC",
        "AUTOMEM",
        "VIEWORDER",
        "NO_COMPRESS",
        "AUTOASSIST",
        "D_KI",
        "D_EXP",
        "D_TNL",
        "TESTING",
        "WHOHIDE",
        "NOMAILW",
        "HINTS",
        "FURYM",
        "NODEC",
        "NOEQSEE",
        "NOMUSIC",
        "LKEEP",
        "DISTIME",
        "DISGOLD",
        "DISPRAC",
        "NOPARRY",
        "H-T",
        "PERCENT",
        "CARVE",
        "ARENAW",
        "NOGIVE",
        "INSTRUCT",
        "GHEALTH",
        "IHEALTH",
        "ENERGIZE",
    )
)


class pref_flag(flag_family):
    brief = 0
    compact = 1
    deaf = 2
    notell = 3
    disphp = 4
    dispmana = 5
    dispmove = 6
    autoexit = 7
    nohassle = 8
    quest = 9
    summonable = 10
    norepeat = 11
    holylight = 12
    color = 13
    spare = 14
    nowiz = 15
    log1 = 16
    log2 = 17
    noauct = 18
    nogoss = 19
    nogratz = 20
    roomflags = 21
    dispauto = 22
    cls = 23
    buildwalk = 24
    afk = 25
    autoloot = 26
    autogold = 27
    autosplit = 28
    full_exit = 29
    autosac = 30
    automem = 31
    vieworder = 32
    nocompress = 33
    autoassist = 34
    dispki = 35
    dispexp = 36
    disptnl = 37
    test = 38
    hide = 39
    nmwarn = 40
    hints = 41
    fury = 42
    nodec = 43
    noeqsee = 44
    nomusic = 45
    lkeep = 46
    distime = 47
    disgold = 48
    disprac = 49
    noparry = 50
    dishuth = 51
    disperc = 52
    carve = 53
    arenawatch = 54
    nogive = 55
    instruct = 56
    ghealth = 57
    ihealth = 58
    energize = 59
    count_ = 60


flag_traits(pref_flag, preference_bits)
