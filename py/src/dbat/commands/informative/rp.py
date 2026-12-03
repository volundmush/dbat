"""Role-play, as libs/dbat/src/commands/informative/rp.cpp (split from act.informative.c): intros, RP exchange and
display, mimic, kyodaika, nickname, showoff, posting notes, and the card games.

Where the C++ capitalises a word in place (CAP), the word is replaced by its capitalised self here, so that later uses
see it so too."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.commands.cmdargs import Rejected, find_carried
from dbat.consts import (
    INTRO_FILE,
    AdminLevel,
    AffFlag,
    ConnectionState,
    ExtraFlag,
    FindFlag,
    ItemType,
    LogLevel,
    ObjectDisplay,
    Position,
    RoomFlag,
    Sector,
    act_to,
)
from dbat.db.fileop import player_path
from dbat.db.players.accounts import readUserIndex
from dbat.db.players.pfile import save_char
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag
from dbat.entities.iterate import room_contents
from dbat.entities.objects import obj_get_vnum
from dbat.entities.relocate import (
    obj_to_room,
)
from dbat.entities.room_utils import room_of, room_sect
from dbat.io.load_error import load_error
from dbat.io.reader import fields, text_reader
from dbat.io.writer import text_writer
from dbat.net.accounts import reward_offline_user, save_account
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_room
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.search import search_target
from dbat.util.args import skip_spaces, take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log, mudlog
from dbat.util.match import partial_match
from dbat.util.rng import axion_dice, rand_number
from dbat.util.stringutils import AN, CAP, parse_int, str_eq_nocase, until_nul
from dbat.vnum import obj_vnum, opt_ge, opt_gt, opt_le, opt_lt, raw_or_none, room_vnum

__all__ = [
    "CmdDraw",
    "CmdDub",
    "CmdExchange",
    "CmdHand",
    "CmdKyodaika",
    "CmdMimic",
    "CmdNickname",
    "CmdPlay",
    "CmdPost",
    "CmdRoomdisplay",
    "CmdShow",
    "CmdShuffle",
    "CmdTable",
    "introCreate",
    "readIntro",
]


class CmdMimic(Command):
    names = (Name("mimic", "mimi"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return

        arg, _ = take_arg(argument)

        if not ch.skill(Skill.MIMIC):
            ch.send("You do not know how to mimic the appearance of other races.\r\n")
            return

        def can_mimic(r: Race) -> bool:
            return r.mimicable and r.allows_sex(ch.sex)

        if not arg:
            ch.send("@CMimic Menu\n@c--------------------@W\r\n")
            for r in Race.all():
                if can_mimic(r):
                    ch.send("{}\n", r.name)
            ch.send("Stop@n\r\n")
            mimicked = ch.mimic
            if mimicked is not None:
                ch.send("You currently Mimic a {}", mimicked.pc_name)
            return

        if str_eq_nocase(arg, "stop"):
            if ch.mimic is None:
                ch.send("You are not imitating another race.\r\n")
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
            ch.mimic = None
            # quirk: goes on, to be told that "stop" is no race

        race = partial_match(arg, [r for r in Race.all() if can_mimic(r)])
        if race is None:
            ch.send("That is not a race you can change into. Enter mimic without arugments for the mimic menu.\r\n")
            return

        prob = ch.skill(Skill.MIMIC)
        perc = axion_dice(g, 0)
        mult = float(1 // prob)  # quirk: whole numbers, so it's free unless the skill is 1
        cost = int(ch.maximum_ki() * mult)

        if race is ch.mimic:
            ch.send("You are already mimicing that race. To stop enter 'mimic stop'\r\n")
            return
        if ch.current_ki() < cost:
            ch.send("You do not have enough ki to perform the technique.\r\n")
            return
        if prob < perc:
            ch.lose_ki(cost, 0)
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
        ch.mimic = race
        ch.lose_ki(cost, 0)
        buf = str_format(
            "@M$n@m concentrates for a moment and $s features start to blur as light bends around $m. Now $e appears to be {} @M{}!@n",
            AN(ch.apparent_race_name(True)),
            ch.apparent_race_name(False),
        )
        ch.send(
            "@mYou concentrate for a moment and your features start to blur as you use your ki to bend the light around your body. You now appear to be {} {}.@n\r\n",
            AN(ch.apparent_race_name(True)),
            ch.apparent_race_name(False),
        )
        act(g, buf, True, ch, None, None, act_target(act_to.room))


class CmdKyodaika(Command):
    names = (Name("kyodaika", "kyodaik"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if ch.is_npc():
            return
        if ch.race is not Race.NAMEK:
            ch.send("You are not a namek!\r\n")
            return

        if not ch.has_affect_setting(AffFlag.KYODAIKA):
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
            ch.send("@cStrength@D: @C+5\r\n@cSpeed@D: @c-2@n\r\n")
            ch.assign_affect(AffFlag.KYODAIKA, None, -1, 5, 0, 0, 0, 0, -2)
        else:
            act(
                g,
                "@GYou growl as your body shrinks to its normal size!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.actor),
            )
            act(
                g,
                "@g$n@G growls as $s body shrinks to its normal size!@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            ch.send("@cStrength@D: @C-5\r\n@cSpeed@D: @c+2@n\r\n")
            ch.remove_affects_setting(AffFlag.KYODAIKA)
        save_char(g, ch)


class CmdTable(Command):
    names = (Name("table", "tabl"),)
    min_position = Position.SITTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg or not arg2:
            ch.send("Syntax: table (red | blue | green | yellow) (card name)")
            return
        table = self.find_in_room(search_target(arg), "You don't see that table here.\r\n")
        if self.reject(table):
            return
        card = self.find_inside(search_target(arg2), table, "That card doesn't seem to be on that table.\r\n")
        if self.reject(card):
            return

        buf = str_format("$n looks at {} on {}.\r\n", card.short_description, table.short_description)
        act(g, buf, True, ch, None, None, act_target(act_to.room))
        ch.send("{}", card.action_description)


def _at_duel_table(g: GameWorld, ch: Character) -> bool:
    """Whether ch sits at one of the official duel tables."""
    sits = ch.sits
    if sits is None:
        ch.send("You are not sitting at a duel table.\r\n")
        return False
    if opt_lt(obj_get_vnum(g, sits), obj_vnum(604)) or opt_gt(obj_get_vnum(g, sits), obj_vnum(607)):
        ch.send("You need to be sitting at an official table to play.\r\n")
        return False
    return True


def _card_case(g: GameWorld, ch: Character) -> Object | Rejected:
    return find_carried(g, ch, search_target("case"), "You don't have a case.\r\n")


def _is_card(obj: Object) -> bool:
    return has_flag(obj, ExtraFlag.ANTI_HIEROPHANT)


class CmdDraw(Command):
    names = (Name("draw", "dra"),)
    min_position = Position.SITTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not _at_duel_table(g, ch):
            return
        box = _card_case(g, ch)
        if self.reject(box):
            return

        card = next(iter(box.inventory), None)
        if card is None:
            ch.send("You don't have any cards in the case!\r\n")
            return
        card.leave()
        ch.inventory.add(card)
        act(g, "$n draws a card from $s $p.\r\n", True, ch, box, None, act_target(act_to.room))
        ch.send("You draw a card.\r\n{}\r\n", card.action_description)


class CmdShuffle(Command):
    names = (Name("shuffle", "shuff"),)
    min_position = Position.SITTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        if not _at_duel_table(g, ch):
            return
        box = _card_case(g, ch)
        if self.reject(box):
            return

        count = sum(1 for o in box.inventory if _is_card(o))
        if count <= 0:
            ch.send("You don't have any cards in the case!\r\n")
            return
        total = count
        # quirk: everything in the case goes to room 48, but only the cards come back
        for obj in box.inventory:
            obj.leave()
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
                card.leave()
                box.inventory.add(card)
        ch.send("You shuffle the cards carefully.\r\n")
        act(g, "$n shuffles their deck.", True, ch, None, None, act_target(act_to.room))
        send_to_room(g, ch.in_room, str_format("There were {:d} cards in the deck.\r\n", total))


class CmdHand(Command):
    names = (Name("hand", "han"),)
    priority = 20
    min_position = Position.SITTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, _ = take_arg(argument)
        count = 0

        if str_eq_nocase("look", arg):
            ch.send("@CYour hand contains:\r\n@D---------------------------@n\r\n")
            for card in ch.inventory:
                if _is_card(card):
                    count += 1
                    ch.send("{}\r\n", card.short_description)
            act(g, "$n looks at $s hand.", True, ch, None, None, act_target(act_to.room))
            if count == 0:
                ch.send("No cards.")
                act(g, "There were no cards.", True, ch, None, None, act_target(act_to.room))
            elif count > 7:
                act(g, "You have more than seven cards in your hand.", True, ch, None, None, act_target(act_to.actor))
                act(g, "$n has more than seven cards in $s hand.", True, ch, None, None, act_target(act_to.room))
            else:
                act(
                    g,
                    str_format("There are {:d} cards in the hand.", count),
                    True,
                    ch,
                    None,
                    None,
                    act_target(act_to.room),
                )
        elif str_eq_nocase("show", arg):
            ch.send("You show off your hand to the room.\r\n")
            act(
                g,
                "@C$n's hand contains:\r\n@D---------------------------@n",
                True,
                ch,
                None,
                None,
                act_target(act_to.room),
            )
            for card in ch.inventory:
                if _is_card(card):
                    count += 1
                    act(g, "$p", True, ch, card, None, act_target(act_to.room))
            if count == 0:
                act(g, "No cards.", True, ch, None, None, act_target(act_to.room))
            if count > 7:
                act(g, "You have more than seven cards in your hand.", True, ch, None, None, act_target(act_to.actor))
                act(g, "$n has more than seven cards in $s hand.", True, ch, None, None, act_target(act_to.room))
        else:
            ch.send("Syntax: hand (look | show)\r\n")


class CmdPost(Command):
    names = (Name("post", "pos"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg:
            ch.send("Syntax: post (obj name)\n        post (obj name) (target obj name)\r\n")
            return
        obj = self.find_carried(search_target(arg), "You don't seem to have that.\r\n")
        if self.reject(obj):
            return
        if obj.type_flag != ItemType.NOTE:
            ch.send("You can only post notepaper.\r\n")
            return
        if has_flag(room_of(g, ch.in_room), RoomFlag.GARDEN1) or has_flag(room_of(g, ch.in_room), RoomFlag.GARDEN2):
            ch.send("You can not post on things in a garden.\r\n")
            return

        if not arg2:
            if room_sect(g, ch.in_room) != Sector.INSIDE and room_sect(g, ch.in_room) != Sector.CITY:
                ch.send("You are not near any general structure you can post it on.\r\n")
                return
            act(g, "@WYou post $p@W on a nearby structure.@n", True, ch, obj, None, act_target(act_to.actor))
            act(g, "@C$n@W posts $p@W on a nearby structure.@n", True, ch, obj, None, act_target(act_to.room))
            obj.leave()
            obj_to_room(g, obj, ch.in_room)
            obj.posttype = 1
            return
        obj2 = self.find_in_room(search_target(arg2), "You can't seem to find the thing you want to post it on.\r\n")
        if self.reject(obj2):
            return
        if obj2.posted_to is not None:
            ch.send("It already has something posted on it. Get that first if you want to post.\r\n")
            return
        if obj2.type_flag == ItemType.BOARD:
            ch.send("Boards come with their own means of posting messages.\r\n")
            return
        buf = str_format("@C$n@W posts {}@W on {}@W.@n", obj.short_description, obj2.short_description)
        ch.send("@WYou post {}@W on {}@W.@n\r\n", obj.short_description, obj2.short_description)
        act(g, buf, True, ch, None, None, act_target(act_to.room))
        obj.leave()
        obj_to_room(g, obj, ch.in_room)
        obj.posttype = 2
        obj.posted_to = obj2
        obj2.posted_to = obj


class CmdPlay(Command):
    names = (Name("play", "pla"),)
    min_position = Position.SITTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        sits = ch.sits
        if (
            ch.position != Position.SITTING
            or sits is None
            or opt_lt(obj_get_vnum(g, sits), obj_vnum(604))
            or opt_gt(obj_get_vnum(g, sits), obj_vnum(607))
        ):
            ch.send("You need to be sitting at an official table to play.\r\n")
            return

        arg, _ = take_arg(argument)
        if not arg:
            ch.send("Syntax: play (card name)")
            return
        card = self.find_carried(search_target(arg), "You don't have that card to play.\r\n")
        if self.reject(card):
            return

        # the seat's own table, 4 vnums below it: the last one in the room
        table_vnum = obj_vnum(raw_or_none(obj_get_vnum(g, sits)) - 4)
        table: Object | None = None
        for obj in room_contents(g, ch.in_room):
            if obj_get_vnum(g, obj) == table_vnum:
                table = obj
        if table is None:
            ch.send("Your table is missing. Inform an immortal of this problem.\r\n")
            return

        act(g, "You play $p on your table.", True, ch, card, None, act_target(act_to.actor))
        act(g, "$n plays $p on $s table.", True, ch, card, None, act_target(act_to.room))
        card.leave()
        table.inventory.add(card)


def _nickname_ship(g: GameWorld, ch: Character, nick: str) -> None:
    ship = next(
        (
            o
            for o in room_contents(g, ch.in_room)
            if opt_ge(obj_get_vnum(g, o), obj_vnum(45000)) and opt_le(obj_get_vnum(g, o), obj_vnum(45999))
        ),
        None,
    )
    if ship is None:
        ch.send("There's no ship here to nickname.\r\n")
        return
    if "@" in nick:
        ch.send("You can't nickname a ship and use color codes. Sorry.\r\n")
        return
    ship.action_description = CAP(nick)
    # its interior, 1000 vnums on: gone, and the ship put back to show its new name
    interior = obj_vnum(raw_or_none(obj_get_vnum(g, ship)) + 1000)  # quirk: 999 for a ship with no prototype
    for k in g.each_object():
        if obj_get_vnum(g, k) != interior:
            continue
        k.extract()
        was_in = ship.in_room
        ship.leave()
        obj_to_room(g, ship, was_in)


class CmdNickname(Command):
    """Nickname an object"""

    names = (Name("nickname", "nicknam"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg or not arg2:
            ch.send("Syntax: nickname (object) (nickname)\n")
            ch.send("Syntax: nickname ship (nickname)\n")
            return
        ship = str_eq_nocase(arg, "ship")
        item: Object | Rejected = Rejected("")
        if not ship:
            item = self.find_carried(search_target(arg), "You don't have that item to nickname.\r\n")
            if self.reject(item):
                return
        if len(arg2) > 20:
            ch.send("You can't nickname items with any name longer than 20 characters.\r\n")
            return
        if ship:
            _nickname_ship(g, ch, arg2)
            return

        assert not isinstance(item, Rejected)
        obj = item
        if "nicknamed" in obj.short_description:
            ch.send("{}@w has already been nicknamed.@n\r\n", obj.short_description)
            return
        if "corpse" in obj.name:
            ch.send("{}@w is a corpse!@n\r\n", obj.short_description)
            return
        ch.send("@wYou nickname {}@w as '@C{}@w'.@n\r\n", obj.short_description, arg2)
        arg2 = CAP(arg2)
        nick = str_format("{} @wnicknamed @D(@C{}@D)@n", obj.short_description, arg2)
        nick2 = str_format("{} {}", obj.name, arg2)
        obj.short_description = nick
        obj.name = nick2


_SHOWOFF = act_msgs(
    "@WYou hold up $p@W for @C$N@W to see:@n",
    "@C$n@W holds up $p@W for you to see:@n",
    "@C$n@W holds up $p@W for @c$N@W to see.@n",
    True,
)


class CmdShow(Command):
    names = ("show",)

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg or not arg2:
            ch.send("You want to show what item to what character?\r\n")
            return
        obj = self.find_carried(search_target(arg), "You don't seem to have that.\r\n")
        if self.reject(obj):
            return
        vict = self.find_player(search_target(arg2), FindFlag.CHAR_ROOM, "There is no such person around.\r\n")
        if self.reject(vict):
            return
        from dbat.commands.informative.show import show_obj_to_char  # show reads the intros here

        act_triple(g, _SHOWOFF, ch, obj, vict)
        show_obj_to_char(g, obj, vict, ObjectDisplay.ACTION)


def introCreate(ch: Character) -> None:
    path = player_path(INTRO_FILE, ch.display_name())
    if path is None:
        return
    out = text_writer(path, True)
    out.write("Gibbles Gibbles\n")
    if not out.commit():
        mud_log("ERROR: could not save user, {}, to filename, {}.", ch.display_name(), path)


def readIntro(ch: Character, vict: Character | None) -> int:
    """Whether ch knows vict by name (1, and always for an NPC), doesn't (0), or has no introductions file (2)."""
    if vict is None:
        return 0
    if ch.is_npc() or vict.is_npc():
        return 1
    path = player_path(INTRO_FILE, ch.display_name())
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
        if first.count and str_eq_nocase(vict.display_name(), filler):
            known = True
    return 1 if known else 0


