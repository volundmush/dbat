"""OasisOLC, objects, as libs/dbat/src/olc/oedit.cpp: the object editor, a copy of an object prototype put into the
world on saving, or (iedit) of one object in the game, put back into it on quitting. (Original author: Levork;
Harvey Gilpin, George Greer.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.command import acmd
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_GRGOD,
    ADMLVL_IMMORT,
    ADMLVL_IMPL,
    APPLY_FEAT,
    APPLY_SKILL,
    CON_IEDIT,
    CON_OEDIT,
    CON_PLAYING,
    CONTEXT_OEDIT_ACTDESC,
    CONTEXT_OEDIT_APPLY,
    CONTEXT_OEDIT_APPLYMOD,
    CONTEXT_OEDIT_CONFIRM_SAVESTRING,
    CONTEXT_OEDIT_COST,
    CONTEXT_OEDIT_COSTPERDAY,
    CONTEXT_OEDIT_EDIT_NAMELIST,
    CONTEXT_OEDIT_EXTRADESC_DESCRIPTION,
    CONTEXT_OEDIT_EXTRADESC_KEY,
    CONTEXT_OEDIT_EXTRADESC_MENU,
    CONTEXT_OEDIT_EXTRAS,
    CONTEXT_OEDIT_LEVEL,
    CONTEXT_OEDIT_LONGDESC,
    CONTEXT_OEDIT_MAIN_MENU,
    CONTEXT_OEDIT_PERM,
    CONTEXT_OEDIT_PROMPT_APPLY,
    CONTEXT_OEDIT_SHORTDESC,
    CONTEXT_OEDIT_TIMER,
    CONTEXT_OEDIT_TYPE,
    CONTEXT_OEDIT_VALUE_1,
    CONTEXT_OEDIT_VALUE_2,
    CONTEXT_OEDIT_VALUE_3,
    CONTEXT_OEDIT_VALUE_4,
    CONTEXT_OEDIT_WEAR,
    CONTEXT_OEDIT_WEIGHT,
    ITEM_ARMOR,
    ITEM_BOARD,
    ITEM_CONTAINER,
    ITEM_CONTROL,
    ITEM_DRINKCON,
    ITEM_FOOD,
    ITEM_FOUNTAIN,
    ITEM_HATCH,
    ITEM_KEY,
    ITEM_LIGHT,
    ITEM_MONEY,
    ITEM_NOTE,
    ITEM_PORTAL,
    ITEM_POTION,
    ITEM_SCROLL,
    ITEM_STAFF,
    ITEM_VEHICLE,
    ITEM_WAND,
    ITEM_WEAPON,
    ITEM_WINDOW,
    ITEM_WORN,
    LOG_BRF,
    LOG_CMP,
    MATERIAL_STEEL,
    MAX_ARMOR_TYPES,
    MAX_CRIT_TYPE,
    MAX_MESSAGE_LENGTH,
    MAX_OBJ_AFFECT,
    MAX_SPELLS,
    MAX_WEAPON_TYPES,
    NUM_APPLIES,
    NUM_ATTACK_TYPES,
    NUM_ITEM_TYPES,
    NUM_LIQ_TYPES,
    NUM_MATERIALS,
    NUM_OBJ_VAL_POSITIONS,
    NUM_SIZES,
    OBJ_TRIGGER,
    SIZE_MEDIUM,
    SKILL_TABLE_SIZE,
    SPELLBOOK_SIZE,
    VAL_ALL_HEALTH,
    VAL_ALL_MATERIAL,
    VAL_ALL_MAXHEALTH,
    WEAPON_TYPE_UNARMED,
    AffFlag,
    ExtraFlag,
    PlayerFlag,
    SkillKind,
    WearFlag,
    act_to,
    affected_bits,
    apply_types,
    armor_type,
    crit_type,
    drinks,
    extra_bits,
    item_types,
    material_names,
    size_names,
    weapon_type,
    wear_bits,
)
from dbat.db.boards import create_new_board, locate_board, save_board
from dbat.db.world.objects import save_objects
from dbat.dg.dg_db_scripts import assign_triggers
from dbat.dg.dg_handler import copy_proto_script, extract_script
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_invis_level,
    char_get_olc_zone,
    obj_by_id,
    obj_get_sitting,
    obj_get_target,
    obj_get_user,
    obj_set_sitting,
    obj_set_target,
    obj_set_user,
)
from dbat.entities.affect import affect_checked_specific
from dbat.entities.character_utils import char_get_level, char_get_name, char_plr_set, send_to_char
from dbat.entities.iterate import each_obj
from dbat.entities.object_utils import obj_container_flags, obj_extra_toggle, obj_get_sbinfo, obj_wear_toggle
from dbat.entities.objects import clear_object, obj_assign, obj_get_vnum, obj_make_sbinfo, obj_proto_of
from dbat.entities.relocate import obj_weight_changed
from dbat.name_table import type_name
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.olc.extra_desc import extra_desc_editor, extra_desc_style
from dbat.olc.genobj import add_object, copy_object, delete_object
from dbat.olc.genolc import olc_list_columns, text_or_undefined
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.limits import (
    MAX_CONTAINER_SIZE,
    MAX_OBJ_COST,
    MAX_OBJ_RENT,
    MAX_OBJ_TIMER,
    MAX_OBJ_WEIGHT,
    MAX_WEAPON_NDICE,
    MAX_WEAPON_SDICE,
)
from dbat.olc.modify import smash_tilde, string_write, text_slot
from dbat.olc.oasis import clear_screen
from dbat.olc.script_editor import script_editor
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, olc_session, open_session, yes_or_no
from dbat.structs import GameWorld, descriptor_data, extra_descr_data, obj_data, obj_vnum, zone_data
from dbat.systems.feats import find_feat_num
from dbat.systems.spell_parser import find_skill_num, skill_type
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import parse_int, search_replace
from dbat.vnum import raw_or_none
lazy from dbat.systems.fight import attack_hit_text

__all__ = ["object_editor", "start_iedit", "start_object_editor"]

_INT_MIN, _INT_MAX = -(2**31), 2**31 - 1


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


@dataclass(frozen=True, slots=True)
class _number_field:
    """A number of the main menu's that is only typed: its key, prompt, and how it's kept"""

    key: str
    prompt: str
    set: Callable[[obj_data, int], None]
    context: int


def _set_timer(o: obj_data, n: int) -> None:
    o.timer = _limit(n, -1 if o.type_flag == ITEM_PORTAL else 0, MAX_OBJ_TIMER)


_NUMBERS = (
    _number_field(
        "8", "Enter weight : ", lambda o, n: setattr(o, "weight", _limit(n, 0, MAX_OBJ_WEIGHT)), CONTEXT_OEDIT_WEIGHT
    ),
    _number_field(
        "9", "Enter cost : ", lambda o, n: setattr(o, "cost", _limit(n, 0, MAX_OBJ_COST)), CONTEXT_OEDIT_COST
    ),
    _number_field(
        "a",
        "Enter cost per day : ",
        lambda o, n: setattr(o, "cost_per_day", _limit(n, 0, MAX_OBJ_RENT)),
        CONTEXT_OEDIT_COSTPERDAY,
    ),
    _number_field("b", "Enter timer : ", _set_timer, CONTEXT_OEDIT_TIMER),
    _number_field("m", "Enter new minimum level: ", lambda o, n: setattr(o, "level", max(n, 0)), CONTEXT_OEDIT_LEVEL),
)


@dataclass(frozen=True, slots=True)
class _text_field:
    """A text of the main menu's: its key, prompt, and the field it's kept in"""

    key: str
    prompt: str
    field: str
    context: int


_TEXTS = (
    _text_field("1", "Enter namelist : ", "name", CONTEXT_OEDIT_EDIT_NAMELIST),
    _text_field("2", "Enter short desc : ", "short_description", CONTEXT_OEDIT_SHORTDESC),
    _text_field("3", "Enter long desc :-\r\n| ", "description", CONTEXT_OEDIT_LONGDESC),
)


def _show_extra_desc(g: GameWorld, d: descriptor_data, desc: extra_descr_data, has_next: bool) -> None:
    clear_screen(g, d)
    write_to_output(g, d, str_format(
        "Extra desc menu\r\n@g1@n) Keyword: @y{}@n\r\n@g2@n) Description:\r\n@y{}@n\r\n@g3@n) Goto next description: {}\r\n@g0@n) Quit\r\nEnter choice : ",
        desc.keyword or "<NONE>", desc.description or "<NONE>", "Set." if has_next else "Not set."))  # fmt: skip


_EXTRA_DESCS = extra_desc_style(
    show=_show_extra_desc,
    keyword_prompt="Enter keywords, separated by spaces :-\r\n| ",
    description_prompt="Enter the extra description:\r\n\r\n",
    says_unfinished=False,
    others_leave=False,
    contexts=(CONTEXT_OEDIT_EXTRADESC_MENU, CONTEXT_OEDIT_EXTRADESC_KEY, CONTEXT_OEDIT_EXTRADESC_DESCRIPTION),
)

# What the editor is asking
(_MAIN_MENU, _CONFIRM_SAVE, _COPY, _CONFIRM_DELETE, _TEXT, _NUMBER, _ACTION_DESC, _TYPE, _EXTRAS, _WEAR, _MATERIAL, _PERM,
 _SIZE, _VALUE, _PROMPT_APPLY, _APPLY, _APPLY_MOD, _APPLY_SPEC, _PROMPT_SPELLBOOK, _SPELLBOOK, _EXTRA_DESCS_MODE,
 _SCRIPT) = range(22)  # fmt: skip

type _list_menu = Callable[[GameWorld, descriptor_data, object_editor], None]


# ---- the lists the menus choose from ----


def _type_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, item_types, NUM_ITEM_TYPES, 0, " ", 3)
    write_to_output(g, d, "\r\nEnter object type : ")


def _extras_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, extra_bits, ExtraFlag.count(), 1, " ", 3)
    write_to_output(
        g,
        d,
        str_format(
            "\r\nObject flags: @c{}@n\r\nEnter object extra flag (0 to quit) : ",
            (e.obj.extra_flags.label_list() or "None "),
        ),
    )


def _wear_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, wear_bits, WearFlag.count(), 1, " ", 3)
    write_to_output(
        g,
        d,
        str_format(
            "\r\nWear flags: @c{}@n\r\nEnter wear flag, 0 to quit : ", (e.obj.wear_flags.label_list() or "None ")
        ),
    )


def _material_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, material_names, NUM_MATERIALS, 0, "", 3)
    write_to_output(g, d, "\r\n@nEnter material type : ")


def _perm_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    columns = 0
    for counter in range(1, AffFlag.count()):
        if counter == AffFlag.CHARM.bit:  # Setting aff_flag.charm on objects like this is dangerous.
            continue
        columns += 1
        write_to_output(
            g,
            d,
            str_format("@g{:>2d}@n) {:<20.20}{}", counter, affected_bits[counter], "\r\n" if not columns % 3 else ""),
        )
    write_to_output(
        g,
        d,
        str_format(
            "\r\nObject permanent flags: @c{}@n\r\nEnter object perm flag (0 to quit) : ",
            (e.obj.bitvector.label_list() or "None "),
        ),
    )


def _size_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, size_names, NUM_SIZES, 1, "", 3)
    write_to_output(g, d, "\r\nEnter object size : ")


# The lists the main menu shows for a key, and what is then asked
_LISTS: dict[str, tuple[int, _list_menu]] = {
    "5": (_TYPE, _type_menu), "6": (_EXTRAS, _extras_menu), "7": (_WEAR, _wear_menu), "n": (_MATERIAL, _material_menu),
    "p": (_PERM, _perm_menu), "y": (_SIZE, _size_menu),
}  # fmt: skip


# ---- the lists the values are chosen from ----


def _spells_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    columns = 0
    for counter in range(SKILL_TABLE_SIZE):
        if SkillKind.SPELL in skill_type(g, counter):
            columns += 1
            write_to_output(
                g,
                d,
                str_format(
                    "@g{:>2d}@n) @y{:<20.20}@n{}",
                    counter,
                    g.spell_info[counter].name,
                    "\r\n" if not columns % 3 else "",
                ),
            )
    write_to_output(g, d, "\r\n@nEnter spell choice (-1 for none) : ")


def _armor_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, armor_type, MAX_ARMOR_TYPES + 1, 0, " ", 3)
    write_to_output(g, d, "\r\nEnter armor proficiency type : ")


def _container_flags_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    write_to_output(g, d, str_format("@g1@n) CLOSEABLE\r\n@g2@n) PICKPROOF\r\n@g3@n) CLOSED\r\n@g4@n) LOCKED\r\nContainer flags: @c{}@n\r\nEnter flag, 0 to quit : ",
                                     (obj_container_flags(e.obj).mask_label_list() or "None ")))  # fmt: skip


def _liquid_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    for counter in range(NUM_LIQ_TYPES):
        write_to_output(
            g,
            d,
            str_format(
                " @g{:>2d}@n) @y{:<20.20}@n{}", counter, drinks[counter], "\r\n" if not (counter + 1) % 3 else ""
            ),
        )
    write_to_output(g, d, "\r\n@nEnter drink type : ")


def _attack_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    for counter in range(NUM_ATTACK_TYPES):
        write_to_output(
            g,
            d,
            str_format(
                "@g{:>2d}@n) {:<20.20} {}",
                counter,
                attack_hit_text[counter].singular,
                "\r\n" if not (counter + 1) % 3 else "",
            ),
        )
    write_to_output(g, d, "\r\nEnter weapon type : ")


def _weapon_type_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    olc_list_columns(g, d, weapon_type, MAX_WEAPON_TYPES + 1, 0, " ", 3)
    write_to_output(g, d, "\r\nEnter the weapon type for determining proficiencies: \r\n")


def _crit_menu(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, crit_type, MAX_CRIT_TYPE + 1, 0, " ", 3)
    write_to_output(g, d, "\r\nEnter critical type : ")


def _window_viewport(g: GameWorld, d: descriptor_data, e: object_editor) -> None:
    """A window's viewport room is asked for only when it has no vehicle; otherwise the values are done"""
    if e.obj.value[0] < 0:
        write_to_output(g, d, "What is the viewport room vnum (-1 for default location) : ")
    else:
        e.menu(g, d)


