"""OasisOLC, mobiles, as libs/dbat/src/olc/medit.cpp: the mob editor, a copy of a mobile prototype put into the world
on saving. (Original author: Levork; Harvey Gilpin, George Greer.)"""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.command import acmd
from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_IMMORT,
    CLASS_NPC_COMMONER,
    CON_MEDIT,
    CONTEXT_MEDIT_AC,
    CONTEXT_MEDIT_ACCURACY,
    CONTEXT_MEDIT_ADD_HP,
    CONTEXT_MEDIT_AFF_FLAGS,
    CONTEXT_MEDIT_ALIAS,
    CONTEXT_MEDIT_ALIGNMENT,
    CONTEXT_MEDIT_CONFIRM_SAVESTRING,
    CONTEXT_MEDIT_D_DESC,
    CONTEXT_MEDIT_DAMAGE,
    CONTEXT_MEDIT_DEFAULT_POS,
    CONTEXT_MEDIT_EXP,
    CONTEXT_MEDIT_GOLD,
    CONTEXT_MEDIT_L_DESC,
    CONTEXT_MEDIT_LEVEL,
    CONTEXT_MEDIT_MAIN_MENU,
    CONTEXT_MEDIT_NDD,
    CONTEXT_MEDIT_NPC_FLAGS,
    CONTEXT_MEDIT_NUM_HP_DICE,
    CONTEXT_MEDIT_POS,
    CONTEXT_MEDIT_S_DESC,
    CONTEXT_MEDIT_SDD,
    CONTEXT_MEDIT_SEX,
    CONTEXT_MEDIT_SIZE_HP_DICE,
    LOG_BRF,
    LOG_CMP,
    MAX_PERSONALITIES,
    MOB_TRIGGER,
    NUM_CLASSES,
    NUM_POSITIONS,
    NUM_RACES,
    NUM_SIZES,
    RACE_HUMAN,
    SEX_MALE,
    SIZE_UNDEFINED,
    action_bits,
    aff_flag,
    affected_bits,
    genders,
    mob_flag,
    npc_personality,
    position_types,
    size_names,
)
from dbat.db.world.mobiles import save_mobiles
from dbat.dg.dg_db_scripts import assign_triggers
from dbat.dg.dg_handler import copy_proto_script, extract_script
from dbat.entities.accessors import (
    char_get_accuracy_mod,
    char_get_alias,
    char_get_armor,
    char_get_ddesc,
    char_get_exp,
    char_get_gold,
    char_get_invis_level,
    char_get_ldesc,
    char_get_mob_specials_damnodice,
    char_get_mob_specials_damsizedice,
    char_get_mob_specials_default_pos,
    char_get_olc_zone,
    char_get_personality,
    char_get_race_level,
    char_get_sdesc,
    char_set_accuracy_mod,
    char_set_alias,
    char_set_armor,
    char_set_class,
    char_set_ddesc,
    char_set_exp,
    char_set_gold,
    char_set_ldesc,
    char_set_mob_specials_damnodice,
    char_set_mob_specials_damsizedice,
    char_set_mob_specials_default_pos,
    char_set_personality,
    char_set_race_level,
    char_set_sdesc,
    char_set_size,
)
from dbat.entities.character_utils import (
    char_aff_set,
    char_get_class,
    char_get_name,
    char_mob_flagged,
    char_mob_set,
    char_reset_aff_abils,
    char_sensei_name,
    char_true_race_name,
    find_zone,
    getCurKI,
    getCurPL,
    getCurST,
    mob_proto_of,
    race_get_size,
)
from dbat.entities.characters import clear_char
from dbat.entities.iterate import each_char
from dbat.flag_set import flag_count, flag_from_index, flag_names
from dbat.net.output import write_to_output
from dbat.olc.genmob import add_mobile, copy_mobile, delete_mobile, free_mobile
from dbat.olc.genolc import olc_list_columns, text_or_undefined
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.limits import MAX_MOB_DESC, MAX_MOB_EXP, MAX_MOB_GOLD
from dbat.olc.modify import smash_tilde, string_write, text_slot
from dbat.olc.oasis import clear_screen
from dbat.olc.script_editor import script_editor
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, olc_session, yes_or_no
from dbat.structs import GameWorld, char_data, descriptor_data, mob_vnum, zone_data
from dbat.systems.class_ import sensei_exists, sensei_name
from dbat.systems.races import get_size, race_exists, race_name
from dbat.util.cint import int8, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import rand_number
from dbat.util.stringutils import parse_int, search_replace
from dbat.vnum import raw_or_none

