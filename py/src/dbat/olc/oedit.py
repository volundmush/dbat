"""OasisOLC, objects, as libs/dbat/src/olc/oedit.cpp: the object editor, a copy of an object prototype put into the
world on saving, or (iedit) of one object in the game, put back into it on quitting. (Original author: Levork;
Harvey Gilpin, George Greer.)"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    MAX_ARMOR_TYPES,
    MAX_CRIT_TYPE,
    MAX_MESSAGE_LENGTH,
    MAX_OBJ_AFFECT,
    MAX_SPELLS,
    NUM_OBJ_VAL_POSITIONS,
    SKILL_TABLE_SIZE,
    SPELLBOOK_SIZE,
    VAL_ALL_HEALTH,
    VAL_ALL_MATERIAL,
    VAL_ALL_MAXHEALTH,
    VAL_CONTAINER_FLAGS,
    VAL_CONTROL_ENGINE,
    VAL_SCROLL_SPELL1,
    VAL_WEAPON_DAMDICE,
    VAL_WINDOW_UNUSED1,
    AdminLevel,
    AffFlag,
    Apply,
    AttackType,
    ConnectionState,
    ContextHelp,
    ExtraFlag,
    ItemType,
    Liquid,
    LogLevel,
    Material,
    PlayerFlag,
    ScriptType,
    Size,
    WeaponType,
    WearFlag,
    armor_type,
    crit_type,
)
from dbat.entities import Object, ObjectPrototype, Zone
from dbat.entities.affect import affect_checked_specific
from dbat.entities.flags import set_flag, toggle_flag
from dbat.entities.location import read_place
from dbat.entities.objects import clear_object, obj_assign
from dbat.net.messages import act
from dbat.olc.editor import Editor, clear_screen, text_or_undefined, wiznet_text, yes_or_no
from dbat.olc.extra_desc import ExtraDescs, ExtraDescStyle
from dbat.olc.fields import Field, FieldKind, fields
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
from dbat.olc.script_editor import ScriptList
from dbat.olc.text_editor import TextSlot, smash_tilde
from dbat.olc.widgets import FlagMenu, list_columns
from dbat.skills import Skill, Spell, is_spell, label_of
from dbat.storage import history
from dbat.storage.boards import create_board, save_board
from dbat.storage.world import save_objects
from dbat.structs import ExtraDescription, obj_vnum
from dbat.systems.feats import find_feat_num
from dbat.util.asserts import nn
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none
lazy from dbat.commands.wizard.comm import CmdWiznet
lazy from dbat.net.session import GameSession

__all__ = ["ObjectEditor", "commit_individual", "start_iedit", "start_object_editor"]

_INT_MIN, _INT_MAX = -(2**31), 2**31 - 1
_SAVE_QUESTION = "Do you wish to save your changes? : "


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


@dataclass(frozen=True, slots=True)
class _NumberField:
    """A number of the main menu's that is only typed: its key, prompt, and how it's kept"""

    key: str
    prompt: str
    set: Callable[[Object, int], None]
    context: ContextHelp


def _set_timer(o: Object, n: int) -> None:
    o.timer = _limit(n, -1 if o.type_flag == ItemType.PORTAL else 0, MAX_OBJ_TIMER)


_NUMBERS = (
    _NumberField(
        "8",
        "Enter weight : ",
        lambda o, n: setattr(o, "weight", _limit(n, 0, MAX_OBJ_WEIGHT)),
        ContextHelp.OEDIT_WEIGHT,
    ),
    _NumberField(
        "9", "Enter cost : ", lambda o, n: setattr(o, "cost", _limit(n, 0, MAX_OBJ_COST)), ContextHelp.OEDIT_COST
    ),
    _NumberField(
        "a",
        "Enter cost per day : ",
        lambda o, n: setattr(o, "cost_per_day", _limit(n, 0, MAX_OBJ_RENT)),
        ContextHelp.OEDIT_COSTPERDAY,
    ),
    _NumberField("b", "Enter timer : ", _set_timer, ContextHelp.OEDIT_TIMER),
    _NumberField(
        "m", "Enter new minimum level: ", lambda o, n: setattr(o, "level", max(n, 0)), ContextHelp.OEDIT_LEVEL
    ),
)


@dataclass(frozen=True, slots=True)
class _TextField:
    """A text of the main menu's: its key, prompt, and the field it's kept in"""

    key: str
    prompt: str
    field: str
    context: ContextHelp


_TEXTS = (
    _TextField("1", "Enter namelist : ", "name", ContextHelp.OEDIT_EDIT_NAMELIST),
    _TextField("2", "Enter short desc : ", "short_description", ContextHelp.OEDIT_SHORTDESC),
    _TextField("3", "Enter long desc :-\r\n| ", "description", ContextHelp.OEDIT_LONGDESC),
)


def _show_extra_desc(d: GameSession, desc: ExtraDescription, has_next: bool) -> None:
    clear_screen(d)
    d.send(
        f"Extra desc menu\r\n@g1@n) Keyword: @y{desc.keyword or '<NONE>'}@n\r\n@g2@n) Description:\r\n"
        f"@y{desc.description or '<NONE>'}@n\r\n"
        f"@g3@n) Goto next description: {'Set.' if has_next else 'Not set.'}\r\n@g0@n) Quit\r\nEnter choice : "
    )


_EXTRA_DESCS = ExtraDescStyle(
    show=_show_extra_desc,
    keyword_prompt="Enter keywords, separated by spaces :-\r\n| ",
    description_prompt="Enter the extra description:\r\n\r\n",
    says_unfinished=False,
    others_leave=False,
    contexts=(
        ContextHelp.OEDIT_EXTRADESC_MENU,
        ContextHelp.OEDIT_EXTRADESC_KEY,
        ContextHelp.OEDIT_EXTRADESC_DESCRIPTION,
    ),
)

type _list_menu = Callable[[ObjectEditor], None]


# ---- the lists the menus choose from ----


def _type_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    list_columns(e, ItemType.labels(), len(ItemType), 0, " ", 3)
    e.send("\r\nEnter object type : ")


def _material_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    list_columns(e, Material.labels(), len(Material), 0, "", 3)
    e.send("\r\n@nEnter material type : ")


def _perm_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    columns = 0
    for counter in range(1, AffFlag.count()):
        if counter == AffFlag.CHARM.bit:  # Setting aff_flag.charm on objects like this is dangerous.
            continue
        columns += 1
        e.send(
            f"@g{counter:>2}@n) {AffFlag.labels()[counter]:<20.20}{'\r\n' if not columns % 3 else ''}",
        )
    e.send(
        f"\r\nObject permanent flags: @c{e.obj.bitvector.label_list() or 'None '}@n\r\nEnter object perm flag (0 to "
        "quit) : ",
    )


def _size_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    list_columns(e, Size.labels(), len(Size), 1, "", 3)
    e.send("\r\nEnter object size : ")


# ---- the lists the values are chosen from ----


def _spells_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    columns = 0
    for counter in range(SKILL_TABLE_SIZE):
        if is_spell(counter):
            columns += 1
            e.send(
                f"@g{counter:>2}@n) @y{label_of(counter):<20.20}@n{'\r\n' if not columns % 3 else ''}",
            )
    e.send("\r\n@nEnter spell choice (-1 for none) : ")


def _armor_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    list_columns(e, armor_type, MAX_ARMOR_TYPES + 1, 0, " ", 3)
    e.send("\r\nEnter armor proficiency type : ")


def _container_flags_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    flags = e.obj.container_flags().mask_label_list() or "None "
    e.send(
        "@g1@n) CLOSEABLE\r\n@g2@n) PICKPROOF\r\n@g3@n) CLOSED\r\n@g4@n) LOCKED\r\n"
        f"Container flags: @c{flags}@n\r\nEnter flag, 0 to quit : "
    )


def _liquid_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    for counter in Liquid:
        e.send(
            f" @g{counter.id:>2}@n) @y{counter.label:<20.20}@n{'\r\n' if not (counter.id + 1) % 3 else ''}",
        )
    e.send("\r\n@nEnter drink type : ")


def _attack_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    for a in AttackType.of_weapons():
        e.send(
            f"@g{a.number():>2}@n) {a.label:<20.20} {'\r\n' if not (a.number() + 1) % 3 else ''}",
        )
    e.send("\r\nEnter weapon type : ")


def _weapon_type_menu(e: ObjectEditor) -> None:
    list_columns(e, WeaponType.labels(), len(WeaponType), 0, " ", 3)
    e.send("\r\nEnter the weapon type for determining proficiencies: \r\n")


def _crit_menu(e: ObjectEditor) -> None:
    e.clear_screen()
    list_columns(e, crit_type, MAX_CRIT_TYPE + 1, 0, " ", 3)
    e.send("\r\nEnter critical type : ")


def _window_viewport(e: ObjectEditor) -> None:
    """A window's viewport room is asked for only when it has no vehicle; otherwise the values are done"""
    if e.obj.value[VAL_WINDOW_UNUSED1] < 0:
        e.send("What is the viewport room vnum (-1 for default location) : ")
    else:
        e.menu()


