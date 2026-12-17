"""The DgScripts plan's rename table (PORT_HISTORY.md §8.9), for review before anything moves (stage G0).

Names follow the entities plan's rules: spelled out, CapWords classes, methods where a thing acts on one entity,
computed values as methods. "Owner" is whatever runs a script: a mob, an object or a room. The script language
itself (its keywords, commands such as msend/osend/wsend, %fields%) doesn't change.

Where a name says Character/Object/Room.method, it is the ScriptOwner mixin's (dbat/dg/owners/), which those
classes inherit, as the Character mixins are. "events.x" is dbat/dg/events.py, the dispatch functions.
"""

from __future__ import annotations

# ---- modules ---------------------------------------------------------------------------------------------------

MODULES = {
    "dg_comm.py": "messages.py",  # sub_write and zone messages
    "dg_db_scripts.py": "triggers.py",  # with the Trigger and TriggerPrototype classes (from structs)
    "dg_eval.py": "expressions.py",  # merged with expr.py: compiling and evaluating
    "expr.py": "expressions.py",
    "dg_event.py": "scheduler.py",
    "dg_find.py": "uids.py",  # UIDs: their text, reading them, finding by them (G7's format lives here); the name
    # finders become owner methods (owners/)
    "dg_handler.py": "scripts.py",  # the Scripts component (G2): attaching, detaching, extracting
    "dg_lookup.py": "registry.py",  # registering characters and objects by id, new ids
    "dg_misc.py": "effects.py",  # dg_cast, dg_affect, script damage, door changes
    "dg_mobcmd.py": "commands/",  # merged with dg_objcmd and dg_wldcmd, by theme (G4):
    "dg_objcmd.py": "commands/",  #   messages.py (echo, send, zoneecho, asound, recho), objects.py (load, purge,
    "dg_wldcmd.py": "commands/",  #   junk, setval, timer, dupe), moving.py (goto, at, teleport, follow, force, door),
    #   combat.py (damage, kill, heal), forms.py (transform), memory.py (remember, forget)
    "dg_olc.py": "olc.py",  # trigedit
    "dg_scripts.py": "language.py",  # the DG commands a script line runs (set, eval, wait, remote ...); the pulse
    # checks move to events.py
    "dg_triggers.py": "events.py",
    "dg_variables.py": "variables.py",  # with vars.py: the Variables store and %variable% substitution
    "vars.py": "variables.py",
    "dg_wizcmd.py": "wizard.py",  # attach, detach, tstat, tcheck, vdelete, the script parts of stat
    "fields.py": "fields/",  # per class (G6): fields/character.py, fields/object.py, fields/room.py
    "run.py": "interpreter.py",
    "errors.py": "diagnostics.py",  # the running context, script_log, compile errors
    "program.py": "program.py",  # stays
}

# ---- classes ---------------------------------------------------------------------------------------------------

CLASSES = {
    # the language
    "program": "Program",
    "line": "Line",
    "keyword": "Keyword",
    "command_node": "CommandNode",
    "branch": "Branch",
    "if_node": "IfNode",
    "while_node": "WhileNode",
    "label": "Label",
    "switch_node": "SwitchNode",
    "break_node": "BreakNode",
    "diagnostic": "Diagnostic",
    "link": "Link",
    "var_ref": "VariableRef",
    "text_template": "Template",
    "kind": "ExpressionKind",
    "expression": "Expression",
    # running
    "block_role": "BlockRole",
    "frame": "Frame",
    "run_state": "RunState",
    "run_result": "RunResult",
    "command_result": "CommandResult",
    "command_call": "CommandCall",
    "dg_run_ctx": "RunContext",
    # variables and scripts
    "variable": "Variable",
    "var_store": "Variables",
    "script_data": "Scripts",  # becomes the component (G2), its storage on the entity
    "script_memory": "None",  # mob memory: a list of (id, command) on the Scripts component
    "Trigger": "Trigger",  # stays; the instance
    "trig_index_data": "TriggerPrototype",  # with the prototype Trigger folded in (G3)
    "trigger_editor": "TriggerEditor",
    # owners and UIDs
    "owner_kind": "OwnerKind",
    "script_owner": "OwnerRef",  # a waiting script's owner, by kind and UID
    "dg_gods": "Gods",  # valid_dg_target's who-counts
    # the scheduler
    "event": "ScheduledEvent",
    "queue": "None",  # a heap in the Scheduler
    "q_element": "None",
    "field_query": "FieldQuery",
}

# ---- functions: old -> new --------------------------------------------------------------------------------------

