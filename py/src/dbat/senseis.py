"""The senseis (PYTHON_PORT.md §8.6): a class each, `class Roshi(Sensei)`, one shared instance each, reached as
`Sensei.ROSHI`, `Sensei.by_id(0)` (the legacy files' number), `Sensei.by_key("roshi")` and `Sensei.all()`.

Commoner is the catch-all for whoever has or needs no sensei: bland, and no player may choose it. The ids are only for
the files: compare senseis by identity (`ch.sensei is Sensei.ROSHI`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, cast

lazy from dbat.entities.character_utils import SENSEI_ROOMS, SENSEI_START_ROOMS
lazy from dbat.vnum import room_vnum

if TYPE_CHECKING:
    from dbat.entities import Character
    from dbat.races import Race

__all__ = ["Sensei"]

_LEGACY_IDS = frozenset((*range(14, 28), 29, 30))  # the d20 and NPC classes, all Commoner


class Sensei:
    """A sensei's rules. Subclasses set the data and override what differs."""

    id: ClassVar[int]
    key: ClassVar[str]  # its name in a future save format
    name: ClassVar[str]  # as it's shown: "Android 16"
    pc_name: ClassVar[str]  # the old pc_class_types
    lower_name: ClassVar[str]  # the old class_names
    abbrev: ClassVar[str]  # the old class_abbrevs: "An"
    style: ClassVar[str] = "\n"  # its martial art ("\n", past the old table's end, for Commoner: a quirk kept)
    short: ClassVar[str] = "??"  # who's two letters: "16"
    pc_ok: ClassVar[bool] = True  # may a player choose it
    only_race: ClassVar[str | None] = None  # the one race it teaches, by key; None for every race but androids

    _by_id: ClassVar[dict[int, Sensei]] = {}
    _by_key: ClassVar[dict[str, Sensei]] = {}

    ROSHI: ClassVar[Roshi]
    PICCOLO: ClassVar[Piccolo]
    KRANE: ClassVar[Krane]
    NAIL: ClassVar[Nail]
    BARDOCK: ClassVar[Bardock]
    GINYU: ClassVar[Ginyu]
    FRIEZA: ClassVar[Frieza]
    TAPION: ClassVar[Tapion]
    ANDSIX: ClassVar[Android16]
    DABURA: ClassVar[Dabura]
    KABITO: ClassVar[Kibito]
    JINTO: ClassVar[Jinto]
    TSUNA: ClassVar[Tsuna]
    KURZAK: ClassVar[Kurzak]
    COMMONER: ClassVar[Commoner]

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if "id" in cls.__dict__:
            sensei = cls()
            Sensei._by_id[cls.id] = sensei
            Sensei._by_key[cls.key] = sensei

    @classmethod
    def by_id(cls, n: int) -> Sensei | None:
        """The sensei of that number in the legacy files. The old d20 and NPC classes' numbers (14 to 27, 29 and 30),
        which no sensei teaches, are Commoner's now."""
        if n in _LEGACY_IDS:
            return Sensei.COMMONER
        return Sensei._by_id.get(n)

    @classmethod
    def by_key(cls, key: str) -> Sensei | None:
        return Sensei._by_key.get(key)

    @classmethod
    def all(cls) -> list[Sensei]:
        """Every sensei, in the order of their ids."""
        return [Sensei._by_id[n] for n in sorted(Sensei._by_id)]

    def __str__(self) -> str:
        return self.name

    def matches(self, ch: Character) -> bool:
        """Whether ch's sensei is this one (for the tables that pair a test with what it brings)."""
        return ch.sensei is self

    # One shared instance each: copying one (a mob made from its prototype copies every field) keeps that instance,
    # so `is` still compares.
    def __copy__(self) -> Sensei:
        return self

    def __deepcopy__(self, memo: object) -> Sensei:
        return self

    def __repr__(self) -> str:
        return f"Sensei.{self.key.upper()}"

    def available_for(self, race: Race) -> bool:
        """Whether it teaches the race: its one race, or every race but androids."""
        return race.key == self.only_race if self.only_race is not None else race.key != "android"

    def location_id(self) -> room_vnum:
        """Where the sensei of class s_id teaches (300 for none)."""
        return room_vnum(SENSEI_ROOMS.get(self, 300))

    def start_room(self) -> room_vnum:
        return room_vnum(SENSEI_START_ROOMS.get(self, 300))

    def gravity_tolerance(self) -> int:
        return 10 if self == Sensei.BARDOCK else 0