# ---- the values, as each item type has them ----

ANY_TYPE = -1  # a question or range for every item type


@dataclass(frozen=True, slots=True)
class _value_question:
    """What a value asks of an item type: a prompt, a list to choose from, or another value instead"""

    type: int
    prompt: str = ""
    show: _list_menu | None = None
    instead: int = 0  # the value asked instead of this one


@dataclass(frozen=True, slots=True)
class _value_step:
    questions: tuple[_value_question, ...] = ()
    ranges: tuple[tuple[int, int, int], ...] = ()  # (type, min, max): what a value of an item type may be
    otherwise: tuple[int, int, int] = (0, 0, 0)  # the range of the types without one
    others: int = 0  # the value the types without a question go on to; 0 for the main menu
    next: int = 0  # the value asked after this one; 0 for the main menu
    context: int | None = 0  # its help, if it has one (the unused steps' 0, as the int was)


_Q = _value_question
_VALUE_1 = (
    _Q(ITEM_LIGHT, instead=3), _Q(ITEM_SCROLL, "Spell level : "), _Q(ITEM_WAND, "Spell level : "),
    _Q(ITEM_STAFF, "Spell level : "), _Q(ITEM_POTION, "Spell level : "), _Q(ITEM_WEAPON, show=_weapon_type_menu),
    _Q(ITEM_ARMOR, "Apply to AC : "), _Q(ITEM_CONTAINER, "Max weight to contain (-1 for unlimited) : "),
    _Q(ITEM_DRINKCON, "Max drink units (-1 for unlimited) : "), _Q(ITEM_FOUNTAIN, "Max drink units (-1 for unlimited) : "),
    _Q(ITEM_FOOD, "Hours to fill stomach : "), _Q(ITEM_MONEY, "Number of zenni : "),
    _Q(ITEM_NOTE),  # quirk: meant for a language, it asks nothing, and waits for the value all the same
    _Q(ITEM_VEHICLE, "Enter room vnum of vehicle interior : "),
    _Q(ITEM_HATCH, "Enter vnum of the vehicle this hatch belongs to : "),
    _Q(ITEM_WINDOW, "Enter vnum of the vehicle this window belongs to, or -1 to specify the viewport room : "),
    _Q(ITEM_CONTROL, "Enter vnum of the vehicle these controls belong to : "),
    _Q(ITEM_PORTAL, "Which room number is the destination? : "),
    _Q(ITEM_BOARD, "Enter the minimum admin level to read this board (0 for mortals) : "),
)  # fmt: skip
_RANGES_1 = ((ITEM_WEAPON, WEAPON_TYPE_UNARMED, MAX_WEAPON_TYPES), (ITEM_CONTAINER, -1, MAX_CONTAINER_SIZE))

