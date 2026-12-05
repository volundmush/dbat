"""OasisOLC, mobiles, as libs/dbat/src/olc/medit.cpp: the mob editor, a copy of a mobile prototype put into the world
on saving. (Original author: Levork; Harvey Gilpin, George Greer.)"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.consts import (
    MAX_PERSONALITIES,
    AdminLevel,
    AffFlag,
    ConnectionState,
    ContextHelp,
    LogLevel,
    MobFlag,
    Position,
    ScriptType,
    Sex,
    Size,
    npc_personality,
)
from dbat.entities import Character, MobPrototype, Zone
from dbat.entities.characters import clear_char
from dbat.entities.field_paths import set_path
from dbat.entities.flags import has_flag, set_flag, toggle_flag
from dbat.olc.editor import Answer, Editor
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.genmob import add_mobile, copy_mobile, delete_mobile, free_mobile
from dbat.olc.genolc import olc_list_columns, text_or_undefined
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.limits import MAX_MOB_DESC, MAX_MOB_EXP, MAX_MOB_GOLD
from dbat.olc.script_editor import ScriptList
from dbat.olc.session import log_stops_editing, yes_or_no
from dbat.olc.text_editor import TextSlot, smash_tilde
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.storage.world import save_mobiles
from dbat.structs import GameWorld, descriptor_data, mob_vnum
from dbat.systems.races import get_size
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import parse_int, search_replace
from dbat.vnum import raw_or_none
lazy from dbat.commands.wizard.comm import CmdWiznet

__all__ = ["MobEditor", "start_mob_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


@dataclass(frozen=True, slots=True)
class _number_field:
    """A number of the main menu's that is only typed. Some are no longer kept, but still turn autobalance off."""

    key: str
    set: Callable[[Character, int], None] | None  # None: the number is ignored
    unbalances: bool  # turns the mob's autobalance off
    context: ContextHelp


_NUMBERS = (
    _number_field("6", lambda m, n: set_path(m, "race_level", _limit(n, 1, 150)), False, ContextHelp.MEDIT_LEVEL),
    _number_field(
        "7", lambda m, n: setattr(m, "alignment", _limit(n, -1000, 1000)), False, ContextHelp.MEDIT_ALIGNMENT
    ),
    _number_field("8", lambda m, n: set_path(m, "accuracy_mod", _limit(n, 0, 50)), True, ContextHelp.MEDIT_ACCURACY),
    _number_field("9", None, True, ContextHelp.MEDIT_DAMAGE),  # damage mod no longer exists
    _number_field(
        "a", lambda m, n: set_path(m, "mob_specials.damnodice", _limit(n, 0, 30)), True, ContextHelp.MEDIT_NDD
    ),
    _number_field(
        "b", lambda m, n: set_path(m, "mob_specials.damsizedice", _limit(n, 0, 127)), True, ContextHelp.MEDIT_SDD
    ),
    _number_field("c", None, True, ContextHelp.MEDIT_NUM_HP_DICE),  # hit dice no longer exist
    _number_field("d", None, True, ContextHelp.MEDIT_SIZE_HP_DICE),
    _number_field("e", None, True, ContextHelp.MEDIT_ADD_HP),
    _number_field("f", lambda m, n: set_path(m, "armor", _limit(n, 10, 200000)), True, ContextHelp.MEDIT_AC),
    _number_field("g", lambda m, n: set_path(m, "exp", _limit(n, 0, MAX_MOB_EXP)), True, ContextHelp.MEDIT_EXP),
    _number_field("h", lambda m, n: set_path(m, "gold", _limit(n, 0, MAX_MOB_GOLD)), False, ContextHelp.MEDIT_GOLD),
)


@dataclass(frozen=True, slots=True)
class _text_field:
    """A one-line text of the main menu's"""

    key: str
    set: Callable[[Character, str], None]
    context: ContextHelp


