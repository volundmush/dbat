"""The C++'s dbat/config.hpp."""

from __future__ import annotations

from typing import Final

from dbat.vnum import obj_vnum, room_vnum

__all__ = [
    "CURRENT_ERA",
    "DFLT_DIR",
    "DFLT_IP",
    "DFLT_PORT",
    "LOGNAME",
    "MENU",
    "NOEFFECT",
    "NOPERSON",
    "OK",
    "START_MESSG",
    "WELC_MESSG",
    "all_items_unique",
    "allow_multiclass",
    "allow_prestige",
    "auto_pwipe",
    "auto_save",
    "auto_save_olc",
    "autosave_time",
    "combat_lessons",
    "crash_file_timeout",
    "disp_closed_doors",
    "donation_room_1",
    "donation_room_2",
    "donation_room_3",
    "dts_are_dumps",
    "enable_compression",
    "enable_languages",
    "free_rent",
    "frozen_start_room",
    "holler_move_cost",
    "idle_max_level",
    "idle_rent_time",
    "idle_void",
    "immort_start_room",
    "initial_points",
    "level_can_shout",
    "level_cap",
    "load_into_inventory",
    "max_bad_pws",
    "max_exp_gain",
    "max_exp_loss",
    "max_filesize",
    "max_npc_corpse_time",
    "max_obj_save",
    "max_pc_corpse_time",
    "max_playing",
    "method",
    "min_rent_cost",
    "min_wizlist_lev",
    "mob_fighting",
    "mortal_start_room",
    "nameserver_is_slow",
    "pk_allowed",
    "portal_object",
    "pt_allowed",
    "pulse_autosave",
    "pulse_current",
    "pulse_idlepwd",
    "pulse_mobile",
    "pulse_sanity",
    "pulse_timesave",
    "pulse_usage",
    "pulse_violence",
    "pulse_zone",
    "rent_file_timeout",
    "reroll_status",
    "selfdelete_fastwipe",
    "show_mob_stacking",
    "show_obj_stacking",
    "siteok_everyone",
    "track_through_doors",
    "tunnel_size",
    "use_autowiz",
    "use_new_socials",
]


CURRENT_ERA: Final = 8
holler_move_cost: Final = 20
level_can_shout: Final = 1
pk_allowed: Final = False
pt_allowed: Final = False
max_exp_gain: Final = 1000000
max_exp_loss: Final = 250000
max_npc_corpse_time: Final = 5
max_pc_corpse_time: Final = 10
tunnel_size: Final = 2
idle_max_level: Final = 1
idle_rent_time: Final = 48
idle_void: Final = 8
pulse_violence: Final = 5
dts_are_dumps: Final = True
pulse_autosave: Final = 60
pulse_idlepwd: Final = 15
pulse_mobile: Final = 10
pulse_sanity: Final = 30
pulse_usage: Final = 5
pulse_zone: Final = 10
pulse_current: Final = 10
pulse_timesave: Final = 30
load_into_inventory: Final = False
NOEFFECT: Final = "Nothing seems to happen.\r\n"
NOPERSON: Final = "No-one by that name here.\r\n"
OK: Final = "Okay.\r\n"
level_cap: Final = 101
mob_fighting: Final = False
show_mob_stacking: Final = True
show_obj_stacking: Final = True
track_through_doors: Final = True
autosave_time: Final = 1
max_obj_save: Final = 30
min_rent_cost: Final = 100
auto_save: Final = True
free_rent: Final = True
auto_pwipe: Final = True
selfdelete_fastwipe: Final = True
frozen_start_room: Final = room_vnum(2)
immort_start_room: Final = room_vnum(2)
mortal_start_room: Final = room_vnum(2)
donation_room_1: Final = room_vnum(3063)
donation_room_2: Final = None
donation_room_3: Final = None
DFLT_PORT: Final = 5001
DFLT_DIR: Final = "data"
DFLT_IP: Final = ""
LOGNAME: Final = ""
MENU: Final = (
    "\r\n"
    "@GWelcome to @YCircleMUD!@n\r\n"
    "@B0@W) @CExit from @YCircleMUD.@n\r\n"
    "@B1@W) @CEnter the game.@n\r\n"
    "@B2@W) @CEnter description.@n\r\n"
    "@B3@W) @CGame Info (Please Read)@n\r\n"
    "@B4@W) @CChange password.@n\r\n"
    "@B5@W) @CDelete this character.@n\r\n"
    "\r\n"
    "   @WMake your choice: @n"
)
START_MESSG: Final = (
    "Welcome.  This is your new CircleMUD character!  You can now earn gold,\r\n"
    "gain experience, find weapons and equipment, and much more -- while\r\n"
    "meeting people from around the world!\r\n"
)
WELC_MESSG: Final = "\r\nWelcome to the land of CircleMUD!  May your visit here be... Interesting.\r\n\r\n"
max_bad_pws: Final = 3
max_filesize: Final = 50000
max_playing: Final = 300
nameserver_is_slow: Final = False
siteok_everyone: Final = True
initial_points: Final = 20
min_wizlist_lev: Final = 3
auto_save_olc: Final = True
use_autowiz: Final = True
use_new_socials: Final = True
portal_object: Final = obj_vnum(2)
allow_multiclass: Final = False
allow_prestige: Final = False
disp_closed_doors: Final = True
reroll_status: Final = False
method: Final = 0
all_items_unique: Final = True
combat_lessons: Final = False  # fights pay as they go, and nothing for a foe that can't fight back (§8.20)
enable_compression: Final = True
enable_languages: Final = True
crash_file_timeout: Final = 10
rent_file_timeout: Final = 30
