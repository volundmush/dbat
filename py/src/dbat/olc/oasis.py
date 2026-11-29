"""The OLC commands, as libs/dbat/src/olc/oasis.cpp and each editor's command (redit.cpp, oedit.cpp, medit.cpp,
zedit.cpp, sedit.cpp, gedit.cpp, hedit.cpp, hsedit.cpp, aedit.cpp, dg_olc.cpp, cedit.cpp, assedit.cpp, tedit.cpp).

Each command does its own checks and its saving, which are here; the editors themselves are P7's. An editor's session
is opened where the C++ opens it, as a placeholder: a refusal after it takes it away again, as the C++ does, and going
on to edit raises."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable

from dbat.commands.command import acmd
from dbat.commands.informative.help import search_help
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    AEDIT_PERMISSION,
    CON_AEDIT,
    CON_ASSEDIT,
    CON_GEDIT,
    CON_HSEDIT,
    CON_MEDIT,
    CON_OEDIT,
    CON_PLAYING,
    CON_REDIT,
    CON_SEDIT,
    CON_TRIGEDIT,
    CON_ZEDIT,
    DB_BOOT_HLP,
    HEDIT_PERMISSION,
    LOG_BRF,
    LOG_CMP,
    LOG_NRM,
    MAX_HOUSES,
    SCMD_OASIS_AEDIT,
    SCMD_OASIS_CEDIT,
    SCMD_OASIS_GEDIT,
    SCMD_OASIS_GLIST,
    SCMD_OASIS_HEDIT,
    SCMD_OASIS_HSEDIT,
    SCMD_OASIS_LINKS,
    SCMD_OASIS_MEDIT,
    SCMD_OASIS_MLIST,
    SCMD_OASIS_OEDIT,
    SCMD_OASIS_OLIST,
    SCMD_OASIS_REDIT,
    SCMD_OASIS_RLIST,
    SCMD_OASIS_SEDIT,
    SCMD_OASIS_SLIST,
    SCMD_OASIS_TLIST,
    SCMD_OASIS_TRIGEDIT,
    SCMD_OASIS_ZEDIT,
    SCMD_OASIS_ZLIST,
    SL_ACT,
    SL_HLP,
    act_to,
    player_flag,
    position_types,
    pref_flag,
    room_flag,
)
from dbat.db.etc.hcontrol import House_save_control
from dbat.db.house import find_house
from dbat.db.text.help import save_help
from dbat.db.text.socials import save_socials
from dbat.db.world.boot import index_boot
from dbat.db.world.guilds import save_guilds
from dbat.db.world.mobiles import save_mobiles
from dbat.db.world.objects import save_objects
from dbat.db.world.rooms import save_rooms
from dbat.db.world.shops import save_shops
from dbat.db.world.zones import save_zone
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_desc,
    char_get_in_room,
    char_get_inventory,
    char_get_invis_level,
    char_get_olc_zone,
)
from dbat.entities.assemblies import assemblyCreate, assemblyDestroy, assemblyGetAssemblyPtr, assemblySaveAssemblies
from dbat.entities.character_utils import (
    char_get_equipment_array,
    char_get_name,
    char_is_npc,
    char_pers,
    char_plr_set,
    char_prf_flagged,
    find_zone,
    send_to_char,
)
from dbat.entities.extract import extract_obj
from dbat.entities.iterate import char_inventory, each_desc
from dbat.entities.objects import obj_get_vnum, obj_proto_of
from dbat.entities.room_utils import room_contents_slot, room_flagged
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.olc.cedit import save_config
from dbat.olc.genolc import can_edit_zone, genolc_zone_bottom, remove_from_save_list
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.session import olc_session
from dbat.structs import (
    GameWorld,
    char_data,
    descriptor_data,
    guild_vnum,
    id_list,
    mob_vnum,
    obj_vnum,
    room_vnum,
    shop_vnum,
    trig_vnum,
    zone_data,
    zone_vnum,
)
from dbat.systems.search import get_obj_in_equip_vis, get_obj_in_list_vis, get_obj_vis, search_target
from dbat.util.args import skip_spaces, take_arg
from dbat.util.cint import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import compare_nocase_n, is_abbrev, is_number, parse_int, str_eq_nocase, until_nul
from dbat.vnum import raw_or_none
lazy from dbat.olc.gedit import guild_editor, start_guild_editor
lazy from dbat.olc.medit import mob_editor, start_mob_editor
lazy from dbat.olc.oedit import object_editor, start_iedit, start_object_editor
lazy from dbat.olc.redit import room_editor, start_room_editor
lazy from dbat.olc.sedit import shop_editor, start_shop_editor
lazy from dbat.olc.session import open_session
lazy from dbat.olc.zedit import new_zone, start_zone_editor, zone_editor

__all__ = [
    "clear_screen",
    "do_assedit",
    "do_astat",
    "do_helpcheck",
    "do_hindex",
    "do_iedit",
    "do_oasis",
    "do_oasis_aedit",
    "do_oasis_cedit",
    "do_oasis_gedit",
    "do_oasis_hedit",
    "do_oasis_hsedit",
    "do_oasis_medit",
    "do_oasis_oedit",
    "do_oasis_redit",
    "do_oasis_sedit",
    "do_oasis_trigedit",
    "do_oasis_zedit",
    "do_tedit",
    "save_zone_files",
    "send_cannot_edit",
    "zone_to_edit",
    "zone_to_save",
]


REMODEL_DROID = obj_vnum(19094)  # the R.A.D. a mortal remodels a room with


class _pending_session(olc_session):
    """An editor's session, opened where the C++ opens one, for an editor not ported yet (P7)."""

    def __init__(self, editor: str) -> None:
        self.editor = editor

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        raise _edit(self.editor)

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        raise _edit(self.editor)


