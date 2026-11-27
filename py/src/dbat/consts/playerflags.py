"""Generated from dbat/consts/playerflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["player_bits", "player_flag"]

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


class player_flag(flag_family):
    killer = 0
    thief = 1
    frozen = 2
    dontset = 3
    writing = 4
    mailing = 5
    crash = 6
    siteok = 7
    noshout = 8
    notitle = 9
    deleted = 10
    loadroom = 11
    nowizlist = 12
    nodelete = 13
    invstart = 14
    cryo = 15
    notdeadyet = 16
    agemid_g = 17
    agemid_b = 18
    ageold_g = 19
    ageold_b = 20
    ageven_g = 21
    ageven_b = 22
    oldage = 23
    rarm = 24
    larm = 25
    rleg = 26
    lleg = 27
    head = 28
    stail = 29
    tail = 30
    piloting = 31
    skillp = 32
    spar = 33
    charge = 34
    trans1 = 35
    trans2 = 36
    trans3 = 37
    trans4 = 38
    trans5 = 39
    trans6 = 40
    absorb = 41
    repair = 42
    sensem = 43
    powerup = 44
    knocked = 45
    crarm = 46
    clarm = 47
    crleg = 48
    clleg = 49
    fpssj = 50
    immortal = 51
    eyec = 52
    disguised = 53
    bandaged = 54
    pr = 55
    healt = 56
    fury = 57
    pose = 58
    oozaru = 59
    absorbed = 60
    multp = 61
    pdeath = 62
    thandw = 63
    selfd = 64
    selfd2 = 65
    spiral = 66
    biogr = 67
    lssj = 68
    replearn = 69
    forget = 70
    transmission = 71
    fishing = 72
    goop = 73
    multihit = 74
    auralight = 75
    rdisplay = 76
    stolen = 77
    tailhide = 78
    nogrow = 79
    count_ = 80


flag_traits(player_flag, player_bits)
