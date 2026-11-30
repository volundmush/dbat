"""OasisOLC, guilds, as libs/dbat/src/olc/gedit.cpp: the guild editor, a copy of one guild put into the world when
saved."""

# ruff: noqa: E501, SIM102 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import (
    ADMLVL_BUILDER,
    ADMLVL_IMMORT,
    CON_GEDIT,
    CONTEXT_GEDIT_CHARGE,
    CONTEXT_GEDIT_CLOSE,
    CONTEXT_GEDIT_CONFIRM_SAVESTRING,
    CONTEXT_GEDIT_MAIN_MENU,
    CONTEXT_GEDIT_MINLVL,
    CONTEXT_GEDIT_NO_CASH,
    CONTEXT_GEDIT_NO_SKILL,
    CONTEXT_GEDIT_NO_TRAIN,
    CONTEXT_GEDIT_OPEN,
    CONTEXT_GEDIT_SELECT_LANGS,
    CONTEXT_GEDIT_SELECT_SKILLS,
    CONTEXT_GEDIT_TRAINER,
    LOG_BRF,
    LOG_CMP,
    NUM_FEATS_DEFINED,
    NUM_TRADERS,
    SKILL_TABLE_SIZE,
    guild_default_no_gold,
    guild_default_no_skill,
    skill_kind,
    trade_flag,
    trade_letters,
)
from dbat.db.world.guilds import save_guilds
from dbat.entities.accessors import char_get_invis_level, char_get_olc_zone, char_get_sdesc
from dbat.entities.character_utils import char_get_name, mob_index_of, mob_proto_of, send_to_char
from dbat.flag_set import flag_from_index, flag_names
from dbat.io.reader import scan_float
from dbat.net.output import write_to_output
from dbat.olc.gengld import add_guild, copy_guild, find_guild
from dbat.olc.genshp import set_npc_message
from dbat.olc.genzon import find_zone_by_thing
from dbat.olc.modify import smash_tilde
from dbat.olc.oasis import clear_screen
from dbat.olc.session import begin_editing, leave_olc, log_stops_editing, minus_without_digit, olc_session, yes_or_no
from dbat.structs import GameWorld, descriptor_data, flag_set, guild_data, guild_vnum, mob_vnum, zone_data
from dbat.systems.spec_procs import guild as guild_proc
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mudlog
from dbat.util.stringutils import parse_int
from dbat.vnum import raw_or_none

__all__ = ["guild_editor", "start_guild_editor"]


def _limit(n: int, lo: int, hi: int) -> int:
    return lo if n < lo else hi if n > hi else n


# What the guild editor is asking; from _CHARGE on, the answer is a number
(_MAIN_MENU, _CONFIRM_SAVE, _NO_CASH, _NO_SKILL, _CHARGE, _OPEN, _CLOSE, _TRAINER, _NO_TRAIN, _MIN_LEVEL, _SKILLS,
 _LANGUAGES, _FEATS) = range(13)  # fmt: skip

# What a main menu key asks for
_FIELDS = {
    "0": (_TRAINER, "Enter vnum of guild master : "),
    "1": (_NO_SKILL, "\r\nEnter new text :\r\n] "),
    "2": (_NO_CASH, "\r\nEnter new text :\r\n] "),
    "3": (_OPEN, "When does this shop open (a day has 28 hours) ? \r\nEnter new value : "),
    "4": (_CLOSE, "When does this shop close (a day has 28 hours) ? \r\nEnter new value : "),
    "5": (_CHARGE, "\r\nEnter new value : "),
    "6": (_MIN_LEVEL, "Minumum Level will Train: "),
}

_CONTEXTS = {
    _MAIN_MENU: CONTEXT_GEDIT_MAIN_MENU, _CONFIRM_SAVE: CONTEXT_GEDIT_CONFIRM_SAVESTRING, _NO_CASH: CONTEXT_GEDIT_NO_CASH,
    _NO_SKILL: CONTEXT_GEDIT_NO_SKILL, _CHARGE: CONTEXT_GEDIT_CHARGE, _OPEN: CONTEXT_GEDIT_OPEN, _CLOSE: CONTEXT_GEDIT_CLOSE,
    _TRAINER: CONTEXT_GEDIT_TRAINER, _NO_TRAIN: CONTEXT_GEDIT_NO_TRAIN, _MIN_LEVEL: CONTEXT_GEDIT_MINLVL,
    _SKILLS: CONTEXT_GEDIT_SELECT_SKILLS, _LANGUAGES: CONTEXT_GEDIT_SELECT_LANGS,
    # quirk: the feats list has no context help
}  # fmt: skip


