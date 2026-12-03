"""Player-level communication commands, as libs/dbat/src/commands/act.comm.cpp: say, osay, gsay, tell, reply,
whisper and ask, write, page, the channels (do_gen_comm) and respond.

Where the C++ changes the text it is given, one listener after another (the garbling of an unknown tongue, the letters
a whisper loses), the text is held in a one-item list here, so that the change piles up as it does there."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from dbat.commands.base import Command, Name
from dbat.consts import (
    MAX_LANGUAGES,
    MAX_NOTE_LENGTH,
    MIN_LANGUAGES,
    NO_LAST_TELL,
    SKILL_LANG_DWARVEN,
    SKILL_LANG_ELVEN,
    AdminFlag,
    AdminLevel,
    AffFlag,
    BonusTrait,
    ConnectionState,
    ExtraFlag,
    FindFlag,
    History,
    ItemType,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    WearSlot,
    act_to,
)
from dbat.db.boards import board_respond, board_vnum_of, write_board_message
from dbat.entities import Character, Object
from dbat.entities.character_utils import (
    send_to_imm,
)
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.iterate import room_contents, room_people
from dbat.entities.room_utils import room_get_zone, room_of
from dbat.name_table import name_table
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_all
from dbat.olc.improved_edit import send_editor_help
from dbat.skills import Skill
from dbat.structs import GameWorld, descriptor_data
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, get_player_vis, search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.ctype import is_alpha, is_digit
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import AN, CAP, delete_doubledollar, parse_int, search_block, search_replace, str_eq_nocase
from dbat.vnum import room_vnum
lazy from dbat.dg import events
lazy from dbat.olc.modify import string_write, text_slot

__all__ = [
    "Channel",
    "CmdAsk",
    "CmdGemote",
    "CmdGrats",
    "CmdGsay",
    "CmdLanguages",
    "CmdMusic",
    "CmdNewbie",
    "CmdOoc",
    "CmdOsay",
    "CmdPage",
    "CmdReply",
    "CmdRespond",
    "CmdSay",
    "CmdShout",
    "CmdTell",
    "CmdVoice",
    "CmdWhisper",
    "CmdWrite",
    "PrivateSay",
]

_languages = name_table(("common", "elven", "gnomish", "dwarven", "halfling", "orc", "druid", "draconic"))


def _ok(g: GameWorld) -> str:
    return g.config_info.play.OK


def _public_name(ch: Character) -> str:
    """How ch is named on the channels and in tells: by name if an immortal, else by account."""
    return ch.display_name() if ch.admlevel >= AdminLevel.IMMORTAL else ch.account_name()


def _tongue(listener: Character, ch: Character) -> str:
    """ ", in an unfamiliar tongue," unless the listener knows what ch speaks."""
    return "," if listener.language(ch.speaking()) else ", in an unfamiliar tongue,"


def _list_languages(g: GameWorld, ch: Character) -> None:
    a = 0
    ch.send("Languages:\r\n[")
    for i in range(MIN_LANGUAGES, MAX_LANGUAGES + 1):
        if ch.language(i):
            ch.send(
                "{} {}{}{}",
                "," if a != 0 else "",
                "@r" if ch.speaking() == i else "@n",
                _languages[i - MIN_LANGUAGES],
                "@n",
            )
            a += 1
    ch.send("{} ]\r\n", " None!" if a == 0 else "")


def _garble_text(g: GameWorld, text: list[str], known: int, lang: int) -> None:
    """What's said, as heard by someone who doesn't know the language: every letter one of the language's."""
    if known:
        return
    letters = (
        "hprstwxyz" if lang == SKILL_LANG_DWARVEN else "aefhilnopstu" if lang == SKILL_LANG_ELVEN else "aehiopstuwxyz"
    )
    text[0] = "".join(letters[rand_number(g, 0, len(letters) - 1)] if is_alpha(c) else c for c in text[0])


