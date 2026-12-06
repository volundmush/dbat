"""Mudmail, as libs/dbat/src/db/mail.cpp: storing and reading letters (which etc/plrmail keeps, dbat.storage.etc)
and the postmaster who sells the stamps and hands the letters over. Writing a letter opens the text editor, which is
P6's."""

from __future__ import annotations

from dbat.commands.base import Match, cmd_is
from dbat.consts import (
    MAIL_FILE,
    MAX_MAIL_SIZE,
    MIN_MAIL_LEVEL,
    STAMP_PRICE,
    VAL_NOTE_HEALTH,
    VAL_NOTE_MAXHEALTH,
    AdminFlag,
    AdminLevel,
    ExtraFlag,
    ItemType,
    Material,
    PindexFlag,
    PlayerFlag,
    StringAdd,
    WearFlag,
    act_to,
)
from dbat.entities import Character
from dbat.entities.characters import desc_is_playing
from dbat.entities.flags import has_flag, set_flag
from dbat.net.messages import act, act_target
from dbat.net.output import write_to_output
from dbat.structs import GameWorld, mail_letter
from dbat.util.args import take_arg
from dbat.util.asserts import nn
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP, asctime_text
lazy from dbat.net.session import GameSession
lazy from dbat.olc.text_editor import TextEditor, TextSlot
lazy from dbat.storage.etc import save_mail

__all__ = ["notify_if_playing", "postmaster", "store_mail"]


def _mail_recip_ok(g: GameWorld, name: str) -> bool:
    player_i = g.player_index(name)
    return player_i >= 0 and PindexFlag.DELETED not in g.player_table[player_i].flags


def _commit_mail(g: GameWorld) -> None:
    """Writes the letters to the mail file, or disables mail if it can't."""
    if not save_mail(g):
        mud_log(str_format("SYSERR: Mail system disabled! Unable to write mail file '{}'.", MAIL_FILE))
        g.no_mail = True


def store_mail(g: GameWorld, to: int, from_: int, message: str) -> None:
    """A letter from the player of idnum from_ (or -1337, the auctioneer) to the player of idnum to."""
    if (from_ < 0 and from_ != -1337) or to < 0 or not message:
        mud_log(str_format("SYSERR: Mail system -- non-fatal error #5. (from == {:d}, to == {:d})", from_, to))
        return
    g.mail.append(mail_letter(to=to, from_=from_, time=g.now(), text=message))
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
        return CAP(g.player_name_or(id_, otherwise))

    from_ = name_of(m.from_, "Unknown") if m.from_ != -1337 else "Auctioneer"
    to = name_of(recipient, "Unknown")

    buf = str_format(
        " @D* * * * @CGalactic Mail System @D* * * *\r\n@cDate@D:@w {}\r\n  @cTo@D:@G {}\r\n@cFrom@D:@R {}\r\n\r\n"
        "@w{}@n",
        stamp, to, from_, m.text)  # fmt: skip
    _commit_mail(g)
    return buf


# Below is the spec_proc for a postmaster using the above routines. Written by Jeremy Elson (jelson@circlemud.org)


def postmaster(ch: Character, me: object, cmd: Match | None, argument: str) -> bool:
    g = ch.world
    if ch.desc is None or ch.is_npc():
        return False  # so mobs don't get caught here
    if not (cmd_is(cmd, "mail") or cmd_is(cmd, "check") or cmd_is(cmd, "receive")):
        return False
    if g.no_mail:
        ch.send("Sorry, the mail system is having technical difficulties.\r\n")
        return False

    mailman = me
    assert isinstance(mailman, Character)
    if cmd_is(cmd, "mail"):
        _postmaster_send_mail(ch, mailman, cmd, argument)
        return True
    if cmd_is(cmd, "check"):
        _postmaster_check_mail(ch, mailman, cmd, argument)
        return True
    _postmaster_receive_mail(ch, mailman, cmd, argument)
    return True