FUNCTIONS = {
    # messages.py
    "sub_write": "messages.write_with_names",  # ~name and /name substitution, to a character or around it
    "send_to_zone": "messages.send_to_zone",
    # triggers.py
    "owner_type": "owner.trigger_kind()",  # MOB_TRIGGER, OBJ_TRIGGER, WLD_TRIGGER
    "trig_data_copy": "Trigger.copy_from",
    "read_trigger": "TriggerPrototype.spawn",
    "dg_attach_proto_trigger": "triggers.read_trigger_line",  # a prototype's "T <vnum>" line
    "assign_triggers": "owner.scripts.assign_from_prototype()",
    "find_trigger": "world.trigger_prototypes.find",
    "trig_get_vnum": "Trigger.vnum",
    "trigger_ready": "Trigger.is_ready",
    # expressions.py
    "eval_op": "expressions.apply_operator",
    "evaluate": "Expression.evaluate",
    "eval_expr": "expressions.evaluate_text",
    "is_true": "expressions.is_true",
    "case_matches": "expressions.case_matches",
    "compile_template": "Template.compile",
    "compile_expression": "Expression.compile",
    "matching_quote": "expressions.matching_quote",
    # scheduler.py
    "event_init": "Scheduler()",  # world.events
    "queue_empty": "Scheduler.is_empty",
    "event_create": "Scheduler.schedule",
    "event_cancel": "Scheduler.cancel",
    "event_process": "Scheduler.run_due",
    "event_time": "Scheduler.pulses_left",
    # uids.py
    "uid_text": "uids.uid_text",  # G7 gives it the new format
    "find_char": "uids.character_by_uid",
    "find_obj": "uids.object_by_uid",
    "find_room": "uids.room_by_uid",
    "find_uid_name": "uids.name_of_uid",
    "trgvar_in_room": "uids.players_in_room",
    # owners/: each kind's way of finding things by name
    "get_char_by_obj": "Object.find_character",
    "get_char_by_room": "Room.find_character",
    "get_obj_by_obj": "Object.find_object",
    "get_obj_by_room": "Room.find_object",
    "get_char_near_obj": "Object.find_character_near",
    "get_obj_near_obj": "Object.find_object_near",
    "get_char_in_room": "Room.find_character_in",
    "get_obj_in_room": "Room.find_object_in",
    "get_char": "uids.find_character_anywhere",
    "get_obj": "uids.find_object_anywhere",
    "get_room": "uids.find_room",
    "item_in_list": "uids.count_items",
    "get_obj_in_list": "uids.find_in_list",
    "get_object_in_equip": "Character.find_worn",
    "find_eq_pos_script": "uids.wear_position",
    "can_wear_on_pos": "Object.can_be_worn_at",
    # scripts.py (the component, G2)
    "dg_ensure_script": "owner.scripts (made when first used)",
    "copy_proto_script": "owner.scripts.copy_prototype_from",
    "extract_trigger": "Trigger.extract",
    "free_extracted_triggers": "triggers.free_extracted",
    "extract_script": "owner.scripts.extract",
    "delete_variables": "variables.delete_saved",  # a player's saved script variables
    "add_trigger": "owner.scripts.attach",
    "remove_trigger": "owner.scripts.detach",
    # registry.py
    "char_register": "registry.register_character",
    "char_unregister": "registry.unregister_character",
    "obj_register": "registry.register_object",
    "obj_unregister": "registry.unregister_object",
    "dg_new_mob_uid": "registry.new_mob_id",
    "dg_new_obj_uid": "registry.new_object_id",
    "dg_log_uid_stats": "registry.log_id_stats",
    "str_str": "registry.contains_nocase",
    # effects.py
    "dg_room_of_obj": "Object.room",  # E4's property (the same walk)
    "obj_room": "Object.room",  # errors.py's copy of it
    "do_dg_cast": "effects.cast",
    "do_dg_affect": "effects.affect",
    "script_damage": "effects.damage",
    "dg_door_apply": "effects.change_door",
    # language.py (the DG commands)
    "script_trigger_check": "events.check_random_triggers",
    "check_time_triggers": "events.check_hour_triggers",
    "schedule_wait": "interpreter.schedule_wait",
    "process_eval": "language.evaluate_command",
    "run_command": "language.run_command",
    # variables.py
    "add_var": "Variables.set",
    "find_replacement": "variables.replacement",
    "plain_variable": "variables.plain_value",
    "render": "Template.render",
    "var_subst": "variables.substitute",
    # diagnostics.py
    "dg_ctx_begin": "diagnostics.begin",
    "dg_ctx_set_line": "diagnostics.at_line",
    "dg_context": "diagnostics.context_text",
    "script_log": "diagnostics.script_log",
    "report_compile_errors": "diagnostics.report_compile_errors",
    # interpreter.py
    "script_driver": "interpreter.run",
    # wizard.py
    "trig_type_names": "triggers.type_names",
    "do_sstat_room": "wizard.stat_room_scripts",
    "do_sstat_object": "wizard.stat_object_scripts",
    "do_sstat_character": "wizard.stat_character_scripts",
    # program.py
    "keyword_name": "Keyword.text",
    "lex": "Program.read",
    "parse": "Program.parse",
    "readable_wait": "program.readable_wait",
    # olc.py
    "start_trigger_editor": "olc.start_trigger_editor",
    "format_script": "olc.format_script",
    # fields/ (G6): char_field/obj_field/room_field become entity.script_field(name, arg)
    "char_field": "Character.script_field",
    "obj_field": "Object.script_field",
    "room_field": "Room.script_field",
    # the object and room command interpreters
    "obj_command_interpreter": "Object.run_script_command",
    "wld_command_interpreter": "Room.run_script_command",
    # events.py helpers kept public
    "add_char_uid_var": "Trigger.set_character_variable",
    "add_obj_uid_var": "Trigger.set_object_variable",
    "valid_dg_target": "events.is_valid_target",
    "word_check": "events.word_matches",
    "is_substring": "events.is_substring",
    "find_nocase": "events.find_nocase",
}

