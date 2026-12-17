#!/usr/bin/env python3
"""One-off (PORT_HISTORY.md §8.6): writes py/src/dbat/races.py and py/src/dbat/senseis.py, a class per race and per
sensei, their data read from the old tables and functions (which a test then checks them against).

    py/.venv/bin/python tools/gen_race_classes.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "py" / "src"))

from dbat import consts as c  # noqa: E402
from dbat.entities.character_utils import race_get_size  # noqa: E402
from dbat.systems import class_ as C  # noqa: E402
from dbat.systems import races as R  # noqa: E402

RACES = [  # (constant, class name) by id, the constants as the old RACE_* had them
    ("HUMAN", "Human"), ("SAIYAN", "Saiyan"), ("ICER", "Icer"), ("KONATSU", "Konatsu"), ("NAMEK", "Namekian"),
    ("MUTANT", "Mutant"), ("KANASSAN", "Kanassan"), ("HALFBREED", "Halfbreed"), ("BIO", "BioAndroid"),
    ("ANDROID", "Android"), ("DEMON", "Demon"), ("MAJIN", "Majin"), ("KAI", "Kai"), ("TRUFFLE", "Truffle"),
    ("HOSHIJIN", "Hoshijin"), ("ANIMAL", "Animal"), ("SAIBA", "Saiba"), ("SERPENT", "Serpent"), ("OGRE", "Ogre"),
    ("YARDRATIAN", "Yardratian"), ("ARLIAN", "Arlian"), ("DRAGON", "Dragon"), ("MECHANICAL", "Mechanical"),
    ("SPIRIT", "Spirit"),
]  # fmt: skip

SENSEIS = [  # (constant, class name, key) by id
    ("ROSHI", "Roshi", "roshi"), ("PICCOLO", "Piccolo", "piccolo"), ("KRANE", "Krane", "krane"),
    ("NAIL", "Nail", "nail"), ("BARDOCK", "Bardock", "bardock"), ("GINYU", "Ginyu", "ginyu"),
    ("FRIEZA", "Frieza", "frieza"), ("TAPION", "Tapion", "tapion"), ("ANDSIX", "Android16", "android_16"),
    ("DABURA", "Dabura", "dabura"), ("KABITO", "Kibito", "kibito"), ("JINTO", "Jinto", "jinto"),
    ("TSUNA", "Tsuna", "tsuna"), ("KURZAK", "Kurzak", "kurzak"),
    ("ASSASSIN", "Assassin", "assassin"), ("BLACKGUARD", "Blackguard", "blackguard"),
    ("DRAGON_DISCIPLE", "DragonDisciple", "dragon_disciple"), ("DUELIST", "Duelist", "duelist"),
    ("DWARVEN_DEFENDER", "DwarvenDefender", "dwarven_defender"), ("ELDRITCH_KNIGHT", "EldritchKnight", "eldritch_knight"),
    ("HIEROPHANT", "Hierophant", "hierophant"), ("HORIZON_WALKER", "HorizonWalker", "horizon_walker"),
    ("LOREMASTER", "Loremaster", "loremaster"), ("MYSTIC_THEURGE", "MysticTheurge", "mystic_theurge"),
    ("SHADOWDANCER", "Shadowdancer", "shadowdancer"), ("THAUMATURGIST", "Thaumaturgist", "thaumaturgist"),
    ("NPC_EXPERT", "Expert", "expert"), ("NPC_ADEPT", "Adept", "adept"), ("NPC_COMMONER", "Commoner", "commoner"),
    ("NPC_ARISTOCRAT", "Aristocrat", "aristocrat"), ("NPC_WARRIOR", "Warrior", "warrior"),
]  # fmt: skip

RACE_HEAD = '''"""The races (PORT_HISTORY.md §8.6): a class each, `class Saiyan(Race)`, one shared instance each, reached as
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

{constants}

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
'''

OVERRIDES = {
    "SAIYAN": '''
    def max_transform_tier(self, ch: char_data) -> int:
        return 2 if _plr(ch, PlayerFlag.LSSJ) else 4

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("saiyan_trans_bonus_legendary" if _plr(ch, PlayerFlag.LSSJ) else "saiyan_trans_bonus")
''',
    "NAMEK": '''
    def allows_sex(self, sex: int) -> bool:
        return sex == SEX_NEUTRAL