def clear_screen(g: GameWorld, d: descriptor_data) -> None:
    """Only player characters should be using OLC anyway."""
    if char_prf_flagged(g, nn(d.character), pref_flag.cls):
        write_to_output(g, d, "\x1b[H\x1b[J")


def _open_session(g: GameWorld, d: descriptor_data, editor: str, who: str) -> None:
    if d.olc is not None and who:
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "SYSERR: {}: Player already had olc structure.", who)
    d.olc = _pending_session(editor)


def _edit(editor: str) -> NotImplementedError:
    return NotImplementedError(f"editing with OLC's {editor}: P7")


def _being_edited(g: GameWorld, state: int, editor: str) -> None:
    """The C++ looks at each builder in state to see whether they edit the same thing; reading their session is P7's."""
    for dd in each_desc(g):
        if dd.connected == state and dd.olc is not None:
            raise _edit(editor)


def send_cannot_edit(g: GameWorld, ch: char_data, zone: zone_vnum | None) -> None:
    send_to_char(g, ch, "You do not have permission to edit zone {:d}.", raw_or_none(zone))
    own = char_get_olc_zone(g, ch)
    if own is not None:
        send_to_char(g, ch, "  Try zone {:d}.", own)
    send_to_char(g, ch, "\r\n")
    mudlog(g, LOG_BRF, ADMLVL_IMPL, True, "OLC: {} tried to edit zone {:d} allowed zone {:d}", char_get_name(ch),
           raw_or_none(zone), raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip


def zone_to_save(g: GameWorld, ch: char_data, named: str, lowest_own: zone_vnum | None = None) -> int | None:
    """The zone "save" names: a number, or the builder's own zone (from lowest_own up)."""
    lowest = lowest_own if lowest_own is not None else zone_vnum(0)
    number: int | None = None
    if is_number(named):
        number = parse_int(named)
    else:
        own = char_get_olc_zone(g, ch)
        if own is not None and own >= lowest:
            zone = find_zone(g, own)
            if zone is not None:
                number = genolc_zone_bottom(g, zone)  # quirk: a room vnum, which the save then reads as a zone number
    if number == -1:  # quirk: a number that wraps to -1, as 4294967295 does, names none
        number = None
    if number is None:
        send_to_char(g, ch, "Save which zone?\r\n")
    return number


def zone_to_edit(g: GameWorld, ch: char_data, number: int, by_zone_number: bool) -> zone_data | None:
    zone = find_zone(g, zone_vnum(number)) if by_zone_number else find_zone_by_thing(g, number)
    if zone is None:
        send_to_char(g, ch, "Sorry, there is no zone for that number!\r\n")
        return None
    if not can_edit_zone(g, ch, zone):
        send_cannot_edit(g, ch, zone.number)
        return None
    return zone


def save_zone_files(g: GameWorld, ch: char_data, zone: zone_data, things: str, info: str,
                    save: Callable[[GameWorld, zone_data], bool]) -> None:  # fmt: skip
    send_to_char(g, ch, "Saving all {} in zone {:d}.\r\n", things, zone.number)
    mudlog(g, LOG_CMP, max(ADMLVL_BUILDER, char_get_invis_level(g, ch)), True, "OLC: {} saves {} for zone {:d}.",
           char_get_name(ch), info, zone.number)  # fmt: skip
    save(g, zone)


def _number_or_save(g: GameWorld, ch: char_data, buf1: str, buf2: str) -> tuple[bool, int | None, bool]:
    """A number typed, or "save" and a zone: (going on, the number from "save" if any, whether it was "save")."""
    if not buf1[0].isdigit():
        if not str_eq_nocase("save", buf1):
            send_to_char(g, ch, "Yikes!  Stop that, someone will get hurt!\r\n")
            return False, None, False
        chosen = zone_to_save(g, ch, buf2)
        return chosen is not None, chosen, True
    return True, None, False


def do_oasis(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """The OLC commands, as their subcommands reach do_oasis(). Each editor's command does its own work; this only
    keeps a mob, or someone not playing, from starting one."""
    from dbat.olc.oasis_list import do_oasis_links, do_oasis_list

    # No screwing around as a mobile.
    if char_is_npc(ch) or char_get_desc(ch) is None:
        return
    # Prevent forcing people in OLC to edit other stuff: 'force' hands the line to command_interpreter() whatever the
    # victim's state, and someone in OLC has their input go to nanny() instead. -- Welcor 09/03 (thanks to Mark
    # Garringer for the bug report)
    if nn(char_get_desc(ch)).connected != CON_PLAYING:
        return
    commands: dict[int, Callable[[GameWorld, char_data, str, int, int], None]] = {
        SCMD_OASIS_CEDIT: do_oasis_cedit,
        SCMD_OASIS_ZEDIT: do_oasis_zedit,
        SCMD_OASIS_REDIT: do_oasis_redit,
        SCMD_OASIS_OEDIT: do_oasis_oedit,
        SCMD_OASIS_MEDIT: do_oasis_medit,
        SCMD_OASIS_SEDIT: do_oasis_sedit,
        SCMD_OASIS_AEDIT: do_oasis_aedit,
        SCMD_OASIS_HEDIT: do_oasis_hedit,
        SCMD_OASIS_HSEDIT: do_oasis_hsedit,
        SCMD_OASIS_RLIST: do_oasis_list,
        SCMD_OASIS_MLIST: do_oasis_list,
        SCMD_OASIS_OLIST: do_oasis_list,
        SCMD_OASIS_SLIST: do_oasis_list,
        SCMD_OASIS_ZLIST: do_oasis_list,
        SCMD_OASIS_TLIST: do_oasis_list,
        SCMD_OASIS_GLIST: do_oasis_list,
        SCMD_OASIS_TRIGEDIT: do_oasis_trigedit,
        SCMD_OASIS_LINKS: do_oasis_links,
        SCMD_OASIS_GEDIT: do_oasis_gedit,
    }
    command = commands.get(subcmd)
    if command is None:
        mud_log(str_format("SYSERR: (OLC) Invalid subcmd passed to do_oasis, subcmd - ({:d})", subcmd))
        return
    command(g, ch, argument, cmd, subcmd)


def do_oasis_redit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    builder = char_get_admlevel(ch) > 0
    buf1 = buf2 = ""
    if builder:
        buf1, rest = take_arg(argument)
        buf2, rest = take_arg(rest)

    if not builder and not room_flagged(g, char_get_in_room(ch), room_flag.canremodel):
        send_to_char(g, ch, "You can not remodel this room.\r\n")
        return

    # A mortal remodels with a droid, which is used up
    droid = next((o for o in char_inventory(g, ch) if obj_get_vnum(g, o) == REMODEL_DROID), None)
    if not builder:
        if droid is None:
            send_to_char(g, ch, "You do not have a R.A.D. Remodeling Assistance Droid.\r\n")
            return
        act(g, "@GYou open up the computer panel on the droid and begin to program its remodeling routine.@n", True, ch,
            None, None, act_target(act_to.actor))  # fmt: skip
        act(g, "@g$n@G opens up a computer panel on some kind of small spherical droid and begins to program it.@n",
            True, ch, None, None, act_target(act_to.room))  # fmt: skip
        extract_obj(g, droid)

    chosen: int | None = None  # the number given, or from "save"
    save = False
    if not buf1 or not builder:
        here = char_get_in_room(ch)
        chosen = here.value if here is not None else None
    elif not buf1[0].isdigit():
        if not str_eq_nocase("save", buf1):
            send_to_char(g, ch, "Yikes!  Stop that, someone will get hurt!\r\n")
            return
        save = True
        chosen = zone_to_save(g, ch, buf2, zone_vnum(0))
        if chosen is None:
            return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in each_desc(g):
        session = dd.olc
        # quirk: after "save", the zone's number read as a room's
        if dd.connected == CON_REDIT and isinstance(session, room_editor) and session.vnum == room_vnum(number):
            send_to_char(g, ch, "That room is currently being edited by {}.\r\n", char_pers(g, nn(dd.character), ch))
            return

    d = nn(char_get_desc(ch))
    editor = room_editor()
    open_session(g, d, editor, "do_oasis_redit")

    editor.zone = find_zone(g, zone_vnum(number)) if save else find_zone_by_thing(g, number)
    if editor.zone is None:
        send_to_char(g, ch, "Sorry, there is no zone for that number!\r\n")
        d.olc = None
        return
    if builder and not can_edit_zone(g, ch, editor.zone):
        send_cannot_edit(g, ch, editor.zone.number)
        d.olc = None
        return

    if save:
        save_zone_files(g, ch, editor.zone, "rooms", "room info", save_rooms)
        d.olc = None
        return
    start_room_editor(g, d, editor, number)


def do_oasis_oedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf1:
        send_to_char(g, ch, "Specify an object VNUM to edit.\r\n")
        return
    going, chosen, save = _number_or_save(g, ch, buf1, buf2)
    if not going:
        return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in each_desc(g):
        session = dd.olc
        if dd.connected == CON_OEDIT and isinstance(session, object_editor) and session.vnum == obj_vnum(number):
            send_to_char(g, ch, "That object is currently being edited by {}.\r\n", char_pers(g, nn(dd.character), ch))
            return

    d = nn(char_get_desc(ch))
    editor = object_editor()
    open_session(g, d, editor, "do_oasis")
    editor.zone = zone_to_edit(g, ch, number, save)
    if editor.zone is None:
        d.olc = None
        return
    if save:
        save_zone_files(g, ch, editor.zone, "objects", "object info", save_objects)
        d.olc = None
        return
    start_object_editor(g, d, editor, number)


def do_iedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)

    if not arg or not argument:  # quirk: and looks for it all the same
        send_to_char(g, ch, "You must supply an object name.\r\n")

    k = get_obj_in_equip_vis(g, ch, search_target(arg), char_get_equipment_array(ch))
    if k is None:
        k = get_obj_in_list_vis(g, ch, search_target(arg), char_get_inventory(ch))
    if k is None:
        k = get_obj_in_list_vis(g, ch, search_target(arg), room_contents_slot(g, char_get_in_room(ch)) or id_list())
    if k is None:
        k = get_obj_vis(g, ch, search_target(arg))
    if k is None:
        send_to_char(g, ch, "Couldn't find that object. Sorry.\r\n")
        return

    start_iedit(g, nn(char_get_desc(ch)), k)


def do_oasis_medit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf1:
        send_to_char(g, ch, "Specify a mobile VNUM to edit.\r\n")
        return
    going, chosen, save = _number_or_save(g, ch, buf1, buf2)
    if not going:
        return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in each_desc(g):
        session = dd.olc
        if dd.connected == CON_MEDIT and isinstance(session, mob_editor) and session.vnum == mob_vnum(number):
            send_to_char(g, ch, "That mobile is currently being edited by {}.\r\n", char_get_name(nn(dd.character)))
            return

    d = nn(char_get_desc(ch))
    editor = mob_editor()
    open_session(g, d, editor, "do_oasis_medit")
    editor.zone = zone_to_edit(g, ch, number, save)
    if editor.zone is None:
        d.olc = None
        return
    if save:
        save_zone_files(g, ch, editor.zone, "mobiles", "mobile info", save_mobiles)
        d.olc = None
        return
    start_mob_editor(g, d, editor, number)


def do_oasis_zedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    chosen: int | None = None  # the number given, or from "save"
    save = False
    if not buf1:  # the zone the builder is standing in
        here = char_get_in_room(ch)
        chosen = here.value if here is not None else None
    elif not buf1[0].isdigit():
        if str_eq_nocase("save", buf1):
            save = True
            chosen = zone_to_save(g, ch, buf2)
            if chosen is None:
                return
        elif char_get_admlevel(ch) >= ADMLVL_IMPL:
            if not str_eq_nocase("new", buf1) or not skip_spaces(rest):
                send_to_char(g, ch, "Format: zedit new <zone number> <bottom-room> <upper-room>\r\n")
            else:
                bottom, rest = take_arg(rest)
                top, rest = take_arg(rest)
                zone_number = parse_int(buf2)
                # any negative, refused as -1
                new_zone(
                    g,
                    ch,
                    zone_vnum(-1 if zone_number < 0 else zone_number),
                    room_vnum(parse_int(bottom)),
                    room_vnum(parse_int(top)),
                )
            return
        else:
            send_to_char(g, ch, "Yikes!  Stop that, someone will get hurt!\r\n")
            return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in each_desc(g):
        session = dd.olc
        # quirk: after "save", the zone's number read as a room's
        if dd.connected == CON_ZEDIT and isinstance(session, zone_editor) and session.room == room_vnum(number):
            send_to_char(g, ch, "That zone is currently being edited by {}.\r\n", char_pers(g, nn(dd.character), ch))
            return

    d = nn(char_get_desc(ch))
    editor = zone_editor()
    open_session(g, d, editor, "do_oasis_zedit")
    zone = editor.zone = zone_to_edit(g, ch, number, save)
    if zone is None:
        d.olc = None
        return
    if save:
        send_to_char(g, ch, "Saving all zone information for zone {:d}.\r\n", zone.number)
        mudlog(g, LOG_CMP, max(ADMLVL_BUILDER, char_get_invis_level(g, ch)), True,
               "OLC: {} saves zone information for zone {:d}.", char_get_name(ch), zone.number)  # fmt: skip
        save_zone(g, zone)
        d.olc = None
        return
    start_zone_editor(g, d, editor, number)


def do_oasis_sedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf1:
        send_to_char(g, ch, "Specify a shop VNUM to edit.\r\n")
        return
    going, chosen, save = _number_or_save(g, ch, buf1, buf2)
    if not going:
        return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in each_desc(g):
        session = dd.olc
        if dd.connected == CON_SEDIT and isinstance(session, shop_editor) and session.number == shop_vnum(number):
            send_to_char(g, ch, "That shop is currently being edited by {}.\r\n", char_pers(g, nn(dd.character), ch))
            return

    d = nn(char_get_desc(ch))
    editor = shop_editor()
    open_session(g, d, editor, "do_oasis_sedit")
    zone = editor.zone = zone_to_edit(g, ch, number, save)
    if zone is None:
        d.olc = None
        return
    if save:
        save_zone_files(g, ch, zone, "shops", "shop info", save_shops)
        d.olc = None
        return
    start_shop_editor(g, d, editor, number)


def do_oasis_gedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)

    if not buf1:
        send_to_char(g, ch, "Specify a guild VNUM to edit.\r\n")
        return
    going, chosen, save = _number_or_save(g, ch, buf1, buf2)
    if not going:
        return
    number = chosen if chosen is not None else parse_int(buf1)

    for dd in each_desc(g):
        session = dd.olc
        if dd.connected == CON_GEDIT and isinstance(session, guild_editor) and session.number == guild_vnum(number):
            send_to_char(g, ch, "That guild is currently being edited by {}.\r\n", char_pers(g, nn(dd.character), ch))
            return

    d = nn(char_get_desc(ch))
    editor = guild_editor()
    open_session(g, d, editor, "do_oasis_gedit")
    # quirk: even "gedit save <zone>" finds the zone holding vnum <zone>, not zone <zone>
    zone = editor.zone = zone_to_edit(g, ch, number, False)
    if zone is None:
        d.olc = None
        return
    if save:
        save_zone_files(g, ch, zone, "guilds", "guild info", save_guilds)
        d.olc = None
        return
    start_guild_editor(g, d, editor, number)


