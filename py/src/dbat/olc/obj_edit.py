"""Player level object editing, as libs/dbat/src/olc/obj_edit.cpp: a player's order at the equipment menus
(CON_POBJ), custom equipment built for RPP or one of their things restrung. It lives on the connection (d.pobj), and
isn't an OLC editor: the player isn't building, and isn't shown or logged as using OLC. It asks its questions as the
editors do, each answer going to the method asked for it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.other.rp import log_custom
from dbat.consts import (
    VAL_WEAPON_DAMTYPE,
    AttackType,
    ConnectionState,
    ExtraFlag,
    WearFlag,
)
from dbat.entities import Object
from dbat.entities.flags import set_flag
from dbat.net.accounts import save_account
from dbat.net.output import write_to_output
from dbat.storage.players import append_custom
from dbat.structs import descriptor_data, obj_vnum
from dbat.systems.races import get_size
from dbat.util.asserts import nn
from dbat.util.formatting import Formattable, str_format
from dbat.util.stringutils import parse_int, str_eq_nocase

__all__ = ["CustomOrder", "EquipmentOrder", "Restring", "start_custom_order", "start_restring"]

# What custom equipment is, by its type
_CUSTOM_TYPES = ("Error", "Armor Slot", "Gi Slot", "Wrist Slot", "Ear Slot", "Finger Slot", "Eye Slot",
                 "Hands Slot", "Feet Slot", "Belt Slot", "Legs Slot", "Arms Slot", "Head Slot", "Neck Slot",
                 "Back Slot", "Shoulder Slot", "Weapon")  # fmt: skip

# Where custom equipment of each type (but the weapon) is worn
_CUSTOM_WEAR = (None, WearFlag.BODY, WearFlag.ABOUT, WearFlag.WRIST, WearFlag.EAR, WearFlag.FINGER, WearFlag.EYE,
                WearFlag.HANDS, WearFlag.FEET, WearFlag.WAIST, WearFlag.LEGS, WearFlag.ARMS, WearFlag.HEAD,
                WearFlag.NECK, WearFlag.PACK, WearFlag.SH)  # fmt: skip

# A custom weapon's kind, and the damage it does
_CUSTOM_WEAPONS = ("Not A Weapon", "Sword", "Dagger", "Spear", "Club", "Gun", "Brawling")
_CUSTOM_DAMAGE = (
    AttackType.HIT,
    AttackType.SLASH,
    AttackType.PIERCE,
    AttackType.STAB,
    AttackType.CRUSH,
    AttackType.BLAST,
    AttackType.POUND,
)

_CUSTOM_ARMOR = obj_vnum(20099)
_CUSTOM_WEAPON = obj_vnum(20098)


@dataclass(frozen=True, slots=True)
class _order_text:
    """One of the order's texts: its menu choice, where it goes, and how long it may be"""

    choice: str
    attr: str
    limit: int
    too_long: str
    no_colour: bool  # colour codes refused


_NAME = _order_text("1", "name", 100, "@wToo long. Limit is 100 character.@n\r\n", True)
_SHORT = _order_text("2", "short_desc", 150, "@wToo long. Limit is 200 character.@n\r\n", False)  # quirk: says 200
_LONG = _order_text("3", "long_desc", 200, "@wToo long. Limit is 200 character.@n\r\n", False)

type _Answer = Callable[[str], None]


class EquipmentOrder:
    """What the player is ordering, and what the next line typed answers."""

    def __init__(self, d: descriptor_data, name: str, short_desc: str, long_desc: str) -> None:
        self.d = d
        self.name = name
        self.short_desc = short_desc
        self.long_desc = long_desc
        self.type = 1  # the custom equipment's type, from 1 (16 is a weapon)
        self.weapon = 0  # its weapon's kind, from 1; 0 for none
        self._answer: _Answer | None = None

    def send(self, fmt: str, *args: Formattable) -> None:
        write_to_output(self.d, str_format(fmt, *args) if args else fmt)

    def ask(self, answer: _Answer) -> None:
        self._answer = answer

    def parse(self, line: str) -> None:
        """nanny()'s handler for CON_POBJ"""
        if self._answer is not None:
            self._answer(line)

    def finish(self) -> None:
        """The player is done with the menu"""
        self.d.pobj = None
        self.d.connected = ConnectionState.PLAYING

    def menu(self) -> None:
        raise NotImplementedError

    def main_choice(self, choice: str) -> None:
        raise NotImplementedError

    def ask_main(self) -> None:
        self.ask(lambda line: self.main_choice(line[0] if line else "\0"))

    def custom_menu(self) -> None:
        self.send("@GCustom Equipment Construction Menu@n\n")
        self.send("@D-----------------------------------------@n\n")
        self.send("@C1@D) @WKeyword Name     @D: @w{}@n\n", self.name)
        self.send("@C2@D) @WShort Description@D: @w{}@n\n", self.short_desc)
        self.send("@C3@D) @WLong Description @D: @w{}@n\n", self.long_desc)
        self.send("@C4@D) @WEquipment Type   @D: @w{}@n\n", _CUSTOM_TYPES[self.type])
        self.send("@C5@D) @WWeapon Type      @D: @w{}@n\n", _CUSTOM_WEAPONS[self.weapon])
        self.send("@CQ@D) @WQuit Menu@n\n")
        self.ask_main()

    def ask_text(self, t: _order_text) -> None:
        self.ask(lambda line: self.text_answer(t, line))

    def text_answer(self, t: _order_text, line: str) -> None:
        if not line:
            self.send("@wNothing entered. Keeping what was previously entered.@n\r\n")
            if isinstance(self, Restring) and t is not _NAME:  # quirk: the custom menu
                self.custom_menu()
            else:
                self.menu()
            return
        if t.no_colour and "@" in line:
            self.send("@RNO COLORCODE IN THE KEYWORD NAME.@n")
            self.send("@wEnter: @n\n")
            return
        if len(line) > t.limit:
            self.send(t.too_long)
            self.send("@wEnter: @n\n")
            return
        setattr(self, t.attr, line)
        self.menu()

    def ask_quit(self, question: str, quit: _Answer) -> None:
        def answer(line: str) -> None:
            if not line:
                self.send(question)
            else:
                quit(line)

        self.send(question)
        self.ask(answer)


