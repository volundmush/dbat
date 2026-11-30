"""Mudmail, as libs/dbat/src/db/mail.cpp: storing and reading letters (which etc/plrmail keeps, dbat.db.etc.mail_file)
and the postmaster who sells the stamps and hands the letters over. Writing a letter opens the text editor, which is
P6's."""

from __future__ import annotations

from dbat.consts import (
    ADMLVL_IMMORT,
    ITEM_NOTE,
    MAIL_FILE,
    MATERIAL_PAPER,
    MAX_MAIL_SIZE,
    MIN_MAIL_LEVEL,
    STAMP_PRICE,
    VAL_NOTE_HEALTH,
    VAL_NOTE_MAXHEALTH,
    act_to,
    admin_flag,
    extra_flag,
    pindex_flag,
    player_flag,
    wear_flag,
)
from dbat.db.etc.mail_file import has_mail, save_mail_file
from dbat.db.players.index import get_id_by_name, get_ptable_by_name, player_name_or
from dbat.entities.accessors import (
    char_get_admlevel,
    char_get_desc,
    char_get_gold,
    char_get_idnum,
    char_set_gold,
    obj_get_action_description,
    obj_set_action_description,
    obj_set_cost,
    obj_set_cost_per_day,
    obj_set_description,
    obj_set_item_number,
    obj_set_name,
    obj_set_short_description,
    obj_set_type_flag,
    obj_set_value,
    obj_set_weight,
)
from dbat.entities.character_utils import (
    char_adm_flagged,
    char_get_level,
    char_get_name,
    char_is_npc,
    char_plr_set,
    send_to_char,
)
from dbat.entities.characters import desc_is_playing
from dbat.entities.extract import extract_obj
from dbat.entities.game_world import game_now
from dbat.entities.iterate import each_desc
from dbat.entities.object_utils import obj_extra_set, obj_wear_set
from dbat.entities.objects import add_unique_id, create_obj
from dbat.entities.relocate import obj_to_char
from dbat.net.messages import act, act_target
from dbat.structs import GameWorld, char_data, flag_set, mail_letter
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP, asctime_text
lazy from dbat.olc.modify import string_write, text_slot

__all__ = ["notify_if_playing", "postmaster", "store_mail"]


def _mail_recip_ok(g: GameWorld, name: str) -> bool:
    player_i = get_ptable_by_name(g, name)
    return player_i >= 0 and not g.player_table[player_i].flags.test(pindex_flag.deleted)


def _commit_mail(g: GameWorld) -> None:
    """Writes the letters to the mail file, or disables mail if it can't."""
    if not save_mail_file(g):
        mud_log(str_format("SYSERR: Mail system disabled! Unable to write mail file '{}'.", MAIL_FILE))
        g.no_mail = True


def store_mail(g: GameWorld, to: int, from_: int, message: str) -> None:
    """A letter from the player of idnum from_ (or -1337, the auctioneer) to the player of idnum to."""
    if (from_ < 0 and from_ != -1337) or to < 0 or not message:
        mud_log(str_format("SYSERR: Mail system -- non-fatal error #5. (from == {:d}, to == {:d})", from_, to))
        return
    g.mail.append(mail_letter(to=to, from_=from_, time=game_now(g), text=message))
    _commit_mail(g)


def _read_delete(g: GameWorld, recipient: int) -> str:
    """The first letter waiting for a player, as it reads, which is then discarded."""
    if recipient < 0:
        mud_log(str_format("SYSERR: Mail system -- non-fatal error #6. (recipient: {:d})", recipient))
        return ""
    at = next((n for n, m in enumerate(g.mail) if m.to == recipient), None)
    if at is None:
        mud_log("SYSERR: Mail system -- post office spec_proc error?  Error #7. (invalid character in index)")
        return ""
    m = g.mail.pop(at)

    stamp = asctime_text(m.time)

    def name_of(id_: int, otherwise: str) -> str:
        """a player's name capitalised, or what to call them if they're gone"""
        return CAP(player_name_or(g, id_, otherwise))

    from_ = name_of(m.from_, "Unknown") if m.from_ != -1337 else "Auctioneer"
    to = name_of(recipient, "Unknown")

    buf = str_format(
        " @D* * * * @CGalactic Mail System @D* * * *\r\n@cDate@D:@w {}\r\n  @cTo@D:@G {}\r\n@cFrom@D:@R {}\r\n\r\n"
        "@w{}@n",
        stamp, to, from_, m.text)  # fmt: skip
    _commit_mail(g)
    return buf


# Below is the spec_proc for a postmaster using the above routines. Written by Jeremy Elson (jelson@circlemud.org)


def _cmd_is(g: GameWorld, cmd: int, name: str) -> bool:
    """The C++'s CMD_IS()."""
    return g.complete_cmd_info[cmd].command == name


def postmaster(g: GameWorld, ch: char_data, me: object, cmd: int, argument: str) -> bool:
    if char_get_desc(ch) is None or char_is_npc(ch):
        return False  # so mobs don't get caught here
    if not (_cmd_is(g, cmd, "mail") or _cmd_is(g, cmd, "check") or _cmd_is(g, cmd, "receive")):
        return False
    if g.no_mail:
        send_to_char(g, ch, "Sorry, the mail system is having technical difficulties.\r\n")
        return False

    mailman = me
    assert isinstance(mailman, char_data)
    if _cmd_is(g, cmd, "mail"):
        _postmaster_send_mail(g, ch, mailman, cmd, argument)
        return True
    if _cmd_is(g, cmd, "check"):
        _postmaster_check_mail(g, ch, mailman, cmd, argument)
        return True
    _postmaster_receive_mail(g, ch, mailman, cmd, argument)
    return True