class CmdVoice(Command):
    names = (Name("voice", "voic"),)
    min_position = Position.RESTING

    def execute(self) -> None:
        ch, argument = self.ch, self.args
        from dbat.net.accounts import save_account

        text = skip_spaces(argument)
        if ch.is_npc():
            return
        if ch.has_bonus(BonusTrait.MUTE):
            ch.send("You're mute. You don't need to describe your voice.\r\n")
            return
        if not text:
            ch.send("What are you changing your voice description to?\r\n")
            return
        if len(text) > 75:
            ch.send("Your voice description can not be longer than 75 characters.\r\n")
            return
        if "@" in text:
            ch.send("You can not use colorcode in voice descriptions.\r\n")
            return
        changing = bool(ch.voice)
        if changing and ch.rp < 1:
            ch.send("Your voice has already been set. You will need at least 1 RPP to be able to change it.\r\n")
            return
        ch.send("Your voice has now been set to: {}\r\n", text)
        ch.voice = text
        if not changing:
            return
        ch.rp = ch.rp - 1
        assert ch.desc is not None
        ch.desc.acct.rpp = ch.rp
        save_account(ch.desc)
        ch.send("@D(@cRPP@W: @w-1@D)@n\n\n")


class CmdLanguages(Command):
    names = (Name("languages", "lang"), Name("speak", "spe"))
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if not g.config_info.play.enable_languages:
            ch.send("But everyone already understands everyone else!\r\n")
            return
        arg, _ = take_arg(argument)
        if not arg:
            _list_languages(g, ch)
            return
        known = search_block(arg, _languages, False)
        if known < 0 or MIN_LANGUAGES + known > MAX_LANGUAGES or not ch.language(MIN_LANGUAGES + known):
            ch.send("You do not know of any such language.\r\n")
            return
        ch.set_speaking(MIN_LANGUAGES + known)
        ch.send("You now speak {}.\r\n", _languages[known])


class CmdOsay(Command):
    names = ("osay",)
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        argument = skip_spaces(argument)
        if ch.is_npc():
            return
        if not argument:
            ch.send("Yes, but WHAT do you want to osay?\r\n")
            return
        mine = str_format("@WYou @D[@mOSAY@D] @W'@w{}@W'@n", argument)
        theirs = str_format(
            "@W{} @D[@mOSAY@D] @W'@w{}@W'@n",
            "Anonymous" if has_flag(ch, PrefFlag.HIDE) else _public_name(ch),
            argument,
        )
        act_triple(g, act_msgs(mine, "", theirs), ch, None, None)


def _strip_address(text: list[str], name: str) -> bool:
    """Takes "to <name> " out of what is said, if it is there."""
    address = str_format("to {} ", name)
    if address not in text[0]:
        return False
    text[0] = search_replace(text[0], address, "")
    return True


def _addressed(g: GameWorld, ch: Character, text: list[str]) -> Character | None:
    """Who in the room, if anyone, ch is talking to. Later ones win."""
    from dbat.commands.informative.rp import readIntro

    to = None
    for tch in room_people(g, ch.in_room):
        if tch is ch or tch.desc is None:
            continue
        if _strip_address(text, tch.display_name()):
            to = tch
            continue
        if tch.is_npc() or ch.is_npc() or readIntro(ch, tch) != 1:
            continue
        if _strip_address(text, ch.introduced_name(tch)):
            to = tch
    return to


def _say_verb(text: str) -> str:
    last = text[-1]
    return "exclaim" if last == "!" else "ask" if last == "?" else "say"


class CmdSay(Command):
    names = ("say", "'")
    priority = 10
    min_position = Position.RESTING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        from dbat.commands.informative.help import add_history
        from dbat.commands.other.dragonballs import shenron_hears
        from dbat.entities.mob_talk import mob_talk

        text = [skip_spaces(argument)]
        if ch.has_bonus(BonusTrait.MUTE):
            if ch.in_room is not None and ch.in_room > room_vnum(160):
                ch.send("You are mute and unable to talk though.\r\n")
                return
            ch.send("You are mute and unable to talk though. You will be allowed to just for MUD School.")

        if not text[0]:
            ch.send("Yes, but WHAT do you want to say?\r\n")
            return

        verb = _say_verb(text[0])
        sch = _addressed(g, ch, text)
        if sch is None:
            act(g, str_format("@w$n @W{}s, '@C{}@W'@n", verb, text[0]), True, ch, None, None, act_target(act_to.room))
        else:
            act(
                g,
                str_format("@w$n @Wsays to @gyou@W, '@C{}@W'@n", text[0]),
                True,
                ch,
                None,
                sch,
                act_target(act_to.vict),
            )
            act(
                g,
                str_format("@w$n @Wsays to @g$N@W, '@C{}@W'@n", text[0]),
                True,
                ch,
                None,
                sch,
                act_target(act_to.notvict),
            )

        if not ch.is_npc() and has_flag(ch, PrefFlag.NOREPEAT):
            ch.send(_ok(g))
        else:
            said = str_format("@WYou {}, '@C{}@W'@n\r\n", verb, text[0])
            ch.send(said)
            add_history(g, ch, said, History.SAY)
            # quirk: with norepeat on, Shenron doesn't hear wishes
            if not shenron_hears(g, ch, text[0]):
                return

        # trigger check
        events.speech(ch, text[0])
        if not g.SHENRON or ch.in_room != g.DRAGONR:
            mob_talk(g, ch, text[0])