''',
    "BIO": '''
    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: char_data) -> int:
        return SOFTCAP_VARIABLE

    def form_names(self, ch: char_data) -> tuple[tuple[str, int], ...]:
        return (("mature", 1), ("semi-perfect", 2), ("perfect", 3), ("super-perfect", 4))
''',
    "MAJIN": '''
    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: char_data) -> int:
        return SOFTCAP_VARIABLE

    def form_names(self, ch: char_data) -> tuple[tuple[str, int], ...]:
        return (("affinity", 1), ("super", 2), ("true", 3))
''',
    "ANDROID": '''
    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_FIXED if _plr(ch, PlayerFlag.ABSORB) else SOFT_CAP_VARIABLE

    def soft_cap_type(self, ch: char_data) -> int:
        return SOFTCAP_FIXED if _plr(ch, PlayerFlag.ABSORB) else SOFTCAP_VARIABLE

    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("android_trans_bonus_sense" if _plr(ch, PlayerFlag.SENSEM) else "android_trans_bonus")

    def form_names(self, ch: char_data) -> tuple[tuple[str, int], ...]:
        return (("1.0", 1), ("2.0", 2), ("3.0", 3), ("4.0", 4), ("5.0", 5), ("6.0", 6))
''',
    "DEMON": '''
    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_DEMON
''',
    "KANASSAN": '''
    def soft_caps(self, ch: char_data) -> tuple[int, ...]:
        return SOFT_CAP_DEMON
''',
}

TABLES = {"HUMAN": "human_trans_bonus", "NAMEK": "namekian_trans_bonus", "ICER": "icer_trans_bonus",
          "KONATSU": "konatsu_trans_bonus", "MUTANT": "mutant_trans_bonus", "HALFBREED": "halfbreed_trans_bonus",
          "BIO": "bio_trans_bonus", "MAJIN": "majin_trans_bonus", "KAI": "kai_trans_bonus",
          "TRUFFLE": "truffle_trans_bonus"}  # fmt: skip
MAX_TIER = {"HUMAN": 4, "ICER": 4, "NAMEK": 4, "BIO": 4, "TRUFFLE": 3, "MUTANT": 3, "HALFBREED": 3, "MAJIN": 3,
            "KAI": 3, "KONATSU": 3, "ANDROID": 6}  # fmt: skip


def q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def races() -> str:
    constants = "\n".join(f"    {const}: ClassVar[{cls}]" for const, cls in RACES)
    out = [RACE_HEAD.replace('{constants}', constants)]
    default_hw = ((141, 147, 135), 26, (46, 54, 39), 89)
    for r, (const, cls) in enumerate(RACES):
        lines = [f"\n\nclass {cls}(Race):"]
        lines.append(f"    id, key, name = {r}, {q(c.race_names[r])}, {q(R.race_name(r))}")
        lines.append(f"    pc_name, lower_name, abbrev = {q(c.pc_race_types[r])}, {q(c.race_names[r])}, {q(c.race_abbrevs[r])}")
        if not R.race_is_playable(r):
            lines.append("    playable = False")
        if not R.race_can_be_mimiced(r):
            lines.append("    mimicable = False")
        if R.race_can_transform(r):
            lines.append("    can_transform = True")
        if R.race_can_revert(r):
            lines.append("    can_revert = True")
        if not R.race_has_noisy_transformations(r):
            lines.append("    noisy_transformations = False")
        lines.append(f"    size = {race_get_size(r)}")
        hw = R._HW_INFO[r]  # noqa: SLF001
        if hw != default_hw:
            lines.append(f"    heights, height_die, weights, weight_factor = {hw[0]}, {hw[1]}, {hw[2]}, {hw[3]}")
        lines.append(f"    body_parts = {tuple(R.race_bodyparts[r])}")
        if const in MAX_TIER and const != "SAIYAN":
            lines.append(f"    max_transform = {MAX_TIER[const]}")
        body = OVERRIDES.get(const, "")
        if const in TABLES:
            body += f'''
    def trans_table(self, ch: char_data) -> list[transform_bonus]:
        return _table("{TABLES[const]}")
