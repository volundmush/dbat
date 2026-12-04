"""What an attack is, how its damage counts, where it lands and how it ends: the names of combat's numbers."""

from __future__ import annotations

from enum import Enum, auto
from typing import Final

from dbat.consts import WearSlot
from dbat.game_enum import GameEnum
from dbat.skills import Skill

__all__ = ["AttackKind", "DamageSort", "Flight", "GroupAttack", "HitSpot", "Hold", "Outcome"]


class AttackKind(GameEnum):
    """What an attack is, to attack_damage() and to whoever made it last (Character.lastattack). A member is `NAME =
    id, label` and, for one of hand to hand, its range: the base, and what a power level is divided by for its low end
    and its high; or, for one of ki, what it adds per level of the attacker.

    Some stand for two attacks: BEAM is the shogekiha too, BALEFIRE the scatter shot, BIG_BANG the malice breaker, and
    KOUSENGAN the blessed hammer."""

    range: tuple[int, int, int] | None
    per_level: int
    physical: bool  # the strikes: what a combo is made of
    raged: bool  # what a halfbreed's fury helps by half, and keeps
    blow: bool  # what isn't ki to the mind's and the fighting style's part of the damage

    THROW = -50, "throw"
    COUNTER = -2, "counter"  # a punch that isn't the last attack
    WEAPON = -1, "weapon", (1, 1200, 1000)
    PUNCH = 0, "punch", (15, 1600, 1300)
    KICK = 1, "kick", (40, 1200, 1000)
    ELBOW = 2, "elbow", (100, 1300, 1050)
    KNEE = 3, "knee", (150, 1100, 1000)
    ROUNDHOUSE = 4, "roundhouse", (500, 1000, 800)
    UPPERCUT = 5, "uppercut", (350, 1100, 900)
    SLAM = 6, "slam", (8000, 800, 500)
    KIBALL = 7, "kiball"
    HEELDROP = 8, "heeldrop", (12500, 700, 400)
    KIBLAST = 9, "kiblast"
    BEAM = 10, "beam"
    TSUIHIDAN = 11, "tsuihidan", None, 500
    RENZOKOU = 12, "renzokou energy dan", None, 500
    KAMEHAMEHA = 13, "kamehameha", None, 800
    MASENKO = 14, "masenko", None, 1000
    DODONPA = 15, "dodonpa", None, 650
    GALIK_GUN = 16, "galik gun", None, 800
    DEATHBEAM = 17, "deathbeam", None, 650
    ERASER_CANNON = 18, "eraser cannon", None, 700
    TWIN_SLASH = 19, "twin slash", None, 650
    PSYCHIC_BLAST = 20, "psychic blast", None, 1200
    HONOO = 21, "honoo", None, 900
    DUAL_BEAM = 22, "dual beam", None, 600
    ROGAFUFUKEN = 23, "rogafufuken", None, 500
    BAKUHATSUHA = 24, "bakuhatsuha", None, 600
    KIENZAN = 25, "kienzan", None, 500
    TRIBEAM = 26, "tribeam", None, 800
    SPECIAL_BEAM_CANNON = 27, "special beam cannon", None, 1200
    FINAL_FLASH = 28, "final flash", None, 1500
    CRUSHER_BALL = 29, "crusher ball", None, 1200
    DARKNESS_DRAGON_SLASH = 30, "darkness dragon slash", None, 1000
    PSYCHIC_BARRAGE = 31, "psychic barrage", None, 1100
    HELL_FLASH = 32, "hell flash", None, 1400
    HELL_SPEAR_BLAST = 33, "hell spear blast", None, 700
    KAKUSANHA = 34, "kakusanha", None, 1050
    BALEFIRE = 35, "balefire", None, 1600
    BIG_BANG = 36, "big bang", None, 1100
    PHOENIX_SLASH = 37, "phoenix slash", None, 1200
    DEATHBALL = 38, "deathball", None, 1700
    SPIRIT_BALL = 39, "spirit ball", None, 900
    GENKI_DAMA = 40, "genki dama", None, 2000
    GENOCIDE = 41, "genocide", None, 2000
    KOUSENGAN = 42, "kousengan", None, 550
    WATER_SPIKES = 43, "water spikes", None, 1000
    SPIRAL_COMET = 44, "spiral comet", None, 1000  # its first blast
    SPIRAL_BLAST = 45, "spiral comet's blast", None, 1000  # and each after
    STAR_BREAKER = 46, "star breaker", None, 1400
    WATER_RAZOR = 47, "water razor", None, 900
    KOTEIRU_BAKUHA = 48, "koteiru bakuha", None, 900
    HELL_SPIRAL = 49, "hell spiral", None, 900
    SEISHOU_ENKO = 50, "seishou enko", None, 800
    BASH = 51, "bash", (1000, 700, 550)
    HEADBUTT = 52, "headbutt", (800, 900, 650)
    STAR_NOVA = 53, "star nova", None, 1600
    ZEN_BLADE_STRIKE = 54, "zen blade strike", None, 700
    SUNDERING_FORCE = 55, "sundering force", None, 700
    TAILWHIP = 56, "tailwhip", (400, 1100, 1000)
    LIGHT_GRENADE = 57, "light grenade", None, 1700
    FLOOD = 500, "flood"

    def __init__(
        self, id: int, label: str, range: tuple[int, int, int] | None = None, per_level: int = 0, *data: object
    ) -> None:
        self.range = range
        self.per_level = per_level
        self.physical = range is not None and label != "weapon"
        self.raged = self.physical and label != "tailwhip"
        self.blow = range is not None and label not in ("bash", "headbutt", "tailwhip")


