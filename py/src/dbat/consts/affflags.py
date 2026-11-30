"""Generated from dbat/consts/affflags.hpp by tools/gen_py_consts.py: don't edit."""

from __future__ import annotations

from typing import Final

from dbat.flags import GameFlag
from dbat.name_table import name_table

__all__ = ["AffFlag", "affected_bits"]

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


class AffFlag(GameFlag):
    """dbat/consts/affflags.hpp"""

    DONTUSE = 0, "", "DON'T USE!"
    BLIND = 1, "BLIND", "(R) Char is blind"
    INVISIBLE = 2, "INVIS", "Char is invisible"
    DETECT_ALIGN = 3, "DET-ALIGN", "Char is sensitive to align"
    DETECT_INVIS = 4, "DET-INVIS", "Char can see invis chars"
    DETECT_MAGIC = 5, "DET-MAGIC", "Char is sensitive to magic"
    SENSE_LIFE = 6, "SENSE-LIFE", "Char can sense hidden life"
    WATERWALK = 7, "WATWALK", "Char can walk on water"
    SANCTUARY = 8, "BARRIER", "Char protected by sanct."
    GROUP = 9, "GROUP", "(R) Char is grouped"
    CURSE = 10, "CURSE", "Char is cursed"
    INFRAVISION = 11, "INFRAVISION", "Char can see in dark"
    POISON = 12, "POISON", "(R) Char is poisoned"
    WEAKENED_STATE = 13, "WEAKENED", "Char protected from evil"
    PROTECT_GOOD = 14, "PROT-GOOD", "Char protected from good"
    SLEEP = 15, "SLEEP", "(R) Char magically asleep"
    NOTRACK = 16, "NO_TRACK", "Char can't be tracked"
    UNDEAD = 17, "UNDEAD", "Char is undead"
    PARALYZE = 18, "STONED", "Char is paralized"
    SNEAK = 19, "SNEAK", "Char can move quietly"
    HIDE = 20, "HIDE", "Char is hidden"
    UNUSED20 = 21, "UNUSED", "Room for future expansion"
    CHARM = 22, "CHARM", "Char is charmed"
    FLYING = 23, "FLYING", "Char is flying"
    WATERBREATH = 24, "WATER-BREATH", "Char can breath non O2"
    ANGELIC = 25, "ANGELIC", "Char is an angelic being"
    ETHEREAL = 26, "ETHEREAL", "Char is ethereal"
    MAGICONLY = 27, "MAGICONLY", "Char only hurt by magic"
    NEXTPARTIAL = 28, "NEXTPARTIAL", "Next action cannot be full"
    NEXTNOACTION = 29, "NEXTNOACT", "Next action cannot attack (took full action between rounds)"
    STUNNED = 30, "STUNNED", "Char is stunned"
    TAMED = 31, "TAME", "Char has been tamed"
    CDEATH = 32, "CDEATH", "Char is undergoing creeping death"
    SPIRIT = 33, "SPIRIT", "Char has no body"
    STONESKIN = 34, "STONESKIN", "Char has temporary DR"
    SUMMONED = 35, "SUMMONED", "Char is summoned (i.e. transient"
    CELESTIAL = 36, "CELESTIAL", "Char is celestial"
    FIENDISH = 37, "FIENDISH", "Char is fiendish"
    FIRE_SHIELD = 38, "FIRESHIELD", "Char has fire shield"
    LOW_LIGHT = 39, "LOW_LIGHT", "Char has low light eyes"
    ZANZOKEN = 40, "ZANZOKEN", "Char is ready to zanzoken"
    KNOCKED = 41, "KO", "Char is knocked OUT!"
    MIGHT = 42, "MIGHT", "Strength +3"
    FLEX = 43, "FLEX", "Agility +3"
    GENIUS = 44, "GENIUS", "Intelligence +3"
    BLESS = 45, "BLESS", "Bless for better regen"
    BURNT = 46, "BURNT", "Disintergrated corpse"
    BURNED = 47, "BURNED", "Burned by honoo or similar skill"
    MBREAK = 48, "MBREAK", "Can't charge while flagged"
    HASS = 49, "HASS", "Does double punch damage"
    FUTURE = 50, "FS", "Future Sight"
    PARA = 51, "PARALYZE", "Real Paralyze"
    INFUSE = 52, "INFUSED", "Ki infused attacks"
    ENLIGHTEN = 53, "ENLIGHT", "Enlighten"
    FROZEN = 54, "FROZOWNED", "They got frozededed"
    FIRESHIELD = 55, "FIRESHIELD", "They have a blazing personality"
    ENSNARED = 56, "ENSNARED", "They have silk ensnaring their arms!"
    HAYASA = 57, "HAYASA", "They are speedy!"
    PURSUIT = 58, "PURSUED", "Being followed"
    WITHER = 59, "WITHERED", "Their body is withered"
    HYDROZAP = 60, "HYDROZAP", "Custom Skill Kanso Suru"
    POSITION = 61, "POSITION", "Better combat position"
    SHOCKED = 62, "SHOCKED", "Psychic Shock"
    METAMORPH = 63, "METAMORPH", "Metamorphisis, Demon's Ripoff Custom Skill"
    HEALGLOW = 64, "HEALING-GLOW", "Healing Glow"
    EARMOR = 65, "ALGIZ RUNE", "Ethereal Armor"
    ECHAINS = 66, "OAGAZ RUNE", "Ethereal Chains"
    WUNJO = 67, "WUNJO RUNE", "Wunjo rune"
    POTENT = 68, "PURISAZ RUNE", "Purisaz rune"
    ASHED = 69, "ASHED", "Leaves ash"
    PUKED = 70, "PUKED", ""
    LIQUEFIED = 71, "LIQUEFIED", ""
    SHELL = 72, "SHELLED", ""
    IMMUNITY = 73, "IMMUNITY", ""
    SPIRITCONTROL = 74, "SPIRITCONTROL", ""
    KYODAIKA = 75, "KYODAIKA", "Kyodaika"
    STARPHASE = 76, "STARPHASE", ""
    SPECIAL_POSE = 77, "SPECIAL POSE", ""
    SHADOW_STITCH = 78, "SHADOW STITCH", ""