# ---- the values, as each item type has them ----

ANY_TYPE = None  # a question or range for every item type
_SECOND_VALUE = 1  # where oedit's second value goes, for the types it asks no question of


@dataclass(frozen=True, slots=True)
class _ValueQuestion:
    """What a value asks of an item type: a prompt, a list to choose from, or another value instead"""

    type: ItemType | None
    prompt: str = ""
    show: _list_menu | None = None
    instead: int = 0  # the value asked instead of this one


@dataclass(frozen=True, slots=True)
class _ValueStep:
    questions: tuple[_ValueQuestion, ...] = ()
    ranges: tuple[tuple[ItemType, int, int], ...] = ()  # (type, min, max): what a value of an item type may be
    otherwise: tuple[int, int] = (0, 0)  # the range of the types without one
    others: int = 0  # the value the types without a question go on to; 0 for the main menu
    next: int = 0  # the value asked after this one; 0 for the main menu
    context: ContextHelp | None = None  # its help, if it has one


_Q = _ValueQuestion
_VALUE_1 = (
    _Q(ItemType.LIGHT, instead=3),
    _Q(ItemType.SCROLL, "Spell level : "),
    _Q(ItemType.WAND, "Spell level : "),
    _Q(ItemType.STAFF, "Spell level : "),
    _Q(ItemType.SENSU, "Spell level : "),
    _Q(ItemType.WEAPON, show=_weapon_type_menu),
    _Q(ItemType.ARMOR, "Apply to AC : "),
    _Q(ItemType.CONTAINER, "Max weight to contain (-1 for unlimited) : "),
    _Q(ItemType.DRINK_CONTAINER, "Max drink units (-1 for unlimited) : "),
    _Q(ItemType.FOUNTAIN, "Max drink units (-1 for unlimited) : "),
    _Q(ItemType.FOOD, "Hours to fill stomach : "),
    _Q(ItemType.MONEY, "Number of zenni : "),
    _Q(ItemType.VEHICLE, "Enter room vnum of vehicle interior : "),
    _Q(ItemType.HATCH, "Enter vnum of the vehicle this hatch belongs to : "),
    _Q(ItemType.WINDOW, "Enter vnum of the vehicle this window belongs to, or -1 to specify the viewport room : "),
    _Q(ItemType.CONTROL, "Enter vnum of the vehicle these controls belong to : "),
    _Q(ItemType.PORTAL, "Which room number is the destination? : "),
    _Q(ItemType.BOARD, "Enter the minimum admin level to read this board (0 for mortals) : "),
)
_RANGES_1 = (
    (ItemType.WEAPON, WeaponType.UNARMED.id, len(WeaponType) - 1),
    (ItemType.CONTAINER, -1, MAX_CONTAINER_SIZE),
)

