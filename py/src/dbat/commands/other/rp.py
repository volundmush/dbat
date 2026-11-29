"""Role-play points, immortal action logs, hints and poses, as libs/dbat/src/commands/other/rp.cpp (split from
act.other.c): log_imm_action and log_custom, rpp (the rewards menu), commune, pose, the hints, and think.

Custom equipment and restringing start the custom object editor, which raises until the OLC menus are ported (P6)."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass

from dbat.commands.command import ported
from dbat.commands.misc.rpp import disp_rpp_store, handle_rpp_store, rpp_feature
from dbat.consts import (
    BONUS_CLUMSY,
    BONUS_DULL,
    BONUS_FOOLISH,
    BONUS_FRAIL,
    BONUS_GMEMORY,
    BONUS_SLOW,
    BONUS_WIMP,
    CUSTOM_FILE,
    PULSE_2SEC,
    REQUEST_FILE,
    SKILL_COMMUNE,
    SKILL_POSE,
    SKILL_TELEPATHY,
    act_to,
    aff_flag,
    extra_flag,
)
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_aff_abils_cha,
    char_get_aff_abils_con,
    char_get_aff_abils_dex,
    char_get_aff_abils_intel,
    char_get_aff_abils_str,
    char_get_aff_abils_wis,
    char_get_bank_gold,
    char_get_bonuses,
    char_get_desc,
    char_get_exp,
    char_get_fighting,
    char_get_inventory,
    char_get_mindlink,
    char_get_practice_points,
    char_get_real_abils_cha,
    char_get_real_abils_con,
    char_get_real_abils_dex,
    char_get_real_abils_intel,
    char_get_real_abils_str,
    char_get_real_abils_wis,
    char_get_rp,
    char_get_skill_slots,
    char_set_alignment,
    char_set_aura,
    char_set_bank_gold,
    char_set_exp,
    char_set_practice_points,
    char_set_real_abils_cha,
    char_set_real_abils_con,
    char_set_real_abils_dex,
    char_set_real_abils_intel,
    char_set_real_abils_str,
    char_set_real_abils_wis,
    char_set_rp,
    char_set_skill_slots,
    char_set_wait,
    obj_get_short_description,
)
from dbat.entities.character_utils import (
    assign_affect,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_user,
    char_in_arena,
    char_is_android,
    char_is_arlian,
    char_is_namek,
    char_is_npc,
    decCurKI,
    decCurST,
    getCurKI,
    getCurST,
    getMaxLF,
    getMaxST,
    improve_skill,
    incCurLF,
    is_affected,
    is_soft_cap,
    know_skill,
    reveal_hiding,
    send_to_char,
    send_to_imm,
)
from dbat.entities.game_world import game_now
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import read_object
from dbat.entities.relocate import obj_to_char
from dbat.io.paths import file_size
from dbat.io.writer import append_file
from dbat.net.accounts import save_account
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, descriptor_data, obj_data, obj_vnum
from dbat.systems.class_ import level_exp
from dbat.systems.races import bring_to_cap
from dbat.systems.search import get_obj_in_list_vis, search_target
from dbat.util.args import skip_spaces, take_word
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import asctime_text, parse_int, str_eq_nocase
lazy from dbat.olc.obj_edit import start_custom_order, start_restring

__all__ = ["do_commune", "do_pose", "do_rpp", "do_think", "hint_system", "log_custom", "log_imm_action"]


def log_imm_action(g: GameWorld, text: str) -> None:
    """An immortal's deed, written to the request file (unless it has grown too big)."""
    try:
        size = file_size(REQUEST_FILE)
    except OSError as e:
        print(f"SYSERR: Can't stat() file: {e.strerror}", file=sys.stderr)
        return
    if size >= g.config_info.operation.max_filesize * 4:
        return
    if not append_file(REQUEST_FILE, str_format("{:<15.15} :: {}\n", asctime_text(game_now(g))[4:], text)):
        print("SYSERR: log_imm_action", file=sys.stderr)