class Restring(EquipmentOrder):
    """One of the player's things, restrung for zenni"""

    _QUESTION = "Save current changes and be charged?\r\nYes or No\r\n"

    def __init__(self, d: descriptor_data, obj: Object) -> None:
        super().__init__(d, obj.name, obj.short_description, obj.description)
        self.was = obj.short_description
        self.restrung_id = obj.id

    def menu(self) -> None:
        self.send("@GEquipment Restring Menu@n\n")
        self.send("@D-----------------------------------------@n\n")
        self.send("@C1@D) @WKeyword Name     @D: @w{}@n\n", self.name)
        self.send("@C2@D) @WShort Description@D: @w{}@n\n", self.short_desc)
        self.send("@C3@D) @WLong Description @D: @w{}@n\n", self.long_desc)
        self.send("@CQ@D) @WQuit Menu@n\n")
        self.ask_main()

    def main_choice(self, choice: str) -> None:
        match choice:
            case "1":
                self.send("@wCurrent Equipment's Keyword Name @D<@Y{}@D>@n\r\n", self.name)
                self.send("@wEnter Name @D(@RDo not use colorcode!@D)@w:@n \n")
                self.ask_text(_NAME)
            case "2":
                self.send("@wCurrent Equipment's Short Desc @D<@Y{}@D>@n\r\n", self.short_desc)
                self.send("@wEnter Short Desc@w:@n \n")
                self.ask_text(_SHORT)
            case "3":
                self.send("@wCurrent Equipment's Long Desc @D<@Y{}@D>@n\r\n", self.long_desc)
                self.send("@wEnter Long Desc@w:@n \n")
                self.ask_text(_LONG)
            case "Q" | "q":
                self.ask_quit(self._QUESTION, self.quit)
            case _:
                self.menu()

    def quit(self, line: str) -> None:
        g = self.d.world
        ch = nn(self.d.character)
        if str_eq_nocase(line, "yes") or str_eq_nocase(line, "y"):
            obj = g.objects.find(self.restrung_id)
            if obj is None:  # it went while being restrung
                self.send("That item no longer exists. Canceling purchase at no cost.\r\n")
                self.finish()
                return
            obj.name = self.name
            obj.short_description = self.short_desc
            obj.description = self.long_desc
            ch.gold = ch.gold - 5000
            set_flag(obj, ExtraFlag.RESTRING, True)
            self.send("Purchase complete.")
            g.send_to_imm(str_format("Restring Eq: {} has bought: {}, which was {}.", ch.display_name(),
                                     obj.short_description, self.was))  # fmt: skip
            self.finish()
        elif str_eq_nocase(line, "no") or str_eq_nocase(line, "n"):
            self.send("Canceling purchase at no cost.\r\n")
            g.send_to_imm(str_format("Restring Eq: {} has canceled their equipment restring.", ch.display_name()))
            self.finish()
        else:
            self.send(self._QUESTION)


