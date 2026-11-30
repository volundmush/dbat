"""The builders' listings, as libs/dbat/src/olc/oasis_list.cpp: the list commands (rlist, olist, mlist, tlist,
slist, glist, zlist), links, and print_zone(), which stat and show use too."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dataclasses import dataclass

from dbat.consts import (
    ADMLVL_IMMORT,
    LOG_BRF,
    NUM_OF_DIRS,
    OBJ_TRIGGER,
    SCMD_OASIS_GLIST,
    SCMD_OASIS_MLIST,
    SCMD_OASIS_OLIST,
    SCMD_OASIS_RLIST,
    SCMD_OASIS_SLIST,
    SCMD_OASIS_TLIST,
    SCMD_OASIS_ZLIST,
    WLD_TRIGGER,
    dirs,
    item_types,
)
from dbat.dg.dg_wizcmd import trig_type_names
from dbat.entities import Character, Zone, room_utils
from dbat.entities.accessors import (
    char_get_class_level,
    char_get_in_room,
    char_get_level_adj,
    char_get_race_level,
    char_get_sdesc,
    room_get_zone,
    shop_get_vnum,
    shop_rooms,
)
from dbat.entities.character_utils import char_sensei_name, char_true_race_name, find_zone, mob_proto_of, send_to_char
from dbat.entities.objects import obj_proto_of
from dbat.entities.room_utils import room_get_dir_option, room_of
from dbat.structs import GameWorld, room_vnum
from dbat.systems.guild import count_guilds, list_guilds
from dbat.systems.shop import count_shops
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import printf_width
from dbat.util.log import mudlog
from dbat.util.stringutils import count_color_chars, is_number, parse_int, until_nul
from dbat.vnum import raw_or_none, vnum, vnum_range, zone_vnum

__all__ = ["do_oasis_links", "do_oasis_list", "print_zone"]


def print_zone(g: GameWorld, ch: Character, vnum: zone_vnum) -> None:
    """Prints all of the zone information for the selected zone"""
    zone = find_zone(g, vnum)
    if zone is None:
        send_to_char(g, ch, "Zone #{:d} does not exist in the database.\r\n", raw_or_none(vnum))
        return

    bottom, top = zone.bot, zone.top
    in_zone = vnum_range(bottom, top)
    rooms = sum(1 for _, room in g.rooms.visit() if room_get_zone(room) is zone)
    mobiles = sum(1 for v in g.mob_prototypes.vnums() if in_zone.holds(v))
    objects = sum(1 for v in g.object_prototypes.vnums() if in_zone.holds(v))
    triggers = sum(1 for trig in g.trig_index.all() if in_zone.holds(trig.vnum))

    send_to_char(g, ch,
                 "@gVirtual Number = @c{:d}\r\n@gName of zone   = @c{}\r\n@gBuilders       = @c{}\r\n@gLifespan       = @c{:d}\r\n@gAge            = @c{:d}\r\n@gBottom of Zone = @c{:d}\r\n@gTop of Zone    = @c{:d}\r\n@gReset Mode     = @c{}\r\n@gMin Level      = @c{:d}\r\n@gMax Level      = @c{:d}\r\n@gZone Flags     = @c{}\r\n@gSize\r\n@g   Rooms       = @c{:d}\r\n@g   Objects     = @c{:d}\r\n@g   Mobiles     = @c{:d}\r\n@g   Shops       = @c{:d}\r\n@g   Triggers    = @c{:d}\r\n@g   Guilds      = @c{:d}@n\r\n",
                 raw_or_none(zone.number), zone.name, zone.builders, zone.lifespan, zone.age, zone.bot, zone.top,
                 ("Reset when no players are in zone." if zone.reset_mode == 1 else "Normal reset.") if zone.reset_mode else "Never reset",
                 zone.min_level, zone.max_level, (zone.zone_flags.label_list() or "None "), rooms, objects, mobiles,
                 count_shops(g, vnum_range(bottom, top)), triggers, count_guilds(g, vnum_range(bottom, top)))  # fmt: skip


@dataclass
class _listing:
    """What a list command lists: the vnums of a zone, or the range typed (asked_min to asked_max)."""

    zone: Zone | None = None
    asked_min: int = -1  # the range typed; -1 when a zone is listed
    asked_max: int = -1

    def bottom(self) -> int:
        return self.zone.bot if self.zone is not None else self.asked_min

    def top(self) -> int:
        return self.zone.top if self.zone is not None else self.asked_max

    def holds(self, v: int | vnum) -> bool:
        n = v.value if isinstance(v, vnum) else v
        return self.bottom() <= n <= self.top()


def do_oasis_list(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    smin, rest = take_arg(argument)
    smax, rest = take_arg(rest)

    if subcmd == SCMD_OASIS_ZLIST:  # special case
        if smin and is_number(smin):
            print_zone(g, ch, zone_vnum(parse_int(smin)))
        else:
            _list_zones(g, ch)
        return

    range_ = _listing()
    if not smin or smin[0] == ".":
        range_.zone = room_utils.room_get_zone(g, char_get_in_room(ch))
    elif not smax:
        range_.zone = find_zone(g, zone_vnum(parse_int(smin)))
        if range_.zone is None:
            send_to_char(g, ch, "Sorry, there's no zone with that number\r\n")
            return
    else:
        range_.asked_min = parse_int(smin)
        range_.asked_max = parse_int(smax)
        if range_.asked_min + 500 < range_.asked_max:
            send_to_char(g, ch, "Really? Over 500?! You need to view that many at once? Come on...\r\n")
            return
        if range_.asked_min > range_.asked_max:
            send_to_char(
                g, ch, "List from {:d} to {:d} - Aren't we funny today!\r\n", range_.asked_min, range_.asked_max
            )
            return

    lists = {
        SCMD_OASIS_RLIST: _list_rooms,
        SCMD_OASIS_OLIST: _list_objects,
        SCMD_OASIS_MLIST: _list_mobiles,
        SCMD_OASIS_TLIST: _list_triggers,
        SCMD_OASIS_SLIST: _list_shops,
        SCMD_OASIS_GLIST: _list_guilds_in,
    }
    list_ = lists.get(subcmd)
    if list_ is None:
        send_to_char(g, ch, "You can't list that!\r\n")
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "SYSERR: do_oasis_list: Unknown list option: {:d}", subcmd)
        return
    list_(g, ch, range_)


def do_oasis_links(g: GameWorld, ch: Character, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if arg == "." or not arg:
        zrnum = room_utils.room_get_zone(g, char_get_in_room(ch))
        zvnum = nn(zrnum).number
    else:
        zvnum = zone_vnum(parse_int(arg))
        zrnum = find_zone(g, zvnum)

    if zrnum is None or zvnum == zone_vnum(-1):  # quirk: a zone numbered -1 is found, then refused
        send_to_char(g, ch, "No zone was found with that number.\n\r")
        return

    last = room_vnum(zrnum.top)
    first = room_vnum(zrnum.bot)

    send_to_char(g, ch, "Zone {:d} is linked to the following zones:\r\n", zvnum)
    for nr in g.rooms.vnums_in(first, last):
        for j in range(NUM_OF_DIRS):
            exit_ = room_get_dir_option(g, nr, j)
            if exit_ is not None:
                to_room = exit_.to_room
                if to_room is not None and zrnum is not room_utils.room_get_zone(g, to_room):
                    other = nn(room_utils.room_get_zone(g, to_room))
                    send_to_char(g, ch, "{:>3d} {:<30} at {:>5d} ({:<5}) ---> {:>5d}\r\n", other.number, other.name, nr,
                                 dirs[j], raw_or_none(to_room))  # fmt: skip


def _list_rooms(g: GameWorld, ch: Character, range_: _listing) -> None:
    send_to_char(
        g,
        ch,
        "@nIndex VNum    Room Name                                Exits\r\n----- ------- ---------------------------------------- -----@n\r\n",
    )
    counter = 0
    for i in g.rooms.vnums_in(room_vnum(range_.bottom()), room_vnum(range_.top())):
        counter += 1
        room = nn(room_of(g, i))
        send_to_char(g, ch, "{:>4d}) [@g{:<5d}@n] @[1]{}@n {}", counter, i,
                     printf_width(room.name, count_color_chars(room.name) + 44, True),
                     "[TRIG] " if room.proto_script else "")  # fmt: skip
        for j in range(NUM_OF_DIRS):  # the exits out of the zone
            exit_ = room_get_dir_option(g, i, j)
            if (
                exit_ is not None
                and exit_.to_room is not None
                and room_utils.room_get_zone(g, exit_.to_room) is not room_utils.room_get_zone(g, i)
            ):
                send_to_char(g, ch, "(@y{:d}@n)", raw_or_none(exit_.to_room))
        send_to_char(g, ch, "\r\n")
    if counter == 0:
        send_to_char(g, ch, "No rooms found for zone/range specified.\r\n")


def _list_mobiles(g: GameWorld, ch: Character, range_: _listing) -> None:
    send_to_char(
        g,
        ch,
        "@nIndex VNum    Mobile Name                    Race      Class     Level\r\n----- ------- -------------------------      --------- --------- -----\r\n",
    )
    if g.mob_prototypes.empty():
        return
    counter = 0
    for i in g.mob_prototypes.vnums():
        if not range_.holds(i):
            continue
        mob = nn(mob_proto_of(g, i))
        counter += 1
        send_to_char(g, ch, "@g{:>4d}@n) [@g{:<5d}@n] @[3]{} @C{:<9} @c{:<9} @y[{:>4d}]@n {}\r\n", counter, i,
                     printf_width(char_get_sdesc(mob), count_color_chars(char_get_sdesc(mob)) + 30, True),
                     char_true_race_name(mob), char_sensei_name(mob),
                     char_get_class_level(mob) + char_get_level_adj(mob) + char_get_race_level(mob),
                     " [TRIG]" if mob.proto_script else "")  # fmt: skip
    if counter == 0:
        send_to_char(g, ch, "None found.\r\n")


def _list_objects(g: GameWorld, ch: Character, range_: _listing) -> None:
    send_to_char(
        g,
        ch,
        "@nIndex VNum    Object Name                                  Object Type\r\n----- ------- -------------------------------------------- ----------------\r\n",
    )
    if g.object_prototypes.empty():
        return
    counter = 0
    for i in g.object_prototypes.vnums():
        if not range_.holds(i):
            continue
        obj = nn(obj_proto_of(g, i))
        counter += 1
        send_to_char(g, ch, "@g{:>4d}@n) [@g{:<5d}@n] @[2]{} @y[{}]@n{}\r\n", counter, i,
                     printf_width(obj.short_description, count_color_chars(obj.short_description) + 44, True),
                     item_types[obj.type_flag], " [TRIG]" if obj.proto_script else "")  # fmt: skip
    if counter == 0:
        send_to_char(g, ch, "None found.\r\n")


def _list_shops(g: GameWorld, ch: Character, range_: _listing) -> None:
    send_to_char(g, ch, "Index VNum    Shop Room(s)\r\n----- ------- ---------------------------------------------\r\n")
    counter = 0
    for shop in g.shops.all():
        if not range_.holds(shop_get_vnum(shop)):
            continue
        counter += 1
        send_to_char(g, ch, "@g{:>4d}@n) [@g{:<5d}@n]", counter, shop_get_vnum(shop))
        rooms = shop_rooms(shop)
        for j, r in enumerate(rooms):  # eight to a line
            send_to_char(g, ch, "{}@c[@y{:d}@c]@n", "\r\n              " if j > 0 and j % 8 == 0 else " ", r)
        if not rooms:
            send_to_char(g, ch, "@cNone.@n")
        send_to_char(g, ch, "\r\n")
    if counter == 0:
        send_to_char(g, ch, "None found.\r\n")


def _list_zones(g: GameWorld, ch: Character) -> None:
    """Every zone in the world (sort of like 'show zones')."""
    send_to_char(
        g,
        ch,
        "VNum  Zone Name                      Builder(s)\r\n----- ------------------------------ --------------------------------------\r\n",
    )
    for zone in g.zones.all():
        send_to_char(g, ch, "[@g{:>3d}@n] @c{} @y{:<1}@n\r\n", zone.number,
                     printf_width(until_nul(zone.name), count_color_chars(until_nul(zone.name)) + 30, True),
                     zone.builders)  # fmt: skip


def _list_triggers(g: GameWorld, ch: Character, range_: _listing) -> None:
    """List code by Ronald Evers - dlanor@xs4all.nl"""
    send_to_char(
        g,
        ch,
        "Index VNum    Trigger Name                        Type\r\n----- ------- -------------------------------------------------------\r\n",
    )
    counter = 0
    for index in g.trig_index.all():
        if not range_.holds(index.vnum):
            continue
        trig = nn(index.proto)
        counter += 1
        send_to_char(g, ch, "{:>4d}) [@g{:>5d}@n] @[1]{:<45.45} ", counter, index.vnum, trig.name)
        if trig.attach_type == OBJ_TRIGGER:
            send_to_char(g, ch, "obj @y{}@n\r\n", trig_type_names(trig.attach_type, trig.trigger_type))
        elif trig.attach_type == WLD_TRIGGER:
            send_to_char(g, ch, "wld @y{}@n\r\n", trig_type_names(trig.attach_type, trig.trigger_type))
        else:
            send_to_char(g, ch, "mob @y{}@n\r\n", trig_type_names(trig.attach_type, trig.trigger_type))
    # quirk: listing a zone, the range is -1 to -1
    if counter == 0:
        send_to_char(g, ch, "No triggers found from {:d} to {:d}.\r\n", range_.asked_min, range_.asked_max)


def _list_guilds_in(g: GameWorld, ch: Character, range_: _listing) -> None:
    list_guilds(g, ch, range_.zone, vnum_range(range_.asked_min, range_.asked_max))