_VALUE_2 = (
    _Q(ITEM_SCROLL, show=_spells_menu), _Q(ITEM_POTION, show=_spells_menu), _Q(ITEM_WAND, "Max number of charges : "),
    _Q(ITEM_STAFF, "Max number of charges : "), _Q(ITEM_WEAPON, "Number of damage dice : "), _Q(ITEM_ARMOR, show=_armor_menu),
    _Q(ITEM_FOOD, instead=4), _Q(ITEM_CONTROL, "Enter Engine Type ( 1, 2, 3) : "),
    _Q(ITEM_CONTAINER, show=_container_flags_menu), _Q(ITEM_VEHICLE, show=_container_flags_menu),
    _Q(ITEM_HATCH, show=_container_flags_menu), _Q(ITEM_WINDOW, show=_container_flags_menu),
    _Q(ITEM_PORTAL, show=_container_flags_menu), _Q(ITEM_DRINKCON, "Initial drink units : "),
    _Q(ITEM_FOUNTAIN, "Initial drink units : "), _Q(ITEM_BOARD, "Minimum admin level to write (0 for mortals) : "),
)  # fmt: skip

_VALUE_3 = (
    _Q(ITEM_LIGHT, "Number of hours (0 = burnt, -1 is infinite) : "), _Q(ITEM_WAND, "Number of charges remaining : "),
    _Q(ITEM_STAFF, "Number of charges remaining : "), _Q(ITEM_WEAPON, "Size of damage dice : "),
    _Q(ITEM_ARMOR, "Max dex bonus : "), _Q(ITEM_CONTAINER, "Vnum of key to open container (-1 for no key) : "),
    _Q(ITEM_DRINKCON, show=_liquid_menu), _Q(ITEM_FOUNTAIN, show=_liquid_menu),
    _Q(ITEM_VEHICLE, "Vnum of key to unlock vehicle (-1 for no key) : "),
    _Q(ITEM_HATCH, "Vnum of key to unlock hatch (-1 for no key) : "),
    _Q(ITEM_WINDOW, "Vnum of key to unlock window (-1 for no key) : "),
    _Q(ITEM_PORTAL, "Vnum of the key to unlock portal (-1 for no key) : "),
    _Q(ITEM_BOARD, "Minimum admin level to remove messages (0 for mortals) : "),
)  # fmt: skip
_RANGES_3 = ((ITEM_WEAPON, 1, MAX_WEAPON_SDICE), (ITEM_ARMOR, 0, 100), (ITEM_WAND, 0, 20), (ITEM_STAFF, 0, 20),
             (ITEM_DRINKCON, 0, NUM_LIQ_TYPES - 1), (ITEM_FOUNTAIN, 0, NUM_LIQ_TYPES - 1), (ITEM_KEY, 0, 60000))  # fmt: skip

