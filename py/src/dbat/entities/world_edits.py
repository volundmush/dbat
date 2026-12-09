"""What the builders' editors change in the world, as GameWorld methods (PYTHON_PORT.md §8.14, §8.16): which zones'
files are unsaved, and adding and deleting rooms, prototypes, shops, guilds and zones. (Once libs/dbat/src/olc/
genolc.cpp, genwld.cpp, genobj.cpp, genmob.cpp, genshp.cpp, gengld.cpp and genzon.cpp.)

GameWorld (dbat.structs) inherits this; self is the world, which pyright allows only with reportGeneralTypeIssues off
here."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from typing import TYPE_CHECKING

from dbat.consts import AEDIT_PERMISSION, HEDIT_PERMISSION, SaveKind
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum, obj_vnum, raw_or_none, room_vnum, zone_vnum

if TYPE_CHECKING:
    from dbat.entities import Character, Guild, MobTemplate, ObjectPrototype, Room, Shop, Zone
    from dbat.structs import GameWorld
lazy from dbat.consts import NO_ARG, AdminLevel, Direction, LogLevel, ZoneFlag
lazy from dbat.entities import Object
lazy from dbat.entities.extract import free_extracted_objects
lazy from dbat.entities.objects import obj_assign
lazy from dbat.entities.relocate import char_to_room, obj_to_room
lazy from dbat.olc.cedit import save_config
lazy from dbat.olc.editor import text_or_undefined
lazy from dbat.storage.world import (
    create_zone_files,
    save_guilds,
    save_mobiles,
    save_objects,
    save_rooms,
    save_shops,
    save_zone,
)
lazy from dbat.structs import SaveListEntry
lazy from dbat.util.asserts import nn
lazy from dbat.util.formatting import Char
lazy from dbat.util.log import mudlog

__all__ = ["WorldEdits"]

type _Saver = Callable[[GameWorld, Zone | None], bool]


def _save_kinds() -> dict[SaveKind, tuple[_Saver | None, str]]:
    """Each kind of save: what writes it, if anything can from here, and what it's called."""
    return {
        SaveKind.MOB: (save_mobiles, "mobile"),
        SaveKind.OBJ: (save_objects, "object"),
        SaveKind.SHP: (save_shops, "shop"),
        SaveKind.WLD: (save_rooms, "room"),
        SaveKind.ZON: (save_zone, "zone"),
        SaveKind.CFG: (save_config, "config"),
        SaveKind.GLD: (save_guilds, "guild"),
        SaveKind.ACT: (None, "social"),
        SaveKind.HLP: (None, "help"),
    }