_VALUE_2 = (
    _Q(ItemType.SCROLL, show=_spells_menu),
    _Q(ItemType.SENSU, show=_spells_menu),
    _Q(ItemType.WAND, "Max number of charges : "),
    _Q(ItemType.STAFF, "Max number of charges : "),
    _Q(ItemType.WEAPON, "Number of damage dice : "),
    _Q(ItemType.ARMOR, show=_armor_menu),
    _Q(ItemType.FOOD, instead=4),
    _Q(ItemType.CONTROL, "Enter Engine Type ( 1, 2, 3) : "),
    _Q(ItemType.CONTAINER, show=_container_flags_menu),
    _Q(ItemType.VEHICLE, show=_container_flags_menu),
    _Q(ItemType.HATCH, show=_container_flags_menu),
    _Q(ItemType.WINDOW, show=_container_flags_menu),
    _Q(ItemType.PORTAL, show=_container_flags_menu),
    _Q(ItemType.DRINK_CONTAINER, "Initial drink units : "),
    _Q(ItemType.FOUNTAIN, "Initial drink units : "),
    _Q(ItemType.BOARD, "Minimum admin level to write (0 for mortals) : "),
)

_VALUE_3 = (
    _Q(ItemType.LIGHT, "Number of hours (0 = burnt, -1 is infinite) : "),
    _Q(ItemType.WAND, "Number of charges remaining : "),
    _Q(ItemType.STAFF, "Number of charges remaining : "),
    _Q(ItemType.WEAPON, "Size of damage dice : "),
    _Q(ItemType.ARMOR, "Max dex bonus : "),
    _Q(ItemType.CONTAINER, "Vnum of key to open container (-1 for no key) : "),
    _Q(ItemType.DRINK_CONTAINER, show=_liquid_menu),
    _Q(ItemType.FOUNTAIN, show=_liquid_menu),
    _Q(ItemType.VEHICLE, "Vnum of key to unlock vehicle (-1 for no key) : "),
    _Q(ItemType.HATCH, "Vnum of key to unlock hatch (-1 for no key) : "),
    _Q(ItemType.WINDOW, "Vnum of key to unlock window (-1 for no key) : "),
    _Q(ItemType.PORTAL, "Vnum of the key to unlock portal (-1 for no key) : "),
    _Q(ItemType.BOARD, "Minimum admin level to remove messages (0 for mortals) : "),
)
_RANGES_3 = (
    (ItemType.WEAPON, 1, MAX_WEAPON_SDICE),
    (ItemType.ARMOR, 0, 100),
    (ItemType.WAND, 0, 20),
    (ItemType.STAFF, 0, 20),
    (ItemType.DRINK_CONTAINER, 0, len(Liquid) - 1),
    (ItemType.FOUNTAIN, 0, len(Liquid) - 1),
    (ItemType.KEY, 0, 60000),
)

_VALUE_4 = (
    _Q(ItemType.WAND, show=_spells_menu),
    _Q(ItemType.STAFF, show=_spells_menu),
    _Q(ItemType.WEAPON, show=_attack_menu),
    _Q(ItemType.ARMOR, "Armor check penalty : "),
    _Q(ItemType.DRINK_CONTAINER, "Poisoned (0 = not poison) : "),
    _Q(ItemType.FOUNTAIN, "Poisoned (0 = not poison) : "),
    _Q(ItemType.FOOD, "Poisoned (0 = not poison) : "),
    _Q(ItemType.VEHICLE, "What is the vehicle's appearance? (-1 for transparent) : "),
    _Q(ItemType.HATCH, "Enter default vehicle load room : "),
    _Q(ItemType.PORTAL, "What is the portal's appearance? (-1 for transparent) : "),
    _Q(ItemType.WINDOW, show=_window_viewport),
)
_RANGES_4 = (
    (ItemType.HATCH, 1, 60000),
    (ItemType.WAND, 1, SKILL_TABLE_SIZE - 1),
    (ItemType.STAFF, 1, SKILL_TABLE_SIZE - 1),
    (ItemType.WEAPON, 0, len(AttackType.of_weapons()) - 1),
    (ItemType.ARMOR, 0, 20),
)  # a penalty, kept positive

_VALUE_7 = (_Q(ItemType.WEAPON, show=_crit_menu), _Q(ItemType.ARMOR, "Arcane spell failure % : "))
_RANGES_7 = (
    (ItemType.WEAPON, 0, MAX_CRIT_TYPE),
    (ItemType.ARMOR, -100, 100),
)  # Want to allow weird armor that improves casting
_VALUE_9 = (_Q(ItemType.WEAPON, "Default crit is only on natural 20. Extend this range by: "),)
_RANGES_9 = ((ItemType.WEAPON, 0, 19),)
_VALUE_5 = (_Q(ANY_TYPE, "Enter object default quality percentage (100% MAX): "),)