class Roshi(Sensei):
    id, key, name = 0, "roshi", "Roshi"
    style = "Kame Arts"
    pc_name, lower_name, abbrev = "Roshi", "roshi", "Ro"
    short = "Ro"


class Piccolo(Sensei):
    id, key, name = 1, "piccolo", "Piccolo"
    style = "Demon Taijutsu"
    pc_name, lower_name, abbrev = "Piccolo", "piccolo", "Pi"
    short = "Pi"


class Krane(Sensei):
    id, key, name = 2, "krane", "Krane"
    style = "Crane Arts"
    pc_name, lower_name, abbrev = "Krane", "krane", "Kr"
    short = "Kr"


class Nail(Sensei):
    id, key, name = 3, "nail", "Nail"
    style = "Tranquil Palm"
    pc_name, lower_name, abbrev = "Nail", "nail", "Na"
    short = "Na"


class Bardock(Sensei):
    id, key, name = 4, "bardock", "Bardock"
    style = "Brutal Beast"
    pc_name, lower_name, abbrev = "Bardock", "bardock", "Ba"
    short = "Ba"


class Ginyu(Sensei):
    id, key, name = 5, "ginyu", "Ginyu"
    style = "Flaunted Style"
    pc_name, lower_name, abbrev = "Ginyu", "ginyu", "Gi"
    short = "Gi"


class Frieza(Sensei):
    id, key, name = 6, "frieza", "Frieza"
    style = "Frozen Fist"
    pc_name, lower_name, abbrev = "Frieza", "frieza", "Fr"
    short = "Fr"


class Tapion(Sensei):
    id, key, name = 7, "tapion", "Tapion"
    style = "Shadow Grappling"
    pc_name, lower_name, abbrev = "Tapion", "tapion", "Ta"
    short = "Ta"


class Android16(Sensei):
    id, key, name = 8, "android_16", "Android 16"
    style = "Iron Hand"
    pc_name, lower_name, abbrev = "Android 16", "android 16", "An"
    short = "16"
    only_race = "android"


class Dabura(Sensei):
    id, key, name = 9, "dabura", "Dabura"
    style = "Devil Dance"
    pc_name, lower_name, abbrev = "Dabura", "dabura", "Da"
    short = "Da"
    only_race = "demon"


class Kibito(Sensei):
    id, key, name = 10, "kibito", "Kibito"
    style = "Gentle Fist"
    pc_name, lower_name, abbrev = "Kibito", "kibito", "Ki"
    short = "Ki"


class Jinto(Sensei):
    id, key, name = 11, "jinto", "Jinto"
    style = "Star's Radiance"
    pc_name, lower_name, abbrev = "Jinto", "jinto", "Ji"
    short = "Ji"
    only_race = "hoshijin"


class Tsuna(Sensei):
    id, key, name = 12, "tsuna", "Tsuna"
    style = "Sacred Tsunami"
    pc_name, lower_name, abbrev = "Tsuna", "tsuna", "Ts"
    short = "Ts"
    only_race = "kanassan"


class Kurzak(Sensei):
    id, key, name = 13, "kurzak", "Kurzak"
    style = "Adaptive Taijutsu"
    pc_name, lower_name, abbrev = "Kurzak", "kurzak", "Ku"
    short = "Kurzak"
    only_race = "arlian"


class Commoner(Sensei):
    id, key, name = 28, "commoner", "Commoner"
    pc_name, lower_name, abbrev = "Commoner", "normal", "Co"
    short = "--"
    pc_ok = False


Sensei.ROSHI = cast(Roshi, Sensei.by_id(0))
Sensei.PICCOLO = cast(Piccolo, Sensei.by_id(1))
Sensei.KRANE = cast(Krane, Sensei.by_id(2))
Sensei.NAIL = cast(Nail, Sensei.by_id(3))
Sensei.BARDOCK = cast(Bardock, Sensei.by_id(4))
Sensei.GINYU = cast(Ginyu, Sensei.by_id(5))
Sensei.FRIEZA = cast(Frieza, Sensei.by_id(6))
Sensei.TAPION = cast(Tapion, Sensei.by_id(7))
Sensei.ANDSIX = cast(Android16, Sensei.by_id(8))
Sensei.DABURA = cast(Dabura, Sensei.by_id(9))
Sensei.KABITO = cast(Kibito, Sensei.by_id(10))
Sensei.JINTO = cast(Jinto, Sensei.by_id(11))
Sensei.TSUNA = cast(Tsuna, Sensei.by_id(12))
Sensei.KURZAK = cast(Kurzak, Sensei.by_id(13))
Sensei.COMMONER = cast(Commoner, Sensei.by_id(28))