def _introWrite(ch: Character, vict: Character, name: str) -> None:
    """vict added to ch's introductions as name, in place of any naming of vict there already."""
    known: list[tuple[str, str]] = []  # each name, and what ch calls them

    # Read Introduction File
    path = player_path(INTRO_FILE, ch.display_name())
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
        if (x == 0 or not str_eq_nocase(known[x - 1][0], first)) and not str_eq_nocase(first, vict.display_name()):
            out.print("{} {}\n", first, second)
    out.print("{} {}\n", vict.display_name(), CAP(name))

    if not out.commit():
        mud_log("ERROR: could not save intro file, {}, to filename, {}.", ch.display_name(), path)


_DUBBED = act_msgs(
    "You decide to call $M, $N.",
    "$n seems to decide something about you.",
    "$n seems to decide something about $N.",
    True,
)


class CmdDub(Command):
    names = (Name("dub", "du"),)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return

        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg:
            ch.send("Syntax: dub (target) (name)\r\nWho do you want to dub and what do you want to name them?\r\n")
            return
        if not arg2:
            ch.send("Syntax: dub (target) (name)\r\nWhat name do you wish to know them by?\r\n")
            return
        if len(arg2) > 20:
            ch.send("Limit the name to 20 characters.\r\n")
            return
        if len(arg2) < 3:
            ch.send("Limit the name to at least 3 characters.\r\n")
            return
        if any(c in arg2 for c in "$@%"):
            ch.send("Illegal character. No symbols.\r\n")
            return

        vict = self.find_player(search_target(arg), FindFlag.CHAR_ROOM, "There is no such person.\r\n")
        if self.reject(vict):
            return
        if vict is ch:
            ch.send("That seems rather odd.\r\n")
            return
        if vict.is_npc():
            ch.send("That seems rather unwise.\r\n")
            return
        if readIntro(vict, ch) == 2:
            ch.send("There seems to have been an error, report this to Iovan.\r\n")
            return
        if readIntro(ch, vict) == 1 and arg in vict.apparent_race_name(True):
            ch.send(
                "You have already dubbed them a name. If you want to redub them target the name you know them by.\r\n"
            )
            return
        _introWrite(ch, vict, arg2)
        act_triple(g, _DUBBED, ch, None, vict)


