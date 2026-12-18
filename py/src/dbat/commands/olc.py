"""The OLC commands: opening each editor (and its checks and "save" form), the lists, copying and digging rooms,
and the help index; as libs/dbat/src/olc/oasis.cpp, oasis_list.cpp and oasis_copy.cpp, and each editor's command. The
editors themselves are in dbat.olc."""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.base import Command, Name
from dbat.commands.informative.help import search_help
from dbat.consts import (
    AEDIT_PERMISSION,
    HEDIT_PERMISSION,
    AdminLevel,
    AssemblyType,
    BootMode,
    ConnectionState,
    Direction,
    LogLevel,
    Position,
    PrefFlag,
    RoomFlag,
    SaveKind,
    ScriptType,
)
from dbat.dg.wizard import type_names
from dbat.entities import Character, Room, Zone
from dbat.entities.areas import Area
from dbat.entities.assemblies import assemblyCreate, assemblyDestroy
from dbat.entities.flags import has_flag
from dbat.entities.location import read_place
from dbat.net.messages import To, act
from dbat.olc.cedit import save_config, start_config_editor
from dbat.olc.editor import text_or_undefined
from dbat.storage.etc import save_assemblies, save_house_control
from dbat.storage.text import save_help, save_socials
from dbat.storage.world import index_boot, save_guilds, save_mobiles, save_objects, save_shops, save_zone
from dbat.structs import GameWorld, guild_vnum, mob_vnum, obj_vnum, room_vnum, shop_vnum, trig_vnum, zone_vnum
from dbat.systems.guild import list_guilds
from dbat.systems.maputils import update_space
from dbat.systems.search import SearchTarget, get_obj_in_equip_vis, get_obj_in_list_vis, get_obj_vis
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.util.stringutils import (
    is_abbrev,
    is_number,
    pad_coloured,
    parse_int,
)
from dbat.vnum import raw_or_none, vnum, vnum_range
lazy from dbat.dg.olc import TriggerEditor, start_trigger_editor
lazy from dbat.net.session import GameSession
lazy from dbat.olc.aedit import start_social_editor
lazy from dbat.olc.areaedit import AreaEditor, start_area_editor
lazy from dbat.olc.assedit import start_assembly_editor
lazy from dbat.olc.editor import clear_screen
lazy from dbat.olc.gedit import GuildEditor, start_guild_editor
lazy from dbat.olc.hedit import start_help_editor
lazy from dbat.olc.hsedit import HouseEditor, start_house_editor
lazy from dbat.olc.medit import MobEditor, start_mob_editor
lazy from dbat.olc.oedit import ObjectEditor, start_iedit, start_object_editor
lazy from dbat.olc.redit import RoomEditor, redit_save_internally, start_room_editor
lazy from dbat.olc.sedit import ShopEditor, start_shop_editor
lazy from dbat.olc.tedit import start_text_file_editor
lazy from dbat.olc.zedit import ZoneEditor, new_zone, start_zone_editor

REMODEL_DROID = obj_vnum(19094)  # the R.A.D. a mortal remodels a room with


def send_cannot_edit(ch: Character, zone: zone_vnum | None) -> None:
    g = ch.world
    ch.send(f"You do not have permission to edit zone {raw_or_none(zone)}.")
    own = ch.olc_zone
    if own is not None:
        ch.send(f"  Try zone {own}.")
    ch.send("\r\n")
    mudlog(
        g,
        LogLevel.BRIEF,
        AdminLevel.IMPLEMENTOR,
        True,
        f"OLC: {ch.display_name()} tried to edit zone {raw_or_none(zone)} allowed zone {raw_or_none(ch.olc_zone)}",
    )


def zone_to_save(ch: Character, named: str, lowest_own: zone_vnum | None = None) -> int | None:
    """The zone "save" names: a number, or the builder's own zone (from lowest_own up)."""
    g = ch.world
    lowest = lowest_own if lowest_own is not None else zone_vnum(0)
    number: int | None = None
    if is_number(named):
        number = parse_int(named)
    else:
        own = ch.olc_zone
        if own is not None and own >= lowest:
            zone = g.zone(own)
            if zone is not None:
                number = zone.number.value
    if number is None:
        ch.send("Save which zone?\r\n")
    return number


def zone_to_edit(ch: Character, number: int, by_zone_number: bool) -> Zone | None:
    """The zone numbered, or the one whose range holds the number, if ch may edit it; told why not."""
    g = ch.world
    return _if_editable(ch, g.zone(zone_vnum(number)) if by_zone_number else g.zone_holding(number))


def _if_editable(ch: Character, zone: Zone | None) -> Zone | None:
    if zone is None:
        ch.send("Sorry, there is no zone for that number!\r\n")
        return None
    if not ch.can_edit_zone(zone):
        send_cannot_edit(ch, zone.number)
        return None
    return zone


def save_zone_files(ch: Character, zone: Zone, things: str, info: str,
                    save: Callable[[GameWorld, Zone], bool]) -> None:  # fmt: skip
    g = ch.world
    ch.send(f"Saving all {things} in zone {zone.number}.\r\n")
    mudlog(
        g,
        LogLevel.COMPLETE,
        max(AdminLevel.BUILDER, ch.invis_level),
        True,
        f"OLC: {ch.display_name()} saves {info} for zone {zone.number}.",
    )
    save(g, zone)


def _number_or_save(ch: Character, buf1: str, buf2: str) -> tuple[bool, int | None, bool]:
    """A number typed, or "save" and a zone: (going on, the number from "save" if any, whether it was "save")."""
    if not buf1[0].isdigit():
        if buf1.lower() != "save":
            ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
            return False, None, False
        chosen = zone_to_save(ch, buf2)
        return chosen is not None, chosen, True
    return True, None, False