# The values asked for in turn: 1 to 4, the quality (5), 7 and 9. Value 2's answers are read by hand.
_STEPS = (
    _ValueStep(),
    _ValueStep(_VALUE_1, _RANGES_1, (_INT_MIN, _INT_MAX), 5, 2, ContextHelp.OEDIT_VALUE_1),
    _ValueStep(_VALUE_2, (), (0, 0), 5, 3, ContextHelp.OEDIT_VALUE_2),
    _ValueStep(_VALUE_3, _RANGES_3, (-32000, 60000), 5, 4, ContextHelp.OEDIT_VALUE_3),
    _ValueStep(_VALUE_4, _RANGES_4, (-32000, 32000), 5, 5, ContextHelp.OEDIT_VALUE_4),
    _ValueStep(_VALUE_5, (), (1, 100), 0, 7, None),
    _ValueStep(),
    _ValueStep(_VALUE_7, _RANGES_7, (-32000, 32000), 9, 9, None),
    _ValueStep(),
    _ValueStep(_VALUE_9, _RANGES_9, (-32000, 32000), 0, 0, None),
)

fields(
    Object,
    Field("name", FieldKind.TEXT, "Namelist", ContextHelp.OEDIT_EDIT_NAMELIST),
    Field("short_description", FieldKind.TEXT, "S-Desc", ContextHelp.OEDIT_SHORTDESC),
    Field("description", FieldKind.TEXT, "L-Desc", ContextHelp.OEDIT_LONGDESC),
    Field("action_description", FieldKind.TEXT_BLOCK, "A-Desc", ContextHelp.OEDIT_ACTDESC, limit=MAX_MESSAGE_LENGTH),
    Field("type_flag", FieldKind.CHOICE, "Type", ContextHelp.OEDIT_TYPE, choices=ItemType),
    Field("extra_flags", FieldKind.FLAGS, "Extra flags", ContextHelp.OEDIT_EXTRAS, choices=ExtraFlag),
    Field("wear_flags", FieldKind.FLAGS, "Wear flags", ContextHelp.OEDIT_WEAR, choices=WearFlag),
    Field("weight", FieldKind.NUMBER, "Weight", ContextHelp.OEDIT_WEIGHT, low=0, high=MAX_OBJ_WEIGHT),
    Field("cost", FieldKind.NUMBER, "Cost", ContextHelp.OEDIT_COST, low=0, high=MAX_OBJ_COST),
    Field("cost_per_day", FieldKind.NUMBER, "Cost/Day", ContextHelp.OEDIT_COSTPERDAY, low=0, high=MAX_OBJ_RENT),
    Field("timer", FieldKind.NUMBER, "Timer", ContextHelp.OEDIT_TIMER, low=-1, high=MAX_OBJ_TIMER),
    Field("value", FieldKind.LIST, "Values", ContextHelp.OEDIT_VALUE_1),
    Field("affected", FieldKind.LIST, "Applies menu", ContextHelp.OEDIT_PROMPT_APPLY),
    Field("ex_description", FieldKind.LIST, "Extra descriptions menu", ContextHelp.OEDIT_EXTRADESC_MENU),
    Field("level", FieldKind.NUMBER, "Min Level", ContextHelp.OEDIT_LEVEL, low=0),
    Field("bitvector", FieldKind.FLAGS, "Perm Affects", ContextHelp.OEDIT_PERM, choices=AffFlag),
    Field("proto_script", FieldKind.LIST, "Script", ContextHelp.SCRIPT_MAIN_MENU),
    Field("spellbook", FieldKind.LIST, "Spellbook menu"),
    Field("size", FieldKind.CHOICE, "Size", choices=Size),
)


