"""E5's rename table (PORT_HISTORY.md §8.8), for review before tools/entities_codemod.py applies it.

Each entry: old function -> new method. The receiver is the entity parameter (the first after any `g`, which goes:
the entity has its world); the other arguments follow as they were. Computed values are methods, not properties
(the user's choice). Names spell things out: PL -> power_level, ST -> stamina, LF -> life_force, Cur -> current,
Max -> maximum, Eff -> effective, inc/dec -> gain/lose. "maximum_" rather than "max_" keeps clear of the fields
(max_hit, max_ki ...), which a method can't share a name with.

Where a name says "-> field", the function is a plain read of a field or property and its calls become that.
STAYS lists what isn't about one entity, or whose receiver may be None: those stay functions for now.
"""

from __future__ import annotations

# ---- Character, by mixin (dbat/entities/character/<mixin>.py) -------------------------------------------------

VITALS = {  # power level, ki, stamina, life force, health; gaining and losing them
    "getEffBasePL": "effective_base_power_level",
    "getMaxPLTrans": "maximum_power_level_in_form",
    "getMaxPL": "maximum_power_level",
    "getEffMaxPL": "effective_maximum_power_level",
    "getCurPL": "current_power_level",
    "_getCurPLPercent": "_current_power_level_percent",
    "getEffBaseKI": "effective_base_ki",
    "getMaxKI": "maximum_ki",
    "getCurKI": "current_ki",
    "getCurKIPercent": "current_ki_percent",
    "setCurKIPercent": "set_current_ki_percent",
    "getPercentOfMaxKI": "percent_of_maximum_ki",
    "getEffBaseST": "effective_base_stamina",
    "getMaxST": "maximum_stamina",
    "getCurST": "current_stamina",
    "getCurSTPercent": "current_stamina_percent",
    "setCurSTPercent": "set_current_stamina_percent",  # quirk: sets nothing
    "getMaxHealth": "maximum_health",
    "getCurHealth": "current_health",
    "getCurHealthPercent": "current_health_percent",
    "setCurHealthPercent": "set_current_health_percent",
    "setCurHealth": "set_current_health",  # quirk: sets nothing
    "getPercentOfMaxHealth": "percent_of_maximum_health",
    "getMaxLF": "maximum_life_force",
    "getCurLF": "current_life_force",
    "getBasePL": "base_power_level",  # (accessors.py: still used as values)
    "getBaseKI": "base_ki",
    "getBaseST": "base_stamina",
    "char_get_ki": "ki",  # quirk: always 0
    "char_set_ki": "set_ki",  # quirk: does nothing
    "char_get_suppressed": "suppressed",
    "char_set_suppressed": "set_suppressed",  # quirk: does nothing
    "gainBasePL": "gain_base_power_level",
    "gainBaseKI": "gain_base_ki",
    "gainBaseST": "gain_base_stamina",
    "loseBasePL": "lose_base_power_level",
    "gainBasePLPercent": "gain_base_power_level_percent",
    "loseBasePLPercent": "lose_base_power_level_percent",
    "gainBaseAllPercent": "gain_base_all_percent",
    "isFullHealth": "is_full_health",
    "isFullKI": "is_full_ki",
    "isFullST": "is_full_stamina",
    "isFullLF": "is_full_life_force",
    "isFullVitals": "is_full_vitals",
    "restoreHealth": "restore_health",
    "restoreKI": "restore_ki",
    "restoreST": "restore_stamina",
    "restoreLF": "restore_life_force",
    "restoreVitals": "restore_vitals",
    "decCurHealth": "lose_health",
    "decCurHealthPercent": "lose_health_percent",
    "decCurKI": "lose_ki",
    "decCurKIPercent": "lose_ki_percent",
    "decCurST": "lose_stamina",
    "decCurSTPercent": "lose_stamina_percent",
    "decCurLF": "lose_life_force",
    "decCurLFPercent": "lose_life_force_percent",
    "incCurHealth": "gain_health",
    "incCurHealthPercent": "gain_health_percent",
    "incCurKI": "gain_ki",
    "incCurKIPercent": "gain_ki_percent",
    "incCurST": "gain_stamina",
    "incCurSTPercent": "gain_stamina_percent",
    "incCurLF": "gain_life_force",
    "incCurLFPercent": "gain_life_force_percent",
    "is_soft_cap": "at_soft_cap",
    "roll_stats": "roll_stats",
    "apply_kaioken": "apply_kaioken",
    "remove_kaioken": "remove_kaioken",
    "demon_refill_lf": "demon_refill_life_force",
    "check_points": "has_points_for",  # (ki, stamina): whether the character can pay, telling them if not
    "pcost": "pay_points",
    "physical_cost": "physical_cost",
    "char_reset_aff_abils": "reset_affected_abilities",
    "char_get_lifebonus": "life_bonus",
    "char_get_lifebonuses": "life_bonuses",
    "char_get_blessbonus": "bless_bonus",
    "char_get_poself": "pose_share",
    "char_get_posebonus": "pose_bonus",
    "_half_ki_st": "_half_ki_and_stamina",
}