# ---- dispatch: the *_mtrigger/_otrigger/_wtrigger functions as events (G5) --------------------------------------
# One event per thing that happens. Where several owner kinds fire for one happening, the event runs them in the
# order the game's call sites do today (each call site checked at G5; a site calling only some kinds keeps that).

EVENTS = {
    "greet_mtrigger": "events.greet",  # (actor, direction): mobs in the room
    "greet_memory_mtrigger": "events.greet_remembered",
    "entry_mtrigger": "events.entry",  # (mob): a mob entering a room
    "entry_memory_mtrigger": "events.entry_remembered",
    "enter_wtrigger": "events.enter",  # (room, actor, direction)
    "leave_mtrigger": "events.leave",  # (actor, direction): mobs, objects in the room, the room
    "leave_otrigger": "events.leave",
    "leave_wtrigger": "events.leave",
    "command_mtrigger": "events.command",  # (actor, command, argument) -> whether a trigger took it
    "command_otrigger": "events.command",
    "command_wtrigger": "events.command",
    "speech_mtrigger": "events.speech",  # (actor, text)
    "speech_wtrigger": "events.speech",
    "act_mtrigger": "events.act",
    "bribe_mtrigger": "events.bribe",
    "fight_mtrigger": "events.fight",
    "hitprcnt_mtrigger": "events.hit_percent",
    "receive_mtrigger": "events.receive",
    "death_mtrigger": "events.death",
    "load_mtrigger": "events.load",  # (character or object)
    "load_otrigger": "events.load",
    "cast_mtrigger": "events.cast",  # (actor, victim, object, spell)
    "cast_otrigger": "events.cast",
    "cast_wtrigger": "events.cast",
    "door_mtrigger": "events.door",  # (actor, subcommand, direction)
    "door_wtrigger": "events.door",
    "get_otrigger": "events.get",
    "wear_otrigger": "events.wear",
    "remove_otrigger": "events.remove",
    "drop_otrigger": "events.drop",  # (object, actor): the object, then the room
    "drop_wtrigger": "events.drop",
    "give_otrigger": "events.give",
    "consume_otrigger": "events.consume",
    "timer_otrigger": "events.timer",
    "reset_wtrigger": "events.reset",
    # driven by the pulses (events.check_random_triggers / check_hour_triggers), not by the game's code
    "random_mtrigger": "events.random",
    "random_otrigger": "events.random",
    "random_wtrigger": "events.random",
    "time_mtrigger": "events.hour",
    "time_otrigger": "events.hour",
    "time_wtrigger": "events.hour",
}

# ---- the commands (G4): mob/object/room triples, one implementation each -------------------------------------------
# Each script command keeps its name in the command table (msend, osend, wsend ...); the three call one function
# with the owner, whose kind-specific parts (finding the victim, the log text, the mob's charm check) are its own.

COMMANDS = {
    "echo": ("do_mecho", "do_oecho", "do_wecho"),
    "echoaround": ("do_mechoaround", "do_osend:echoaround", "do_wsend:echoaround"),
    "send": ("do_msend", "do_osend", "do_wsend"),
    "zoneecho": ("do_mzoneecho", "do_ozoneecho", "do_wzoneecho"),
    "asound": ("do_masound", "do_oasound", "do_wasound"),
    "recho": ("do_mrecho", "do_orecho", "do_wrecho"),
    "load": ("do_mload", "do_dgoload", "do_wload"),
    "purge": ("do_mpurge", "do_opurge", "do_wpurge"),
    "teleport": ("do_mteleport", "do_oteleport", "do_wteleport"),
    "force": ("do_mforce", "do_oforce", "do_wforce"),
    "damage": ("do_mdamage", "do_odamage", "do_wdamage"),
    "door": ("do_mdoor", "do_odoor", "do_wdoor"),
    "at": ("do_mat", "do_oat", "do_wat"),
    "goto": ("do_mgoto", "do_ogoto", None),
    "transform": ("do_mtransform", "do_otransform", None),
    # one kind only, kept as they are (renamed into commands/): mheal, mkill, mjunk, mremember, mforget, mfollow,
    # otimer, osetval, dupe, weffect
}

# commands of one kind only, and the wizard's: they keep their do_ names (the command table's, as every command in
# the game has), moving into commands/ or wizard.py
KEPT = ["do_mheal", "do_mkill", "do_mjunk", "do_mremember", "do_mforget", "do_mfollow", "do_otimer", "do_dupe",
        "do_osetval", "do_weffect", "do_attach", "do_detach", "do_vdelete", "do_tstat", "do_tcheck"]  # fmt: skip
