"""The builders' listings, as libs/dbat/src/olc/oasis_list.cpp: so far only print_zone(), which stat and show use. The
list commands come with OLC (P6)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.entities.accessors import room_get_zone
from dbat.entities.character_utils import find_zone, send_to_char
from dbat.flag_set import flag_names
from dbat.structs import GameWorld, char_data
from dbat.systems.guild import count_guilds
from dbat.systems.shop import count_shops
from dbat.vnum import raw_or_none, vnum_range, zone_vnum

__all__ = ["print_zone"]


def print_zone(g: GameWorld, ch: char_data, vnum: zone_vnum) -> None:
    """Prints all of the zone information for the selected zone"""
    zone = find_zone(g, vnum)
    if zone is None:
        send_to_char(g, ch, "Zone #{:d} does not exist in the database.\r\n", raw_or_none(vnum))
        return

    bottom, top = zone.bot, zone.top
    in_zone = vnum_range(bottom, top)
    rooms = sum(1 for _, room in g.rooms.visit() if room_get_zone(room) is zone)
    mobiles = sum(1 for v in g.mob_index.vnums() if in_zone.holds(v))
    objects = sum(1 for v in g.obj_index.vnums() if in_zone.holds(v))
    triggers = sum(1 for trig in g.trig_index.all() if in_zone.holds(trig.vnum))

    send_to_char(g, ch,
                 "@gVirtual Number = @c{:d}\r\n@gName of zone   = @c{}\r\n@gBuilders       = @c{}\r\n@gLifespan       = @c{:d}\r\n@gAge            = @c{:d}\r\n@gBottom of Zone = @c{:d}\r\n@gTop of Zone    = @c{:d}\r\n@gReset Mode     = @c{}\r\n@gMin Level      = @c{:d}\r\n@gMax Level      = @c{:d}\r\n@gZone Flags     = @c{}\r\n@gSize\r\n@g   Rooms       = @c{:d}\r\n@g   Objects     = @c{:d}\r\n@g   Mobiles     = @c{:d}\r\n@g   Shops       = @c{:d}\r\n@g   Triggers    = @c{:d}\r\n@g   Guilds      = @c{:d}@n\r\n",
                 raw_or_none(zone.number), zone.name, zone.builders, zone.lifespan, zone.age, zone.bot, zone.top,
                 ("Reset when no players are in zone." if zone.reset_mode == 1 else "Normal reset.") if zone.reset_mode else "Never reset",
                 zone.min_level, zone.max_level, flag_names(zone.zone_flags), rooms, objects, mobiles,
                 count_shops(g, vnum_range(bottom, top)), triggers, count_guilds(g, vnum_range(bottom, top)))  # fmt: skip
