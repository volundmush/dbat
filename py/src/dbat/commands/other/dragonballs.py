"""The dragon balls, as libs/dbat/src/commands/other/dragonballs.cpp: putting the shadow dragons back at boot,
summoning Shenron, his coming and going each second (wishSYS), and the wishes he grants."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from dbat.commands.command import ported
from dbat.commands.informative.look import look_at_room
from dbat.consts import (
    ADMLVL_GOD,
    CON_PLAYING,
    LOG_NRM,
    PULSE_4SEC,
    SECT_INSIDE,
    SHADOW_DRAGON1_VNUM,
    SHADOW_DRAGON2_VNUM,
    SHADOW_DRAGON3_VNUM,
    SHADOW_DRAGON4_VNUM,
    SHADOW_DRAGON5_VNUM,
    SHADOW_DRAGON6_VNUM,
    SHADOW_DRAGON7_VNUM,
    act_to,
    aff_flag,
    extra_flag,
    player_flag,
    room_flag,
)
from dbat.db.etc.time_file import save_mud_time
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_by_id,
    char_get_armor,
    char_get_bank_gold,
    char_get_droom,
    char_get_practice_points,
    char_get_real_abils_cha,
    char_get_real_abils_con,
    char_get_real_abils_dex,
    char_get_real_abils_intel,
    char_get_real_abils_str,
    char_get_real_abils_wis,
    char_get_skill_slots,
    char_set_armor,
    char_set_bank_gold,
    char_set_droom,
    char_set_practice_points,
    char_set_real_abils_cha,
    char_set_real_abils_con,
    char_set_real_abils_dex,
    char_set_real_abils_intel,
    char_set_real_abils_str,
    char_set_real_abils_wis,
    char_set_skill_slots,
    char_set_wait,
)
from dbat.entities.character_utils import (
    char_aff_flagged,
    char_aff_set,
    char_get_name,
    char_plr_set,
    mob_proto_of,
    reveal_hiding,
    send_to_char,
    send_to_imm,
)
from dbat.entities.characters import read_mobile
from dbat.entities.extract import extract_char, extract_obj
from dbat.entities.iterate import char_inventory, each_desc
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import obj_get_vnum, read_object
from dbat.entities.relocate import char_from_room, char_to_room, obj_from_char, obj_to_char
from dbat.entities.room_utils import room_flagged, room_of, room_sect
from dbat.net.messages import act, act_target, send_to_planet, send_to_room
from dbat.olc.genzon import find_zone_by_thing
from dbat.structs import GameWorld, char_data, obj_data, obj_vnum, room_vnum
from dbat.util.cint import int8, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.vnum import mob_vnum, opt_le, raw_or_none

__all__ = [
    "dball_count",
    "do_summon",
    "load_shadow_dragons",
    "shenron_hears",
    "wishSYS",
]

_DRAGONS = (
    ("SHADOW_DRAGON1", SHADOW_DRAGON1_VNUM),
    ("SHADOW_DRAGON2", SHADOW_DRAGON2_VNUM),
    ("SHADOW_DRAGON3", SHADOW_DRAGON3_VNUM),
    ("SHADOW_DRAGON4", SHADOW_DRAGON4_VNUM),
    ("SHADOW_DRAGON5", SHADOW_DRAGON5_VNUM),
    ("SHADOW_DRAGON6", SHADOW_DRAGON6_VNUM),
    ("SHADOW_DRAGON7", SHADOW_DRAGON7_VNUM),
)


def _load_shadow_dragon(g: GameWorld, field: str, vnum: mob_vnum) -> None:
    """The dragon back in the room it was saved in (the GameWorld field named). A dragon saved as being somewhere,
    when it or that room no longer exists, is forgotten."""
    room = getattr(g, field)
    if room is None or room.value <= 0:
        return
    if mob_proto_of(g, vnum) is None or room_of(g, room) is None:
        mud_log("SYSERR: Can't put shadow dragon (mob {:d}) back in room {:d}: one of them doesn't exist.", vnum, room)
        setattr(g, field, None)
        return
    char_to_room(g, read_mobile(g, vnum), room)


def load_shadow_dragons(g: GameWorld) -> None:
    for place, vnum in _DRAGONS:
        _load_shadow_dragon(g, place, vnum)
    save_mud_time(g, g.time_info)


# Shenron's coming and going, by the count of seconds left in his summoning
_SHENRON_ROOM = {
    300: "@WThe dragon balls on the ground begin to glow yellow in slow pulses.@n\r\n",
    295: "@WSuddenly lightning shoots into the sky, twisting about as a roar can be heard for miles!@n\r\n",
    290: "@WThe lightning takes shape and slowly the Eternal Dragon, Shenron, can be made out from the glow!@n\r\n",
    280: "@WThe glow around Shenron becomes subdued as the Eternal Dragon coils so that his head is looking down on the dragon balls!@n\r\n",
    275: "@wShenron says, '@CWho summoned me? I will grant you any two wishes that are within my power.@w'@n\r\n",
    180: "@wShenron says, '@CMake your wish already, you only have 3 minutes remaining.@w'@n\r\n",
    120: "@wShenron says, '@CMake your wish. I am losing patience, you only have 2 minutes left.@w'@n\r\n",
    60: "@wShenron says, '@CMake your wish now! You only have 1 minute left.@w'@n\r\n",
    0: "Shenron growls and disappears with a blinding flash that is absorbed into the dragon balls. The glowing dragon balls then float high into the sky, splitting into several directions and streaking across the sky!@n\r\n",
}
_SHENRON_SKY = {
    300: "@DThe sky begins to grow dark and cloudy suddenly.@n\r\n",
    295: "@DThe sky flashes with lightning.@n\r\n",
    285: "@DThe lightning stops suddenly, but the sky remains mostly dark.@n\r\n",
    0: "@DThe sky grows brighter again as the clouds disappear magicly.@n\r\n",
}
# Where the shadow dragons may scatter to
_SCATTER_PLANETS = (
    room_flag.earth,
    room_flag.vegeta,
    room_flag.frigid,
    room_flag.aether,
    room_flag.namek,
    room_flag.konack,
    room_flag.yardrat,
)


def wishSYS(g: GameWorld) -> None:
    """Each second: Shenron arriving, speaking and leaving as his time runs; or, wished on too selfishly, breaking into
    the seven shadow dragons, scattered over the planets."""
    if not g.SHENRON:
        return
    if g.SELFISHMETER < 10:
        count = g.DRAGONC
        if count in _SHENRON_ROOM:
            send_to_room(g, g.DRAGONR, _SHENRON_ROOM[count])
        if count in _SHENRON_SKY:
            send_to_planet(g, 0, room_flag.earth, _SHENRON_SKY[count])
        if count == 290:
            dragon = char_by_id(g, g.EDRAGON_uid)
            if dragon is not None:
                char_from_room(g, dragon)
                char_to_room(g, dragon, g.DRAGONR)
        elif count == 0:
            dragon = char_by_id(g, g.EDRAGON_uid)
            if dragon is not None:
                extract_char(g, dragon)
            g.SHENRON = False
        g.DRAGONC -= 1
        if count == 0:
            save_mud_time(g, g.time_info)
        if g.WISH[0] == 1 and g.WISH[1] == 1:
            g.DRAGONC = 0
            g.WISH[0] = 0
            g.WISH[1] = 0
        return

    send_to_room(
        g,
        g.DRAGONR,
        "@RThe dragon balls suddenly begin to crack and darkness begins to pour out through the cracks! Shenron begins to turn pitch black slowly as the darkness escapes. Suddenly Shenron explodes out into the distance in seven parts. Each part taking a dragon ball with it!@n\r\n",
    )
    num = room_vnum(rand_number(g, 200, 20000))
    g.DRAGONC = 0
    g.WISH[0] = 0
    g.WISH[1] = 0
    place = 0
    while place < len(_DRAGONS):
        if room_of(g, num) is not None and any(room_flagged(g, num, flag) for flag in _SCATTER_PLANETS):
            setattr(g, _DRAGONS[place][0], num)
            place += 1
        num = room_vnum(rand_number(g, 200, 20000))
        save_mud_time(g, g.time_info)
    for field_, vnum in _DRAGONS:
        char_to_room(g, read_mobile(g, vnum), getattr(g, field_))
    dragon = char_by_id(g, g.EDRAGON_uid)
    if dragon is not None:
        extract_char(g, dragon)
    g.SHENRON = False
    g.DRAGONC = 0


# The dragon balls are 20 to 26, one star to seven
_FIRST_DRAGON_BALL = obj_vnum(20)
_LAST_DRAGON_BALL = obj_vnum(26)


def _dragon_ball_index(g: GameWorld, obj: obj_data) -> int | None:
    """Which dragon ball obj is, 0 for the one-star to 6 for the seven-star, if it is one."""
    vnum = obj_get_vnum(g, obj)
    if vnum is None or vnum < _FIRST_DRAGON_BALL or vnum > _LAST_DRAGON_BALL:
        return None
    return vnum.value - _FIRST_DRAGON_BALL.value


@ported("do_summon")
def do_summon(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not room_flagged(g, ch.in_room, room_flag.earth):
        send_to_char(g, ch, "@wYou can not summon Shenron when you are not on earth.@n\r\n")
        return
    if room_flagged(g, ch.in_room, room_flag.noinstant) or room_flagged(g, ch.in_room, room_flag.peaceful):
        send_to_char(g, ch, "You can not summon shenron in this protected area!\r\n")
        return
    if room_sect(g, ch.in_room) == SECT_INSIDE:
        send_to_char(g, ch, "Go outside to summon Shenron!\r\n")
        return
    # all seven, and none of them fakes
    held = [False] * 7
    for obj in char_inventory(g, ch):
        ball = _dragon_ball_index(g, obj)
        if ball is not None and not obj_extra_flagged(obj, extra_flag.forged):
            held[ball] = True
    if not all(held):
        send_to_char(g, ch, "@wYou do not have all the dragon balls and can not summon the dragon!@n\r\n")
        return

    reveal_hiding(g, ch, 0)
    act(
        g,
        "@WYou place the dragon balls on the ground and with both hands outstretched towards them you say '@CArise Eternal Dragon Shenron!@W'@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.actor),
    )
    act(
        g,
        "@W$n places the dragon balls on the ground and with both hands outstretched towards them $e says '@CArise Eternal Dragon Shenron!@W'@n",
        True,
        ch,
        None,
        None,
        act_target(act_to.room),
    )
    g.SHENRON = True
    g.DRAGONC = 300
    g.DRAGONR = ch.in_room
    send_to_imm(g, str_format("Shenron summoned to room: {:d}\r\n", raw_or_none(g.DRAGONR)))
    zone = find_zone_by_thing(g, g.DRAGONR)
    if zone is not None:
        g.DRAGONZ = zone.number

    # the first of each ball carried is used up; quirk: a fake can be used up in place of the real one
    used = [False] * 7
    for obj in char_inventory(g, ch):
        ball = _dragon_ball_index(g, obj)
        if ball is None or used[ball]:
            continue
        used[ball] = True
        obj_from_char(g, obj)
        extract_obj(g, obj)
    if mob_proto_of(g, mob_vnum(21)) is None:
        send_to_imm(g, "Shenron doesn't exist!")
        return
    mob = nn(read_mobile(g, mob_vnum(21)))
    char_to_room(g, mob, room_vnum(0))
    g.EDRAGON_uid = mob.id


def dball_count(g: GameWorld, ch: char_data) -> bool:
    """Whether ch carries any dragon ball, fake or not."""
    return any(_dragon_ball_index(g, obj) is not None for obj in char_inventory(g, ch))


# Wishes: what Shenron does with what is said to him.


@dataclass(slots=True)
class _wisher:
    """Who a wish names: at most three players, in the order they connected."""

    g: GameWorld
    ch: char_data
    named: list[char_data | None] = field(default_factory=lambda: [None, None, None])

    def count(self) -> int:
        return sum(1 for c in self.named if c is not None)

    def first(self) -> char_data:
        return nn(self.named[0])


def _second_wish(g: GameWorld) -> str:
    return "" if g.WISH[0] else " Now make your second wish."


def _shenron_says_no(g: GameWorld) -> None:
    send_to_room(
        g,
        g.DRAGONR,
        "@wShenron says, '@CYour wish cannot be granted, You might want to try something else instead, mortal!@w'@n\r\n",
    )


def _raise_by_10(
    get: Callable[[char_data], int], set_: Callable[[char_data, int], None]
) -> Callable[[GameWorld, char_data], None]:
    def raise_(g: GameWorld, wch: char_data) -> None:
        set_(wch, int8(get(wch) + 10))
        if get(wch) > 100:
            set_(wch, 100)

    return raise_


def _more_practice(g: GameWorld, wch: char_data) -> None:
    char_set_practice_points(g, wch, char_get_practice_points(g, wch) + rand_number(g, 2000, 5000))


def _more_armor(g: GameWorld, wch: char_data) -> None:
    char_set_armor(wch, char_get_armor(wch) + 5000)


def _more_skill_slots(g: GameWorld, wch: char_data) -> None:
    roll = rand_number(g, 1, 3)
    send_to_char(g, wch, "@GYou suddenly feel like you could learn {:d} more skills!@n\r\n", roll)
    char_set_skill_slots(wch, char_get_skill_slots(wch) + roll)


def _more_money(g: GameWorld, wch: char_data) -> None:
    char_set_bank_gold(wch, char_get_bank_gold(wch) + 1000000)


def _immunity(g: GameWorld, wch: char_data) -> None:
    char_aff_set(wch, aff_flag.immunity, True)


@dataclass(frozen=True, slots=True)
class _boon:
    """A boon: one named player gains something, and the wish is granted."""

    granted: str  # "{name} ..."
    logged: str  # "... has made {logged} on {name}."
    bestow: Callable[[GameWorld, char_data], None]
    saves: bool


def _grant_boon(b: _boon) -> Callable[[_wisher], bool]:
    def grant(w: _wisher) -> bool:
        g = w.g
        wch = w.first()
        send_to_room(
            g,
            g.DRAGONR,
            str_format(
                "@wShenron says, '@CYour wish has been granted, {} {}!{}@w'@n\r\n",
                char_get_name(wch),
                b.granted,
                _second_wish(g),
            ),
        )
        b.bestow(g, wch)
        if b.saves:
            save_char(g, wch)
        g.SELFISHMETER += 1
        mudlog(
            g,
            LOG_NRM,
            ADMLVL_GOD,
            True,
            "Shenron: {} has made {} on {}.",
            char_get_name(w.ch),
            b.logged,
            char_get_name(wch),
        )
        char_set_wait(w.ch, PULSE_4SEC)
        return True

    return grant


def _refuse(w: _wisher) -> bool:
    """Power and vitality were wishes once."""
    _shenron_says_no(w.g)
    char_set_wait(w.ch, PULSE_4SEC)
    return False


def _not_dead(g: GameWorld, wch: char_data) -> None:
    send_to_room(
        g,
        g.DRAGONR,
        str_format("@wShenron says, '@C{} is not dead, and can not be revived.@w'@n\r\n", char_get_name(wch)),
    )


def _return_to_life(g: GameWorld, wch: char_data, zero_is_300: bool) -> None:
    """quirk: reviving one sends a death room of 0 to room 300, reviving more sends them to room 0"""
    if room_of(g, char_get_droom(wch)) is None:
        char_set_droom(wch, room_vnum(300))
    if room_of(g, char_get_droom(wch)) is None:
        return
    char_from_room(g, wch)
    char_to_room(
        g, wch, room_vnum(300) if zero_is_300 and opt_le(char_get_droom(wch), room_vnum(0)) else char_get_droom(wch)
    )
    look_at_room(g, wch.in_room, wch, 0)
    send_to_char(
        g,
        wch,
        "@wYou smile as the golden halo above your head disappears! You have returned to life where you had last died!@n\r\n",
    )
    char_aff_set(wch, aff_flag.spirit, False)
    char_aff_set(wch, aff_flag.ethereal, False)


def _revive(w: _wisher) -> bool:
    g = w.g
    named = [c for c in w.named if c is not None]
    count = len(named)

    def dead(c: char_data) -> bool:
        return char_aff_flagged(c, aff_flag.spirit)

    if count == 1:
        if not dead(named[0]):
            _not_dead(g, named[0])
            return False
        send_to_room(
            g,
            g.DRAGONR,
            str_format(
                "@wShenron says, '@CYour wish has been granted, {} has returned to life!{}@w'@n\r\n",
                char_get_name(named[0]),
                _second_wish(g),
            ),
        )
        _return_to_life(g, named[0], True)
        g.SELFISHMETER -= 2
        mudlog(
            g,
            LOG_NRM,
            ADMLVL_GOD,
            True,
            "Shenron: {} has made a revive wish on {}.",
            char_get_name(w.ch),
            char_get_name(named[0]),
        )
        return True  # quirk: no wait for this one

    # The first ones are told of each, the last only if it is the one alive.
    for c in named[:-1]:
        if not dead(c):
            _not_dead(g, c)
    if not dead(named[-1]):
        _not_dead(g, named[-1])
        return False
    if not all(dead(c) for c in named):
        return False

    if count == 2:
        send_to_room(
            g,
            g.DRAGONR,
            str_format(
                "@wShenron says, '@CYour wish has been granted, {} and {} have returned to life!{}@w'@n\r\n",
                char_get_name(named[0]),
                char_get_name(named[1]),
                _second_wish(g),
            ),
        )
    else:
        send_to_room(
            g,
            g.DRAGONR,
            str_format(
                "@wShenron says, '@CYour wish has been granted, {}, {}, and {} have returned to life!!{}@w'@n\r\n",
                char_get_name(named[0]),
                char_get_name(named[1]),
                char_get_name(named[2]),
                _second_wish(g),
            ),
        )
    for c in named:
        _return_to_life(g, c, False)
    g.SELFISHMETER -= 3
    # quirk: the log leaves out the first one revived
    if count == 2:
        mudlog(
            g,
            LOG_NRM,
            ADMLVL_GOD,
            True,
            "Shenron: {} has made a revive wish on {}.",
            char_get_name(w.ch),
            char_get_name(named[1]),
        )
    else:
        mudlog(
            g,
            LOG_NRM,
            ADMLVL_GOD,
            True,
            "Shenron: {} has made a revive wish on {} and {}.",
            char_get_name(w.ch),
            char_get_name(named[1]),
            char_get_name(named[2]),
        )
    char_set_wait(w.ch, PULSE_4SEC)
    return True


def _immortality(w: _wisher) -> bool:
    """Takes both wishes."""
    g = w.g
    if g.WISH[0] != 0:
        return False
    send_to_room(
        g,
        g.DRAGONR,
        str_format(
            "@wShenron says, '@CYour wish has been granted, {} is now immortal!@w'@n\r\n", char_get_name(w.first())
        ),
    )
    char_plr_set(w.first(), player_flag.immortal, True)
    g.WISH[0] = 1
    g.WISH[1] = 1
    g.SELFISHMETER += 4
    mudlog(
        g,
        LOG_NRM,
        ADMLVL_GOD,
        True,
        "Shenron: {} has made a immortal wish on {}.",
        char_get_name(w.ch),
        char_get_name(w.first()),
    )
    char_set_wait(w.ch, PULSE_4SEC)
    return True


def _immortality_spent(w: _wisher) -> bool:
    if w.g.WISH[0] == 1:
        send_to_room(
            w.g,
            w.g.DRAGONR,
            "@wShenron says, '@CI can not grant that wish, there is not enough remaining power in this summoning!@w'@n\r\n",
        )
    return False


def _mortality(w: _wisher) -> bool:
    g = w.g
    send_to_room(
        g,
        g.DRAGONR,
        str_format(
            "@wShenron says, '@CYour wish has been granted, {} is now mortal!{}@w'@n\r\n",
            char_get_name(w.first()),
            _second_wish(g),
        ),
    )
    char_plr_set(w.first(), player_flag.immortal, False)
    g.SELFISHMETER += 4
    mudlog(
        g,
        LOG_NRM,
        ADMLVL_GOD,
        True,
        "Shenron: {} has made a mortal wish on {}.",
        char_get_name(w.ch),
        char_get_name(w.first()),
    )
    char_set_wait(w.ch, PULSE_4SEC)
    return True


def _senzus(w: _wisher) -> bool:
    """quirk: the one wishing gets the senzus, and has no wait"""
    g = w.g
    for _ in range(10):
        obj_to_char(g, read_object(g, obj_vnum(1)), w.ch)
    send_to_room(
        g,
        g.DRAGONR,
        str_format(
            "@wShenron says, '@CYour wish has been granted, {} now possesses 10 senzus!{}@w'@n\r\n",
            char_get_name(w.first()),
            _second_wish(g),
        ),
    )
    g.SELFISHMETER += 1
    mudlog(g, LOG_NRM, ADMLVL_GOD, True, "Shenron: {} has made a senzu wish.", char_get_name(w.ch))
    return True


def _roleplay(w: _wisher) -> bool:
    g = w.g
    send_to_room(
        g,
        g.DRAGONR,
        str_format(
            "@wShenron says, '@CYour wish has been granted, {}!{}@w'@n\r\n", char_get_name(w.first()), _second_wish(g)
        ),
    )
    mudlog(g, LOG_NRM, ADMLVL_GOD, True, "Shenron: {} has made a roleplay wish.", char_get_name(w.ch))
    char_set_wait(w.ch, PULSE_4SEC)
    return True


# Tried in order until one is granted: the word, and what grants it (True if granted)
_WISHES: tuple[tuple[str, Callable[[_wisher], bool]], ...] = (
    ("knowledge", _grant_boon(_boon("now has more knowledge", "a knowledge wish", _more_practice, False))),
    (
        "speed",
        _grant_boon(
            _boon("is now faster", "a speed wish", _raise_by_10(char_get_real_abils_cha, char_set_real_abils_cha), True)
        ),
    ),
    ("tough", _grant_boon(_boon("is now tougher", "a tough wish", _more_armor, False))),
    (
        "strength",
        _grant_boon(
            _boon(
                "has more strength",
                "a strength wish",
                _raise_by_10(char_get_real_abils_str, char_set_real_abils_str),
                True,
            )
        ),
    ),
    (
        "intelligence",
        _grant_boon(
            _boon(
                "is now smarter",
                "a intelligence wish",
                _raise_by_10(char_get_real_abils_intel, char_set_real_abils_intel),
                True,
            )
        ),
    ),
    (
        "wisdom",
        _grant_boon(
            _boon(
                "is now wiser", "a wisdom wish", _raise_by_10(char_get_real_abils_wis, char_set_real_abils_wis), False
            )
        ),
    ),  # quirk
    (
        "agility",
        _grant_boon(
            _boon(
                "is now more agile",
                "a agility wish",
                _raise_by_10(char_get_real_abils_dex, char_set_real_abils_dex),
                True,
            )
        ),
    ),
    (
        "constitution",
        _grant_boon(
            _boon(
                "has more guts",
                "a constitutionwish",
                _raise_by_10(char_get_real_abils_con, char_set_real_abils_con),
                True,
            )
        ),
    ),  # quirk
    ("skill", _grant_boon(_boon("has more skill", "a skill wish", _more_skill_slots, True))),
    ("power", _refuse),
    ("money", _grant_boon(_boon("now has become richer", "a money wish", _more_money, False))),
    (
        "immunity",
        _grant_boon(
            _boon(
                "now has immunity to Burn, Freezing, Mind Break, Poison, Blindness, Yoikominminken, and Paralysis",
                "a immunity wish",
                _immunity,
                False,
            )
        ),
    ),
    ("vitality", _refuse),
    ("revive", _revive),
    ("immortal", _immortality),
    ("immortal", _immortality_spent),
    (" mortal", _mortality),
    ("senzu", _senzus),
    ("roleplay", _roleplay),
)


def shenron_hears(g: GameWorld, ch: char_data, text: str) -> bool:
    """Whether what ch said goes on to be heard as speech: Shenron, summoned where ch is, takes a wish naming someone
    (quirk: then nothing else hears it, not even the speech triggers)."""
    if not g.SHENRON or ch.in_room != g.DRAGONR:
        return True
    dragon = char_by_id(g, g.EDRAGON_uid)
    if dragon is None or dragon.in_room != g.DRAGONR or "wish" not in text:
        return True

    w = _wisher(g, ch)
    for d in each_desc(g):
        if d.connected != CON_PLAYING or d.character is None or char_get_name(d.character) not in text:
            continue
        if None in w.named:
            w.named[w.named.index(None)] = d.character
    if w.named[0] is None and "myself" in text:
        w.named[0] = ch
    if w.named[0] is None:
        return False  # quirk: nothing else hears it, not even the speech triggers

    granted = any(word in text and grant(w) for word, grant in _WISHES)
    if not granted:
        send_to_room(g, g.DRAGONR, "@wShenron says, '@CDo not waste my time with wishes I can not grant...@w'@n\r\n")
        return True
    if g.WISH[0] == 1:
        g.WISH[1] = 1
    else:
        g.WISH[0] = 1
    # quirk: saves the first one named once for each one named
    for _ in range(w.count()):
        save_char(g, w.first())
    save_mud_time(g, g.time_info)
    return True