def do_oasis_redit(ch: Character, argument: str) -> None:
    g = ch.world
    builder = ch.admlevel >= AdminLevel.IMMORTAL
    buf1 = buf2 = ""
    if builder:
        buf1, rest = take_arg(argument)
        buf2, rest = take_arg(rest)

    if not builder and RoomFlag.CANREMODEL not in ch.location.room_flags:
        ch.send("You can not remodel this room.\r\n")
        return

    # A mortal remodels with a droid, which is used up
    droid = next((o for o in ch.inventory if o.item_number == REMODEL_DROID), None)
    if not builder:
        if droid is None:
            ch.send("You do not have a R.A.D. Remodeling Assistance Droid.\r\n")
            return
        act(
            "@GYou open up the computer panel on the droid and begin to program its remodeling routine.@n",
            ch,
            to=To.ACTOR,
        )
        act("@g$n@G opens up a computer panel on some kind of small spherical droid and begins to program it.@n", ch)
        droid.extract()

    chosen: int | None = None  # the number given, or from "save"
    save = False
    if not buf1 or not builder:
        here = ch.location.vnum
        chosen = here.value if here is not None else None
    elif (room := read_place(buf1)) is not None:  # (one that isn't there yet is made)
        chosen = room.value
    elif buf1[0].isdigit():  # too big to be a room's
        ch.send("Sorry, there is no zone for that number!\r\n")
        return
    else:
        if buf1.lower() != "save":
            ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
            return
        save = True
        chosen = zone_to_save(ch, buf2, zone_vnum(0))
        if chosen is None:
            return
    number = chosen if chosen is not None else 0

    for dd in g.each_connection():
        session = dd.olc
        if (
            not save
            and dd.state == ConnectionState.REDIT
            and isinstance(session, RoomEditor)
            and session.vnum == room_vnum(number)
        ):
            ch.send(f"That room is currently being edited by {nn(dd.character).name_seen_by(ch)}.\r\n")
            return

    d = nn(ch.desc)
    editor = RoomEditor(d)
    editor.attach("do_oasis_redit")

    editor.zone = g.zone(zone_vnum(number)) if save else g.zone_for_room(room_vnum(number))
    if editor.zone is None:
        ch.send("Sorry, there is no zone for that number!\r\n")
        d.olc = None
        return
    if builder and not ch.can_edit_zone(editor.zone):
        send_cannot_edit(ch, editor.zone.number)
        d.olc = None
        return

    if save:
        save_zone_files(ch, editor.zone, "rooms", "room info", save_zone)
        d.olc = None
        return
    start_room_editor(d, editor, number)


def do_oasis_oedit(ch: Character, argument: str) -> None:
    g = ch.world
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf1:
        ch.send("Specify an object VNUM to edit.\r\n")
        return
    going, chosen, save = _number_or_save(ch, buf1, buf2)
    if not going:
        return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in g.each_connection():
        session = dd.olc
        if dd.state == ConnectionState.OEDIT and isinstance(session, ObjectEditor) and session.vnum == obj_vnum(number):
            ch.send(f"That object is currently being edited by {nn(dd.character).name_seen_by(ch)}.\r\n")
            return

    d = nn(ch.desc)
    editor = ObjectEditor(d)
    editor.attach("do_oasis")
    editor.zone = zone_to_edit(ch, number, save)
    if editor.zone is None:
        d.olc = None
        return
    if save:
        save_zone_files(ch, editor.zone, "objects", "object info", save_objects)
        d.olc = None
        return
    start_object_editor(d, editor, number)


def do_iedit(ch: Character, argument: str) -> None:
    arg, _ = take_arg(argument)

    if not arg or not argument:
        ch.send("You must supply an object name.\r\n")
        return

    k = get_obj_in_equip_vis(ch, SearchTarget(arg), ch.equipment)
    if k is None:
        k = get_obj_in_list_vis(ch, SearchTarget(arg), ch.carrying)
    if k is None:
        k = get_obj_in_list_vis(ch, SearchTarget(arg), ch.location.contents_ids)
    if k is None:
        k = get_obj_vis(ch, SearchTarget(arg))
    if k is None:
        ch.send("Couldn't find that object. Sorry.\r\n")
        return

    start_iedit(nn(ch.desc), k)


def do_oasis_medit(ch: Character, argument: str) -> None:
    g = ch.world
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf1:
        ch.send("Specify a mobile VNUM to edit.\r\n")
        return
    going, chosen, save = _number_or_save(ch, buf1, buf2)
    if not going:
        return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in g.each_connection():
        session = dd.olc
        if dd.state == ConnectionState.MEDIT and isinstance(session, MobEditor) and session.vnum == mob_vnum(number):
            ch.send(f"That mobile is currently being edited by {nn(dd.character).display_name()}.\r\n")
            return

    d = nn(ch.desc)
    editor = MobEditor(d)
    editor.attach("do_oasis_medit")
    editor.zone = zone_to_edit(ch, number, save)
    if editor.zone is None:
        d.olc = None
        return
    if save:
        save_zone_files(ch, editor.zone, "mobiles", "mobile info", save_mobiles)
        d.olc = None
        return
    start_mob_editor(d, editor, number)


def do_oasis_zedit(ch: Character, argument: str) -> None:
    g = ch.world
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    chosen: int | None = None  # the number given, or from "save"
    save = False
    if not buf1:  # the zone the builder is standing in
        here = ch.location.vnum
        chosen = here.value if here is not None else None
    elif (room := read_place(buf1)) is not None:
        chosen = room.value
    elif buf1[0].isdigit():  # too big to be a room's
        ch.send("Sorry, there is no zone for that number!\r\n")
        return
    else:
        if buf1.lower() == "save":
            save = True
            chosen = zone_to_save(ch, buf2)
            if chosen is None:
                return
        elif ch.admlevel >= AdminLevel.IMPLEMENTOR:
            if buf1.lower() != "new" or not skip_spaces(rest):
                ch.send("Format: zedit new <zone number> <bottom-room> <upper-room>\r\n")
            else:
                bottom, rest = take_arg(rest)
                top, rest = take_arg(rest)
                zone_number = parse_int(buf2)
                lowest, highest = read_place(bottom), read_place(top)
                if lowest is None or highest is None:
                    ch.send("Format: zedit new <zone number> <bottom-room> <upper-room>\r\n")
                    return
                # any negative, refused as -1
                new_zone(ch, zone_vnum(-1 if zone_number < 0 else zone_number), lowest, highest)
            return
        else:
            ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
            return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in g.each_connection():
        session = dd.olc
        if (
            not save
            and dd.state == ConnectionState.ZEDIT
            and isinstance(session, ZoneEditor)
            and session.room == room_vnum(number)
        ):
            ch.send(f"That zone is currently being edited by {nn(dd.character).name_seen_by(ch)}.\r\n")
            return

    d = nn(ch.desc)
    editor = ZoneEditor(nn(ch.desc))
    editor.attach("do_oasis_zedit")
    found = g.zone(zone_vnum(number)) if save else g.zone_for_room(room_vnum(number))
    zone = editor.zone = _if_editable(ch, found)
    if zone is None:
        d.olc = None
        return
    if save:
        ch.send(f"Saving all zone information for zone {zone.number}.\r\n")
        mudlog(
            g,
            LogLevel.COMPLETE,
            max(AdminLevel.BUILDER, ch.invis_level),
            True,
            f"OLC: {ch.display_name()} saves zone information for zone {zone.number}.",
        )
        save_zone(g, zone)
        d.olc = None
        return
    start_zone_editor(d, editor, number)


