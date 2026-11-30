"""Player level object editing, as libs/dbat/src/olc/obj_edit.cpp: a player's order at the equipment menus
(CON_POBJ), custom equipment built for RPP or one of their things restrung. It lives on the connection (d.pobj), and
isn't an OLC session: the player isn't building, and isn't shown or logged as using OLC."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.other.rp import log_custom
from dbat.consts import (
    CON_PLAYING,
    CON_POBJ,
    TYPE_BLAST,
    TYPE_CRUSH,
    TYPE_HIT,
    TYPE_PIERCE,
    TYPE_POUND,
    TYPE_SLASH,
    TYPE_STAB,
    VAL_WEAPON_DAMTYPE,
    extra_flag,
    wear_flag,
)
from dbat.db.players.accounts import customWrite
from dbat.entities.accessors import (
    char_get_gold,
    char_get_rp,
    char_set_gold,
    char_set_rp,
    obj_by_id,
    obj_get_description,
    obj_get_id,
    obj_get_name,
    obj_get_short_description,
    obj_set_description,
    obj_set_level,
    obj_set_name,
    obj_set_short_description,
    obj_set_size,
    obj_set_value,
)
from dbat.entities.character_utils import char_get_name, send_to_imm
from dbat.entities.object_utils import obj_extra_set, obj_wear_set
from dbat.entities.objects import read_object
from dbat.entities.relocate import obj_to_char
from dbat.net.accounts import save_account
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, descriptor_data, obj_data, obj_vnum, pobj_order
from dbat.systems.races import get_size
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.stringutils import parse_int, str_eq_nocase

__all__ = ["pobj_edit_parse", "start_custom_order", "start_restring"]

_step = pobj_order.step
_kind = pobj_order.kind

# What custom equipment is, by its type
_CUSTOM_TYPES = ("Error", "Armor Slot", "Gi Slot", "Wrist Slot", "Ear Slot", "Finger Slot", "Eye Slot", "Hands Slot",
                 "Feet Slot", "Belt Slot", "Legs Slot", "Arms Slot", "Head Slot", "Neck Slot", "Back Slot", "Shoulder Slot",
                 "Weapon")  # fmt: skip

# Where custom equipment of each type (but the weapon) is worn
_CUSTOM_WEAR = (None, wear_flag.body, wear_flag.about, wear_flag.wrist, wear_flag.ear, wear_flag.finger, wear_flag.eye,
                wear_flag.hands, wear_flag.feet, wear_flag.waist, wear_flag.legs, wear_flag.arms, wear_flag.head,
                wear_flag.neck, wear_flag.pack, wear_flag.sh)  # fmt: skip

# A custom weapon's kind, and the damage it does
_CUSTOM_WEAPONS = ("Not A Weapon", "Sword", "Dagger", "Spear", "Club", "Gun", "Brawling")
_CUSTOM_DAMAGE = (0, TYPE_SLASH, TYPE_PIERCE, TYPE_STAB, TYPE_CRUSH, TYPE_BLAST, TYPE_POUND)

_CUSTOM_ARMOR = obj_vnum(20099)
_CUSTOM_WEAPON = obj_vnum(20098)


@dataclass(frozen=True, slots=True)
class _order_text:
    """One of the order's texts: where it goes, and how long it may be"""

    asked: pobj_order.step
    text: str  # the field
    limit: int
    too_long: str
    no_colour: bool  # colour codes refused


_TEXTS = (
    _order_text(_step.name_, "name", 100, "@wToo long. Limit is 100 character.@n\r\n", True),
    _order_text(
        _step.short_desc, "short_desc", 150, "@wToo long. Limit is 200 character.@n\r\n", False
    ),  # quirk: says 200
    _order_text(_step.long_desc, "long_desc", 200, "@wToo long. Limit is 200 character.@n\r\n", False),
)