_TEXTS = (
    _text_field("2", lambda m, t: set_path(m, "name", text_or_undefined(t)), ContextHelp.MEDIT_ALIAS),
    _text_field("3", lambda m, t: set_path(m, "short_descr", text_or_undefined(t)), ContextHelp.MEDIT_S_DESC),
    _text_field(
        "4", lambda m, t: set_path(m, "long_descr", "undefined" if not t else t + "\r\n"), ContextHelp.MEDIT_L_DESC
    ),
)

type _list_menu = Callable[[MobEditor], None]


# ---- the lists the main menu chooses from ----


def _sex_menu(e: MobEditor) -> None:
    e.clear_screen()
    for i in Sex:
        e.send(str_format("@g{:>2d}@n) {}\r\n", i.id, i.label))
    e.send("Enter gender number : ")


def _positions_menu(e: MobEditor) -> None:
    e.clear_screen()
    for i in Position:
        e.send(str_format("@g{:>2d}@n) {}\r\n", i.id, i.label))
    e.send("Enter position number : ")


def _personality_menu(e: MobEditor) -> None:
    e.send("@GPersonalities\n")
    e.send("@D--------------@n\n")
    for i in range(MAX_PERSONALITIES):
        e.send(str_format("@w{:d}@D) @W{}@n\n", i + 1, npc_personality[i]))


def _npc_flags_menu(e: MobEditor) -> None:
    e.clear_screen()
    olc_list_columns(e.d, MobFlag.labels(), MobFlag.count(), 1, "  ", 2)
    e.send(
        str_format(
            "\r\nCurrent flags : @c{}@n\r\nEnter mob flags (0 to quit) : ", (e.mob.mob_flags.label_list() or "None ")
        ),
    )


def _aff_flags_menu(e: MobEditor) -> None:
    e.clear_screen()
    olc_list_columns(e.d, AffFlag.labels().names[1:], AffFlag.count(), 1, "  ", 2)
    e.send(
        str_format(
            "\r\nCurrent flags   : @c{}@n\r\nEnter aff flags (0 to quit) : ",
            (e.mob.affected_by.label_list() or "None "),
        ),
    )


def _class_menu(e: MobEditor) -> None:
    e.clear_screen()
    for s in Sensei.all():
        e.send(str_format("@g{:>2d}@n) {}\r\n", s.id, s.name))
    e.send("Enter class number : ")


def _race_menu(e: MobEditor) -> None:
    e.clear_screen()
    for r in Race.all():
        e.send(str_format("@g{:>2d}@n) {:<20.20}  {}", r.id, r.name, "" if (r.id + 1) % 2 else "\r\n"))
    e.send("Enter race number : ")


def _size_menu(e: MobEditor) -> None:
    e.clear_screen()
    for i in range(-1, len(Size)):
        e.send(
            str_format(
                "@g{:>2d}@n) {:<20.20}  {}",
                i,
                "DEFAULT" if i == -1 else Size.label_of(i),
                "" if (i + 2) % 2 else "\r\n",
            ),
        )
    e.send("Enter size number (-1 for default): ")


# The lists the main menu shows for a key: the list, what takes the answer, and its help
_LISTS: dict[str, tuple[_list_menu, str, ContextHelp | None]] = {
    "1": (_sex_menu, "set_sex", ContextHelp.MEDIT_SEX),
    "i": (_positions_menu, "set_position", ContextHelp.MEDIT_POS),
    "j": (_positions_menu, "set_default_position", ContextHelp.MEDIT_DEFAULT_POS),
    "k": (_personality_menu, "set_personality", None),
    "n": (_class_menu, "set_class", None),
    "o": (_race_menu, "set_race", None),
    "y": (_size_menu, "set_size", None),
}

