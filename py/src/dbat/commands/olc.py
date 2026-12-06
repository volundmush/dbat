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
    act_to,
)
from dbat.dg.wizard import type_names
from dbat.entities import Character, Room, Zone, room_utils
from dbat.entities.assemblies import assemblyCreate, assemblyDestroy
from dbat.entities.flags import has_flag
from dbat.entities.objects import obj_get_vnum
from dbat.entities.room_utils import (
    room_get_dir_option,
    room_get_name,
    room_get_zone,
    room_sect,
    room_set_description,
    room_set_dir_option,
)
from dbat.net.messages import act, act_target
from dbat.olc.cedit import save_config, start_config_editor
from dbat.olc.editor import Editor, text_or_undefined
from dbat.storage.etc import save_assemblies, save_house_control
from dbat.storage.text import save_help, save_socials
from dbat.storage.world import index_boot, save_guilds, save_mobiles, save_objects, save_rooms, save_shops, save_zone
from dbat.structs import (
    GameWorld,
    descriptor_data,
    guild_vnum,
    id_list,
    mob_vnum,
    obj_vnum,
    room_direction_data,
    room_vnum,
    shop_vnum,
    trig_vnum,
    zone_vnum,
)
from dbat.systems.guild import list_guilds
from dbat.systems.maputils import update_space
from dbat.systems.search import get_obj_in_equip_vis, get_obj_in_list_vis, get_obj_vis, search_target
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import printf_width, str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import (
    compare_nocase_n,
    count_color_chars,
    is_abbrev,
    is_number,
    parse_int,
    str_eq_nocase,
    until_nul,
)
from dbat.vnum import raw_or_none, vnum, vnum_or_none, vnum_range
lazy from dbat.dg.olc import TriggerEditor, start_trigger_editor
lazy from dbat.olc.aedit import start_social_editor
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
    ch.send("You do not have permission to edit zone {:d}.", raw_or_none(zone))
    own = ch.olc_zone
    if own is not None:
        ch.send("  Try zone {:d}.", own)
    ch.send("\r\n")
    mudlog(
        g,
        LogLevel.BRIEF,
        AdminLevel.IMPLEMENTOR,
        True,
        "OLC: {} tried to edit zone {:d} allowed zone {:d}",
        ch.display_name(),
        raw_or_none(zone),
        raw_or_none(ch.olc_zone),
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
                number = zone.bot  # quirk: a room vnum, which the save then reads as a zone number
    if number == -1:  # quirk: a number that wraps to -1, as 4294967295 does, names none
        number = None
    if number is None:
        ch.send("Save which zone?\r\n")
    return number


def zone_to_edit(ch: Character, number: int, by_zone_number: bool) -> Zone | None:
    g = ch.world
    zone = g.zone(zone_vnum(number)) if by_zone_number else g.zone_holding(number)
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
    ch.send("Saving all {} in zone {:d}.\r\n", things, zone.number)
    mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True, "OLC: {} saves {} for zone {:d}.",
           ch.display_name(), info, zone.number)  # fmt: skip
    save(g, zone)