class ObjectEditor(Editor):
    """The object editor: a copy of a prototype, put into the world on saving; or (iedit) of one object in the game,
    put back into it on quitting"""

    def __init__(self, d: GameSession) -> None:
        super().__init__(d)
        self.vnum = obj_vnum(0)
        self.zone: Zone | None = None
        self.obj = Object(d.world)
        self.changed = False
        self.individual = False  # iedit: the object is one in the game
        self.individual_id = 0  # which, by id
        self.slot = 0  # the apply or spellbook entry being edited
        self.value_number = 0  # the value being asked for, from 1
        self.extra_descs = ExtraDescs(self, _EXTRA_DESCS)
        self.script = ScriptList(self, ScriptType.OBJECT)
        self.extras = FlagMenu(
            self, ExtraFlag.labels(), ExtraFlag.count(), 3, gap=" ",
            footer=lambda: f"\r\nObject flags: @c{self.obj.extra_flags.label_list() or "None "}@n\r\nEnter object "
            "extra flag (0 to quit) : ",
            toggle=self.toggle_extra, then=self.done, invalid=None, help=ContextHelp.OEDIT_EXTRAS,
        )  # fmt: skip
        self.wear = FlagMenu(
            self, WearFlag.labels(), WearFlag.count(), 3, gap=" ",
            footer=lambda: f"\r\nWear flags: @c{self.obj.wear_flags.label_list() or "None "}@n\r\nEnter wear flag, 0 "
            "to quit : ",
            toggle=self.toggle_wear, then=self.done, invalid="That's not a valid choice!\r\n",
            help=ContextHelp.OEDIT_WEAR,
        )  # fmt: skip

    def log_leave(self) -> None:
        self.log_stops_editing(self.zone.number if self.zone is not None else None)

    def edit_new(self) -> None:
        obj = self.obj
        clear_object(obj)
        obj.name = "unfinished object"
        obj.description = "An unfinished object is lying here."
        obj.short_description = "an unfinished object"
        set_flag(obj, WearFlag.TAKE, True)
        obj.type_flag = ItemType.WORN
        obj.value[VAL_ALL_HEALTH] = 100
        obj.value[VAL_ALL_MAXHEALTH] = 100
        obj.value[VAL_ALL_MATERIAL] = Material.STEEL.id
        obj.size = Size.MEDIUM
        self.script.triggers.clear()
        self.changed = False

    def edit_copy_of(self, proto: ObjectPrototype) -> None:
        """The prototype's copy to edit: its triggers go to the script editor, and it has none of its own"""
        self.obj.from_prototype(proto)
        self.script.triggers = list(self.obj.proto_script)
        self.obj.script = None
        self.obj.proto_script = []
        self.changed = False

    def done(self) -> None:
        """Something was changed: back to the main menu"""
        self.changed = True
        self.menu()

    def menu(self) -> None:
        obj = self.obj
        self.clear_screen()
        self.send(
            f"-- Item number : [@c{self.vnum}@n]\r\n"
            f"@g1@n) Namelist : @y{obj.name or 'undefined'}@n\r\n"
            f"@g2@n) S-Desc   : @y{obj.short_description or 'undefined'}@n\r\n"
            f"@g3@n) L-Desc   :-\r\n@y{obj.description or 'undefined'}@n\r\n"
            f"@g4@n) A-Desc   :-\r\n@y{obj.action_description or 'Not Set.\r\n'}@n"
            f"@g5@n) Type        : @c{obj.type_flag.label}@n\r\n"
            f"@g6@n) Extra flags : @c{obj.extra_flags.label_list() or 'None '}@n\r\n"
        )
        values = " ".join(f"{obj.value[i]}" for i in range(NUM_OBJ_VAL_POSITIONS))
        self.send(
            f"@g7@n) Wear flags  : @c{obj.wear_flags.label_list() or 'None '}@n\r\n"
            f"@g8@n) Weight      : @c{obj.weight:<4}@n, \t@g9@n) Cost        : @c{obj.cost:<4}@n\r\n"
            f"@gA@n) Cost/Day    : @c{obj.cost_per_day:<4}@n, \t@gB@n) Timer       : @c{obj.timer:<4}@n\r\n"
            f"@gC@n) Values      : @c{values}@n\r\n"
            "@gD@n) Applies menu@n\r\n"
            f"@gE@n) Extra descriptions menu {'Set.' if obj.ex_description else 'Not Set.'}\r\n"
            f"@gM@n) Min Level   : @c{obj.level}@n\r\n"
            f"@gN@n) Material    : @c{Material.label_of(obj.value[VAL_ALL_MATERIAL])}@n\r\n"
            f"@gP@n) Perm Affects: @c{obj.bitvector.label_list() or 'None '}@n\r\n"
            f"@gS@n) Script      : @c{'Set.' if self.script.triggers else 'Not Set.'}@n\r\n"
            "@gT@n) Spellbook menu\r\n"
            "@gW@n) Copy object        ,\t@gX@n) Delete object\r\n"
            f"@gY@n) Size        : @c{obj.size.label}@n\r\n"
            "@gZ@n) Wiznet      :\r\n@gQ@n) Quit\r\nEnter choice : "
        )
        self.ask(self.main_choice, help=ContextHelp.OEDIT_MAIN_MENU)

    def main_choice(self, line: str) -> None:
        key = line[:1].lower()
        obj = self.obj
        t = next((t for t in _TEXTS if t.key == key), None)
        if key and t is not None:
            self.ask(lambda typed: self.set_text(t, typed), t.prompt, t.context)
            return
        f = next((f for f in _NUMBERS if f.key == key), None)
        if key and f is not None:
            self.ask(lambda typed: self.set_number(f, typed), f.prompt, f.context)
            return
        match key:
            case "5":
                _type_menu(self)
                self.ask(self.set_type, help=ContextHelp.OEDIT_TYPE)
            case "6":
                self.extras.show()
            case "7":
                self.wear.show()
            case "n":
                _material_menu(self)
                self.ask(self.set_material)
            case "p":
                _perm_menu(self)
                self.ask(self.toggle_perm, help=ContextHelp.OEDIT_PERM)
            case "y":
                _size_menu(self)
                self.ask(self.set_size)
            case "q":
                if self.individual:
                    self.commit()
                elif self.changed:
                    self.ask(
                        self.save_answer, "Do you wish to save your changes? : ", ContextHelp.OEDIT_CONFIRM_SAVESTRING
                    )
                else:
                    self.leave()
            case "4":
                send_editor_help(self.d)
                self.send("Enter action description:\r\n\r\n")
                if obj.action_description:
                    self.send(obj.action_description)
                self.edit_text(TextSlot(obj, "action_description"), MAX_MESSAGE_LENGTH, lambda _: self.menu(),
                               ContextHelp.OEDIT_ACTDESC)  # fmt: skip
                self.changed = True
            case "c":
                for i in range(7):  # Clear any old values
                    obj.value[i] = 0
                self.changed = True
                self.ask_value(1)
            case "d":
                self.prompt_apply_menu()
            case "e":
                self.extra_descs.open(obj.ex_description, then=self.done)
            case "s":
                if self.individual:
                    self.send("\r\nScripts cannot be modified on individual objects.\r\nEnter choice : ")
                    return
                self.script.open(then=self.done)
            case "t":
                self.prompt_spellbook_menu()
            case "w":
                if self.individual:  # it would turn this object into a different prototype
                    self.send("\r\nYou can't copy another object onto an individual object.\r\nEnter choice : ")
                    return
                self.ask(self.copy_from, "Copy what object? ")
            case "x" if self.individual:  # it would delete the object's prototype, and every copy of it
                self.send("\r\nYou can't delete an individual object's prototype.\r\nEnter choice : ")
            case "x":
                self.ask(self.confirm_delete, "Are you sure you want to delete this object? ")
            case "z":
                message = wiznet_text(line)
                CmdWiznet.run(self.ch, message)
            case _:
                self.menu()

    def set_text(self, t: _TextField, line: str) -> None:
        setattr(self.obj, t.field, text_or_undefined(smash_tilde(line)))
        self.done()

    def set_number(self, f: _NumberField, line: str) -> None:
        f.set(self.obj, parse_int(line))
        self.done()

    def copy_from(self, line: str) -> None:
        proto = self.world.obj_proto(obj_vnum(parse_int(line)))
        if proto is None:
            self.send("That object does not exist.\r\n")
            self.done()
            return
        self.edit_copy_of(proto)  # not a change by itself
        self.menu()

    def confirm_delete(self, line: str) -> None:
        sure = yes_or_no(line)
        if sure is True:
            number = self.obj.item_number
            before = None if number is None else history.snapshot(self.world, "object", number.value)
            deleted = self.world.delete_object_prototype(number) is not None
            if deleted and number is not None:
                history.record(self.world, self.who(), "object", number.value, before)
            self.send("Object deleted.\r\n" if deleted else "Couldn't delete the object!\r\n")
            self.leave()
        elif sure is False:
            self.menu()
        else:
            self.send("Please answer 'Y' or 'N': ")

    def set_type(self, line: str) -> None:
        kind = ItemType.by_id(parse_int(line))
        if kind is None or kind is ItemType.UNDEFINED:
            self.send("Invalid choice, try again : ")
            return
        self.obj.type_flag = kind
        for i in range(3, -1, -1):  # what's the boundschecking worth if we don't do this ? -- Welcor
            self.obj.value[i] = 0
        self.done()

    def toggle_extra(self, n: int) -> None:
        flag = ExtraFlag.from_bit(n - 1)
        if flag is not None:
            toggle_flag(self.obj, flag)

    def toggle_wear(self, n: int) -> None:
        flag = WearFlag.from_bit(n - 1)
        if flag is not None:
            toggle_flag(self.obj, flag)

    def set_material(self, line: str) -> None:
        self.obj.value[VAL_ALL_MATERIAL] = _limit(parse_int(line), 0, len(Material) - 1)
        self.done()

    def toggle_perm(self, line: str) -> None:
        n = parse_int(line)
        if n == 0:
            self.done()
            return
        # Setting aff_flag.charm on objects like this is dangerous. The menu's numbers are the flags'.
        if 0 < n < AffFlag.count() and n != AffFlag.CHARM.bit:
            self.obj.bitvector = self.obj.bitvector.toggled_bit(n)
        _perm_menu(self)

    def set_size(self, line: str) -> None:
        self.obj.size = nn(Size.by_id(_limit(parse_int(line) - 1, 0, len(Size) - 1)))
        self.done()

    def save_answer(self, line: str) -> None:
        g = self.world
        ch = self.ch
        match line[:1]:
            case "y" | "Y":
                before = history.snapshot(g, "object", self.vnum.value)
                if g.put_object_prototype(self.obj, self.vnum) is None:
                    mud_log("oedit_save_internally: add_object failed.")
                else:
                    proto = nn(g.obj_proto(self.vnum))
                    proto.proto_script = list(self.script.triggers)  # for new copies
                    for live in list(g.each_object()):  # and those in the game
                        if live.item_number != self.vnum:
                            continue
                        live.scripts.extract()
                        live.scripts.assign_from_prototype(proto)
                    history.record(g, self.who(), "object", self.vnum.value, before)
                mudlog(
                    g,
                    LogLevel.COMPLETE,
                    max(AdminLevel.BUILDER, ch.invis_level),
                    True,
                    f"OLC: {ch.display_name()} edits obj {self.vnum}",
                )
                if g.config_info.operation.auto_save_olc:
                    save_objects(g, g.zone_holding(self.vnum.value))
                    self.send("Object saved to disk.\r\n")
                else:
                    self.send("Object saved to memory.\r\n")
                if self.obj.type_flag == ItemType.BOARD:
                    board = g.board(self.vnum)  # add_object gave the object this vnum
                    if board is not None:
                        save_board(g, board)
                    else:
                        create_board(g, self.vnum)
                self.leave()
            case "n" | "N":
                self.leave()
            case "a" | "A":  # abort quit
                self.menu()
            case _:
                self.send("Invalid choice!\r\n")
                self.send("Do you wish to save your changes? : \r\n")

    def commit(self) -> None:
        """iedit's quitting: the object in the game becomes the edited copy, but stays where it is and who uses it"""
        g = self.world
        d = self.d
        ch = self.ch
        live = g.objects.find(self.individual_id)
        if live is None:  # it was extracted while being edited
            ch.send("\r\nThat object no longer exists. Changes discarded.\r\n")
            self.leave()
            return
        ch.send("\r\nCommitting iedit changes.\r\n")
        before = history.snapshot(g, "live_object", live.id)
        commit_individual(live, self.obj)
        history.record(g, self.who(), "live_object", live.id, before)
        mudlog(
            g,
            LogLevel.COMPLETE,
            max(AdminLevel.BUILDER, ch.invis_level),
            True,
            f"OLC: {ch.display_name()} iedit a unique #{raw_or_none(live.item_number)}",
        )
        self.log_leave()
        set_flag(ch, PlayerFlag.WRITING, False)
        d.state = ConnectionState.PLAYING
        act("$n stops using OLC.", ch)
        d.olc = None

    # ---- the values ----

    def ask_value(self, n: int) -> None:
        if n == 0:
            self.menu()
            return
        self.value_number = n
        st = _STEPS[n]
        self.ask(self.value_typed, help=st.context)
        type_ = ANY_TYPE if n == 5 else self.obj.type_flag
        q = next((q for q in st.questions if q.type == type_), None)
        if q is None:
            self.ask_value(st.others)
        elif q.instead:
            self.ask_value(q.instead)
        elif q.show is not None:
            q.show(self)
        elif q.prompt:
            self.send(q.prompt)

    def value_typed(self, line: str) -> None:
        room = read_place(line.strip())  # (a portal's, a hatch's or a vehicle's value is a room's number)
        n = room.value if room is not None else parse_int(line)
        if self.value_number == 2:
            self.second_value_answer(n)
        else:
            self.value_answer(n)

    def value_answer(self, n: int) -> None:
        st = _STEPS[self.value_number]
        type_ = self.obj.type_flag
        lo, hi = next(((lo, hi) for t, lo, hi in st.ranges if t is type_), st.otherwise)
        if self.value_number == 4 and type_ == ItemType.ARMOR and n < 0:  # We're storing armor checks as positive
            n = -n
        self.obj.value[self.value_number - 1] = _limit(n, lo, hi)
        if self.value_number == 5:
            self.obj.value[VAL_ALL_MAXHEALTH] = hi
        if st.next == 0:
            self.done()
        else:
            self.ask_value(st.next)

    def second_value_answer(self, n: int) -> None:
        """The second value, whose answers differ more by type than a range"""
        obj = self.obj
        t = obj.type_flag
        if t in (ItemType.SCROLL, ItemType.SENSU):
            obj.value[VAL_SCROLL_SPELL1] = -1 if n in (0, -1) else _limit(n, 1, SKILL_TABLE_SIZE - 1)
            self.ask_value(3)
        elif t == ItemType.CONTROL:
            obj.value[VAL_CONTROL_ENGINE] = _limit(n, 1, 3)
            self.ask_value(5)
        elif t in (ItemType.CONTAINER, ItemType.VEHICLE, ItemType.WINDOW, ItemType.HATCH, ItemType.PORTAL):
            if n < 0 or n > 4:  # flags, toggled until 0
                _container_flags_menu(self)
            elif n != 0:
                obj.value[VAL_CONTAINER_FLAGS] = obj.value[VAL_CONTAINER_FLAGS] ^ (1 << (n - 1))
                self.changed = True
                self.ask_value(2)
            else:
                self.ask_value(3)
        elif t == ItemType.WEAPON:
            obj.value[VAL_WEAPON_DAMDICE] = _limit(n, 1, MAX_WEAPON_NDICE)
            self.ask_value(3)
        else:
            obj.value[_SECOND_VALUE] = n
            self.ask_value(3)

    # ---- the applies ----

    def prompt_apply_menu(self) -> None:
        g = self.world
        self.clear_screen()
        for counter in range(MAX_OBJ_AFFECT):
            apply = self.obj.affect_at(counter)
            if not apply.modifier:
                self.send(f" @g{counter + 1}@n) None.\r\n")
                continue
            self.send(f" @g{counter + 1}@n) {apply.modifier:+} to @b{apply.location.label}@n")
            if apply.location == Apply.FEAT:
                self.send(f" ({g.feat_list[apply.specific].name})")
            elif apply.location == Apply.SKILL:
                self.send(f" ({label_of(apply.specific)})")
            self.send("\r\n")
        self.send("\r\nEnter affection to modify (0 to quit) : ")
        self.ask(self.apply_slot_choice, help=ContextHelp.OEDIT_PROMPT_APPLY)

    def apply_slot_choice(self, line: str) -> None:
        n = parse_int(line)
        if n == 0:
            self.done()
        elif n < 0 or n > MAX_OBJ_AFFECT:
            self.prompt_apply_menu()
        else:
            self.slot = n - 1
            self.apply_list()

    def apply_list(self) -> None:
        """The applies one can be"""
        self.clear_screen()
        list_columns(self, Apply.labels(), len(Apply), 0, " ", 3)
        self.send("\r\nEnter apply type (0 is no apply) : ")
        self.ask(self.apply_answer, help=ContextHelp.OEDIT_APPLY)

    def apply_answer(self, line: str) -> None:
        obj = self.obj
        apply = Apply.by_id(parse_int(line))
        if apply is Apply.NONE:
            obj.set_affect(self.slot, apply, 0)
            self.prompt_apply_menu()
        elif apply is None:
            self.apply_list()
        else:
            # deny builders another of an apply already there
            if self.ch.admlevel < AdminLevel.GREATER_GOD and any(a.location is apply for a in obj.affected):
                self.send("Object already has that apply.")
                return
            obj.set_affect(self.slot, apply, obj.affect_at(self.slot).modifier)
            self.ask(self.apply_mod_answer, "Modifier : ", ContextHelp.OEDIT_APPLYMOD)

    def apply_mod_answer(self, line: str) -> None:
        obj = self.obj
        obj.set_affect(self.slot, obj.affect_at(self.slot).location, parse_int(line))
        apply = obj.affect_at(self.slot)
        if apply.location in (Apply.FEAT, Apply.SKILL):
            which = (
                "What feat should be modified : "
                if apply.location == Apply.FEAT
                else "What skill should be modified : "
            )
            self.ask(self.apply_spec_answer, f"\r\n{which}")
        else:
            self.prompt_apply_menu()

    def apply_spec_answer(self, line: str) -> None:
        g = self.world
        apply = self.obj.affect_at(self.slot)
        specific = apply.specific
        if line[:1].isdigit():
            specific = affect_checked_specific(apply.location, parse_int(line))
        elif apply.location == Apply.SKILL:
            skill = Skill.find(line)
            if skill is not None:
                specific = skill.id  # (an apply's specific is a number: a skill's, or a feat's)
        elif apply.location == Apply.FEAT:
            feat = find_feat_num(g, line)
            if feat > -1:
                specific = feat
        else:
            specific = 0
        self.obj.set_affect(self.slot, apply.location, apply.modifier, specific)
        self.prompt_apply_menu()

    # ---- the spellbook ----

    def prompt_spellbook_menu(self) -> None:
        self.clear_screen()
        for counter in range(SPELLBOOK_SIZE):
            spell = self.obj.spell_at(counter).spellname
            end = "\r\n" if not (counter + 1) % 3 else ""
            if spell != 0 and spell < MAX_SPELLS:
                self.send(f" @g{counter + 1:>3}@n) {label_of(spell):<20.20} {end}")
            else:
                self.send(f" @g{counter + 1:>3}@n) None.{end}")
        self.send("\r\nEnter spell to modify (0 to quit) : ")
        self.ask(self.spellbook_slot_choice)

    def spellbook_slot_choice(self, line: str) -> None:
        n = parse_int(line)
        if n == 0:
            self.done()
        elif n < 0 or n > SPELLBOOK_SIZE:  # a place in the spellbook
            self.prompt_spellbook_menu()
        else:
            self.slot = n - 1
            self.spell_list()

    def spell_list(self) -> None:
        """The spells a spellbook entry can be"""
        self.clear_screen()
        columns = 0
        for counter in range(SKILL_TABLE_SIZE):
            if is_spell(counter):
                columns += 1
                self.send(f"@g{counter:>3}@n) @y{label_of(counter):<20.20}@n{'\r\n' if not columns % 3 else ''}")
        self.send("@n\r\nEnter spell number (0 is no spell) : ")
        self.ask(self.spellbook_answer)

    def spellbook_answer(self, line: str) -> None:
        n = parse_int(line)
        if n == 0:
            self.obj.set_spell(self.slot, 0, 0)
            self.prompt_spellbook_menu()
            return
        if n < 0 or n >= SKILL_TABLE_SIZE:
            self.spell_list()
            return
        # deny builders another of a spell already there
        if self.ch.admlevel < AdminLevel.GREATER_GOD and any(s.spellname == n for s in self.obj.spellbook):
            self.send("Object already has that spell.")
            return
        spell = Spell.by_id(n)  # (a skill's or an unfilled number's level was 0)
        self.obj.set_spell(self.slot, n, max(1, (spell.spell_level if spell is not None else 0) * 2))
        self.prompt_spellbook_menu()


