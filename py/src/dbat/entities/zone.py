"""A zone and its reset commands, as libs/dbat/include/dbat/zones.hpp's zone_data."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import ZoneFlag
from dbat.entities.entity import Entity
from dbat.vnum import zone_vnum
lazy from dbat.consts import (
    MOB_TRIGGER,
    NO_ARG,
    NUM_OF_DIRS,
    NUM_WEARS,
    OBJ_TRIGGER,
    PERFORM_NORMAL_RESET,
    SECT_LAVA,
    SECT_UNDERWATER,
    WLD_TRIGGER,
    ExitFlag,
    RoomFlag,
)
lazy from dbat.db.reset import DISABLED, attach, log_zone_error, post_reset, pre_reset
lazy from dbat.dg.dg_find import find_obj
lazy from dbat.dg.dg_handler import dg_ensure_script
lazy from dbat.dg.dg_triggers import load_mtrigger, load_otrigger, reset_wtrigger, wear_otrigger
lazy from dbat.dg.dg_variables import add_var
lazy from dbat.entities import Character, Object
lazy from dbat.entities.characters import read_mobile
lazy from dbat.entities.extract import finish_extractions
lazy from dbat.entities.flags import set_flag
lazy from dbat.entities.iterate import room_contents
lazy from dbat.entities.objects import obj_get_vnum, obj_proto_of, read_object
lazy from dbat.entities.relocate import char_to_room, obj_to_room
lazy from dbat.entities.room_utils import room_get_dir_option, room_of, room_sect
lazy from dbat.net.messages import send_to_room
lazy from dbat.systems.search import get_obj_in_list_num, get_obj_num
lazy from dbat.systems.spec_procs import shop_keeper
lazy from dbat.util.rng import rand_number
lazy from dbat.vnum import mob_vnum, obj_vnum, room_vnum, vnum_or_none

if TYPE_CHECKING:
    from dbat.structs import reset_com

__all__ = ["Zone"]


@dataclass(slots=True, eq=False)
class Zone(Entity):
    """dbat/zones.hpp"""

    number: zone_vnum = zone_vnum(0)
    name: str = ""
    builders: str = ""
    lifespan: int = 0
    age: int = 0
    bot: int = 0
    top: int = 0
    reset_mode: int = 0
    min_level: int = 0
    max_level: int = 0
    zone_flags: ZoneFlag = field(default_factory=lambda: ZoneFlag(0))
    cmd: list[reset_com] = field(default_factory=lambda: [])

    def place(self) -> int:
        """The zone's place among all the zones, as when zones were an array; -1 for none."""
        g = self.world
        return next((place for place, z in enumerate(g.zones.all()) if z is self), -1)

    def reset(self) -> None:
        """Executes the reset command table of a zone."""
        g = self.world
        last_cmd = False
        mob: Character | None = None
        tmob: Character | None = None  # for trigger assignment
        tobj: Object | None = None  # for trigger assignment
        mob_load = False
        obj_load = False

        if pre_reset(g, self.number) != PERFORM_NORMAL_RESET:
            self.age = 0  # even if reset is blocked, age should be reset
            post_reset(self.number)
            return

        for cmd in self.cmd:
            c = chr(cmd.command.code)
            if c == "S":
                break

            def zone_error(message: str) -> None:
                nonlocal last_cmd
                log_zone_error(g, self, cmd, message)  # noqa: B023
                last_cmd = False

            if cmd.if_flag and not last_cmd and not mob_load and not obj_load:
                continue
            if not cmd.if_flag:
                mob_load = False
                obj_load = False

            if c == "*":  # ignore command
                last_cmd = False

            elif c == "M":  # read a mobile
                index = g.mob_prototypes.find(mob_vnum(cmd.arg1))
                assert index is not None
                if index.number < cmd.arg2 and rand_number(g, 1, 100) >= cmd.arg5:
                    room_max = 0
                    mob = read_mobile(g, mob_vnum(cmd.arg1))
                    assert mob is not None
                    # First find out how many mobs of VNUM are in the mud with this rooms VNUM as a load point for max
                    # from room checks. Let's only count if room_max is in use. If left at zero, max_in_mud will handle
                    if cmd.arg4 > 0:
                        for _, i in g.characters.visit():
                            if i.hometown == room_vnum(cmd.arg3) and i.mob_vnum() == mob.mob_vnum():
                                room_max += 1
                    char_to_room(g, mob, room_vnum(cmd.arg3))

                    # Get rid of it if room_max has been met, ignore room_max if zero
                    if room_max and room_max >= cmd.arg4:  # (the C++'s break skips the tobj = nullptr below)
                        mob.extract()
                        finish_extractions(g)
                        continue

                    # Set the mobs loadroom for room_max checks.
                    mob.hometown = vnum_or_none(room_vnum, cmd.arg3)

                    load_mtrigger(g, mob)
                    tmob = mob
                    last_cmd = True
                    mob_load = True
                else:
                    last_cmd = False
                tobj = None

            elif c == "O":  # read an object
                oindex = obj_proto_of(g, obj_vnum(cmd.arg1))
                assert oindex is not None
                if oindex.number < cmd.arg2 and rand_number(g, 1, 100) >= cmd.arg5:
                    if cmd.arg3 != NO_ARG:
                        room_max = 0
                        obj = read_object(g, obj_vnum(cmd.arg1))
                        assert obj is not None
                        # First find out how many obj of VNUM are in the mud with this rooms VNUM as a load point
                        # for max from room checks. Let's only count if room_max is in use. If left at zero,
                        # max_in_mud will handle
                        if cmd.arg4 > 0:
                            # The C++ goes through every object in the world, counting those of this vnum that were
                            # loaded here or are here, but then skips any that aren't here ("For objects, lets not
                            # count them if they've been removed from the room. We'll let max_in_mud handle those.").
                            # What it counts is the room's contents of this vnum, so those are what is counted (the
                            # same number, far faster).
                            vnum = obj_get_vnum(g, obj)
                            room_max = sum(
                                1 for k in room_contents(g, room_vnum(cmd.arg3)) if obj_get_vnum(g, k) == vnum
                            )

                        obj.add_unique_id()
                        obj_to_room(g, obj, room_vnum(cmd.arg3))

                        # Get rid of it if room_max has been met.
                        if room_max and room_max >= cmd.arg4:  # (the C++'s break skips the tmob = nullptr below)
                            obj.extract()
                            continue

                        # Set the loadroom for room_max checks
                        obj.room_loaded = vnum_or_none(room_vnum, cmd.arg3)

                        last_cmd = True
                        tobj = obj if load_otrigger(g, obj) else None
                        obj_load = True
                    else:
                        obj = read_object(g, obj_vnum(cmd.arg1))
                        assert obj is not None
                        obj.add_unique_id()
                        obj.in_room = None
                        last_cmd = True
                        tobj = obj
                        obj_load = True
                else:
                    last_cmd = False
                tmob = None

            elif c == "P":  # object to object
                oindex = obj_proto_of(g, obj_vnum(cmd.arg1))
                assert oindex is not None
                if oindex.number < cmd.arg2 and obj_load and rand_number(g, 1, 100) >= cmd.arg5:
                    obj = read_object(g, obj_vnum(cmd.arg1))
                    assert obj is not None
                    obj_to = get_obj_num(g, obj_vnum(cmd.arg3))
                    if obj_to is None:  # (the C++'s break skips the tmob = nullptr below)
                        zone_error("target obj not found, command disabled")
                        cmd.command = DISABLED
                        continue
                    obj.add_unique_id()
                    obj_to.inventory.add(obj)
                    last_cmd = True
                    tobj = obj if load_otrigger(g, obj) else None
                else:
                    last_cmd = False
                tmob = None

            elif c == "G":  # obj_to_char
                if mob is None:
                    zone_error("attempt to give obj to non-existant mob, command disabled")
                    cmd.command = DISABLED
                    continue
                oindex = obj_proto_of(g, obj_vnum(cmd.arg1))
                assert oindex is not None
                if oindex.number < cmd.arg2 and mob_load and rand_number(g, 1, 100) >= cmd.arg5:
                    obj = read_object(g, obj_vnum(cmd.arg1))
                    assert obj is not None
                    obj.add_unique_id()
                    mob.inventory.add(obj)
                    if mob.special_procedure() is not shop_keeper:
                        obj.randomize()
                    last_cmd = True
                    tobj = obj if load_otrigger(g, obj) else None
                else:
                    last_cmd = False
                tmob = None

            elif c == "E":  # object to equipment list
                if mob is None:
                    zone_error("trying to equip non-existant mob, command disabled")
                    cmd.command = DISABLED
                    continue
                oindex = obj_proto_of(g, obj_vnum(cmd.arg1))
                assert oindex is not None
                if oindex.number < cmd.arg2 and mob_load and rand_number(g, 1, 100) >= cmd.arg5:
                    if cmd.arg3 < 0 or cmd.arg3 >= NUM_WEARS:
                        zone_error("invalid equipment pos number")
                    else:
                        obj = read_object(g, obj_vnum(cmd.arg1))
                        assert obj is not None
                        obj.add_unique_id()
                        obj.in_room = mob.in_room
                        tobj = None
                        if load_otrigger(g, obj):
                            obj_id = obj.id
                            if wear_otrigger(g, obj, mob, cmd.arg3):
                                obj.in_room = None
                                mob.equipment.equip(obj, cmd.arg3)
                                tobj = obj
                            elif (
                                kept := find_obj(g, obj_id)
                            ) is not None:  # wear_otrigger also says no if it was purged
                                mob.inventory.add(kept)
                                tobj = kept
                        last_cmd = True
                else:
                    last_cmd = False
                tmob = None

            elif c == "R":  # rem obj from room
                r = room_of(g, room_vnum(cmd.arg1))
                gone = get_obj_in_list_num(g, obj_vnum(cmd.arg2), r.contents) if r is not None else None
                if gone is not None:
                    gone.extract()
                last_cmd = True
                tmob = None
                tobj = None

            elif c == "D":  # set state of door
                door = room_get_dir_option(g, room_vnum(cmd.arg1), cmd.arg2) if 0 <= cmd.arg2 < NUM_OF_DIRS else None
                if door is None:
                    zone_error("door does not exist, command disabled")
                    cmd.command = DISABLED
                elif cmd.arg3 == 0:
                    set_flag(door, ExitFlag.LOCKED, False)
                    set_flag(door, ExitFlag.CLOSED, False)
                elif cmd.arg3 == 1:
                    set_flag(door, ExitFlag.CLOSED, True)
                    set_flag(door, ExitFlag.LOCKED, False)
                elif cmd.arg3 == 2:
                    set_flag(door, ExitFlag.LOCKED, True)
                    set_flag(door, ExitFlag.CLOSED, True)
                last_cmd = True
                tmob = None
                tobj = None

            elif c == "T":  # trigger command
                if cmd.arg1 == MOB_TRIGGER and tmob is not None:
                    tmob.script = dg_ensure_script(tmob.script)
                    attach(g, tmob.script, cmd.arg2)
                    last_cmd = True
                elif cmd.arg1 == OBJ_TRIGGER and tobj is not None:
                    tobj.script = dg_ensure_script(tobj.script)
                    attach(g, tobj.script, cmd.arg2)
                    last_cmd = True
                elif cmd.arg1 == WLD_TRIGGER:
                    room = room_of(g, room_vnum(cmd.arg3))
                    if room is None:
                        zone_error("Invalid room number in trigger assignment")
                        raise AssertionError("a trigger for a room that doesn't exist: the C++ dereferences null")
                    room.script = dg_ensure_script(room.script)
                    attach(g, room.script, cmd.arg2)
                    last_cmd = True

            elif c == "V":
                if cmd.arg1 == MOB_TRIGGER and tmob is not None:
                    if tmob.script is None:
                        zone_error("Attempt to give variable to scriptless mobile")
                    else:
                        add_var(tmob.script.global_vars, cmd.sarg1, cmd.sarg2, cmd.arg3)
                    last_cmd = True
                elif cmd.arg1 == OBJ_TRIGGER and tobj is not None:
                    if tobj.script is None:
                        zone_error("Attempt to give variable to scriptless object")
                    else:
                        add_var(tobj.script.global_vars, cmd.sarg1, cmd.sarg2, cmd.arg3)
                    last_cmd = True
                elif cmd.arg1 == WLD_TRIGGER:
                    room = room_of(g, room_vnum(cmd.arg3))
                    if room is None:
                        zone_error("Invalid room number in variable assignment")
                    else:
                        if room.script is None:
                            zone_error("Attempt to give variable to scriptless object")
                        else:
                            add_var(room.script.global_vars, cmd.sarg1, cmd.sarg2, cmd.arg2)
                        last_cmd = True

            else:
                zone_error("unknown cmd in reset table; cmd disabled")
                cmd.command = DISABLED

        self.age = 0

        # handle reset_wtrigger's
        for v in range(self.bot, self.top + 1):
            rrnum = room_vnum(v)
            r = room_of(g, rrnum)
            if r is None:
                continue
            reset_wtrigger(g, r)
            if RoomFlag.AURA in r.room_flags and rand_number(g, 1, 5) >= 4:
                send_to_room(g, rrnum, "The aura of regeneration covering the surrounding area disappears.\r\n")
                set_flag(r, RoomFlag.AURA, False)
            if room_sect(g, rrnum) == SECT_LAVA:
                r.geffect = 5
            if r.geffect < -1:
                send_to_room(g, rrnum, "The area loses some of the water flooding it.\r\n")
                r.geffect = r.geffect + 1
            elif r.geffect == -1:
                send_to_room(g, rrnum, "The area loses the last of the water flooding it in one large rush.\r\n")
                r.geffect = 0
            if r.dmg >= 100:
                send_to_room(g, rrnum, "The area gets rebuilt a little.\r\n")
                r.dmg = r.dmg - rand_number(g, 5, 10)
            elif r.dmg >= 50 or r.dmg >= 10:
                send_to_room(g, rrnum, "The area gets rebuilt a little.\r\n")
                r.dmg = r.dmg - rand_number(g, 1, 10)
            elif r.dmg > 1:
                send_to_room(g, rrnum, "The area gets rebuilt a little.\r\n")
                r.dmg = r.dmg - rand_number(g, 1, r.dmg)
            elif r.dmg > 0:
                send_to_room(g, rrnum, "The area gets rebuilt a little.\r\n")
                r.dmg = r.dmg - 1
            sunken = r.geffect < 0 or room_sect(g, rrnum) == SECT_UNDERWATER
            if r.geffect >= 1 and rand_number(g, 1, 4) == 4 and not sunken and room_sect(g, rrnum) != SECT_LAVA:
                send_to_room(g, rrnum, "The lava has cooled and become solid rock.\r\n")
                r.geffect = 0
            elif r.geffect >= 1 and rand_number(g, 1, 2) == 2 and sunken and room_sect(g, rrnum) != SECT_LAVA:
                send_to_room(g, rrnum, "The water has cooled the lava and it has become solid rock.\r\n")
                r.geffect = 0

        post_reset(self.number)
