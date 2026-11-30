"""Generic OLC library, objects, as libs/dbat/src/olc/genobj.cpp: putting an edited object prototype into the world
(and into every copy of it in the game), and deleting one. (Saving them is db/world/objects.py's.)"""

# ruff: noqa: SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import NO_ARG, SL_OBJ, SL_SHP, SL_ZON
from dbat.entities import Object, ObjectPrototype
from dbat.entities.accessors import (
    obj_get_sitting,
    obj_get_target,
    obj_get_user,
    obj_set_sitting,
    obj_set_target,
    obj_set_user,
    shop_get_vnum,
    shop_products,
)
from dbat.entities.extract import extract_obj, free_extracted_objects
from dbat.entities.iterate import each_obj, first_obj, obj_contents
from dbat.entities.objects import obj_assign, obj_get_vnum, obj_proto_of
from dbat.entities.relocate import obj_from_obj, obj_to_char, obj_to_obj, obj_to_room, obj_weight_changed
from dbat.entities.zone_utils import zone_get_cmd
from dbat.olc.genolc import add_to_save_list
from dbat.olc.genzon import find_zone_by_thing
from dbat.structs import Char, GameWorld, obj_vnum
from dbat.util.asserts import nn
from dbat.util.log import mud_log
from dbat.vnum import raw_or_none

__all__ = ["add_object", "copy_object", "delete_object"]


def copy_object(g: GameWorld, to: Object | ObjectPrototype, frm: Object | ObjectPrototype) -> bool:
    """*to = *from (strings and extra descriptions included). Into a prototype goes the template part; from one, an
    object gets the template and a fresh object's own fields, as the prototype's were; object to object, all."""
    if isinstance(to, ObjectPrototype):
        to.copy_template(frm)
    elif isinstance(frm, ObjectPrototype):
        to.from_prototype(frm)
    else:
        obj_assign(to, frm)
    return True


def add_object(g: GameWorld, newobj: Object, ovnum: obj_vnum) -> obj_vnum | None:
    rznum = nn(find_zone_by_thing(g, ovnum.value))
    # Write object to internal tables.
    newobj.item_number = ovnum if obj_proto_of(g, ovnum) is not None else None
    if newobj.item_number is not None:
        free_extracted_objects(g, ovnum)  # they share the trigger list copy_object() replaces
        proto = nn(obj_proto_of(g, newobj.item_number))
        copy_object(g, proto, newobj)
        _update_objects(g, proto)
        add_to_save_list(g, rznum.number, SL_OBJ)
        return newobj.item_number

    g.object_prototypes.emplace(ovnum)
    found = _index_object(g, newobj, ovnum, ovnum)
    add_to_save_list(g, rznum.number, SL_OBJ)
    return found


def _update_objects(g: GameWorld, refobj: ObjectPrototype) -> int:
    """Fix all existing objects to have these values: every object in the game made from this prototype is replaced
    with the new one, keeping where it is, who uses it, its identity and its script."""
    count = 0
    for obj in list(each_obj(g)):
        if obj.item_number != refobj.item_number:
            continue
        count += 1
        # Update the existing object but save a copy for private information.
        swap = Object(g)
        obj_assign(swap, obj)
        obj.from_prototype(refobj)
        # Copy game-time dependent variables over.
        obj.in_room = swap.in_room
        obj.carried_by = swap.carried_by
        obj.worn_by = swap.worn_by
        obj.worn_on = swap.worn_on
        obj.in_obj = swap.in_obj
        obj.contains = swap.contains
        obj_set_sitting(obj, obj_get_sitting(g, swap))
        obj_set_user(obj, obj_get_user(g, swap))
        obj_set_target(obj, obj_get_target(g, swap))
        # This copy keeps its identity: scripts and the registry find it by id.
        obj.id = swap.id
        obj.script = swap.script
        # What it holds still counts towards its weight, and whoever carries it needs to know the change.
        contents = sum(inner.weight for inner in obj_contents(g, obj))
        obj.weight = obj.weight + contents
        obj_weight_changed(g, obj, obj.weight - swap.weight)
    return count


