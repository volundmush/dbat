"""Generated from dbat/consts/tradeflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["trade_flag", "trade_letters"]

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


class trade_flag(flag_family):
    nogood = 0
    noevil = 1
    noneutral = 2
    nowizard = 3
    nocleric = 4
    norogue = 5
    nofighter = 6
    nohuman = 7
    noicer = 8
    nosaiyan = 9
    nokonatsu = 10
    nonamek = 11
    nomutant = 12
    nokanassan = 13
    nobio = 14
    noandroid = 15
    nodemon = 16
    nomajin = 17
    nokai = 18
    notruffle = 19
    nogoblin = 20
    noanimal = 21
    noorc = 22
    nosnake = 23
    notroll = 24
    nohalfbreed = 25
    nominotaur = 26
    nokobold = 27
    nolizardfolk = 28
    nomonk = 29
    nopaladin = 30
    unused = 31
    onlywizard = 32
    onlycleric = 33
    onlyrogue = 34
    onlyfighter = 35
    onlymonk = 36
    onlypaladin = 37
    nosorcerer = 38
    nodruid = 39
    nobard = 40
    noranger = 41
    nobarbarian = 42
    onlysorcerer = 43
    onlydruid = 44
    onlybard = 45
    onlyranger = 46
    onlybarbarian = 47
    onlyarcane_archer = 48
    onlyarcane_trickster = 49
    onlyarchmage = 50
    onlyassassin = 51
    onlyblackguard = 52
    onlydragon_disciple = 53
    onlyduelist = 54
    onlydwarven_defender = 55
    onlyeldritch_knight = 56
    onlyhierophant = 57
    onlyhorizon_walker = 58
    onlyloremaster = 59
    onlymystic_theurge = 60
    onlyshadowdancer = 61
    onlythaumaturgist = 62
    noarcane_archer = 63
    noarcane_trickster = 64
    noarchmage = 65
    noassassin = 66
    noblackguard = 67
    nodragon_disciple = 68
    noduelist = 69
    nodwarven_defender = 70
    noeldritch_knight = 71
    nohierophant = 72
    nohorizon_walker = 73
    noloremaster = 74
    nomystic_theurge = 75
    noshadowdancer = 76
    nothaumaturgist = 77
    nobroken = 78
    count_ = 79


flag_traits(trade_flag, trade_letters)