def do_oasis_sedit(ch: Character, argument: str) -> None:
    g = ch.world
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf1:
        ch.send("Specify a shop VNUM to edit.\r\n")
        return
    going, chosen, save = _number_or_save(ch, buf1, buf2)
    if not going:
        return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in g.each_connection():
        session = dd.olc
        if (
            dd.state == ConnectionState.SEDIT
            and isinstance(session, ShopEditor)
            and session.number == shop_vnum(number)
        ):
            ch.send(f"That shop is currently being edited by {nn(dd.character).name_seen_by(ch)}.\r\n")
            return

    d = nn(ch.desc)
    editor = ShopEditor(nn(ch.desc))
    editor.attach("do_oasis_sedit")
    zone = editor.zone = zone_to_edit(ch, number, save)
    if zone is None:
        d.olc = None
        return
    if save:
        save_zone_files(ch, zone, "shops", "shop info", save_shops)
        d.olc = None
        return
    start_shop_editor(d, editor, number)


def do_oasis_gedit(ch: Character, argument: str) -> None:
    g = ch.world
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf1:
        ch.send("Specify a guild VNUM to edit.\r\n")
        return
    going, chosen, save = _number_or_save(ch, buf1, buf2)
    if not going:
        return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in g.each_connection():
        session = dd.olc
        if (
            dd.state == ConnectionState.GEDIT
            and isinstance(session, GuildEditor)
            and session.number == guild_vnum(number)
        ):
            ch.send(f"That guild is currently being edited by {nn(dd.character).name_seen_by(ch)}.\r\n")
            return

    d = nn(ch.desc)
    editor = GuildEditor(d)
    editor.attach("do_oasis_gedit")
    zone = editor.zone = zone_to_edit(ch, number, save)
    if zone is None:
        d.olc = None
        return
    if save:
        save_zone_files(ch, zone, "guilds", "guild info", save_guilds)
        d.olc = None
        return
    start_guild_editor(d, editor, number)


def do_oasis_hedit(ch: Character, argument: str) -> None:
    g = ch.world
    d = ch.desc

    # No building as a mob or while being forced.
    if ch.is_npc() or d is None or d.state != ConnectionState.PLAYING:
        return
    if g.HEDITS:
        ch.send("Sorry, only one person can edit help files at a time.\r\n")
        return

    arg, _ = take_arg(argument)
    if not arg:
        ch.send("Please specify a help entry to edit.\r\n")
        return
    if arg.lower() == "save":
        mudlog(
            g,
            LogLevel.COMPLETE,
            max(AdminLevel.BUILDER, ch.invis_level),
            True,
            f"OLC: {ch.display_name()} saves help files.",
        )
        if save_help(g):  # otherwise still listed as unsaved
            g.mark_saved(HEDIT_PERMISSION, SaveKind.HLP)
            # Reboot the help files.
            g.help_table.clear()
            index_boot(g, BootMode.HLP)
        ch.send("Saving help files.\r\n")
        return

    start_help_editor(d, arg)


def do_areaedit(ch: Character, argument: str) -> None:
    """areaedit <number>, areaedit new <zone>, or areaedit alone for the Area of the tile ch stands in."""
    g = ch.world
    word, rest = take_arg(argument)
    if word.lower() == "new":
        zword, _ = take_arg(rest)
        zone = g.zone(zone_vnum(parse_int(zword))) if zword.isdigit() else None
        if zone is None:
            ch.send("Usage: areaedit new <zone>\r\nThere is no such zone.\r\n")
            return
        if not ch.can_edit_zone(zone):
            send_cannot_edit(ch, zone.number)
            return
        area = Area(g, number=0, name="A new Area", zone_number=zone.number)
        start_area_editor(nn(ch.desc), area, new=True)
        return
    if not word:
        number = ch.location.area
        if number is None:
            ch.send("Usage: areaedit <number> | areaedit new <zone>\r\n(Alone, it edits the Area you stand in.)\r\n")
            return
    elif word.isdigit():
        number = int(word)
    else:
        ch.send("Usage: areaedit <number> | areaedit new <zone>\r\n")
        return
    area = g.areas.get(number)
    if area is None:
        ch.send("There is no Area of that number.\r\n")
        return
    if not ch.can_edit_zone(area.zone):
        send_cannot_edit(ch, area.zone_number)
        return
    for dd in g.each_connection():
        session = dd.olc
        if isinstance(session, AreaEditor) and not session.new and session.area.number == number:
            ch.send(f"That Area is currently being edited by {nn(dd.character).name_seen_by(ch)}.\r\n")
            return
    start_area_editor(nn(ch.desc), area, new=False)


def do_arealist(ch: Character, argument: str) -> None:
    """arealist [zone]: the Areas, or those of one zone."""
    g = ch.world
    word, _ = take_arg(argument)
    zone = zone_vnum(parse_int(word)) if word.isdigit() else None
    shown = [a for _, a in sorted(g.areas.items()) if zone is None or a.zone_number == zone]
    if not shown:
        ch.send("No Areas found.\r\n")
        return
    ch.send("@nNum   Zone  Name                           Shapes Overrides In play\r\n"
            "----- ----- ------------------------------ ------ --------- -------\r\n")  # fmt: skip
    for a in shown:
        ch.send(
            f"@g{a.number:>5}@n {raw_or_none(a.zone_number):>5} @y{a.name:<30.30}@n {len(a.shapes):>6} "
            f"{len(a.overrides):>9} {len(a.tiles):>7}\r\n"
        )


def do_oasis_hsedit(ch: Character, argument: str) -> None:
    g = ch.world
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)
    chosen: int | None = None  # a house's room, or after "save" a zone's number
    save = False

    # If there aren't any arguments...grab the number of the current room...
    if not buf1:
        here = ch.location.vnum
        chosen = here.value if here is not None else None
    elif (room := read_place(buf1)) is not None:
        chosen = room.value
    elif buf1[0].isdigit():  # too big to be a room's
        ch.send("Sorry, there is no zone for that number!\r\n")
        return
    else:
        if buf1.lower() != "save":
            ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
            return
        save = True
        chosen = zone_to_save(ch, buf2)
        if chosen is None:
            return
    number = chosen if chosen is not None else 0

    # Check that whatever it is isn't already being edited.
    for dd in g.each_connection():
        session = dd.olc
        if (
            not save
            and dd.state == ConnectionState.HSEDIT
            and isinstance(session, HouseEditor)
            and session.number == room_vnum(number)
        ):
            ch.send(f"That house is currently being edited by {nn(dd.character).name_seen_by(ch)}.\r\n")
            return

    d = nn(ch.desc)
    editor = HouseEditor(d)
    editor.attach("do_oasis_hsedit")

    zone = editor.zone = g.zone(zone_vnum(number)) if save else g.zone_for_room(room_vnum(number))
    if zone is None:
        ch.send("Sorry, there is no zone for that number!\r\n")
        d.olc = None
        return
    # Everyone but IMPLs can only edit zones they have been assigned.
    if not ch.can_edit_zone(zone):
        ch.send(f" You do not have permission to edit zone {zone.number}. Try zone {raw_or_none(ch.olc_zone)}.\r\n")
        mudlog(
            g,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            f"OLC: {ch.display_name()} tried to edit zone {zone.number} allowed zone {raw_or_none(ch.olc_zone)}",
        )
        d.olc = None
        return
    if save:
        ch.send(f"Saving all houses in zone {zone.number}.\r\n")
        mudlog(
            g,
            LogLevel.COMPLETE,
            max(AdminLevel.BUILDER, ch.invis_level),
            True,
            f"OLC: {ch.display_name()} saves house info for zone {zone.number}.",
        )
        save_house_control(g)
        d.olc = None
        return
    start_house_editor(d, editor, number)


