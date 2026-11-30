"""Generated from dbat/consts/prefflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = ["PrefFlag", "preference_bits"]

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


class PrefFlag(GameFlag):
    """dbat/consts/prefflags.hpp"""

    BRIEF = 0, "BRIEF", "Room descs won't normally be shown"
    COMPACT = 1, "COMPACT", "No extra CRLF pair before prompts"
    DEAF = 2, "DEAF", "Can't hear shouts"
    NOTELL = 3, "NO_TELL", "Can't receive tells"
    DISPHP = 4, "D_HP", "Display hit points in prompt"
    DISPMANA = 5, "D_MANA", "Display mana points in prompt"
    DISPMOVE = 6, "D_MOVE", "Display move points in prompt"
    AUTOEXIT = 7, "AUTOEX", "Display exits in a room"
    NOHASSLE = 8, "NO_HASS", "Aggr mobs won't attack"
    QUEST = 9, "QUEST", "On quest"
    SUMMONABLE = 10, "SUMN", "Can be summoned"
    NOREPEAT = 11, "NO_REP", "No repetition of comm commands"
    HOLYLIGHT = 12, "LIGHT", "Can see in dark"
    COLOR = 13, "COLOR", "Color"
    SPARE = 14, "SPARE", "Used to be second color bit"
    NOWIZ = 15, "NO_WIZ", "Can't hear wizline"
    LOG1 = 16, "L1", "On-line System Log (low bit)"
    LOG2 = 17, "L2", "On-line System Log (high bit)"
    NOAUCT = 18, "NO_AUC", "Can't hear auction channel"
    NOGOSS = 19, "NO_GOS", "Can't hear gossip channel"
    NOGRATZ = 20, "NO_GTZ", "Can't hear grats channel"
    ROOMFLAGS = 21, "RMFLG", "Can see room flags (ROOM_x)"
    DISPAUTO = 22, "D_AUTO", "Show prompt HP, MP, MV when < 30%."
    CLS = 23, "CLS", "Clear screen in OasisOLC"
    BUILDWALK = 24, "BLDWLK", "Build new rooms when walking"
    AFK = 25, "AFK", "Player is AFK"
    AUTOLOOT = 26, "AUTOLOOT", "Loot everything from a corpse"
    AUTOGOLD = 27, "AUTOGOLD", "Loot gold from a corpse"
    AUTOSPLIT = 28, "AUTOSPLIT", "Split gold with group"
    FULL_EXIT = 29, "FULL_AUTOEX", "Shows full autoexit details"
    AUTOSAC = 30, "AUTOSAC", "Sacrifice a corpse"
    AUTOMEM = 31, "AUTOMEM", "Memorize spells"
    VIEWORDER = 32, "VIEWORDER", "if you want to see the newest first"
    NOCOMPRESS = 33, "NO_COMPRESS", "If you want to force MCCP2 off"
    AUTOASSIST = 34, "AUTOASSIST", "Auto-assist toggle"
    DISPKI = 35, "D_KI", "Display ki points in prompt"
    DISPEXP = 36, "D_EXP", "Display exp points in prompt"
    DISPTNL = 37, "D_TNL", "Display TNL exp points in prompt"
    TEST = 38, "TESTING", "Sets triggers safety off for imms"
    HIDE = 39, "WHOHIDE", "Hide on who from other mortals"
    NMWARN = 40, "NOMAILW", "No mail warning"
    HINTS = 41, "HINTS", "Receives hints"
    FURY = 42, "FURYM", "Sees fury meter"
    NODEC = 43, "NODEC", ""
    NOEQSEE = 44, "NOEQSEE", ""
    NOMUSIC = 45, "NOMUSIC", ""
    LKEEP = 46, "LKEEP", ""
    DISTIME = 47, "DISTIME", "Part of Prompt Options"
    DISGOLD = 48, "DISGOLD", "Part of Prompt Options"
    DISPRAC = 49, "DISPRAC", "Part of Prompt Options"
    NOPARRY = 50, "NOPARRY", ""
    DISHUTH = 51, "H-T", "Part of Prompt Options"
    DISPERC = 52, "PERCENT", "Part of Prompt Options"
    CARVE = 53, "CARVE", ""
    ARENAWATCH = 54, "ARENAW", ""
    NOGIVE = 55, "NOGIVE", ""
    INSTRUCT = 56, "INSTRUCT", ""
    GHEALTH = 57, "GHEALTH", ""
    IHEALTH = 58, "IHEALTH", ""
    ENERGIZE = 59, "ENERGIZE", ""