def _custom_menu(g: GameWorld, d: descriptor_data) -> None:
    order = d.pobj
    write_to_output(g, d, "@GCustom Equipment Construction Menu@n\n")
    write_to_output(g, d, "@D-----------------------------------------@n\n")
    write_to_output(g, d, str_format("@C1@D) @WKeyword Name     @D: @w{}@n\n", order.name))
    write_to_output(g, d, str_format("@C2@D) @WShort Description@D: @w{}@n\n", order.short_desc))
    write_to_output(g, d, str_format("@C3@D) @WLong Description @D: @w{}@n\n", order.long_desc))
    write_to_output(g, d, str_format("@C4@D) @WEquipment Type   @D: @w{}@n\n", _CUSTOM_TYPES[order.type]))
    write_to_output(g, d, str_format("@C5@D) @WWeapon Type      @D: @w{}@n\n", _CUSTOM_WEAPONS[order.weapon]))
    write_to_output(g, d, "@CQ@D) @WQuit Menu@n\n")


def _restring_menu(g: GameWorld, d: descriptor_data) -> None:
    order = d.pobj
    write_to_output(g, d, "@GEquipment Restring Menu@n\n")
    write_to_output(g, d, "@D-----------------------------------------@n\n")
    write_to_output(g, d, str_format("@C1@D) @WKeyword Name     @D: @w{}@n\n", order.name))
    write_to_output(g, d, str_format("@C2@D) @WShort Description@D: @w{}@n\n", order.short_desc))
    write_to_output(g, d, str_format("@C3@D) @WLong Description @D: @w{}@n\n", order.long_desc))
    write_to_output(g, d, "@CQ@D) @WQuit Menu@n\n")


def _main_menu(g: GameWorld, d: descriptor_data) -> None:
    if d.pobj.what == _kind.restring:
        _restring_menu(g, d)
    else:
        _custom_menu(g, d)
    d.pobj.asking = _step.main


def _finish(d: descriptor_data) -> None:
    """The order's player is done with the menu"""
    d.pobj.asking = _step.none
    d.connected = CON_PLAYING


def _answer_text(g: GameWorld, d: descriptor_data, t: _order_text, line: str) -> None:
    if not line:
        write_to_output(g, d, "@wNothing entered. Keeping what was previously entered.@n\r\n")
        if d.pobj.what == _kind.restring and t.asked != _step.name_:  # quirk: the custom menu
            _custom_menu(g, d)
        else:
            _main_menu(g, d)
        d.pobj.asking = _step.main
        return
    if t.no_colour and "@" in line:
        write_to_output(g, d, "@RNO COLORCODE IN THE KEYWORD NAME.@n")
        write_to_output(g, d, "@wEnter: @n\n")
        return
    if len(line) > t.limit:
        write_to_output(g, d, t.too_long)
        write_to_output(g, d, "@wEnter: @n\n")
        return
    setattr(d.pobj, t.text, line)
    _main_menu(g, d)


def _answer_number(g: GameWorld, d: descriptor_data, choice: str, line: str, most: int, refused: int) -> None:
    """A number to choose from 1 to most, or the error and the choice again; none for an empty line"""
    if not line:
        write_to_output(g, d, "@wNothing entered. Returning to main menu.@n\r\n")
        _main_menu(g, d)
        return
    order = d.pobj
    value = parse_int(line)
    setattr(order, choice, value)
    if value < 1 or value > most:
        write_to_output(g, d, str_format("@wValue must be between 1 and {:d}.@n\r\n", most))
        write_to_output(g, d, "@wEnter: @n\n")
        setattr(order, choice, refused)
        return
    if choice == "type" and order.type == 16:
        order.weapon = 1
    _main_menu(g, d)


def _restring_main(g: GameWorld, d: descriptor_data, choice: str) -> None:
    order = d.pobj
    if choice == "1":
        write_to_output(g, d, str_format("@wCurrent Equipment's Keyword Name @D<@Y{}@D>@n\r\n", order.name))
        write_to_output(g, d, "@wEnter Name @D(@RDo not use colorcode!@D)@w:@n \n")
        order.asking = _step.name_
    elif choice == "2":
        write_to_output(g, d, str_format("@wCurrent Equipment's Short Desc @D<@Y{}@D>@n\r\n", order.short_desc))
        write_to_output(g, d, "@wEnter Short Desc@w:@n \n")
        order.asking = _step.short_desc
    elif choice == "3":
        write_to_output(g, d, str_format("@wCurrent Equipment's Long Desc @D<@Y{}@D>@n\r\n", order.long_desc))
        write_to_output(g, d, "@wEnter Long Desc@w:@n \n")
        order.asking = _step.long_desc
    elif choice in ("Q", "q"):
        write_to_output(g, d, "Save current changes and be charged?\r\nYes or No\r\n")
        order.asking = _step.quit
    else:
        _restring_menu(g, d)