def log_custom(g: GameWorld, d: descriptor_data, obj: obj_data) -> None:
    """A custom piece of equipment bought, written to the custom file (unless it has grown too big)."""
    try:
        size = file_size(CUSTOM_FILE)
    except OSError as e:
        print(f"SYSERR: Can't stat() file: {e.strerror}", file=sys.stderr)
        return
    if size >= g.config_info.operation.max_filesize * 4:
        return
    assert d.character is not None
    if not append_file(CUSTOM_FILE, str_format("@D[@cUser@W: @R{:<20} @cName@W: @C{:<20} @cCustom@W: @Y{}@D]\n",
                                               char_get_user(d.character), char_get_name(d.character),
                                               obj_get_short_description(obj))):  # fmt: skip
        print("SYSERR: log_custom", file=sys.stderr)


_SHORT_OF_RPP = "You do not have enough RPP for that selection.\r\n"
# quirk: the stat and aura choices say this too
_NOT_ACCEPTABLE = "That is not an acceptable option for changing alignment.\r\n"


def _short_of(g: GameWorld, ch: char_data, pay: int, why: str = _SHORT_OF_RPP) -> bool:
    """Sends why and returns True when ch can't pay."""
    if char_get_rp(ch) >= pay:
        return False
    send_to_char(g, ch, "{}", why)
    return True


def _pay_rpp(g: GameWorld, ch: char_data, pay: int) -> None:
    char_set_rp(ch, char_get_rp(ch) - pay)
    d = char_get_desc(ch)
    assert d is not None
    d.acct.rpp = char_get_rp(ch)
    save_account(d)
    save_char(g, ch)
    send_to_char(g, ch, "@R{:d}@W RPP paid for your selection. Enjoy!@n\r\n", pay)
    send_to_imm(g, str_format("RPP Purchase: {} {:d}", char_get_name(ch), pay))


def _experience_price(ch: char_data) -> int:
    return max(1, 1 + cdiv(char_get_level(ch), 40))


def _show_rewards(g: GameWorld, ch: char_data) -> None:
    send_to_char(g, ch, "@C                             Rewards Menu\n")
    send_to_char(g, ch, "@b  ------------------------------------------------------------------\n")
    send_to_char(
        g, ch, "  @C1@D)@R Disabled            @D[@G -- RPP @D]  @C2@D)@R Disabled              @D[@G -- RPP @D]@n\n"
    )
    send_to_char(
        g, ch, "  @C3@D)@c Custom Equipment    @D[@G 20 RPP @D]  @C4@D)@c Alignment Change      @D[@G 20 RPP @D]\n"
    )
    send_to_char(
        g, ch, "  @C5@D)@c 7,500 zenni         @D[@G  1 RPP @D]  @C6@D)@c +2 To A Stat          @D[@G  2 RPP @D]\n"
    )
    send_to_char(
        g, ch, "  @C7@D)@c +750 PS             @D[@G  4 RPP @D]  @C8@D)@R Disabled               @D[@G -- RPP @D]\n"
    )
    send_to_char(
        g,
        ch,
        "  @C9@D)@c 50{} TNL Exp         @D[@G{:>3d} RPP @D] @C10@D)@c Aura Change           @D[@G  2 RPP @D]\n",
        "%",
        _experience_price(ch),
    )
    send_to_char(
        g, ch, " @C11@D)@c Reach Softcap       @D[@G  5 RPP @D] @C12@D)@c RPP Store             @D[@G ?? RPP @D]\n"
    )
    send_to_char(
        g, ch, " @C13@D)@c Extra Feature       @D[@G  1 RPP @D] @C14@D)@c Restring Equipment    @D[@G  1 RPP @D]\n"
    )
    send_to_char(
        g, ch, " @C15@D)@c Extra Skillslot     @D[@G  3 RPP @D] @C16@D)@R Disabled              @D[@G -- RPP @D]@n\n"
    )
    send_to_char(g, ch, "@b  ------------------------------------------------------------------@n\n")
    send_to_char(g, ch, "@D                           [@YYour RPP@D:@G {:>3d}@D]@n\n", char_get_rp(ch))
    send_to_char(g, ch, "\nSyntax: rpp (num)\n")


# A reward does what it can and returns what it costs: 0 when it charged nothing.
type _reward = Callable[[GameWorld, char_data, str], int]


