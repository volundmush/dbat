"""Players' objects in their rent files, as libs/dbat/src/db/objsave.cpp: loading them, crash-saving them, and
deleting the files that have timed out. (Renting at a receptionist, and the !RENT extractions it makes, come with the
commands, P5.)

A rent file (plrobjs/<bucket>/<name>.new) is a header line, "<rent code> <when> <cost> <gold> <bank> <items>", then
the objects' records (dbat.db.players.object_records).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dbat.commands.act_item import name_from_drinkcon, name_to_drinkcon
from dbat.consts import (
    ADMLVL_IMMORT,
    CON_PLAYING,
    ITEM_DRINKCON,
    LOC_INVENTORY,
    LOG_BRF,
    LOG_NRM,
    NEW_OBJ_FILES,
    NUM_WEARS,
    RENT_CRASH,
    RENT_CRYO,
    RENT_FORCED,
    RENT_RENTED,
    RENT_TIMEDOUT,
    SECS_PER_REAL_DAY,
    WEAR_ABOUT,
    WEAR_ARMS,
    WEAR_BACKPACK,
    WEAR_BODY,
    WEAR_EAR_L,
    WEAR_EAR_R,
    WEAR_EYE,
    WEAR_FEET,
    WEAR_FINGER_L,
    WEAR_FINGER_R,
    WEAR_HANDS,
    WEAR_HEAD,
    WEAR_LEGS,
    WEAR_NECK_1,
    WEAR_NECK_2,
    WEAR_SH,
    WEAR_UNUSED0,
    WEAR_UNUSED1,
    WEAR_WAIST,
    WEAR_WIELD1,
    WEAR_WIELD2,
    WEAR_WRIST_L,
    WEAR_WRIST_R,
    extra_flag,
    player_flag,
    wear_flag,
)
from dbat.db.fileop import player_path
from dbat.db.players.object_records import bag_rows, read_object_records, record_kind, write_object_record
from dbat.db.players.pfile import save_char
from dbat.dg.dg_lookup import obj_by_id
from dbat.entities.accessors import (
    char_get_bank_gold,
    char_get_equipment,
    char_get_gold,
    char_get_inventory,
    char_get_invis_level,
    obj_get_contains,
    obj_get_cost_per_day,
    obj_get_in_obj,
    obj_get_short_description,
    obj_get_type_flag,
    obj_get_value,
    obj_get_weight,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    char_get_level,
    char_get_name,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    send_to_char,
)
from dbat.entities.game_world import game_now
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import add_unique_id, check_unique_id, obj_get_vnum, obj_proto_of, read_object
from dbat.entities.relocate import equip_char, invalid_align, obj_to_char
from dbat.io.load_error import load_error
from dbat.io.paths import why_unreadable
from dbat.io.reader import fields, line_cursor, text_reader
from dbat.io.writer import text_writer
from dbat.registry import id_list
from dbat.structs import GameWorld, char_data, obj_data
from dbat.systems.class_ import invalid_class
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.vnum import obj_vnum, raw_or_none

__all__ = [
    "Crash_crashsave",
    "Crash_delete_crashfile",
    "Crash_delete_file",
    "Crash_listrent",
    "Crash_load",
    "Crash_rentsave",
    "Crash_save_all",
    "delete_inv_backup",
    "read_rent_header",
    "update_obj_file",
]


@dataclass(slots=True)
class rent_header:
    """A rent file's first line: "<rent code> <when> <cost> <gold> <bank> <items>", 0 for any it doesn't have."""

    rentcode: int = 0
    netcost: int = 0
    gold: int = 0
    account: int = 0
    nitems: int = 0
    timed: int = 0


def read_rent_header(line: str, rentcode: int) -> rent_header:
    h = rent_header(rentcode=rentcode)
    f = fields(line)
    h.rentcode = f.number(h.rentcode)
    if f.count == 1:
        h.timed = f.number64(h.timed)
    if f.count == 2:
        h.netcost = f.number(h.netcost)
    if f.count == 3:
        h.gold = f.number(h.gold)
    if f.count == 4:
        h.account = f.number(h.account)
    if f.count == 5:
        h.nitems = f.number(h.nitems)
    return h


def open_rent_file(name: str, doing: str, number: int) -> tuple[text_reader | None, str | None]:
    """The rent file of name, open, and its path; no reader, logging why with the message's number if it is there but
    can't be read (unless doing is empty)."""
    path = player_path(NEW_OBJ_FILES, name)
    if path is None:
        return None, None
    try:
        return text_reader.open(path), path
    except load_error:
        if doing and os.path.exists(path):
            mud_log("SYSERR: {} {} ({:d}): {}", doing, path, number, why_unreadable(path))
        return None, path