def _number_or_save(ch: Character, buf1: str, buf2: str) -> tuple[bool, int | None, bool]:
    """A number typed, or "save" and a zone: (going on, the number from "save" if any, whether it was "save")."""
    if not buf1[0].isdigit():
        if not str_eq_nocase("save", buf1):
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

    if not builder and not has_flag(g.room(ch.in_room), RoomFlag.CANREMODEL):
        ch.send("You can not remodel this room.\r\n")
        return

    # A mortal remodels with a droid, which is used up
    droid = next((o for o in ch.inventory if obj_get_vnum(o) == REMODEL_DROID), None)
    if not builder:
        if droid is None:
            ch.send("You do not have a R.A.D. Remodeling Assistance Droid.\r\n")
            return
        act("@GYou open up the computer panel on the droid and begin to program its remodeling routine.@n", True, ch,
            None, None, act_target(act_to.actor))  # fmt: skip
        act("@g$n@G opens up a computer panel on some kind of small spherical droid and begins to program it.@n",
            True, ch, None, None, act_target(act_to.room))  # fmt: skip
        droid.extract()

    chosen: int | None = None  # the number given, or from "save"
    save = False
    if not buf1 or not builder:
        here = ch.in_room
        chosen = here.value if here is not None else None
    elif not buf1[0].isdigit():
        if not str_eq_nocase("save", buf1):
            ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
            return
        save = True
        chosen = zone_to_save(ch, buf2, zone_vnum(0))
        if chosen is None:
            return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in g.each_connection():
        session = dd.olc
        # quirk: after "save", the zone's number read as a room's
        if (
            dd.connected == ConnectionState.REDIT
            and isinstance(session, RoomEditor)
            and session.vnum == room_vnum(number)
        ):
            ch.send("That room is currently being edited by {}.\r\n", nn(dd.character).name_seen_by(ch))
            return

    d = nn(ch.desc)
    editor = RoomEditor(d)
    editor.attach("do_oasis_redit")

    editor.zone = g.zone(zone_vnum(number)) if save else g.zone_holding(number)
    if editor.zone is None:
        ch.send("Sorry, there is no zone for that number!\r\n")
        d.olc = None
        return
    if builder and not ch.can_edit_zone(editor.zone):
        send_cannot_edit(ch, editor.zone.number)
        d.olc = None
        return

    if save:
        save_zone_files(ch, editor.zone, "rooms", "room info", save_rooms)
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
        if (
            dd.connected == ConnectionState.OEDIT
            and isinstance(session, ObjectEditor)
            and session.vnum == obj_vnum(number)
        ):
            ch.send("That object is currently being edited by {}.\r\n", nn(dd.character).name_seen_by(ch))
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
    g = ch.world
    arg, _ = take_arg(argument)

    if not arg or not argument:  # quirk: and looks for it all the same
        ch.send("You must supply an object name.\r\n")

    k = get_obj_in_equip_vis(ch, search_target(arg), ch.equipment)
    if k is None:
        k = get_obj_in_list_vis(ch, search_target(arg), ch.carrying)
    if k is None:
        k = get_obj_in_list_vis(ch, search_target(arg), g.room_contents_slot(ch.in_room) or id_list())
    if k is None:
        k = get_obj_vis(ch, search_target(arg))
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
        if (
            dd.connected == ConnectionState.MEDIT
            and isinstance(session, MobEditor)
            and session.vnum == mob_vnum(number)
        ):
            ch.send("That mobile is currently being edited by {}.\r\n", nn(dd.character).display_name())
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
        here = ch.in_room
        chosen = here.value if here is not None else None
    elif not buf1[0].isdigit():
        if str_eq_nocase("save", buf1):
            save = True
            chosen = zone_to_save(ch, buf2)
            if chosen is None:
                return
        elif ch.admlevel >= AdminLevel.IMPLEMENTOR:
            if not str_eq_nocase("new", buf1) or not skip_spaces(rest):
                ch.send("Format: zedit new <zone number> <bottom-room> <upper-room>\r\n")
            else:
                bottom, rest = take_arg(rest)
                top, rest = take_arg(rest)
                zone_number = parse_int(buf2)
                # any negative, refused as -1
                new_zone(
                    ch,
                    zone_vnum(-1 if zone_number < 0 else zone_number),
                    room_vnum(parse_int(bottom)),
                    room_vnum(parse_int(top)),
                )
            return
        else:
            ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
            return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in g.each_connection():
        session = dd.olc
        # quirk: after "save", the zone's number read as a room's
        if (
            dd.connected == ConnectionState.ZEDIT
            and isinstance(session, ZoneEditor)
            and session.room == room_vnum(number)
        ):
            ch.send("That zone is currently being edited by {}.\r\n", nn(dd.character).name_seen_by(ch))
            return

    d = nn(ch.desc)
    editor = ZoneEditor(nn(ch.desc))
    editor.attach("do_oasis_zedit")
    zone = editor.zone = zone_to_edit(ch, number, save)
    if zone is None:
        d.olc = None
        return
    if save:
        ch.send("Saving all zone information for zone {:d}.\r\n", zone.number)
        mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True,
               "OLC: {} saves zone information for zone {:d}.", ch.display_name(), zone.number)  # fmt: skip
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
            dd.connected == ConnectionState.SEDIT
            and isinstance(session, ShopEditor)
            and session.number == shop_vnum(number)
        ):
            ch.send("That shop is currently being edited by {}.\r\n", nn(dd.character).name_seen_by(ch))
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
            dd.connected == ConnectionState.GEDIT
            and isinstance(session, GuildEditor)
            and session.number == guild_vnum(number)
        ):
            ch.send("That guild is currently being edited by {}.\r\n", nn(dd.character).name_seen_by(ch))
            return

    d = nn(ch.desc)
    editor = GuildEditor(d)
    editor.attach("do_oasis_gedit")
    # quirk: even "gedit save <zone>" finds the zone holding vnum <zone>, not zone <zone>
    zone = editor.zone = zone_to_edit(ch, number, False)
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
    if ch.is_npc() or d is None or d.connected != ConnectionState.PLAYING:
        return
    if g.HEDITS:
        ch.send("Sorry, only one person can edit help files at a time.\r\n")
        return
    # quirk: no one is both, so no one is refused
    if (
        ch.admlevel < AdminLevel.VICE_ADMIN
        and str_eq_nocase("Tepsih", ch.display_name())
        and str_eq_nocase("Rogoshen", ch.display_name())
    ):
        ch.send("Sorry you are incapable of editing help files at this time.\r\n")
        return

    arg, _ = take_arg(argument)
    if not arg:
        ch.send("Please specify a help entry to edit.\r\n")
        return
    if str_eq_nocase("save", arg):
        mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True, "OLC: {} saves help files.",
               ch.display_name())  # fmt: skip
        if save_help(g):  # otherwise still listed as unsaved
            g.mark_saved(HEDIT_PERMISSION, SaveKind.HLP)
            # Reboot the help files.
            g.help_table.clear()
            index_boot(g, BootMode.HLP)
        ch.send("Saving help files.\r\n")
        return

    start_help_editor(d, arg)


