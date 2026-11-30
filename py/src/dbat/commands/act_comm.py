"""Player-level communication commands, as libs/dbat/src/commands/act.comm.cpp: say, osay, gsay, tell, reply,
whisper and ask, write, page, the channels (do_gen_comm) and respond.

Where the C++ changes the text it is given, one listener after another (the garbling of an unknown tongue, the letters
a whisper loses), the text is held in a one-item list here, so that the change piles up as it does there."""

from __future__ import annotations

from dataclasses import dataclass

from dbat.commands.command import ported
from dbat.consts import (
    ADMLVL_IMMORT,
    BONUS_MUTE,
    CON_PLAYING,
    HIST_AUCTION,
    HIST_GOSSIP,
    HIST_GRATS,
    HIST_HOLLER,
    HIST_SAY,
    HIST_SHOUT,
    HIST_TELL,
    ITEM_BOARD,
    ITEM_NOTE,
    ITEM_PEN,
    MAX_LANGUAGES,
    MAX_NOTE_LENGTH,
    MIN_LANGUAGES,
    NO_LAST_TELL,
    SCMD_ASK,
    SCMD_GEMOTE,
    SCMD_GOSSIP,
    SCMD_SHOUT,
    SCMD_WHISPER,
    SKILL_LANG_DWARVEN,
    SKILL_LANG_ELVEN,
    SKILL_LISTEN,
    WEAR_WIELD2,
    act_to,
    admin_flag,
    aff_flag,
    extra_flag,
    find_flag,
    player_flag,
    pref_flag,
    room_flag,
)
from dbat.db.boards import board_respond, board_vnum_of, write_board_message
from dbat.entities.accessors import (
    char_get_bonuses,
    char_get_desc,
    char_get_last_tell,
    char_get_master,
    char_get_rp,
    char_get_spam,
    char_get_voice,
    char_set_freeze_level,
    char_set_last_tell,
    char_set_rp,
    char_set_spam,
    char_set_voice,
    obj_get_action_description,
)
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_aff_flagged,
    char_can_see,
    char_can_see_obj,
    char_get_level,
    char_get_name,
    char_get_skill,
    char_get_speaking,
    char_get_user,
    char_in_arena,
    char_is_awake,
    char_is_npc,
    char_plr_flagged,
    char_plr_set,
    char_prf_flagged,
    char_set_speaking,
    send_to_char,
    send_to_imm,
)
from dbat.entities.iterate import char_followers, char_inventory, each_char, each_desc, room_contents, room_people
from dbat.entities.object_utils import obj_extra_set
from dbat.entities.room_utils import room_flagged, room_get_zone
from dbat.name_table import name_table
from dbat.net.messages import act, act_msgs, act_target, act_triple, send_to_all
from dbat.olc.improved_edit import send_editor_help
from dbat.structs import GameWorld, char_data, descriptor_data, obj_data
from dbat.systems.search import get_char_vis, get_obj_in_list_vis, get_player_vis, search_target
from dbat.util.args import skip_spaces, take_arg, take_word
from dbat.util.asserts import nn
from dbat.util.ctype import is_alpha, is_digit
from dbat.util.formatting import str_format
from dbat.util.rng import rand_number
from dbat.util.stringutils import AN, CAP, delete_doubledollar, parse_int, search_block, search_replace, str_eq_nocase
from dbat.vnum import room_vnum
lazy from dbat.olc.modify import string_write, text_slot

__all__ = [
    "do_gen_comm",
    "do_gsay",
    "do_languages",
    "do_osay",
    "do_page",
    "do_reply",
    "do_respond",
    "do_say",
    "do_spec_comm",
    "do_tell",
    "do_voice",
    "do_write",
]

_languages = name_table(("common", "elven", "gnomish", "dwarven", "halfling", "orc", "druid", "draconic"))


def _ok(g: GameWorld) -> str:
    return g.config_info.play.OK


def _public_name(ch: char_data) -> str:
    """How ch is named on the channels and in tells: by name if an immortal, else by account."""
    return char_get_name(ch) if ch.admlevel > 0 else char_get_user(ch)


def _tongue(listener: char_data, ch: char_data) -> str:
    """ ", in an unfamiliar tongue," unless the listener knows what ch speaks."""
    return "," if char_get_skill(listener, char_get_speaking(ch)) else ", in an unfamiliar tongue,"