def Crash_write_safe_file(g: GameWorld, ch: char_data, rentcode: int, cost: int, save_type: str) -> bool:
    path = player_path(NEW_OBJ_FILES, char_get_name(ch))
    if path is None:
        mud_log("SYSERR: {}:{:d}: get_filename failed for {} of {}", "objsave.cpp", 0, save_type, char_get_name(ch))
        return False

    # the replaced file stays as <name>.bak, which Crash_load() falls back to
    out = text_writer(path, True)
    out.print(
        "{:d} {:d} {:d} {:d} {:d} {:d}\r\n",
        rentcode,
        game_now(g),
        cost,
        char_get_gold(ch),
        char_get_bank_gold(ch),
        0,
    )
    for j in range(NUM_WEARS):
        eq = char_get_equipment(ch, j)
        if eq is not None:
            Crash_save(g, eq, out, j + 1)
            Crash_restore_weight(g, eq)
    Crash_save_list(g, char_get_inventory(ch), out, 0)
    Crash_restore_weight_list(g, char_get_inventory(ch))
    return out.commit()


def delete_inv_backup(ch: char_data) -> None:
    path = player_path(NEW_OBJ_FILES, char_get_name(ch))
    if path is None:
        return
    try:
        os.remove(path + ".bak")
    except FileNotFoundError:
        pass
    except OSError:
        mud_log("ERROR: Couldn't delete backup inv.")


# AutoEQ by Burkhard Knopf <burkhard.knopf@informatik.tu-clausthal.de>: each worn position, and the wear flag an
# object needs to go back on there (None: it goes on whatever it is)
_WEAR_FITS: dict[int, wear_flag | None] = {
    WEAR_FINGER_R: wear_flag.finger,
    WEAR_FINGER_L: wear_flag.finger,
    WEAR_NECK_1: wear_flag.neck,
    WEAR_NECK_2: wear_flag.neck,
    WEAR_BODY: wear_flag.body,
    WEAR_HEAD: wear_flag.head,
    WEAR_LEGS: wear_flag.legs,
    WEAR_FEET: wear_flag.feet,
    WEAR_HANDS: wear_flag.hands,
    WEAR_ARMS: wear_flag.arms,
    WEAR_ABOUT: wear_flag.about,
    WEAR_WAIST: wear_flag.waist,
    WEAR_WRIST_R: wear_flag.wrist,
    WEAR_WRIST_L: wear_flag.wrist,
    WEAR_WIELD1: wear_flag.wield,
    WEAR_WIELD2: None,
    WEAR_EYE: wear_flag.eye,
    WEAR_BACKPACK: wear_flag.pack,
    WEAR_SH: wear_flag.sh,
    WEAR_EAR_R: wear_flag.ear,
    WEAR_EAR_L: wear_flag.ear,
}


def auto_equip(g: GameWorld, ch: char_data, obj: obj_data, location: int) -> None:
    # Lots of checks...
    if location > 0:  # Was wearing it.
        j = location - 1
        if j == WEAR_UNUSED0:
            j = WEAR_WIELD2
        elif j == WEAR_UNUSED1:
            if not obj.wear_flags.test(wear_flag.shield):
                location = LOC_INVENTORY
            j = WEAR_WIELD2
        elif j in _WEAR_FITS:
            needs = _WEAR_FITS[j]
            if needs is not None and not obj.wear_flags.test(needs):  # not fitting :(
                location = LOC_INVENTORY
        else:
            location = LOC_INVENTORY

        if location > 0:  # Wearable.
            if char_get_equipment(ch, j) is None:
                # Check the characters's alignment to prevent them from being zapped through the auto-equipping.
                if invalid_align(ch, obj) or invalid_class(ch, obj):
                    location = LOC_INVENTORY
                else:
                    equip_char(g, ch, obj, j)
            else:  # Oops, saved a player with double equipment?
                mudlog(
                    g,
                    LOG_BRF,
                    ADMLVL_IMMORT,
                    True,
                    "SYSERR: autoeq: '{}' already equipped in position {:d}.",
                    char_get_name(ch),
                    location,
                )
                location = LOC_INVENTORY
    if location <= 0:  # Inventory
        obj_to_char(g, obj, ch)


def Crash_delete_file(name: str) -> bool:
    file, path = open_rent_file(name, "deleting crash file", 1)
    if file is None or path is None:
        return False
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        mud_log("SYSERR: deleting crash file {} (2): {}", path, e.strerror or str(e))
    return True