class CmdExchange(Command):
    names = (Name("exchange", "exchan"),)
    priority = 10
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_arg(argument)
        arg2, rest = take_arg(rest)

        if not arg or not arg2:
            ch.send("Syntax: exchange (target) (amount)\r\n")
            return
        amt = parse_int(arg2)
        if amt <= 0:
            ch.send("Are you being funny?\r\n")
            return
        if amt > ch.rp:
            ch.send("@WYou only have @C{:d}@W RPP!@n\r\n", ch.rp)
            return
        if not readUserIndex(arg):
            ch.send("That is not a recognised user file.\r\n")
            return

        # the user's character in the game, the last if there are more
        vict: Character | None = None
        for k in g.each_connection():
            if (
                k.connected == ConnectionState.PLAYING
                and not nn(k.character).is_npc()
                and str_eq_nocase(k.acct.user, arg)
            ):
                vict = k.character
        if vict is None:
            reward_offline_user(g, arg, amt)
        else:
            vict.rp = vict.rp + amt
            nn(vict.desc).acct.rpp += amt
            save_account(vict.desc)
            vict.trp = vict.trp + amt
            save_char(g, vict)
            vict.send("@W{} gives @C{:d}@W of their RPP to you. How nice!\r\n", ch.display_name(), amt)
        ch.rp = ch.rp - amt
        nn(ch.desc).acct.rpp -= amt
        save_account(ch.desc)
        arg = CAP(arg)
        ch.send("@WYou exchange @C{:d}@W RPP to user @c{}@W for a warm fuzzy feeling.\r\n", amt, arg)
        mudlog(
            g,
            LogLevel.NORMAL,
            max(AdminLevel.IMPLEMENTOR, ch.invis_level),
            True,
            "EXCHANGE: {} gave {:d} RPP to user {}",
            ch.display_name(),
            amt,
            arg,
        )
        save_char(g, ch)


class CmdRoomdisplay(Command):
    names = ("roomdisplay",)
    priority = 10
    min_position = Position.RESTING

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        if ch.is_npc():
            return

        text = skip_spaces(argument)
        if not text:
            ch.send("Clearing room display.\r\n")
            ch.rdisplay = "Empty"
        else:
            ch.send("You set your display to; {}\r\n", text)
            ch.rdisplay = text