def do_oasis_hsedit(ch: Character, argument: str) -> None:
    g = ch.world
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)
    chosen: int | None = None  # a house's room, or after "save" a zone's number
    save = False

    # If there aren't any arguments...grab the number of the current room...
    if not buf1:
        here = ch.in_room
        chosen = here.value if here is not None else None
    elif not buf1[0].isdigit():
        if not str_eq_nocase("save", buf1):
            ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
            return
        save = True
        chosen = zone_to_save(ch, buf2)
        if chosen is None:
            return
    number = chosen if chosen is not None else parse_int(buf1)

    # Check that whatever it is isn't already being edited.
    for dd in g.each_connection():
        session = dd.olc
        # quirk: after "save", the zone's number read as a room's
        if (
            dd.connected == ConnectionState.HSEDIT
            and isinstance(session, HouseEditor)
            and session.number == room_vnum(number)
        ):
            ch.send("That house is currently being edited by {}.\r\n", nn(dd.character).name_seen_by(ch))
            return

    d = nn(ch.desc)
    editor = HouseEditor(d)
    editor.attach("do_oasis_hsedit")

    zone = editor.zone = g.zone(zone_vnum(number)) if save else g.zone_holding(number)
    if zone is None:
        ch.send("Sorry, there is no zone for that number!\r\n")
        d.olc = None
        return
    # Everyone but IMPLs can only edit zones they have been assigned.
    if not ch.can_edit_zone(zone):
        ch.send(
            " You do not have permission to edit zone {:d}. Try zone {:d}.\r\n",
            zone.number,
            raw_or_none(ch.olc_zone),
        )
        mudlog(
            g,
            LogLevel.BRIEF,
            AdminLevel.BUILDER,
            True,
            "OLC: {} tried to edit zone {:d} allowed zone {:d}",
            ch.display_name(),
            zone.number,
            raw_or_none(ch.olc_zone),
        )
        d.olc = None
        return
    if save:
        ch.send("Saving all houses in zone {:d}.\r\n", zone.number)
        mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True,
               "OLC: {} saves house info for zone {:d}.", ch.display_name(), zone.number)  # fmt: skip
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
        if dd.connected == ConnectionState.AEDIT:
            ch.send("Sorry, only one can edit socials at a time.\r\n")
            return

    arg, _ = take_arg(argument)
    if not arg:
        ch.send("Please specify a social to edit.\r\n")
        return

    d = nn(ch.desc)
    if str_eq_nocase("save", arg):
        mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True, "OLC: {} saves socials.",
               ch.display_name())  # fmt: skip
        ch.send("Writing social file..\r\n")
        if save_socials(g):  # otherwise still listed as unsaved
            g.mark_saved(AEDIT_PERMISSION, SaveKind.ACT)
        ch.send("Done.\r\n")
        return

    start_social_editor(d, arg)