def Crash_delete_crashfile(ch: char_data) -> bool:
    file, _ = open_rent_file(char_get_name(ch), "checking for crash file", 3)
    if file is None:
        return False
    in_ = line_cursor(file)
    in_.next()
    if read_rent_header(in_.line, 0).rentcode == RENT_CRASH:
        Crash_delete_file(char_get_name(ch))
    return True


def Crash_clean_file(g: GameWorld, name: str) -> bool:
    file, _ = open_rent_file(name, "OPENING OBJECT FILE", 4)
    if file is None:
        return False
    in_ = line_cursor(file)
    in_.next()
    h = read_rent_header(in_.line, 0)

    csd = g.config_info.csd
    if h.rentcode in (RENT_CRASH, RENT_FORCED, RENT_TIMEDOUT):
        if h.timed < game_now(g) - (csd.crash_file_timeout * SECS_PER_REAL_DAY):
            Crash_delete_file(name)
            filetype = (
                "crash" if h.rentcode == RENT_CRASH else "forced rent" if h.rentcode == RENT_FORCED else "idlesave"
            )
            mud_log("    Deleting {}'s {} file.", name, filetype)
            return True
        # Must retrieve rented items w/in 30 days
    elif h.rentcode == RENT_RENTED and h.timed < game_now(g) - (csd.rent_file_timeout * SECS_PER_REAL_DAY):
        Crash_delete_file(name)
        mud_log("    Deleting {}'s rent file.", name)
        return True
    return False


def update_obj_file(g: GameWorld) -> None:
    for i in range(g.top_of_p_table + 1):
        if g.player_table[i].name:
            Crash_clean_file(g, g.player_table[i].name)


def Crash_save(g: GameWorld, obj: obj_data | None, out: text_writer, location: int) -> None:
    """Saves obj after what it contains, taking their weight off the containers until Crash_restore_weight()."""
    if obj is None:
        return
    Crash_save_list(g, obj_get_contains(obj), out, min(0, location) - 1)
    write_object_record(g, out, obj, location)
    tmp = obj_get_in_obj(obj)
    while tmp is not None:
        obj_set_weight(tmp, obj_get_weight(tmp) - obj_get_weight(obj))
        tmp = obj_get_in_obj(tmp)


def Crash_save_list(g: GameWorld, list_: id_list, out: text_writer, location: int) -> None:
    """The objects of list_, oldest first, as the files have always had them."""
    for id_ in list_.ids_oldest_first():
        Crash_save(g, obj_by_id(g, id_), out, location)


def Crash_restore_weight(g: GameWorld, obj: obj_data | None) -> None:
    if obj is not None:
        Crash_restore_weight_list(g, obj_get_contains(obj))
        outer = obj_get_in_obj(obj)
        if outer is not None:
            obj_set_weight(outer, obj_get_weight(outer) + obj_get_weight(obj))


def Crash_restore_weight_list(g: GameWorld, list_: id_list) -> None:
    for id_ in list_.ids():
        Crash_restore_weight(g, obj_by_id(g, id_))


def Crash_crashsave(g: GameWorld, ch: char_data) -> None:
    if char_is_npc(ch):
        return
    if Crash_write_safe_file(g, ch, RENT_CRASH, 0, "crashsave"):
        char_plr_set(ch, player_flag.crash, False)


def Crash_load(g: GameWorld, ch: char_data) -> int:
    """Loads ch's objects from their rent file (or its backup, if it can't be read): 1 if they have none, -1 if
    neither could be read, else whether they should be charged for them (0) or not (1)."""
    path = player_path(NEW_OBJ_FILES, char_get_name(ch))
    if path is None:
        return 1
    backup = path + ".bak"

    try:
        file = text_reader.open(path)
    except load_error:
        pass
    else:
        return Crash_load_file(g, ch, file)

    if not os.path.exists(path) and not os.path.exists(backup):
        return 1  # never had any, or lost them all and saved that

    mud_log("SYSERR: READING OBJECT FILE {} (5): {}", path, why_unreadable(path))
    send_to_char(
        g,
        ch,
        "\r\n********************* NOTICE *********************\r\nThere was a problem loading your objects from "
        "disk.\r\nTrying your backup object file.\r\n",
    )

    try:
        file = text_reader.open(backup)
    except load_error:
        pass
    else:
        mudlog(
            g,
            LOG_NRM,
            max(ADMLVL_IMMORT, char_get_invis_level(g, ch)),
            True,
            "{} loading backup object file {}.",
            char_get_name(ch),
            backup,
        )
        return Crash_load_file(g, ch, file)

    mud_log(
        "SYSERR: {}:{:d}: fopen backup object file failed for {}: {}",
        "objsave.cpp",
        0,
        backup,
        why_unreadable(backup),
    )
    mudlog(
        g,
        LOG_NRM,
        max(ADMLVL_IMMORT, char_get_invis_level(g, ch)),
        True,
        "{} entering game with no equipment. Loading backup failed.",
        char_get_name(ch),
    )
    send_to_char(
        g,
        ch,
        "\r\n********************* NOTICE *********************\r\nThere was a problem loading your objects from "
        "backup.\r\nContact staff for assistance.\r\n",
    )
    return -1