__all__ = ["mob_editor", "start_mob_editor"]

NUM_GENDERS = 3  # the sexes medit offers


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


@dataclass(frozen=True, slots=True)
class _number_field:
    """A number of the main menu's that is only typed. Some are no longer kept, but still turn autobalance off."""

    key: str
    set: Callable[[char_data, int], None] | None  # None: the number is ignored
    unbalances: bool  # turns the mob's autobalance off
    context: int


_NUMBERS = (
    _number_field("6", lambda m, n: char_set_race_level(m, _limit(n, 1, 150)), False, CONTEXT_MEDIT_LEVEL),
    _number_field("7", lambda m, n: setattr(m, "alignment", _limit(n, -1000, 1000)), False, CONTEXT_MEDIT_ALIGNMENT),
    _number_field("8", lambda m, n: char_set_accuracy_mod(m, _limit(n, 0, 50)), True, CONTEXT_MEDIT_ACCURACY),
    _number_field("9", None, True, CONTEXT_MEDIT_DAMAGE),  # damage mod no longer exists
    _number_field("a", lambda m, n: char_set_mob_specials_damnodice(m, _limit(n, 0, 30)), True, CONTEXT_MEDIT_NDD),
    _number_field("b", lambda m, n: char_set_mob_specials_damsizedice(m, _limit(n, 0, 127)), True, CONTEXT_MEDIT_SDD),
    _number_field("c", None, True, CONTEXT_MEDIT_NUM_HP_DICE),  # hit dice no longer exist
    _number_field("d", None, True, CONTEXT_MEDIT_SIZE_HP_DICE),
    _number_field("e", None, True, CONTEXT_MEDIT_ADD_HP),
    _number_field("f", lambda m, n: char_set_armor(m, _limit(n, 10, 200000)), True, CONTEXT_MEDIT_AC),
    _number_field("g", lambda m, n: char_set_exp(m, _limit(n, 0, MAX_MOB_EXP)), True, CONTEXT_MEDIT_EXP),
    _number_field("h", lambda m, n: char_set_gold(m, _limit(n, 0, MAX_MOB_GOLD)), False, CONTEXT_MEDIT_GOLD),
)


@dataclass(frozen=True, slots=True)
class _text_field:
    """A one-line text of the main menu's"""

    key: str
    set: Callable[[char_data, str], None]
    context: int


_TEXTS = (
    _text_field("2", lambda m, t: char_set_alias(m, text_or_undefined(t)), CONTEXT_MEDIT_ALIAS),
    _text_field("3", lambda m, t: char_set_sdesc(m, text_or_undefined(t)), CONTEXT_MEDIT_S_DESC),
    _text_field("4", lambda m, t: char_set_ldesc(m, "undefined" if not t else t + "\r\n"), CONTEXT_MEDIT_L_DESC),
)

# What the editor is asking
(_MAIN_MENU, _CONFIRM_SAVE, _TEXT, _DESCRIPTION, _NPC_FLAGS, _AFF_FLAGS, _NUMBER, _SEX, _POSITION, _DEFAULT_POSITION,
 _PERSONALITY, _KLASS, _RACE, _SIZE, _COPY, _CONFIRM_DELETE, _SCRIPT) = range(17)  # fmt: skip

type _list_menu = Callable[[GameWorld, descriptor_data, mob_editor], None]


# ---- the lists the main menu chooses from ----


def _sex_menu(g: GameWorld, d: descriptor_data, e: mob_editor) -> None:
    clear_screen(g, d)
    for i in range(NUM_GENDERS):
        write_to_output(g, d, str_format("@g{:>2d}@n) {}\r\n", i, genders[i]))
    write_to_output(g, d, "Enter gender number : ")


def _positions_menu(g: GameWorld, d: descriptor_data, e: mob_editor) -> None:
    clear_screen(g, d)
    for i in range(NUM_POSITIONS):
        write_to_output(g, d, str_format("@g{:>2d}@n) {}\r\n", i, position_types[i]))
    write_to_output(g, d, "Enter position number : ")