# A social's messages, in the order the menu and astat list them: (key, label, the social_messg field)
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

    i = 0
    while i <= g.top_of_socialt and not is_abbrev(arg, g.soc_mess_list[i].command):
        i += 1
    if i > g.top_of_socialt:
        ch.send("No such social.\r\n")
        return

    social = g.soc_mess_list[i]
    messages = ""
    for key, label, field in _MESSAGES:
        text: str | None = getattr(social, field)
        messages += str_format("{}) {}: @c{}@n\r\n", key, label, text if text is not None else "")
    ch.send(
        "n) Command         : @y{:<15.15}@n 1) Sort as Command : @y{:<15.15}@n\r\n"
        "2) Min Position[CH]: @c{:<8.8}@n        3) Min Position[VT]: @c{:<8.8}@n\r\n"
        "4) Min Level   [CH]: @c{:<3d}@n             5) Show if Invis   : @c{}@n\r\n"
        "{}",
        social.command,
        social.sort_as,
        social.min_char_position.label,
        social.min_victim_position.label,
        social.min_level_char,
        "HIDDEN" if social.hide else "NOT HIDDEN",
        messages,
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
        if dd.connected == ConnectionState.TRIGEDIT and isinstance(session, TriggerEditor) and session.vnum == number:
            ch.send("That trigger is currently being edited by {}.\r\n", nn(dd.character).display_name())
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
    if not str_eq_nocase("save", buf1):
        ch.send("Yikes!  Stop that, someone will get hurt!\r\n")
        return

    ch.send("Saving the game configuration.\r\n")
    mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True, "OLC: {} saves the game configuration.",
           ch.display_name())  # fmt: skip
    save_config(g, None)


def _assedit_usage(d: descriptor_data) -> None:
    nn(d.character).send("Usage: assedit <vnum>\r\n")
    nn(d.character).send("     : assedit new <vnum>\r\n")
    nn(d.character).send("     : assedit delete <vnum>\r\n")


