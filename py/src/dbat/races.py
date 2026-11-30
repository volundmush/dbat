"""The races (PYTHON_PORT.md §8.6): a class each, `class Saiyan(Race)`, one shared instance each, reached as
`Race.SAIYAN`, `Race.by_id(1)` (the legacy files' number), `Race.by_key("saiyan")` and `Race.all()`.

A race's plain data are class attributes; where races behave differently, a method each overrides. The ids are only
for the files: compare races by identity (`ch.race is Race.SAIYAN`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, cast

from dbat.consts import SEX_NEUTRAL, PlayerFlag

if TYPE_CHECKING:
    from dbat.structs import char_data, transform_bonus

__all__ = ["Race"]

SOFTCAP_FIXED = 0
SOFTCAP_VARIABLE = 1
SOFT_CAP_VARIABLE = (1500, 4500, 15000, 45000, 60000, 240000, 600000, 750000, 2400000, 4500000)
SOFT_CAP_FIXED = (500, 1500, 5000, 15000, 20000, 80000, 200000, 250000, 800000, 1500000)
SOFT_CAP_DEMON = (500, 1500, 5000, 25000, 40000, 100000, 250000, 300000, 1000000, 2000000)

_TWO_FORMS = (("first", 1), ("second", 2))
_THREE_FORMS = (("first", 1), ("second", 2), ("third", 3))
_FOUR_FORMS = (("first", 1), ("second", 2), ("third", 3), ("fourth", 4))


def _plr(ch: char_data, flag: PlayerFlag) -> bool:
    """A player's flag (an NPC, with no player data, has none)."""
    return ch.player_specials is not None and flag in ch.player_specials.player_flags


class Race:
    """A race's rules. Subclasses set the data and override what differs."""

    id: ClassVar[int]
    key: ClassVar[str]  # its name in a future save format
    name: ClassVar[str]  # as it's shown: "BioAndroid"
    pc_name: ClassVar[str]  # the old pc_race_types: "Bioandroid"
    lower_name: ClassVar[str]  # the old race_names: "bioandroid"
    abbrev: ClassVar[str]  # the old race_abbrevs: "Bio"
    playable: ClassVar[bool] = True
    mimicable: ClassVar[bool] = True
    rpp_cost: ClassVar[int] = 0  # what choosing it costs (nothing: the old table is commented out)
    can_transform: ClassVar[bool] = False
    can_revert: ClassVar[bool] = False
    noisy_transformations: ClassVar[bool] = True
    size: ClassVar[int]
    # Taken from the SRD under OGL, in metric: heights (cm) by sex; 2d(height_die) added; weights (kg) by sex; the
    # added height * weight_factor / 100 added to the weight
    heights: ClassVar[tuple[int, int, int]] = (141, 147, 135)
    height_die: ClassVar[int] = 26
    weights: ClassVar[tuple[int, int, int]] = (46, 54, 39)
    weight_factor: ClassVar[int] = 89
    body_parts: ClassVar[tuple[int, ...]]  # by wear position, 1 where the race has the part
    max_transform: ClassVar[int] = 0  # the highest form's tier

    _by_id: ClassVar[dict[int, Race]] = {}
    _by_key: ClassVar[dict[str, Race]] = {}

    HUMAN: ClassVar[Human]
    SAIYAN: ClassVar[Saiyan]
    ICER: ClassVar[Icer]
    KONATSU: ClassVar[Konatsu]
    NAMEK: ClassVar[Namekian]
    MUTANT: ClassVar[Mutant]
    KANASSAN: ClassVar[Kanassan]
    HALFBREED: ClassVar[Halfbreed]
    BIO: ClassVar[BioAndroid]
    ANDROID: ClassVar[Android]
    DEMON: ClassVar[Demon]
    MAJIN: ClassVar[Majin]
    KAI: ClassVar[Kai]
    TRUFFLE: ClassVar[Truffle]
    HOSHIJIN: ClassVar[Hoshijin]
    ANIMAL: ClassVar[Animal]
    SAIBA: ClassVar[Saiba]
    SERPENT: ClassVar[Serpent]
    OGRE: ClassVar[Ogre]
    YARDRATIAN: ClassVar[Yardratian]
    ARLIAN: ClassVar[Arlian]
    DRAGON: ClassVar[Dragon]
    MECHANICAL: ClassVar[Mechanical]
    SPIRIT: ClassVar[Spirit]

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if "id" in cls.__dict__:
            race = cls()
            Race._by_id[cls.id] = race
            Race._by_key[cls.key] = race

    @classmethod
    def by_id(cls, n: int) -> Race | None:
        return Race._by_id.get(n)

    @classmethod
    def by_key(cls, key: str) -> Race | None:
        return Race._by_key.get(key)

    @classmethod
    def all(cls) -> list[Race]:
        """Every race, in the order of their ids."""
        return [Race._by_id[n] for n in sorted(Race._by_id)]

    def __str__(self) -> str:
        return self.name

    def matches(self, ch: char_data) -> bool:
        """Whether ch's race is this one (for the tables that pair a test with what it brings)."""
        return ch.race is self

    # One shared instance each: copying one (a mob made from its prototype copies every field) keeps that instance,
    # so `is` still compares.
    def __copy__(self) -> Race:
        return self

    def __deepcopy__(self, memo: object) -> Race:
        return self

    def __repr__(self) -> str:
        return f"Race.{self.key.upper()}"

    def allows_sex(self, sex: int) -> bool:
        return True

    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_FIXED

    def soft_cap_type(self, ch: char_data) -> int:
        return SOFTCAP_FIXED

    def max_transform_tier(self, ch: char_data) -> int:
        return self.max_transform

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        """The race's forms by tier; none for a race without them."""
        return []

    def form_names(self, ch: char_data) -> tuple[tuple[str, int], ...]:
        """The names 'transform <form>' takes, with their tiers; none for a race without forms."""
        return {2: _TWO_FORMS, 3: _THREE_FORMS, 4: _FOUR_FORMS}.get(self.max_transform_tier(ch), ())