def _personality_menu(g: GameWorld, d: descriptor_data, e: mob_editor) -> None:
    write_to_output(g, d, "@GPersonalities\n")
    write_to_output(g, d, "@D--------------@n\n")
    for i in range(MAX_PERSONALITIES):
        write_to_output(g, d, str_format("@w{:d}@D) @W{}@n\n", i + 1, npc_personality[i]))


def _npc_flags_menu(g: GameWorld, d: descriptor_data, e: mob_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, action_bits, flag_count(mob_flag), 1, "  ", 2)
    write_to_output(
        g, d, str_format("\r\nCurrent flags : @c{}@n\r\nEnter mob flags (0 to quit) : ", flag_names(e.mob.mob_flags))
    )


def _aff_flags_menu(g: GameWorld, d: descriptor_data, e: mob_editor) -> None:
    clear_screen(g, d)
    olc_list_columns(g, d, affected_bits.names[1:], flag_count(aff_flag), 1, "  ", 2)
    write_to_output(
        g,
        d,
        str_format("\r\nCurrent flags   : @c{}@n\r\nEnter aff flags (0 to quit) : ", flag_names(e.mob.affected_by)),
    )


def _class_menu(g: GameWorld, d: descriptor_data, e: mob_editor) -> None:
    clear_screen(g, d)
    for i in range(NUM_CLASSES):
        if sensei_exists(i):
            write_to_output(g, d, str_format("@g{:>2d}@n) {}\r\n", i, sensei_name(i)))
    write_to_output(g, d, "Enter class number : ")


def _race_menu(g: GameWorld, d: descriptor_data, e: mob_editor) -> None:
    clear_screen(g, d)
    for r in range(NUM_RACES):
        write_to_output(g, d, str_format("@g{:>2d}@n) {:<20.20}  {}", r, race_name(r), "" if (r + 1) % 2 else "\r\n"))
    write_to_output(g, d, "Enter race number : ")


def _size_menu(g: GameWorld, d: descriptor_data, e: mob_editor) -> None:
    clear_screen(g, d)
    for i in range(-1, NUM_SIZES):
        write_to_output(
            g,
            d,
            str_format(
                "@g{:>2d}@n) {:<20.20}  {}",
                i,
                "DEFAULT" if i == SIZE_UNDEFINED else size_names[i],
                "" if (i + 2) % 2 else "\r\n",
            ),
        )
    write_to_output(g, d, "Enter size number (-1 for default): ")


_LISTS: dict[str, tuple[int, _list_menu]] = {
    "1": (_SEX, _sex_menu), "i": (_POSITION, _positions_menu), "j": (_DEFAULT_POSITION, _positions_menu),
    "k": (_PERSONALITY, _personality_menu), "l": (_NPC_FLAGS, _npc_flags_menu), "m": (_AFF_FLAGS, _aff_flags_menu),
    "n": (_KLASS, _class_menu), "o": (_RACE, _race_menu), "y": (_SIZE, _size_menu),
}  # fmt: skip

_CONTEXTS = {
    _MAIN_MENU: CONTEXT_MEDIT_MAIN_MENU, _CONFIRM_SAVE: CONTEXT_MEDIT_CONFIRM_SAVESTRING, _DESCRIPTION: CONTEXT_MEDIT_D_DESC,
    _NPC_FLAGS: CONTEXT_MEDIT_NPC_FLAGS, _AFF_FLAGS: CONTEXT_MEDIT_AFF_FLAGS, _SEX: CONTEXT_MEDIT_SEX, _POSITION: CONTEXT_MEDIT_POS,
    _DEFAULT_POSITION: CONTEXT_MEDIT_DEFAULT_POS,
}  # fmt: skip