'''
        out.append("\n".join(lines) + "\n" + body.rstrip("\n") + ("\n" if body else ""))
    out.append("\n\n" + "\n".join(f"Race.{const} = cast({cls}, Race.by_id({r}))" for r, (const, cls) in enumerate(RACES)) + "\n")
    return "".join(out)


SENSEI_HEAD = '''"""The senseis (PORT_HISTORY.md §8.6): a class each, `class Roshi(Sensei)`, one shared instance each, reached as
`Sensei.ROSHI`, `Sensei.by_id(0)` (the legacy files' number), `Sensei.by_key("roshi")` and `Sensei.all()`.

Commoner is the catch-all for whoever has or needs no sensei: bland, and no player may choose it. The ids are only for
the files: compare senseis by identity (`ch.sensei is Sensei.ROSHI`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, cast

if TYPE_CHECKING:
    from dbat.races import Race

__all__ = ["Sensei"]


class Sensei:
    """A sensei's rules. Subclasses set the data and override what differs."""

    id: ClassVar[int]
    key: ClassVar[str]  # its name in a future save format
    name: ClassVar[str]  # as it's shown: "Android 16"
    pc_name: ClassVar[str]  # the old pc_class_types
    lower_name: ClassVar[str]  # the old class_names
    abbrev: ClassVar[str]  # the old class_abbrevs: "An"
    short: ClassVar[str] = "??"  # who's two letters: "16"
    exists: ClassVar[bool] = True  # a real sensei (the d20 classes aren't)
    pc_ok: ClassVar[bool] = True  # may a player choose it
    only_race: ClassVar[str | None] = None  # the one race it teaches, by key; None for every race but androids

    _by_id: ClassVar[dict[int, Sensei]] = {}
    _by_key: ClassVar[dict[str, Sensei]] = {}

{constants}

    def __init_subclass__(cls) -> None:
        super().__init_subclass__()
        if "id" in cls.__dict__:
            sensei = cls()
            Sensei._by_id[cls.id] = sensei
            Sensei._by_key[cls.key] = sensei

    @classmethod
    def by_id(cls, n: int) -> Sensei | None:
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

    def __repr__(self) -> str:
        return f"Sensei.{self.key.upper()}"

    def available_for(self, race: Race) -> bool:
        """Whether it teaches the race: its one race, or every race but androids."""
        return race.key == self.only_race if self.only_race is not None else race.key != "android"
'''

ONLY = {"ANDSIX": "android", "DABURA": "demon", "TSUNA": "kanassan", "KURZAK": "arlian", "JINTO": "hoshijin"}


def senseis() -> str:
    constants = "\n".join(f"    {const}: ClassVar[{cls}]" for const, cls, _ in SENSEIS)
    out = [SENSEI_HEAD.replace('{constants}', constants)]
    for s, (const, cls, key) in enumerate(SENSEIS):
        lines = [f"\n\nclass {cls}(Sensei):"]
        lines.append(f"    id, key, name = {s}, {q(key)}, {q(C.sensei_name(s))}")
        lines.append(f"    pc_name, lower_name, abbrev = {q(c.pc_class_types[s])}, {q(c.class_names[s])}, {q(c.class_abbrevs[s])}")
        if C._sensei_abbr(s) != "??":  # noqa: SLF001
            lines.append(f"    short = {q(C._sensei_abbr(s))}")  # noqa: SLF001
        if not C.sensei_exists(s):
            lines.append("    exists = False")
        if not C.sensei_is_pc_ok(s):
            lines.append("    pc_ok = False")
        if const in ONLY:
            lines.append(f'    only_race = "{ONLY[const]}"')
        out.append("\n".join(lines) + "\n")
    out.append("\n\n" + "\n".join(f"Sensei.{const} = cast({cls}, Sensei.by_id({s}))" for s, (const, cls, _) in enumerate(SENSEIS)) + "\n")
    return "".join(out)


def main() -> int:
    (ROOT / "py/src/dbat/races.py").write_text(races(), encoding="utf-8")
    (ROOT / "py/src/dbat/senseis.py").write_text(senseis(), encoding="utf-8")
    print("written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