def _disabled(g: GameWorld, ch: char_data, arg: str) -> int:
    return 0


def _house_capsule(g: GameWorld, ch: char_data, arg: str) -> int:
    """quirk: the menu calls this one disabled"""
    if _short_of(g, ch, 6500, "Nice try but you don't have enough RPP for that.\r\n"):
        return 0
    send_to_char(g, ch, "You now have an Excel House Capsule!\r\n")
    obj_to_char(g, read_object(g, obj_vnum(6)), ch)
    return 6500


def _custom_equipment(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 20, "You need at least 20 RPP to initiate a custom equipment build.\r\n"):
        return 0
    start_custom_order(g, nn(char_get_desc(ch)))
    return 0


@dataclass(frozen=True, slots=True)
class _alignment_choice:
    word: str
    says: str
    value: int


_ALIGNMENTS = (
    _alignment_choice("evil", "Evil", -750),
    _alignment_choice("sorta-evil", "Sorta Evil", -50),
    _alignment_choice("neutral", "Neutral", 0),
    _alignment_choice("sorta-good", "Sorta Good", 51),
    _alignment_choice("good", "Good", 300),
)


def _alignment(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 20):
        return 0
    if not arg:
        send_to_char(
            g, ch, "What do you want to change your alignment to? (evil, sorta-evil, neutral, sorta-good, good)"
        )
        return 0
    it = next((a for a in _ALIGNMENTS if str_eq_nocase(arg, a.word)), None)
    if it is None:
        send_to_char(g, ch, "{}", _NOT_ACCEPTABLE)
        return 0
    send_to_char(g, ch, "You change your alignment to {}.\r\n", it.says)
    char_set_alignment(ch, it.value)
    return 20


def _zenni(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 1):
        return 0
    char_set_bank_gold(ch, char_get_bank_gold(ch) + 7500)
    send_to_char(g, ch, "Your bank zenni has been increased by 7,500\r\n")
    return 1


@dataclass(frozen=True, slots=True)
class _raised_stat:
    word: str
    name: str
    negative: int  # the trait that caps it at 70
    real: Callable[[char_data], int]
    set_real: Callable[[char_data, int], None]
    current: Callable[[char_data], int]


_RAISED_STATS = (
    _raised_stat(
        "str", "strength", BONUS_WIMP, char_get_real_abils_str, char_set_real_abils_str, char_get_aff_abils_str
    ),
    _raised_stat(
        "con", "constitution", BONUS_FRAIL, char_get_real_abils_con, char_set_real_abils_con, char_get_aff_abils_con
    ),
    _raised_stat(
        "int",
        "intelligence",
        BONUS_DULL,
        char_get_real_abils_intel,
        char_set_real_abils_intel,
        char_get_aff_abils_intel,
    ),
    _raised_stat(
        "wis", "wisdom", BONUS_FOOLISH, char_get_real_abils_wis, char_set_real_abils_wis, char_get_aff_abils_wis
    ),
    _raised_stat("spd", "speed", BONUS_SLOW, char_get_real_abils_cha, char_set_real_abils_cha, char_get_aff_abils_cha),
    _raised_stat(
        "agl", "speed", BONUS_CLUMSY, char_get_real_abils_dex, char_set_real_abils_dex, char_get_aff_abils_dex
    ),  # quirk: speed
)


def _raise_stat(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 2):
        return 0
    if not arg:
        send_to_char(g, ch, "What stat? (str, con, int, wis, spd, agl)")
        return 0
    it = next((s for s in _RAISED_STATS if str_eq_nocase(arg, s.word)), None)
    if it is None:
        send_to_char(g, ch, "{}", _NOT_ACCEPTABLE)
        return 0
    if char_get_bonuses(ch, it.negative) > 0 and it.real(ch) >= 70:
        send_to_char(g, ch, "You can't because that stat maxes at 70 due to a trait negative.\r\n")
        return 0
    if it.current(ch) >= 100:
        send_to_char(g, ch, "100 is the maximum for any stat.\r\n")
        return 0
    send_to_char(g, ch, "You increase your {} by 2.\r\n", it.name)
    it.set_real(ch, it.real(ch) + 2)
    return 2