def do_oasis_aedit(ch: Character, argument: str) -> None:
    g = ch.world
    if not g.config_info.operation.use_new_socials:
        ch.send("Socials cannot be edited at the moment.\r\n")
        return
    if ch.olc_zone != AEDIT_PERMISSION and ch.admlevel < AdminLevel.BUILDER:
        ch.send("You don't have access to editing socials.\r\n")
        return
    for dd in g.each_connection():
        if dd.state == ConnectionState.AEDIT:
            ch.send("Sorry, only one can edit socials at a time.\r\n")
            return

    arg, _ = take_arg(argument)
    if not arg:
        ch.send("Please specify a social to edit.\r\n")
        return

    d = nn(ch.desc)
    if arg.lower() == "save":
        mudlog(
            g,
            LogLevel.COMPLETE,
            max(AdminLevel.BUILDER, ch.invis_level),
            True,
            f"OLC: {ch.display_name()} saves socials.",
        )
        ch.send("Writing social file..\r\n")
        if save_socials(g):  # otherwise still listed as unsaved
            g.mark_saved(AEDIT_PERMISSION, SaveKind.ACT)
        ch.send("Done.\r\n")
        return

    start_social_editor(d, arg)


# A social's messages, in the order the menu and astat list them: (key, label, the SocialMessages field)
_MESSAGES = (
    ("a", "Char    [NO ARG]", "char_no_arg"),
    ("b", "Others  [NO ARG]", "others_no_arg"),
    ("c", "Char [NOT FOUND]", "not_found"),
    ("d", "Char  [ARG SELF]", "char_auto"),
    ("e", "Others[ARG SELF]", "others_auto"),
    ("f", "Char      [VICT]", "char_found"),
    ("g", "Others    [VICT]", "others_found"),
    ("h", "Victim    [VICT]", "vict_found"),
    ("i", "Char  [BODY PRT]", "char_body_found"),
    ("j", "Others[BODY PRT]", "others_body_found"),
    ("k", "Victim[BODY PRT]", "vict_body_found"),
    ("l", "Char       [OBJ]", "char_obj_found"),
    ("m", "Others     [OBJ]", "others_obj_found"),
)


def do_astat(ch: Character, argument: str) -> None:
    g = ch.world
    if ch.is_npc():
        return
    arg, _ = take_arg(argument)
    if not arg:
        ch.send("Astat which social?\r\n")
        return

    socials = g.soc_mess_list[: g.top_of_socialt + 1]
    social = next((s for s in socials if is_abbrev(arg, s.command)), None)
    if social is None:
        ch.send("No such social.\r\n")
        return

    messages = ""
    for key, label, field in _MESSAGES:
        text: str | None = getattr(social, field)
        messages += f"{key}) {label}: @c{text if text is not None else ''}@n\r\n"
    ch.send(
        f"n) Command         : @y{social.command:<15.15}@n 1) Sort as Command : @y{social.sort_as:<15.15}@n\r\n"
        f"2) Min Position[CH]: @c{social.min_char_position.label:<8.8}@n        3) Min Position[VT]: "
        f"@c{social.min_victim_position.label:<8.8}@n\r\n"
        f"4) Min Level   [CH]: @c{social.min_level_char:<3}@n             5) Show if Invis   : "
        f"@c{'HIDDEN' if social.hide else 'NOT HIDDEN'}@n\r\n"
        f"{messages}"
    )


def do_oasis_trigedit(ch: Character, argument: str) -> None:
    g = ch.world
    argument = skip_spaces(argument)
    if not argument or not argument[0].isdigit():
        ch.send("Specify a trigger VNUM to edit.\r\n")
        return
    number = trig_vnum(parse_int(argument))

    for dd in g.each_connection():
        session = dd.olc
        if dd.state == ConnectionState.TRIGEDIT and isinstance(session, TriggerEditor) and session.vnum == number:
            ch.send(f"That trigger is currently being edited by {nn(dd.character).display_name()}.\r\n")
            return

    d = nn(ch.desc)
    editor = TriggerEditor(nn(ch.desc))
    editor.attach("do_oasis_trigedit")
    editor.zone = zone_to_edit(ch, number.value, False)
    if editor.zone is None:
        d.olc = None
        return
    start_trigger_editor(d, editor, number)


def do_oasis_cedit(ch: Character, argument: str) -> None:
    g = ch.world
    buf1, _ = take_arg(argument)

    if ch.admlevel < AdminLevel.GREATER_GOD:
        ch.send("You can't modify the game configuration.\r\n")
        return
    if not buf1:
        start_config_editor(nn(ch.desc))
        return
    if buf1.lower() != "save":
        ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
        return

    ch.send("Saving the game configuration.\r\n")
    mudlog(
        g,
        LogLevel.COMPLETE,
        max(AdminLevel.BUILDER, ch.invis_level),
        True,
        f"OLC: {ch.display_name()} saves the game configuration.",
    )
    save_config(g, None)


def _assedit_usage(d: GameSession) -> None:
    nn(d.character).send("Usage: assedit <vnum>\r\n")
    nn(d.character).send("     : assedit new <vnum>\r\n")
    nn(d.character).send("     : assedit delete <vnum>\r\n")