def _restring_quit(g: GameWorld, d: descriptor_data, line: str) -> None:
    order = d.pobj
    ch = nn(d.character)
    if str_eq_nocase(line, "yes") or str_eq_nocase(line, "y"):
        obj = obj_by_id(g, order.restrung_id)
        if obj is None:  # it went while being restrung
            write_to_output(g, d, "That item no longer exists. Canceling purchase at no cost.\r\n")
            _finish(d)
            return
        obj_set_name(obj, order.name)
        obj_set_short_description(obj, order.short_desc)
        obj_set_description(obj, order.long_desc)
        order.what = _kind.none
        char_set_gold(ch, char_get_gold(ch) - 5000)
        obj_extra_set(obj, extra_flag.restring, True)
        write_to_output(g, d, "Purchase complete.")
        send_to_imm(
            g,
            str_format(
                "Restring Eq: {} has bought: {}, which was {}.",
                char_get_name(ch),
                obj_get_short_description(obj),
                order.was,
            ),
        )
        _finish(d)
    elif str_eq_nocase(line, "no") or str_eq_nocase(line, "n"):
        write_to_output(g, d, "Canceling purchase at no cost.\r\n")
        send_to_imm(g, str_format("Restring Eq: {} has canceled their equipment restring.", char_get_name(ch)))
        _finish(d)
    else:
        write_to_output(g, d, "Save current changes and be charged?\r\nYes or No\r\n")


def _custom_main(g: GameWorld, d: descriptor_data, choice: str) -> None:
    order = d.pobj
    if choice == "1":
        write_to_output(g, d, "@wEnter Equipment's Keyword Name @D(@RDo not use colorcode!@D)@w.@n\r\n")
        write_to_output(g, d, "@wEnter: @n\n")
        order.asking = _step.name_
    elif choice == "2":
        write_to_output(
            g,
            d,
            "@wEnter Equipment's Short Description. This is the colored name you see in your inventory or when the eq is used.@n\r\n",
        )
        write_to_output(g, d, "@wEnter: @n\n")
        order.asking = _step.short_desc
    elif choice == "3":
        write_to_output(
            g,
            d,
            "@wEnter Equipment's Long Description. This is the colored name you see when it's seen in a room. @D(@RNo punctuation at the end!@D)@n\r\n",
        )
        write_to_output(g, d, "@wEnter: @n\n")
        order.asking = _step.long_desc
    elif choice == "4":
        write_to_output(g, d, "@wEnter number to select type of equipment you want it to be: @n\n")
        write_to_output(g, d, "@D[ @C--1@W) @cArmor Slot  @C--2@W) @cGi Slot     @C--3@W) @cWrist Slot   @D]@n\n")
        write_to_output(g, d, "@D[ @C--4@W) @cEar Slot    @C--5@W) @cFinger Slot @C--6@W) @cEye Slot     @D]@n\n")
        write_to_output(g, d, "@D[ @C--7@W) @cHands Slot  @C--8@W) @cFeet Slot   @C--9@W) @cBelt Slot    @D]@n\n")
        write_to_output(g, d, "@D[ @C-10@W) @cLegs Slot   @C-11@W) @cArms Slot   @C-12@W) @cHead Slot    @D]@n\n")
        write_to_output(g, d, "@D[ @C-13@W) @cNeck Slot   @C-14@W) @cBack Slot   @C-15@W) @cShoulder Slot@D]@n\n")
        write_to_output(g, d, "@D[ @C-16@W) @cWeapon@n\r\n")
        write_to_output(g, d, "@wEnter: @n\n")
        order.asking = _step.type
    elif choice == "5":
        if order.type != 16:
            write_to_output(g, d, "@wYou can only use this part of the menu if you select the weapon type.@n\r\n")
            return
        write_to_output(g, d, "@wEnter number to select type of weapon you want it to be: @n\n")
        write_to_output(g, d, "@D[ @C--1@W) @cSword       @C--2@W) @cDagger      @C--3@W) @cSpear        @D]@n\n")
        write_to_output(g, d, "@D[ @C--4@W) @cClub        @C--5@W) @cGun         @C--6@W) @cBrawling     @D]@n\n")
        write_to_output(g, d, "@wEnter: @n\n")
        order.asking = _step.weapon
    elif choice in ("q", "Q"):
        write_to_output(g, d, "@wPurchase this custom piece? (Y or N)@n\r\n")
        order.asking = _step.quit
    else:
        _custom_menu(g, d)