def _tell_group_member(
    g: GameWorld, ch: Character, who: Character, said: list[str], as_act: str, garbled: bool
) -> None:
    """One of ch's group hears what ch told it."""
    if not has_flag(who, AffFlag.GROUP) or who is ch or not who.is_awake():
        return
    if not g.config_info.play.enable_languages:
        act(g, as_act, True, ch, None, who, act_target(act_to.vict, even_asleep=garbled))
        return
    # quirk: the garbling of what's said piles up, from each follower to the next
    if garbled and not ch.is_npc() and not who.is_npc():
        _garble_text(g, said, who.language(ch.speaking()), ch.speaking())
    # quirk: the leader hears it in green, the followers in white
    who.send(
        "{}@W tells the group{} @W'{}{}@W'@n\r\n",
        ch.display_name() if who.can_see(ch) else "Someone",
        _tongue(who, ch),
        "" if garbled else "@G",
        said[0],
    )


class CmdGsay(Command):
    names = ("gsay", Name("gtell", "gt"))
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        argument = skip_spaces(argument)
        if not has_flag(ch, AffFlag.GROUP):
            ch.send("But you are not the member of a group!\r\n")
            return
        if ch.in_arena():
            ch.send("Lol, no.\r\n")
            return
        if not argument:
            ch.send("Yes, but WHAT do you want to group-say?\r\n")
            return
        master = ch.master
        leader = master if master is not None else ch
        said = [argument]
        as_act = str_format("$n@W tells the group @W'@G{}@W'@n\r\n", said[0])
        _tell_group_member(g, ch, leader, said, as_act, False)
        for fol in leader.followers:
            _tell_group_member(g, ch, fol, said, as_act, True)
        if has_flag(ch, PrefFlag.NOREPEAT):
            ch.send(_ok(g))
        else:
            ch.send("@WYou tell the group, '@G{}@W'@n\r\n", argument)


def _perform_tell(g: GameWorld, ch: Character, vict: Character, arg: str) -> None:
    from dbat.commands.informative.help import add_history

    languages = g.config_info.play.enable_languages
    if languages:
        heard = str_format(
            "@[13]{} tells you{} '{}@[13]'@n\r\n",
            ch.display_name() if vict.can_see(ch) else "Someone",
            _tongue(vict, ch),
            arg,
        )
    elif ch.is_npc():
        heard = str_format("@Y{}@Y tells you '{}'@n\r\n", ch.display_name(), arg)
    elif vict.admlevel < AdminLevel.IMMORTAL:
        heard = str_format("@Y{}@Y tells you '{}'@n\r\n", _public_name(ch), arg)
    else:
        heard = str_format("@Y{}({})@Y tells you '{}'@n\r\n", ch.account_name(), ch.display_name(), arg)
    vict.send(heard)
    # a mob's tell is kept in the history only when languages are on
    if languages or not ch.is_npc():
        add_history(g, vict, heard, History.TELL)

    if ch.is_npc() or has_flag(ch, PrefFlag.NOREPEAT):
        ch.send(_ok(g))
    else:
        told = str_format("@YYou tell {}, '{}'@n\r\n", _public_name(vict), arg)
        if ch.admlevel < AdminLevel.GREATER_GOD and vict.admlevel < AdminLevel.GREATER_GOD and not vict.is_npc():
            send_to_imm(
                g, str_format("@GTELL: @C{}@G tells @c{}, @W'@w{}@W'@n", _public_name(ch), _public_name(vict), arg)
            )
        ch.send(told)
        add_history(g, ch, told, History.TELL)

    if not vict.is_npc() and not ch.is_npc():
        vict.last_tell = ch.idnum