def _list_languages(g: GameWorld, ch: char_data) -> None:
    a = 0
    send_to_char(g, ch, "Languages:\r\n[")
    for i in range(MIN_LANGUAGES, MAX_LANGUAGES + 1):
        if char_get_skill(ch, i):
            send_to_char(
                g,
                ch,
                "{} {}{}{}",
                "," if a != 0 else "",
                "@r" if char_get_speaking(ch) == i else "@n",
                _languages[i - MIN_LANGUAGES],
                "@n",
            )
            a += 1
    send_to_char(g, ch, "{} ]\r\n", " None!" if a == 0 else "")


def _garble_text(g: GameWorld, text: list[str], known: int, lang: int) -> None:
    """What's said, as heard by someone who doesn't know the language: every letter one of the language's."""
    if known:
        return
    letters = (
        "hprstwxyz" if lang == SKILL_LANG_DWARVEN else "aefhilnopstu" if lang == SKILL_LANG_ELVEN else "aehiopstuwxyz"
    )
    text[0] = "".join(letters[rand_number(g, 0, len(letters) - 1)] if is_alpha(c) else c for c in text[0])


@ported("do_voice")
def do_voice(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.net.accounts import save_account

    text = skip_spaces(argument)
    if char_is_npc(ch):
        return
    if char_get_bonuses(ch, BONUS_MUTE) > 0:
        send_to_char(g, ch, "You're mute. You don't need to describe your voice.\r\n")
        return
    if not text:
        send_to_char(g, ch, "What are you changing your voice description to?\r\n")
        return
    if len(text) > 75:
        send_to_char(g, ch, "Your voice description can not be longer than 75 characters.\r\n")
        return
    if "@" in text:
        send_to_char(g, ch, "You can not use colorcode in voice descriptions.\r\n")
        return
    changing = bool(char_get_voice(ch))
    if changing and char_get_rp(ch) < 1:
        send_to_char(
            g, ch, "Your voice has already been set. You will need at least 1 RPP to be able to change it.\r\n"
        )
        return
    send_to_char(g, ch, "Your voice has now been set to: {}\r\n", text)
    char_set_voice(ch, text)
    if not changing:
        return
    char_set_rp(ch, char_get_rp(ch) - 1)
    assert ch.desc is not None
    ch.desc.acct.rpp = char_get_rp(ch)
    save_account(ch.desc)
    send_to_char(g, ch, "@D(@cRPP@W: @w-1@D)@n\n\n")


@ported("do_languages")
def do_languages(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if not g.config_info.play.enable_languages:
        send_to_char(g, ch, "But everyone already understands everyone else!\r\n")
        return
    arg, _ = take_arg(argument)
    if not arg:
        _list_languages(g, ch)
        return
    known = search_block(arg, _languages, False)
    if known < 0 or MIN_LANGUAGES + known > MAX_LANGUAGES or not char_get_skill(ch, MIN_LANGUAGES + known):
        send_to_char(g, ch, "You do not know of any such language.\r\n")
        return
    char_set_speaking(ch, MIN_LANGUAGES + known)
    send_to_char(g, ch, "You now speak {}.\r\n", _languages[known])


@ported("do_osay")
def do_osay(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    argument = skip_spaces(argument)
    if char_is_npc(ch):
        return
    if not argument:
        send_to_char(g, ch, "Yes, but WHAT do you want to osay?\r\n")
        return
    mine = str_format("@WYou @D[@mOSAY@D] @W'@w{}@W'@n", argument)
    theirs = str_format(
        "@W{} @D[@mOSAY@D] @W'@w{}@W'@n",
        "Anonymous" if char_prf_flagged(g, ch, pref_flag.hide) else _public_name(ch),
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


def _addressed(g: GameWorld, ch: char_data, text: list[str]) -> char_data | None:
    """Who in the room, if anyone, ch is talking to. Later ones win."""
    from dbat.commands.informative.rp import readIntro
    from dbat.entities.character_utils import get_i_name

    to = None
    for tch in room_people(g, ch.in_room):
        if tch is ch or tch.desc is None:
            continue
        if _strip_address(text, char_get_name(tch)):
            to = tch
            continue
        if char_is_npc(tch) or char_is_npc(ch) or readIntro(ch, tch) != 1:
            continue
        if _strip_address(text, get_i_name(ch, tch)):
            to = tch
    return to


def _say_verb(text: str) -> str:
    last = text[-1]
    return "exclaim" if last == "!" else "ask" if last == "?" else "say"


@ported("do_say")
def do_say(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.commands.informative.help import add_history
    from dbat.commands.other.dragonballs import shenron_hears
    from dbat.dg.dg_triggers import speech_mtrigger, speech_wtrigger
    from dbat.entities.mob_talk import mob_talk

    text = [skip_spaces(argument)]
    if char_get_bonuses(ch, BONUS_MUTE) > 0:
        if ch.in_room is not None and ch.in_room > room_vnum(160):
            send_to_char(g, ch, "You are mute and unable to talk though.\r\n")
            return
        send_to_char(g, ch, "You are mute and unable to talk though. You will be allowed to just for MUD School.")

    if not text[0]:
        send_to_char(g, ch, "Yes, but WHAT do you want to say?\r\n")
        return

    verb = _say_verb(text[0])
    sch = _addressed(g, ch, text)
    if sch is None:
        act(g, str_format("@w$n @W{}s, '@C{}@W'@n", verb, text[0]), True, ch, None, None, act_target(act_to.room))
    else:
        act(g, str_format("@w$n @Wsays to @gyou@W, '@C{}@W'@n", text[0]), True, ch, None, sch, act_target(act_to.vict))
        act(
            g, str_format("@w$n @Wsays to @g$N@W, '@C{}@W'@n", text[0]), True, ch, None, sch, act_target(act_to.notvict)
        )

    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, _ok(g))
    else:
        said = str_format("@WYou {}, '@C{}@W'@n\r\n", verb, text[0])
        send_to_char(g, ch, said)
        add_history(g, ch, said, HIST_SAY)
        # quirk: with norepeat on, Shenron doesn't hear wishes
        if not shenron_hears(g, ch, text[0]):
            return

    # trigger check
    speech_mtrigger(g, ch, text[0])
    speech_wtrigger(g, ch, text[0])
    if not g.SHENRON or ch.in_room != g.DRAGONR:
        mob_talk(g, ch, text[0])


def _tell_group_member(
    g: GameWorld, ch: char_data, who: char_data, said: list[str], as_act: str, garbled: bool
) -> None:
    """One of ch's group hears what ch told it."""
    if not char_aff_flagged(who, aff_flag.group) or who is ch or not char_is_awake(who):
        return
    if not g.config_info.play.enable_languages:
        act(g, as_act, True, ch, None, who, act_target(act_to.vict, even_asleep=garbled))
        return
    # quirk: the garbling of what's said piles up, from each follower to the next
    if garbled and not char_is_npc(ch) and not char_is_npc(who):
        _garble_text(g, said, char_get_skill(who, char_get_speaking(ch)), char_get_speaking(ch))
    # quirk: the leader hears it in green, the followers in white
    send_to_char(
        g,
        who,
        "{}@W tells the group{} @W'{}{}@W'@n\r\n",
        char_get_name(ch) if char_can_see(g, who, ch) else "Someone",
        _tongue(who, ch),
        "" if garbled else "@G",
        said[0],
    )


@ported("do_gsay")
def do_gsay(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    argument = skip_spaces(argument)
    if not char_aff_flagged(ch, aff_flag.group):
        send_to_char(g, ch, "But you are not the member of a group!\r\n")
        return
    if char_in_arena(g, ch):
        send_to_char(g, ch, "Lol, no.\r\n")
        return
    if not argument:
        send_to_char(g, ch, "Yes, but WHAT do you want to group-say?\r\n")
        return
    master = char_get_master(g, ch)
    leader = master if master is not None else ch
    said = [argument]
    as_act = str_format("$n@W tells the group @W'@G{}@W'@n\r\n", said[0])
    _tell_group_member(g, ch, leader, said, as_act, False)
    for fol in char_followers(g, leader):
        _tell_group_member(g, ch, fol, said, as_act, True)
    if char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, _ok(g))
    else:
        send_to_char(g, ch, "@WYou tell the group, '@G{}@W'@n\r\n", argument)


def _perform_tell(g: GameWorld, ch: char_data, vict: char_data, arg: str) -> None:
    from dbat.commands.informative.help import add_history

    languages = g.config_info.play.enable_languages
    if languages:
        heard = str_format(
            "@[13]{} tells you{} '{}@[13]'@n\r\n",
            char_get_name(ch) if char_can_see(g, vict, ch) else "Someone",
            _tongue(vict, ch),
            arg,
        )
    elif char_is_npc(ch):
        heard = str_format("@Y{}@Y tells you '{}'@n\r\n", char_get_name(ch), arg)
    elif vict.admlevel < 1:
        heard = str_format("@Y{}@Y tells you '{}'@n\r\n", _public_name(ch), arg)
    else:
        heard = str_format("@Y{}({})@Y tells you '{}'@n\r\n", char_get_user(ch), char_get_name(ch), arg)
    send_to_char(g, vict, heard)
    # a mob's tell is kept in the history only when languages are on
    if languages or not char_is_npc(ch):
        add_history(g, vict, heard, HIST_TELL)

    if char_is_npc(ch) or char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, _ok(g))
    else:
        told = str_format("@YYou tell {}, '{}'@n\r\n", _public_name(vict), arg)
        if ch.admlevel < 5 and vict.admlevel < 5 and not char_is_npc(vict):
            send_to_imm(
                g, str_format("@GTELL: @C{}@G tells @c{}, @W'@w{}@W'@n", _public_name(ch), _public_name(vict), arg)
            )
        send_to_char(g, ch, told)
        add_history(g, ch, told, HIST_TELL)

    if not char_is_npc(vict) and not char_is_npc(ch):
        char_set_last_tell(g, vict, ch.idnum)


def _is_tell_ok(g: GameWorld, ch: char_data, vict: char_data) -> bool:
    """Whether ch may tell vict something, saying why not."""
    mortal, to_mortal, player = ch.admlevel < 1, vict.admlevel < 1, not char_is_npc(ch)
    asleep_too = act_target(act_to.actor, even_asleep=True)
    if ch is vict:
        send_to_char(g, ch, "You try to tell yourself something.\r\n")
    elif player and char_get_level(ch) < 3 and to_mortal:
        send_to_char(g, ch, "You need to be level 3 or higher to send or receive tells")
    elif player and char_prf_flagged(g, ch, pref_flag.afk) and mortal:
        send_to_char(g, ch, "You can't send tells when AFK.\r\n")
    elif player and char_prf_flagged(g, vict, pref_flag.afk):
        if not mortal:  # an immortal reaches them anyway
            return True
        send_to_char(g, ch, "They are AFK right now, try later.\r\n")
    elif not char_is_npc(vict) and char_get_level(vict) < 3 and mortal:
        send_to_char(g, ch, "They need to be level 3 or higher to send or receive tells")
    elif player and char_prf_flagged(g, ch, pref_flag.notell) and to_mortal:
        send_to_char(g, ch, "You can't tell other people while you have notell on.\r\n")
    elif room_flagged(g, ch.in_room, room_flag.soundproof) and to_mortal:
        send_to_char(g, ch, "The walls seem to absorb your words.\r\n")
    elif char_is_npc(vict):
        send_to_char(g, ch, "You can't send tells to mobs.\r\n")
    elif vict.desc is None:  # linkless
        act(g, "$E's linkless at the moment.", False, ch, None, vict, asleep_too)
    elif char_plr_flagged(vict, player_flag.writing):
        act(g, "$E's writing a message right now; try again later.", False, ch, None, vict, asleep_too)
    elif (mortal and char_prf_flagged(g, vict, pref_flag.notell)) or room_flagged(
        g, vict.in_room, room_flag.soundproof
    ):
        act(g, "$E can't hear you.", False, ch, None, vict, asleep_too)
    else:
        return True
    return False


def _until_nul(s: str) -> str:
    return s.split("\0", 1)[0]


def _player_by_account(g: GameWorld, name: str) -> char_data | None:
    """The player playing whose account is `name`, or has it in it, or an immortal whose name does; the first
    found."""

    def matches(k: descriptor_data) -> bool:
        c = k.character
        if k.connected != CON_PLAYING or c is None or char_is_npc(c) or not k.acct.user:
            return False
        return (
            str_eq_nocase(k.acct.user, name)
            or _until_nul(name) in _until_nul(k.acct.user)
            or ((str_eq_nocase(char_get_name(c), name) or name in char_get_name(c)) and c.admlevel > 0)
        )

    d = next((k for k in each_desc(g) if matches(k)), None)
    return d.character if d is not None else None


@ported("do_tell")
def do_tell(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    """Yes, do_tell probably could be combined with whisper and ask, but called frequently, and should IMHO be kept
    as tight as possible."""
    who, rest = take_word(argument)
    what = skip_spaces(rest)
    if not who or not what:
        send_to_char(g, ch, "Who do you wish to tell what??\r\n")
        return
    if not char_is_npc(ch):
        who = CAP(who)
        vict = _player_by_account(g, who)
        if vict is None:
            send_to_char(g, ch, "No user around with that name.")
            return
    else:
        vict = get_player_vis(g, ch, search_target(who), find_flag.char_world)
        if vict is None:
            send_to_char(g, ch, g.config_info.play.NOPERSON)
            return
    if _is_tell_ok(g, ch, vict):
        _perform_tell(g, ch, vict, what)


@ported("do_reply")
def do_reply(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        return
    if room_flagged(g, ch.in_room, room_flag.hbtc):
        send_to_char(g, ch, "This is a different dimension!\r\n")
        return
    if room_flagged(g, ch.in_room, room_flag.past):
        send_to_char(g, ch, "This is the past, you can't send tells!\r\n")
        return
    text = skip_spaces(argument)
    if char_get_last_tell(g, ch) == NO_LAST_TELL:
        send_to_char(g, ch, "You have nobody to reply to!\r\n")
        return
    if not text:
        send_to_char(g, ch, "What is your reply?\r\n")
        return
    # Found by idnum, so a reply reaches someone who has logged out and back in
    last = char_get_last_tell(g, ch)
    tch = next((c for c in each_char(g) if not char_is_npc(c) and c.idnum == last), None)
    if tch is None:
        send_to_char(g, ch, "They are no longer playing.\r\n")
    elif _is_tell_ok(g, ch, tch):
        _perform_tell(g, ch, tch, text)


@dataclass(frozen=True, slots=True)
class _quiet_talk:
    subcmd: int
    sing: str
    plur: str
    others: str


_QUIET_TALKS = (
    _quiet_talk(SCMD_WHISPER, "whisper to", "whispers to", "$n whispers something to $N."),
    _quiet_talk(SCMD_ASK, "ask", "asks", "$n asks $N a question."),
    _quiet_talk(-1, "oops", "oopses", "$n is tongue-tied trying to speak with $N."),
)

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


def _handle_whisper(g: GameWorld, buf: list[str], ch: char_data, vict: char_data) -> None:
    for tch in room_people(g, ch.in_room):
        if char_is_npc(tch) or tch is ch or tch is vict or not char_get_skill(tch, SKILL_LISTEN):
            continue
        skill = char_get_skill(tch, SKILL_LISTEN)
        roll1 = rand_number(g, 10, 30)
        roll = rand_number(g, roll1, 110)
        heard = next((i for i, (short_by, _) in enumerate(_HEARINGS) if skill + short_by >= roll), None)
        if heard is None:
            send_to_char(g, tch, "@WYou were unable to overhear anything that was whispered.@n\r\n")
            continue
        if heard == 0:
            send_to_char(g, tch, "@WYou overhear everything whispered, @W'@m{}@W'@n\r\n", _overhear(g, buf, 3))
        else:
            send_to_char(
                g,
                tch,
                "@WYou overhear {} what is whispered, @W'@m{}@W'@n\r\n",
                _HEARINGS[heard][1],
                _overhear(g, buf, 3 - heard),
            )


@ported("do_spec_comm")
def do_spec_comm(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_get_bonuses(ch, BONUS_MUTE) > 0:
        send_to_char(g, ch, "You are mute and unable to talk though.\r\n")
        return
    how = next(t for t in _QUIET_TALKS if t.subcmd in (subcmd, -1) or t.subcmd < 0)
    who, rest = take_word(argument)
    what = [skip_spaces(rest)]
    if not who or not what[0]:
        send_to_char(g, ch, "Whom do you want to {}.. and what??\r\n", how.sing)
        return
    vict = get_char_vis(g, ch, search_target(who), find_flag.char_room)
    if vict is None:
        send_to_char(g, ch, g.config_info.play.NOPERSON)
        return
    if vict is ch:
        send_to_char(g, ch, "You can't get your mouth close enough to your ear...\r\n")
        return
    if g.config_info.play.enable_languages:
        garbled = [what[0]]
        _garble_text(g, garbled, char_get_skill(vict, char_get_speaking(ch)), char_get_speaking(ch))
        heard = str_format("$n {} you{} '{}'", how.plur, _tongue(vict, ch), garbled[0])
    else:
        heard = str_format("@c$n @W{} you '@m{}@W'@n", how.plur, what[0])
    act(g, heard, False, ch, None, vict, act_target(act_to.vict))

    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, _ok(g))
    else:
        act(
            g,
            str_format("@WYou {} @C$N@W, '@m{}@W'@n\r\n", how.sing, what[0]),
            True,
            ch,
            None,
            vict,
            act_target(act_to.actor),
        )
    act(g, how.others, False, ch, None, vict, act_target(act_to.notvict))
    if subcmd == SCMD_WHISPER:
        _handle_whisper(g, what, ch, vict)


def _board_at_hand(g: GameWorld, ch: char_data) -> obj_data | None:
    board = next((o for o in char_inventory(g, ch) if o.type_flag == ITEM_BOARD), None)
    if board is not None:
        return board
    return next((o for o in room_contents(g, ch.in_room) if o.type_flag == ITEM_BOARD), None)


def _writing_things(
    g: GameWorld, ch: char_data, papername: search_target, penname: search_target
) -> tuple[obj_data, obj_data] | None:
    """The paper and pen for write, from what was named and what's held; None if they can't be found, having said
    why. (The names are the C++'s, by reference: what the searches leave of them is what the messages show.)"""
    if penname.name:  # both named
        paper = get_obj_in_list_vis(g, ch, papername, ch.carrying)
        if paper is None:
            send_to_char(g, ch, "You have no {}.\r\n", papername.name)
            return None
        pen = get_obj_in_list_vis(g, ch, penname, ch.carrying)
        if pen is None:
            send_to_char(g, ch, "You have no {}.\r\n", penname.name)
            return None
        return paper, pen
    # one named, the other held
    paper = get_obj_in_list_vis(g, ch, papername, ch.carrying)
    if paper is None:
        send_to_char(g, ch, "There is no {} in your inventory.\r\n", papername.name)
        return None
    named_pen = paper.type_flag == ITEM_PEN
    if not named_pen and paper.type_flag != ITEM_NOTE:
        send_to_char(g, ch, "That thing has nothing to do with writing.\r\n")
        return None
    held = ch.equipment[WEAR_WIELD2]
    if held is None:
        send_to_char(g, ch, "You can't write with {} {} alone.\r\n", AN(papername.name), papername.name)
        return None
    if not char_can_see_obj(g, ch, held):
        send_to_char(g, ch, "The stuff in your hand is invisible!  Yeech!!\r\n")
        return None
    return (held, paper) if named_pen else (paper, held)


@ported("do_write")
def do_write(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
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
        send_to_char(g, ch, "write on [what] with [what pen?]\r\n")
        return
    found = _writing_things(g, ch, search_target(papername), search_target(penname))
    if found is None:
        return
    paper, pen = found
    if pen.type_flag != ITEM_PEN:
        act(g, "$p is no good for writing with.", False, ch, pen, None, act_target(act_to.actor))
        return
    if paper.type_flag != ITEM_NOTE:
        act(g, "You can't write on $p.", False, ch, paper, None, act_target(act_to.actor))
        return
    # Something on it, display it as that's in input buffer.
    if obj_get_action_description(paper):
        send_to_char(g, ch, "There's something written on it already:\r\n")
        send_to_char(g, ch, "{}", obj_get_action_description(paper))
    act(g, "$n begins to jot down a note.", True, ch, None, None, act_target(act_to.room))
    obj_extra_set(paper, extra_flag.unique_save, True)
    send_editor_help(g, nn(char_get_desc(ch)))
    string_write(nn(char_get_desc(ch)), text_slot(paper, "action_description"), MAX_NOTE_LENGTH, 0)


@ported("do_page")
def do_page(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    arg, rest = take_word(argument)
    buf2 = skip_spaces(rest)
    if char_is_npc(ch):
        send_to_char(g, ch, "Monsters can't page.. go away.\r\n")
        return
    if not arg:
        send_to_char(g, ch, "Whom do you wish to page?\r\n")
        return
    buf = str_format("\007\007*$n* {}", buf2)
    if str_eq_nocase(arg, "all"):
        if not char_adm_flagged(ch, admin_flag.tellall):
            send_to_char(g, ch, "You will never be godly enough to do that!\r\n")
            return
        for d in each_desc(g):
            if d.connected == CON_PLAYING and d.character is not None:
                act(g, buf, False, ch, None, d.character, act_target(act_to.vict))
        return
    vict = get_char_vis(g, ch, search_target(arg), find_flag.char_world)
    if vict is None:
        send_to_char(g, ch, "There is no such person in the game!\r\n")
        return
    act(g, buf, False, ch, None, vict, act_target(act_to.vict))
    if char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, _ok(g))
    else:
        act(g, buf, False, ch, None, vict, act_target(act_to.actor))


# ---- generalized communication func, originally by Fred C. Merkel (Torg) ----------------------------------------


@dataclass(frozen=True, slots=True)
class _channel:
    """A channel, by its subcommand: the preference that keeps it from being heard, its history, the messages for
    one who can't use it, its name and for one not on it, and its colour."""

    off_flag: pref_flag
    history: int
    cant: str
    name: str
    not_on: str
    colour: str


_CHANNELS = (
    _channel(
        pref_flag.nomusic,
        HIST_HOLLER,
        "You cannot music!!\r\n",
        "@D[@mMUSIC@D]",
        "You aren't even on the channel!\r\n",
        "@[10]",
    ),
    _channel(
        pref_flag.deaf, HIST_SHOUT, "You cannot shout!!\r\n", "shout", "Turn off your noshout flag first!\r\n", "@[9]"
    ),
    _channel(
        pref_flag.nogoss,
        HIST_GOSSIP,
        "You cannot ooc!!\r\n",
        "@D[@BOOC@D]",
        "You aren't even on the channel!\r\n",
        "@[10]",
    ),
    _channel(
        pref_flag.noauct,
        HIST_AUCTION,
        "You cannot newbie!!\r\n",
        "newbie",
        "You aren't even on the channel!\r\n",
        "@[11]",
    ),
    _channel(
        pref_flag.nogratz,
        HIST_GRATS,
        "You cannot congratulate!\r\n",
        "congrat",
        "You aren't even on the channel!\r\n",
        "@[12]",
    ),
    # quirk: reads pref_flag::brief (0), meant as no flag
    _channel(pref_flag.brief, -1, "You cannot gemote!!\r\n", "gemote", "You aren't even on the channel!\r\n", "@[10]"),
)


def _hears(g: GameWorld, ch: char_data, i: descriptor_data, subcmd: int) -> bool:
    """Whether whoever is at i hears ch on the channel."""
    who = i.character
    if i.connected != CON_PLAYING or i is ch.desc or who is None:
        return False
    if not char_is_npc(who) and (
        char_prf_flagged(g, who, _CHANNELS[subcmd].off_flag) or char_plr_flagged(who, player_flag.writing)
    ):
        return False
    if room_flagged(g, who.in_room, room_flag.soundproof):
        return False
    # a shout carries through the zone, to those awake
    return subcmd != SCMD_SHOUT or (
        room_get_zone(g, ch.in_room) is room_get_zone(g, who.in_room) and char_is_awake(who)
    )


def _heard_as(g: GameWorld, ch: char_data, who: char_data, subcmd: int, text: list[str]) -> str:
    """What `who` hears of ch on the channel, as act() takes it."""
    c = _CHANNELS[subcmd]
    if g.config_info.play.enable_languages:
        # quirk: the garbling of what's said piles up, from each listener to the next
        _garble_text(g, text, char_get_skill(who, char_get_speaking(ch)), char_get_speaking(ch))
        return str_format(
            "{}{} {}s{} '{}@n'{}", c.colour, _public_name(ch), c.name, _tongue(who, ch), text[0], c.colour
        )
    t = text[0]
    if subcmd == SCMD_SHOUT and who.in_room != ch.in_room:
        return str_format("{}@WSomeone nearby {}s@W, '@w{}@W'@n{}", c.colour, c.name, t, c.colour)
    if subcmd == SCMD_SHOUT:
        return str_format("{}@W$n@W {}s@W, '@w{}@W'@n{}", c.colour, c.name, t, c.colour)
    if ch.admlevel > 0:
        return str_format("{}@W$n {}s@W, '@w{}@W'@n{}", c.colour, c.name, t, c.colour)
    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.hide) and ch is not who:
        if who.admlevel < ADMLVL_IMMORT:
            return str_format("{}@WAnonymous Player {}s@W, '@w{}@W'@n{}", c.colour, c.name, t, c.colour)
        return str_format(
            "{}@W{}(H) {}s@W, '@w{}@W'@n{}",
            c.colour,
            char_get_name(ch) if who.admlevel > 0 else char_get_user(ch),
            c.name,
            t,
            c.colour,
        )
    if who.admlevel > 0:
        return str_format("{}@W{} ($n) {}s@W, '@w{}@W'@n{}", c.colour, char_get_user(ch), c.name, t, c.colour)
    return str_format("{}@W{} {}s@W, '@w{}@W'@n{}", c.colour, char_get_user(ch), c.name, t, c.colour)


def _count_spam(g: GameWorld, ch: char_data) -> None:
    """Three channel lines in a row freeze a mortal, who is told so with everyone else."""
    if char_get_spam(ch) >= 3 and ch.admlevel < 1:
        send_to_imm(g, str_format("SPAMMING: {} has been frozen for spamming!\r\n", char_get_name(ch)))
        send_to_all(
            g,
            str_format(
                "@rSPAMMING@D: @C{}@w has been frozen for spamming, let that be a lesson to 'em.@n\r\n",
                char_get_name(ch),
            ),
        )
        char_plr_set(ch, player_flag.frozen, True)
        char_set_freeze_level(g, ch, 1)
    elif char_get_spam(ch) < 3:
        char_set_spam(ch, char_get_spam(ch) + 1)


@ported("do_gen_comm")
def do_gen_comm(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.commands.act_social import do_gmote
    from dbat.commands.informative.help import add_history

    # to keep pets, etc from being ordered to shout
    if ch.desc is None:
        return
    if char_plr_flagged(ch, player_flag.noshout):
        send_to_char(g, ch, "{}", _CHANNELS[subcmd].cant)
        return
    if room_flagged(g, ch.in_room, room_flag.soundproof):
        send_to_char(g, ch, "The walls seem to absorb your words.\r\n")
        return
    if subcmd == SCMD_SHOUT and char_get_bonuses(ch, BONUS_MUTE) > 0:
        send_to_char(g, ch, "You are mute and are incapable of speech.\r\n")
        return

    text = skip_spaces(argument)
    first = text[:1] or "\0"  # text[0], as a std::string gives it when empty
    if subcmd == SCMD_GOSSIP and first == "*":
        subcmd = SCMD_GEMOTE
    if subcmd == SCMD_GEMOTE:
        do_gmote(g, ch, text[1:] if first in ("*", ":") else text, 0, 1)
        return

    c = _CHANNELS[subcmd]
    # level_can_shout defined in config.c
    if char_get_level(ch) < g.config_info.play.level_can_shout:
        send_to_char(
            g, ch, "You must be at least level {:d} before you can {}.\r\n", g.config_info.play.level_can_shout, c.name
        )
        return
    if not char_is_npc(ch) and char_prf_flagged(g, ch, c.off_flag):
        send_to_char(g, ch, "{}", c.not_on)
        return
    if not text:
        send_to_char(g, ch, "Yes, {}, fine, {} we must, but WHAT???\r\n", c.name, c.name)
        return
    held = [delete_doubledollar(text)]

    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.norepeat):
        send_to_char(g, ch, _ok(g))
    else:
        said = str_format("{}@WYou {}@W, '@w{}@W'{}@n\r\n", c.colour, c.name, held[0], c.colour)
        send_to_char(g, ch, said)
        add_history(g, ch, said, c.history)

    for i in each_desc(g):
        if not _hears(g, ch, i, subcmd):
            continue
        assert i.character is not None
        heard = _heard_as(g, ch, i.character, subcmd, held)
        # hears() leaves only those act() sends to, so there is always a message
        sent = act(g, heard, False, ch, None, i.character, act_target(act_to.vict, even_asleep=True))
        if sent is not None:
            add_history(g, i.character, sent, c.history)
    _count_spam(g, ch)


@ported("do_respond")
def do_respond(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    if char_is_npc(ch):
        send_to_char(g, ch, "As a mob, you never bothered to learn to read or write.\r\n")
        return
    board = _board_at_hand(g, ch)
    if board is None:
        send_to_char(g, ch, "Sorry, you may only reply to messages posted on a board.\r\n")
        return
    number, _ = take_arg(argument)
    if not number:
        send_to_char(g, ch, "Respond to what?\r\n")
        return
    if not is_digit(number[0]) or not parse_int(number):
        send_to_char(g, ch, "You must type the number of the message you wish to reply to.\r\n")
        return
    board_respond(g, board_vnum_of(g, board), ch, parse_int(number))