fields(
    Character,
    Field("sex", FieldKind.CHOICE, "Sex", ContextHelp.MEDIT_SEX, choices=Sex),
    Field("name", FieldKind.TEXT, "Alias", ContextHelp.MEDIT_ALIAS),
    Field("short_descr", FieldKind.TEXT, "S-Desc", ContextHelp.MEDIT_S_DESC),
    Field("long_descr", FieldKind.TEXT, "L-Desc", ContextHelp.MEDIT_L_DESC),
    Field("description", FieldKind.TEXT_BLOCK, "D-Desc", ContextHelp.MEDIT_D_DESC, limit=MAX_MOB_DESC),
    Field("race_level", FieldKind.NUMBER, "Level", ContextHelp.MEDIT_LEVEL, low=1, high=150),
    Field("alignment", FieldKind.NUMBER, "Alignment", ContextHelp.MEDIT_ALIGNMENT, low=-1000, high=1000),
    Field("accuracy_mod", FieldKind.NUMBER, "Accuracy Mod", ContextHelp.MEDIT_ACCURACY, low=0, high=50),
    Field("mob_specials.damnodice", FieldKind.NUMBER, "NumDamDice", ContextHelp.MEDIT_NDD, low=0, high=30),
    Field("mob_specials.damsizedice", FieldKind.NUMBER, "SizeDamDice", ContextHelp.MEDIT_SDD, low=0, high=127),
    Field("armor", FieldKind.NUMBER, "Armor Class", ContextHelp.MEDIT_AC, low=10, high=200000),
    Field("exp", FieldKind.NUMBER, "Exp", ContextHelp.MEDIT_EXP, low=0, high=MAX_MOB_EXP),
    Field("gold", FieldKind.NUMBER, "Gold", ContextHelp.MEDIT_GOLD, low=0, high=MAX_MOB_GOLD),
    Field("position", FieldKind.CHOICE, "Position", ContextHelp.MEDIT_POS, choices=Position),
    Field("mob_specials.default_pos", FieldKind.CHOICE, "Default", ContextHelp.MEDIT_DEFAULT_POS, choices=Position),
    Field("personality", FieldKind.NUMBER, "Personality", low=0, high=MAX_PERSONALITIES - 1),
    Field("mob_flags", FieldKind.FLAGS, "NPC Flags", ContextHelp.MEDIT_NPC_FLAGS, choices=MobFlag),
    Field("affected_by", FieldKind.FLAGS, "AFF Flags", ContextHelp.MEDIT_AFF_FLAGS, choices=AffFlag),
    Field("sensei", FieldKind.CHOICE, "Class"),
    Field("race", FieldKind.CHOICE, "Race"),
    Field("proto_script", FieldKind.LIST, "Script", ContextHelp.SCRIPT_MAIN_MENU),
    Field("size", FieldKind.CHOICE, "Size", choices=Size),
)