def _is_tell_ok(g: GameWorld, ch: Character, vict: Character) -> bool:
    """Whether ch may tell vict something, saying why not."""
    mortal, to_mortal, player = ch.admlevel < AdminLevel.IMMORTAL, vict.admlevel < AdminLevel.IMMORTAL, not ch.is_npc()
    asleep_too = act_target(act_to.actor, even_asleep=True)
    if ch is vict:
        ch.send("You try to tell yourself something.\r\n")
    elif player and ch.total_level() < 3 and to_mortal:
        ch.send("You need to be level 3 or higher to send or receive tells")
    elif player and has_flag(ch, PrefFlag.AFK) and mortal:
        ch.send("You can't send tells when AFK.\r\n")
    elif player and has_flag(vict, PrefFlag.AFK):
        if not mortal:  # an immortal reaches them anyway
            return True
        ch.send("They are AFK right now, try later.\r\n")
    elif not vict.is_npc() and vict.total_level() < 3 and mortal:
        ch.send("They need to be level 3 or higher to send or receive tells")
    elif player and has_flag(ch, PrefFlag.NOTELL) and to_mortal:
        ch.send("You can't tell other people while you have notell on.\r\n")
    elif has_flag(room_of(g, ch.in_room), RoomFlag.SOUNDPROOF) and to_mortal:
        ch.send("The walls seem to absorb your words.\r\n")
    elif vict.is_npc():
        ch.send("You can't send tells to mobs.\r\n")
    elif vict.desc is None:  # linkless
        act(g, "$E's linkless at the moment.", False, ch, None, vict, asleep_too)
    elif has_flag(vict, PlayerFlag.WRITING):
        act(g, "$E's writing a message right now; try again later.", False, ch, None, vict, asleep_too)
    elif (mortal and has_flag(vict, PrefFlag.NOTELL)) or has_flag(room_of(g, vict.in_room), RoomFlag.SOUNDPROOF):
        act(g, "$E can't hear you.", False, ch, None, vict, asleep_too)
    else:
        return True
    return False


def _until_nul(s: str) -> str:
    return s.split("\0", 1)[0]


def _player_by_account(g: GameWorld, name: str) -> Character | None:
    """The player playing whose account is `name`, or has it in it, or an immortal whose name does; the first
    found."""

    def matches(k: descriptor_data) -> bool:
        c = k.character
        if k.connected != ConnectionState.PLAYING or c is None or c.is_npc() or not k.acct.user:
            return False
        return (
            str_eq_nocase(k.acct.user, name)
            or _until_nul(name) in _until_nul(k.acct.user)
            or (
                (str_eq_nocase(c.display_name(), name) or name in c.display_name())
                and c.admlevel >= AdminLevel.IMMORTAL
            )
        )

    d = next((k for k in g.each_connection() if matches(k)), None)
    return d.character if d is not None else None


class CmdTell(Command):
    """Yes, do_tell probably could be combined with whisper and ask, but called frequently, and should IMHO be kept
    as tight as possible."""

    names = (Name("tell", "tel"),)
    priority = 20

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        who, rest = take_word(argument)
        what = skip_spaces(rest)
        if not who or not what:
            ch.send("Who do you wish to tell what??\r\n")
            return
        if not ch.is_npc():
            who = CAP(who)
            vict = _player_by_account(g, who)
            if vict is None:
                ch.send("No user around with that name.")
                return
        else:
            vict = get_player_vis(g, ch, search_target(who), FindFlag.CHAR_WORLD)
            if vict is None:
                ch.send(g.config_info.play.NOPERSON)
                return
        if _is_tell_ok(g, ch, vict):
            _perform_tell(g, ch, vict, what)


class CmdReply(Command):
    names = (Name("reply", "rep"),)
    min_position = Position.SLEEPING

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            return
        if has_flag(room_of(g, ch.in_room), RoomFlag.HBTC):
            ch.send("This is a different dimension!\r\n")
            return
        if has_flag(room_of(g, ch.in_room), RoomFlag.PAST):
            ch.send("This is the past, you can't send tells!\r\n")
            return
        text = skip_spaces(argument)
        if ch.last_tell == NO_LAST_TELL:
            ch.send("You have nobody to reply to!\r\n")
            return
        if not text:
            ch.send("What is your reply?\r\n")
            return
        # Found by idnum, so a reply reaches someone who has logged out and back in
        last = ch.last_tell
        tch = next((c for c in g.each_character() if not c.is_npc() and c.idnum == last), None)
        if tch is None:
            ch.send("They are no longer playing.\r\n")
        elif _is_tell_ok(g, ch, tch):
            _perform_tell(g, ch, tch, text)


# The letters lost from a whisper overheard so well, any of three ways
_MUFFLED = (
    ("ahemopyjkdw", "erkmopyjkdw", "srcqluizt"),
    ("bfgvjk", "dymhst", "arno"),
    ("qoig", "aeio", "kmb"),
)