def do_assedit(ch: Character, argument: str) -> None:
    g = ch.world
    if ch.is_npc():
        return
    for dd in g.each_connection():
        if dd.connected == ConnectionState.ASSEDIT:
            ch.send("Assemblies are already being editted by someone.\r\n")
            return

    buf, rest = take_arg(argument)
    buf2, rest = take_arg(rest)
    d = nn(ch.desc)
    actor = nn(d.character)

    if not buf or not buf[0].isdigit():
        if compare_nocase_n("new", buf, 3) == 0 and buf:
            if not buf2[:1].isdigit():
                _assedit_usage(d)
            elif g.obj_proto(obj_vnum(parse_int(buf2))) is None:
                actor.send("You need to create the assembly object before you can create the new assembly.\r\n")
            else:
                assemblyCreate(g, obj_vnum(parse_int(buf2)), AssemblyType.MAKE)
                actor.send("Assembly Created.\r\n")
                save_assemblies(g)
        elif compare_nocase_n("delete", buf, 6) == 0 and buf and buf2[:1].isdigit():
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
                ch.send("{:<11.11} ", name)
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
            buf += str_format("{:<20.20}{}", e.name, "" if count % 3 else "\r\n")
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
            ch.send("\r\n@D[@Y{:d}@y Help files in index.@D]@n\r\n", len(g.help_table))
        return

    count = 0
    buf = str_format("Help index entries based on '{}':\r\n", text)
    for entry in g.help_table:
        if is_abbrev(text, until_nul(entry.keywords)) and ch.admlevel >= entry.min_level:
            count += 1
            buf += str_format("{:<20.20}{}", entry.keywords, "" if count % 3 else "\r\n")
    if count % 3:
        buf += "\r\n"
    if not count:
        buf += "  None.\r\n"
    if count > 0 and ch.admlevel >= AdminLevel.IMMORTAL:
        buf += str_format("  {:d} Help files in index.\r\n", count)
    ch.send(buf)