def do_oasis_hedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    d = char_get_desc(ch)

    # No building as a mob or while being forced.
    if char_is_npc(ch) or d is None or d.connected != CON_PLAYING:
        return
    if g.HEDITS:
        send_to_char(g, ch, "Sorry, only one person can edit help files at a time.\r\n")
        return
    # quirk: no one is both, so no one is refused
    if (
        char_get_admlevel(ch) < 4
        and str_eq_nocase("Tepsih", char_get_name(ch))
        and str_eq_nocase("Rogoshen", char_get_name(ch))
    ):
        send_to_char(g, ch, "Sorry you are incapable of editing help files at this time.\r\n")
        return

    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Please specify a help entry to edit.\r\n")
        return
    if str_eq_nocase("save", arg):
        mudlog(g, LOG_CMP, max(ADMLVL_BUILDER, char_get_invis_level(g, ch)), True, "OLC: {} saves help files.",
               char_get_name(ch))  # fmt: skip
        if save_help(g):  # otherwise still listed as unsaved
            remove_from_save_list(g, HEDIT_PERMISSION, SL_HLP)
            # Reboot the help files.
            g.help_table.clear()
            index_boot(g, DB_BOOT_HLP)
        send_to_char(g, ch, "Saving help files.\r\n")
        return

    _open_session(g, d, "hedit", "do_oasis")
    raise _edit("hedit")