def _practice(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 4):
        return 0
    char_set_practice_points(g, ch, char_get_practice_points(g, ch) + 750)
    send_to_char(g, ch, "Your practices have been increased by 750\r\n")
    return 4


def _experience(g: GameWorld, ch: char_data, arg: str) -> int:
    pay = _experience_price(ch)
    if _short_of(g, ch, pay):
        return 0
    if char_get_level(ch) >= 100:
        send_to_char(g, ch, "You can not buy experience anymore at your level. I think you know why.\r\n")
        return 0
    if level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) < 0:
        send_to_char(g, ch, "You can not buy experience anymore UNTIL you level.\r\n")
        return 0
    char_set_exp(ch, int(char_get_exp(ch) + (level_exp(ch, char_get_level(ch) + 1) * 0.52)))
    send_to_char(g, ch, "You gained 50{} of the entire experience needed for your next level.\r\n", "%")
    return pay


# An aura's number is its place here.
_AURAS = ("white", "blue", "red", "green", "pink", "purple", "yellow", "black", "orange")


def _aura(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 2):
        return 0
    if not arg:
        send_to_char(g, ch, "Change your aura to what? (white, blue, red, green, pink, purple, yellow, black, orange)")
        return 0
    it = next((i for i, name in enumerate(_AURAS) if str_eq_nocase(arg, name)), None)
    if it is None:
        send_to_char(g, ch, "{}", _NOT_ACCEPTABLE)
        return 0
    char_set_aura(ch, it)
    send_to_char(g, ch, "You change your aura to {}.\r\n", _AURAS[it])
    return 2


def _softcap(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 5):
        return 0
    if char_get_level(ch) >= 100:
        send_to_char(g, ch, "You can't use this at level 100.\r\n")
        return 0
    if char_is_arlian(ch):
        send_to_char(g, ch, "This is not available to bugs.\r\n")
        return 0
    if is_soft_cap(ch, 0, 1.0) and is_soft_cap(ch, 1, 1.0) and is_soft_cap(ch, 2, 1.0):
        send_to_char(g, ch, "You are already above your softcap for this level.\r\n")
        return 0
    bring_to_cap(ch)
    return 5


def _store(g: GameWorld, ch: char_data, arg: str) -> int:
    if not arg:
        disp_rpp_store(g, ch)
        return 0
    choice = parse_int(arg)
    if choice <= 0:
        send_to_char(g, ch, "That is not a choice in the RPP store!\r\n")
        return 0
    handle_rpp_store(g, ch, choice)
    return 0


def _feature(g: GameWorld, ch: char_data, arg: str) -> int:
    rpp_feature(g, ch, arg)
    return 0


def _restring(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 1, "You need at least 1 RPP to initiate an equipment restring.\r\n"):
        return 0
    obj = get_obj_in_list_vis(g, ch, search_target(arg), char_get_inventory(ch))
    if obj is None:
        send_to_char(g, ch, "You don't have a that equipment to restring in your inventory.\r\n")
        send_to_char(g, ch, "Syntax: rpp 14 (obj name)\r\n")
        return 0
    if obj_extra_flagged(obj, extra_flag.custom):
        send_to_char(g, ch, "You can not restring a custom piece. Why? Cause I say so. :P\r\n")
        return 0
    start_restring(g, nn(char_get_desc(ch)), obj)
    return 0


def _skillslot(g: GameWorld, ch: char_data, arg: str) -> int:
    if _short_of(g, ch, 3, "You do not have enough RPP in your bank for that selection.\r\n"):
        return 0
    if char_get_skill_slots(ch) >= (65 if char_get_bonuses(ch, BONUS_GMEMORY) else 60):
        send_to_char(g, ch, "You are already at your skillslot cap.\r\n")
        return 0
    char_set_skill_slots(ch, char_get_skill_slots(ch) + 1)
    return 3


# By menu number, from 1.
_REWARDS: tuple[_reward, ...] = (
    _house_capsule,
    _disabled,  # custom skills
    _custom_equipment,
    _alignment,
    _zenni,
    _raise_stat,
    _practice,
    _disabled,  # revival
    _experience,
    _aura,
    _softcap,
    _store,
    _feature,
    _restring,
    _skillslot,
)


