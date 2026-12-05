"""Houses, as libs/dbat/src/db/house.cpp: entering them, and the house commands (their files are storage.houses')."""

from __future__ import annotations

from dbat.consts import (
    MAX_GUESTS,
    MAX_HOUSES,
    AdminFlag,
    AdminLevel,
    Direction,
    HouseMode,
    LogLevel,
    RoomFlag,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_get_dir_option
from dbat.storage import houses
from dbat.storage.etc import save_house_control
from dbat.structs import house_control_rec
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import CAP, asctime_text, is_abbrev, parse_int, upper_first
from dbat.vnum import raw_or_none, room_vnum

__all__ = [
    "HCONTROL_FORMAT",
    "House_can_enter",
    "do_hcontrol",
    "do_house",
    "hcontrol_list_houses",
]


def House_can_enter(ch: Character, house: room_vnum | None) -> bool:
    """Whether ch may enter the house: anyone, unless it is private and ch neither owns it nor is a guest."""
    g = ch.world
    h = g.house(house)
    if has_flag(ch, AdminFlag.ALLHOUSES) or h is None:
        return True
    if h.mode in (HouseMode.CLAN, HouseMode.UNOWNED):
        return True
    if h.mode == HouseMode.PRIVATE:
        return ch.idnum == h.owner or ch.idnum in h.guests
    return False


def _House_list_guests(ch: Character, house: house_control_rec, quiet: bool) -> None:
    g = ch.world
    if not house.guests:
        if not quiet:
            ch.send("  Guests: None\r\n")
        return

    ch.send("  Guests: ")
    num_printed = 0
    for guest in house.guests:
        temp = g.player_name(guest)  # Avoid <UNDEF>. -gg 6/21/98
        if temp is None:
            continue
        num_printed += 1
        ch.send("{} ", upper_first(temp))
    if num_printed == 0:
        ch.send("all dead")
    ch.send("\r\n")


def hcontrol_list_houses(ch: Character) -> None:
    g = ch.world
    if not g.houses:
        ch.send("No houses have been defined.\r\n")
        return

    ch.send(
        "Address  Atrium  Build Date  Guests  Owner        Last Paymt\r\n"
        "-------  ------  ----------  ------  ------------ ----------\r\n"
    )
    for house in g.houses:
        temp = g.player_name(house.owner)
        if temp is None:
            continue
        built_on = asctime_text(house.built_on)[:10] if house.built_on else "Unknown"
        last_pay = asctime_text(house.last_payment)[:10] if house.last_payment else "None"
        ch.send(
            "{:>7d} {:<10}    {:>2d}    {:<12} {}\r\n",
            raw_or_none(house.vnum),
            built_on,
            len(house.guests),
            CAP(temp),
            last_pay,
        )
        _House_list_guests(ch, house, True)


# "House Control" functions

HCONTROL_FORMAT = (
    "Usage: hcontrol build <house vnum> <exit direction> <player name>\r\n"
    "       hcontrol destroy <house vnum>\r\n"
    "       hcontrol pay <house vnum>\r\n"
    "       hcontrol show\r\n"
)


def _hcontrol_build_house(ch: Character, arg: str) -> None:
    g = ch.world
    if len(g.houses) >= MAX_HOUSES:
        ch.send("Max houses already defined.\r\n")
        return

    # first arg: house's vnum
    arg1, arg = take_arg(arg)
    if not arg1:
        ch.send(HCONTROL_FORMAT)
        return
    virt_house = room_vnum(parse_int(arg1))
    real_house = virt_house
    if g.room(real_house) is None:
        ch.send("No such room exists.\r\n")
        return
    if g.house(virt_house) is not None:
        ch.send("House already exists.\r\n")
        return

    # second arg: direction of house's exit
    arg1, arg = take_arg(arg)
    if not arg1:
        ch.send(HCONTROL_FORMAT)
        return
    way = Direction.find(arg1)
    if way is None:
        ch.send("'{}' is not a valid direction.\r\n", arg1)
        return
    exit_ = room_get_dir_option(g, real_house, way)
    if exit_ is None or exit_.to_room is None:
        ch.send("There is no exit {} from room {:d}.\r\n", way.label, virt_house)
        return

    # third arg: player's name
    arg1, arg = take_arg(arg)
    if not arg1:
        ch.send(HCONTROL_FORMAT)
        return
    owner = g.player_id(arg1)
    if owner < 0:
        ch.send("Unknown player '{}'.\r\n", arg1)
        return

    temp_house = house_control_rec()
    temp_house.mode = HouseMode.PRIVATE
    temp_house.vnum = virt_house
    temp_house.exit_num = way.id
    temp_house.built_on = g.now()
    temp_house.last_payment = 0
    temp_house.owner = owner

    g.houses.append(temp_house)

    set_flag(g.room(real_house), RoomFlag.HOUSE, True)
    houses.save_house(g, virt_house)

    ch.send("House built.  Mazel tov!\r\n")
    save_house_control(g)


def _hcontrol_destroy_house(ch: Character, arg: str) -> None:
    g = ch.world
    if not arg:
        ch.send(HCONTROL_FORMAT)
        return
    house = g.house(room_vnum(parse_int(arg)))
    if house is None:
        ch.send("Unknown house.\r\n")
        return
    real_atrium = house.atrium
    if g.room(real_atrium) is None:
        mud_log("SYSERR: House {:d} had invalid atrium {:d}!", parse_int(arg), raw_or_none(real_atrium))
    else:
        set_flag(g.room(real_atrium), RoomFlag.ATRIUM, False)

    real_house = house.vnum
    if g.room(real_house) is None:
        mud_log("SYSERR: House {:d} had invalid vnum {:d}!", parse_int(arg), raw_or_none(real_house))
    else:
        set_flag(g.room(real_house), RoomFlag.HOUSE, False)
        set_flag(g.room(real_house), RoomFlag.HOUSE_CRASH, False)

    houses.delete_house(house.vnum)

    g.houses.remove(house)

    ch.send("House deleted.\r\n")
    save_house_control(g)

    # Now, reset the room_flag.atrium flag on all existing houses' atriums, just in case the house we just deleted
    # shared an atrium with another house. --JE 9/19/94
    for other in g.houses:
        real_atrium = other.atrium
        if g.room(real_atrium) is not None:
            set_flag(g.room(real_atrium), RoomFlag.ATRIUM, True)


def _hcontrol_pay_house(ch: Character, arg: str) -> None:
    g = ch.world
    if not arg:
        ch.send(HCONTROL_FORMAT)
        return
    house = g.house(room_vnum(parse_int(arg)))
    if house is None:
        ch.send("Unknown house.\r\n")
        return
    mudlog(g, LogLevel.NORMAL, max(AdminLevel.IMMORTAL, ch.invis_level), True, "Payment for house {} collected by {}.",
           arg, ch.display_name())  # fmt: skip
    house.last_payment = g.now()
    save_house_control(g)
    ch.send("Payment recorded.\r\n")


def do_hcontrol(ch: Character, argument: str) -> None:
    """The hcontrol command itself, used by imms to create/destroy houses."""
    arg1, rest = take_word(argument)
    arg2 = skip_spaces(rest)

    if is_abbrev(arg1, "build"):
        _hcontrol_build_house(ch, arg2)
    elif is_abbrev(arg1, "destroy"):
        _hcontrol_destroy_house(ch, arg2)
    elif is_abbrev(arg1, "pay"):
        _hcontrol_pay_house(ch, arg2)
    elif is_abbrev(arg1, "show"):
        hcontrol_list_houses(ch)
    else:
        ch.send(HCONTROL_FORMAT)


def do_house(ch: Character, argument: str) -> None:
    g = ch.world
    arg, _ = take_arg(argument)

    if not has_flag(g.room(ch.in_room), RoomFlag.HOUSE):
        ch.send("You must be in your house to set guests.\r\n")
        return
    house = g.house(ch.in_room)
    if house is None:
        ch.send("Um.. this house seems to be screwed up.\r\n")
        return
    if ch.idnum != house.owner:
        ch.send("Only the primary owner can set guests.\r\n")
    elif not arg:
        _House_list_guests(ch, house, False)
    elif (id_ := g.player_id(arg)) < 0:
        ch.send("No such player.\r\n")
    elif id_ == ch.idnum:
        ch.send("It's your house!\r\n")
    else:
        if id_ in house.guests:
            house.guests.remove(id_)
            save_house_control(g)
            ch.send("Guest deleted.\r\n")
            return
        if len(house.guests) == MAX_GUESTS:
            ch.send("You have too many guests.\r\n")
            return
        house.guests.append(id_)
        save_house_control(g)
        ch.send("Guest added.\r\n")