_VALUE_4 = (
    _Q(ITEM_WAND, show=_spells_menu), _Q(ITEM_STAFF, show=_spells_menu), _Q(ITEM_WEAPON, show=_attack_menu),
    _Q(ITEM_ARMOR, "Armor check penalty : "), _Q(ITEM_DRINKCON, "Poisoned (0 = not poison) : "),
    _Q(ITEM_FOUNTAIN, "Poisoned (0 = not poison) : "), _Q(ITEM_FOOD, "Poisoned (0 = not poison) : "),
    _Q(ITEM_VEHICLE, "What is the vehicle's appearance? (-1 for transparent) : "),
    _Q(ITEM_HATCH, "Enter default vehicle load room : "),
    _Q(ITEM_PORTAL, "What is the portal's appearance? (-1 for transparent) : "), _Q(ITEM_WINDOW, show=_window_viewport),
)  # fmt: skip
_RANGES_4 = ((ITEM_HATCH, 1, 60000), (ITEM_WAND, 1, SKILL_TABLE_SIZE - 1), (ITEM_STAFF, 1, SKILL_TABLE_SIZE - 1),
             (ITEM_WEAPON, 0, NUM_ATTACK_TYPES - 1), (ITEM_ARMOR, 0, 20))  # fmt: skip  # a penalty, kept positive

_VALUE_7 = (_Q(ITEM_WEAPON, show=_crit_menu), _Q(ITEM_ARMOR, "Arcane spell failure % : "))
_RANGES_7 = (
    (ITEM_WEAPON, 0, MAX_CRIT_TYPE),
    (ITEM_ARMOR, -100, 100),
)  # Want to allow weird armor that improves casting
_VALUE_9 = (_Q(ITEM_WEAPON, "Default crit is only on natural 20. Extend this range by: "),)
_RANGES_9 = ((ITEM_WEAPON, 0, 19),)
_VALUE_5 = (_Q(ANY_TYPE, "Enter object default quality percentage (100% MAX): "),)

# The values asked for in turn: 1 to 4, the quality (5), 7 and 9. Value 2's answers are read by hand.
_STEPS = (
    _value_step(),
    _value_step(_VALUE_1, _RANGES_1, (ANY_TYPE, _INT_MIN, _INT_MAX), 5, 2, CONTEXT_OEDIT_VALUE_1),
    _value_step(_VALUE_2, (), (0, 0, 0), 5, 3, CONTEXT_OEDIT_VALUE_2),
    _value_step(_VALUE_3, _RANGES_3, (ANY_TYPE, -32000, 60000), 5, 4, CONTEXT_OEDIT_VALUE_3),
    _value_step(_VALUE_4, _RANGES_4, (ANY_TYPE, -32000, 32000), 5, 5, CONTEXT_OEDIT_VALUE_4),
    _value_step(_VALUE_5, (), (ANY_TYPE, 1, 100), 0, 7, None),
    _value_step(),
    _value_step(_VALUE_7, _RANGES_7, (ANY_TYPE, -32000, 32000), 9, 9, None),
    _value_step(),
    _value_step(_VALUE_9, _RANGES_9, (ANY_TYPE, -32000, 32000), 0, 0, None),
)

_CONTEXTS = {
    _MAIN_MENU: CONTEXT_OEDIT_MAIN_MENU, _CONFIRM_SAVE: CONTEXT_OEDIT_CONFIRM_SAVESTRING, _ACTION_DESC: CONTEXT_OEDIT_ACTDESC,
    _TYPE: CONTEXT_OEDIT_TYPE, _EXTRAS: CONTEXT_OEDIT_EXTRAS, _WEAR: CONTEXT_OEDIT_WEAR, _PERM: CONTEXT_OEDIT_PERM,
    _PROMPT_APPLY: CONTEXT_OEDIT_PROMPT_APPLY, _APPLY: CONTEXT_OEDIT_APPLY, _APPLY_MOD: CONTEXT_OEDIT_APPLYMOD,
}  # fmt: skip


