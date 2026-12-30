"""What the builders' editors change in the world, as GameWorld methods (PORT_HISTORY.md §8.14, §8.16): which zones'
files are unsaved, and adding and deleting rooms, prototypes, shops, guilds and zones. (Once libs/dbat/src/olc/
genolc.cpp, genwld.cpp, genobj.cpp, genmob.cpp, genshp.cpp, gengld.cpp and genzon.cpp.)

GameWorld (dbat.structs) inherits this; self is the world, which pyright allows only with reportGeneralTypeIssues off
here."""

# pyright: reportGeneralTypeIssues=false

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Collection
from typing import TYPE_CHECKING

from dbat.consts import AEDIT_PERMISSION, HEDIT_PERMISSION, SaveKind
from dbat.entities.location import NOWHERE
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum, obj_vnum, raw_or_none, room_vnum, vnum_range, zone_vnum

if TYPE_CHECKING:
    from dbat.entities import Character, Guild, MobTemplate, ObjectPrototype, Shop, Zone
    from dbat.entities.resets import Reset
    from dbat.structs import GameWorld
lazy from dbat.consts import AdminLevel, Direction, ZoneFlag
lazy from dbat.entities import Object, Room
lazy from dbat.entities.extract import free_extracted_objects
lazy from dbat.entities.objects import obj_assign
lazy from dbat.entities.resets import (
    GiveObject,
    LoadMob,
    LoadObject,
    PutObject,
    RemoveObject,
    WearObject,
    remove_resets,
)
lazy from dbat.olc.cedit import save_config
lazy from dbat.olc.editor import text_or_undefined
lazy from dbat.storage.world import (
    create_zone_files,
    delete_landing_site,
    save_area,
    save_prototype,
    save_prototypes,
    save_zone,
)
lazy from dbat.structs import SaveListEntry
lazy from dbat.util.asserts import nn

__all__ = ["WorldEdits"]

type _Saver = Callable[[GameWorld, Zone | None], bool]

# What is saved one by one, by its number: it belongs to no zone
PROTOTYPE_SAVES = frozenset({SaveKind.MOB, SaveKind.OBJ, SaveKind.SHP, SaveKind.GLD})


def _save_kinds() -> dict[SaveKind, tuple[_Saver | None, str]]:
    """Each kind of save: what writes a zone's, if anything can from here (a prototype's: save_prototypes()), and
    what it's called."""
    return {
        SaveKind.MOB: (None, "mobile"),
        SaveKind.OBJ: (None, "object"),
        SaveKind.SHP: (None, "shop"),
        SaveKind.WLD: (save_zone, "room"),
        SaveKind.ZON: (save_zone, "zone"),
        SaveKind.CFG: (save_config, "config"),
        SaveKind.GLD: (None, "guild"),
        SaveKind.ACT: (None, "social"),
        SaveKind.HLP: (None, "help"),
    }