def _overhear(g: GameWorld, buf: list[str], level: int) -> str:
    """What's overheard, to this level of 0 to 3; quirk: the whisper itself loses the letters, one listener after
    another."""
    from dbat.util.ctype import to_upper

    if level == 3:
        return _until_nul(buf[0])  # as its c_str() was read
    ways = _MUFFLED[level]
    lost = ways[0] if rand_number(g, 1, 10) >= 5 else ways[1] if rand_number(g, 1, 10) >= 5 else ways[2]
    for c in lost:
        buf[0] = search_replace(buf[0], c, "..")
        buf[0] = search_replace(buf[0], to_upper(c), "..")
    return _until_nul(buf[0])


# By how far a listener's skill falls short of the roll, how much they hear
_HEARINGS = ((0, "everything"), (10, "a lot of"), (20, "some of"), (30, "little of"))


def _handle_whisper(g: GameWorld, buf: list[str], ch: Character, vict: Character) -> None:
    for tch in room_people(g, ch.in_room):
        if tch.is_npc() or tch is ch or tch is vict or not tch.skill(Skill.LISTEN):
            continue
        skill = tch.skill(Skill.LISTEN)
        roll1 = rand_number(g, 10, 30)
        roll = rand_number(g, roll1, 110)
        heard = next((i for i, (short_by, _) in enumerate(_HEARINGS) if skill + short_by >= roll), None)
        if heard is None:
            tch.send("@WYou were unable to overhear anything that was whispered.@n\r\n")
            continue
        if heard == 0:
            tch.send("@WYou overhear everything whispered, @W'@m{}@W'@n\r\n", _overhear(g, buf, 3))
        else:
            tch.send(
                "@WYou overhear {} what is whispered, @W'@m{}@W'@n\r\n",
                _HEARINGS[heard][1],
                _overhear(g, buf, 3 - heard),
            )


class PrivateSay(Command):
    """Something said to one person in the room."""

    min_position = Position.RESTING
    sing: ClassVar[str]
    plur: ClassVar[str]
    others: ClassVar[str]

    def overheard(self, what: list[str], vict: Character) -> None:
        """Lets others hear what was said to vict."""

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.has_bonus(BonusTrait.MUTE):
            ch.send("You are mute and unable to talk though.\r\n")
            return
        who, rest = take_word(argument)
        what = [skip_spaces(rest)]
        if not who or not what[0]:
            ch.send("Whom do you want to {}.. and what??\r\n", self.sing)
            return
        vict = get_char_vis(g, ch, search_target(who), FindFlag.CHAR_ROOM)
        if vict is None:
            ch.send(g.config_info.play.NOPERSON)
            return
        if vict is ch:
            ch.send("You can't get your mouth close enough to your ear...\r\n")
            return
        if g.config_info.play.enable_languages:
            garbled = [what[0]]
            _garble_text(g, garbled, vict.language(ch.speaking()), ch.speaking())
            heard = str_format("$n {} you{} '{}'", self.plur, _tongue(vict, ch), garbled[0])
        else:
            heard = str_format("@c$n @W{} you '@m{}@W'@n", self.plur, what[0])
        act(g, heard, False, ch, None, vict, act_target(act_to.vict))

        if not ch.is_npc() and has_flag(ch, PrefFlag.NOREPEAT):
            ch.send(_ok(g))
        else:
            act(
                g,
                str_format("@WYou {} @C$N@W, '@m{}@W'@n\r\n", self.sing, what[0]),
                True,
                ch,
                None,
                vict,
                act_target(act_to.actor),
            )
        act(g, self.others, False, ch, None, vict, act_target(act_to.notvict))
        self.overheard(what, vict)


class CmdWhisper(PrivateSay):
    names = ("whisper",)
    sing = "whisper to"
    plur = "whispers to"
    others = "$n whispers something to $N."

    def overheard(self, what: list[str], vict: Character) -> None:
        _handle_whisper(self.g, what, self.ch, vict)


class CmdAsk(PrivateSay):
    names = ("ask",)
    sing = "ask"
    plur = "asks"
    others = "$n asks $N a question."


def _board_at_hand(g: GameWorld, ch: Character) -> Object | None:
    board = next((o for o in ch.inventory if o.type_flag == ItemType.BOARD), None)
    if board is not None:
        return board
    return next((o for o in room_contents(g, ch.in_room) if o.type_flag == ItemType.BOARD), None)