def do_assedit(ch: Character, argument: str) -> None:
    g = ch.world
    if ch.is_npc():
        return
    for dd in g.each_connection():
        if dd.state == ConnectionState.ASSEDIT:
            ch.send("Assemblies are already being editted by someone.\r\n")
            return

    buf, rest = take_arg(argument)
    buf2, rest = take_arg(rest)
    d = nn(ch.desc)
    actor = nn(d.character)

    if not buf or not buf[0].isdigit():
        if buf.lower().startswith("new"):
            if not buf2[:1].isdigit():
                _assedit_usage(d)
            elif g.obj_proto(obj_vnum(parse_int(buf2))) is None:
                actor.send("You need to create the assembly object before you can create the new assembly.\r\n")
            else:
                assemblyCreate(g, obj_vnum(parse_int(buf2)), AssemblyType.MAKE)
                actor.send("Assembly Created.\r\n")
                save_assemblies(g)
        elif buf.lower().startswith("delete") and buf2[:1].isdigit():
            assemblyDestroy(g, obj_vnum(parse_int(buf2)))
            actor.send("Assembly Deleted.\r\n")
            save_assemblies(g)
        else:
            _assedit_usage(d)
        return

    start_assembly_editor(d, obj_vnum(parse_int(buf)))


def do_tedit(ch: Character, argument: str) -> None:
    # (cmd, level): edit the lvls to your own needs
    fields = (
        ("credits", AdminLevel.IMPLEMENTOR),
        ("donottouch", 6),
        ("motd", AdminLevel.IMPLEMENTOR),
        ("imotd", AdminLevel.IMPLEMENTOR),
        ("help", AdminLevel.GREATER_GOD),
        ("info", AdminLevel.GREATER_GOD),
        ("background", AdminLevel.IMPLEMENTOR),
        ("handbook", AdminLevel.IMPLEMENTOR),
        ("update", AdminLevel.IMPLEMENTOR),
        ("ihelp", AdminLevel.GREATER_GOD),
    )
    if ch.desc is None:
        return

    field, _ = take_arg(argument)
    if not field:
        ch.send("Files available to be edited:\r\n")
        i = 0
        for name, level in fields:
            if ch.admlevel >= level:
                ch.send(f"{name:<11.11} ")
                i += 1
                if not i % 7:
                    ch.send("\r\n")
        if i % 7:
            ch.send("\r\n")
        if i == 0:
            ch.send("None.\r\n")
        return

    found = next(((name, level) for name, level in fields if name.startswith(field)), None)
    if found is None:
        ch.send("Invalid text editor option.\r\n")
        return
    if ch.admlevel < found[1]:
        ch.send("You are not godly enough for that!\r\n")
        return

    # set up editor stats
    clear_screen(nn(ch.desc))
    start_text_file_editor(ch, found[0])


def do_helpcheck(ch: Character, argument: str) -> None:
    g = ch.world
    buf = ""
    count = 0
    ch.send("Commands without help entries:\r\n")
    for e in sorted(g.commands.commands(), key=lambda e: e.name):  # not the socials
        if e.min_level >= 0 and search_help(g, e.name, AdminLevel.IMPLEMENTOR) is None:
            count += 1
            buf += f"{e.name:<20.20}{'' if count % 3 else '\r\n'}"
    if count % 3:
        buf += "\r\n"
    if ch.desc is not None:
        ch.send(buf)


def do_hindex(ch: Character, argument: str) -> None:
    g = ch.world
    text = skip_spaces(argument)
    if not text:
        ch.send("Usage: hindex <string>\r\n")
        if g.help_table and ch.admlevel >= AdminLevel.IMMORTAL:
            ch.send(f"\r\n@D[@Y{len(g.help_table)}@y Help files in index.@D]@n\r\n")
        return

    count = 0
    buf = f"Help index entries based on '{text}':\r\n"
    for entry in g.help_table:
        if is_abbrev(text, entry.keywords) and ch.admlevel >= entry.min_level:
            count += 1
            buf += f"{entry.keywords:<20.20}{'' if count % 3 else '\r\n'}"
    if count % 3:
        buf += "\r\n"
    if not count:
        buf += "  None.\r\n"
    if count > 0 and ch.admlevel >= AdminLevel.IMMORTAL:
        buf += f"  {count} Help files in index.\r\n"
    ch.send(buf)


# A zone's reset mode as print_zone() words it (any other mode resets normally)
_RESET_MODES = {0: "Never reset", 1: "Reset when no players are in zone."}


def print_zone(ch: Character, vnum: zone_vnum) -> None:
    """Prints all of the zone information for the selected zone"""
    g = ch.world
    zone = g.zone(vnum)
    if zone is None:
        ch.send(f"Zone #{vnum} does not exist in the database.\r\n")
        return

    bottom, top = zone.bot, zone.top
    in_zone = vnum_range(bottom, top)
    rooms = len(zone.room_vnums)
    mobiles = sum(1 for v in g.mob_prototypes.vnums() if in_zone.holds(v))
    objects = sum(1 for v in g.object_prototypes.vnums() if in_zone.holds(v))
    triggers = sum(1 for trig in g.trigger_prototypes.all() if in_zone.holds(trig.vnum))

    ch.send(
        f"@gVirtual Number = @c{zone.number}\r\n"
        f"@gName of zone   = @c{zone.name}\r\n"
        f"@gBuilders       = @c{zone.builders}\r\n"
        f"@gLifespan       = @c{zone.lifespan}\r\n"
        f"@gAge            = @c{zone.age}\r\n"
        f"@gBottom of Zone = @c{zone.bot}\r\n"
        f"@gTop of Zone    = @c{zone.top}\r\n"
        "@gReset Mode     = "
        f"@c{_RESET_MODES.get(zone.reset_mode, 'Normal reset.')}\r\n"
        f"@gMin Level      = @c{zone.min_level}\r\n"
        f"@gMax Level      = @c{zone.max_level}\r\n"
        f"@gZone Flags     = @c{zone.zone_flags.label_list() or 'None '}\r\n"
        "@gSize\r\n"
        f"@g   Rooms       = @c{rooms}\r\n"
        f"@g   Objects     = @c{objects}\r\n"
        f"@g   Mobiles     = @c{mobiles}\r\n"
        f"@g   Shops       = @c{g.shop_count(vnum_range(bottom, top))}\r\n"
        f"@g   Triggers    = @c{triggers}\r\n"
        f"@g   Guilds      = @c{g.guild_count(vnum_range(bottom, top))}@n\r\n"
    )


@dataclass
class _Listing:
    """What a list command lists: the vnums of a zone, or the range typed (asked_min to asked_max)."""

    zone: Zone | None = None
    asked_min: int = -1  # the range typed; -1 when a zone is listed
    asked_max: int = -1

    def bottom(self) -> int:
        return self.zone.bot if self.zone is not None else self.asked_min

    def top(self) -> int:
        return self.zone.top if self.zone is not None else self.asked_max

    def rooms(self, g: GameWorld) -> list[Room]:
        """The zone's rooms, or those numbered in the range typed."""
        if self.zone is not None:
            return list(self.zone.rooms())
        return [nn(g.room(v)) for v in g.rooms.vnums_in(room_vnum(self.asked_min), room_vnum(self.asked_max))]

    def holds(self, v: int | vnum) -> bool:
        n = v.value if isinstance(v, vnum) else v
        return self.bottom() <= n <= self.top()