def _postmaster_send_mail(g: GameWorld, ch: char_data, mailman: char_data, cmd: int, arg: str) -> None:
    if char_get_level(ch) < MIN_MAIL_LEVEL and char_get_admlevel(ch) < ADMLVL_IMMORT:
        buf = str_format("$n tells you, 'Sorry, you have to be level {:d} to send mail!'", MIN_MAIL_LEVEL)
        act(g, buf, False, mailman, None, ch, act_target(act_to.vict))
        return
    name, _ = take_arg(arg)

    if not name:  # you'll get no argument from me!
        act(g, "$n tells you, 'You need to specify an addressee!'", False, mailman, None, ch, act_target(act_to.vict))
        return
    if char_get_gold(ch) < STAMP_PRICE and not char_adm_flagged(ch, admin_flag.money):
        buf = str_format(
            "$n tells you, 'A stamp costs {:d} zenni.'\r\n$n tells you, '...which I see you can't afford.'", STAMP_PRICE
        )
        act(g, buf, False, mailman, None, ch, act_target(act_to.vict))
        return
    recipient = get_id_by_name(g, name)
    if recipient < 0 or not _mail_recip_ok(g, name):
        act(g, "$n tells you, 'No one by that name is registered here!'", False, mailman, None, ch,
            act_target(act_to.vict))  # fmt: skip
        return
    act(g, "$n starts to write some mail.", True, ch, None, None, act_target(act_to.room))
    buf = str_format(
        "$n tells you, 'I'll take {:d} zenni for the stamp.'\r\n$n tells you, 'Write your message. (/s saves /h for "
        "help).'",
        STAMP_PRICE)  # fmt: skip
    act(g, buf, False, mailman, None, ch, act_target(act_to.vict))
    act(g, "@C$n@w starts writing a letter.@n", True, ch, None, None, act_target(act_to.room))
    char_set_gold(ch, char_get_gold(ch) - STAMP_PRICE)
    char_plr_set(ch, player_flag.mailing, True)  # string_write() sets writing.

    # Start writing!
    d = nn(char_get_desc(ch))
    d.draft = ""
    string_write(d, text_slot(d, "draft"), MAX_MAIL_SIZE, recipient)


def _postmaster_check_mail(g: GameWorld, ch: char_data, mailman: char_data, cmd: int, arg: str) -> None:
    if has_mail(g, char_get_idnum(ch)):
        act(g, "$n tells you, 'You have mail waiting.'", False, mailman, None, ch, act_target(act_to.vict))
    else:
        act(g, "$n tells you, 'Sorry, you don't have any mail waiting.'", False, mailman, None, ch,
            act_target(act_to.vict))  # fmt: skip


def _postmaster_receive_mail(g: GameWorld, ch: char_data, mailman: char_data | None, cmd: int, arg: str) -> None:
    if not has_mail(g, char_get_idnum(ch)) and mailman is not None:
        act(g, "$n tells you, 'Sorry, you don't have any mail waiting.'", False, mailman, None, ch,
            act_target(act_to.vict))  # fmt: skip
        return
    while has_mail(g, char_get_idnum(ch)):
        obj = create_obj(g)
        obj_set_item_number(obj, None)

        obj_set_type_flag(obj, ITEM_NOTE)
        obj.wear_flags = flag_set(wear_flag)
        obj_wear_set(obj, wear_flag.take, True)
        obj_wear_set(obj, wear_flag.hold, True)
        obj_set_weight(obj, 1)
        obj_set_cost(obj, 30)
        obj_set_cost_per_day(obj, 10)
        obj_set_action_description(obj, _read_delete(g, char_get_idnum(ch)))
        obj_set_short_description(obj, "@WA piece of mail@n")
        obj_set_description(obj, "@WSomeone has left a piece of mail here@n")
        obj_set_name(obj, "mail paper letter")
        obj_extra_set(obj, extra_flag.unique_save, True)
        add_unique_id(g, obj)
        obj_set_value(obj, 7, MATERIAL_PAPER)
        obj_set_value(obj, VAL_NOTE_HEALTH, 100)
        obj_set_value(obj, VAL_NOTE_MAXHEALTH, 100)

        if not obj_get_action_description(obj):
            obj_set_action_description(obj, "Mail system error - please report.  Error #11.\r\n")

        # so it saves
        obj_extra_set(obj, extra_flag.unique_save, True)

        if desc_is_playing(nn(char_get_desc(ch))) and mailman is not None:
            obj_to_char(g, obj, ch)
            act(g, "$n gives you a piece of mail.", False, mailman, None, ch, act_target(act_to.vict))
            act(g, "$N gives $n a piece of mail.", False, ch, None, mailman, act_target(act_to.room))
        else:
            extract_obj(g, obj)


def notify_if_playing(g: GameWorld, from_: char_data, recipient_id: int) -> None:
    for d in each_desc(g):
        if (
            desc_is_playing(d)
            and char_get_idnum(nn(d.character)) == recipient_id
            and has_mail(g, char_get_idnum(nn(d.character)))
        ):
            send_to_char(g, nn(d.character), "\r\n\007\007\007@G@lYou have new mudmail from {}.@n\r\n",
                         char_get_name(from_))  # fmt: skip
