"""Characters, as libs/dbat/src/entities/characters.cpp: loading mobs, and making them from their prototypes."""

from __future__ import annotations

from dbat.consts import (
    ADMLVL_IMPL,
    ADMLVL_NONE,
    CON_AEDIT,
    CON_ASSEDIT,
    CON_CEDIT,
    CON_GEDIT,
    CON_HEDIT,
    CON_HSEDIT,
    CON_IEDIT,
    CON_LEVELUP,
    CON_MEDIT,
    CON_NEWSEDIT,
    CON_OEDIT,
    CON_PLAYING,
    CON_POBJ,
    CON_REDIT,
    CON_SEDIT,
    CON_TEDIT,
    CON_TRIGEDIT,
    CON_ZEDIT,
    NO_LAST_TELL,
    NUM_WEARS,
    POS_STANDING,
    SEX_MALE,
    SIZE_UNDEFINED,
    SKILL_LANG_COMMON,
    AffFlag,
    MobFlag,
)
from dbat.dg.dg_db_scripts import assign_triggers
from dbat.dg.dg_handler import copy_proto_script
from dbat.dg.dg_lookup import char_register, dg_new_mob_uid
from dbat.entities import Character, MobPrototype
from dbat.entities.accessors import (
    char_set_conditions,
)
from dbat.entities.character_utils import (
    admin_set,
    char_get_level,
    char_get_mob_vnum,
    char_get_name,
    char_is_humanoid,
    char_set_skills_base,
    char_set_skills_mod,
    char_set_speaking,
    mob_proto_of,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.game_world import game_now
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld, descriptor_data, player_special_data
from dbat.systems.class_ import birth_age, max_age
from dbat.systems.races import racial_body_parts, set_height_and_weight_by_race
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.util.rng import rand_number
from dbat.value_semantics import assign, reset
from dbat.vnum import mob_vnum, raw_or_none, room_vnum

__all__ = [
    "char_assign",
    "clear_char",
    "init_char",
    "mob_stats",
    "read_mobile",
    "reset_char",
    "vnum_mobile",
]


def clear_char(ch: Character | MobPrototype) -> None:
    """ch with each field's initial value, then standing and of no size, and of no prototype (a character also
    nowhere)."""
    if isinstance(ch, Character):
        ch.clear()
        return
    reset(ch)
    ch.nr = None
    ch.position = POS_STANDING
    ch.mob_specials.default_pos = POS_STANDING
    ch.size = SIZE_UNDEFINED


def mob_stats(g: GameWorld, mob: Character) -> None:
    """An E mob's abilities, rolled for its level and race."""
    start = int(char_get_level(mob) * 0.5)
    finish = char_get_level(mob)
    if finish < 20:
        finish = 20
    a = mob.real_abils

    def roll(lo: int, hi: int) -> int:
        return rand_number(g, lo, hi)

    # each in the order the C++ rolls them: str, intel, wis, dex, con, cha
    if not char_is_humanoid(mob):
        a.str = roll(start, finish)
        a.intel = roll(start, finish) - 30
        a.wis = roll(start, finish) - 30
        a.dex = roll(start + 5, finish)
        a.con = roll(start + 5, finish)
        a.cha = roll(start, finish)
    elif mob.race is Race.SAIYAN:
        a.str = roll(start + 10, finish)
        a.intel = roll(start, finish - 10)
        a.wis = roll(start, finish - 5)
        a.dex = roll(start, finish)
        a.con = roll(start + 5, finish)
        a.cha = roll(start + 5, finish)
    elif mob.race is Race.KONATSU:
        a.str = roll(start, finish - 10)
        a.intel = roll(start, finish)
        a.wis = roll(start, finish)
        a.dex = roll(start + 10, finish)
        a.con = roll(start, finish)
        a.cha = roll(start, finish)
    elif mob.race is Race.ANDROID:
        a.str = roll(start, finish)
        a.intel = roll(start, finish)
        a.wis = roll(start, finish - 10)
        a.dex = roll(start, finish)
        a.con = roll(start, finish)
        a.cha = roll(start, finish)
    elif mob.race is Race.MAJIN:
        a.str = roll(start, finish)
        a.intel = roll(start, finish - 10)
        a.wis = roll(start, finish - 5)
        a.dex = roll(start, finish)
        a.con = roll(start + 15, finish)
        a.cha = roll(start, finish)
    elif mob.race is Race.TRUFFLE:
        a.str = roll(start, finish - 10)
        a.intel = roll(start + 15, finish)
        a.wis = roll(start, finish)
        a.dex = roll(start, finish)
        a.con = roll(start, finish)
        a.cha = roll(start, finish)
    elif mob.race is Race.ICER:
        a.str = roll(start + 5, finish)
        a.intel = roll(start, finish)
        a.wis = roll(start, finish)
        a.dex = roll(start, finish)
        a.con = roll(start, finish)
        a.cha = roll(start + 10, finish)
    else:
        a.str = roll(start, finish)
        a.intel = roll(start, finish)
        a.wis = roll(start, finish)
        a.dex = roll(start, finish)
        a.con = roll(start, finish)
        a.cha = roll(start, finish)

    # held to 100, and one under 5 rerolled from 5 to 8, in this order (dex last)
    for name in ("str", "intel", "wis", "con", "cha", "dex"):
        v = getattr(a, name)
        if v > 100:
            setattr(a, name, 100)
        elif v < 5:
            setattr(a, name, roll(5, 8))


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


_PLAYING = frozenset({CON_TEDIT, CON_REDIT, CON_MEDIT, CON_OEDIT, CON_ZEDIT, CON_SEDIT, CON_CEDIT, CON_PLAYING,
                      CON_TRIGEDIT, CON_AEDIT, CON_GEDIT, CON_IEDIT, CON_HEDIT, CON_NEWSEDIT, CON_POBJ, CON_ASSEDIT,
                      CON_HSEDIT, CON_LEVELUP})  # fmt: skip


def desc_is_playing(d: descriptor_data) -> bool:
    """(descriptor_utils.cpp) Whether d is in the game: playing, or in an editor."""
    return d.connected in _PLAYING


def _dragon_level(g: GameWorld, ch: Character) -> None:
    """A dragon's level: the players' average, or a roll if there are none."""
    level = count = 0
    for _, d in g.descriptors.visit():
        if desc_is_playing(d) and d.character is not None and d.character.admlevel < 1:
            level += char_get_level(d.character)
            count += 1
    level = level // count if level > 0 and count > 0 else rand_number(g, 60, 110)
    if level < 50:
        level = rand_number(g, 40, 60)
    ch.race_level = 0
    ch.race_level = level + rand_number(g, 5, 20)


# Character's fields that point at other entities, and the array of them: `*mob = *proto` shares what they point at
_CHAR_POINTERS = frozenset({"desc", "script", "memory"})
_CHAR_POINTER_ARRAYS = frozenset({"equipment"})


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

    if mob.race is Race.HOSHIJIN and mob.sex == SEX_MALE:
        mob.hairl = 0
        mob.hairc = 0
        mob.hairs = 0
    else:
        mob.hairl = rand_number(g, 0, 4)
        mob.hairc = rand_number(g, 1, 13)
        mob.hairs = rand_number(g, 1, 11)

    mob.eye = rand_number(g, 0, 11)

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
        mob.skin = rand_number(g, 0, 11)
    if mob.race is Race.NAMEK:
        mob.skin = 2
    if mob.race is Race.HUMAN or mob.race is Race.SAIYAN or mob.race is Race.HALFBREED:
        if rand_number(g, 1, 5) <= 2:
            mob.skin = rand_number(g, 0, 1)
        elif rand_number(g, 1, 5) <= 4:
            mob.skin = rand_number(g, 4, 5)
        elif rand_number(g, 1, 5) <= 5:
            mob.skin = rand_number(g, 9, 10)
    if mob.race is Race.SAIYAN:
        mob.hairc = rand_number(g, 1, 2)
        mob.eye = 1

    vnum = char_get_mob_vnum(g, mob)
    if vnum is not None and 81 <= vnum.value <= 87:
        _dragon_level(g, mob)

    level = char_get_level(mob)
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
        if not char_is_humanoid(mob):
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
            and char_is_humanoid(mob)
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

    if char_is_humanoid(mob):
        set_flag(mob, MobFlag.RARM, True)
        set_flag(mob, MobFlag.LARM, True)
        set_flag(mob, MobFlag.RLEG, True)
        set_flag(mob, MobFlag.LLEG, True)

    proto.number += 1

    mob.id = dg_new_mob_uid(g)
    char_register(g, mob)

    copy_proto_script(proto, mob)
    assign_triggers(g, mob)
    racial_body_parts(mob)

    if vnum is not None and 800 <= vnum.value <= 805:
        g.number_of_assassins += 1

    return mob


def reset_char(g: GameWorld, ch: Character) -> None:
    """A character as it enters the game: nowhere, holding and following nothing, standing."""
    for i in range(NUM_WEARS):
        ch.equipment[i] = None
    ch.followers.clear()
    ch.master_uid = 0
    ch.in_room = None
    ch.carrying.clear()
    ch.fighting_uid = 0
    ch.position = POS_STANDING
    ch.mob_specials.default_pos = POS_STANDING
    ch.carry_weight = 0
    ch.carry_items = 0
    ch.time.logon = game_now(g)
    ch.last_tell = NO_LAST_TELL


def init_char(g: GameWorld, ch: Character) -> None:
    """A new player's starting state, as character creation leaves it."""
    from dbat.db.objsave import Crash_crashsave
    from dbat.db.players.index import get_ptable_by_name
    from dbat.systems.local_limits import set_title

    # create a player_special structure
    if ch.player_specials is None:
        ch.player_specials = player_special_data()

    ch.admlevel = ADMLVL_NONE
    ch.absorbs = 0
    ch.absorbing = None
    ch.absorbby = None
    ch.sits = None
    ch.blocked = None
    ch.blocks = None

    # If this is our first player make him LVL_IMPL.
    if g.top_of_p_table == 0:
        admin_set(g, ch, ADMLVL_IMPL)
        # The implementor never goes through do_start().
        ch.baseki = 1000
        ch.basepl = 1000
        ch.basest = 1000

    set_title(g, ch, "")
    ch.short_descr = ""
    ch.long_descr = ""
    ch.description = ""

    ch.time.created = game_now(g)
    ch.time.logon = ch.time.created
    ch.time.maxage = ch.time.birth + max_age(ch)
    ch.time.played = 0

    ch.hometown = room_vnum(1)
    ch.armor = 0

    set_height_and_weight_by_race(g, ch)

    i = get_ptable_by_name(g, char_get_name(ch))
    if i != -1:
        g.top_idnum += 1
        ch.idnum = g.top_idnum
        g.player_table[i].id = ch.idnum
    else:
        mud_log("SYSERR: init_char: Character '{}' not found in player table.", char_get_name(ch))

    for i in Skill:
        char_set_skills_base(ch, i, 0 if ch.admlevel < ADMLVL_IMPL else 100)
        char_set_skills_mod(ch, i, 0)

    ch.affected_by = AffFlag(0)

    for i in range(3):
        # admin_set() above may have made it the implementor (pyright keeps the narrowing across that call)
        char_set_conditions(g, ch, i, -1 if ch.admlevel == ADMLVL_IMPL else 24)  # pyright: ignore[reportUnnecessaryComparison]

    ch.load_room = None
    char_set_speaking(ch, SKILL_LANG_COMMON)
    ch.feat_points = 1
    # initialize plrobjs so it doesn't complain on startup.
    Crash_crashsave(g, ch)


def vnum_mobile(g: GameWorld, searchname: str, ch: Character) -> int:
    """The mob prototypes whose aliases searchname names, listed to ch; how many there were."""
    from dbat.entities.character_utils import send_to_char
    from dbat.systems.search import isname

    found = 0
    for nr in g.mob_prototypes.vnums():
        proto = nn(mob_proto_of(g, nr))
        if isname(searchname, proto.name):
            found += 1
            send_to_char(
                g,
                ch,
                "{:>3d}. [{:>5d}] {:<40} {}\r\n",
                found,
                raw_or_none(nn(mob_proto_of(g, nr)).vnum),
                proto.short_descr,
                "[TRIG]" if proto.proto_script else "",
            )
    return found