def _table(name: str) -> list[transform_bonus]:
    from dbat.systems import races

    table: list[transform_bonus] = getattr(races, name)
    return table


class Human(Race):
    id, key, name = 0, "human", "Human"
    pc_name, lower_name, abbrev = "Human", "human", "Hum"
    can_transform = True
    can_revert = True
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 4

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("human_trans_bonus")


class Saiyan(Race):
    id, key, name = 1, "saiyan", "Saiyan"
    pc_name, lower_name, abbrev = "Saiyan", "saiyan", "Sai"
    can_transform = True
    can_revert = True
    size = 4
    heights, height_die, weights, weight_factor = (140, 147, 135), 26, (46, 54, 39), 89
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)

    def max_transform_tier(self, ch: char_data) -> int:
        return 2 if _plr(ch, PlayerFlag.LSSJ) else 4

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("saiyan_trans_bonus_legendary" if _plr(ch, PlayerFlag.LSSJ) else "saiyan_trans_bonus")


class Icer(Race):
    id, key, name = 2, "icer", "Icer"
    pc_name, lower_name, abbrev = "Icer", "icer", "Ice"
    mimicable = False
    can_transform = True
    can_revert = True
    size = 4
    heights, height_die, weights, weight_factor = (100, 111, 95), 10, (17, 18, 16), 18
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 4

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("icer_trans_bonus")


class Konatsu(Race):
    id, key, name = 3, "konatsu", "Konatsu"
    pc_name, lower_name, abbrev = "Konatsu", "konatsu", "Kon"
    can_transform = True
    can_revert = True
    size = 4
    heights, height_die, weights, weight_factor = (121, 124, 109), 20, (52, 59, 45), 125
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("konatsu_trans_bonus")


