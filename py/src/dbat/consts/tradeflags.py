"""Generated from dbat/consts/tradeflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = ["TradeFlag", "trade_letters"]

trade_letters: Final = name_table(
    (
        "No Good",
        "No Evil",
        "No Neutral",
        "No Roshi",
        "No Piccolo",
        "No Krane",
        "No Nail",
        "No Human",
        "No Icer",
        "No Saiyan",
        "No Konatsu",
        "No Namek",
        "No Mutant",
        "No Kanassan",
        "No Bio",
        "No Android",
        "No Demon",
        "No Majin",
        "No Kai",
        "No Truffle",
        "No Goblin",
        "No Animal",
        "No Orc",
        "No Snake",
        "No Halfbreed",
        "No Minotaur",
        "No Kobold",
        "No Lizardfolk",
        "No Bardock",
        "No Ginyu",
        "UNUSED",
        "Must be Roshi",
        "Must be Piccolo",
        "Must be Krane",
        "Must be Nail",
        "Must be Bardock",
        "Must be Ginyu",
        "No Frieza",
        "No Tapion",
        "No Android 16",
        "No Dabura",
        "No Kabito",
        "Must be Frieza",
        "Must be Tapion",
        "Must be Android 16",
        "Must be Dabura",
        "Must be Kabito",
        "Must be Jinto",
        "Must be Tsuna",
        "Must be Kurzak",
        "Must be Assassin",
        "Must be Blackguard",
        "Must be Dragon Disciple",
        "Must be Duelist",
        "Must be Dwarven Defender",
        "Must be Eldritch Knight",
        "Must be Hierophant",
        "Must be Horizon Walker",
        "Must be Loremaster",
        "Must be Mystic Theurge",
        "Must be Shadowdancer",
        "Must be Thaumaturgist",
        "No Jinto",
        "No Tsuna",
        "No Kurzak",
        "No Assassin",
        "No Blackguard",
        "No Dragon Disciple",
        "No Duelist",
        "No Dwarven Defender",
        "No Eldritch Knight",
        "No Hierophant",
        "No Horizon Walker",
        "No Loremaster",
        "No Mystic Theurge",
        "No Shadowdancer",
        "No Thaumaturgist",
    )
)


class TradeFlag(GameFlag):
    """dbat/consts/tradeflags.hpp"""

    NOGOOD = 0, "No Good", ""
    NOEVIL = 1, "No Evil", ""
    NONEUTRAL = 2, "No Neutral", ""
    NOWIZARD = 3, "No Roshi", ""
    NOCLERIC = 4, "No Piccolo", ""
    NOROGUE = 5, "No Krane", ""
    NOFIGHTER = 6, "No Nail", ""
    NOHUMAN = 7, "No Human", ""
    NOICER = 8, "No Icer", ""
    NOSAIYAN = 9, "No Saiyan", ""
    NOKONATSU = 10, "No Konatsu", ""
    NONAMEK = 11, "No Namek", ""
    NOMUTANT = 12, "No Mutant", ""
    NOKANASSAN = 13, "No Kanassan", ""
    NOBIO = 14, "No Bio", ""
    NOANDROID = 15, "No Android", ""
    NODEMON = 16, "No Demon", ""
    NOMAJIN = 17, "No Majin", ""
    NOKAI = 18, "No Kai", ""
    NOTRUFFLE = 19, "No Truffle", ""
    NOGOBLIN = 20, "No Goblin", ""
    NOANIMAL = 21, "No Animal", ""
    NOORC = 22, "No Orc", ""
    NOSNAKE = 23, "No Snake", ""
    NOTROLL = 24, "No Halfbreed", ""
    NOHALFBREED = 25, "No Minotaur", ""
    NOMINOTAUR = 26, "No Kobold", ""
    NOKOBOLD = 27, "No Lizardfolk", ""
    NOLIZARDFOLK = 28, "No Bardock", ""
    NOMONK = 29, "No Ginyu", ""
    NOPALADIN = 30, "UNUSED", ""
    UNUSED = 31, "Must be Roshi", ""
    ONLYWIZARD = 32, "Must be Piccolo", ""
    ONLYCLERIC = 33, "Must be Krane", ""
    ONLYROGUE = 34, "Must be Nail", ""
    ONLYFIGHTER = 35, "Must be Bardock", ""
    ONLYMONK = 36, "Must be Ginyu", ""
    ONLYPALADIN = 37, "No Frieza", ""
    NOSORCERER = 38, "No Tapion", ""
    NODRUID = 39, "No Android 16", ""
    NOBARD = 40, "No Dabura", ""
    NORANGER = 41, "No Kabito", ""
    NOBARBARIAN = 42, "Must be Frieza", ""
    ONLYSORCERER = 43, "Must be Tapion", ""
    ONLYDRUID = 44, "Must be Android 16", ""
    ONLYBARD = 45, "Must be Dabura", ""
    ONLYRANGER = 46, "Must be Kabito", ""
    ONLYBARBARIAN = 47, "Must be Jinto", ""
    ONLYARCANE_ARCHER = 48, "Must be Tsuna", ""
    ONLYARCANE_TRICKSTER = 49, "Must be Kurzak", ""
    ONLYARCHMAGE = 50, "Must be Assassin", ""
    ONLYASSASSIN = 51, "Must be Blackguard", ""
    ONLYBLACKGUARD = 52, "Must be Dragon Disciple", ""
    ONLYDRAGON_DISCIPLE = 53, "Must be Duelist", ""
    ONLYDUELIST = 54, "Must be Dwarven Defender", ""
    ONLYDWARVEN_DEFENDER = 55, "Must be Eldritch Knight", ""
    ONLYELDRITCH_KNIGHT = 56, "Must be Hierophant", ""
    ONLYHIEROPHANT = 57, "Must be Horizon Walker", ""
    ONLYHORIZON_WALKER = 58, "Must be Loremaster", ""
    ONLYLOREMASTER = 59, "Must be Mystic Theurge", ""
    ONLYMYSTIC_THEURGE = 60, "Must be Shadowdancer", ""
    ONLYSHADOWDANCER = 61, "Must be Thaumaturgist", ""
    ONLYTHAUMATURGIST = 62, "No Jinto", ""
    NOARCANE_ARCHER = 63, "No Tsuna", ""
    NOARCANE_TRICKSTER = 64, "No Kurzak", ""
    NOARCHMAGE = 65, "No Assassin", ""
    NOASSASSIN = 66, "No Blackguard", ""
    NOBLACKGUARD = 67, "No Dragon Disciple", ""
    NODRAGON_DISCIPLE = 68, "No Duelist", ""
    NODUELIST = 69, "No Dwarven Defender", ""
    NODWARVEN_DEFENDER = 70, "No Eldritch Knight", ""
    NOELDRITCH_KNIGHT = 71, "No Hierophant", ""
    NOHIEROPHANT = 72, "No Horizon Walker", ""
    NOHORIZON_WALKER = 73, "No Loremaster", ""
    NOLOREMASTER = 74, "No Mystic Theurge", ""
    NOMYSTIC_THEURGE = 75, "No Shadowdancer", ""
    NOSHADOWDANCER = 76, "No Thaumaturgist", ""
    NOTHAUMATURGIST = 77, None, ""
    NOBROKEN = 78, None, ""