def do_oasis_zlist(ch: Character, argument: str) -> None:
    number, _ = take_arg(argument)
    if number and is_number(number):
        print_zone(ch, zone_vnum(parse_int(number)))
    else:
        list_zones(ch)


def do_oasis_list(ch: Character, argument: str, list_: Callable[[Character, _Listing], None]) -> None:
    """Lists, with list_, what's in the zone or range of vnums argument names (the zone ch is in, if none)."""
    g = ch.world
    smin, rest = take_arg(argument)
    smax, rest = take_arg(rest)

    range_ = _Listing()
    if not smin or smin[0] == ".":
        range_.zone = ch.location.zone
    elif not smax:
        range_.zone = g.zone(zone_vnum(parse_int(smin)))
        if range_.zone is None:
            ch.send("Sorry, there's no zone with that number\r\n")
            return
    else:
        range_.asked_min = parse_int(smin)
        range_.asked_max = parse_int(smax)
        if range_.asked_min + 500 < range_.asked_max:
            ch.send("Really? Over 500?! You need to view that many at once? Come on...\r\n")
            return
        if range_.asked_min > range_.asked_max:
            ch.send(f"List from {range_.asked_min} to {range_.asked_max} - Aren't we funny today!\r\n")
            return

    list_(ch, range_)


def do_oasis_links(ch: Character, argument: str) -> None:
    g = ch.world
    arg, _ = take_arg(argument)

    if arg == "." or not arg:
        zrnum = ch.location.zone
        zvnum = nn(zrnum).number
    else:
        zvnum = zone_vnum(parse_int(arg))
        zrnum = g.zone(zvnum)

    if zrnum is None:
        ch.send("No zone was found with that number.\n\r")
        return

    ch.send(f"Zone {zvnum} is linked to the following zones:\r\n")
    for nr in [room.number for room in zrnum.rooms()]:
        for j in Direction:
            exit_ = g.at(nr).exit(j)
            if exit_ is not None:
                there = exit_.to_room
                if there and zrnum is not there.zone:
                    other = nn(there.zone)
                    to = there.shown
                    ch.send(f"{other.number:>3} {other.name:<30} at {nr:>5} ({j.label:<5}) ---> {to:>5}\r\n")


def list_rooms(ch: Character, range_: _Listing) -> None:
    g = ch.world
    ch.send(
        "@nIndex VNum    Room Name                                Exits\r\n"
        "----- ------- ---------------------------------------- -----@n\r\n"
    )
    counter = 0
    for room in range_.rooms(g):
        i = room.number
        counter += 1
        ch.send(
            f"{counter:>4}) [@g{i:<5}@n] @[1]{pad_coloured(room.name, 44)}@n {'[TRIG] ' if room.proto_script else ''}"
        )
        for j in Direction:  # the exits out of the zone
            exit_ = room.exit(j)
            if exit_ is not None and exit_.to_room and exit_.to_room.zone is not room.zone:
                ch.send(f"(@y{exit_.to_room.shown}@n)")
        ch.send("\r\n")
    if counter == 0:
        ch.send("No rooms found for zone/range specified.\r\n")


def list_mobiles(ch: Character, range_: _Listing) -> None:
    g = ch.world
    ch.send(
        "@nIndex VNum    Mobile Name                    Race      Class     Level\r\n"
        "----- ------- -------------------------      --------- --------- -----\r\n"
    )
    if g.mob_prototypes.empty():
        return
    counter = 0
    for i in g.mob_prototypes.vnums():
        if not range_.holds(i):
            continue
        mob = nn(g.mob_proto(i))
        counter += 1
        ch.send(
            f"@g{counter:>4}@n) [@g{i:<5}@n] "
            f"@[3]{pad_coloured(mob.short_descr, 30)} "
            f"@C{mob.true_race_name():<9} @c{mob.sensei_name():<9} "
            f"@y[{mob.level + mob.level_adj + mob.race_level:>4}]@n {' [TRIG]' if mob.proto_script else ''}\r\n"
        )
    if counter == 0:
        ch.send("None found.\r\n")


def list_objects(ch: Character, range_: _Listing) -> None:
    g = ch.world
    ch.send(
        "@nIndex VNum    Object Name                                  Object Type\r\n"
        "----- ------- -------------------------------------------- ----------------\r\n"
    )
    if g.object_prototypes.empty():
        return
    counter = 0
    for i in g.object_prototypes.vnums():
        if not range_.holds(i):
            continue
        obj = nn(g.obj_proto(i))
        counter += 1
        ch.send(
            f"@g{counter:>4}@n) [@g{i:<5}@n] "
            f"@[2]{pad_coloured(obj.short_description, 44)} "
            f"@y[{obj.type_flag.label}]@n{' [TRIG]' if obj.proto_script else ''}\r\n"
        )
    if counter == 0:
        ch.send("None found.\r\n")


def list_shops(ch: Character, range_: _Listing) -> None:
    g = ch.world
    ch.send("Index VNum    Shop Room(s)\r\n----- ------- ---------------------------------------------\r\n")
    counter = 0
    for shop in g.shops.all():
        if not range_.holds(shop.vnum):
            continue
        counter += 1
        ch.send(f"@g{counter:>4}@n) [@g{shop.vnum:<5}@n]")
        rooms = shop.rooms
        for j, r in enumerate(rooms):  # eight to a line
            ch.send(f"{'\r\n              ' if j > 0 and j % 8 == 0 else ' '}@c[@y{raw_or_none(r.vnum)}@c]@n")
        if not rooms:
            ch.send("@cNone.@n")
        ch.send("\r\n")
    if counter == 0:
        ch.send("None found.\r\n")


def list_zones(ch: Character) -> None:
    """Every zone in the world (sort of like 'show zones')."""
    g = ch.world
    ch.send(
        "VNum  Zone Name                      Builder(s)\r\n"
        "----- ------------------------------ --------------------------------------\r\n"
    )
    for zone in g.zones.all():
        ch.send(f"[@g{zone.number:>3}@n] @c{pad_coloured(zone.name, 30)} @y{zone.builders:<1}@n\r\n")


