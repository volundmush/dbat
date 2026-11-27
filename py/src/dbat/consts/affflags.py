"""Generated from dbat/consts/affflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flag_set import flag_family, flag_traits
from dbat.name_table import name_table

__all__ = ["aff_flag", "affected_bits"]

affected_bits: Final = name_table(
    (
        "",
        "BLIND",
        "INVIS",
        "DET-ALIGN",
        "DET-INVIS",
        "DET-MAGIC",
        "SENSE-LIFE",
        "WATWALK",
        "BARRIER",
        "GROUP",
        "CURSE",
        "INFRAVISION",
        "POISON",
        "WEAKENED",
        "PROT-GOOD",
        "SLEEP",
        "NO_TRACK",
        "UNDEAD",
        "STONED",
        "SNEAK",
        "HIDE",
        "UNUSED",
        "CHARM",
        "FLYING",
        "WATER-BREATH",
        "ANGELIC",
        "ETHEREAL",
        "MAGICONLY",
        "NEXTPARTIAL",
        "NEXTNOACT",
        "STUNNED",
        "TAME",
        "CDEATH",
        "SPIRIT",
        "STONESKIN",
        "SUMMONED",
        "CELESTIAL",
        "FIENDISH",
        "FIRESHIELD",
        "LOW_LIGHT",
        "ZANZOKEN",
        "KO",
        "MIGHT",
        "FLEX",
        "GENIUS",
        "BLESS",
        "BURNT",
        "BURNED",
        "MBREAK",
        "HASS",
        "FS",
        "PARALYZE",
        "INFUSED",
        "ENLIGHT",
        "FROZOWNED",
        "FIRESHIELD",
        "ENSNARED",
        "HAYASA",
        "PURSUED",
        "WITHERED",
        "HYDROZAP",
        "POSITION",
        "SHOCKED",
        "METAMORPH",
        "HEALING-GLOW",
        "ALGIZ RUNE",
        "OAGAZ RUNE",
        "WUNJO RUNE",
        "PURISAZ RUNE",
        "ASHED",
        "PUKED",
        "LIQUEFIED",
        "SHELLED",
        "IMMUNITY",
        "SPIRITCONTROL",
        "KYODAIKA",
        "STARPHASE",
        "SPECIAL POSE",
        "SHADOW STITCH",
    )
)


class aff_flag(flag_family):
    dontuse = 0
    blind = 1
    invisible = 2
    detect_align = 3
    detect_invis = 4
    detect_magic = 5
    sense_life = 6
    waterwalk = 7
    sanctuary = 8
    group = 9
    curse = 10
    infravision = 11
    poison = 12
    weakened_state = 13
    protect_good = 14
    sleep = 15
    notrack = 16
    undead = 17
    paralyze = 18
    sneak = 19
    hide = 20
    unused20 = 21
    charm = 22
    flying = 23
    waterbreath = 24
    angelic = 25
    ethereal = 26
    magiconly = 27
    nextpartial = 28
    nextnoaction = 29
    stunned = 30
    tamed = 31
    cdeath = 32
    spirit = 33
    stoneskin = 34
    summoned = 35
    celestial = 36
    fiendish = 37
    fire_shield = 38
    low_light = 39
    zanzoken = 40
    knocked = 41
    might = 42
    flex = 43
    genius = 44
    bless = 45
    burnt = 46
    burned = 47
    mbreak = 48
    hass = 49
    future = 50
    para = 51
    infuse = 52
    enlighten = 53
    frozen = 54
    fireshield = 55
    ensnared = 56
    hayasa = 57
    pursuit = 58
    wither = 59
    hydrozap = 60
    position = 61
    shocked = 62
    metamorph = 63
    healglow = 64
    earmor = 65
    echains = 66
    wunjo = 67
    potent = 68
    ashed = 69
    puked = 70
    liquefied = 71
    shell = 72
    immunity = 73
    spiritcontrol = 74
    kyodaika = 75
    starphase = 76
    special_pose = 77
    shadow_stitch = 78
    count_ = 79


flag_traits(aff_flag, affected_bits)