class Namekian(Race):
    id, key, name = 4, "namekian", "Namekian"
    pc_name, lower_name, abbrev = "Namekian", "namekian", "Nam"
    mimicable = False
    can_transform = True
    can_revert = True
    size = 4
    heights, height_die, weights, weight_factor = (137, 140, 135), 20, (40, 45, 36), 89
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 4

    def allows_sex(self, sex: int) -> bool:
        return sex == SEX_NEUTRAL

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("namekian_trans_bonus")


class Mutant(Race):
    id, key, name = 5, "mutant", "Mutant"
    pc_name, lower_name, abbrev = "Mutant", "mutant", "Mut"
    can_transform = True
    can_revert = True
    size = 4
    heights, height_die, weights, weight_factor = (141, 150, 140), 10, (46, 54, 39), 89
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("mutant_trans_bonus")


class Kanassan(Race):
    id, key, name = 6, "kanassan", "Kanassan"
    pc_name, lower_name, abbrev = "Kanassan", "kanassan", "Kan"
    size = 4
    heights, height_die, weights, weight_factor = (135, 135, 135), 15, (37, 39, 36), 63
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)

    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_DEMON


class Halfbreed(Race):
    id, key, name = 7, "halfbreed", "Halfbreed"
    pc_name, lower_name, abbrev = "Halfbreed", "halfbreed", "H-B"
    can_transform = True
    can_revert = True
    size = 4
    heights, height_die, weights, weight_factor = (141, 147, 135), 30, (59, 68, 50), 125
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("halfbreed_trans_bonus")


class BioAndroid(Race):
    id, key, name = 8, "bioandroid", "BioAndroid"
    pc_name, lower_name, abbrev = "Bioandroid", "bioandroid", "Bio"
    mimicable = False
    can_transform = True
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 4

    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: char_data) -> int:
        return SOFTCAP_VARIABLE

    def form_names(self, ch: char_data) -> tuple[tuple[str, int], ...]:
        return (("mature", 1), ("semi-perfect", 2), ("perfect", 3), ("super-perfect", 4))

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("bio_trans_bonus")


class Android(Race):
    id, key, name = 9, "android", "Android"
    pc_name, lower_name, abbrev = "Android", "android", "And"
    can_transform = True
    noisy_transformations = False
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 6

    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_FIXED if _plr(ch, PlayerFlag.ABSORB) else SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: char_data) -> int:
        return SOFTCAP_FIXED if _plr(ch, PlayerFlag.ABSORB) else SOFTCAP_VARIABLE

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("android_trans_bonus_sense" if _plr(ch, PlayerFlag.SENSEM) else "android_trans_bonus")

    def form_names(self, ch: char_data) -> tuple[tuple[str, int], ...]:
        return (("1.0", 1), ("2.0", 2), ("3.0", 3), ("4.0", 4), ("5.0", 5), ("6.0", 6))


class Demon(Race):
    id, key, name = 10, "demon", "Demon"
    pc_name, lower_name, abbrev = "Demon", "demon", "Dem"
    mimicable = False
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)

    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_DEMON


class Majin(Race):
    id, key, name = 11, "majin", "Majin"
    pc_name, lower_name, abbrev = "Majin", "majin", "Maj"
    mimicable = False
    can_transform = True
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: char_data) -> int:
        return SOFTCAP_VARIABLE

    def form_names(self, ch: char_data) -> tuple[tuple[str, int], ...]:
        return (("affinity", 1), ("super", 2), ("true", 3))

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("majin_trans_bonus")


class Kai(Race):
    id, key, name = 12, "kai", "Kai"
    pc_name, lower_name, abbrev = "Kai", "kai", "Kai"
    can_transform = True
    can_revert = True
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("kai_trans_bonus")


class Truffle(Race):
    id, key, name = 13, "truffle", "Truffle"
    pc_name, lower_name, abbrev = "Truffle", "truffle", "Tru"
    can_transform = True
    size = 3
    heights, height_die, weights, weight_factor = (40, 50, 45), 16, (16, 24, 9), 8
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)
    max_transform = 3

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("truffle_trans_bonus")