def _custom_quit(g: GameWorld, d: descriptor_data, line: str) -> None:
    order = d.pobj
    ch = nn(d.character)
    if str_eq_nocase(line, "n"):
        write_to_output(g, d, "Canceling purchase at no cost.\r\n")
        send_to_imm(g, str_format("Custom Eq: {} has canceled their custom eq construction.", char_get_name(ch)))
        _finish(d)
        return
    if not str_eq_nocase(line, "y"):  # quirk: anything else is ignored, and the question not asked again
        return

    write_to_output(g, d, "@wPurchase complete.@n\r\n")
    d.connected = CON_PLAYING
    obj = nn(read_object(g, _CUSTOM_ARMOR if order.weapon == 0 else _CUSTOM_WEAPON))
    obj_to_char(g, obj, ch)
    if order.weapon == 0 and order.type < len(_CUSTOM_WEAR) and (wear := _CUSTOM_WEAR[order.type]) is not None:
        obj_wear_set(obj, wear, True)
    obj_set_name(obj, order.name)
    obj_set_short_description(obj, order.short_desc)
    obj_set_description(obj, order.long_desc)
    if order.weapon != 0:
        obj_set_value(obj, VAL_WEAPON_DAMTYPE, _CUSTOM_DAMAGE[order.weapon] - TYPE_HIT)
        obj_set_level(obj, 20)
    obj_extra_set(obj, extra_flag.slot2, True)
    order.what = _kind.none
    order.asking = _step.none
    char_set_rp(ch, char_get_rp(ch) - 20)
    d.acct.rpp -= 20
    save_account(d)
    obj_set_size(obj, get_size(ch))
    obj_extra_set(obj, extra_flag.custom, True)
    send_to_imm(g, str_format("Custom Eq: {} has bought: {}.", char_get_name(ch), obj_get_short_description(obj)))
    customWrite(ch, obj)
    log_custom(g, d, obj)


def start_custom_order(g: GameWorld, d: descriptor_data) -> None:
    """Starts the custom equipment menu, on a generic armour vest"""
    d.connected = CON_POBJ
    d.pobj = pobj_order(what=_kind.custom, name="Generic Armor Vest", short_desc="@cGeneric @DArmor @WVest@n",
                        long_desc="@wA @cgeneric @Darmor @Wvest@w is lying here@n", type=1)  # fmt: skip
    _main_menu(g, d)


def start_restring(g: GameWorld, d: descriptor_data, obj: obj_data) -> None:
    """Starts the restring menu for obj"""
    d.connected = CON_POBJ
    d.pobj = pobj_order(what=_kind.restring, name=obj_get_name(obj), short_desc=obj_get_short_description(obj),
                        long_desc=obj_get_description(obj), was=obj_get_short_description(obj), type=1,
                        restrung_id=obj_get_id(obj))  # fmt: skip
    _main_menu(g, d)


def pobj_edit_parse(g: GameWorld, d: descriptor_data, line: str) -> None:
    """nanny()'s handler for CON_POBJ"""
    order = d.pobj
    restring = order.what == _kind.restring
    if not restring and order.what != _kind.custom:
        return
    t = next((t for t in _TEXTS if t.asked == order.asking), None)
    if t is not None:
        _answer_text(g, d, t, line)
        return
    if order.asking == _step.main:
        main: Callable[[GameWorld, descriptor_data, str], None] = _restring_main if restring else _custom_main
        main(g, d, line[0] if line else "\0")
    elif order.asking == _step.type:
        if not restring:
            _answer_number(g, d, "type", line, 16, 1)
    elif order.asking == _step.weapon:
        if not restring:
            _answer_number(g, d, "weapon", line, 6, 0)
    elif order.asking == _step.quit:
        if not line:
            write_to_output(
                g,
                d,
                "Save current changes and be charged?\r\nYes or No\r\n"
                if restring
                else "@wPurchase this custom piece? (Y or N)@n\r\n",
            )
        elif restring:
            _restring_quit(g, d, line)
        else:
            _custom_quit(g, d, line)
    elif restring:  # whoops
        _main_menu(g, d)