def print_zone(ch: Character, vnum: zone_vnum) -> None:
    """Prints all of the zone information for the selected zone"""
    g = ch.world
    zone = g.zone(vnum)
    if zone is None:
        ch.send("Zone #{:d} does not exist in the database.\r\n", raw_or_none(vnum))
        return

    bottom, top = zone.bot, zone.top
    in_zone = vnum_range(bottom, top)
    rooms = sum(1 for _, room in g.rooms.visit() if room.zone is zone)
    mobiles = sum(1 for v in g.mob_prototypes.vnums() if in_zone.holds(v))
    objects = sum(1 for v in g.object_prototypes.vnums() if in_zone.holds(v))
    triggers = sum(1 for trig in g.trigger_prototypes.all() if in_zone.holds(trig.vnum))

    ch.send(
        "@gVirtual Number = @c{:d}\r\n"
        "@gName of zone   = @c{}\r\n"
        "@gBuilders       = @c{}\r\n"
        "@gLifespan       = @c{:d}\r\n"
        "@gAge            = @c{:d}\r\n"
        "@gBottom of Zone = @c{:d}\r\n"
        "@gTop of Zone    = @c{:d}\r\n"
        "@gReset Mode     = @c{}\r\n"
        "@gMin Level      = @c{:d}\r\n"
        "@gMax Level      = @c{:d}\r\n"
        "@gZone Flags     = @c{}\r\n"
        "@gSize\r\n"
        "@g   Rooms       = @c{:d}\r\n"
        "@g   Objects     = @c{:d}\r\n"
        "@g   Mobiles     = @c{:d}\r\n"
        "@g   Shops       = @c{:d}\r\n"
        "@g   Triggers    = @c{:d}\r\n"
        "@g   Guilds      = @c{:d}@n\r\n",
        raw_or_none(zone.number),
        zone.name,
        zone.builders,
        zone.lifespan,
        zone.age,
        zone.bot,
        zone.top,
        ("Reset when no players are in zone." if zone.reset_mode == 1 else "Normal reset.")
        if zone.reset_mode
        else "Never reset",
        zone.min_level,
        zone.max_level,
        zone.zone_flags.label_list() or "None ",
        rooms,
        objects,
        mobiles,
        g.shop_count(vnum_range(bottom, top)),
        triggers,
        g.guild_count(vnum_range(bottom, top)),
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
        range_.zone = room_utils.room_get_zone(g, ch.in_room)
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
            ch.send("List from {:d} to {:d} - Aren't we funny today!\r\n", range_.asked_min, range_.asked_max)
            return

    list_(ch, range_)


def do_oasis_links(ch: Character, argument: str) -> None:
    g = ch.world
    arg, _ = take_arg(argument)

    if arg == "." or not arg:
        zrnum = room_utils.room_get_zone(g, ch.in_room)
        zvnum = nn(zrnum).number
    else:
        zvnum = zone_vnum(parse_int(arg))
        zrnum = g.zone(zvnum)

    if zrnum is None or zvnum == zone_vnum(-1):  # quirk: a zone numbered -1 is found, then refused
        ch.send("No zone was found with that number.\n\r")
        return

    last = room_vnum(zrnum.top)
    first = room_vnum(zrnum.bot)

    ch.send("Zone {:d} is linked to the following zones:\r\n", zvnum)
    for nr in g.rooms.vnums_in(first, last):
        for j in Direction:
            exit_ = room_get_dir_option(g, nr, j)
            if exit_ is not None:
                to_room = exit_.to_room
                if to_room is not None and zrnum is not room_utils.room_get_zone(g, to_room):
                    other = nn(room_utils.room_get_zone(g, to_room))
                    ch.send(
                        "{:>3d} {:<30} at {:>5d} ({:<5}) ---> {:>5d}\r\n",
                        other.number,
                        other.name,
                        nr,
                        j.label,
                        raw_or_none(to_room),
                    )


def list_rooms(ch: Character, range_: _Listing) -> None:
    g = ch.world
    ch.send(
        "@nIndex VNum    Room Name                                Exits\r\n"
        "----- ------- ---------------------------------------- -----@n\r\n"
    )
    counter = 0
    for i in g.rooms.vnums_in(room_vnum(range_.bottom()), room_vnum(range_.top())):
        counter += 1
        room = nn(g.room(i))
        ch.send(
            "{:>4d}) [@g{:<5d}@n] @[1]{}@n {}",
            counter,
            i,
            printf_width(room.name, count_color_chars(room.name) + 44, True),
            "[TRIG] " if room.proto_script else "",
        )
        for j in Direction:  # the exits out of the zone
            exit_ = room_get_dir_option(g, i, j)
            if (
                exit_ is not None
                and exit_.to_room is not None
                and room_utils.room_get_zone(g, exit_.to_room) is not room_utils.room_get_zone(g, i)
            ):
                ch.send("(@y{:d}@n)", raw_or_none(exit_.to_room))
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
            "@g{:>4d}@n) [@g{:<5d}@n] @[3]{} @C{:<9} @c{:<9} @y[{:>4d}]@n {}\r\n",
            counter,
            i,
            printf_width(mob.short_descr, count_color_chars(mob.short_descr) + 30, True),
            mob.true_race_name(),
            mob.sensei_name(),
            mob.level + mob.level_adj + mob.race_level,
            " [TRIG]" if mob.proto_script else "",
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
            "@g{:>4d}@n) [@g{:<5d}@n] @[2]{} @y[{}]@n{}\r\n",
            counter,
            i,
            printf_width(obj.short_description, count_color_chars(obj.short_description) + 44, True),
            obj.type_flag.label,
            " [TRIG]" if obj.proto_script else "",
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
        ch.send("@g{:>4d}@n) [@g{:<5d}@n]", counter, shop.vnum)
        rooms = shop.in_room
        for j, r in enumerate(rooms):  # eight to a line
            ch.send("{}@c[@y{:d}@c]@n", "\r\n              " if j > 0 and j % 8 == 0 else " ", r)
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
        ch.send(
            "[@g{:>3d}@n] @c{} @y{:<1}@n\r\n",
            zone.number,
            printf_width(until_nul(zone.name), count_color_chars(until_nul(zone.name)) + 30, True),
            zone.builders,
        )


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
        ch.send("{:>4d}) [@g{:>5d}@n] @[1]{:<45.45} ", counter, index.vnum, trig.name)
        if trig.attach_type == ScriptType.OBJECT:
            ch.send("obj @y{}@n\r\n", type_names(trig.attach_type, trig.trigger_type))
        elif trig.attach_type == ScriptType.ROOM:
            ch.send("wld @y{}@n\r\n", type_names(trig.attach_type, trig.trigger_type))
        else:
            ch.send("mob @y{}@n\r\n", type_names(trig.attach_type, trig.trigger_type))
    # quirk: listing a zone, the range is -1 to -1
    if counter == 0:
        ch.send("No triggers found from {:d} to {:d}.\r\n", range_.asked_min, range_.asked_max)


def list_guilds_in(ch: Character, range_: _Listing) -> None:
    list_guilds(ch, range_.zone, vnum_range(range_.asked_min, range_.asked_max))


class RoomMaker(Editor):
    """dig and buildwalk make a room as redit would, for that moment in an editor of their own: quirk: so leaving it,
    the room sees the builder stop using OLC, and the log has them stop editing the zone, never having started."""

    def __init__(self, d: descriptor_data, zone: Zone) -> None:
        super().__init__(d)
        self.zone = zone

    def log_leave(self) -> None:
        self.log_stops_editing(self.zone.number)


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

    if not ch.is_npc() and has_flag(ch, PrefFlag.BUILDWALK) and ch.admlevel >= AdminLevel.IMMORTAL:
        here_zone = nn(room_get_zone(g, ch.in_room))
        if not ch.can_edit_zone(here_zone):
            send_cannot_edit(ch, here_zone.number)
        elif (vnum := _redit_find_new_vnum(here_zone)) is None:
            ch.send("No free vnums are available in this zone!\r\n")
        else:
            d = nn(ch.desc)
            maker = RoomMaker(d, here_zone)
            maker.attach("buildwalk()")
            room = Room(g)
            room.name = "New BuildWalk Room"
            room.description = str_format("This unfinished room was created by {}.\r\n", ch.display_name())
            redit_save_internally(room, vnum, here_zone, [])  # a free one was found
            # Link rooms
            room_set_dir_option(g, ch.in_room, dir_, room_direction_data())  # char_set_exit()
            nn(ch.exit(dir_)).to_room = vnum
            room_set_dir_option(g, vnum, dir_.reverse(), room_direction_data())
            nn(room_get_dir_option(g, vnum, dir_.reverse())).to_room = ch.in_room
            # Report room creation to user
            ch.send("@yRoom #{:d} created by BuildWalk.@n\r\n", raw_or_none(vnum))
            maker.leave()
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

    rawvnum = parse_int(sroom)
    rvnum = vnum_or_none(room_vnum, rawvnum)  # -1 removes the exit
    rrnum = rvnum
    dir_ = Direction.find(sdir)
    here = ch.in_room
    zone = room_get_zone(g, here)

    if dir_ is None:
        ch.send("Cannot create an exit to the '{}'.\r\n", sdir)
        return
    # Make sure that the builder has access to the zone he's in.
    if zone is None or not ch.can_edit_zone(zone):
        send_cannot_edit(ch, zone.number if zone is not None else None)
        return
    # Lets not allow digging to limbo. After all, it'd just get us more errors on 'show errors'
    if rvnum == room_vnum(0):
        ch.send("The target exists, but you can't dig to limbo!\r\n")
        return
    # target room == -1 removes the exit
    if rvnum is None:
        if room_get_dir_option(g, here, dir_) is not None:
            room_set_dir_option(g, here, dir_, None)
            g.mark_unsaved(nn(room_get_zone(g, here)).number, SaveKind.WLD)
            ch.send("You remove the exit to the {}.\r\n", dir_.label)
            return
        ch.send("There is no exit to the {}.\r\nNo exit removed.\r\n", dir_.label)
        return
    # Can't dig in a direction, if it's already a door.
    if room_get_dir_option(g, here, dir_) is not None:
        ch.send("There already is an exit to the {}.\r\n", dir_.label)
        return

    # Make sure that the builder has access to the zone he's linking to.
    zone = g.zone_holding(rvnum)
    if zone is None:
        ch.send("You cannot link to a non-existing zone!\r\n")
        return
    if not ch.can_edit_zone(zone):
        send_cannot_edit(ch, zone.number)
        return
    # Now we know the builder is allowed to make the link. If the room doesn't exist, create it.
    if g.room(rrnum) is None:
        d = nn(ch.desc)
        maker = RoomMaker(d, zone)
        maker.attach("do_dig")
        room = Room(g)
        room.name = new_room_name or "An unfinished room"
        room.description = "You are in an unfinished room.\r\n"
        redit_save_internally(room, nn(rvnum), zone, [])  # a number was given
        ch.send("New room ({:d}) created.\r\n", raw_or_none(rvnum))
        maker.leave()
        update_space(g)
        rrnum = rvnum  # update rrnum to the correct room rnum after adding the room

    # Now dig.
    room_set_dir_option(g, here, dir_, room_direction_data())
    exit_ = nn(room_get_dir_option(g, here, dir_))
    exit_.general_description = ""
    exit_.keyword = ""
    exit_.to_room = rrnum
    g.mark_unsaved(nn(room_get_zone(g, here)).number, SaveKind.WLD)
    save_rooms(g, room_get_zone(g, rrnum))
    ch.send(
        "You make an exit {} to room {:d} ({}).\r\n",
        dir_.label,
        raw_or_none(rvnum),
        room_get_name(g, rrnum),
    )

    # check if we can dig from there to here.
    if room_get_dir_option(g, rrnum, dir_.reverse()) is not None:
        ch.send(
            "You cannot dig from {:d} to here. The target room already has an exit to the {}.\r\n",
            raw_or_none(rvnum),
            dir_.reverse().label,
        )
    else:
        room_set_dir_option(g, rrnum, dir_.reverse(), room_direction_data())
        back = nn(room_get_dir_option(g, rrnum, dir_.reverse()))
        back.general_description = ""
        back.keyword = ""
        back.to_room = ch.in_room
        g.mark_unsaved(nn(room_get_zone(g, rrnum)).number, SaveKind.WLD)
        save_rooms(g, room_get_zone(g, rrnum))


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

    if not arg2:
        tvnum = room_vnum(parse_int(arg))
        rvnum = ch.in_room
    else:
        rvnum = room_vnum(parse_int(arg2))
        tvnum = room_vnum(parse_int(arg))

    if rvnum == room_vnum(0) or tvnum == room_vnum(0):
        ch.send("The void is fine as it is, try again.\r\n")
        return
    if rvnum == tvnum:
        ch.send("Don't copy a room to its self!\r\n")
        return

    trnum = tvnum
    rrnum = rvnum
    if g.room(trnum) is None:
        ch.send("Could not find base room: {:d}\r\n", tvnum)
        return
    target = g.room(rrnum)
    if target is None:
        ch.send("Could not find target room: {:d}\r\n", raw_or_none(rvnum))
        return

    zone = room_get_zone(g, rrnum)
    if zone is None or not ch.can_edit_zone(zone):
        ch.send("\r\n")
        send_cannot_edit(ch, zone.number if zone is not None else None)
        return

    base = nn(g.room(trnum))
    # Free descriptions.
    target.sector_type = room_sect(g, trnum)
    # Copy over description name and extra descriptions
    room_set_description(g, rrnum, text_or_undefined(base.description))
    target.name = text_or_undefined(base.name)
    # Copy over any existings extra descriptions
    target.ex_description = [copy.copy(e) for e in base.ex_description]
    # Finally copy over room flags
    target.room_flags = base.room_flags
    g.send_to_imm(str_format("Log: {} has copied room [{:d}] to room [{:d}].", ch.display_name(), tvnum,
                              raw_or_none(rvnum)))  # fmt: skip
    g.mark_unsaved(nn(room_get_zone(g, rrnum)).number, SaveKind.WLD)
    save_rooms(g, room_get_zone(g, rrnum))
    ch.send("Room [{:d}] copied to room [{:d}].\r\n", tvnum, raw_or_none(rvnum))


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
        if self.ch.desc.connected != ConnectionState.PLAYING:
            return
        self.edit()

    def edit(self) -> None:
        raise NotImplementedError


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