def _writing_things(
    g: GameWorld, ch: Character, papername: search_target, penname: search_target
) -> tuple[Object, Object] | None:
    """The paper and pen for write, from what was named and what's held; None if they can't be found, having said
    why. (The names are the C++'s, by reference: what the searches leave of them is what the messages show.)"""
    if penname.name:  # both named
        paper = get_obj_in_list_vis(g, ch, papername, ch.carrying)
        if paper is None:
            ch.send("You have no {}.\r\n", papername.name)
            return None
        pen = get_obj_in_list_vis(g, ch, penname, ch.carrying)
        if pen is None:
            ch.send("You have no {}.\r\n", penname.name)
            return None
        return paper, pen
    # one named, the other held
    paper = get_obj_in_list_vis(g, ch, papername, ch.carrying)
    if paper is None:
        ch.send("There is no {} in your inventory.\r\n", papername.name)
        return None
    named_pen = paper.type_flag == ItemType.PEN
    if not named_pen and paper.type_flag != ItemType.NOTE:
        ch.send("That thing has nothing to do with writing.\r\n")
        return None
    held = ch.equipment[WearSlot.OFFHAND]
    if held is None:
        ch.send("You can't write with {} {} alone.\r\n", AN(papername.name), papername.name)
        return None
    if not ch.can_see_object(held):
        ch.send("The stuff in your hand is invisible!  Yeech!!\r\n")
        return None
    return (held, paper) if named_pen else (paper, held)


class CmdWrite(Command):
    names = ("write",)
    min_position = Position.STANDING
    min_level = 1

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        # before we do anything, lets see if there's a board involved.
        board = _board_at_hand(g, ch)
        if board is not None:
            write_board_message(g, board_vnum_of(g, board), ch, argument)
            return
        papername, rest = take_arg(argument)
        penname, rest = take_arg(rest)
        if ch.desc is None:
            return
        if not papername:
            ch.send("write on [what] with [what pen?]\r\n")
            return
        found = _writing_things(g, ch, search_target(papername), search_target(penname))
        if found is None:
            return
        paper, pen = found
        if pen.type_flag != ItemType.PEN:
            act(g, "$p is no good for writing with.", False, ch, pen, None, act_target(act_to.actor))
            return
        if paper.type_flag != ItemType.NOTE:
            act(g, "You can't write on $p.", False, ch, paper, None, act_target(act_to.actor))
            return
        # Something on it, display it as that's in input buffer.
        if paper.action_description:
            ch.send("There's something written on it already:\r\n")
            ch.send("{}", paper.action_description)
        act(g, "$n begins to jot down a note.", True, ch, None, None, act_target(act_to.room))
        set_flag(paper, ExtraFlag.UNIQUE_SAVE, True)
        send_editor_help(g, nn(ch.desc))
        string_write(nn(ch.desc), text_slot(paper, "action_description"), MAX_NOTE_LENGTH, 0)


class CmdPage(Command):
    names = (Name("page", "pag"),)
    min_admin = AdminLevel.BUILDER

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        arg, rest = take_word(argument)
        buf2 = skip_spaces(rest)
        if ch.is_npc():
            ch.send("Monsters can't page.. go away.\r\n")
            return
        if not arg:
            ch.send("Whom do you wish to page?\r\n")
            return
        buf = str_format("\007\007*$n* {}", buf2)
        if str_eq_nocase(arg, "all"):
            if not has_flag(ch, AdminFlag.TELLALL):
                ch.send("You will never be godly enough to do that!\r\n")
                return
            for d in g.each_connection():
                if d.connected == ConnectionState.PLAYING and d.character is not None:
                    act(g, buf, False, ch, None, d.character, act_target(act_to.vict))
            return
        vict = get_char_vis(g, ch, search_target(arg), FindFlag.CHAR_WORLD)
        if vict is None:
            ch.send("There is no such person in the game!\r\n")
            return
        act(g, buf, False, ch, None, vict, act_target(act_to.vict))
        if has_flag(ch, PrefFlag.NOREPEAT):
            ch.send(_ok(g))
        else:
            act(g, buf, False, ch, None, vict, act_target(act_to.actor))


# ---- generalized communication func, originally by Fred C. Merkel (Torg) ----------------------------------------


@dataclass(frozen=True, slots=True)
class _channel:
    """A channel: the preference that keeps it from being heard, its history, the messages for
    one who can't use it, its name and for one not on it, and its colour."""

    off_flag: PrefFlag
    history: History | None  # None for gemote, which keeps none
    cant: str
    name: str
    not_on: str
    colour: str