CARRYING = {  # weight, encumbrance, money, carrying another character
    "getMaxCarryWeight": "maximum_carry_weight",
    "_getCurGearWeight": "_gear_weight",
    "getCurCarriedWeight": "carried_weight",
    "speednar": "encumbrance",  # how much of their power their load takes away
    "isWeightedPL": "is_weighted_power_level",
    "char_is_weighted": "is_weighted",  # quirk: always false
    "gear_exp": "gear_experience",
    "char_can_carry_n": "maximum_carried_items",
    "char_gold_carry": "maximum_gold",
    "char_get_bank_interest": "bank_interest",
    "char_can_get_obj": "can_get_object",
    "_char_can_carry_obj": "_can_carry_object",
    "char_get_carrying": "carried_character",
    "char_set_carrying": "set_carried_character",
    "char_get_carried_by": "carrier",
    "char_set_carried_by": "set_carrier",
}

SKILLS = {
    "_has_skills": "_has_skills",
    "_skill_of": "_skill_of",
    "_change_skill": "_change_skill",
    "char_get_skill": "skill",
    "char_get_skills_base": "skill_base",
    "char_get_skills_mod": "skill_mod",
    "char_get_skills_perf": "skill_perfection",
    "char_set_skills_base": "set_skill_base",
    "char_set_skills_mod": "set_skill_mod",
    "char_set_skills_perf": "set_skill_perfection",
    "improve_skill": "improve_skill",
    "check_skill": "check_skill",
    "init_skill": "skill_for_attempt",
    "know_skill": "knows_skill",  # telling them if not
    "char_get_language": "language",  # quirk: always 0
    "char_get_speaking": "speaking",
    "char_set_speaking": "set_speaking",
    "char_can_grand_master": "can_grand_master",
}

SENSES = {  # seeing, sensing, how one character appears to another
    "_char_light_ok": "_light_ok",
    "_char_invis_ok": "_invisibility_ok",
    "_char_mort_can_see": "_mortal_can_see",
    "_char_imm_can_see": "_immortal_can_see",
    "_char_invis_ok_obj": "_invisibility_ok_object",
    "_char_can_see_obj_carrier": "_can_see_object_carrier",
    "char_can_see": "can_see",  # sub.can_see(other)
    "char_can_see_obj": "can_see_object",
    "char_can_see_in_dark": "can_see_in_dark",
    "senseCreate": "create_sense_memory",
    "read_sense_memory": "read_sense_memory",
    "sense_memory_write": "write_sense_memory",
    "sense_location": "sense_location",
    "get_i_name": "introduced_name",  # ch.introduced_name(vict): what ch knows vict as
    "introd_calc": "unintroduced_description",
    "char_pers": "name_seen_by",  # ch.name_seen_by(vict): PERS()
    "juggleRaceName": "apparent_race_name",
    "reveal_hiding": "reveal_hiding",
}

APPEARANCE = {  # sex, race and alignment as words; names
    "char_get_name": "display_name",  # an NPC's short description, a PC's name (field `name` is the aliases)
    "char_get_user": "account_name",
    "char_get_title": "display_title",
    "char_is_female": "is_female",
    "char_is_male": "is_male",
    "char_hshr": "his_her",
    "char_hssh": "he_she",
    "char_hmhr": "him_her",
    "char_mafe": "male_female",
    "char_true_race_name": "true_race_name",
    "char_sensei_name": "sensei_name",
    "char_class_abbr": "sensei_abbreviation",
    "char_race_abbr": "race_abbreviation",
    "disp_align": "alignment_name",
    "char_is_good": "is_good",
    "char_is_evil": "is_evil",
    "char_is_neutral": "is_neutral",
    "char_is_humanoid": "is_humanoid",
    "char_is_restricted_race": "is_restricted_race",
    "char_is_cheap_race": "is_cheap_race",
    "get_measure": "measure",
    "_sized": "_sized",
    "char_get_pc_height": "pc_height",
    "char_get_pc_weight": "pc_weight",
    "age": "age",
    "char_get_age_years": "age_years",
}