class Hoshijin(Race):
    id, key, name = 14, "hoshijin", "Hoshijin"
    pc_name, lower_name, abbrev = "Hoshijin", "hoshijin", "Hos"
    mimicable = False
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


class Animal(Race):
    id, key, name = 15, "animal", "Animal"
    pc_name, lower_name, abbrev = "animal", "animal", "Ict"
    playable = False
    mimicable = False
    size = 0
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Saiba(Race):
    id, key, name = 16, "saiba", "Saiba"
    pc_name, lower_name, abbrev = "Saiba", "saiba", "Sab"
    playable = False
    mimicable = False
    size = 5
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Serpent(Race):
    id, key, name = 17, "serpent", "Serpent"
    pc_name, lower_name, abbrev = "Serpent", "serpent", "Ser"
    playable = False
    mimicable = False
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Ogre(Race):
    id, key, name = 18, "ogre", "Ogre"
    pc_name, lower_name, abbrev = "Ogre", "ogre", "Trl"
    playable = False
    mimicable = False
    size = 5
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Yardratian(Race):
    id, key, name = 19, "yardratian", "Yardratian"
    pc_name, lower_name, abbrev = "Yardratian", "yardratian", "Dra"
    playable = False
    mimicable = False
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Arlian(Race):
    id, key, name = 20, "arlian", "Arlian"
    pc_name, lower_name, abbrev = "Arlian", "arlian", "Arl"
    mimicable = False
    size = 4
    body_parts = (0, 1, 1, 1, 1, 0, 1, 1, 0, 0, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


class Dragon(Race):
    id, key, name = 21, "dragon", "Dragon"
    pc_name, lower_name, abbrev = "Dragon", "dragon", "Mnd"
    playable = False
    mimicable = False
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1)


class Mechanical(Race):
    id, key, name = 22, "mechanical", "Mechanical"
    pc_name, lower_name, abbrev = "mechanical", "mechanical", "Mec"
    playable = False
    mimicable = False
    size = 4
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


class Spirit(Race):
    id, key, name = 23, "spirit", "Spirit"
    pc_name, lower_name, abbrev = "Spirit", "spirit", "Spi"
    playable = False
    mimicable = False
    size = 2
    body_parts = (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1)


Race.HUMAN = cast(Human, Race.by_id(0))
Race.SAIYAN = cast(Saiyan, Race.by_id(1))
Race.ICER = cast(Icer, Race.by_id(2))
Race.KONATSU = cast(Konatsu, Race.by_id(3))
Race.NAMEK = cast(Namekian, Race.by_id(4))
Race.MUTANT = cast(Mutant, Race.by_id(5))
Race.KANASSAN = cast(Kanassan, Race.by_id(6))
Race.HALFBREED = cast(Halfbreed, Race.by_id(7))
Race.BIO = cast(BioAndroid, Race.by_id(8))
Race.ANDROID = cast(Android, Race.by_id(9))
Race.DEMON = cast(Demon, Race.by_id(10))
Race.MAJIN = cast(Majin, Race.by_id(11))
Race.KAI = cast(Kai, Race.by_id(12))
Race.TRUFFLE = cast(Truffle, Race.by_id(13))
Race.HOSHIJIN = cast(Hoshijin, Race.by_id(14))
Race.ANIMAL = cast(Animal, Race.by_id(15))
Race.SAIBA = cast(Saiba, Race.by_id(16))
Race.SERPENT = cast(Serpent, Race.by_id(17))
Race.OGRE = cast(Ogre, Race.by_id(18))
Race.YARDRATIAN = cast(Yardratian, Race.by_id(19))
Race.ARLIAN = cast(Arlian, Race.by_id(20))
Race.DRAGON = cast(Dragon, Race.by_id(21))
Race.MECHANICAL = cast(Mechanical, Race.by_id(22))
Race.SPIRIT = cast(Spirit, Race.by_id(23))