class DamageSort(Enum):
    """How a Hit's damage counts. The physical sorts are the strikes' and weapons', the counterblow's too."""

    PHYSICAL = 0, True
    KI = 1, False
    COUNTER = 2, True  # a blow in answer to one: no part of a combo
    SHARED = 3, False  # what someone in a hold takes of the other's hit: neither a blow nor ki, where those differ

    bodily: bool  # whether it is a blow's

    def __init__(self, number: int, bodily: bool) -> None:
        self.bodily = bodily


class HitSpot(Enum):
    """Where a hit lands, which decides how hard it hurts and what worn there it can damage."""

    BODY = auto()
    HEAD = auto()
    ARM = auto()
    LEG = auto()

    @property
    def worn(self) -> tuple[WearSlot, ...]:
        """The worn places it can damage, by roll from 1."""
        return _WORN[self]


_WORN: Final = {
    HitSpot.BODY: (WearSlot.BODY, WearSlot.ABOUT, WearSlot.BACKPACK, WearSlot.SHOULDERS),
    HitSpot.HEAD: (
        WearSlot.HEAD, WearSlot.NECK_1, WearSlot.NECK_2, WearSlot.EAR_RIGHT, WearSlot.EAR_LEFT, WearSlot.EYE,
    ),
    HitSpot.ARM: (
        WearSlot.FINGER_RIGHT, WearSlot.FINGER_LEFT, WearSlot.ARMS, WearSlot.WRIST_RIGHT, WearSlot.WRIST_LEFT,
        WearSlot.HANDS, WearSlot.HANDS, WearSlot.HANDS,
    ),
    HitSpot.LEG: (WearSlot.LEGS, WearSlot.FEET, WearSlot.WAIST),
}  # fmt: skip


class Outcome(Enum):
    """How an attack ended, for the hooks that do something after one ends a certain way."""

    ZANZOKEN = auto()
    ABSORBED = auto()
    BLOCKED = auto()
    DODGED = auto()
    MISSED = auto()
    SPENT = auto()  # missed someone with no stamina left
    HIT = auto()
    OBJECT = auto()


class Flight(Enum):
    """How a ki attack that was dodged goes on."""

    STRAIGHT = auto()  # into the room
    HOMING = auto()  # after them, perhaps
    GUIDED = auto()  # turned around and sent back after them


class Hold(GameEnum):
    """How one grapples another: both have it (Character.grap has its number, 0 or -1 for none)."""

    HOLD = 1, "hold"  # from behind
    CHOKE = 2, "choke"
    GRAB = 3, "grab"  # by the arm, which leaves both free to fight
    WRAP = 4, "wrap"  # a majin's


class GroupAttack(GameEnum):
    """What 'combine' can join. A member is `NAME = id, label, skill`."""

    skill: Skill

    KAMEHAMEHA = 0, "Kamehameha", Skill.KAMEHAMEHA
    GALIK_GUN = 1, "Galik Gun", Skill.GALIK_GUN
    MASENKO = 2, "Masenko", Skill.MASENKO
    DEATHBEAM = 3, "Deathbeam", Skill.DEATHBEAM
    HONOO = 4, "Honoo", Skill.HONOO
    TWIN_SLASH = 5, "Twin Slash", Skill.TWIN_SLASH
    HELL_FLASH = 6, "Hell Flash", Skill.HELL_FLASH
    PSYCHIC_BLAST = 7, "Psychic Blast", Skill.PSYCHIC_BLAST
    CRUSHER_BALL = 8, "Crusher Ball", Skill.CRUSHER_BALL
    WATER_SPIKES = 9, "Water Spikes", Skill.WATER_SPIKES
    TRIBEAM = 10, "Tribeam", Skill.TRIBEAM
    STAR_BREAKER = 11, "Star Breaker", Skill.STARNOVA  # quirk: goes by the star nova's skill
    SEISHOU_ENKO = 12, "Seishou Enko", Skill.SEISHOU_ENKO
    RENZOKOU_ENERGY_DAN = 13, "Renzokou Energy Dan", Skill.RENZOKOU_ENERGY_DAN

    def __init__(self, id: int, label: str, skill: Skill) -> None:
        self.skill = skill

    @property
    def word(self) -> str:
        """What players call it by."""
        return self.label.lower()