def _index_object(g: GameWorld, obj: Object, ovnum: obj_vnum, ornum: obj_vnum) -> obj_vnum | None:
    proto = obj_proto_of(g, ornum)
    if ovnum.value < 0 or proto is None:
        return None
    obj.item_number = ornum  # its vnum (ovnum is ornum: add_object() passes the one number twice)
    proto.number = 0
    proto.func = None
    copy_object(g, proto, obj)  # copy_object_preserve(); a prototype is nowhere, having no place at all
    return ornum


def _first_object_of_proto(g: GameWorld, proto: ObjectPrototype) -> Object | None:
    return next((obj for obj in each_obj(g) if obj.item_number == proto.item_number), None)


def delete_object(g: GameWorld, vnum: obj_vnum | None) -> obj_vnum | None:
    obj = obj_proto_of(g, vnum) if vnum is not None else None
    if vnum is None or obj is None:
        return None
    rnum = vnum
    zrnum = nn(find_zone_by_thing(g, raw_or_none(obj_get_vnum(g, obj))))
    add_to_save_list(g, zrnum.number, SL_OBJ)
    # This is something you might want to read about in the logs.
    mud_log(
        "GenOLC: delete_object: Deleting object #{:d} ({}).", raw_or_none(obj_get_vnum(g, obj)), obj.short_description
    )

    # extract_obj() may free more than tmp, so start again from the top each time.
    while (tmp := _first_object_of_proto(g, obj)) is not None:
        # extract_obj() will just axe contents.
        while tmp.contains:
            content = nn(first_obj(g, tmp.contains))
            obj_from_obj(g, content)
            if tmp.in_room is not None:
                obj_to_room(g, content, tmp.in_room)
            elif tmp.carried_by is not None:
                obj_to_char(g, content, tmp.carried_by)
            elif tmp.worn_by is not None:
                obj_to_char(g, content, tmp.worn_by)
            elif tmp.in_obj is not None:
                obj_to_obj(g, content, tmp.in_obj)
            else:
                extract_obj(g, content)  # tmp is nowhere, so there's nowhere to put it
        # Remove from g.objects, etc. - handles weight changes, and similar.
        extract_obj(g, tmp)

    # No copy is left to share these, now that they have all been extracted and freed.
    free_extracted_objects(g, rnum)
    obj.proto_script.clear()

    # Shops stop producing it.
    for shop in g.shops.all():
        products = shop_products(shop)
        before = len(products)
        products[:] = [p for p in products if p != rnum]
        if len(products) != before:
            zone = find_zone_by_thing(g, shop_get_vnum(shop).value)
            if zone is not None:
                add_to_save_list(g, zone.number, SL_SHP)

    # Zone commands that load it are turned into comments.
    star = Char.of("*")
    for zone in g.zones.all():
        changed = False
        cmd_no = 0
        while (c := chr((cmd := zone_get_cmd(g, zone, cmd_no)).command.code)) != "S":
            if c == "P":  # the object put, or what it's put in
                if obj_vnum(cmd.arg1) == rnum or obj_vnum(cmd.arg3) == rnum:
                    cmd.command = star
                    if obj_vnum(cmd.arg1) == rnum:
                        cmd.arg1 = NO_ARG
                    if obj_vnum(cmd.arg3) == rnum:
                        cmd.arg3 = NO_ARG
                    changed = True
            elif c in "OGE":
                if obj_vnum(cmd.arg1) == rnum:
                    cmd.command = star
                    cmd.arg1 = NO_ARG
                    changed = True
            elif c == "R":
                if obj_vnum(cmd.arg2) == rnum:
                    cmd.command = star
                    cmd.arg2 = NO_ARG
                    changed = True
            if changed:
                add_to_save_list(g, zone.number, SL_ZON)
            cmd_no += 1
    g.object_prototypes.take(rnum)
    return rnum