_RENT_MESSAGES = {
    RENT_RENTED: (LOG_NRM, "{} un-renting and entering game."),
    RENT_CRASH: (LOG_NRM, "{} retrieving crash-saved items and entering game."),
    RENT_CRYO: (LOG_NRM, "{} un-cryo'ing and entering game."),
    RENT_FORCED: (LOG_NRM, "{} retrieving force-saved items and entering game."),
    RENT_TIMEDOUT: (LOG_NRM, "{} retrieving force-saved items and entering game."),
}


def Crash_load_file(g: GameWorld, ch: char_data, file: text_reader) -> int:
    in_ = line_cursor(file)
    in_.next()
    orig_rent_code = read_rent_header(in_.line, 0).rentcode

    if orig_rent_code in (RENT_RENTED, RENT_TIMEDOUT):
        save_char(g, ch)
    level, message = _RENT_MESSAGES.get(
        orig_rent_code, (LOG_BRF, "WARNING: {} entering game with undefined rent code.")
    )
    mudlog(g, level, max(ADMLVL_IMMORT, char_get_invis_level(g, ch)), True, message, char_get_name(ch))

    if not in_.eof:
        in_.next()

    # quirk: objects still waiting for a container that never came at the end of the file are lost
    rows = bag_rows(g, ch, None)
    num_objs = 0

    def loaded(temp: obj_data, locate: int) -> None:
        nonlocal num_objs
        num_objs += 1
        check_unique_id(g, temp)
        add_unique_id(g, temp)
        if obj_get_type_flag(temp) == ITEM_DRINKCON:
            name_from_drinkcon(g, temp)
            if obj_get_value(temp, 1) != 0:
                name_to_drinkcon(g, temp, obj_get_value(temp, 2))
        if obj_get_vnum(g, temp) in (obj_vnum(20099), obj_vnum(20098)) and temp.extra_flags.test(
            extra_flag.unbreakable
        ):
            temp.extra_flags.set(extra_flag.unbreakable, False)
        auto_equip(g, ch, temp, locate)
        rows.place(temp, locate)

    try:
        read_object_records(g, in_, record_kind.rent, loaded)
    except load_error as e:
        mud_log("SYSERR: {}", e.text())
        return False

    # Little hoarding check. -gg 3/1/98
    mudlog(
        g,
        LOG_NRM,
        max(ADMLVL_IMMORT, char_get_invis_level(g, ch)),
        True,
        "{} (level {:d}) has {:d} objects (max {:d}).",
        char_get_name(ch),
        char_get_level(ch),
        num_objs,
        g.config_info.csd.max_obj_save,
    )

    return orig_rent_code not in (RENT_RENTED, RENT_CRYO)


def _Crash_is_unrentable(obj: obj_data | None) -> bool:
    if obj is None:
        return False
    return (
        obj_extra_flagged(obj, extra_flag.norent)
        or obj.cost_per_day < 0
        or (raw_or_none(obj.item_number) <= -1 and not obj_extra_flagged(obj, extra_flag.unique_save))
    )


def _Crash_extract_from(g: GameWorld, ids: list[int], unrentable_only: bool) -> None:
    """The objects of ids, each after what it contains and after the later ones, as the C++'s recursion along the list
    does: every one's contents first, in order, then the objects from the last back (all, or the unrentable)."""
    from dbat.entities.extract import extract_obj

    objs: list[obj_data | None] = []
    for id_ in ids:
        obj = obj_by_id(g, id_)
        if obj is not None:
            _Crash_extract_from(g, obj.contains.ids(), unrentable_only)
        objs.append(obj)
    for obj in reversed(objs):
        if obj is not None and (not unrentable_only or _Crash_is_unrentable(obj)):
            extract_obj(g, obj)