class CustomOrder(EquipmentOrder):
    """Custom equipment built for RPP, starting from a generic armour vest"""

    _QUESTION = "@wPurchase this custom piece? (Y or N)@n\r\n"

    def __init__(self, d: descriptor_data) -> None:
        super().__init__(d, "Generic Armor Vest", "@cGeneric @DArmor @WVest@n",
                         "@wA @cgeneric @Darmor @Wvest@w is lying here@n")  # fmt: skip

    def menu(self) -> None:
        self.custom_menu()

    def main_choice(self, choice: str) -> None:
        match choice:
            case "1":
                self.send("@wEnter Equipment's Keyword Name @D(@RDo not use colorcode!@D)@w.@n\r\n")
                self.send("@wEnter: @n\n")
                self.ask_text(_NAME)
            case "2":
                self.send("@wEnter Equipment's Short Description. This is the colored name you see in your inventory "
                          "or when the eq is used.@n\r\n")  # fmt: skip
                self.send("@wEnter: @n\n")
                self.ask_text(_SHORT)
            case "3":
                self.send("@wEnter Equipment's Long Description. This is the colored name you see when it's seen in a "
                          "room. @D(@RNo punctuation at the end!@D)@n\r\n")  # fmt: skip
                self.send("@wEnter: @n\n")
                self.ask_text(_LONG)
            case "4":
                self.send("@wEnter number to select type of equipment you want it to be: @n\n")
                self.send("@D[ @C--1@W) @cArmor Slot  @C--2@W) @cGi Slot     @C--3@W) @cWrist Slot   @D]@n\n")
                self.send("@D[ @C--4@W) @cEar Slot    @C--5@W) @cFinger Slot @C--6@W) @cEye Slot     @D]@n\n")
                self.send("@D[ @C--7@W) @cHands Slot  @C--8@W) @cFeet Slot   @C--9@W) @cBelt Slot    @D]@n\n")
                self.send("@D[ @C-10@W) @cLegs Slot   @C-11@W) @cArms Slot   @C-12@W) @cHead Slot    @D]@n\n")
                self.send("@D[ @C-13@W) @cNeck Slot   @C-14@W) @cBack Slot   @C-15@W) @cShoulder Slot@D]@n\n")
                self.send("@D[ @C-16@W) @cWeapon@n\r\n")
                self.send("@wEnter: @n\n")
                self.ask(lambda line: self.number_answer("type", line, 16, 1))
            case "5":
                if self.type != 16:
                    self.send("@wYou can only use this part of the menu if you select the weapon type.@n\r\n")
                    return
                self.send("@wEnter number to select type of weapon you want it to be: @n\n")
                self.send("@D[ @C--1@W) @cSword       @C--2@W) @cDagger      @C--3@W) @cSpear        @D]@n\n")
                self.send("@D[ @C--4@W) @cClub        @C--5@W) @cGun         @C--6@W) @cBrawling     @D]@n\n")
                self.send("@wEnter: @n\n")
                self.ask(lambda line: self.number_answer("weapon", line, 6, 0))
            case "q" | "Q":
                self.ask_quit(self._QUESTION, self.quit)
            case _:
                self.custom_menu()

    def number_answer(self, attr: str, line: str, most: int, refused: int) -> None:
        """A number to choose from 1 to most, or the error and the choice again; none for an empty line"""
        if not line:
            self.send("@wNothing entered. Returning to main menu.@n\r\n")
            self.menu()
            return
        value = parse_int(line)
        if value < 1 or value > most:
            self.send("@wValue must be between 1 and {:d}.@n\r\n", most)
            self.send("@wEnter: @n\n")
            setattr(self, attr, refused)
            return
        setattr(self, attr, value)
        if attr == "type" and self.type == 16:
            self.weapon = 1
        self.menu()

    def quit(self, line: str) -> None:
        d = self.d
        g = d.world
        ch = nn(d.character)
        if str_eq_nocase(line, "n"):
            self.send("Canceling purchase at no cost.\r\n")
            g.send_to_imm(str_format("Custom Eq: {} has canceled their custom eq construction.", ch.display_name()))
            self.finish()
            return
        if not str_eq_nocase(line, "y"):  # quirk: anything else is ignored, and the question not asked again
            return

        self.send("@wPurchase complete.@n\r\n")
        d.connected = ConnectionState.PLAYING
        obj = nn(g.read_object(_CUSTOM_ARMOR if self.weapon == 0 else _CUSTOM_WEAPON))
        ch.inventory.add(obj)
        if self.weapon == 0 and self.type < len(_CUSTOM_WEAR) and (wear := _CUSTOM_WEAR[self.type]) is not None:
            set_flag(obj, wear, True)
        obj.name = self.name
        obj.short_description = self.short_desc
        obj.description = self.long_desc
        if self.weapon != 0:
            obj.value[VAL_WEAPON_DAMTYPE] = _CUSTOM_DAMAGE[self.weapon].number()
            obj.level = 20
        set_flag(obj, ExtraFlag.SLOT2, True)
        d.pobj = None
        ch.rp = ch.rp - 20
        d.acct.rpp -= 20
        save_account(d)
        obj.size = get_size(ch)
        set_flag(obj, ExtraFlag.CUSTOM, True)
        g.send_to_imm(str_format("Custom Eq: {} has bought: {}.", ch.display_name(), obj.short_description))
        if not ch.is_npc():
            append_custom(nn(ch.desc).acct.user, obj.short_description)
        log_custom(d, obj)


def start_custom_order(d: descriptor_data) -> None:
    """Starts the custom equipment menu, on a generic armour vest"""
    d.connected = ConnectionState.PLAYER_OBJECT
    d.pobj = CustomOrder(d)
    d.pobj.menu()


def start_restring(d: descriptor_data, obj: Object) -> None:
    """Starts the restring menu for obj"""
    d.connected = ConnectionState.PLAYER_OBJECT
    d.pobj = Restring(d, obj)
    d.pobj.menu()