BODY = {  # limbs, tail, body parts, genome
    "char_body_set": "set_body_part",
    "char_body_flagged": "has_body_part",
    "char_has_genome": "has_genome",
    "char_has_tail": "has_tail",
    "char_lose_tail": "lose_tail",
    "char_gain_tail": "gain_tail",
    "char_has_arms": "has_arms",
    "_char_has_legs": "_has_legs",
    "limb_ok": "limbs_usable",  # (type_): arms (0) or legs, telling them why not
    "_restoreLimbs": "restore_limbs",
}

FORMS = {  # transformations, the moon, molting and evolving
    "char_is_transformed": "is_transformed",
    "_char_oozaru_ok": "_oozaru_ok",
    "char_has_moon": "has_moon",
    "char_moon_ok": "moon_ok",
    "trans_req": "transformation_requirement",
    "_char_is_fullpssj": "_is_full_power_super_saiyan",
    "char_is_nonptrans": "is_non_powerup_race",  # races whose forms aren't power-ups (human, namek, ...)
    "molt_threshold": "molt_threshold",
    "_armor_evolve": "_armor_evolve",
    "handle_evolution": "evolve",
    "char_ether_stream": "in_ether_stream",
}

COMBAT = {  # fighting, blocking, speed, gravity, being hidden
    "can_kill": "can_kill",  # ch.can_kill(vict, obj, num)
    "_escapes": "_escapes",
    "block_calc": "gets_past_blockers",
    "chance_to_hit": "chance_to_hit",
    "is_sparring": "is_sparring",
    "_char_spar_train": "spar_trains",
    "_char_is_grap": "_is_grappling_hold",
    "_char_is_inferior": "is_konatsu_or_demon",
    "char_get_speedint": "_speed_base",
    "char_get_speedvem": "_speed_encumbered",
    "char_get_speedvar": "_speed_floored",
    "char_get_speedcalc": "situational_speed",
    "char_get_speedbonus": "_speed_racial_bonus",
    "char_get_mutboost": "_speed_mutant_boost",
    "char_get_speedi": "speed",
    "sec_roll_check": "second_roll_check",
    "purge_homing": "purge_homing",
    "dispel_ash": "dispel_ash",
    "calcGravCost": "gravity_cost",
    "can_grav": "can_bear_gravity",
    "_can_tolerate_gravity": "_can_tolerate_gravity",
    "setStatusKnockedOut": "knock_out",
    "cureStatusKnockedOut": "cure_knockout",
    "_cureStatusBurn": "_cure_burn",
    "_cureStatusPoison": "_cure_poison",
    "_restoreStatus": "restore_status",
}

FOLLOWING = {
    "add_follower": "follow",  # ch.follow(leader)
    "stop_follower": "stop_following",
    "die_follower": "drop_followers",  # on dying: stop following, and lose one's followers
    "circle_follow": "would_follow_in_circle",  # ch.would_follow_in_circle(victim)
    "has_group": "has_group",
    "report_party_health": "party_health_report",
}

PLACES = {  # where the character is; exits; leaving the living
    "char_get_exit": "exit",
    "char_get_exit2": "exit_beyond",
    "char_exit_level": "exit_display_level",
    "char_can_go": "can_go",
    "char_is_outside": "is_outside",
    "char_in_arena": "in_arena",
    "char_in_zone": "zone_number",
    "in_past": "in_past",
    "in_northran": "in_northran",
    "_in_room_range": "_in_room_range",
    "teleport_to": "teleport_to",
    "ghostify": "ghostify",
    "resurrect": "resurrect",
    "restore": "restore",
    "restore_by": "restore_by",  # ch.restore_by(healer)
}