class mob_editor(olc_session):
    """The mob editor: a copy of a mobile prototype, put into the world on saving"""

    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.vnum = mob_vnum(0)
        self.zone: zone_data | None = None
        self.mob = char_data()
        self.has_mob = False  # whether there's a mob to free
        self.changed = False
        self.text: _text_field | None = None
        self.number: _number_field | None = None
        self.script = script_editor(MOB_TRIGGER)

    def release(self, g: GameWorld) -> None:
        if self.has_mob:
            free_mobile(g, self.mob)
            self.has_mob = False

    def text_done(self, g: GameWorld, d: descriptor_data, action: int) -> None:
        self.menu(g, d)

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, nn(self.zone).number)

    def edit_new(self, g: GameWorld) -> None:
        mob = char_data()
        clear_char(mob)
        mob.sex = SEX_MALE
        char_set_class(mob, CLASS_NPC_COMMONER)
        mob.weight = rand_number(g, 100, 200)
        mob.height = rand_number(g, 100, 200)
        mental = int8(rand_number(g, 8, 16))
        mob.real_abils.wis = mental
        mob.real_abils.intel = mental
        mob.real_abils.str = mental
        physical = int8(rand_number(g, 8, 16))
        mob.real_abils.cha = physical
        mob.real_abils.con = physical
        mob.real_abils.dex = physical
        char_reset_aff_abils(mob)
        char_mob_set(mob, mob_flag.isnpc, True)
        mob.nr = None
        char_set_alias(mob, "mob unfinished")
        char_set_sdesc(mob, "the unfinished mob")
        char_set_ldesc(mob, "An unfinished mob stands here.\r\n")
        char_set_ddesc(mob, "It looks unfinished.\r\n")
        mob.race = RACE_HUMAN
        self.mob = mob
        self.has_mob = True
        self.script.triggers.clear()

    def edit_copy_of(self, g: GameWorld, proto: char_data) -> None:
        """The prototype's copy to edit: its triggers go to the script editor, and it has none of its own"""
        self.release(g)
        self.mob = char_data()
        copy_mobile(g, self.mob, proto)
        self.has_mob = True
        self.script.triggers = list(self.mob.proto_script)
        self.mob.script = None
        self.mob.proto_script = []

    def done(self, g: GameWorld, d: descriptor_data) -> None:
        """something was changed: back to the main menu"""
        self.changed = True
        self.menu(g, d)

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        m = self.mob
        clear_screen(g, d)
        write_to_output(g, d, str_format(
            "-- Mob Number:  [@c{:d}@n]\r\n@g1@n) Sex: @y{:<7.7}@n\t         @g2@n) Alias: @y{}\r\n@g3@n) S-Desc: @y{}\r\n@g4@n) L-Desc:-\r\n@y{}@g5@n) D-Desc:-\r\n@y{}@g6@n) Level:       [@c{:>4d}@n],  @g7@n) Alignment:    [@c{:>5d}@n]\r\n@g8@n) Accuracy Mod:[@c{:>4d}@n],  @g9@n) Damage Mod:   [@c{:>5d}@n]\r\n@gA@n) NumDamDice:  [@c{:>4d}@n],  @gB@n) SizeDamDice:  [@c{:>5d}@n]\r\n@gC@n) Num HP Dice: [@c{:>4d}@n],  @gD@n) Size HP Dice: [@c{:>5d}@n],  @gE@n) HP Bonus: [@c{:>5d}@n]\r\n@gF@n) Armor Class: [@c{:>4d}@n],  @gG@n) Exp:      [@c{:d}@n],  @gH@n) Gold:  [@c{:>8d}@n]\r\n",
            self.vnum, genders[m.sex], char_get_alias(m), char_get_sdesc(m), char_get_ldesc(m), char_get_ddesc(m), char_get_race_level(m),
            m.alignment, char_get_accuracy_mod(m), 0, char_get_mob_specials_damnodice(m), char_get_mob_specials_damsizedice(m),
            getCurPL(g, m), getCurKI(g, m), getCurST(g, m), char_get_armor(m), char_get_exp(m), char_get_gold(m)))  # fmt: skip
        write_to_output(g, d, str_format(
            "@gI@n) Position   : @y{:<10}@n,\t @gJ@n) Default   : @y{:<10}\r\n@gK@n) Personality: @Y{}@n\r\n@gL@n) NPC Flags  : @c{}\r\n@gM@n) AFF Flags  : @c{}\r\n@gN@n) Class      : @y{:<10}@n,\t @gO@n) Race      : @y{:<10}\r\n@gS@n) Script     : @c{}\r\n@gW@n) Copy mob              ,\t @gX@n) Delete mob\r\n@gY@n) Size       : @y{}\r\n@gZ@n) Wiznet     :\r\n@gQ@n) Quit\r\nEnter choice : ",
            position_types[m.position], position_types[char_get_mob_specials_default_pos(m)], npc_personality[char_get_personality(m)],
            flag_names(m.mob_flags), flag_names(m.affected_by), char_sensei_name(m), char_true_race_name(m),
            "Set." if self.script.triggers else "Not Set.", size_names[get_size(m)]))  # fmt: skip
        self.asking = _MAIN_MENU

    def takes_numbers(self) -> bool:
        """What is asked for numbers only, its answer refused otherwise (quirk: the script editor and deleting too,
        which want letters: the script editor can't be left, and nothing deleted)"""
        return self.asking not in (_MAIN_MENU, _CONFIRM_SAVE, _TEXT, _DESCRIPTION, _NPC_FLAGS, _AFF_FLAGS)

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        if self.takes_numbers():
            if not line or not (line[0].isdigit() or (line[0] == "-" and len(line) > 1 and line[1].isdigit())):
                write_to_output(g, d, "Field must be numerical, try again : ")
                return
        else:
            line = smash_tilde(line)
        n = parse_int(line)
        m = self.mob
        a = self.asking
        if a == _CONFIRM_SAVE:
            self.save_answer(g, d, line)
        elif a == _MAIN_MENU:
            self.main_menu_choice(g, d, line)
        elif a == _SCRIPT:
            if not self.script.parse(g, d, line):
                self.done(g, d)
        elif a == _TEXT:
            nn(self.text).set(m, line)
            self.done(g, d)
        elif a == _DESCRIPTION:  # the text editor has the lines
            self.done(g, d)
        elif a == _NPC_FLAGS:
            if n <= 0:
                self.done(g, d)
                return
            flag = flag_from_index(mob_flag, n - 1)
            if flag is not None:
                m.mob_flags.toggle(flag)
            _npc_flags_menu(g, d, self)
        elif a == _AFF_FLAGS:
            if n <= 0:
                self.done(g, d)
                return
            if n <= flag_count(
                aff_flag
            ):  # the menu's numbers are the flags' (quirk: so the last toggles bit 79, past them)
                m.affected_by.toggle_bit(n)
            # Remove unwanted bits right away. quirk: clears aff_flag.tamed alone, meant aff_flag.charm, aff_flag.poison,
            # aff_flag.group and aff_flag.sleep: their numbers or-ed as bits, 22 | 12 | 9 | 15 is 31
            char_aff_set(m, aff_flag.tamed, False)
            _aff_flags_menu(g, d, self)
        elif a == _PERSONALITY:
            if n <= 0:
                self.done(g, d)
                return
            if n <= MAX_PERSONALITIES:  # menu choice 1..N is npc_personality[0..N-1]
                char_set_personality(m, n - 1)
            _personality_menu(g, d, self)
        elif a == _NUMBER:
            f = nn(self.number)
            if f.set is not None:
                f.set(m, n)
            if f.unbalances and char_mob_flagged(m, mob_flag.autobalance):
                m.mob_flags.toggle(mob_flag.autobalance)
            self.done(g, d)
        elif a == _SEX:
            m.sex = _limit(n, 0, NUM_GENDERS - 1)
            self.done(g, d)
        elif a == _POSITION:
            m.position = _limit(n, 0, NUM_POSITIONS - 1)
            self.done(g, d)
        elif a == _DEFAULT_POSITION:
            char_set_mob_specials_default_pos(m, _limit(n, 0, NUM_POSITIONS - 1))
            self.done(g, d)
        elif a == _KLASS:  # quirk: the answer is ignored, and the class stays
            if not char_get_class(m):
                char_set_class(m, CLASS_NPC_COMMONER)
            self.done(g, d)
        elif a == _RACE:
            if not race_exists(n):
                write_to_output(g, d, "That's not a race!")
            else:
                m.race = n
                char_set_size(m, race_get_size(m.race))  # Change racial size based on race choice.
            self.done(g, d)
        elif a == _SIZE:
            char_set_size(m, _limit(n, -1, NUM_SIZES - 1))
            self.done(g, d)
        elif a == _COPY:
            proto = mob_proto_of(g, mob_vnum(n))
            if proto is not None:
                self.edit_copy_of(g, proto)
            else:
                write_to_output(g, d, "That mob does not exist.\r\n")
            self.done(g, d)
        elif a == _CONFIRM_DELETE:
            sure = yes_or_no(line)
            if sure is True:
                write_to_output(
                    g,
                    d,
                    "Mobile deleted.\r\n" if delete_mobile(g, m.nr) is not None else "Couldn't delete the mobile!\r\n",
                )
                leave_olc(g, d)
            elif sure is False:
                self.menu(g, d)
            else:
                write_to_output(g, d, "Please answer 'Y' or 'N': ")
                self.done(g, d)

    def save_answer(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        char_mob_set(self.mob, mob_flag.isnpc, True)  # Ensure mob has mob_flag.isnpc set or things will go pear shaped.
        save = yes_or_no(line)
        if save is None:
            write_to_output(g, d, "Invalid choice!\r\n")
            write_to_output(g, d, "Do you wish to save the mobile? : ")
            return
        ch = nn(d.character)
        if save:
            if add_mobile(g, self.mob, self.vnum) == mob_vnum(-1):  # add_mobile gives back the vnum: only ever for -1
                mud_log("medit_save_internally: add_mobile failed.")
            else:
                proto = nn(mob_proto_of(g, self.vnum))
                proto.proto_script = list(self.script.triggers)  # for new copies
                for live in list(each_char(g)):  # and those in the game
                    if live.nr != self.vnum:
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
                "OLC: {} edits mob {:d}",
                char_get_name(ch),
                self.vnum,
            )
            if g.config_info.operation.auto_save_olc:
                save_mobiles(g, find_zone(g, nn(find_zone_by_thing(g, self.vnum.value)).number))
                write_to_output(g, d, "Mobile saved to disk.\r\n")
            else:
                write_to_output(g, d, "Mobile saved to memory.\r\n")
        leave_olc(g, d)

    def main_menu_choice(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        key = line[:1].lower()
        t = next((t for t in _TEXTS if t.key == key), None)
        if key and t is not None:
            write_to_output(g, d, "\r\nEnter new text :\r\n] ")
            self.text = t
            self.asking = _TEXT
            return
        f = next((f for f in _NUMBERS if f.key == key), None)
        if key and f is not None:
            write_to_output(g, d, "\r\nEnter new value : ")
            self.number = f
            self.asking = _NUMBER
            return
        if key in _LISTS:
            asks, show = _LISTS[key]
            self.asking = asks
            show(g, d, self)
            return
        if key == "q":
            if self.changed:
                write_to_output(g, d, "Do you wish to save your changes? : ")
                self.asking = _CONFIRM_SAVE
            else:
                leave_olc(g, d)
        elif key == "5":
            self.asking = _DESCRIPTION
            send_editor_help(g, d)
            write_to_output(g, d, "Enter mob description:\r\n\r\n")
            if char_get_ddesc(self.mob):
                write_to_output(g, d, char_get_ddesc(self.mob))
            string_write(d, text_slot(self.mob, "description"), MAX_MOB_DESC, 0)
            self.changed = True
        elif key == "s":
            self.asking = _SCRIPT
            self.script.menu(g, d)
        elif key == "w":
            write_to_output(g, d, "Copy what mob? ")
            self.asking = _COPY
        elif key == "x":
            write_to_output(g, d, "Are you sure you want to delete this mobile? ")
            self.asking = _CONFIRM_DELETE
        elif key == "z":
            message = search_replace(line, "z ", "")  # quirk: every "z " in it, and not "Z "
            acmd("do_wiznet")(g, nn(d.character), message, 0, 0)
            self.done(g, d)  # quirk: as though something had changed
        else:
            self.menu(g, d)

    def help_context(self, d: descriptor_data) -> int | None:
        a = self.asking
        if a == _TEXT:
            return nn(self.text).context
        if a == _NUMBER:
            return nn(self.number).context
        if a == _SCRIPT:
            return self.script.help_context()
        return _CONTEXTS.get(a)


def start_mob_editor(g: GameWorld, d: descriptor_data, editor: mob_editor, number: int) -> None:
    """The end of do_oasis_medit(): the prototype (or a new mobile) copied into the editor, and its menu."""
    ch = nn(d.character)
    editor.vnum = mob_vnum(number)
    proto = mob_proto_of(g, editor.vnum)
    if proto is not None:
        editor.edit_copy_of(g, proto)
    else:
        editor.edit_new(g)
    editor.menu(g, d)
    begin_editing(g, d, CON_MEDIT)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} starts editing zone {:d} allowed zone {:d}", char_get_name(ch), nn(editor.zone).number,
           raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip
