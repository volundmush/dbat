"""Characters, as libs/dbat/src/entities/characters.cpp: loading mobs, and making them from their prototypes."""

from __future__ import annotations

from dbat.consts import (
    ConnectionState,
    EyeColor,
    HairColor,
    HairLength,
    HairStyle,
    MobFlag,
    Position,
    Sex,
    SkinColor,
)
from dbat.dg.registry import new_mob_id, register_character
from dbat.entities import Character, MobPrototype
from dbat.entities.character_utils import (
    mob_proto_of,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.structs import GameWorld, descriptor_data
from dbat.systems.class_ import birth_age, max_age
from dbat.systems.races import racial_body_parts
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.value_semantics import assign, reset
from dbat.vnum import mob_vnum, raw_or_none

__all__ = ["char_assign", "clear_char", "read_mobile", "vnum_mobile"]


def clear_char(ch: Character | MobPrototype) -> None:
    """ch with each field's initial value, then standing and of no size, and of no prototype (a character also
    nowhere)."""
    if isinstance(ch, Character):
        ch.clear()
        return
    reset(ch)
    ch.nr = None
    ch.position = Position.STANDING
    ch.mob_specials.default_pos = Position.STANDING
    ch.size = None


# read_mobile()'s rolls by level: (lowest level, highest level, the roll's range), for the power multiplier and the
# experience base; a level past them takes the default
_MOB_MULT = ((1, 1, 50, 80), (2, 2, 90, 120), (3, 3, 100, 140), (4, 4, 120, 180), (5, 5, 200, 250),
             (6, 6, 240, 300), (7, 7, 280, 350), (8, 8, 320, 400), (9, 9, 380, 480), (10, 10, 500, 600),
             (11, 15, 1200, 1600), (16, 20, 2400, 3000), (21, 25, 5500, 8000), (26, 30, 10000, 14000),
             (31, 35, 16000, 20000), (36, 40, 22000, 30000), (41, 45, 50000, 70000), (46, 50, 95000, 140000),
             (51, 55, 180000, 250000), (56, 60, 400000, 480000), (61, 65, 700000, 900000),
             (66, 70, 1400000, 1600000), (71, 75, 2200000, 2500000), (76, 80, 3000000, 3500000),
             (81, 85, 4250000, 4750000), (86, 90, 6500000, 8500000), (91, 95, 15000000, 18000000),
             (96, 100, 22000000, 30000000), (101, 101, 32000000, 40000000), (102, 102, 42000000, 55000000),
             (103, 103, 80000000, 95000000), (104, 104, 150000000, 200000000), (105, 105, 220000000, 250000000),
             (106, 110, 500000000, 750000000), (111, 120, 800000000, 900000000))  # fmt: skip
_MOB_BASE = ((1, 5, 80, 120), (6, 6, 200, 280), (7, 7, 250, 350), (8, 8, 275, 375), (9, 9, 300, 400),
             (10, 10, 325, 450), (11, 15, 500, 700), (16, 20, 700, 1000), (21, 25, 1000, 1200),
             (26, 30, 1200, 1400), (31, 35, 1400, 1600), (36, 40, 1600, 1800), (41, 45, 1800, 2000),
             (46, 50, 2000, 2200), (51, 55, 2200, 2500), (56, 60, 2500, 2800), (61, 65, 2800, 3000),
             (66, 70, 3000, 3200), (71, 75, 3200, 3500), (76, 79, 3500, 3800), (80, 85, 4000, 4500),
             (86, 90, 4500, 5500), (91, 95, 5500, 7000), (96, 99, 8000, 10000), (100, 100, 10000, 15000),
             (101, 101, 15000, 25000), (102, 102, 35000, 40000), (103, 103, 40000, 50000),
             (104, 104, 60000, 80000), (105, 105, 80000, 100000))  # fmt: skip


def _level_roll(table: tuple[tuple[int, int, int, int], ...], level: int) -> tuple[int, int] | None:
    for lo, hi, a, b in table:
        if lo <= level <= hi:
            return a, b
    return None


_PLAYING = frozenset(
    {
        ConnectionState.TEDIT,
        ConnectionState.REDIT,
        ConnectionState.MEDIT,
        ConnectionState.OEDIT,
        ConnectionState.ZEDIT,
        ConnectionState.SEDIT,
        ConnectionState.CEDIT,
        ConnectionState.PLAYING,
        ConnectionState.TRIGEDIT,
        ConnectionState.AEDIT,
        ConnectionState.GEDIT,
        ConnectionState.IEDIT,
        ConnectionState.HEDIT,
        ConnectionState.NEWSEDIT,
        ConnectionState.PLAYER_OBJECT,
        ConnectionState.ASSEDIT,
        ConnectionState.HSEDIT,
        ConnectionState.LEVELUP,
    }
)


def desc_is_playing(d: descriptor_data) -> bool:
    """(descriptor_utils.cpp) Whether d is in the game: playing, or in an editor."""
    return d.connected in _PLAYING


# Character's fields that point at other entities, and the array of them: `*mob = *proto` shares what they point at
_CHAR_POINTERS = frozenset({"desc", "script", "memory"})
_CHAR_POINTER_ARRAYS = frozenset({"worn"})


def char_assign(ch: Character, proto: Character) -> None:
    """`*ch = *proto`."""
    assign(ch, proto, pointers=_CHAR_POINTERS, pointer_arrays=_CHAR_POINTER_ARRAYS)


def _scaled(n: int, level: int) -> int:
    """read_mobile()'s boost to a base stat for the highest levels."""
    if level > 140:
        return n * 8
    if level > 130:
        return n * 6
    if level > 120:
        return n * 3
    if level > 110:
        return n * 2
    return n


def _times(n: int, f: float) -> int:
    """n * f, as C++ converts it back to a 64-bit integer."""
    return int(n * f)


def read_mobile(g: GameWorld, nr: mob_vnum) -> Character | None:
    """A new mob from the prototype nr, or None (logged) if there's no such prototype."""
    proto = mob_proto_of(g, nr)
    if proto is None:
        mud_log("WARNING: Mobile vnum {:d} does not exist in database.", nr)
        return None
    return proto.spawn()


def spawn_mobile(proto: MobPrototype) -> Character:
    """MobPrototype.spawn(): a new mob made from proto, registered."""
    g = proto.world
    mob = Character(g)
    mob.from_prototype(proto)

    if mob.race is Race.HOSHIJIN and mob.sex == Sex.MALE:
        mob.hairl = HairLength.BALD
        mob.hairc = HairColor.NONE
        mob.hairs = HairStyle.NONE
    else:
        mob.hairl = nn(HairLength.by_id(rand_number(g, 0, 4)))
        mob.hairc = nn(HairColor.by_id(rand_number(g, 1, 13)))
        mob.hairs = nn(HairStyle.by_id(rand_number(g, 1, 11)))

    mob.eye = nn(EyeColor.by_id(rand_number(g, 0, 11)))

    mob.absorbs = 0
    mob.absorbing = None
    mob.absorbby = None
    mob.sits = None
    mob.blocked = None
    mob.blocks = None

    if (
        mob.race is not Race.HUMAN
        and mob.race is not Race.SAIYAN
        and mob.race is not Race.HALFBREED
        and mob.race is not Race.NAMEK
    ):
        mob.skin = nn(SkinColor.by_id(rand_number(g, 0, 11)))
    if mob.race is Race.NAMEK:
        mob.skin = SkinColor.GREEN
    if mob.race is Race.HUMAN or mob.race is Race.SAIYAN or mob.race is Race.HALFBREED:
        if rand_number(g, 1, 5) <= 2:
            mob.skin = nn(SkinColor.by_id(rand_number(g, 0, 1)))
        elif rand_number(g, 1, 5) <= 4:
            mob.skin = nn(SkinColor.by_id(rand_number(g, 4, 5)))
        elif rand_number(g, 1, 5) <= 5:
            mob.skin = nn(SkinColor.by_id(rand_number(g, 9, 10)))
    if mob.race is Race.SAIYAN:
        mob.hairc = nn(HairColor.by_id(rand_number(g, 1, 2)))
        mob.eye = EyeColor.BLACK

    vnum = mob.mob_vnum()
    if vnum is not None and 81 <= vnum.value <= 87:
        mob.roll_dragon_level()

    level = mob.total_level()
    roll = _level_roll(_MOB_MULT, level)
    if roll is not None:
        mult = rand_number(g, *roll)
    elif level >= 150:
        mult = rand_number(g, 1500000000, 2000000000)
    else:
        mult = rand_number(g, 1250000000, 1500000000)

    mob.lastpl = game_now(g)
    autoset = False
    if mob.basepl <= 1:
        autoset = True
        mob.basepl = level * mult
        mob.basepl = _scaled(mob.basepl, level)
    if autoset:
        mob.baseki = level * mult
        mob.baseki = _scaled(mob.baseki, level)
    if autoset:
        mob.basest = level * mult
        mob.basest = _scaled(mob.basest, level)
    if vnum == mob_vnum(2245):
        mob.basepl = rand_number(g, 1, 4)
        mob.baseki = rand_number(g, 1, 4)
        mob.basest = rand_number(g, 1, 4)

    roll = _level_roll(_MOB_BASE, level)
    base = rand_number(g, *roll) if roll is not None else rand_number(g, 130000, 180000)
    mob.cooldown = 0
    if mob.gold <= 0 and not has_flag(mob, MobFlag.DUMMY):
        if level < 4:
            mob.gold = level * rand_number(g, 1, 2)
        elif level < 10:
            mob.gold = level * rand_number(g, 1, 2) - 1
        elif level < 20:
            mob.gold = level * rand_number(g, 1, 3) - 2
        elif level < 30:
            mob.gold = level * rand_number(g, 1, 3) - 4
        elif level < 40:
            mob.gold = level * rand_number(g, 1, 3) - 6
        elif level < 50:
            mob.gold = level * rand_number(g, 2, 3) - 25
        elif level < 60:
            mob.gold = level * rand_number(g, 2, 3) - 40
        elif level < 70:
            mob.gold = level * rand_number(g, 2, 3) - 50
        elif level < 80:
            mob.gold = level * rand_number(g, 2, 4) - 60
        elif level < 90:
            mob.gold = level * rand_number(g, 2, 4) - 70
        else:
            mob.gold = level * rand_number(g, 3, 4) - 85
        if not mob.is_humanoid():
            mob.gold = int(mob.gold * 0.5)
            if mob.gold <= 0:
                mob.gold = 1
    if mob.exp <= 0 and not has_flag(mob, MobFlag.DUMMY):
        mob.exp = level * base
        mob.exp = _times(mob.exp, 0.9)
        mob.exp = mob.exp + level // 2
        mob.exp = mob.exp + level // 3
        if mob.race is Race.DRAGON:
            mob.exp = _times(mob.exp, 1.4)
        elif mob.race is Race.ANDROID:
            mob.exp = _times(mob.exp, 1.25)
        elif mob.race is Race.SAIYAN:
            mob.exp = _times(mob.exp, 1.1)
        elif mob.race is Race.BIO:
            mob.exp = _times(mob.exp, 1.2)
        elif mob.race is Race.MAJIN:
            mob.exp = _times(mob.exp, 1.25)
        elif mob.race is Race.DEMON:
            mob.exp = _times(mob.exp, 1.1)
        if (
            mob.sensei == Sensei.COMMONER
            and mob.is_humanoid()
            and mob.race is not Race.DRAGON
            and mob.race is not Race.ANDROID
            and mob.race is not Race.SAIYAN
            and mob.race is not Race.BIO
            and mob.race is not Race.MAJIN
        ):
            mob.exp = _times(mob.exp, 0.75)

        if level > 90:
            mob.exp = _times(mob.exp, 0.7)
        elif level > 80:
            mob.exp = _times(mob.exp, 0.75)
        elif level > 70:
            mob.exp = _times(mob.exp, 0.8)
        elif level > 60:
            mob.exp = _times(mob.exp, 0.85)
        elif level > 40:
            mob.exp = _times(mob.exp, 0.9)
        elif level > 30:
            mob.exp = _times(mob.exp, 0.95)

        if mob.exp > 20000000:
            mob.exp = 20000000
        if mob.exp < 0:
            mob.exp = 0

    mob.time.birth = game_now(g) - birth_age(g, mob)
    mob.time.logon = game_now(g)
    mob.time.created = mob.time.logon  # why not
    mob.time.maxage = mob.time.birth + max_age(mob)
    mob.time.played = 0
    mob.time.logon = game_now(g)
    mob.hometown = None

    if mob.is_humanoid():
        set_flag(mob, MobFlag.RARM, True)
        set_flag(mob, MobFlag.LARM, True)
        set_flag(mob, MobFlag.RLEG, True)
        set_flag(mob, MobFlag.LLEG, True)

    proto.number += 1

    mob.id = new_mob_id(g)
    register_character(g, mob)

    mob.scripts.assign_from_prototype(proto)
    racial_body_parts(mob)

    if vnum is not None and 800 <= vnum.value <= 805:
        g.number_of_assassins += 1

    return mob


def vnum_mobile(searchname: str, ch: Character) -> int:
    """The mob prototypes whose aliases searchname names, listed to ch; how many there were."""
    g = ch.world
    from dbat.systems.search import isname

    found = 0
    for nr in g.mob_prototypes.vnums():
        proto = nn(mob_proto_of(g, nr))
        if isname(searchname, proto.name):
            found += 1
            ch.send(
                "{:>3d}. [{:>5d}] {:<40} {}\r\n",
                found,
                raw_or_none(nn(mob_proto_of(g, nr)).vnum),
                proto.short_descr,
                "[TRIG]" if proto.proto_script else "",
            )
    return found