class MobEditor(Editor):
    """The mob editor: a copy of a mobile prototype, put into the world on saving. Most questions take numbers only
    (gated): the others' answers lose their '~'s."""

    def __init__(self, d: descriptor_data) -> None:
        super().__init__(d)
        self.vnum = mob_vnum(0)
        self.zone: Zone | None = None
        self.mob = Character(d.world)
        self.has_mob = False  # whether there's a mob to free
        self.changed = False
        self.gated = False  # the question asked takes numbers only
        self.in_script = False  # the script submenu is open: its questions are gated too
        self.script = ScriptList(self, ScriptType.MOB)

    def release(self, g: GameWorld) -> None:
        if self.has_mob:
            free_mobile(self.mob)
            self.has_mob = False

    def log_leave(self) -> None:
        log_stops_editing(self.d, nn(self.zone).number)

    def ask(self, answer: Answer, prompt: str = "", help: ContextHelp | None = None) -> None:
        super().ask(answer, prompt, help)
        self.gated = self.in_script

    def ask_gated(self, answer: Answer, prompt: str = "", help: ContextHelp | None = None) -> None:
        """A question taking numbers only (quirk: the script submenu and deleting too, which want letters: the
        submenu can't be left, and nothing deleted)"""
        super().ask(answer, prompt, help)
        self.gated = True

    def parse(self, d: descriptor_data, line: str) -> None:
        if self.gated:
            if not line or not (line[0].isdigit() or (line[0] == "-" and len(line) > 1 and line[1].isdigit())):
                self.send("Field must be numerical, try again : ")
                return
        else:
            line = smash_tilde(line)
        super().parse(d, line)

    def edit_new(self) -> None:
        g = self.world
        mob = Character(g)
        clear_char(mob)
        mob.sex = Sex.MALE
        mob.sensei = Sensei.COMMONER
        mob.weight = rand_number(g, 100, 200)
        mob.height = rand_number(g, 100, 200)
        mental = rand_number(g, 8, 16)
        mob.real_abils.wis = mental
        mob.real_abils.intel = mental
        mob.real_abils.str = mental
        physical = rand_number(g, 8, 16)
        mob.real_abils.cha = physical
        mob.real_abils.con = physical
        mob.real_abils.dex = physical
        mob.reset_affected_abilities()
        set_flag(mob, MobFlag.ISNPC, True)
        mob.nr = None
        mob.name = "mob unfinished"
        mob.short_descr = "the unfinished mob"
        mob.long_descr = "An unfinished mob stands here.\r\n"
        mob.description = "It looks unfinished.\r\n"
        mob.race = Race.HUMAN
        self.mob = mob
        self.has_mob = True
        self.script.triggers.clear()

    def edit_copy_of(self, proto: MobPrototype) -> None:
        """The prototype's copy to edit: its triggers go to the script editor, and it has none of its own"""
        self.release(self.world)
        self.mob = Character(self.world)
        copy_mobile(self.mob, proto)
        self.has_mob = True
        self.script.triggers = list(self.mob.proto_script)
        self.mob.script = None
        self.mob.proto_script = []

    def done(self) -> None:
        """Something was changed: back to the main menu"""
        self.changed = True
        self.menu()

    def menu(self) -> None:
        m = self.mob
        self.clear_screen()
        self.send(
            "-- Mob Number:  [@c{:d}@n]\r\n"
            "@g1@n) Sex: @y{:<7.7}@n\t         @g2@n) Alias: @y{}\r\n"
            "@g3@n) S-Desc: @y{}\r\n"
            "@g4@n) L-Desc:-\r\n@y{}"
            "@g5@n) D-Desc:-\r\n@y{}"
            "@g6@n) Level:       [@c{:>4d}@n],  @g7@n) Alignment:    [@c{:>5d}@n]\r\n"
            "@g8@n) Accuracy Mod:[@c{:>4d}@n],  @g9@n) Damage Mod:   [@c{:>5d}@n]\r\n"
            "@gA@n) NumDamDice:  [@c{:>4d}@n],  @gB@n) SizeDamDice:  [@c{:>5d}@n]\r\n"
            "@gC@n) Num HP Dice: [@c{:>4d}@n],  @gD@n) Size HP Dice: [@c{:>5d}@n],  @gE@n) HP Bonus: [@c{:>5d}@n]\r\n"
            "@gF@n) Armor Class: [@c{:>4d}@n],  @gG@n) Exp:      [@c{:d}@n],  @gH@n) Gold:  [@c{:>8d}@n]\r\n",
            self.vnum, m.sex.label, m.name, m.short_descr, m.long_descr, m.description, m.race_level,
            m.alignment, m.accuracy_mod, 0, m.mob_specials.damnodice, m.mob_specials.damsizedice,
            m.current_power_level(), m.current_ki(), m.current_stamina(), m.armor, m.exp, m.gold,
        )  # fmt: skip
        self.send(
            "@gI@n) Position   : @y{:<10}@n,\t @gJ@n) Default   : @y{:<10}\r\n"
            "@gK@n) Personality: @Y{}@n\r\n"
            "@gL@n) NPC Flags  : @c{}\r\n"
            "@gM@n) AFF Flags  : @c{}\r\n"
            "@gN@n) Class      : @y{:<10}@n,\t @gO@n) Race      : @y{:<10}\r\n"
            "@gS@n) Script     : @c{}\r\n"
            "@gW@n) Copy mob              ,\t @gX@n) Delete mob\r\n"
            "@gY@n) Size       : @y{}\r\n"
            "@gZ@n) Wiznet     :\r\n@gQ@n) Quit\r\nEnter choice : ",
            m.position.label, m.mob_specials.default_pos.label, npc_personality[m.personality],
            (m.mob_flags.label_list() or "None "), (m.affected_by.label_list() or "None "), m.sensei_name(),
            m.true_race_name(), "Set." if self.script.triggers else "Not Set.", get_size(m).label,
        )  # fmt: skip
        self.ask(self.main_choice, help=ContextHelp.MEDIT_MAIN_MENU)

    def main_choice(self, line: str) -> None:
        key = line[:1].lower()
        t = next((t for t in _TEXTS if t.key == key), None)
        if key and t is not None:
            self.ask(lambda typed: self.set_text(t, typed), "\r\nEnter new text :\r\n] ", t.context)
            return
        f = next((f for f in _NUMBERS if f.key == key), None)
        if key and f is not None:
            self.ask_gated(lambda typed: self.set_number(f, typed), "\r\nEnter new value : ", f.context)
            return
        if key in _LISTS:
            show, answer, help = _LISTS[key]
            show(self)
            self.ask_gated(getattr(self, answer), help=help)
            return
        match key:
            case "q":
                if self.changed:
                    self.ask(
                        self.save_answer, "Do you wish to save your changes? : ", ContextHelp.MEDIT_CONFIRM_SAVESTRING
                    )
                else:
                    self.leave()
            case "l":
                _npc_flags_menu(self)
                self.ask(self.toggle_npc_flag, help=ContextHelp.MEDIT_NPC_FLAGS)
            case "m":
                _aff_flags_menu(self)
                self.ask(self.toggle_aff_flag, help=ContextHelp.MEDIT_AFF_FLAGS)
            case "5":
                send_editor_help(self.d)
                self.send("Enter mob description:\r\n\r\n")
                if self.mob.description:
                    self.send(self.mob.description)
                self.edit_text(TextSlot(self.mob, "description"), MAX_MOB_DESC, lambda _: self.menu(),
                               ContextHelp.MEDIT_D_DESC)  # fmt: skip
                self.changed = True
            case "s":
                self.in_script = True
                self.script.open(then=self.script_left)
            case "w":
                self.ask_gated(self.copy_from, "Copy what mob? ")
            case "x":
                self.ask_gated(self.confirm_delete, "Are you sure you want to delete this mobile? ")
            case "z":
                message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
                CmdWiznet.run(self.ch, message)
                self.done()  # quirk: as though something had changed
            case _:
                self.menu()

    def script_left(self) -> None:
        self.in_script = False
        self.done()

    def save_answer(self, line: str) -> None:
        g = self.world
        set_flag(self.mob, MobFlag.ISNPC, True)  # Ensure mob has mob_flag.isnpc set or things will go pear shaped.
        save = yes_or_no(line)
        if save is None:
            self.send("Invalid choice!\r\n")
            self.send("Do you wish to save the mobile? : ")
            return
        ch = self.ch
        if save:
            if add_mobile(self.mob, self.vnum) == mob_vnum(-1):  # add_mobile gives back the vnum: only ever for -1
                mud_log("medit_save_internally: add_mobile failed.")
            else:
                proto = nn(g.mob_proto(self.vnum))
                proto.proto_script = list(self.script.triggers)  # for new copies
                for live in list(g.each_character()):  # and those in the game
                    if live.nr != self.vnum:
                        continue
                    live.scripts.extract()
                    live.scripts.assign_from_prototype(proto)
            mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True, "OLC: {} edits mob {:d}",
                   ch.display_name(), self.vnum)  # fmt: skip
            if g.config_info.operation.auto_save_olc:
                save_mobiles(g, g.zone(nn(g.zone_holding(self.vnum.value)).number))
                self.send("Mobile saved to disk.\r\n")
            else:
                self.send("Mobile saved to memory.\r\n")
        self.leave()

    def set_text(self, t: _text_field, line: str) -> None:
        t.set(self.mob, line)
        self.done()

    def set_number(self, f: _number_field, line: str) -> None:
        m = self.mob
        if f.set is not None:
            f.set(m, parse_int(line))
        if f.unbalances and has_flag(m, MobFlag.AUTOBALANCE):
            toggle_flag(m, MobFlag.AUTOBALANCE)
        self.done()

    def toggle_npc_flag(self, line: str) -> None:
        n = parse_int(line)
        if n <= 0:
            self.done()
            return
        flag = MobFlag.from_bit(n - 1)
        if flag is not None:
            toggle_flag(self.mob, flag)
        _npc_flags_menu(self)

    def toggle_aff_flag(self, line: str) -> None:
        m = self.mob
        n = parse_int(line)
        if n <= 0:
            self.done()
            return
        if n <= AffFlag.count():  # the menu's numbers are the flags' (quirk: so the last toggles bit 79, past them)
            m.affected_by = m.affected_by.toggled_bit(n)
        # Remove unwanted bits right away. quirk: clears aff_flag.tamed alone, meant aff_flag.charm, aff_flag.poison,
        # aff_flag.group and aff_flag.sleep: their numbers or-ed as bits, 22 | 12 | 9 | 15 is 31
        set_flag(m, AffFlag.TAMED, False)
        _aff_flags_menu(self)

    def set_personality(self, line: str) -> None:
        n = parse_int(line)
        if n <= 0:
            self.done()
            return
        if n <= MAX_PERSONALITIES:  # menu choice 1..N is npc_personality[0..N-1]
            self.mob.personality = n - 1
        _personality_menu(self)

    def set_sex(self, line: str) -> None:
        self.mob.sex = nn(Sex.by_id(_limit(parse_int(line), 0, len(Sex) - 1)))
        self.done()

    def set_position(self, line: str) -> None:
        self.mob.position = nn(Position.by_id(_limit(parse_int(line), 0, len(Position) - 1)))
        self.done()

    def set_default_position(self, line: str) -> None:
        self.mob.mob_specials.default_pos = nn(Position.by_id(_limit(parse_int(line), 0, len(Position) - 1)))
        self.done()

    def set_class(self, line: str) -> None:  # quirk: the answer is ignored, and the class stays
        if self.mob.sensei is Sensei.ROSHI:  # (the C++'s "no class": number 0)
            self.mob.sensei = Sensei.COMMONER
        self.done()

    def set_race(self, line: str) -> None:
        m = self.mob
        race = Race.by_id(parse_int(line))
        if race is None:
            self.send("That's not a race!")
        else:
            m.race = race
            m.size = m.race.size  # Change racial size based on race choice.
        self.done()

    def set_size(self, line: str) -> None:
        self.mob.size = Size.by_id(_limit(parse_int(line), -1, len(Size) - 1))
        self.done()

    def copy_from(self, line: str) -> None:
        proto = self.world.mob_proto(mob_vnum(parse_int(line)))
        if proto is not None:
            self.edit_copy_of(proto)
        else:
            self.send("That mob does not exist.\r\n")
        self.done()

    def confirm_delete(self, line: str) -> None:
        sure = yes_or_no(line)
        if sure is True:
            deleted = delete_mobile(self.world, self.mob.nr) is not None
            self.send("Mobile deleted.\r\n" if deleted else "Couldn't delete the mobile!\r\n")
            self.leave()
        elif sure is False:
            self.menu()
        else:
            self.send("Please answer 'Y' or 'N': ")
            self.done()


def start_mob_editor(d: descriptor_data, editor: MobEditor, number: int) -> None:
    """The end of do_oasis_medit(): the prototype (or a new mobile) copied into the editor, and its menu."""
    g = d.world
    ch = editor.ch
    editor.vnum = mob_vnum(number)
    proto = g.mob_proto(editor.vnum)
    if proto is not None:
        editor.edit_copy_of(proto)
    else:
        editor.edit_new()
    editor.menu()
    editor.open(ConnectionState.MEDIT)
    mudlog(g, LogLevel.BRIEF, AdminLevel.IMMORTAL, True, "OLC: {} starts editing zone {:d} allowed zone {:d}",
           ch.display_name(), nn(editor.zone).number, raw_or_none(ch.olc_zone))  # fmt: skip