@ported("do_rpp")
def do_rpp(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Let's Reward Those Roleplayers! - Iovan"""
    arg, rest = take_word(argument)
    arg2 = skip_spaces(rest)

    if char_is_npc(ch):
        return

    if not arg:
        _show_rewards(g, ch)
        return

    selection = parse_int(arg)
    if selection <= 0 or selection > len(_REWARDS):
        send_to_char(
            g, ch, "You must choose a number from the menu. Enter the command again with no arguments for the menu.\r\n"
        )
        return
    pay = _REWARDS[selection - 1](g, ch, arg2)
    if pay > 0:
        _pay_rpp(g, ch, pay)


@ported("do_commune")
def do_commune(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch) or not know_skill(g, ch, SKILL_COMMUNE):
        return
    if getCurST(g, ch) >= getMaxST(g, ch):
        send_to_char(g, ch, "Your stamina is already at full.\r\n")
        return
    prob, perc = char_get_skill(ch, SKILL_COMMUNE), axion_dice(g, 0)
    cost = int(getMaxST(g, ch) * 0.05)
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to commune with the Eldritch Star.\r\n")
        return
    decCurKI(g, ch, cost, 0)
    if prob < perc:
        reveal_hiding(g, ch, 0)
        act(
            g,
            "@cYou close your eyes and try to commune with the Eldritch Star. You are unable to concentrate though.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@W$n closes $s eyes for a moment. Then $e reopens them and frowns.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        decCurST(g, ch, cost, 0)  # quirk: it takes stamina, while saying it replenishes it
        reveal_hiding(g, ch, 0)
        act(
            g,
            "@cYou close your eyes and commune with the Eldritch Star spiritually. You feel your stamina replenish some.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@W$n closes $s eyes for a moment. Then $e reopens them and smiles.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    char_set_wait(ch, PULSE_2SEC)


# The poses struck, as the user and the room see them
_POSES = (
    (
        "@WYou turn around with your back to everyone. You bend forward dramatically and put your head between your legs!@n",
        "@C$n@W turns around with $s back to you. $e bends forward dramatically and puts $s head between $s legs. Strange...@n",
    ),
    (
        "@WYou turn to the side while flexing your muscles and extend your arms up at an angle dramatically!@n",
        "@C$n@W turns to the side while flexing $s muscles and extending $s arms up at an angle dramatically!@n",
    ),
    (
        "@WYou extend one leg outward while you bend forward, balancing on a single leg!@n",
        "@C$n@W extends one leg outward while $e bends forward, balancing on a single leg!@n",
    ),
    (
        "@WYou drop down to one knee while angling your arms up to either side and slanting your hands down like wings!@n",
        "@C$n@W drops down to one knee while angling $s arms up to either side and slanting $s hands down like wings!@n",
    ),
)


@ported("do_pose")
def do_pose(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not know_skill(g, ch, SKILL_POSE):
        return
    refusal = ""
    if getCurST(g, ch) < cdiv(getMaxST(g, ch), 40):
        refusal = "You do not have enough stamina to pull off such an exciting pose!\r\n"
    elif is_affected(ch, aff_flag.special_pose):
        refusal = "You are already feeling good and confident from a previous pose.\r\n"
    elif char_get_fighting(g, ch):
        refusal = "You are too busy to pose right now!\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    prob, perc = char_get_skill(ch, SKILL_POSE), rand_number(g, 1, 70)
    if char_get_real_abils_str(ch) + 8 > 70 and char_get_bonuses(ch, BONUS_WIMP) > 0:
        refusal = "You can't handle having your strength increased beyond 70.\r\n"
    elif char_get_real_abils_dex(ch) + 8 > 70 and char_get_bonuses(ch, BONUS_CLUMSY) > 0:
        refusal = "You can't handle having your agility increased beyond 70.\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return

    reveal_hiding(g, ch, 0)
    if prob < perc:
        act(
            g,
            "@WYou attempt to strike an awe inspiring pose, but end up falling on your face!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@C$n@W attempts to strike an awe inspiring pose, but ends up falling on $s face!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
    else:
        to_char, to_room = _POSES[rand_number(g, 1, 4) - 1]
        act(g, to_char, True, ch, None, None, act_target(act_to.actor))
        act(g, to_room, True, ch, None, None, act_target(act_to.room))
        send_to_char(g, ch, "@WYou feel your confidence increase! @G+8 Str @Wand@G +8 Agl!@n\r\n")
        assign_affect(g, ch, aff_flag.special_pose, SKILL_POSE, -1, 8, 0, 0, 8, 0, 0)
        save_char(g, ch)
        before = getMaxLF(g, ch)
        incCurLF(g, ch, getMaxLF(g, ch) - before, True)  # quirk: always nothing, measured after as well as before
    decCurST(g, ch, cdiv(getMaxST(g, ch), 40), 0)
    improve_skill(g, ch, SKILL_POSE, 0)


_HINTS = (
    "Remember to save often.",
    "Remember to eat or drink if you want to stay alive.",
    "It is a good idea to save up PS for learning skills instead of just practicing them.",
    "A good way to save up money is with the bank.",
    "If you want to stay alive in this rough world you will need to be mindful of your surroundings.",
    "Knowing when to rest and recover can be the difference between life and death.",
    "Not every battle can be won. Great warriors know how to pick their fights.",
    "It is a good idea to experiment with skills fully before deciding their worth.",
    "Having a well balanced repertoire of skills can help you out of any situation.",
    "You can become hidden from your enemies on who and ooc with the whohide command.",
    "You can value an item at a shopkeeper with the value command.",
    "There are ways to earn money through jobs, try looking for a job. Bum.",
    "You never know what may be hidden nearby. You should always check out anything you can.",
    "You should check for a help file on any subject you can, you never know how the info may 'help' you.",
    "Until you are capable of taking care of yourself for long periods of time you should stick near your sensei.",
    "You shouldn't travel to other planets until you have a stable supply of money.",
    "There is a vast galaxy out there that you may not be able to reach by public ship.",
    "Score is used to view the various statistics about your character.",
    "Status is used to view what is influencing your character and its characteristics.",
    "You will need a scouter in order to use the Scouter Network (SNET).",
    "The DBAT forum is a great resource for finding out information and for conversing\r\nwith fellow players. http://advent-truth.com/forum",
    "Found a bug or have a suggestion? Log into our forums and post in the relevant section.",
)


def hint_system(g: GameWorld, ch: char_data, num: int) -> None:
    """Hint num, or (for 0) one at random"""
    if num == 0:
        num = rand_number(g, 0, 21)
    if num == 1 and (char_is_android(ch) or char_is_namek(ch)):  # who never eat or drink
        num = 0
    send_to_char(g, ch, "@D[@GHint@D] @G{}@n\r\n", _HINTS[num])
    send_to_char(g, ch, "@D(@gYou can turn off hints with the command 'hints'@D)@n\r\n")


@ported("do_think")
def do_think(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    argument = skip_spaces(argument)

    if char_is_npc(ch):
        return
    refusal = ""
    if char_in_arena(g, ch):
        refusal = "Lol, no.\r\n"
    elif char_get_skill(ch, SKILL_TELEPATHY):
        refusal = "You can just use telepathy.\r\n"
    elif char_get_mindlink(g, ch) is None:
        refusal = "No one has linked with your mind.\r\n"
    elif not argument:
        refusal = "Syntax: think (message)\r\n"
    if refusal:
        send_to_char(g, ch, refusal)
        return
    tch = char_get_mindlink(g, ch)
    assert tch is not None
    send_to_char(g, ch, "@c{}@w reads your thoughts, '@C{}@w'@n\r\n", char_get_name(tch), argument)
    send_to_char(g, tch, "@c{}@w thinks, '@C{}@w'@n\r\n", char_get_name(ch), argument)
    send_to_imm(
        g,
        str_format(
            "@GTELEPATHY: @C{}@G telepaths @c{}, @W'@w{}@W'@n",
            char_get_name(ch) if char_get_admlevel(ch) > 0 else char_get_user(ch),
            char_get_name(tch) if char_get_admlevel(tch) > 0 else char_get_user(tch),
            argument,
        ),
    )
