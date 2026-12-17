"""The game's settings, as libs/dbat/src/db/etc/config_file.cpp: config.cpp's defaults, then etc/config over them,
a "tag = value" line each (what each tag sets is cedit's config_load_option())."""

from __future__ import annotations

from dbat.consts import CreationMethod
from dbat.consts.config import (
    DFLT_DIR,
    DFLT_IP,
    DFLT_PORT,
    LOGNAME,
    MENU,
    NOEFFECT,
    NOPERSON,
    OK,
    START_MESSG,
    WELC_MESSG,
    all_items_unique,
    allow_multiclass,
    allow_prestige,
    auto_save,
    auto_save_olc,
    autosave_time,
    combat_lessons,
    crash_file_timeout,
    disp_closed_doors,
    donation_room_1,
    donation_room_2,
    donation_room_3,
    dts_are_dumps,
    enable_compression,
    enable_languages,
    free_rent,
    frozen_start_room,
    holler_move_cost,
    idle_max_level,
    idle_rent_time,
    idle_void,
    immort_start_room,
    initial_points,
    level_can_shout,
    level_cap,
    load_into_inventory,
    max_bad_pws,
    max_exp_gain,
    max_exp_loss,
    max_filesize,
    max_npc_corpse_time,
    max_obj_save,
    max_pc_corpse_time,
    max_playing,
    min_rent_cost,
    min_wizlist_lev,
    mob_fighting,
    mortal_start_room,
    nameserver_is_slow,
    pk_allowed,
    pt_allowed,
    pulse_autosave,
    pulse_current,
    pulse_idlepwd,
    pulse_mobile,
    pulse_sanity,
    pulse_timesave,
    pulse_usage,
    pulse_violence,
    pulse_zone,
    rent_file_timeout,
    reroll_status,
    show_mob_stacking,
    show_obj_stacking,
    siteok_everyone,
    track_through_doors,
    tunnel_size,
    use_autowiz,
    use_new_socials,
)
from dbat.structs import GameWorld

__all__ = ["load_default_config"]


def load_default_config(g: GameWorld) -> None:
    """config.cpp's defaults, into g.config_info (called once, at boot)."""
    c = g.config_info
    c.play.pk_allowed = pk_allowed
    c.play.pt_allowed = pt_allowed
    c.play.level_can_shout = level_can_shout
    c.play.holler_move_cost = holler_move_cost
    c.play.tunnel_size = tunnel_size
    c.play.max_exp_gain = max_exp_gain
    c.play.max_exp_loss = max_exp_loss
    c.play.max_npc_corpse_time = max_npc_corpse_time
    c.play.max_pc_corpse_time = max_pc_corpse_time
    c.play.idle_void = idle_void
    c.play.idle_rent_time = idle_rent_time
    c.play.idle_max_level = idle_max_level
    c.play.dts_are_dumps = dts_are_dumps
    c.play.load_into_inventory = load_into_inventory
    c.play.OK = OK
    c.play.NOPERSON = NOPERSON
    c.play.NOEFFECT = NOEFFECT
    c.play.track_through_doors = track_through_doors
    c.play.level_cap = level_cap
    c.play.stack_mobs = show_mob_stacking
    c.play.stack_objs = show_obj_stacking
    c.play.mob_fighting = mob_fighting
    c.play.disp_closed_doors = disp_closed_doors
    c.play.reroll_player = reroll_status
    c.play.initial_points = initial_points
    c.play.enable_compression = enable_compression
    c.play.enable_languages = enable_languages
    c.play.all_items_unique = all_items_unique
    c.play.combat_lessons = combat_lessons
    c.play.exp_multiplier = g.exp_multiplier
    c.csd.free_rent = free_rent
    c.csd.max_obj_save = max_obj_save
    c.csd.min_rent_cost = min_rent_cost
    c.csd.auto_save = auto_save
    c.csd.autosave_time = autosave_time
    c.csd.crash_file_timeout = crash_file_timeout
    c.csd.rent_file_timeout = rent_file_timeout
    c.room_nums.mortal_start_room = g.at(mortal_start_room)
    c.room_nums.immort_start_room = g.at(immort_start_room)
    c.room_nums.frozen_start_room = g.at(frozen_start_room)
    c.room_nums.donation_room_1 = g.at(donation_room_1)
    c.room_nums.donation_room_2 = g.at(donation_room_2)
    c.room_nums.donation_room_3 = g.at(donation_room_3)
    c.operation.DFLT_PORT = DFLT_PORT
    c.operation.DFLT_IP = DFLT_IP
    c.operation.DFLT_DIR = DFLT_DIR
    c.operation.LOGNAME = LOGNAME
    c.operation.max_playing = max_playing
    c.operation.max_filesize = max_filesize
    c.operation.max_bad_pws = max_bad_pws
    c.operation.siteok_everyone = siteok_everyone
    c.operation.nameserver_is_slow = nameserver_is_slow
    c.operation.use_new_socials = use_new_socials
    c.operation.auto_save_olc = auto_save_olc
    c.operation.MENU = MENU
    c.operation.WELC_MESSG = WELC_MESSG
    c.operation.START_MESSG = START_MESSG
    c.play.exp_multiplier = 1.0
    c.autowiz.use_autowiz = use_autowiz
    c.autowiz.min_wizlist_lev = min_wizlist_lev
    c.advance.allow_multiclass = allow_multiclass
    c.advance.allow_prestige = allow_prestige
    c.ticks.pulse_violence = pulse_violence
    c.ticks.pulse_mobile = pulse_mobile
    c.ticks.pulse_zone = pulse_zone
    c.ticks.pulse_current = pulse_current
    c.ticks.pulse_sanity = pulse_sanity
    c.ticks.pulse_idlepwd = pulse_idlepwd
    c.ticks.pulse_autosave = pulse_autosave
    c.ticks.pulse_usage = pulse_usage
    c.ticks.pulse_timesave = pulse_timesave
    c.creation.method = CreationMethod.METHOD_1