class WorldEdits:
    __slots__ = ()

    # ---- the unsaved files: (zone, kind) pairs in g.save_list, oldest first ----

    def _unsaved_entry(self: GameWorld, zone: zone_vnum | None, kind: SaveKind) -> SaveListEntry | None:
        return next((item for item in self.save_list if item.zone == zone and item.type == kind), None)

    def is_unsaved(self: GameWorld, zone: zone_vnum | None, kind: SaveKind) -> bool:
        return self._unsaved_entry(zone, kind) is not None

    def mark_unsaved(self: GameWorld, zone: zone_vnum | None, kind: SaveKind) -> bool:
        """zone's files of kind listed as needing a save; False if they couldn't be (or already were)."""
        if kind == SaveKind.CFG:
            return False
        if (zone is None or self.zone(zone) is None) and zone != AEDIT_PERMISSION and zone != HEDIT_PERMISSION:
            mud_log("SYSERR: add_to_save_list: Invalid zone number passed. ({:d})", raw_or_none(zone))
            return False
        if self.is_unsaved(zone, kind):
            return False
        self.save_list.append(SaveListEntry(zone=nn(zone), type=kind))  # has one: checked above
        return True

    def mark_saved(self: GameWorld, zone: zone_vnum | None, kind: SaveKind) -> bool:
        """zone's files of kind taken off the list; False (logged) if they weren't on it."""
        item = self._unsaved_entry(zone, kind)
        if item is None:
            mud_log("SYSERR: remove_from_save_list: Saved item not found. ({:d}/{:d})", raw_or_none(zone), kind.id)
            return False
        self.save_list.remove(item)
        return True

    def save_all(self: GameWorld) -> bool:
        """Writes out everything listed as unsaved. Original use: to be called at shutdown time."""
        kinds = _save_kinds()
        # each save takes its zone and kind off the list, newest first
        while self.save_list:
            item = self.save_list[-1]
            if item.type is SaveKind.ACT:
                mud_log("Actions not saved - can not autosave. Use 'aedit save'.")
                self.save_list.pop()  # it can't be saved from here
            elif item.type is SaveKind.HLP:
                mud_log("Help not saved - can not autosave. Use 'hedit save'.")
                self.save_list.pop()
            elif not nn(kinds[item.type][0])(self, self.zone(item.zone)):
                self.save_list.pop()  # Fatal error, skip this one.
        return True

    def show_unsaved(self: GameWorld, ch: Character) -> None:
        """The olc command: what needs saving, newest first"""
        if not self.save_list:
            ch.send("All world files are up to date.\r\n")
            return
        ch.send("The following files need saving:\r\n")
        kinds = _save_kinds()
        for item in reversed(self.save_list):
            if item.type != SaveKind.CFG:
                ch.send(" - {} data for zone {:d}.\r\n", kinds[item.type][1], item.zone)
            else:
                ch.send(" - Game configuration data.\r\n")

    # ---- rooms ----

    def put_room(self: GameWorld, room: Room) -> room_vnum | None:
        """The room put into the world: over the one with its number, which keeps who and what is in it, or as a new
        one."""
        vnum = room.number
        slot = self.room(vnum)
        if slot is not None:
            slot.scripts.extract()
            people, contents = slot.people, slot.contents
            # copy_room(): Don't put people and objects in two locations.
            slot.exits = {}
            _assign_room(slot, room)
            room.people.clear()
            room.contents.clear()
            slot.people = people
            slot.contents = contents
            self.mark_unsaved(nn(room.zone).number, SaveKind.WLD)
            mud_log("GenOLC: add_room: Updated existing room #{:d}.", vnum)
            return vnum

        slot = self.rooms.emplace(vnum)
        _assign_room(slot, room)
        mud_log("GenOLC: add_room: Added room {:d}.", vnum)
        self.mark_unsaved(nn(room.zone).number, SaveKind.WLD)
        return vnum

    def delete_room(self: GameWorld, vnum: room_vnum) -> bool:
        room = self.room(vnum)
        if vnum <= room_vnum(0) or room is None:  # Can't delete void yet.
            return False

        # Everyone with nowhere else to go ends up here.
        if vnum == self.r_mortal_start_room or vnum == self.config_info.room_nums.mortal_start_room:
            mud_log("GenOLC: delete_room: Refusing to delete the mortal start room, #{:d}.", vnum)
            return False

        self.mark_unsaved(nn(room.zone).number, SaveKind.WLD)
        # This is something you might want to read about in the logs.
        mud_log("GenOLC: delete_room: Deleting room #{:d} ({}).", vnum, room.name)

        if self.r_immort_start_room == vnum:
            mud_log("WARNING: GenOLC: delete_room: Deleting immortal start room!")
            self.r_immort_start_room = room_vnum(0)  # The Void
        if self.r_frozen_start_room == vnum:
            mud_log("WARNING: GenOLC: delete_room: Deleting frozen start room!")
            self.r_frozen_start_room = room_vnum(0)  # The Void

        # Dump the contents of this room into the Void. We could also just extract the people, mobs, and objects here.
        for obj in list(self.room_contents(vnum)):
            obj.leave()
            obj_to_room(obj, room_vnum(0))
        for ppl in list(self.room_people(vnum)):
            ppl.leave()
            char_to_room(ppl, room_vnum(0))

        room.exits = {}
        room.scripts.extract()
        room.proto_script.clear()

        # Exits to this room go nowhere, or are removed if they had nothing to show.
        for other in self.rooms.all():
            for j in Direction:
                e = other.exit(j)
                if e is None or e.to_room != vnum:
                    continue
                if not e.keyword and not e.general_description:
                    other.set_exit(j, None)  # no description, remove exit completely
                else:
                    e.to_room = None  # description is set, just point to nowhere

        # Cancel the zone commands that used this room.
        for zone in self.zones.all():
            j = 0
            while (c := chr((cmd := zone.cmd[j]).command.code)) != "S":
                if c in "MOTV":
                    if room_vnum(cmd.arg3) == vnum:
                        cmd.command = Char.of("*")  # Cancel command.
                elif c in "DR":
                    if room_vnum(cmd.arg1) == vnum:
                        cmd.command = Char.of("*")  # Cancel command.
                elif c not in "GPE*":
                    mudlog(self, LogLevel.BRIEF, AdminLevel.GOD, True,
                           "SYSERR: GenOLC: delete_room: Unknown zone entry found!")  # fmt: skip
                j += 1

        # Remove this room from all shop lists.
        for shop in self.shops.all():
            rooms = shop.in_room
            for k in range(len(rooms)):
                if rooms[k] == vnum:
                    rooms[k] = room_vnum(0)  # set to the void

        self.rooms.take(vnum)
        return True

    # ---- object prototypes ----

    def put_object_prototype(self: GameWorld, newobj: Object, ovnum: obj_vnum) -> obj_vnum | None:
        """The edited object as prototype ovnum: over the one there (and every copy of it in the game), or new."""
        rznum = nn(self.zone_holding(ovnum.value))
        newobj.item_number = ovnum if self.obj_proto(ovnum) is not None else None
        if newobj.item_number is not None:
            free_extracted_objects(self, ovnum)  # they share the trigger list copy_template() replaces
            proto = nn(self.obj_proto(newobj.item_number))
            proto.copy_template(newobj)
            self._update_objects(proto)
            self.mark_unsaved(rznum.number, SaveKind.OBJ)
            return newobj.item_number

        proto = self.object_prototypes.emplace(ovnum)
        newobj.item_number = ovnum
        proto.number = 0
        proto.func = None
        proto.copy_template(newobj)  # a prototype is nowhere, having no place at all
        self.mark_unsaved(rznum.number, SaveKind.OBJ)
        return ovnum

    def _update_objects(self: GameWorld, refobj: ObjectPrototype) -> None:
        """Every object in the game made from this prototype is replaced with the new one, keeping where it is, who
        uses it, its identity and its script."""
        for obj in list(self.each_object()):
            if obj.item_number != refobj.item_number:
                continue
            # Update the existing object but save a copy for private information.
            swap = Object(self)
            obj_assign(swap, obj)
            obj.from_prototype(refobj)
            # Copy game-time dependent variables over.
            obj.in_room = swap.in_room
            obj.carried_by = swap.carried_by
            obj.worn_by = swap.worn_by
            obj.worn_on = swap.worn_on
            obj.in_obj = swap.in_obj
            obj.contains = swap.contains
            obj.sitting = swap.sitting
            obj.user = swap.user
            obj.target = swap.target
            # This copy keeps its identity: scripts and the registry find it by id.
            obj.id = swap.id
            obj.script = swap.script
            # What it holds still counts towards its weight, and whoever carries it needs to know the change.
            contents = sum(inner.weight for inner in obj.inventory)
            obj.weight = obj.weight + contents
            obj.weight_changed(obj.weight - swap.weight)

    def delete_object_prototype(self: GameWorld, vnum: obj_vnum | None) -> obj_vnum | None:
        obj = self.obj_proto(vnum) if vnum is not None else None
        if vnum is None or obj is None:
            return None
        rnum = vnum
        zrnum = nn(self.zone_holding(raw_or_none(obj.item_number)))
        self.mark_unsaved(zrnum.number, SaveKind.OBJ)
        # This is something you might want to read about in the logs.
        mud_log("GenOLC: delete_object: Deleting object #{:d} ({}).", raw_or_none(obj.item_number),
                obj.short_description)  # fmt: skip

        # extract_obj() may free more than one, so start again from the top each time.
        while (tmp := next((o for o in self.each_object() if o.item_number == obj.item_number), None)) is not None:
            # extract_obj() will just axe contents.
            while tmp.contains:
                content = nn(tmp.inventory.first())
                content.leave()
                if tmp.in_room is not None:
                    obj_to_room(content, tmp.in_room)
                elif tmp.carried_by is not None:
                    tmp.carried_by.inventory.add(content)
                elif tmp.worn_by is not None:
                    tmp.worn_by.inventory.add(content)
                elif tmp.in_obj is not None:
                    tmp.in_obj.inventory.add(content)
                else:
                    content.extract()  # tmp is nowhere, so there's nowhere to put it
            # Remove from g.objects, etc. - handles weight changes, and similar.
            tmp.extract()

        # No copy is left to share these, now that they have all been extracted and freed.
        free_extracted_objects(self, rnum)
        obj.proto_script.clear()

        # Shops stop producing it.
        for shop in self.shops.all():
            products = shop.producing
            before = len(products)
            products[:] = [p for p in products if p != rnum]
            if len(products) != before:
                zone = self.zone_holding(shop.vnum.value)
                if zone is not None:
                    self.mark_unsaved(zone.number, SaveKind.SHP)

        # Zone commands that load it are turned into comments.
        star = Char.of("*")
        for zone in self.zones.all():
            changed = False
            cmd_no = 0
            while (c := chr((cmd := zone.cmd[cmd_no]).command.code)) != "S":
                if c == "P" and (obj_vnum(cmd.arg1) == rnum or obj_vnum(cmd.arg3) == rnum):
                    # the object put, or what it's put in
                    cmd.command = star
                    if obj_vnum(cmd.arg1) == rnum:
                        cmd.arg1 = NO_ARG
                    if obj_vnum(cmd.arg3) == rnum:
                        cmd.arg3 = NO_ARG
                    changed = True
                elif c in "OGE" and obj_vnum(cmd.arg1) == rnum:
                    cmd.command = star
                    cmd.arg1 = NO_ARG
                    changed = True
                elif c == "R" and obj_vnum(cmd.arg2) == rnum:
                    cmd.command = star
                    cmd.arg2 = NO_ARG
                    changed = True
                if changed:
                    self.mark_unsaved(zone.number, SaveKind.ZON)
                cmd_no += 1
        self.object_prototypes.take(rnum)
        return rnum

    # ---- mob prototypes ----

    def put_mob_prototype(self: GameWorld, mob: Character, vnum: mob_vnum) -> mob_vnum:
        """The edited mobile as prototype vnum: over the one there (its strings given to every copy in the game), or
        new."""
        proto = self.mob_proto(vnum)
        if proto is not None:
            mob.check_strings()
            proto.copy_template(mob)
            proto.nr = vnum  # medit's copy option can bring another mob's number
            # Now give all existing mobiles its strings.
            for live_mob in self.each_character():
                if vnum == live_mob.nr:
                    _update_mobile_strings(live_mob, proto)
            self.mark_unsaved(nn(self.zone_holding(vnum.value)).number, SaveKind.MOB)
            mud_log("GenOLC: add_mobile: Updated existing mobile #{:d}.", vnum)
            return vnum

        proto = self.mob_prototypes.emplace(vnum)
        proto.copy_template(mob)
        proto.nr = vnum
        proto.number = 0
        proto.func = None
        mud_log("GenOLC: add_mobile: Added mobile {:d} at index #{:d}.", vnum, vnum)
        self.mark_unsaved(nn(self.zone_holding(vnum.value)).number, SaveKind.MOB)
        return vnum

    def delete_mob_prototype(self: GameWorld, asked: mob_vnum | None) -> mob_vnum | None:
        if self.mob_proto(asked) is None:
            mud_log("SYSERR: GenOLC: delete_mobile: Invalid rnum {:d}.", raw_or_none(asked))
            return None
        vnum = nn(asked)
        for ch in list(self.each_character()):
            if ch.mob_vnum() == vnum:
                ch.extract()
        self.mark_unsaved(nn(self.zone_holding(vnum.value)).number, SaveKind.MOB)

        # Update zone table.
        star = Char.of("*")
        for zone in self.zones.all():
            changed = False
            cmd_no = 0
            while chr((cmd := zone.cmd[cmd_no]).command.code) != "S":
                if chr(cmd.command.code) == "M" and mob_vnum(cmd.arg1) == vnum:
                    cmd.command = star
                    cmd.arg1 = NO_ARG
                    changed = True
                cmd_no += 1
            if changed:
                self.mark_unsaved(zone.number, SaveKind.ZON)

        last_saved_zone: zone_vnum | None = None
        # Shops keep their shop, to be given another keeper.
        for shop in self.shops.all():
            zvnum = nn(self.zone_holding(shop.vnum.value)).number
            if shop.keeper == vnum:
                shop.keeper = None
                if zvnum != last_saved_zone:
                    self.mark_unsaved(zvnum, SaveKind.SHP)
                    last_saved_zone = zvnum

        last_saved_zone = None
        # Update guild masters
        for guild in self.guilds.all():
            if guild.gm == vnum:
                guild.gm = None
                zvnum = nn(self.zone_holding(guild.vnum.value)).number
                if zvnum != last_saved_zone:
                    self.mark_unsaved(zvnum, SaveKind.GLD)
                    last_saved_zone = zvnum

        # Copies still being extracted own everything they hold, so the prototype can go now.
        self.mob_prototypes.take(vnum)
        return vnum

    # ---- shops, guilds and zones ----

    def put_shop(self: GameWorld, edited: Shop) -> Shop:
        """The edited shop put into the world, over the one with its number or as a new one."""
        zone = self.zone_holding(edited.vnum.value)
        shop = self.shop(edited.vnum)
        if shop is None:  # Otherwise the shop already exists: just update it.
            shop = self.shops.emplace(edited.vnum)
        shop.copy_from(edited)
        if zone is not None:
            self.mark_unsaved(zone.number, SaveKind.SHP)
        else:
            mudlog(self, LogLevel.BRIEF, AdminLevel.BUILDER, True, "SYSERR: GenOLC: Cannot determine shop zone.")
        return shop

    def put_guild(self: GameWorld, edited: Guild) -> Guild:
        """The edited guild put into the world, over the one with its number or as a new one."""
        zone = self.zone_holding(edited.vnum.value)
        guild = self.guild(edited.vnum)
        if guild is None:  # otherwise it exists, and is updated
            guild = self.guilds.emplace(edited.vnum)
        guild.copy_from(edited)
        if zone is not None:
            self.mark_unsaved(zone.number, SaveKind.GLD)
        else:
            mudlog(self, LogLevel.BRIEF, AdminLevel.BUILDER, True, "SYSERR: GenOLC: Cannot determine guild zone.")
        return guild

    def create_zone(self: GameWorld, vzone_num: zone_vnum, bottom: room_vnum, top: room_vnum) -> Zone | str:
        """A new zone, its world files and their index entries; or, as a str, why not."""
        if vzone_num.value < 0:
            return "You can't make negative zones.\r\n"
        if bottom > top:
            return "Bottom room cannot be greater than top room.\r\n"
        # New with bpl19, the OLC interface should decide whether to allow overlap before calling this function.
        if vzone_num.value > 1000:
            return "1000 is the highest zone allowed.\r\n"
        # Make sure the zone does not exist.
        room = vzone_num.value * 100  # Old CircleMUD 100-zones.
        for i in self.zones.all():
            if i.bot <= room <= i.top:
                return "A zone already covers that area.\r\n"

        # The zone's world files, empty but for the zone and its first room, and their index entries.
        error = create_zone_files(self, vzone_num, bottom)
        if error is not None:
            return error

        zone = self.zones.emplace(vzone_num)
        zone.name = "New Zone"
        zone.number = vzone_num
        zone.builders = "None"
        zone.bot = bottom.value
        zone.top = top.value
        zone.lifespan = 30
        zone.age = 0
        zone.reset_mode = 2
        zone.zone_flags = ZoneFlag(0)
        zone.min_level = 0
        zone.max_level = AdminLevel.IMPLEMENTOR
        zone.cmd = zone.no_commands()  # No zone commands, just terminate it with an 'S'

        for v in range(bottom.value, top.value + 1):  # rooms already in its range now belong to it
            r = self.room(room_vnum(v))
            if r is not None:
                r.zone = zone

        self.mark_unsaved(zone.number, SaveKind.ZON)
        return zone


def _assign_room(to: Room, frm: Room) -> None:
    """Every field of an editor's room into the one in the world, copied as Room.copy() copies them; an empty name or
    description becomes "undefined"."""
    copied = frm.copy()
    for f in dataclasses.fields(type(to)):
        setattr(to, f.name, getattr(copied, f.name))
    to.description = text_or_undefined(frm.description)
    to.name = text_or_undefined(frm.name)


def _update_mobile_strings(t: Character, f: MobTemplate) -> None:
    if f.name:
        t.name = f.name
    if f.short_descr:
        t.short_descr = f.short_descr
    if f.long_descr:
        t.long_descr = f.long_descr
    if f.description:
        t.description = f.description