def list_triggers(ch: Character, range_: _Listing) -> None:
    """List code by Ronald Evers - dlanor@xs4all.nl"""
    g = ch.world
    ch.send(
        "Index VNum    Trigger Name                        Type\r\n"
        "----- ------- -------------------------------------------------------\r\n"
    )
    counter = 0
    for index in g.trigger_prototypes.all():
        if not range_.holds(index.vnum):
            continue
        trig = index
        counter += 1
        ch.send(f"{counter:>4}) [@g{index.vnum:>5}@n] @[1]{trig.name:<45.45} ")
        if trig.attach_type == ScriptType.OBJECT:
            ch.send(f"obj @y{type_names(trig.attach_type, trig.trigger_type)}@n\r\n")
        elif trig.attach_type == ScriptType.ROOM:
            ch.send(f"wld @y{type_names(trig.attach_type, trig.trigger_type)}@n\r\n")
        else:
            ch.send(f"mob @y{type_names(trig.attach_type, trig.trigger_type)}@n\r\n")
    if counter == 0 and range_.zone is not None:
        ch.send(f"No triggers found in zone {range_.zone.number}.\r\n")
    elif counter == 0:
        ch.send(f"No triggers found from {range_.asked_min} to {range_.asked_max}.\r\n")


def list_guilds_in(ch: Character, range_: _Listing) -> None:
    list_guilds(ch, range_.zone, vnum_range(range_.asked_min, range_.asked_max))


def _redit_find_new_vnum(zone: Zone) -> room_vnum | None:
    """For buildwalk. Finds the next free vnum in the zone"""
    g = zone.world
    vnum = room_vnum(zone.bot)
    if g.room(vnum) is None:
        return None
    while g.room(vnum) is not None:
        vnum = room_vnum(vnum.value + 1)
    return None if vnum.value > zone.top else vnum


def buildwalk(ch: Character, dir_: Direction) -> bool:
    """A new room made that way, for an immortal walking with buildwalk on; whether one was."""
    g = ch.world

    if (
        not ch.is_npc()
        and has_flag(ch, PrefFlag.BUILDWALK)
        and ch.admlevel >= AdminLevel.IMMORTAL
        and ch.location.room is not None  # (not from a tile)
    ):
        here_zone = nn(ch.location.zone)
        if not ch.can_edit_zone(here_zone):
            send_cannot_edit(ch, here_zone.number)
        elif (vnum := _redit_find_new_vnum(here_zone)) is None:
            ch.send("No free vnums are available in this zone!\r\n")
        else:
            room = Room(g)
            room.name = "New BuildWalk Room"
            room.description = f"This unfinished room was created by {ch.display_name()}.\r\n"
            redit_save_internally(room, vnum, here_zone, [])  # a free one was found
            # Link rooms
            nn(ch.location.room).make_exit(dir_, room.location)
            nn(g.room(vnum)).make_exit(dir_.reverse(), ch.location)
            # Report room creation to user
            ch.send(f"@yRoom #{vnum} created by BuildWalk.@n\r\n")
            update_space(g)
            return True
    return False


def do_dig(ch: Character, argument: str) -> None:
    g = ch.world

    # Grab the room's name (if available).
    sdir, rest = take_arg(argument)
    sroom, rest = take_arg(rest)
    new_room_name = skip_spaces(rest)

    # Can't dig if we don't know where to go.
    if not sdir or not sroom:
        ch.send(
            "Format: tunnel <direction> <room> - to create an exit\r\n"
            "        tunnel <direction> -1     - to delete an exit\r\n"
        )
        return

    rvnum = read_place(sroom)  # (one that isn't there yet is made)
    dir_ = Direction.find(sdir)
    here = ch.location
    zone = here.zone
    if here.room is None:
        ch.send("You can only tunnel from a room; an Area's tiles are changed with areaedit.\r\n")
        return

    if dir_ is None:
        ch.send(f"Cannot create an exit to the '{sdir}'.\r\n")
        return
    # Make sure that the builder has access to the zone he's in.
    if zone is None or not ch.can_edit_zone(zone):
        send_cannot_edit(ch, zone.number if zone is not None else None)
        return
    if rvnum is None and sroom != "-1":  # which removes the exit
        ch.send("That isn't a room's number.\r\n")
        return
    # Lets not allow digging to limbo. After all, it'd just get us more errors on 'show errors'
    if rvnum == room_vnum(0):
        ch.send("The target exists, but you can't dig to limbo!\r\n")
        return
    # target room == -1 removes the exit
    if rvnum is None:
        if here.exit(dir_) is not None:
            nn(here.room).set_exit(dir_, None)
            g.mark_unsaved(nn(here.zone).number, SaveKind.WLD)
            ch.send(f"You remove the exit to the {dir_.label}.\r\n")
            return
        ch.send(f"There is no exit to the {dir_.label}.\r\nNo exit removed.\r\n")
        return
    # Can't dig in a direction, if it's already a door.
    if here.exit(dir_) is not None:
        ch.send(f"There already is an exit to the {dir_.label}.\r\n")
        return

    # Make sure that the builder has access to the zone he's linking to.
    zone = g.zone_for_room(rvnum)
    if zone is None:
        ch.send("You cannot link to a non-existing zone!\r\n")
        return
    if not ch.can_edit_zone(zone):
        send_cannot_edit(ch, zone.number)
        return
    # Now we know the builder is allowed to make the link. If the room doesn't exist, create it.
    there = g.at(rvnum)
    if there.room is None:
        room = Room(g)
        room.name = new_room_name or "An unfinished room"
        room.description = "You are in an unfinished room.\r\n"
        redit_save_internally(room, nn(rvnum), zone, [])  # a number was given
        ch.send(f"New room ({rvnum}) created.\r\n")
        update_space(g)

    # Now dig.
    nn(here.room).make_exit(dir_, there)
    g.mark_unsaved(nn(here.zone).number, SaveKind.WLD)
    save_zone(g, there.zone)
    ch.send(f"You make an exit {dir_.label} to room {rvnum} ({there.name}).\r\n")

    # check if we can dig from there to here.
    if there.exit(dir_.reverse()) is not None:
        ch.send(
            f"You cannot dig from {rvnum} to here. The target room already has an exit to the "
            f"{dir_.reverse().label}.\r\n"
        )
    else:
        nn(there.room).make_exit(dir_.reverse(), here)
        g.mark_unsaved(nn(there.zone).number, SaveKind.WLD)
        save_zone(g, there.zone)


def _not_found(which: str, word: str) -> str:
    """rclone's word for a room that isn't there (not echoed if it isn't a number: it may hold colour codes)"""
    number = read_place(word) or (int(word) if word.lstrip("-").isdigit() else None)  # (-1, or too big)
    return f"Could not find {which} room: {number}\r\n" if number is not None else "That isn't a room's number.\r\n"