class object_editor(olc_session):
    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.vnum = obj_vnum(0)
        self.zone: zone_data | None = None
        self.obj = obj_data()
        self.changed = False
        self.individual = False  # iedit: the object is one in the game
        self.individual_id = 0  # which, by id
        self.slot = 0  # the apply or spellbook entry being edited
        self.value_number = 0  # the value being asked for, from 1
        self.text: _text_field | None = None
        self.number: _number_field | None = None
        self.extra_descs = extra_desc_editor(_EXTRA_DESCS)
        self.script = script_editor(OBJ_TRIGGER)

    def text_done(self, g: GameWorld, d: descriptor_data, action: int) -> None:
        if self.asking == _ACTION_DESC:
            self.menu(g, d)
        elif self.asking == _EXTRA_DESCS_MODE:
            self.extra_descs.text_done(g, d)

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, self.zone.number if self.zone is not None else None)

    def edit_new(self) -> None:
        obj = self.obj
        clear_object(obj)
        obj.name = "unfinished object"
        obj.description = "An unfinished object is lying here."
        obj.short_description = "an unfinished object"
        obj.wear_flags = obj.wear_flags.with_flag(WearFlag.TAKE, True)
        obj.type_flag = ITEM_WORN
        obj.value[VAL_ALL_HEALTH] = 100
        obj.value[VAL_ALL_MAXHEALTH] = 100
        obj.value[VAL_ALL_MATERIAL] = MATERIAL_STEEL
        obj.size = SIZE_MEDIUM
        self.script.triggers.clear()
        self.changed = False

    def edit_copy_of(self, g: GameWorld, proto: obj_data) -> None:
        """The prototype's copy to edit: its triggers go to the script editor, and it has none of its own"""
        copy_object(g, self.obj, proto)
        self.script.triggers = list(self.obj.proto_script)
        self.obj.script = None
        self.obj.proto_script = []
        self.changed = False

    def done(self, g: GameWorld, d: descriptor_data) -> None:
        """something was changed: back to the main menu"""
        self.changed = True
        self.menu(g, d)

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        obj = self.obj
        clear_screen(g, d)
        write_to_output(g, d, str_format(
            "-- Item number : [@c{:d}@n]\r\n@g1@n) Namelist : @y{}@n\r\n@g2@n) S-Desc   : @y{}@n\r\n@g3@n) L-Desc   :-\r\n@y{}@n\r\n@g4@n) A-Desc   :-\r\n@y{}@n@g5@n) Type        : @c{}@n\r\n@g6@n) Extra flags : @c{}@n\r\n",
            self.vnum, obj.name or "undefined", obj.short_description or "undefined", obj.description or "undefined",
            obj.action_description or "Not Set.\r\n", type_name(item_types, obj.type_flag), (obj.extra_flags.label_list() or "None ")))  # fmt: skip
        values = " ".join(str_format("{:d}", obj.value[i]) for i in range(NUM_OBJ_VAL_POSITIONS))
        write_to_output(g, d, str_format(
            "@g7@n) Wear flags  : @c{}@n\r\n@g8@n) Weight      : @c{:<4d}@n, \t@g9@n) Cost        : @c{:<4d}@n\r\n@gA@n) Cost/Day    : @c{:<4d}@n, \t@gB@n) Timer       : @c{:<4d}@n\r\n@gC@n) Values      : @c{}@n\r\n@gD@n) Applies menu@n\r\n@gE@n) Extra descriptions menu {}\r\n@gM@n) Min Level   : @c{:d}@n\r\n@gN@n) Material    : @c{}@n\r\n@gP@n) Perm Affects: @c{}@n\r\n@gS@n) Script      : @c{}@n\r\n@gT@n) Spellbook menu\r\n@gW@n) Copy object        ,\t@gX@n) Delete object\r\n@gY@n) Size        : @c{}@n\r\n@gZ@n) Wiznet      :\r\n@gQ@n) Quit\r\nEnter choice : ",
            (obj.wear_flags.label_list() or "None "), obj.weight, obj.cost, obj.cost_per_day, obj.timer, values,
            "Set.",  # quirk: always; it once asked whether the extra flags (an array) were there
            obj.level, material_names[obj.value[7]], (obj.bitvector.label_list() or "None "), "Set." if self.script.triggers else "Not Set.",
            size_names[obj.size]))  # fmt: skip
        self.asking = _MAIN_MENU

    def list(self, g: GameWorld, d: descriptor_data, shown: int, show: _list_menu) -> None:
        show(g, d, self)
        self.asking = shown

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        n = parse_int(line)
        a = self.asking
        obj = self.obj
        if a == _CONFIRM_SAVE:
            self.save_answer(g, d, line)
        elif a == _MAIN_MENU:
            self.main_menu_choice(g, d, line)
        elif a == _COPY:
            proto = obj_proto_of(g, obj_vnum(n))
            if proto is not None:
                self.edit_copy_of(g, proto)  # quirk: which counts as a change
            else:
                write_to_output(g, d, "That object does not exist.\r\n")
            self.done(g, d)
        elif a == _CONFIRM_DELETE:
            sure = yes_or_no(line)
            if sure is True:
                write_to_output(
                    g,
                    d,
                    "Object deleted.\r\n"
                    if delete_object(g, obj.item_number) is not None
                    else "Couldn't delete the object!\r\n",
                )
                leave_olc(g, d)
            elif sure is False:
                self.menu(g, d)
            else:
                write_to_output(g, d, "Please answer 'Y' or 'N': ")
        elif a == _SCRIPT:
            if not self.script.parse(g, d, line):
                self.done(g, d)
        elif a == _EXTRA_DESCS_MODE:
            if not self.extra_descs.parse(g, d, line):
                self.done(g, d)
        elif a == _TEXT:
            field = nn(self.text).field
            if getattr(obj, field):  # quirk: a text left empty can't be given one
                setattr(obj, field, text_or_undefined(smash_tilde(line)))
            self.done(g, d)
        elif a == _NUMBER:
            nn(self.number).set(obj, n)
            self.done(g, d)
        elif a == _ACTION_DESC:  # the text editor has the lines
            self.done(g, d)
        elif a == _TYPE:
            if n < 1 or n >= NUM_ITEM_TYPES:
                write_to_output(g, d, "Invalid choice, try again : ")
                return
            obj.type_flag = n
            for i in range(3, -1, -1):  # what's the boundschecking worth if we don't do this ? -- Welcor
                obj.value[i] = 0
            self.done(g, d)
        elif a == _EXTRAS:
            if n == 0:
                self.done(g, d)
            else:
                flag = ExtraFlag.from_bit(n - 1)
                if flag is not None:
                    obj_extra_toggle(obj, flag)
                _extras_menu(g, d, self)
        elif a == _WEAR:
            if n == 0:
                self.done(g, d)
            else:
                if n < 0 or n > WearFlag.count():
                    write_to_output(g, d, "That's not a valid choice!\r\n")
                elif (wflag := WearFlag.from_bit(n - 1)) is not None:
                    obj_wear_toggle(obj, wflag)
                _wear_menu(g, d, self)
        elif a == _MATERIAL:
            obj.value[7] = _limit(n, 0, NUM_MATERIALS)
            self.done(g, d)
        elif a == _PERM:
            if n == 0:
                self.done(g, d)
                return
            # Setting aff_flag.charm on objects like this is dangerous. The menu's numbers are the flags' (quirk: so the
            # last toggles bit 79, past them)
            if 0 < n <= AffFlag.count() and n != AffFlag.CHARM.bit:
                obj.bitvector = obj.bitvector.toggled_bit(n)
            _perm_menu(g, d, self)
        elif a == _SIZE:
            obj.size = _limit(n - 1, 0, NUM_SIZES - 1)
            self.done(g, d)
        elif a == _VALUE:
            if self.value_number == 2:
                self.second_value_answer(g, d, n)
            else:
                self.value_answer(g, d, n)
        elif a == _PROMPT_APPLY:
            if n == 0:
                self.done(g, d)
            elif n < 0 or n > MAX_OBJ_AFFECT:
                self.prompt_apply_menu(g, d)
            else:
                self.slot = n - 1
                self.apply_list(g, d)
        elif a == _APPLY:
            self.apply_answer(g, d, n)
        elif a == _APPLY_MOD:
            apply = obj.affected[self.slot]
            apply.modifier = n
            if apply.location in (APPLY_FEAT, APPLY_SKILL):
                write_to_output(
                    g,
                    d,
                    str_format(
                        "\r\n{}",
                        "What feat should be modified : "
                        if apply.location == APPLY_FEAT
                        else "What skill should be modified : ",
                    ),
                )
                self.asking = _APPLY_SPEC
            else:
                self.prompt_apply_menu(g, d)
        elif a == _APPLY_SPEC:
            self.apply_spec_answer(g, d, line)
        elif a == _PROMPT_SPELLBOOK:
            if n == 0:
                self.done(g, d)
            elif n < 0 or n > SPELLBOOK_SIZE:  # a slot in sbinfo[]
                self.prompt_spellbook_menu(g, d)
            else:
                self.slot = n - 1
                self.spell_list(g, d)
        elif a == _SPELLBOOK:
            self.spellbook_answer(g, d, n)

    def save_answer(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        c = line[:1]
        ch = nn(d.character)
        if c in ("y", "Y"):
            if add_object(g, self.obj, self.vnum) is None:
                mud_log("oedit_save_internally: add_object failed.")
            else:
                proto = nn(obj_proto_of(g, self.vnum))
                proto.proto_script = list(self.script.triggers)  # for new copies
                for live in list(each_obj(g)):  # and those in the game
                    if live.item_number != self.vnum:
                        continue
                    if live.script is not None:
                        extract_script(g, live)
                    copy_proto_script(proto, live)
                    assign_triggers(g, live)
            mudlog(
                g,
                LOG_CMP,
                max(ADMLVL_BUILDER, char_get_invis_level(g, ch)),
                True,
                "OLC: {} edits obj {:d}",
                char_get_name(ch),
                self.vnum,
            )
            if g.config_info.operation.auto_save_olc:
                save_objects(g, find_zone_by_thing(g, self.vnum.value))
                write_to_output(g, d, "Object saved to disk.\r\n")
            else:
                write_to_output(g, d, "Object saved to memory.\r\n")
            if self.obj.type_flag == ITEM_BOARD:
                board = locate_board(g, self.vnum)  # add_object gave the object this vnum
                if board is not None:
                    save_board(g, board)
                else:
                    create_new_board(g, self.vnum)
            leave_olc(g, d)
        elif c in ("n", "N"):
            leave_olc(g, d)
        elif c in ("a", "A"):  # abort quit
            self.menu(g, d)
        else:
            write_to_output(g, d, "Invalid choice!\r\n")
            write_to_output(g, d, "Do you wish to save your changes? : \r\n")

    def commit(self, g: GameWorld, d: descriptor_data) -> None:
        """iedit's quitting: the object in the game becomes the edited copy, but stays where it is and who uses it"""
        ch = nn(d.character)
        live = obj_by_id(g, self.individual_id)
        if live is None:  # it was extracted while being edited
            send_to_char(g, ch, "\r\nThat object no longer exists. Changes discarded.\r\n")
            leave_olc(g, d)
            return
        send_to_char(g, ch, "\r\nCommitting iedit changes.\r\n")
        if live.script is not None:  # remove any old scripts
            extract_script(g, live)
            live.script = None

        was = obj_data()
        obj_assign(was, live)
        obj_assign(live, self.obj)
        live.in_room = was.in_room
        live.carried_by = was.carried_by
        live.worn_by = was.worn_by
        live.worn_on = was.worn_on
        live.in_obj = was.in_obj
        live.contains = was.contains
        obj_set_sitting(live, obj_get_sitting(g, was))
        obj_set_user(live, obj_get_user(g, was))
        obj_set_target(live, obj_get_target(g, was))
        live.id = was.id  # the same object still: whatever refers to it by id keeps it
        obj_weight_changed(g, live, live.weight - was.weight)

        proto_vnum = obj_get_vnum(g, live)
        if proto_vnum is not None:
            copy_proto_script(nn(obj_proto_of(g, proto_vnum)), live)
            assign_triggers(g, live)
        live.extra_flags = live.extra_flags.with_flag(ExtraFlag.UNIQUE_SAVE, True)
        mudlog(g, LOG_CMP, max(ADMLVL_BUILDER, char_get_invis_level(g, ch)), True, "OLC: {} iedit a unique #{:d}", char_get_name(ch),
               raw_or_none(obj_get_vnum(g, live)))  # fmt: skip
        # quirk: without the leaving's log line
        char_plr_set(ch, PlayerFlag.WRITING, False)
        d.connected = CON_PLAYING
        act(g, "$n stops using OLC.", True, ch, None, None, act_target(act_to.room))
        d.olc = None

    def main_menu_choice(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        key = line[:1].lower()
        obj = self.obj
        t = next((t for t in _TEXTS if t.key == key), None)
        if key and t is not None:
            write_to_output(g, d, t.prompt)
            self.text = t
            self.asking = _TEXT
            return
        f = next((f for f in _NUMBERS if f.key == key), None)
        if key and f is not None:
            write_to_output(g, d, f.prompt)
            self.number = f
            self.asking = _NUMBER
            return
        if key in _LISTS:
            shown, show = _LISTS[key]
            self.list(g, d, shown, show)
            return
        if key == "q":
            if self.individual:
                self.commit(g, d)
            elif self.changed:
                write_to_output(g, d, "Do you wish to save your changes? : ")
                self.asking = _CONFIRM_SAVE
            else:
                leave_olc(g, d)
        elif key == "4":
            self.asking = _ACTION_DESC
            send_editor_help(g, d)
            write_to_output(g, d, "Enter action description:\r\n\r\n")
            if obj.action_description:
                write_to_output(g, d, obj.action_description)
            string_write(d, text_slot(obj, "action_description"), MAX_MESSAGE_LENGTH, 0)
            self.changed = True
        elif key == "c":
            for i in range(7):  # Clear any old values
                obj.value[i] = 0
            self.changed = True
            self.ask_value(g, d, 1)
        elif key == "d":
            self.prompt_apply_menu(g, d)
        elif key == "e":
            self.asking = _EXTRA_DESCS_MODE
            self.extra_descs.open(g, d, obj.ex_description)
        elif key == "s":
            if self.individual:
                write_to_output(g, d, "\r\nScripts cannot be modified on individual objects.\r\nEnter choice : ")
                return
            self.asking = _SCRIPT
            self.script.menu(g, d)
        elif key == "t":
            self.prompt_spellbook_menu(g, d)
        elif key == "w":
            if self.individual:  # it would turn this object into a different prototype
                write_to_output(g, d, "\r\nYou can't copy another object onto an individual object.\r\nEnter choice : ")
                return
            write_to_output(g, d, "Copy what object? ")
            self.asking = _COPY
        elif key == "x":  # quirk: iedit too, which deletes the object's prototype
            write_to_output(g, d, "Are you sure you want to delete this object? ")
            self.asking = _CONFIRM_DELETE
        elif key == "z":
            message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
            acmd("do_wiznet")(g, nn(d.character), message, 0, 0)
        else:
            self.menu(g, d)

    # ---- the values ----

    def ask_value(self, g: GameWorld, d: descriptor_data, n: int) -> None:
        if n == 0:
            self.menu(g, d)
            return
        self.asking = _VALUE
        self.value_number = n
        st = _STEPS[n]
        type_ = ANY_TYPE if n == 5 else self.obj.type_flag
        q = next((q for q in st.questions if q.type == type_), None)
        if q is None:
            self.ask_value(g, d, st.others)
        elif q.instead:
            self.ask_value(g, d, q.instead)
        elif q.show is not None:
            q.show(g, d, self)
        elif q.prompt:
            write_to_output(g, d, q.prompt)

    def value_answer(self, g: GameWorld, d: descriptor_data, n: int) -> None:
        st = _STEPS[self.value_number]
        type_ = self.obj.type_flag
        _, lo, hi = next((r for r in st.ranges if r[0] == type_), st.otherwise)
        if self.value_number == 4 and type_ == ITEM_ARMOR and n < 0:  # We're storing armor checks as positive numbers
            n = -n
        self.obj.value[self.value_number - 1] = _limit(n, lo, hi)
        if self.value_number == 5:
            self.obj.value[5] = hi
        if st.next == 0:
            self.done(g, d)
        else:
            self.ask_value(g, d, st.next)

    def second_value_answer(self, g: GameWorld, d: descriptor_data, n: int) -> None:
        """The second value, whose answers differ more by type than a range"""
        obj = self.obj
        t = obj.type_flag
        if t in (ITEM_SCROLL, ITEM_POTION):
            obj.value[1] = -1 if n in (0, -1) else _limit(n, 1, SKILL_TABLE_SIZE - 1)
            self.ask_value(g, d, 3)
        elif t == ITEM_CONTROL:
            obj.value[1] = _limit(n, 1, 3)
            self.ask_value(g, d, 5)
        elif t in (ITEM_CONTAINER, ITEM_VEHICLE, ITEM_WINDOW, ITEM_HATCH, ITEM_PORTAL):  # flags, toggled until 0
            if n < 0 or n > 4:
                _container_flags_menu(g, d, self)
            elif n != 0:
                obj.value[1] = obj.value[1] ^ (1 << (n - 1))
                self.changed = True
                self.ask_value(g, d, 2)
            else:
                self.ask_value(g, d, 3)
        elif t == ITEM_WEAPON:
            obj.value[1] = _limit(n, 1, MAX_WEAPON_NDICE)
            self.ask_value(g, d, 3)
        else:
            obj.value[1] = n
            self.ask_value(g, d, 3)

    # ---- the applies ----

    def prompt_apply_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        for counter in range(MAX_OBJ_AFFECT):
            apply = self.obj.affected[counter]
            if not apply.modifier:
                write_to_output(g, d, str_format(" @g{:d}@n) None.\r\n", counter + 1))
                continue
            write_to_output(
                g,
                d,
                str_format(
                    " @g{:d}@n) {:+d} to @b{}@n", counter + 1, apply.modifier, type_name(apply_types, apply.location)
                ),
            )
            if apply.location == APPLY_FEAT:
                write_to_output(g, d, str_format(" ({})", g.feat_list[apply.specific].name))
            elif apply.location == APPLY_SKILL:
                write_to_output(g, d, str_format(" ({})", g.spell_info[apply.specific].name))
            write_to_output(g, d, "\r\n")
        write_to_output(g, d, "\r\nEnter affection to modify (0 to quit) : ")
        self.asking = _PROMPT_APPLY

    def apply_list(self, g: GameWorld, d: descriptor_data) -> None:
        """The applies one can be"""
        clear_screen(g, d)
        olc_list_columns(g, d, apply_types, NUM_APPLIES, 0, " ", 3)
        write_to_output(g, d, "\r\nEnter apply type (0 is no apply) : ")
        self.asking = _APPLY

    def apply_answer(self, g: GameWorld, d: descriptor_data, n: int) -> None:
        applies = self.obj.affected
        if n == 0:
            applies[self.slot].location = 0
            applies[self.slot].modifier = 0
            self.prompt_apply_menu(g, d)
        elif n < 0 or n >= NUM_APPLIES:
            self.apply_list(g, d)
        else:
            # deny builders another of an apply already there
            if char_get_admlevel(nn(d.character)) < ADMLVL_GRGOD and any(a.location == n for a in applies):
                write_to_output(g, d, "Object already has that apply.")
                return
            applies[self.slot].location = n
            write_to_output(g, d, "Modifier : ")
            self.asking = _APPLY_MOD

    def apply_spec_answer(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        apply = self.obj.affected[self.slot]
        if line[:1].isdigit():
            apply.specific = affect_checked_specific(apply.location, parse_int(line))
        elif apply.location == APPLY_SKILL:
            skill = find_skill_num(g, line, SkillKind.SKILL)
            if skill > -1:
                apply.specific = skill
        elif apply.location == APPLY_FEAT:
            feat = find_feat_num(g, line)
            if feat > -1:
                apply.specific = feat
        else:
            apply.specific = 0
        self.prompt_apply_menu(g, d)

    # ---- the spellbook ----

    def prompt_spellbook_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        book = obj_get_sbinfo(self.obj)
        for counter in range(SPELLBOOK_SIZE):
            end = "\r\n" if not (counter + 1) % 3 else ""
            if book is not None and book[counter].spellname != 0 and book[counter].spellname < MAX_SPELLS:
                write_to_output(
                    g,
                    d,
                    str_format(
                        " @g{:>3d}@n) {:<20.20} {}", counter + 1, g.spell_info[book[counter].spellname].name, end
                    ),
                )
            else:
                write_to_output(g, d, str_format(" @g{:>3d}@n) None.{}", counter + 1, end))
        write_to_output(g, d, "\r\nEnter spell to modify (0 to quit) : ")
        self.asking = _PROMPT_SPELLBOOK

    def spell_list(self, g: GameWorld, d: descriptor_data) -> None:
        """The spells a spellbook entry can be"""
        clear_screen(g, d)
        columns = 0
        spell_only = SkillKind.SPELL
        for counter in range(SKILL_TABLE_SIZE):
            if g.spell_info[counter].skilltype == spell_only:
                columns += 1
                write_to_output(
                    g,
                    d,
                    str_format(
                        "@g{:>3d}@n) @y{:<20.20}@n{}",
                        counter,
                        g.spell_info[counter].name,
                        "\r\n" if not columns % 3 else "",
                    ),
                )
        write_to_output(g, d, "@n\r\nEnter spell number (0 is no spell) : ")
        self.asking = _SPELLBOOK

    def spellbook_answer(self, g: GameWorld, d: descriptor_data, n: int) -> None:
        if n == 0:
            book = obj_get_sbinfo(self.obj)
            if book is not None:
                book[self.slot].spellname = 0
                book[self.slot].pages = 0
            else:
                obj_make_sbinfo(self.obj)
            self.prompt_spellbook_menu(g, d)
            return
        if n < 0 or n >= SKILL_TABLE_SIZE:
            self.spell_list(g, d)
            return
        # deny builders another of a spell already there (quirk: by their level, not their admin level)
        book = obj_get_sbinfo(self.obj)
        if char_get_level(nn(d.character)) < ADMLVL_IMPL and book is not None and any(s.spellname == n for s in book):
            write_to_output(g, d, "Object already has that spell.")
            return
        book = obj_make_sbinfo(self.obj)
        book[self.slot].spellname = n
        book[self.slot].pages = max(1, g.spell_info[n].spell_level * 2)
        self.prompt_spellbook_menu(g, d)

    def help_context(self, d: descriptor_data) -> int | None:
        a = self.asking
        if a == _TEXT:
            return nn(self.text).context
        if a == _NUMBER:
            return nn(self.number).context
        if a == _VALUE:
            return _STEPS[self.value_number].context
        if a == _EXTRA_DESCS_MODE:
            return self.extra_descs.help_context()
        if a == _SCRIPT:
            return self.script.help_context()
        return _CONTEXTS.get(a)


def start_object_editor(g: GameWorld, d: descriptor_data, editor: object_editor, number: int) -> None:
    """The end of do_oasis_oedit(): the prototype (or a new object) copied into the editor, and its menu."""
    ch = nn(d.character)
    editor.vnum = obj_vnum(number)
    proto = obj_proto_of(g, editor.vnum)
    if proto is not None:
        editor.edit_copy_of(g, proto)
    else:
        editor.edit_new()
    editor.menu(g, d)
    begin_editing(g, d, CON_OEDIT)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} starts editing zone {:d} allowed zone {:d}", char_get_name(ch), nn(editor.zone).number,
           raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip


def start_iedit(g: GameWorld, d: descriptor_data, k: obj_data) -> None:
    """The end of do_iedit(): a private copy of k, as oedit makes, which isn't in the game and has no script; quirk:
    its number shows as 0"""
    ch = nn(d.character)
    editor = object_editor()
    open_session(g, d, editor, "")
    k.extra_flags = k.extra_flags.with_flag(ExtraFlag.UNIQUE_SAVE, True)
    char_plr_set(ch, PlayerFlag.WRITING, True)
    copy_object(g, editor.obj, k)
    editor.obj.script = None
    editor.individual = True
    editor.individual_id = k.id
    editor.menu(g, d)
    act(g, "$n starts using OLC.", True, ch, None, None, act_target(act_to.room))
    d.connected = CON_IEDIT