STATUS = {  # what the character is: NPC, level, flags, admin; messages to it
    "send_to_char": "send",  # ch.send(fmt, *args): about 6,000 calls
    "char_is_npc": "is_npc",
    "char_is_mob": "is_mob",
    "char_get_mob_vnum": "mob_vnum",
    "char_get_level": "total_level",  # level + level_adj + race_level (field `level` is the class level)
    "char_get_class_ranks": "sensei_ranks",  # quirk: always the level
    "char_is_awake": "is_awake",
    "char_is_dead": "is_dead",
    "is_newbie": "is_newbie",
    "char_is_assassin": "is_assassin",
    # the d20 prestige classes: every one is `level > 0` (quirk), so one method, has_class_ranks()
    "char_is_blackguard": "has_class_ranks",
    "char_is_dragon_disciple": "has_class_ranks",
    "char_is_duelist": "has_class_ranks",
    "char_is_dwarven_defender": "has_class_ranks",
    "char_is_eldritch_knight": "has_class_ranks",
    "char_is_hierophant": "has_class_ranks",
    "char_is_horizon_walker": "has_class_ranks",
    "char_is_loremaster": "has_class_ranks",
    "char_is_mystic_theurge": "has_class_ranks",
    "char_is_shadowdancer": "has_class_ranks",
    "char_is_thaumaturgist": "has_class_ranks",
    # the seven shadow dragons: one method with the number
    "char_is_shadow_dragon1": "is_shadow_dragon(1)",
    "char_is_shadow_dragon2": "is_shadow_dragon(2)",
    "char_is_shadow_dragon3": "is_shadow_dragon(3)",
    "char_is_shadow_dragon4": "is_shadow_dragon(4)",
    "char_is_shadow_dragon5": "is_shadow_dragon(5)",
    "char_is_shadow_dragon6": "is_shadow_dragon(6)",
    "char_is_shadow_dragon7": "is_shadow_dragon(7)",
    "_char_is_shadow_dragon": "_is_shadow_dragon_vnum",
    "char_get_player_flags": "player_flags",
    "char_set_player_flag": "set_player_flag",
    "char_get_pref": "preferences",
    "char_get_racial_pref": "racial_preference",
    "char_aliases": "aliases",
    "char_get_mob_spec": "special_procedure",
    "admin_set": "set_admin_level",
    "char_unlink_from_affect_list": "unlink_from_affect_list",
    "playing_song": "is_playing_song",  # telling them so
}

AFFECTS = {  # affects (affect.py, and character_utils' flag helpers)
    "affect_to_char": "add_affect",
    "affect_remove": "remove_affect",  # one affect, the object itself
    "affect_from_char": "remove_affects_of",  # every affect of a spell or skill
    "affected_by_spell": "is_affected_by",
    "affect_join": "join_affect",
    "affect_total": "affect_total",
    "affect_modify": "modify_affect",
    "affect_modify_ar": "modify_object_affect",
    "aff_apply_modify": "_apply_modifier",
    "_add_all": "_add_to_all_abilities",
    "_equipment_affects": "_equipment_affects",
    "assign_affect": "assign_affect",
    "remove_affect": "remove_affects_setting",  # every affect that sets the flag
    "null_affect": "remove_empty_affects_setting",
    "is_affected": "has_affect_setting",  # an affect (APPLY_NONE) sets the flag
}

LIFECYCLE = {  # characters.py and extract.py
    "extract_char": "extract",
    "extract_char_final": "extract_final",
    "free_char": "free",
    "_purge_homing": "_purge_homing_on_extract",
    "reset_char": "reset",
    "init_char": "init_new_player",
    "mob_stats": "roll_mob_stats",
    "_dragon_level": "roll_dragon_level",
}

# ---- the other entities --------------------------------------------------------------------------------------

OBJECT = {  # dbat/entities/object.py; ObjectTemplate where marked
    "wearable_obj": "is_wearable",
    "randomize_eq": "randomize",
    "obj_sana": "article",
    "obj_get_sbinfo": "spellbook",
    "obj_make_sbinfo": "make_spellbook",  # ObjectTemplate
    "obj_is_corpse": "is_corpse",
    "obj_container_flags": "container_flags",  # ObjectTemplate (one copy: object_utils and relocate had one each)
    "obj_set_container_flags": "set_container_flags",  # ObjectTemplate
    "is_better": "is_better_than",
    "obj_get_spec": "special_procedure",
    "obj_retire": "retire",
    "add_unique_id": "add_unique_id",
    "extract_obj": "extract",
    "free_obj": "free",
    "obj_get_exit": "exit",
    "obj_weight_changed": "weight_changed",
    "obj_shortdesc_for": "short_description_for",  # obj.short_description_for(viewer)
    "obj_fname_for": "name_for",
    "invalid_align": "forbids_alignment_of",  # obj.forbids_alignment_of(ch)
}

