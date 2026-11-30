"""Generated from dbat/consts/playerflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = ["PlayerFlag", "player_bits"]

player_bits: Final = name_table(
    (
        "KILLER",
        "ROGUE",
        "FROZEN",
        "DONTSET",
        "WRITING",
        "MAILING",
        "CSH",
        "SITEOK",
        "MUTED",
        "NOTITLE",
        "DELETED",
        "LOADRM",
        "NO_WIZL",
        "NO_DEL",
        "INVST",
        "CRYO",
        "DEAD",
        "MID_AGE_POS",
        "MID_AGE_NEG",
        "OLD_AGE_POS",
        "OLD_AGE_NEG",
        "VEN_AGE_POS",
        "VEN_AGE_NEG",
        "RIP_OLD_AGE",
        "RARM",
        "LARM",
        "RLEG",
        "LLEG",
        "HEAD",
        "STAIL",
        "TAIL",
        "PILOTING",
        "CCONLY",
        "Spar",
        "Charging",
        "Trans1",
        "Trans2",
        "Trans3",
        "Trans4",
        "Trans5",
        "Trans6",
        "Absorb",
        "Repair",
        "Powsen",
        "POWERUP",
        "KO",
        "CRARM",
        "CLARM",
        "CRLEG",
        "CLLEG",
        "FPSSJ",
        "IMMORTALITY",
        "EYECLOSED",
        "DISGUISED",
        "BANDAGE",
        "PR",
        "HEALT",
        "FURY",
        "POSE",
        "OOZARU",
        "ABSORBED",
        "MULTP",
        "PDEATH",
        "THANDW",
        "SELFD",
        "SELFD2",
        "SPIRAL",
        "BIOGR",
        "LSSJ",
        "RLEARN",
        "FORGET",
        "TRANSMISSION",
        "FISHING",
        "GOOCHUNKS",
        "MULTIHIT",
        "AURALIGHT",
        "RDISPLAY",
        "ROBBED",
        "TAILH",
        "NOGROW",
    )
)


class PlayerFlag(GameFlag):
    """dbat/consts/playerflags.hpp"""

    KILLER = 0, "KILLER", "Player is a player-killer"
    THIEF = 1, "ROGUE", "Player is a player-thief"
    FROZEN = 2, "FROZEN", "Player is frozen"
    DONTSET = 3, "DONTSET", "Don't EVER set (ISNPC bit)"
    WRITING = 4, "WRITING", "Player writing (board/mail/olc)"
    MAILING = 5, "MAILING", "Player is writing mail"
    CRASH = 6, "CSH", "Player needs to be crash-saved"
    SITEOK = 7, "SITEOK", "Player has been site-cleared"
    NOSHOUT = 8, "MUTED", "Player not allowed to shout/goss"
    NOTITLE = 9, "NOTITLE", "Player not allowed to set title"
    DELETED = 10, "DELETED", "Player deleted - space reusable"
    LOADROOM = 11, "LOADRM", "Player uses nonstandard loadroom"
    NOWIZLIST = 12, "NO_WIZL", "Player shouldn't be on wizlist"
    NODELETE = 13, "NO_DEL", "Player shouldn't be deleted"
    INVSTART = 14, "INVST", "Player should enter game wizinvis"
    CRYO = 15, "CRYO", "Player is cryo-saved (purge prog)"
    NOTDEADYET = 16, "DEAD", "(R) Player being extracted."
    AGEMID_G = 17, "MID_AGE_POS", "Player has had pos of middle age"
    AGEMID_B = 18, "MID_AGE_NEG", "Player has had neg of middle age"
    AGEOLD_G = 19, "OLD_AGE_POS", "Player has had pos of old age"
    AGEOLD_B = 20, "OLD_AGE_NEG", "Player has had neg of old age"
    AGEVEN_G = 21, "VEN_AGE_POS", "Player has had pos of venerable age"
    AGEVEN_B = 22, "VEN_AGE_NEG", "Player has had neg of venerable age"
    OLDAGE = 23, "RIP_OLD_AGE", "Player is dead of old age"
    RARM = 24, "RARM", "Player has a right arm"
    LARM = 25, "LARM", "Player has a left arm"
    RLEG = 26, "RLEG", "Player has a right leg"
    LLEG = 27, "LLEG", "Player has a left leg"
    HEAD = 28, "HEAD", "Player has a head"
    STAIL = 29, "STAIL", "Player has a saiyan tail"
    TAIL = 30, "TAIL", "Player has a non-saiyan tail"
    PILOTING = 31, "PILOTING", "Player is sitting in the pilots chair"
    SKILLP = 32, "CCONLY", "Player made a good choice in CC"
    SPAR = 33, "Spar", "Player is in a spar stance"
    CHARGE = 34, "Charging", "Player is charging"
    TRANS1 = 35, "Trans1", "Transformation 1"
    TRANS2 = 36, "Trans2", "Transformation 2"
    TRANS3 = 37, "Trans3", "Transformation 3"
    TRANS4 = 38, "Trans4", "Transformation 4"
    TRANS5 = 39, "Trans5", "Transformation 5"
    TRANS6 = 40, "Trans6", "Transformation 6"
    ABSORB = 41, "Absorb", "Absorb model"
    REPAIR = 42, "Repair", "Repair model"
    SENSEM = 43, "Powsen", "Sense-Powersense model"
    POWERUP = 44, "POWERUP", "Powering Up"
    KNOCKED = 45, "KO", "Knocked OUT"
    CRARM = 46, "CRARM", "Cybernetic Right Arm"
    CLARM = 47, "CLARM", "Cybernetic Left Arm"
    CRLEG = 48, "CRLEG", "Cybernetic Right Leg"
    CLLEG = 49, "CLLEG", "Cybernetic Left Leg"
    FPSSJ = 50, "FPSSJ", "Full Power Super Saiyan"
    IMMORTAL = 51, "IMMORTALITY", "The player is immortal"
    EYEC = 52, "EYECLOSED", "The player has their eyes closed"
    DISGUISED = 53, "DISGUISED", "The player is disguised"
    BANDAGED = 54, "BANDAGE", "THe player has been bandaged"
    PR = 55, "PR", "Has had their potential released"
    HEALT = 56, "HEALT", "Is inside a healing tank"
    FURY = 57, "FURY", "Is in fury mode"
    POSE = 58, "POSE", "Ginyu Pose Effect - NO LONGER USED"
    OOZARU = 59, "OOZARU", ""
    ABSORBED = 60, "ABSORBED", ""
    MULTP = 61, "MULTP", ""
    PDEATH = 62, "PDEATH", ""
    THANDW = 63, "THANDW", ""
    SELFD = 64, "SELFD", ""
    SELFD2 = 65, "SELFD2", ""
    SPIRAL = 66, "SPIRAL", ""
    BIOGR = 67, "BIOGR", ""
    LSSJ = 68, "LSSJ", ""
    REPLEARN = 69, "RLEARN", ""
    FORGET = 70, "FORGET", ""
    TRANSMISSION = 71, "TRANSMISSION", ""
    FISHING = 72, "FISHING", ""
    GOOP = 73, "GOOCHUNKS", ""
    MULTIHIT = 74, "MULTIHIT", ""
    AURALIGHT = 75, "AURALIGHT", ""
    RDISPLAY = 76, "RDISPLAY", ""
    STOLEN = 77, "ROBBED", ""
    TAILHIDE = 78, "TAILH", "Hides tail for S & HB"
    NOGROW = 79, "NOGROW", "Halt Growth for S & HB"