def do_rcopy(ch: Character, argument: str) -> None:
    g = ch.world

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg:
        ch.send(
            "Syntax: rclone <base rnum> <target rnum>\r\n"
            "Or be in the room you wish to be the target and provide base vnum.\r\n"
        )
        return

    source = g.find_location(arg)
    to = g.find_location(arg2) if arg2 else ch.location
    if g.at(0) in (source, to):
        ch.send("The void is fine as it is, try again.\r\n")
        return
    if source is not None and source == to:
        ch.send("Don't copy a room to its self!\r\n")
        return
    base = source.room if source is not None else None
    if base is None:
        ch.send(_not_found("base", arg))
        return
    target = to.room if to is not None else None
    if target is None:
        ch.send(_not_found("target", arg2) if arg2 else "Could not find target room: -1\r\n")
        return

    zone = target.zone
    if zone is None or not ch.can_edit_zone(zone):
        ch.send("\r\n")
        send_cannot_edit(ch, zone.number if zone is not None else None)
        return

    # Free descriptions.
    target.sector_type = base.sector_type
    # Copy over description name and extra descriptions
    target.description = text_or_undefined(base.description)
    target.name = text_or_undefined(base.name)
    # Copy over any existings extra descriptions
    target.ex_description = [copy.copy(e) for e in base.ex_description]
    # Finally copy over room flags
    target.room_flags = base.room_flags
    g.send_to_imm(f"Log: {ch.display_name()} has copied room [{base.number}] to room [{target.number}].")
    g.mark_unsaved(zone.number, SaveKind.WLD)
    save_zone(g, zone)
    ch.send(f"Room [{base.number}] copied to room [{target.number}].\r\n")


class OasisCommand(Command):
    """An OLC command. Each does its own work in edit(); this only keeps a mob, or someone not playing, from starting
    one."""

    priority = 10

    def execute(self) -> None:
        # No screwing around as a mobile.
        if self.ch.is_npc() or self.ch.desc is None:
            return
        # Prevent forcing people in OLC to edit other stuff: 'force' hands the line to the command interpreter whatever
        # the victim's state, and someone in OLC has their input go to nanny() instead. -- Welcor 09/03 (thanks to Mark
        # Garringer for the bug report)
        if self.ch.desc.state != ConnectionState.PLAYING:
            return
        self.edit()

    def edit(self) -> None:
        raise NotImplementedError


class CmdAreaedit(OasisCommand):
    names = ("areaedit",)
    min_admin = AdminLevel.BUILDER
    priority = -10  # (after every other command: "are" is still arena)

    def edit(self) -> None:
        do_areaedit(self.ch, self.args)


class CmdArealist(OasisCommand):
    names = ("arealist",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.BUILDER
    priority = -10

    def edit(self) -> None:
        do_arealist(self.ch, self.args)


class CmdAedit(OasisCommand):
    names = (Name("aedit", "aed"),)
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_aedit(self.ch, self.args)


class CmdCedit(OasisCommand):
    names = ("cedit",)
    min_admin = AdminLevel.IMPLEMENTOR

    def edit(self) -> None:
        do_oasis_cedit(self.ch, self.args)


class CmdGedit(OasisCommand):
    names = ("gedit",)
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_gedit(self.ch, self.args)


class CmdGlist(OasisCommand):
    names = ("glist",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_list(self.ch, self.args, list_guilds_in)


class CmdHedit(OasisCommand):
    names = ("hedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_hedit(self.ch, self.args)


class CmdHsedit(OasisCommand):
    names = ("hsedit",)
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_hsedit(self.ch, self.args)


class CmdLinks(OasisCommand):
    names = (Name("links", "lin"),)
    min_admin = AdminLevel.BUILDER

    def edit(self) -> None:
        do_oasis_links(self.ch, self.args)


class CmdMedit(OasisCommand):
    names = ("medit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_medit(self.ch, self.args)


class CmdMlist(OasisCommand):
    names = ("mlist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.ch, self.args, list_mobiles)


class CmdOlist(OasisCommand):
    names = ("olist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.ch, self.args, list_objects)


class CmdOedit(OasisCommand):
    names = ("oedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_oedit(self.ch, self.args)


class CmdProgram(OasisCommand):
    names = (Name("program", "progra"),)

    def edit(self) -> None:
        do_oasis_redit(self.ch, self.args)


class CmdRedit(OasisCommand):
    names = ("redit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_redit(self.ch, self.args)


class CmdRlist(OasisCommand):
    names = ("rlist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.ch, self.args, list_rooms)


class CmdSedit(OasisCommand):
    names = ("sedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_sedit(self.ch, self.args)


class CmdSlist(OasisCommand):
    names = ("slist",)
    min_position = Position.SLEEPING
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.ch, self.args, list_shops)


class CmdTrigedit(OasisCommand):
    names = ("trigedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_trigedit(self.ch, self.args)


class CmdZedit(OasisCommand):
    names = ("zedit",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_zedit(self.ch, self.args)


class CmdZlist(OasisCommand):
    names = ("zlist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_zlist(self.ch, self.args)


class CmdTlist(OasisCommand):
    names = ("tlist",)
    min_admin = AdminLevel.IMMORTAL

    def edit(self) -> None:
        do_oasis_list(self.ch, self.args, list_triggers)


class CmdIedit(Command):
    names = (Name("iedit", "ie"),)
    min_admin = AdminLevel.IMPLEMENTOR

    def execute(self) -> None:
        do_iedit(self.ch, self.args)


class CmdAssedit(Command):
    names = (Name("assedit", "assed"),)
    min_position = Position.STANDING
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        do_assedit(self.ch, self.args)


class CmdTedit(Command):
    names = ("tedit",)
    min_admin = AdminLevel.GREATER_GOD

    def execute(self) -> None:
        do_tedit(self.ch, self.args)


class CmdAstat(Command):
    names = (Name("astat", "ast"),)
    min_admin = AdminLevel.GOD

    def execute(self) -> None:
        do_astat(self.ch, self.args)


class CmdHindex(Command):
    names = (Name("hindex", "hind"),)
    priority = 20

    def execute(self) -> None:
        do_hindex(self.ch, self.args)


class CmdHelpcheck(Command):
    names = (Name("helpcheck", "helpch"),)

    def execute(self) -> None:
        do_helpcheck(self.ch, self.args)


class CmdOlc(Command):
    names = ("olc",)
    priority = 10
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        self.ch.world.show_unsaved(self.ch)


class CmdTunnel(Command):
    names = (Name("tunnel", "tunne"),)
    min_admin = AdminLevel.IMMORTAL

    def execute(self) -> None:
        do_dig(self.ch, self.args)


class CmdRcopy(Command):
    names = ("rcopy", Name("rclone", "rclon"))
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        do_rcopy(self.ch, self.args)