def start_object_editor(d: GameSession, editor: ObjectEditor, number: int) -> None:
    """The end of do_oasis_oedit(): the prototype (or a new object) copied into the editor, and its menu."""
    g = d.world
    ch = editor.ch
    editor.vnum = obj_vnum(number)
    proto = g.obj_proto(editor.vnum)
    if proto is not None:
        editor.edit_copy_of(proto)
    else:
        editor.edit_new()
    editor.menu()
    editor.open(ConnectionState.OEDIT)
    mudlog(
        g,
        LogLevel.BRIEF,
        AdminLevel.IMMORTAL,
        True,
        f"OLC: {ch.display_name()} starts editing zone {nn(editor.zone).number} allowed zone "
        f"{raw_or_none(ch.olc_zone)}",
    )


def commit_individual(live: Object, edited: Object) -> None:
    """iedit's commit (and the admin panel's): the object in the game becomes the edited copy, but stays where it is
    and who uses it, the same object still; its scripts made again from its prototype; saved as unique."""
    g = live.world
    live.scripts.extract()  # remove any old scripts

    was = Object(g)
    obj_assign(was, live)
    obj_assign(live, edited)
    live.location = was.location
    live.carried_by = was.carried_by
    live.worn_by = was.worn_by
    live.worn_on = was.worn_on
    live.in_obj = was.in_obj
    live.contains = was.contains
    live.sitting = was.sitting
    live.user = was.user
    live.target = was.target
    live.id = was.id  # the same object still: whatever refers to it by id keeps it
    live.weight_changed(live.weight - was.weight)

    proto_vnum = live.item_number
    if proto_vnum is not None:
        live.scripts.assign_from_prototype(nn(g.obj_proto(proto_vnum)))
    set_flag(live, ExtraFlag.UNIQUE_SAVE, True)


def start_iedit(d: GameSession, k: Object) -> None:
    """The end of do_iedit(): a private copy of k, as oedit makes, which isn't in the game and has no script"""
    editor = ObjectEditor(d)
    editor.attach()
    ch = editor.ch
    set_flag(k, ExtraFlag.UNIQUE_SAVE, True)
    set_flag(ch, PlayerFlag.WRITING, True)
    obj_assign(editor.obj, k)
    editor.obj.script = None
    editor.individual = True
    editor.individual_id = k.id
    editor.vnum = k.item_number if k.item_number is not None else obj_vnum(0)
    editor.menu()
    act("$n starts using OLC.", ch)
    d.state = ConnectionState.IEDIT