def _Crash_extract_objs(g: GameWorld, obj: obj_data | None) -> None:
    """Extracts obj after what it contains."""
    from dbat.entities.extract import extract_obj

    if obj is not None:
        _Crash_extract_from(g, obj.contains.ids(), False)
        extract_obj(g, obj)


def _Crash_extract_norents(g: GameWorld, obj: obj_data | None) -> None:
    from dbat.entities.extract import extract_obj

    if obj is not None:
        _Crash_extract_from(g, obj.contains.ids(), True)
        if _Crash_is_unrentable(obj):
            extract_obj(g, obj)


def _Crash_extract_norent_eq(g: GameWorld, ch: char_data) -> None:
    from dbat.entities.relocate import obj_to_char, unequip_char

    for j in range(NUM_WEARS):
        worn = ch.equipment[j]
        if worn is None:
            continue
        if _Crash_is_unrentable(worn):
            obj_to_char(g, unequip_char(g, ch, j), ch)
        else:
            _Crash_extract_norents(g, worn)


def Crash_rentsave(g: GameWorld, ch: char_data, cost: int) -> None:
    """ch's things saved as they rent (or quit), the unrentable thrown away first, and then all taken from the game."""
    if char_is_npc(ch):
        return
    _Crash_extract_norent_eq(g, ch)
    _Crash_extract_from(g, ch.carrying.ids(), True)
    if not Crash_write_safe_file(g, ch, RENT_RENTED, cost, "rentsave"):
        return
    for j in range(NUM_WEARS):
        if ch.equipment[j] is not None:
            _Crash_extract_objs(g, ch.equipment[j])
    _Crash_extract_from(g, ch.carrying.ids(), False)


def Crash_listrent(g: GameWorld, ch: char_data, name: str) -> None:
    """What name's rent file holds (show rent): its kind, then each object and what it costs."""
    from dbat.entities.extract import extract_obj

    file, path = open_rent_file(name, "", 0)
    if file is None:
        send_to_char(g, ch, "{} has no rent file.\r\n", name)
        return
    send_to_char(g, ch, "{}\r\n", path or "")

    lines = line_cursor(file)
    lines.next()
    code = read_rent_header(lines.line, -1).rentcode
    if code == RENT_RENTED:
        send_to_char(g, ch, "Rent\r\n")
    elif code == RENT_CRASH:
        send_to_char(g, ch, "Crash\r\n")
    elif code == RENT_CRYO:
        send_to_char(g, ch, "Cryo\r\n")
    elif code in (RENT_TIMEDOUT, RENT_FORCED):
        send_to_char(g, ch, "TimedOut\r\n")
    else:
        send_to_char(g, ch, "Undef\r\n")

    # quirk: the last line is looked at twice, as while (!feof()) read it
    buf = ""
    nr = 0
    t = [0] * 5
    while not lines.eof:
        lines.next()
        if not lines.line.startswith("#"):
            continue
        nr = fields(lines.line[1:]).number(nr)
        if nr != -1:
            if obj_proto_of(g, obj_vnum(nr)) is not None:
                obj = nn(read_object(g, obj_vnum(nr)))
                buf += str_format(
                    "[{:>5d}] ({:>5d}au) {:<20}\r\n", nr, obj_get_cost_per_day(obj), obj_get_short_description(obj)
                )
                extract_obj(g, obj)
            else:
                buf += str_format("[-----] NONEXISTANT OBJECT #{:d}\r\n", nr)
            continue
        # a unique item: past its values and XAP lines, its name, its short description kept, its long and action
        # descriptions, then the line whose fifth number is shown as its cost (quirk: it is a wear flags word)
        lines.next()
        lines.next()
        strings: list[str] = []
        try:
            for _ in range(4):
                strings.append(lines.string("a listed rent file's object"))
        except load_error as e:
            mud_log("SYSERR: {}", e.text())
            break
        lines.next()
        f = fields(lines.line)
        for i in range(5):
            v = f.number(t[i])
            if f.count != i + 1:
                break
            t[i] = v
        buf += str_format("[{:>5d}] ({:>5d}au) {:<20}\r\n", nr, t[4], strings[1] or "(null)")
    send_to_char(g, ch, buf)


def Crash_save_all(g: GameWorld) -> None:
    """(The receptionist's) Everyone playing whose things changed has them, and themselves, saved."""
    from dbat.entities.iterate import each_desc

    for d in each_desc(g):
        if d.connected == CON_PLAYING and not char_is_npc(nn(d.character)):
            ch = nn(d.character)
            if char_plr_flagged(ch, player_flag.crash):
                Crash_crashsave(g, ch)
                save_char(g, ch)
                char_plr_set(ch, player_flag.crash, False)