class WorldEdits:
    __slots__ = ()

    # ---- what is unsaved, in g.save_list, oldest first: a zone's files of a kind, or one prototype of a kind ----

    def _unsaved_entry(self: GameWorld, zone: zone_vnum | None, kind: SaveKind) -> SaveListEntry | None:
        return next(
            (item for item in self.save_list if item.zone == zone and item.type == kind and item.number is None), None
        )

    def is_unsaved(self: GameWorld, zone: zone_vnum | None, kind: SaveKind) -> bool:
        return self._unsaved_entry(zone, kind) is not None

    def mark_unsaved(self: GameWorld, zone: zone_vnum | None, kind: SaveKind) -> bool:
        """zone's files of kind listed as needing a save; False if they couldn't be (or already were)."""
        assert kind not in PROTOTYPE_SAVES, "a prototype is listed by its number (mark_prototype_unsaved)"
        if kind == SaveKind.CFG:
            return False
        if (zone is None or self.zone(zone) is None) and zone != AEDIT_PERMISSION and zone != HEDIT_PERMISSION:
            mud_log(f"SYSERR: add_to_save_list: Invalid zone number passed. ({raw_or_none(zone)})")
            return False
        if self.is_unsaved(zone, kind):
            return False
        self.save_list.append(SaveListEntry(zone=nn(zone), type=kind))  # has one: checked above
        return True

    def mark_saved(self: GameWorld, zone: zone_vnum | None, kind: SaveKind) -> bool:
        """zone's files of kind taken off the list; False (logged) if they weren't on it."""
        item = self._unsaved_entry(zone, kind)
        if item is None:
            mud_log(f"SYSERR: remove_from_save_list: Saved item not found. ({raw_or_none(zone)}/{kind.id})")
            return False
        self.save_list.remove(item)
        return True

    def unsaved_numbers(self: GameWorld, kind: SaveKind) -> list[int]:
        """The mobs, objects, shops or guilds (by kind) waiting to be saved, oldest first."""
        return [item.number for item in self.save_list if item.type is kind and item.number is not None]

    def mark_prototype_unsaved(self: GameWorld, kind: SaveKind, number: int) -> bool:
        """One mob, object, shop or guild listed as needing a save; False if it already was."""
        assert kind in PROTOTYPE_SAVES
        if number in self.unsaved_numbers(kind):
            return False
        self.save_list.append(SaveListEntry(zone=None, type=kind, number=number))
        return True

    def mark_prototypes_saved(self: GameWorld, kind: SaveKind, numbers: Collection[int]) -> None:
        """Those of a kind taken off the list."""
        self.save_list[:] = [i for i in self.save_list if not (i.type is kind and i.number in numbers)]

    def save_all(self: GameWorld) -> bool:
        """Writes out everything listed as unsaved. Original use: to be called at shutdown time."""
        kinds = _save_kinds()
        # each save takes its zone and kind (or every one of a prototype's kind) off the list, newest first
        while self.save_list:
            item = self.save_list[-1]
            if item.type is SaveKind.ACT:
                mud_log("Actions not saved - can not autosave. Use 'aedit save'.")
                self.save_list.pop()  # it can't be saved from here
            elif item.type is SaveKind.HLP:
                mud_log("Help not saved - can not autosave. Use 'hedit save'.")
                self.save_list.pop()
            elif item.number is not None:
                if not save_prototypes(self, item.type):
                    self.save_list.pop()  # Fatal error, skip this one.
            elif not nn(kinds[item.type][0])(self, self.zone(nn(item.zone))):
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
            if item.number is not None:
                ch.send(f" - {kinds[item.type][1]} {item.number}.\r\n")
            elif item.type != SaveKind.CFG:
                ch.send(f" - {kinds[item.type][1]} data for zone {item.zone}.\r\n")
            else:
                ch.send(" - Game configuration data.\r\n")

    # ---- rooms ----

    def put_room(self: GameWorld, room: Room) -> room_vnum | None:
        """The room put into the world: over the one with its number, which keeps who and what is in it, or as a new
        one; its zone is the one `room` names."""
        vnum = room.number
        zone = nn(room.zone)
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
            if slot.zone is not None and slot.zone is not zone:
                for z in (slot.zone, zone) if slot.resets else ():
                    self.mark_unsaved(z.number, SaveKind.ZON)
                self.mark_unsaved(slot.zone.number, SaveKind.WLD)  # it leaves that one's file
            slot.move_to_zone(zone)
            self.mark_unsaved(zone.number, SaveKind.WLD)
            mud_log(f"GenOLC: add_room: Updated existing room #{vnum}.")
            return vnum

        slot = self.rooms.emplace(vnum)
        _assign_room(slot, room)
        slot.move_to_zone(zone)
        mud_log(f"GenOLC: add_room: Added room {vnum}.")
        self.mark_unsaved(zone.number, SaveKind.WLD)
        return vnum

    def delete_room(self: GameWorld, vnum: room_vnum) -> bool:
        room = self.room(vnum)
        if vnum <= room_vnum(0) or room is None:  # Can't delete void yet.
            return False

        # Everyone with nowhere else to go ends up here.
        here = self.at(vnum)
        if here in (self.r_mortal_start_room, self.config_info.room_nums.mortal_start_room):
            mud_log(f"GenOLC: delete_room: Refusing to delete the mortal start room, #{vnum}.")
            return False

        self.mark_unsaved(nn(room.zone).number, SaveKind.WLD)
        # This is something you might want to read about in the logs.
        mud_log(f"GenOLC: delete_room: Deleting room #{vnum} ({room.name}).")

        if self.r_immort_start_room == here:
            mud_log("WARNING: GenOLC: delete_room: Deleting immortal start room!")
            self.r_immort_start_room = self.at(0)  # The Void
        if self.r_frozen_start_room == here:
            mud_log("WARNING: GenOLC: delete_room: Deleting frozen start room!")
            self.r_frozen_start_room = self.at(0)  # The Void

        # Dump the contents of this room into the Void. We could also just extract the people, mobs, and objects here.
        for obj in list(here.contents):
            obj.leave()
            obj.put_at(self.at(0))
        for ppl in list(here.people):
            ppl.leave()
            ppl.put_at(self.at(0))

        room.exits = {}
        room.scripts.extract()
        room.proto_script.clear()

        # Exits to this room go nowhere, or are removed if they had nothing to show.
        for other in self.rooms.all():
            for j in Direction:
                e = other.exit(j)
                if e is None or e.to_room != here:
                    continue
                if not e.keyword and not e.general_description:
                    other.set_exit(j, None)  # no description, remove exit completely
                else:
                    e.to_room = NOWHERE  # description is set, just point to nowhere

        if room.resets:  # they go with it
            self.mark_unsaved(nn(room.zone).number, SaveKind.ZON)

        # Its landing sites go with it (at once: the zone's next save would be refused while one names it), and a
        # planet's sky, warp point or place to fly off from that it was is none.
        for site in [s for s in self.landing_sites.values() if s.at == here]:
            delete_landing_site(self, site.number)
        for zone in self.zones.all():
            if here in (zone.orbit, zone.warp_point, zone.launch_from):
                zone.orbit, zone.warp_point, zone.launch_from = (
                    NOWHERE if p == here else p for p in (zone.orbit, zone.warp_point, zone.launch_from)
                )
                self.mark_unsaved(zone.number, SaveKind.ZON)

        # Remove this room from all shop lists.
        for shop in self.shops.all():
            shop.rooms = [self.at(0) if there == here else there for there in shop.rooms]  # set to the void

        room.move_to_zone(None)
        self.rooms.take(vnum)
        return True

    def _drop_resets(self: GameWorld, gone: Callable[[Reset], bool]) -> None:
        """Every room's, Area tile's and prototype tile's resets that gone() says yes to taken out, with what follows
        from them."""
        for room in self.rooms.all():
            if room.resets and remove_resets(room.resets, gone):
                self.mark_unsaved(nn(room.zone).number, SaveKind.ZON)
        for area in self.areas.values():  # (an Area's tiles too, the Area saved at once)
            if [o for o in area.overrides.values() if o.resets and remove_resets(o.resets, gone)]:
                save_area(self, area)
        for shelf in (self.structure_prototypes, self.vehicle_prototypes):
            for p in shelf.values():
                if [o for o in p.overrides.values() if o.resets and remove_resets(o.resets, gone)]:
                    save_prototype(self, p)

    # ---- object prototypes ----

    def put_object_prototype(self: GameWorld, newobj: Object, ovnum: obj_vnum) -> obj_vnum | None:
        """The edited object as prototype ovnum: over the one there (and every copy of it in the game), or new."""
        newobj.item_number = ovnum if self.obj_proto(ovnum) is not None else None
        if newobj.item_number is not None:
            free_extracted_objects(self, ovnum)  # they share the trigger list copy_template() replaces
            proto = nn(self.obj_proto(newobj.item_number))
            proto.copy_template(newobj)
            self._update_objects(proto)
            self.mark_prototype_unsaved(SaveKind.OBJ, ovnum.value)
            return newobj.item_number

        proto = self.object_prototypes.emplace(ovnum)
        newobj.item_number = ovnum
        proto.number = 0
        proto.func = None
        proto.copy_template(newobj)  # a prototype is nowhere, having no place at all
        self.mark_prototype_unsaved(SaveKind.OBJ, ovnum.value)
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
            obj.location = swap.location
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
        self.mark_prototype_unsaved(SaveKind.OBJ, vnum.value)
        # This is something you might want to read about in the logs.
        mud_log(f"GenOLC: delete_object: Deleting object #{raw_or_none(obj.item_number)} ({obj.short_description}).")

        # extract_obj() may free more than one, so start again from the top each time.
        while (tmp := next((o for o in self.each_object() if o.item_number == obj.item_number), None)) is not None:
            # extract_obj() will just axe contents.
            while tmp.contains:
                content = nn(tmp.inventory.first())
                content.leave()
                if tmp.location:
                    content.put_at(tmp.location)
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
                self.mark_prototype_unsaved(SaveKind.SHP, shop.vnum.value)

        # No reset loads it any more.
        self._drop_resets(
            lambda r: isinstance(r, LoadObject | GiveObject | WearObject | PutObject | RemoveObject) and r.obj == rnum
        )
        # No prototype is deployed from it any more.
        for shelf in (self.structure_prototypes, self.vehicle_prototypes):
            for p in shelf.values():
                if p.capsule == rnum:
                    p.capsule = None
                    save_prototype(self, p)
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
            self.mark_prototype_unsaved(SaveKind.MOB, vnum.value)
            mud_log(f"GenOLC: add_mobile: Updated existing mobile #{vnum}.")
            return vnum

        proto = self.mob_prototypes.emplace(vnum)
        proto.copy_template(mob)
        proto.nr = vnum
        proto.number = 0
        proto.func = None
        mud_log(f"GenOLC: add_mobile: Added mobile {vnum} at index #{vnum}.")
        self.mark_prototype_unsaved(SaveKind.MOB, vnum.value)
        return vnum

    def delete_mob_prototype(self: GameWorld, asked: mob_vnum | None) -> mob_vnum | None:
        if self.mob_proto(asked) is None:
            mud_log(f"SYSERR: GenOLC: delete_mobile: Invalid rnum {raw_or_none(asked)}.")
            return None
        vnum = nn(asked)
        for ch in list(self.each_character()):
            if ch.mob_vnum() == vnum:
                ch.extract()
        self.mark_prototype_unsaved(SaveKind.MOB, vnum.value)

        # No reset loads it any more.
        self._drop_resets(lambda r: isinstance(r, LoadMob) and r.mob == vnum)

        # Shops keep their shop, to be given another keeper.
        for shop in self.shops.all():
            if shop.keeper == vnum:
                shop.keeper = None
                self.mark_prototype_unsaved(SaveKind.SHP, shop.vnum.value)

        # Update guild masters
        for guild in self.guilds.all():
            if guild.gm == vnum:
                guild.gm = None
                self.mark_prototype_unsaved(SaveKind.GLD, guild.vnum.value)

        # Copies still being extracted own everything they hold, so the prototype can go now.
        self.mob_prototypes.take(vnum)
        return vnum

    # ---- shops, guilds and zones ----

    def put_shop(self: GameWorld, edited: Shop) -> Shop:
        """The edited shop put into the world, over the one with its number or as a new one."""
        shop = self.shop(edited.vnum)
        if shop is None:  # Otherwise the shop already exists: just update it.
            shop = self.shops.emplace(edited.vnum)
        shop.copy_from(edited)
        self.mark_prototype_unsaved(SaveKind.SHP, edited.vnum.value)
        return shop

    def put_guild(self: GameWorld, edited: Guild) -> Guild:
        """The edited guild put into the world, over the one with its number or as a new one."""
        guild = self.guild(edited.vnum)
        if guild is None:  # otherwise it exists, and is updated
            guild = self.guilds.emplace(edited.vnum)
        guild.copy_from(edited)
        self.mark_prototype_unsaved(SaveKind.GLD, edited.vnum.value)
        return guild

    def create_zone(self: GameWorld, vzone_num: zone_vnum, bottom: room_vnum, top: room_vnum) -> Zone | str:
        """A new zone, with its first room, and its files but for its own (save_zone() writes that); or, as a str, why
        not."""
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
            if i.holds_number(room):
                return "A zone already covers that area.\r\n"

        # its files for mobs and the rest, empty
        error = create_zone_files(self, vzone_num)
        if error is not None:
            return error

        zone = self.zones.emplace(vzone_num)
        zone.name = "New Zone"
        zone.number = vzone_num
        zone.builders = "None"
        zone.numbers = vnum_range(bottom.value, top.value)
        zone.lifespan = 30
        zone.age = 0
        zone.reset_mode = 2
        zone.zone_flags = ZoneFlag(0)
        zone.min_level = 0
        zone.max_level = int(AdminLevel.IMPLEMENTOR)

        if self.room(bottom) is None:
            first = Room(self)
            first.number, first.zone = bottom, zone
            first.name, first.description = "The Beginning", "Not much here.\r\n"
            first.timed = -1
            self.put_room(first)
        self.mark_unsaved(zone.number, SaveKind.ZON)
        return zone


def _assign_room(to: Room, frm: Room) -> None:
    """Every field of an editor's room into the one in the world, copied as Room.copy() copies them, but for its zone
    (move_to_zone() is for that) and its resets (zedit's, which may have changed them since the copy was made). An
    empty name or description becomes "undefined"."""
    copied = frm.copy()
    for f in dataclasses.fields(type(to)):
        if f.name not in ("zone", "resets"):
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