def _postmaster_send_mail(ch: Character, mailman: Character, cmd: Match | None, arg: str) -> None:
    g = ch.world
    if ch.total_level() < MIN_MAIL_LEVEL and ch.admlevel < AdminLevel.IMMORTAL:
        buf = str_format("$n tells you, 'Sorry, you have to be level {:d} to send mail!'", MIN_MAIL_LEVEL)
        act(buf, False, mailman, None, ch, act_target(act_to.vict))
        return
    name, _ = take_arg(arg)

    if not name:  # you'll get no argument from me!
        act("$n tells you, 'You need to specify an addressee!'", False, mailman, None, ch, act_target(act_to.vict))
        return
    if ch.gold < STAMP_PRICE and not has_flag(ch, AdminFlag.MONEY):
        buf = str_format(
            "$n tells you, 'A stamp costs {:d} zenni.'\r\n$n tells you, '...which I see you can't afford.'", STAMP_PRICE
        )
        act(buf, False, mailman, None, ch, act_target(act_to.vict))
        return
    recipient = g.player_id(name)
    if recipient < 0 or not _mail_recip_ok(g, name):
        act("$n tells you, 'No one by that name is registered here!'", False, mailman, None, ch,
            act_target(act_to.vict))  # fmt: skip
        return
    act("$n starts to write some mail.", True, ch, None, None, act_target(act_to.room))
    buf = str_format(
        "$n tells you, 'I'll take {:d} zenni for the stamp.'\r\n$n tells you, 'Write your message. (/s saves /h for "
        "help).'",
        STAMP_PRICE)  # fmt: skip
    act(buf, False, mailman, None, ch, act_target(act_to.vict))
    act("@C$n@w starts writing a letter.@n", True, ch, None, None, act_target(act_to.room))
    ch.gold = ch.gold - STAMP_PRICE
    set_flag(ch, PlayerFlag.MAILING, True)  # string_write() sets writing.

    # Start writing!
    d = nn(ch.desc)
    d.draft = ""
    TextEditor.open(d, TextSlot(d, "draft"), MAX_MAIL_SIZE, restores=False,
                    done=lambda action: _letter_written(d, recipient, action))  # fmt: skip


def _letter_written(d: GameSession, recipient: int, action: StringAdd) -> None:
    """The letter finished: sent to recipient when saved"""
    g = d.world
    ch = nn(d.character)
    if action == StringAdd.SAVE:
        store_mail(g, recipient, ch.idnum, d.draft)
        write_to_output(d, "Message sent!\r\n")
        notify_if_playing(ch, recipient)
    else:
        write_to_output(d, "Mail aborted.\r\n")
    d.draft = ""  # store_mail() keeps its own copy


def _postmaster_check_mail(ch: Character, mailman: Character, cmd: Match | None, arg: str) -> None:
    g = ch.world
    if has_mail(g, ch.idnum):
        act("$n tells you, 'You have mail waiting.'", False, mailman, None, ch, act_target(act_to.vict))
    else:
        act("$n tells you, 'Sorry, you don't have any mail waiting.'", False, mailman, None, ch,
            act_target(act_to.vict))  # fmt: skip


def _postmaster_receive_mail(ch: Character, mailman: Character | None, cmd: Match | None, arg: str) -> None:
    g = ch.world
    if not has_mail(g, ch.idnum) and mailman is not None:
        act("$n tells you, 'Sorry, you don't have any mail waiting.'", False, mailman, None, ch,
            act_target(act_to.vict))  # fmt: skip
        return
    while has_mail(g, ch.idnum):
        obj = g.create_object()
        obj.item_number = None

        obj.type_flag = ItemType.NOTE
        obj.wear_flags = WearFlag(0)
        set_flag(obj, WearFlag.TAKE, True)
        set_flag(obj, WearFlag.HOLD, True)
        obj.weight = 1
        obj.cost = 30
        obj.cost_per_day = 10
        obj.action_description = _read_delete(g, ch.idnum)
        obj.short_description = "@WA piece of mail@n"
        obj.description = "@WSomeone has left a piece of mail here@n"
        obj.name = "mail paper letter"
        set_flag(obj, ExtraFlag.UNIQUE_SAVE, True)
        obj.add_unique_id()
        obj.value[(7)] = Material.PAPER.id
        obj.value[VAL_NOTE_HEALTH] = 100
        obj.value[VAL_NOTE_MAXHEALTH] = 100

        if not obj.action_description:
            obj.action_description = "Mail system error - please report.  Error #11.\r\n"

        # so it saves
        set_flag(obj, ExtraFlag.UNIQUE_SAVE, True)

        if desc_is_playing(nn(ch.desc)) and mailman is not None:
            ch.inventory.add(obj)
            act("$n gives you a piece of mail.", False, mailman, None, ch, act_target(act_to.vict))
            act("$N gives $n a piece of mail.", False, ch, None, mailman, act_target(act_to.room))
        else:
            obj.extract()


def notify_if_playing(from_: Character, recipient_id: int) -> None:
    g = from_.world
    for d in g.each_connection():
        if desc_is_playing(d) and nn(d.character).idnum == recipient_id and has_mail(g, nn(d.character).idnum):
            nn(d.character).send("\r\n\007\007\007@G@lYou have new mudmail from {}.@n\r\n", from_.display_name())


def has_mail(g: GameWorld, recipient: int) -> bool:
    """(mail.cpp) Whether any letter waits for the player of that idnum."""
    if recipient < 0:
        mud_log("SYSERR: Mail system -- non fatal error #1 (searchee == {:d}).", recipient)
        return False
    return any(m.to == recipient for m in g.mail)