def _listed(g: GameWorld, skill: int, which: int) -> bool:
    """The skills the skills (or languages) menu lists"""
    info = g.spell_info[skill]
    if info.name == "!UNUSED!":
        return False
    if which == _SKILLS:
        return info.skilltype == flag_set(skill_kind, [skill_kind.skill])
    return info.skilltype.test(skill_kind.lang)


class guild_editor(olc_session):
    """The guild editor: a copy of one guild, put into the world when saved"""

    def __init__(self) -> None:
        self.asking = _MAIN_MENU
        self.zone: zone_data | None = None
        self.number = guild_vnum(0)  # set before the editor is shown
        self.guild = guild_data()
        self.changed = False

    def log_leaving(self, g: GameWorld, d: descriptor_data) -> None:
        log_stops_editing(g, d, nn(self.zone).number)

    def takes_numbers(self) -> bool:
        return self.asking >= _CHARGE

    def edit_new(self) -> None:
        guild = self.guild = guild_data()
        guild.gm = None
        guild.close = 28
        guild.charge = 1.0
        guild.no_such_skill = guild_default_no_skill
        guild.not_enough_gold = guild_default_no_gold

    def no_train_menu(self, g: GameWorld, d: descriptor_data) -> None:
        clear_screen(g, d)
        for i in range(NUM_TRADERS):
            write_to_output(
                g, d, str_format("@g{:>2d}@n) {:<20.20}   {}", i + 1, trade_letters[i], "" if (i + 1) % 2 else "\r\n")
            )
        write_to_output(
            g,
            d,
            str_format(
                "\r\nCurrent train flags: @c{}@n\r\nEnter choice, 0 to quit : ", flag_names(self.guild.with_who)
            ),
        )
        self.asking = _NO_TRAIN

    def teaching_menu(self, g: GameWorld, d: descriptor_data, which: int) -> None:
        """What the guild teaches of the skills, the languages or the feats, three to a line, to toggle by number"""
        clear_screen(g, d)
        write_to_output(g, d, "Feats known:\r\n" if which == _FEATS else "Skills known:\r\n")
        shown = 0

        def show(i: int, taught: bool, name: str) -> None:
            nonlocal shown
            write_to_output(g, d, str_format("@n[@c{:<3}@n] {:<3d} {:<20.20}  ", "YES" if taught else "NO", i, name))
            shown += 1
            if shown % 3 == 0:
                write_to_output(g, d, "\r\n")

        if which == _FEATS:
            for i in range(NUM_FEATS_DEFINED):
                if g.feat_list[i].in_game:
                    show(i, self.guild.feats[i], g.feat_list[i].name)
        else:
            for i in range(SKILL_TABLE_SIZE):
                if _listed(g, i, which):
                    show(i, self.guild.skills[i], g.spell_info[i].name)
        write_to_output(
            g, d, "\r\nEnter feat num, 0 to quit:  " if which == _FEATS else "\r\nEnter skill num, 0 to quit:  "
        )
        self.asking = which

    def menu(self, g: GameWorld, d: descriptor_data) -> None:
        guild = self.guild
        clear_screen(g, d)
        master = guild.gm is not None
        write_to_output(g, d, str_format(
            "-- Guild Number: [@c{:d}@n]\r\n@g 0@n) Guild Master : [@c{:d}@n] @y{}\r\n@g 1@n) Doesn't know skill:\r\n @y{}\r\n@g 2@n) Player no gold:\r\n @y{}\r\n@g 3@n) Open   :  [@c{:d}@n]\r\n@g 4@n) Close  :  [@c{:d}@n]\r\n@g 5@n) Charge :  [@c{:>3.1f}@n]\r\n@g 6@n) Minlvl :  [@c{:d}@n]\r\n@g 7@n) Who to Train:  @c{}\r\n@g 8@n) Feats Menu\r\n@g 9@n) Skills Menu\r\n@g B@n) Languages Menu\r\n@g Q@n) Quit\r\nEnter Choice : ",
            self.number, nn(mob_index_of(g, guild.gm)).vnum.value if master else -1,
            char_get_sdesc(nn(mob_proto_of(g, guild.gm))) if master else "None", guild.no_such_skill, guild.not_enough_gold,
            guild.open, guild.close, guild.charge, guild.minlvl, flag_names(guild.with_who)))  # fmt: skip
        self.asking = _MAIN_MENU

    def main_menu_choice(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        key = line[:1].lower()
        if key in _FIELDS:
            self.asking, prompt = _FIELDS[key]
            write_to_output(g, d, prompt)
            return
        if key == "q":
            if self.changed:
                write_to_output(g, d, "Do you wish to save the changes to the Guild? (y/n) : ")
                self.asking = _CONFIRM_SAVE
            else:
                leave_olc(g, d)
        elif key == "7":
            self.no_train_menu(g, d)
        elif key == "8":
            self.teaching_menu(g, d, _FEATS)
        elif key == "9":
            self.teaching_menu(g, d, _SKILLS)
        elif key == "b":
            self.teaching_menu(g, d, _LANGUAGES)
        else:
            self.menu(g, d)

    def save_answer(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        save = yes_or_no(line)
        if save is None:
            write_to_output(g, d, "Invalid choice!\r\nDo you wish to save the guild? : ")
            return
        ch = nn(d.character)
        if save:
            send_to_char(g, ch, "Saving Guild to memory.\r\n")
            self.guild.vnum = self.number
            add_guild(g, self.guild)
            mudlog(
                g,
                LOG_CMP,
                max(ADMLVL_BUILDER, char_get_invis_level(g, ch)),
                True,
                "OLC: {} edits guild {:d}",
                char_get_name(ch),
                self.number,
            )
            if g.config_info.operation.auto_save_olc:
                save_guilds(g, find_zone_by_thing(g, self.number.value))
                write_to_output(g, d, str_format("Guild {:d} saved to disk.\r\n", self.number))
            else:
                write_to_output(g, d, str_format("Guild {:d} saved to memory.\r\n", self.number))
        leave_olc(g, d)

    def parse(self, g: GameWorld, d: descriptor_data, line: str) -> None:
        if self.takes_numbers() and minus_without_digit(line):
            write_to_output(g, d, "Field must be numerical, try again : ")
            return
        n = parse_int(line)
        guild = self.guild
        a = self.asking
        if a == _CONFIRM_SAVE:
            self.save_answer(g, d, line)
            return
        if a == _MAIN_MENU:
            self.main_menu_choice(g, d, line)
            return
        if a in (_NO_SKILL, _NO_CASH):
            # a '~' would end the message early in the guild file
            text = smash_tilde(line)
            if a == _NO_SKILL:
                guild.no_such_skill = set_npc_message(g, d, guild.no_such_skill, text, False)
            else:
                guild.not_enough_gold = set_npc_message(g, d, guild.not_enough_gold, text, False)
        elif a == _TRAINER:
            if not line[:1].isdigit():  # quirk: so no guild master (-1) can't be asked for
                write_to_output(g, d, "Invalid response.\r\n")
                self.menu(g, d)
                return
            if mob_proto_of(g, mob_vnum(n)) is None:
                write_to_output(g, d, "That mobile does not exist, try again : ")
                return
            guild.gm = mob_vnum(n)
            index = nn(mob_index_of(g, mob_vnum(n)))  # the master's own special goes behind the guild's
            guild.func = index.func if index.func is not guild_proc else None
            index.func = guild_proc
        elif a == _OPEN:
            guild.open = _limit(n, 0, 28)
        elif a == _CLOSE:
            guild.close = _limit(n, 0, 28)
        elif a == _CHARGE:
            _, guild.charge = scan_float(line, guild.charge)
        elif a == _MIN_LEVEL:
            guild.minlvl = max(n, 0)
        elif a == _NO_TRAIN:
            trader = _limit(n, 0, NUM_TRADERS - 1)
            if trader > 0:  # quirk: the last can't be chosen
                guild.with_who.toggle(nn(flag_from_index(trade_flag, trader - 1)))  # 0 to NUM_TRADERS - 2
                self.no_train_menu(g, d)
                return
        elif a in (_SKILLS, _LANGUAGES, _FEATS):
            if n != 0:
                # quirk: any number is taken, listed or not, a negative one as the first
                if a == _FEATS:
                    i = _limit(n, 0, NUM_FEATS_DEFINED - 1)
                    guild.feats[i] = not guild.feats[i]
                else:
                    i = _limit(n, 0, SKILL_TABLE_SIZE - 1)
                    guild.skills[i] = not guild.skills[i]
                self.teaching_menu(g, d, a)
                return
        self.changed = True
        self.menu(g, d)

    def help_context(self, d: descriptor_data) -> int | None:
        return _CONTEXTS.get(self.asking)


def start_guild_editor(g: GameWorld, d: descriptor_data, editor: guild_editor, number: int) -> None:
    """The end of do_oasis_gedit(): the guild (or a new one) copied into the editor, and its menu."""
    ch = nn(d.character)
    editor.number = guild_vnum(number)
    existing = find_guild(g, editor.number)
    if existing is not None:
        copy_guild(editor.guild, existing)
    else:
        editor.edit_new()
    editor.menu(g, d)
    begin_editing(g, d, CON_GEDIT)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "OLC: {} starts editing zone {:d} allowed zone {:d}", char_get_name(ch), nn(editor.zone).number,
           raw_or_none(char_get_olc_zone(g, ch)))  # fmt: skip
