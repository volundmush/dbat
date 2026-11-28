"""Role-play, as libs/dbat/src/commands/informative/rp.cpp (split from act.informative.c): intros, RP exchange and
display, mimic, kyodaika, nickname, showoff, posting notes, and the card games.

Where the C++ capitalises a word in place (CAP), the word is replaced by its capitalised self here, so that later uses
see it so too."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.cmdargs import Rejected, find_carried, find_in_room, find_inside, find_player, reject
from dbat.commands.command import ported
from dbat.consts import (
    ADMLVL_IMPL,
    CON_PLAYING,
    INTRO_FILE,
    ITEM_BOARD,
    ITEM_NOTE,
    LOG_NRM,
    NUM_RACES,
    POS_SITTING,
    SECT_CITY,
    SECT_INSIDE,
    SHOW_OBJ_ACTION,
    SKILL_MIMIC,
    act_to,
    aff_flag,
    extra_flag,
    find_flag,
    pc_race_types,
    room_flag,
)
from dbat.db.fileop import player_path
from dbat.db.players.accounts import readUserIndex
from dbat.db.players.pfile import save_char
from dbat.entities.accessors import (
    char_get_desc,
    char_get_in_room,
    char_get_invis_level,
    char_get_mimic,
    char_get_position,
    char_get_rp,
    char_get_sex,
    char_get_sits,
    char_get_trp,
    char_set_mimic,
    char_set_rdisplay,
    char_set_rp,
    char_set_trp,
    obj_get_action_description,
    obj_get_in_room,
    obj_get_name,
    obj_get_short_description,
    obj_get_type_flag,
    obj_set_action_description,
    obj_set_name,
    obj_set_posttype,
    obj_set_short_description,
)
from dbat.entities.character_utils import (
    assign_affect,
    char_get_name,
    char_get_skill,
    char_is_namek,
    char_is_npc,
    decCurKI,
    getCurKI,
    getMaxKI,
    is_affected,
    juggleRaceName,
    remove_affect,
    send_to_char,
)
from dbat.entities.extract import extract_obj
from dbat.entities.iterate import char_inventory, each_desc, each_obj, obj_contents, room_contents
from dbat.entities.object_utils import obj_extra_flagged
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import (
    obj_from_char,
    obj_from_obj,
    obj_from_room,
    obj_get_posted_to,
    obj_set_posted_to,
    obj_to_char,
    obj_to_obj,
    obj_to_room,
)
from dbat.entities.room_utils import room_flagged, room_sect
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.net.accounts import reward_offline_user, save_account
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_room
from dbat.structs import GameWorld, char_data, obj_data
from dbat.systems.races import race_can_be_mimiced, race_name, race_valid_sex
from dbat.systems.search import search_target
from dbat.util.args import skip_spaces, take_arg
from dbat.util.cint import cdiv, nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import AN, CAP, parse_int, str_eq_nocase, until_nul
from dbat.vnum import obj_vnum, opt_ge, opt_gt, opt_le, opt_lt, raw_or_none, room_vnum

__all__ = [
    "do_draw",
    "do_hand",
    "do_intro",
    "do_kyodaika",
    "do_mimic",
    "do_nickname",
    "do_play",
    "do_post",
    "do_rdisplay",
    "do_rptrans",
    "do_showoff",
    "do_shuffle",
    "do_table",
    "introCreate",
    "readIntro",
]


@ported("do_mimic")
def do_mimic(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    arg, _ = take_arg(argument)

    if not char_get_skill(ch, SKILL_MIMIC):
        send_to_char(g, ch, "You do not know how to mimic the appearance of other races.\r\n")
        return

    def can_mimic(r: int) -> bool:
        return race_can_be_mimiced(r) and race_valid_sex(r, char_get_sex(ch))

    if not arg:
        send_to_char(g, ch, "@CMimic Menu\n@c--------------------@W\r\n")
        for r in range(NUM_RACES):
            if can_mimic(r):
                send_to_char(g, ch, "{}\n", race_name(r))
        send_to_char(g, ch, "Stop@n\r\n")
        if char_get_mimic(ch):
            send_to_char(g, ch, "You currently Mimic a {}", pc_race_types[char_get_mimic(ch)])
        return

    if str_eq_nocase(arg, "stop"):
        if not char_get_mimic(ch):
            send_to_char(g, ch, "You are not imitating another race.\r\n")
            return
        act(
            g,
            "@mYou concentrate for a moment and release the illusion that was mimicing another race.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@M$n@m concentrates for a moment and SUDDENLY $s appearance changes some what!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        char_set_mimic(ch, 0)
        # quirk: goes on, to be told that "stop" is no race

    race = next((r for r in range(NUM_RACES) if can_mimic(r) and str_eq_nocase(arg, race_name(r))), None)
    if race is None:
        send_to_char(
            g, ch, "That is not a race you can change into. Enter mimic without arugments for the mimic menu.\r\n"
        )
        return

    prob = char_get_skill(ch, SKILL_MIMIC)
    perc = axion_dice(g, 0)
    mult = float(cdiv(1, prob))  # quirk: whole numbers, so it's free unless the skill is 1
    cost = int(getMaxKI(g, ch) * mult)

    if race == char_get_mimic(ch):
        send_to_char(g, ch, "You are already mimicing that race. To stop enter 'mimic stop'\r\n")
        return
    if getCurKI(g, ch) < cost:
        send_to_char(g, ch, "You do not have enough ki to perform the technique.\r\n")
        return
    if prob < perc:
        decCurKI(g, ch, cost, 0)
        act(
            g,
            "@mYou concentrate and attempt to create an illusion to obscure your racial features. However you frown as you realize you have failed.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@M$n@m concentrates and the light around them seems to shift and blur. It stops a moment later and $e frowns.@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        return
    char_set_mimic(ch, race)
    decCurKI(g, ch, cost, 0)
    buf = str_format(
        "@M$n@m concentrates for a moment and $s features start to blur as light bends around $m. Now $e appears to be {} @M{}!@n",
        AN(juggleRaceName(ch, True)),
        juggleRaceName(ch, False),
    )
    send_to_char(
        g,
        ch,
        "@mYou concentrate for a moment and your features start to blur as you use your ki to bend the light around your body. You now appear to be {} {}.@n\r\n",
        AN(juggleRaceName(ch, True)),
        juggleRaceName(ch, False),
    )
    act(g, buf, True, ch, None, None, act_target(act_to.room))


@ported("do_kyodaika")
def do_kyodaika(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if not char_is_namek(ch):
        send_to_char(g, ch, "You are not a namek!\r\n")
        return

    if not is_affected(ch, aff_flag.kyodaika):
        act(
            g,
            "@GYou growl as your body grows to ten times its normal size!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.actor),
        )
        act(
            g,
            "@g$n@G growls as $s body grows to ten times its normal size!@n",
            True,
            ch,
            None,
            None,
            act_target(act_to.room),
        )
        send_to_char(g, ch, "@cStrength@D: @C+5\r\n@cSpeed@D: @c-2@n\r\n")
        assign_affect(g, ch, aff_flag.kyodaika, 0, -1, 5, 0, 0, 0, 0, -2)
    else:
        act(g, "@GYou growl as your body shrinks to its normal size!@n", True, ch, None, None, act_target(act_to.actor))
        act(g, "@g$n@G growls as $s body shrinks to its normal size!@n", True, ch, None, None, act_target(act_to.room))
        send_to_char(g, ch, "@cStrength@D: @C-5\r\n@cSpeed@D: @c+2@n\r\n")
        remove_affect(g, ch, aff_flag.kyodaika)
    save_char(g, ch)


@ported("do_table")
def do_table(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: table (red | blue | green | yellow) (card name)")
        return
    table = find_in_room(g, ch, search_target(arg), "You don't see that table here.\r\n")
    if reject(table, g, ch):
        return
    card = find_inside(g, ch, search_target(arg2), table, "That card doesn't seem to be on that table.\r\n")
    if reject(card, g, ch):
        return

    buf = str_format("$n looks at {} on {}.\r\n", obj_get_short_description(card), obj_get_short_description(table))
    act(g, buf, True, ch, None, None, act_target(act_to.room))
    send_to_char(g, ch, "{}", obj_get_action_description(card))


def _at_duel_table(g: GameWorld, ch: char_data) -> bool:
    """Whether ch sits at one of the official duel tables."""
    sits = char_get_sits(g, ch)
    if sits is None:
        send_to_char(g, ch, "You are not sitting at a duel table.\r\n")
        return False
    if opt_lt(obj_get_vnum(g, sits), obj_vnum(604)) or opt_gt(obj_get_vnum(g, sits), obj_vnum(607)):
        send_to_char(g, ch, "You need to be sitting at an official table to play.\r\n")
        return False
    return True


def _card_case(g: GameWorld, ch: char_data) -> obj_data | Rejected:
    return find_carried(g, ch, search_target("case"), "You don't have a case.\r\n")


def _is_card(obj: obj_data) -> bool:
    return obj_extra_flagged(obj, extra_flag.anti_hierophant)


@ported("do_draw")
def do_draw(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not _at_duel_table(g, ch):
        return
    box = _card_case(g, ch)
    if reject(box, g, ch):
        return

    card = next(iter(obj_contents(g, box)), None)
    if card is None:
        send_to_char(g, ch, "You don't have any cards in the case!\r\n")
        return
    obj_from_obj(g, card)
    obj_to_char(g, card, ch)
    act(g, "$n draws a card from $s $p.\r\n", True, ch, box, None, act_target(act_to.room))
    send_to_char(g, ch, "You draw a card.\r\n{}\r\n", obj_get_action_description(card))


@ported("do_shuffle")
def do_shuffle(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not _at_duel_table(g, ch):
        return
    box = _card_case(g, ch)
    if reject(box, g, ch):
        return

    count = sum(1 for o in obj_contents(g, box) if _is_card(o))
    if count <= 0:
        send_to_char(g, ch, "You don't have any cards in the case!\r\n")
        return
    total = count
    # quirk: everything in the case goes to room 48, but only the cards come back
    for obj in obj_contents(g, box):
        obj_from_obj(g, obj)
        obj_to_room(g, obj, room_vnum(48))
    # Back in the case: each card a quarter of the time, round and round, until only one is left, which goes last.
    while count > 0:
        for card in room_contents(g, room_vnum(48)):
            if not _is_card(card):
                continue
            if count > 1 and rand_number(g, 1, 4) != 3:
                continue
            if count < 1:
                continue
            count -= 1
            obj_from_room(g, card)
            obj_to_obj(g, card, box)
    send_to_char(g, ch, "You shuffle the cards carefully.\r\n")
    act(g, "$n shuffles their deck.", True, ch, None, None, act_target(act_to.room))
    send_to_room(g, char_get_in_room(ch), str_format("There were {:d} cards in the deck.\r\n", total))


@ported("do_hand")
def do_hand(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, _ = take_arg(argument)
    count = 0

    if str_eq_nocase("look", arg):
        send_to_char(g, ch, "@CYour hand contains:\r\n@D---------------------------@n\r\n")
        for card in char_inventory(g, ch):
            if _is_card(card):
                count += 1
                send_to_char(g, ch, "{}\r\n", obj_get_short_description(card))
        act(g, "$n looks at $s hand.", True, ch, None, None, act_target(act_to.room))
        if count == 0:
            send_to_char(g, ch, "No cards.")
            act(g, "There were no cards.", True, ch, None, None, act_target(act_to.room))
        elif count > 7:
            act(g, "You have more than seven cards in your hand.", True, ch, None, None, act_target(act_to.actor))
            act(g, "$n has more than seven cards in $s hand.", True, ch, None, None, act_target(act_to.room))
        else:
            act(
                g, str_format("There are {:d} cards in the hand.", count), True, ch, None, None, act_target(act_to.room)
            )
    elif str_eq_nocase("show", arg):
        send_to_char(g, ch, "You show off your hand to the room.\r\n")
        act(
            g, "@C$n's hand contains:\r\n@D---------------------------@n", True, ch, None, None, act_target(act_to.room)
        )
        for card in char_inventory(g, ch):
            if _is_card(card):
                count += 1
                act(g, "$p", True, ch, card, None, act_target(act_to.room))
        if count == 0:
            act(g, "No cards.", True, ch, None, None, act_target(act_to.room))
        if count > 7:
            act(g, "You have more than seven cards in your hand.", True, ch, None, None, act_target(act_to.actor))
            act(g, "$n has more than seven cards in $s hand.", True, ch, None, None, act_target(act_to.room))
    else:
        send_to_char(g, ch, "Syntax: hand (look | show)\r\n")


@ported("do_post")
def do_post(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg:
        send_to_char(g, ch, "Syntax: post (obj name)\n        post (obj name) (target obj name)\r\n")
        return
    obj = find_carried(g, ch, search_target(arg), "You don't seem to have that.\r\n")
    if reject(obj, g, ch):
        return
    if obj_get_type_flag(obj) != ITEM_NOTE:
        send_to_char(g, ch, "You can only post notepaper.\r\n")
        return
    if room_flagged(g, char_get_in_room(ch), room_flag.garden1) or room_flagged(
        g, char_get_in_room(ch), room_flag.garden2
    ):
        send_to_char(g, ch, "You can not post on things in a garden.\r\n")
        return

    if not arg2:
        if room_sect(g, char_get_in_room(ch)) != SECT_INSIDE and room_sect(g, char_get_in_room(ch)) != SECT_CITY:
            send_to_char(g, ch, "You are not near any general structure you can post it on.\r\n")
            return
        act(g, "@WYou post $p@W on a nearby structure.@n", True, ch, obj, None, act_target(act_to.actor))
        act(g, "@C$n@W posts $p@W on a nearby structure.@n", True, ch, obj, None, act_target(act_to.room))
        obj_from_char(g, obj)
        obj_to_room(g, obj, char_get_in_room(ch))
        obj_set_posttype(obj, 1)
        return
    obj2 = find_in_room(g, ch, search_target(arg2), "You can't seem to find the thing you want to post it on.\r\n")
    if reject(obj2, g, ch):
        return
    if obj_get_posted_to(g, obj2) is not None:
        send_to_char(g, ch, "It already has something posted on it. Get that first if you want to post.\r\n")
        return
    if obj_get_type_flag(obj2) == ITEM_BOARD:
        send_to_char(g, ch, "Boards come with their own means of posting messages.\r\n")
        return
    buf = str_format("@C$n@W posts {}@W on {}@W.@n", obj_get_short_description(obj), obj_get_short_description(obj2))
    send_to_char(
        g, ch, "@WYou post {}@W on {}@W.@n\r\n", obj_get_short_description(obj), obj_get_short_description(obj2)
    )
    act(g, buf, True, ch, None, None, act_target(act_to.room))
    obj_from_char(g, obj)
    obj_to_room(g, obj, char_get_in_room(ch))
    obj_set_posttype(obj, 2)
    obj_set_posted_to(obj, obj2)
    obj_set_posted_to(obj2, obj)


@ported("do_play")
def do_play(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    sits = char_get_sits(g, ch)
    if (
        char_get_position(ch) != POS_SITTING
        or sits is None
        or opt_lt(obj_get_vnum(g, sits), obj_vnum(604))
        or opt_gt(obj_get_vnum(g, sits), obj_vnum(607))
    ):
        send_to_char(g, ch, "You need to be sitting at an official table to play.\r\n")
        return

    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Syntax: play (card name)")
        return
    card = find_carried(g, ch, search_target(arg), "You don't have that card to play.\r\n")
    if reject(card, g, ch):
        return

    # the seat's own table, 4 vnums below it: the last one in the room
    table_vnum = obj_vnum(raw_or_none(obj_get_vnum(g, sits)) - 4)
    table: obj_data | None = None
    for obj in room_contents(g, char_get_in_room(ch)):
        if obj_get_vnum(g, obj) == table_vnum:
            table = obj
    if table is None:
        send_to_char(g, ch, "Your table is missing. Inform an immortal of this problem.\r\n")
        return

    act(g, "You play $p on your table.", True, ch, card, None, act_target(act_to.actor))
    act(g, "$n plays $p on $s table.", True, ch, card, None, act_target(act_to.room))
    obj_from_char(g, card)
    obj_to_obj(g, card, table)


def _nickname_ship(g: GameWorld, ch: char_data, nick: str) -> None:
    ship = next(
        (
            o
            for o in room_contents(g, char_get_in_room(ch))
            if opt_ge(obj_get_vnum(g, o), obj_vnum(45000)) and opt_le(obj_get_vnum(g, o), obj_vnum(45999))
        ),
        None,
    )
    if ship is None:
        send_to_char(g, ch, "There's no ship here to nickname.\r\n")
        return
    if "@" in nick:
        send_to_char(g, ch, "You can't nickname a ship and use color codes. Sorry.\r\n")
        return
    obj_set_action_description(ship, CAP(nick))
    # its interior, 1000 vnums on: gone, and the ship put back to show its new name
    interior = obj_vnum(raw_or_none(obj_get_vnum(g, ship)) + 1000)  # quirk: 999 for a ship with no prototype
    for k in each_obj(g):
        if obj_get_vnum(g, k) != interior:
            continue
        extract_obj(g, k)
        was_in = obj_get_in_room(ship)
        obj_from_room(g, ship)
        obj_to_room(g, ship, was_in)


@ported("do_nickname")
def do_nickname(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Nickname an object"""
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: nickname (object) (nickname)\n")
        send_to_char(g, ch, "Syntax: nickname ship (nickname)\n")
        return
    ship = str_eq_nocase(arg, "ship")
    item: obj_data | Rejected = Rejected("")
    if not ship:
        item = find_carried(g, ch, search_target(arg), "You don't have that item to nickname.\r\n")
        if reject(item, g, ch):
            return
    if len(arg2) > 20:
        send_to_char(g, ch, "You can't nickname items with any name longer than 20 characters.\r\n")
        return
    if ship:
        _nickname_ship(g, ch, arg2)
        return

    assert not isinstance(item, Rejected)
    obj = item
    if "nicknamed" in obj_get_short_description(obj):
        send_to_char(g, ch, "{}@w has already been nicknamed.@n\r\n", obj_get_short_description(obj))
        return
    if "corpse" in obj_get_name(obj):
        send_to_char(g, ch, "{}@w is a corpse!@n\r\n", obj_get_short_description(obj))
        return
    send_to_char(g, ch, "@wYou nickname {}@w as '@C{}@w'.@n\r\n", obj_get_short_description(obj), arg2)
    arg2 = CAP(arg2)
    nick = str_format("{} @wnicknamed @D(@C{}@D)@n", obj_get_short_description(obj), arg2)
    nick2 = str_format("{} {}", obj_get_name(obj), arg2)
    obj_set_short_description(obj, nick)
    obj_set_name(obj, nick2)