def do_oasis_hsedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf1, rest = take_arg(argument)
    buf2, rest = take_arg(rest)
    chosen: int | None = None  # a house's room, or after "save" a zone's number
    save = False

    # If there aren't any arguments...grab the number of the current room...
    if not buf1:
        here = char_get_in_room(ch)
        chosen = here.value if here is not None else None
    elif not buf1[0].isdigit():
        if not str_eq_nocase("save", buf1):
            send_to_char(g, ch, "Yikes!  Stop that, someone will get hurt!\r\n")
            return
        save = True
        chosen = zone_to_save(g, ch, buf2)
        if chosen is None:
            return
    number = chosen if chosen is not None else parse_int(buf1)

    # Check that whatever it is isn't already being edited.
    _being_edited(g, CON_HSEDIT, "hsedit")  # quirk: after "save", the zone's number read as a room's

    d = nn(char_get_desc(ch))
    _open_session(g, d, "hsedit", "do_oasis_hsedit")

    zone = find_zone(g, zone_vnum(number)) if save else find_zone_by_thing(g, number)
    if zone is None:
        send_to_char(g, ch, "Sorry, there is no zone for that number!\r\n")
        d.olc = None
        return
    # Everyone but IMPLs can only edit zones they have been assigned.
    if not can_edit_zone(g, ch, zone):
        send_to_char(g, ch, " You do not have permission to edit zone {:d}. Try zone {:d}.\r\n", zone.number,
                     raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip
        mudlog(g, LOG_BRF, ADMLVL_BUILDER, True, "OLC: {} tried to edit zone {:d} allowed zone {:d}", char_get_name(ch),
               zone.number, raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip
        d.olc = None
        return
    if save:
        send_to_char(g, ch, "Saving all houses in zone {:d}.\r\n", zone.number)
        mudlog(g, LOG_CMP, max(ADMLVL_BUILDER, char_get_invis_level(g, ch)), True,
               "OLC: {} saves house info for zone {:d}.", char_get_name(ch), zone.number)  # fmt: skip
        House_save_control(g)
        d.olc = None
        return
    if find_house(g, room_vnum(number)) is None and g.num_of_houses >= MAX_HOUSES:
        # quirk: the session is left behind, though the builder isn't editing
        send_to_char(g, ch, "MAX houses limit reached ({:d}) - Unable to create more.\r\n", MAX_HOUSES)
        mudlog(g, LOG_NRM, ADMLVL_BUILDER, True, "HSEDIT: MAX houses limit reached ({:d})\r\n", MAX_HOUSES)
        return
    raise _edit("hsedit")


def do_oasis_aedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not g.config_info.operation.use_new_socials:
        send_to_char(g, ch, "Socials cannot be edited at the moment.\r\n")
        return
    if char_get_olc_zone(g, ch) != AEDIT_PERMISSION and char_get_admlevel(ch) < ADMLVL_BUILDER:
        send_to_char(g, ch, "You don't have access to editing socials.\r\n")
        return
    for dd in each_desc(g):
        if dd.connected == CON_AEDIT:
            send_to_char(g, ch, "Sorry, only one can edit socials at a time.\r\n")
            return

    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Please specify a social to edit.\r\n")
        return

    d = nn(char_get_desc(ch))
    if str_eq_nocase("save", arg):
        mudlog(g, LOG_CMP, max(ADMLVL_BUILDER, char_get_invis_level(g, ch)), True, "OLC: {} saves socials.",
               char_get_name(ch))  # fmt: skip
        send_to_char(g, ch, "Writing social file..\r\n")
        if save_socials(g):  # otherwise still listed as unsaved
            remove_from_save_list(g, AEDIT_PERMISSION, SL_ACT)
        send_to_char(g, ch, "Done.\r\n")
        return

    _open_session(g, d, "aedit", "do_oasis")
    raise _edit("aedit")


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


def do_astat(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Astat which social?\r\n")
        return

    i = 0
    while i <= g.top_of_socialt and not is_abbrev(arg, g.soc_mess_list[i].command):
        i += 1
    if i > g.top_of_socialt:
        send_to_char(g, ch, "No such social.\r\n")
        return

    social = g.soc_mess_list[i]
    messages = ""
    for key, label, field in _MESSAGES:
        text: str | None = getattr(social, field)
        messages += str_format("{}) {}: @c{}@n\r\n", key, label, text if text is not None else "")
    send_to_char(g, ch,
                 "n) Command         : @y{:<15.15}@n 1) Sort as Command : @y{:<15.15}@n\r\n2) Min Position[CH]: @c{:<8.8}@n        3) Min Position[VT]: @c{:<8.8}@n\r\n4) Min Level   [CH]: @c{:<3d}@n             5) Show if Invis   : @c{}@n\r\n{}",
                 social.command, social.sort_as, position_types[social.min_char_position],
                 position_types[social.min_victim_position], social.min_level_char,
                 "HIDDEN" if social.hide else "NOT HIDDEN", messages)  # fmt: skip


def do_oasis_trigedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    argument = skip_spaces(argument)
    if not argument or not argument[0].isdigit():
        send_to_char(g, ch, "Specify a trigger VNUM to edit.\r\n")
        return
    number = trig_vnum(parse_int(argument))

    _being_edited(g, CON_TRIGEDIT, "trigedit")

    d = nn(char_get_desc(ch))
    _open_session(g, d, "trigedit", "do_oasis_trigedit")
    if zone_to_edit(g, ch, number.value, False) is None:
        d.olc = None
        return
    raise _edit("trigedit")


def do_oasis_cedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf1, _ = take_arg(argument)

    if char_get_admlevel(ch) < ADMLVL_GRGOD:
        send_to_char(g, ch, "You can't modify the game configuration.\r\n")
        return
    if not buf1:
        _open_session(g, nn(char_get_desc(ch)), "cedit", "")
        raise _edit("cedit")
    if not str_eq_nocase("save", buf1):
        send_to_char(g, ch, "Yikes!  Stop that, someone will get hurt!\r\n")
        return

    send_to_char(g, ch, "Saving the game configuration.\r\n")
    mudlog(g, LOG_CMP, max(ADMLVL_BUILDER, char_get_invis_level(g, ch)), True, "OLC: {} saves the game configuration.",
           char_get_name(ch))  # fmt: skip
    save_config(g, None)


def _assedit_usage(g: GameWorld, d: descriptor_data) -> None:
    send_to_char(g, nn(d.character), "Usage: assedit <vnum>\r\n")
    send_to_char(g, nn(d.character), "     : assedit new <vnum>\r\n")
    send_to_char(g, nn(d.character), "     : assedit delete <vnum>\r\n")


def do_assedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    for dd in each_desc(g):
        if dd.connected == CON_ASSEDIT:
            send_to_char(g, ch, "Assemblies are already being editted by someone.\r\n")
            return

    buf, rest = take_arg(argument)
    buf2, rest = take_arg(rest)
    d = nn(char_get_desc(ch))
    actor = nn(d.character)

    if not buf or not buf[0].isdigit():
        if compare_nocase_n("new", buf, 3) == 0 and buf:
            if not buf2[:1].isdigit():
                _assedit_usage(g, d)
            elif obj_proto_of(g, obj_vnum(parse_int(buf2))) is None:
                send_to_char(g, actor, "You need to create the assembly object before you can create the new assembly.\r\n")  # fmt: skip
            else:
                assemblyCreate(g, obj_vnum(parse_int(buf2)), 0)
                send_to_char(g, actor, "Assembly Created.\r\n")
                assemblySaveAssemblies(g)
        elif compare_nocase_n("delete", buf, 6) == 0 and buf and buf2[:1].isdigit():
            assemblyDestroy(g, obj_vnum(parse_int(buf2)))
            send_to_char(g, actor, "Assembly Deleted.\r\n")
            assemblySaveAssemblies(g)
        else:
            _assedit_usage(g, d)
        return

    _open_session(g, d, "assedit", "")
    if assemblyGetAssemblyPtr(g, obj_vnum(parse_int(buf))) is None:
        send_to_char(g, actor, "That assembly does not exist\r\n")
        # leave_olc(), as the assembly editor leaves it
        char_plr_set(actor, player_flag.writing, False)
        act(g, "$n stops using OLC.", True, actor, None, None, act_target(act_to.room))
        mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} stops editing zone {:d} allowed zone {:d}", char_get_name(actor),
               raw_or_none(None), raw_or_none(char_get_olc_zone(g, actor)))  # fmt: skip
        d.connected = CON_PLAYING
        d.olc = None
        return
    raise _edit("assedit")


def do_tedit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    # (cmd, level): edit the lvls to your own needs
    fields = (
        ("credits", ADMLVL_IMPL),
        ("donottouch", 6),
        ("motd", ADMLVL_IMPL),
        ("imotd", ADMLVL_IMPL),
        ("help", ADMLVL_GRGOD),
        ("info", ADMLVL_GRGOD),
        ("background", ADMLVL_IMPL),
        ("handbook", ADMLVL_IMPL),
        ("update", ADMLVL_IMPL),
        ("ihelp", ADMLVL_GRGOD),
    )
    if char_get_desc(ch) is None:
        return

    field, _ = take_arg(argument)
    if not field:
        send_to_char(g, ch, "Files available to be edited:\r\n")
        i = 0
        for name, level in fields:
            if char_get_admlevel(ch) >= level:
                send_to_char(g, ch, "{:<11.11} ", name)
                i += 1
                if not i % 7:
                    send_to_char(g, ch, "\r\n")
        if i % 7:
            send_to_char(g, ch, "\r\n")
        if i == 0:
            send_to_char(g, ch, "None.\r\n")
        return

    found = next(((name, level) for name, level in fields if name.startswith(field)), None)
    if found is None:
        send_to_char(g, ch, "Invalid text editor option.\r\n")
        return
    if char_get_admlevel(ch) < found[1]:
        send_to_char(g, ch, "You are not godly enough for that!\r\n")
        return

    # set up editor stats
    clear_screen(g, nn(char_get_desc(ch)))
    raise NotImplementedError("editing a text file (tedit's text_file_editor session): P7")


def do_helpcheck(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    buf = ""
    count = 0
    send_to_char(g, ch, "Commands without help entries:\r\n")
    action = acmd("do_action")
    i = 1
    while g.complete_cmd_info[i].command != "\n":
        info = g.complete_cmd_info[i]
        if (
            info.command_pointer is not action
            and info.minimum_level >= 0
            and search_help(g, info.command, ADMLVL_IMPL) is None
        ):
            count += 1
            buf += str_format("{:<20.20}{}", info.command, "" if count % 3 else "\r\n")
        i += 1
    if count % 3:
        buf += "\r\n"
    if char_get_desc(ch) is not None:
        send_to_char(g, ch, buf)


def do_hindex(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    text = skip_spaces(argument)
    if not text:
        send_to_char(g, ch, "Usage: hindex <string>\r\n")
        if g.help_table and char_get_admlevel(ch) > 0:
            send_to_char(g, ch, "\r\n@D[@Y{:d}@y Help files in index.@D]@n\r\n", len(g.help_table))
        return

    count = 0
    buf = str_format("Help index entries based on '{}':\r\n", text)
    for entry in g.help_table:
        if is_abbrev(text, until_nul(entry.keywords)) and char_get_admlevel(ch) >= entry.min_level:
            count += 1
            buf += str_format("{:<20.20}{}", entry.keywords, "" if count % 3 else "\r\n")
    if count % 3:
        buf += "\r\n"
    if not count:
        buf += "  None.\r\n"
    if count > 0 and char_get_admlevel(ch) > 0:
        buf += str_format("  {:d} Help files in index.\r\n", count)
    send_to_char(g, ch, buf)