_MUSIC = _channel(
    PrefFlag.NOMUSIC,
    History.HOLLER,
    "You cannot music!!\r\n",
    "@D[@mMUSIC@D]",
    "You aren't even on the channel!\r\n",
    "@[10]",
)
_SHOUT = _channel(
    PrefFlag.DEAF, History.SHOUT, "You cannot shout!!\r\n", "shout", "Turn off your noshout flag first!\r\n", "@[9]"
)
_GOSSIP = _channel(
    PrefFlag.NOGOSS,
    History.GOSSIP,
    "You cannot ooc!!\r\n",
    "@D[@BOOC@D]",
    "You aren't even on the channel!\r\n",
    "@[10]",
)
_NEWBIE = _channel(
    PrefFlag.NOAUCT,
    History.AUCTION,
    "You cannot newbie!!\r\n",
    "newbie",
    "You aren't even on the channel!\r\n",
    "@[11]",
)
_GRATS = _channel(
    PrefFlag.NOGRATZ,
    History.GRATS,
    "You cannot congratulate!\r\n",
    "congrat",
    "You aren't even on the channel!\r\n",
    "@[12]",
)
# quirk: reads pref_flag::brief (0), meant as no flag
_GEMOTE = _channel(
    PrefFlag.BRIEF, None, "You cannot gemote!!\r\n", "gemote", "You aren't even on the channel!\r\n", "@[10]"
)


def _hears(g: GameWorld, ch: Character, i: descriptor_data, c: _channel) -> bool:
    """Whether whoever is at i hears ch on the channel."""
    who = i.character
    if i.connected != ConnectionState.PLAYING or i is ch.desc or who is None:
        return False
    if not who.is_npc() and (has_flag(who, c.off_flag) or has_flag(who, PlayerFlag.WRITING)):
        return False
    if has_flag(room_of(g, who.in_room), RoomFlag.SOUNDPROOF):
        return False
    # a shout carries through the zone, to those awake
    return c is not _SHOUT or (room_get_zone(g, ch.in_room) is room_get_zone(g, who.in_room) and who.is_awake())


def _heard_as(g: GameWorld, ch: Character, who: Character, c: _channel, text: list[str]) -> str:
    """What `who` hears of ch on the channel, as act() takes it."""
    if g.config_info.play.enable_languages:
        # quirk: the garbling of what's said piles up, from each listener to the next
        _garble_text(g, text, who.language(ch.speaking()), ch.speaking())
        return str_format(
            "{}{} {}s{} '{}@n'{}", c.colour, _public_name(ch), c.name, _tongue(who, ch), text[0], c.colour
        )
    t = text[0]
    if c is _SHOUT and who.in_room != ch.in_room:
        return str_format("{}@WSomeone nearby {}s@W, '@w{}@W'@n{}", c.colour, c.name, t, c.colour)
    if c is _SHOUT:
        return str_format("{}@W$n@W {}s@W, '@w{}@W'@n{}", c.colour, c.name, t, c.colour)
    if ch.admlevel >= AdminLevel.IMMORTAL:
        return str_format("{}@W$n {}s@W, '@w{}@W'@n{}", c.colour, c.name, t, c.colour)
    if not ch.is_npc() and has_flag(ch, PrefFlag.HIDE) and ch is not who:
        if who.admlevel < AdminLevel.IMMORTAL:
            return str_format("{}@WAnonymous Player {}s@W, '@w{}@W'@n{}", c.colour, c.name, t, c.colour)
        return str_format(
            "{}@W{}(H) {}s@W, '@w{}@W'@n{}",
            c.colour,
            ch.display_name() if who.admlevel >= AdminLevel.IMMORTAL else ch.account_name(),
            c.name,
            t,
            c.colour,
        )
    if who.admlevel >= AdminLevel.IMMORTAL:
        return str_format("{}@W{} ($n) {}s@W, '@w{}@W'@n{}", c.colour, ch.account_name(), c.name, t, c.colour)
    return str_format("{}@W{} {}s@W, '@w{}@W'@n{}", c.colour, ch.account_name(), c.name, t, c.colour)