_SHOWOFF = act_msgs(
    "@WYou hold up $p@W for @C$N@W to see:@n",
    "@C$n@W holds up $p@W for you to see:@n",
    "@C$n@W holds up $p@W for @c$N@W to see.@n",
    True,
)


@ported("do_showoff")
def do_showoff(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg or not arg2:
        send_to_char(g, ch, "You want to show what item to what character?\r\n")
        return
    obj = find_carried(g, ch, search_target(arg), "You don't seem to have that.\r\n")
    if reject(obj, g, ch):
        return
    vict = find_player(g, ch, search_target(arg2), find_flag.char_room, "There is no such person around.\r\n")
    if reject(vict, g, ch):
        return
    from dbat.commands.informative.show import show_obj_to_char  # show reads the intros here

    act_triple(g, _SHOWOFF, ch, obj, vict)
    show_obj_to_char(g, obj, vict, SHOW_OBJ_ACTION)


def introCreate(ch: char_data) -> None:
    path = player_path(INTRO_FILE, char_get_name(ch))
    if path is None:
        return
    out = text_writer(path, True)
    out.write("Gibbles Gibbles\n")
    if not out.commit():
        mud_log("ERROR: could not save user, {}, to filename, {}.", char_get_name(ch), path)


def readIntro(ch: char_data, vict: char_data | None) -> int:
    """Whether ch knows vict by name (1, and always for an NPC), doesn't (0), or has no introductions file (2)."""
    if vict is None:
        return 0
    if char_is_npc(ch) or char_is_npc(vict):
        return 1
    path = player_path(INTRO_FILE, char_get_name(ch))
    if path is None:
        introCreate(ch)
        return 2
    try:
        file = text_reader.open(path)
    except load_error:
        return 2
    if vict is ch:
        return 0
    known = False
    while (line := file.line()) is not None:
        first = fields(line.split("\0", 1)[0])
        filler = first.word("", 49)
        if first.count and str_eq_nocase(char_get_name(vict), filler):
            known = True
    return 1 if known else 0


def _introWrite(ch: char_data, vict: char_data, name: str) -> None:
    """vict added to ch's introductions as name, in place of any naming of vict there already."""
    known: list[tuple[str, str]] = []  # each name, and what ch calls them

    # Read Introduction File
    path = player_path(INTRO_FILE, char_get_name(ch))
    if path is None:
        introCreate(ch)
        return
    try:
        file = text_reader.open(path)
    except load_error:
        return
    # one slot is kept free for the new introduction written below
    while len(known) < 499:
        line = file.line()
        if line is None:
            break
        words = fields(until_nul(line))
        filler = words.word("", 49)
        scrap = words.word("", 99)
        if words.count < 1:
            continue
        known.append((filler, scrap))

    # Write Introduction File
    out = text_writer(path, True)
    for x, (first, second) in enumerate(known):
        if (x == 0 or not str_eq_nocase(known[x - 1][0], first)) and not str_eq_nocase(first, char_get_name(vict)):
            out.print("{} {}\n", first, second)
    out.print("{} {}\n", char_get_name(vict), CAP(name))

    if not out.commit():
        mud_log("ERROR: could not save intro file, {}, to filename, {}.", char_get_name(ch), path)


_DUBBED = act_msgs(
    "You decide to call $M, $N.",
    "$n seems to decide something about you.",
    "$n seems to decide something about $N.",
    True,
)


@ported("do_intro")
def do_intro(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg:
        send_to_char(
            g, ch, "Syntax: dub (target) (name)\r\nWho do you want to dub and what do you want to name them?\r\n"
        )
        return
    if not arg2:
        send_to_char(g, ch, "Syntax: dub (target) (name)\r\nWhat name do you wish to know them by?\r\n")
        return
    if len(arg2) > 20:
        send_to_char(g, ch, "Limit the name to 20 characters.\r\n")
        return
    if len(arg2) < 3:
        send_to_char(g, ch, "Limit the name to at least 3 characters.\r\n")
        return
    if any(c in arg2 for c in "$@%"):
        send_to_char(g, ch, "Illegal character. No symbols.\r\n")
        return

    vict = find_player(g, ch, search_target(arg), find_flag.char_room, "There is no such person.\r\n")
    if reject(vict, g, ch):
        return
    if vict is ch:
        send_to_char(g, ch, "That seems rather odd.\r\n")
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "That seems rather unwise.\r\n")
        return
    if readIntro(vict, ch) == 2:
        send_to_char(g, ch, "There seems to have been an error, report this to Iovan.\r\n")
        return
    if readIntro(ch, vict) == 1 and arg in juggleRaceName(vict, True):
        send_to_char(
            g,
            ch,
            "You have already dubbed them a name. If you want to redub them target the name you know them by.\r\n",
        )
        return
    _introWrite(ch, vict, arg2)
    act_triple(g, _DUBBED, ch, None, vict)


@ported("do_rptrans")
def do_rptrans(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_arg(argument)
    arg2, rest = take_arg(rest)

    if not arg or not arg2:
        send_to_char(g, ch, "Syntax: exchange (target) (amount)\r\n")
        return
    amt = parse_int(arg2)
    if amt <= 0:
        send_to_char(g, ch, "Are you being funny?\r\n")
        return
    if amt > char_get_rp(ch):
        send_to_char(g, ch, "@WYou only have @C{:d}@W RPP!@n\r\n", char_get_rp(ch))
        return
    if not readUserIndex(arg):
        send_to_char(g, ch, "That is not a recognised user file.\r\n")
        return

    # the user's character in the game, the last if there are more
    vict: char_data | None = None
    for k in each_desc(g):
        if k.connected == CON_PLAYING and not char_is_npc(nn(k.character)) and str_eq_nocase(k.acct.user, arg):
            vict = k.character
    if vict is None:
        reward_offline_user(g, arg, amt)
    else:
        char_set_rp(vict, char_get_rp(vict) + amt)
        nn(char_get_desc(vict)).acct.rpp += amt
        save_account(char_get_desc(vict))
        char_set_trp(vict, char_get_trp(vict) + amt)
        save_char(g, vict)
        send_to_char(g, vict, "@W{} gives @C{:d}@W of their RPP to you. How nice!\r\n", char_get_name(ch), amt)
    char_set_rp(ch, char_get_rp(ch) - amt)
    nn(char_get_desc(ch)).acct.rpp -= amt
    save_account(char_get_desc(ch))
    arg = CAP(arg)
    send_to_char(g, ch, "@WYou exchange @C{:d}@W RPP to user @c{}@W for a warm fuzzy feeling.\r\n", amt, arg)
    mudlog(
        g,
        LOG_NRM,
        max(ADMLVL_IMPL, char_get_invis_level(g, ch)),
        True,
        "EXCHANGE: {} gave {:d} RPP to user {}",
        char_get_name(ch),
        amt,
        arg,
    )
    save_char(g, ch)


@ported("do_rdisplay")
def do_rdisplay(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return

    text = skip_spaces(argument)
    if not text:
        send_to_char(g, ch, "Clearing room display.\r\n")
        char_set_rdisplay(ch, "Empty")
    else:
        send_to_char(g, ch, "You set your display to; {}\r\n", text)
        char_set_rdisplay(ch, text)