ROOM = {  # dbat/entities/room.py: the logic; the null-safe vnum helpers stay and call these
    "room_is_dark": "is_dark",
    "room_is_light": "is_light",
    "cook_element": "cooking_fire",
    "room_sunken": "is_sunken",
    "num_pc_in_room": "player_count",
}

ZONE = {
    "zone_place": "place",
    "reset_zone": "reset",  # db/reset.py
}

WORLD = {  # GameWorld methods: walking the world
    "each_char": "each_character",
    "each_obj": "each_object",
    "each_desc": "each_connection",
    "each_fighting": "each_fighting",
    "each_affected": "each_affected",
}

SENSEI = {"sensei_location_id": "location_id", "sensei_start_room": "start_room",
          "_sensei_grav_tolerance": "gravity_tolerance"}  # fmt: skip
RACE = {"_race_has_tail": "has_tail"}

# private module-level names a moved body uses, made public under these names (where the plain one is taken)
PUBLIC_NAMES = {"_pools": "unique_hash_pools"}

# calls that become another function's: the same thing under two names
REPLACED = {"char_is_affected": "has_flag({0}, {1})"}

# plain reads of a field or property: their calls become it
TO_FIELD = {
    "char_get_original": "original",  # the property E3 made
    "_base_pl": "basepl",  # getBasePL's twin
    "obj_get_posted_to": "posted_to",  # relocate.py's copies of the properties E3 made
    "obj_set_posted_to": "posted_to = {v}",
    "char_get_class": "sensei",
    "char_get_player_specials": "player_specials",
    "char_get_equipment_array": "worn",
    "obj_ex_description_slot": "ex_description",
    "room_ex_description_slot": "ex_description",
    "zone_get_cmd": "cmd[{n}]",
}

STAYS = [
    # not about one entity
    "clampHealth", "_min1", "_dec_share", "_inc_share", "_c_ratio", "align_name", "MOON_TIMECHECK", "send_to_imm",
    "find_zone", "room_planet_zenith", "money_desc", "create_money", "broken_update", "affect_checked_specific",
    "affect_is_loadable", "desc_is_playing", "find_vehicle_by_vnum", "object_list_new_owner", "sprintuniques",
    "vnum_object", "vnum_material", "vnum_weapontype", "vnum_armortype", "vnum_mobile", "_vnum_listing",
    "init_obj_unique_hash", "_pools", "_log_dupe_objects", "create_obj", "spawn_object", "spawn_mobile",
    "obj_to_char", "place_of", "_walk", "_chars_in_room_list", "_objs_in_content_list", "_each_member_of",
    "free_extracted_objects", "finish_extractions", "_finish_character_extractions",
    "_level_roll", "_scaled", "_times", "char_assign", "obj_assign", "clear_char", "clear_object", "_party_member",
    # by vnum, null-safe: the vnum helpers (rooms by vnum, the user's choice) and the prototype lookups
    "room_of", "room_sect", "room_contents_slot", "room_get_light", "room_set_light", "room_get_dir_option",
    "room_set_geffect", "room_set_gravity", "room_set_dir_option", "room_set_sector_type", "room_set_description",
    "room_get_zone", "room_get_name", "room_get_timed", "room_set_timed", "room_get_geffect", "room_get_gravity",
    "room_ex_description", "room_get_dmg", "room_set_dmg", "obj_to_room", "char_to_room", "room_people",
    "room_contents", "read_object", "read_mobile", "mob_proto_of", "obj_proto_of", "obj_get_vnum",
    # whose receiver may be None
    "roll_pursue", "handle_speed", "planet_check", "remove_unique_id", "check_unique_id",
    # walks over a list held in a variable
    "obj_list", "char_list", "first_obj", "first_char", "obj_list_from", "char_list_from",
]  # fmt: skip