def _count_spam(g: GameWorld, ch: Character) -> None:
    """Three channel lines in a row freeze a mortal, who is told so with everyone else."""
    if ch.spam >= 3 and ch.admlevel < AdminLevel.IMMORTAL:
        send_to_imm(g, str_format("SPAMMING: {} has been frozen for spamming!\r\n", ch.display_name()))
        send_to_all(
            g,
            str_format(
                "@rSPAMMING@D: @C{}@w has been frozen for spamming, let that be a lesson to 'em.@n\r\n",
                ch.display_name(),
            ),
        )
        set_flag(ch, PlayerFlag.FROZEN, True)
        ch.freeze_level = 1
    elif ch.spam < 3:
        ch.spam = ch.spam + 1


class Channel(Command):
    """A line said on a channel, to everyone who hears it."""

    channel: ClassVar[_channel]

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        from dbat.commands.informative.help import add_history
        from dbat.commands.socials import do_gmote

        c = self.channel
        # to keep pets, etc from being ordered to shout
        if ch.desc is None:
            return
        if has_flag(ch, PlayerFlag.NOSHOUT):
            ch.send("{}", c.cant)
            return
        if has_flag(room_of(g, ch.in_room), RoomFlag.SOUNDPROOF):
            ch.send("The walls seem to absorb your words.\r\n")
            return
        if c is _SHOUT and ch.has_bonus(BonusTrait.MUTE):
            ch.send("You are mute and are incapable of speech.\r\n")
            return

        text = skip_spaces(argument)
        first = text[:1] or "\0"  # text[0], as a std::string gives it when empty
        if c is _GEMOTE or (c is _GOSSIP and first == "*"):
            do_gmote(g, ch, text[1:] if first in ("*", ":") else text)
            return

        # level_can_shout defined in config.c
        if ch.total_level() < g.config_info.play.level_can_shout:
            ch.send(
                "You must be at least level {:d} before you can {}.\r\n", g.config_info.play.level_can_shout, c.name
            )
            return
        if not ch.is_npc() and has_flag(ch, c.off_flag):
            ch.send("{}", c.not_on)
            return
        if not text:
            ch.send("Yes, {}, fine, {} we must, but WHAT???\r\n", c.name, c.name)
            return
        held = [delete_doubledollar(text)]

        if not ch.is_npc() and has_flag(ch, PrefFlag.NOREPEAT):
            ch.send(_ok(g))
        else:
            said = str_format("{}@WYou {}@W, '@w{}@W'{}@n\r\n", c.colour, c.name, held[0], c.colour)
            ch.send(said)
            add_history(g, ch, said, nn(c.history))

        for i in g.each_connection():
            if not _hears(g, ch, i, c):
                continue
            assert i.character is not None
            heard = _heard_as(g, ch, i.character, c, held)
            # hears() leaves only those act() sends to, so there is always a message
            sent = act(g, heard, False, ch, None, i.character, act_target(act_to.vict, even_asleep=True))
            if sent is not None:
                add_history(g, i.character, sent, nn(c.history))
        _count_spam(g, ch)


class CmdMusic(Channel):
    names = (Name("music", "musi"),)
    min_position = Position.RESTING
    min_level = 1
    channel = _MUSIC


class CmdShout(Channel):
    names = (Name("shout", "sho"),)
    min_position = Position.RESTING
    channel = _SHOUT


class CmdOoc(Channel):
    names = ("ooc",)
    min_position = Position.SLEEPING
    channel = _GOSSIP


class CmdNewbie(Channel):
    names = ("newbie",)
    min_position = Position.SLEEPING
    channel = _NEWBIE


class CmdGrats(Channel):
    names = (Name("grats", "grat"),)
    min_position = Position.SLEEPING
    channel = _GRATS


class CmdGemote(Channel):
    names = (Name("gemote", "gem"),)
    min_position = Position.SLEEPING
    channel = _GEMOTE


class CmdRespond(Command):
    names = (Name("respond", "resp"),)
    min_position = Position.RESTING
    min_level = 1

    def execute(self) -> None:
        g, ch, argument = self.g, self.ch, self.args
        if ch.is_npc():
            ch.send("As a mob, you never bothered to learn to read or write.\r\n")
            return
        board = _board_at_hand(g, ch)
        if board is None:
            ch.send("Sorry, you may only reply to messages posted on a board.\r\n")
            return
        number, _ = take_arg(argument)
        if not number:
            ch.send("Respond to what?\r\n")
            return
        if not is_digit(number[0]) or not parse_int(number):
            ch.send("You must type the number of the message you wish to reply to.\r\n")
            return
        board_respond(g, board_vnum_of(g, board), ch, parse_int(number))
