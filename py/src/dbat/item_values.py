"""An object's values by name (the migration's M0): what each of the 16 numbers means for each item type, and the
values as the files, the panel and the database hold them, a name for each, instead of by place.

`ITEM_VALUES[type]` is the type's fields, each a name at a place with what kind of thing it is. `named_values()`
gives an object's values by name, and `positional_values()` gives them back by place; the two keep every value as it
was: a number that names nothing in its family stays a number, and a value at a place no field names is kept by its
place (the files' `unnamed_values`)."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum, auto
from typing import Final

from dbat.consts import (
    NUM_OBJ_VAL_POSITIONS,
    VAL_ALL_HEALTH,
    VAL_ALL_MATERIAL,
    VAL_ALL_MAXHEALTH,
    VAL_ARMOR_APPLYAC,
    VAL_ARMOR_CHECK,
    VAL_ARMOR_MAXDEXMOD,
    VAL_ARMOR_SKILL,
    VAL_ARMOR_SPELLFAIL,
    VAL_BOARD_ERASE,
    VAL_BOARD_READ,
    VAL_BOARD_WRITE,
    VAL_CONTAINER_CAPACITY,
    VAL_CONTAINER_CORPSE,
    VAL_CONTAINER_FLAGS,
    VAL_CONTAINER_KEY,
    VAL_CONTROL_ENGINE,
    VAL_CONTROL_FUEL,
    VAL_CONTROL_FUEL_TICKS,
    VAL_CONTROL_VEHICLE,
    VAL_CORPSE_LARM,
    VAL_CORPSE_LLEG,
    VAL_CORPSE_RLEG,
    VAL_DOOR_DCHIDE,
    VAL_DOOR_DCLOCK,
    VAL_DRINKCON_CAPACITY,
    VAL_DRINKCON_HOWFULL,
    VAL_DRINKCON_LIQUID,
    VAL_DRINKCON_POISON,
    VAL_FISHPOLE_BAIT,
    VAL_FOOD_EXPBONUS,
    VAL_FOOD_FOODVAL,
    VAL_FOOD_MAXFOODVAL,
    VAL_FOOD_POISON,
    VAL_FOOD_PSBONUS,
    VAL_GROWTH,
    VAL_HATCH_DEST,
    VAL_HATCH_FLAGS,
    VAL_HATCH_KEY,
    VAL_HATCH_OUTSIDE,
    VAL_HATCH_SPOT,
    VAL_KEY_KEYCODE,
    VAL_LIGHT_HOURS,
    VAL_LIGHT_TIME,
    VAL_MATGOAL,
    VAL_MATURITY,
    VAL_MAXMATURE,
    VAL_MONEY_SIZE,
    VAL_NOTE_LANGUAGE,
    VAL_OTHER_GRADE,
    VAL_OTHER_INK,
    VAL_PORTAL_APPEAR,
    VAL_PORTAL_DEST,
    VAL_PORTAL_FLAGS,
    VAL_PORTAL_KEY,
    VAL_POTION_LEVEL,
    VAL_POTION_SPELL1,
    VAL_POTION_SPELL2,
    VAL_POTION_SPELL3,
    VAL_SCROLL_LEVEL,
    VAL_SCROLL_SPELL1,
    VAL_SCROLL_SPELL2,
    VAL_SCROLL_SPELL3,
    VAL_SOILQ,
    VAL_STAFF_CHARGES,
    VAL_STAFF_LEVEL,
    VAL_STAFF_MAXCHARGES,
    VAL_STAFF_SPELL,
    VAL_TRAP_HITPOINTS,
    VAL_TRAP_SPELL,
    VAL_VEHICLE_APPEAR,
    VAL_VEHICLE_FLAGS,
    VAL_VEHICLE_KEY,
    VAL_VEHICLE_ROOM,
    VAL_WAND_CHARGES,
    VAL_WAND_LEVEL,
    VAL_WAND_MAXCHARGES,
    VAL_WAND_SPELL,
    VAL_WATERLEVEL,
    VAL_WEAPON_CRITRANGE,
    VAL_WEAPON_CRITTYPE,
    VAL_WEAPON_DAMDICE,
    VAL_WEAPON_DAMSIZE,
    VAL_WEAPON_DAMTYPE,
    VAL_WEAPON_SKILL,
    VAL_WINDOW_FLAGS,
    VAL_WINDOW_KEY,
    VAL_WINDOW_UNUSED1,
    VAL_WINDOW_UNUSED4,
    VAL_WORN_LEVEL,
    AttackType,
    ContainerFlag,
    ItemType,
    Liquid,
    Material,
    WeaponType,
    armor_type,
    crit_type,
)
from dbat.flags import GameFlag
from dbat.game_enum import GameEnum
from dbat.name_table import NameTable
from dbat.skills import Spell

__all__ = [
    "ITEM_VALUES",
    "NamedValue",
    "ValueField",
    "ValueKind",
    "WrongValues",
    "named_values",
    "positional_values",
]

type NamedValue = int | str | list[str] | None


class WrongValues(ValueError):
    """Values by name that an item type hasn't, or that aren't what its fields are."""


class ValueKind(Enum):
    NUMBER = auto()  # a number, within low and high if they're given
    CHOICE = auto()  # one of a family, by name (a number that names none stays a number)
    TABLE = auto()  # one of a table's labels, by name, its place in the table the number
    ATTACK = auto()  # a weapon's attack type, by name, its number() the number
    FLAGS = auto()  # flags of a family, by name
    OBJECT = auto()  # an object's number; none (-1) is null
    PLACE = auto()  # a room's number; none (-1) is null


@dataclass(frozen=True, slots=True)
class ValueField:
    """A value of an item type: its name, its place in the 16, what kind of thing it is, and what it is called."""

    name: str
    at: int
    title: str
    kind: ValueKind = ValueKind.NUMBER
    family: type[GameEnum] | type[GameFlag] | None = None  # a CHOICE's or FLAGS's
    table: NameTable | None = None  # a TABLE's
    none: bool = False  # a CHOICE's -1 is null (no spell)
    low: int | None = None
    high: int | None = None

    def names(self) -> list[str]:
        """The names a CHOICE, TABLE, ATTACK or FLAGS value may be, in order."""
        match self.kind:
            case ValueKind.CHOICE | ValueKind.FLAGS:
                assert self.family is not None
                return [m.name.lower() for m in self.family if m.name is not None]
            case ValueKind.TABLE:
                assert self.table is not None
                return [_table_name(label) for label in self.table]
            case ValueKind.ATTACK:
                return [a.name.lower() for a in AttackType.of_weapons()]
            case _:
                return []

    def titles(self) -> list[str]:
        """What each of names() is called."""
        match self.kind:
            case ValueKind.CHOICE | ValueKind.FLAGS:
                assert self.family is not None
                return [str(m.label or m.name).capitalize() for m in self.family if m.name is not None]
            case ValueKind.TABLE:
                assert self.table is not None
                return list(self.table)
            case ValueKind.ATTACK:
                return [a.label for a in AttackType.of_weapons()]
            case _:
                return []


def _table_name(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


# ---- each item type's values ----

_F = ValueField
_K = ValueKind
_COMMON: Final = (
    _F("health", VAL_ALL_HEALTH, "Health (its quality, in oedit)"),
    _F("max_health", VAL_ALL_MAXHEALTH, "Most health"),
    _F("material", VAL_ALL_MATERIAL, "Material", _K.CHOICE, Material),
)
_DOOR: Final = (
    _F("lock_dc", VAL_DOOR_DCLOCK, "Difficulty to pick its lock"),
    _F("hide_dc", VAL_DOOR_DCHIDE, "Difficulty to find it"),
)


def _flags(at: int) -> ValueField:
    return _F("flags", at, "Flags (closed, locked...)", _K.FLAGS, ContainerFlag)


def _key(at: int) -> ValueField:
    return _F("key", at, "Key to unlock it (none: no key)", _K.OBJECT)


def _spell(name: str, at: int, title: str) -> ValueField:
    return _F(name, at, title, _K.CHOICE, Spell, none=True)


def _spells(level: int, one: int, two: int, three: int) -> tuple[ValueField, ...]:
    return (
        _F("level", level, "Spell level"),
        _spell("spell1", one, "First spell"),
        _spell("spell2", two, "Second spell"),
        _spell("spell3", three, "Third spell"),
    )


def _charged(level: int, most: int, charges: int, spell: int) -> tuple[ValueField, ...]:
    return (
        _F("level", level, "Spell level"),
        _F("max_charges", most, "Most charges"),
        _F("charges", charges, "Charges left", low=0, high=20),
        _spell("spell", spell, "Spell"),
    )


def _drink(capacity: int, full: int, liquid: int, poison: int) -> tuple[ValueField, ...]:
    return (
        _F("capacity", capacity, "Most drink units (-1: unlimited)"),
        _F("amount", full, "Drink units in it"),
        _F("liquid", liquid, "Liquid", _K.CHOICE, Liquid),
        _F("poison", poison, "Poisoned (0: not)"),
    )


_TYPES: Final[dict[ItemType, tuple[ValueField, ...]]] = {
    ItemType.LIGHT: (
        _F("ticks", VAL_LIGHT_TIME, "Ticks until its next hour burns"),
        _F("hours", VAL_LIGHT_HOURS, "Hours left (0: burnt out, -1: forever)"),
    ),
    ItemType.SCROLL: _spells(VAL_SCROLL_LEVEL, VAL_SCROLL_SPELL1, VAL_SCROLL_SPELL2, VAL_SCROLL_SPELL3),
    ItemType.SENSU: _spells(VAL_POTION_LEVEL, VAL_POTION_SPELL1, VAL_POTION_SPELL2, VAL_POTION_SPELL3),
    ItemType.WAND: _charged(VAL_WAND_LEVEL, VAL_WAND_MAXCHARGES, VAL_WAND_CHARGES, VAL_WAND_SPELL),
    ItemType.STAFF: _charged(VAL_STAFF_LEVEL, VAL_STAFF_MAXCHARGES, VAL_STAFF_CHARGES, VAL_STAFF_SPELL),
    ItemType.WEAPON: (
        _F("weapon_type", VAL_WEAPON_SKILL, "Weapon type (for proficiencies)", _K.CHOICE, WeaponType),
        _F("dice", VAL_WEAPON_DAMDICE, "Number of damage dice"),
        _F("dice_size", VAL_WEAPON_DAMSIZE, "Size of damage dice", low=1),
        _F("attack", VAL_WEAPON_DAMTYPE, "Attack type", _K.ATTACK),
        _F("crit_type", VAL_WEAPON_CRITTYPE, "Critical type", _K.TABLE, table=crit_type),
        _F("crit_range", VAL_WEAPON_CRITRANGE, "Critical range past a natural 20", low=0, high=19),
    ),
    ItemType.ARMOR: (
        _F("armor_class", VAL_ARMOR_APPLYAC, "Apply to AC"),
        _F("armor_type", VAL_ARMOR_SKILL, "Armor proficiency type", _K.TABLE, table=armor_type),
        _F("max_dex", VAL_ARMOR_MAXDEXMOD, "Most dex bonus", low=0, high=100),
        _F("check_penalty", VAL_ARMOR_CHECK, "Armor check penalty", low=0, high=20),
        _F("spell_failure", VAL_ARMOR_SPELLFAIL, "Arcane spell failure %", low=-100, high=100),
    ),
    ItemType.TRAP: (
        _spell("spell", VAL_TRAP_SPELL, "Spell"),
        _F("hit_points", VAL_TRAP_HITPOINTS, "Hit points"),
    ),
    ItemType.CONTAINER: (
        _F("capacity", VAL_CONTAINER_CAPACITY, "Most weight it holds (-1: unlimited)"),
        _flags(VAL_CONTAINER_FLAGS),
        _key(VAL_CONTAINER_KEY),
        _F("corpse", VAL_CONTAINER_CORPSE, "A corpse (1: yes)"),
        *_DOOR,  # (a corpse has its owner and whether it has a head here as well)
        _F("corpse_left_arm", VAL_CORPSE_LARM, "A corpse: has its left arm (1: yes)"),
        _F("corpse_right_leg", VAL_CORPSE_RLEG, "A corpse: has its right leg (1: yes)"),
        _F("corpse_left_leg", VAL_CORPSE_LLEG, "A corpse: has its left leg (1: yes)"),
    ),
    ItemType.NOTE: (_F("language", VAL_NOTE_LANGUAGE, "Tongue (a number only stat shows)"),),
    ItemType.DRINK_CONTAINER: _drink(
        VAL_DRINKCON_CAPACITY, VAL_DRINKCON_HOWFULL, VAL_DRINKCON_LIQUID, VAL_DRINKCON_POISON
    ),
    ItemType.FOUNTAIN: _drink(VAL_DRINKCON_CAPACITY, VAL_DRINKCON_HOWFULL, VAL_DRINKCON_LIQUID, VAL_DRINKCON_POISON),
    ItemType.KEY: (_F("code", VAL_KEY_KEYCODE, "Key code", low=0, high=60000),),
    ItemType.FOOD: (
        _F("fill", VAL_FOOD_FOODVAL, "Hours it fills the stomach"),
        _F("max_fill", VAL_FOOD_MAXFOODVAL, "Hours it filled whole (0: as it is now)"),
        _F("ps_bonus", VAL_FOOD_PSBONUS, "Practice sessions it gives"),
        _F("poison", VAL_FOOD_POISON, "Poisoned (0: not)"),
        _F("exp_bonus", VAL_FOOD_EXPBONUS, "Experience it gives"),
    ),
    ItemType.MONEY: (_F("zenni", VAL_MONEY_SIZE, "Zenni"),),
    ItemType.VEHICLE: (
        _F("interior", VAL_VEHICLE_ROOM, "Its interior room", _K.PLACE),
        _flags(VAL_VEHICLE_FLAGS),
        _key(VAL_VEHICLE_KEY),
        _F("appearance", VAL_VEHICLE_APPEAR, "Its appearance (-1: transparent)"),
        *_DOOR,
    ),
    ItemType.HATCH: (
        _F("vehicle", VAL_HATCH_DEST, "The vehicle (or house) it belongs to", _K.OBJECT),
        _F("flags", VAL_HATCH_FLAGS, "Flags (closed, locked...)", _K.FLAGS, ContainerFlag),
        _key(VAL_HATCH_KEY),
        _F("outside", VAL_HATCH_OUTSIDE, "Where its vehicle loads, and is", _K.PLACE, low=1, high=60000),
        _F("spot", VAL_HATCH_SPOT, "A house's: where its outside stands", _K.PLACE),
        *_DOOR,
    ),
    ItemType.WINDOW: (
        _F("vehicle", VAL_WINDOW_UNUSED1, "The vehicle it belongs to (none: it looks at its viewport)", _K.OBJECT),
        _flags(VAL_WINDOW_FLAGS),
        _key(VAL_WINDOW_KEY),
        _F("viewport", VAL_WINDOW_UNUSED4, "The room it looks at, without a vehicle (none: where it is)", _K.PLACE),
        *_DOOR,
    ),
    ItemType.CONTROL: (
        _F("vehicle", VAL_CONTROL_VEHICLE, "The vehicle it drives", _K.OBJECT),
        _F("engine", VAL_CONTROL_ENGINE, "Engine type (1, 2 or 3)"),
        _F("fuel", VAL_CONTROL_FUEL, "Fuel"),
        _F("fuel_ticks", VAL_CONTROL_FUEL_TICKS, "Moves since it last burnt fuel"),
    ),
    ItemType.PORTAL: (
        _F("destination", VAL_PORTAL_DEST, "Where it goes", _K.PLACE),
        _flags(VAL_PORTAL_FLAGS),
        _key(VAL_PORTAL_KEY),
        _F("appearance", VAL_PORTAL_APPEAR, "Its appearance (-1: transparent)"),
        *_DOOR,
    ),
    ItemType.BOARD: (
        _F("read_level", VAL_BOARD_READ, "Least admin level to read it (0: mortals)"),
        _F("write_level", VAL_BOARD_WRITE, "Least admin level to write on it (0: mortals)"),
        _F("erase_level", VAL_BOARD_ERASE, "Least admin level to remove messages (0: mortals)"),
    ),
    ItemType.PLANT: (
        _F("growth", VAL_GROWTH, "Growth"),
        _F("maturity_goal", VAL_MATGOAL, "Growth to the next maturity"),
        _F("maturity", VAL_MATURITY, "Maturity"),
        _F("max_maturity", VAL_MAXMATURE, "Most maturity"),
        _F("water", VAL_WATERLEVEL, "Water level"),
        _F("soil_quality", VAL_SOILQ, "Soil quality"),
    ),
    ItemType.FISHING_POLE: (_F("bait", VAL_FISHPOLE_BAIT, "Its bait (the bait's cost; 0: none)"),),
    ItemType.WORN: (_F("level", VAL_WORN_LEVEL, "Level (a crafted piece's grade)"),),
    ItemType.OTHER: (
        _F("grade", VAL_OTHER_GRADE, "Grade (soil's quality)"),
        _F("ink", VAL_OTHER_INK, "Ink in it (a bottle of ink)"),
    ),
}


def _schema(item: ItemType) -> tuple[ValueField, ...]:
    own = _TYPES.get(item, ())
    taken = {f.at for f in own}
    return tuple(sorted((*own, *(f for f in _COMMON if f.at not in taken)), key=lambda f: f.at))


ITEM_VALUES: Final[Mapping[ItemType, tuple[ValueField, ...]]] = {item: _schema(item) for item in ItemType}


# ---- by name, and back ----


def _named(field: ValueField, n: int) -> NamedValue:
    match field.kind:
        case _K.NUMBER:
            return n
        case _K.OBJECT | _K.PLACE:
            return None if n == -1 else n
        case _K.CHOICE:
            assert field.family is not None and issubclass(field.family, GameEnum)
            if field.none and n == -1:
                return None
            member = field.family.by_id(n)
            return n if member is None else member.name.lower()
        case _K.TABLE:
            assert field.table is not None
            return field.names()[n] if 0 <= n < len(field.table) else n
        case _K.ATTACK:
            attack = AttackType.by_number(n)
            return n if attack is None or attack not in AttackType.of_weapons() else attack.name.lower()
        case _K.FLAGS:
            assert field.family is not None and issubclass(field.family, GameFlag)
            if n < 0 or n & ~field.family.named_bits():
                return n
            return [m.name.lower() for m in field.family(n) if m.name is not None]


def _number(item: ItemType, field: ValueField, v: NamedValue) -> int:
    wrong = WrongValues(f"{item.name.lower()}'s {field.name} can't be {v!r}")
    match v:
        case None if field.kind in (_K.OBJECT, _K.PLACE) or field.none:
            return -1
        case bool():
            raise wrong
        case int():
            return v
        case str() if field.kind in (_K.CHOICE, _K.TABLE, _K.ATTACK):
            names = field.names()
            if v not in names:
                raise wrong
            match field.kind:
                case _K.CHOICE:
                    assert field.family is not None and issubclass(field.family, GameEnum)
                    return field.family[v.upper()].id
                case _K.ATTACK:
                    return AttackType.of_weapons()[names.index(v)].number()
                case _:
                    return names.index(v)
        case list() if field.kind is _K.FLAGS:
            assert field.family is not None and issubclass(field.family, GameFlag)
            out = 0
            for name in v:
                if name not in field.names():
                    raise wrong
                out |= field.family[name.upper()].value
            return out
        case _:
            raise wrong


def named_values(item: ItemType, value: Sequence[int]) -> tuple[dict[str, NamedValue], dict[int, int]]:
    """An object's values by name (those at 0 left out), and those at places its type names nothing, by place."""
    fields = {f.at: f for f in ITEM_VALUES[item]}
    named: dict[str, NamedValue] = {}
    unnamed: dict[int, int] = {}
    for at, n in enumerate(value):
        if n == 0:
            continue
        field = fields.get(at)
        if field is None:
            unnamed[at] = n
        else:
            named[field.name] = _named(field, n)
    return named, unnamed


def positional_values(item: ItemType, named: Mapping[str, NamedValue], unnamed: Mapping[int, int]) -> list[int]:
    """The 16 values of named_values()'s two; WrongValues for a name the type hasn't, a value that isn't what its
    field is, or a place past the 16 or named."""
    fields = {f.name: f for f in ITEM_VALUES[item]}
    out = [0] * NUM_OBJ_VAL_POSITIONS
    for name, v in named.items():
        field = fields.get(name)
        if field is None:
            raise WrongValues(f"{item.name.lower()} has no value {name!r} (its values: {', '.join(fields)})")
        out[field.at] = _number(item, field, v)
    named_at = {f.at for f in fields.values()}
    for at, n in unnamed.items():
        if not 0 <= at < NUM_OBJ_VAL_POSITIONS:
            raise WrongValues(f"an object has {NUM_OBJ_VAL_POSITIONS} values, not one at {at}")
        if at in named_at:
            raise WrongValues(f"{item.name.lower()}'s value at {at} has a name: give it by its name")
        out[at] = n
    return out
