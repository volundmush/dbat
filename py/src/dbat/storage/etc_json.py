"""The rest of the game's files as documents (the migration's M2c): the clock (etc/time), the toplist, the bans and
the invalid names, the disabled commands, the house control file, the mail, the auction, the bulletin boards, the
level tables, the OLC's context help, and the logs players write to (bugs, typos, ideas, requests and customs). The
database keeps them (dbat.database.state, and dbat.database.world for the level tables, the context help and the
invalid names, which the game only reads); dbat.export writes them as the files they were, and dbat.import_state (or
dbat.import_world) reads those back.

The game still makes and reads them as dbat.legacy's text: a document is what that text says, by name. Each
`*_document()` reads its text by the grammar the game writes it in and writes it back (`*_text()`) to check: a file
the game wrote comes back byte for byte. One that came out otherwise (a hand edit, say) is kept as its text, whole,
until the game saves it again."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from dbat.consts import (
    AUCTION_FILE,
    BAN_FILE,
    CONTEXT_HELP_FILE,
    CURRENT_BOARD_VER,
    DISABLED_FILE,
    END_MARKER,
    HCONTROL_FILE,
    LEVEL_CONFIG,
    MAIL_FILE,
    NUM_CLASSES,
    TIME_FILE,
    XNAME_FILE,
    Ban,
    ContextHelp,
    Direction,
    HouseFlag,
    HouseMode,
)
from dbat.legacy.hcontrol import HEADER as HCONTROL_HEADER
from dbat.legacy.hcontrol import house_flags_from_number, house_flags_number
from dbat.legacy.mail import HEADER as MAIL_HEADER
from dbat.legacy.time_file import FIELDS as TIME_FIELDS
from dbat.legacy.toplist import PLACES
from dbat.senseis import Sensei
from dbat.storage.paths import PlayerFile, player_file
from dbat.storage.world_json import BadDocument, FileModel, flag_names, flags_named, member_named, name_of

__all__ = [
    "ETC_FILES",
    "REPORT_LOGS",
    "TOPLIST_FILE",
    "WORLD_ETC",
    "AuctionDocument",
    "AuctionLotFile",
    "BanFile",
    "BansDocument",
    "BoardDocument",
    "BoardMessageFile",
    "BoardReaderFile",
    "ContextHelpDocument",
    "ContextHelpFile",
    "ControlledHouseFile",
    "DisabledCommandFile",
    "DisabledDocument",
    "HouseControlDocument",
    "InvalidNameFile",
    "InvalidNamesDocument",
    "LetterFile",
    "LevelClassFile",
    "LevelsDocument",
    "MailDocument",
    "ReportEntryFile",
    "ReportLogDocument",
    "TimeDocument",
    "ToplistDocument",
    "ToplistPlaceFile",
    "auction_document",
    "auction_text",
    "bans_document",
    "bans_text",
    "board_document",
    "board_text",
    "context_help_document",
    "context_help_text",
    "disabled_document",
    "disabled_text",
    "house_control_document",
    "house_control_text",
    "invalid_names_document",
    "invalid_names_text",
    "levels_document",
    "levels_text",
    "mail_document",
    "mail_text",
    "report_log_text",
    "time_document",
    "time_text",
    "toplist_document",
    "toplist_text",
]


class _NotCanonical(Exception):
    """The text isn't as the game writes it."""


class _Lines:
    """A text read a whole line at a time, each by a pattern."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.at = 0

    def done(self) -> bool:
        return self.at == len(self.text)

    def take(self, pattern: re.Pattern[str]) -> re.Match[str]:
        found = pattern.match(self.text, self.at)
        if found is None:
            raise _NotCanonical
        self.at = found.end()
        return found

    def maybe(self, pattern: re.Pattern[str]) -> re.Match[str] | None:
        found = pattern.match(self.text, self.at)
        if found is not None:
            self.at = found.end()
        return found


_INT = r"-?\d+"
_NUMBER = re.compile(rf"({_INT})\n")
_TILDE = re.compile(r"(.*?)~\n", re.DOTALL)  # a string up to the first line ending in "~", as it was written


def _checked[D: FileModel](
    text: str, read: Callable[[_Lines], D], write: Callable[[D], str], whole: Callable[[str], D]
) -> D:
    """The document the text says, if it is as the game writes it (written back, it's the same text); else the
    text kept whole."""
    lines = _Lines(text)
    try:
        document = read(lines)
    except _NotCanonical, BadDocument, ValueError:
        return whole(text)
    return document if lines.done() and write(document) == text else whole(text)


# ---- etc/time: the clock, and the dates and counters that last across reboots -------------------------------------

# its fields by name, in the file's order (dbat.legacy.time_file.FIELDS)
_TIME_NAMES = (
    "began",
    "news_update",
    "board_new_mort",
    "board_new_duo",
    "board_new_cod",
    "board_new_bui",
    "board_new_imm",
    "interest_time",
    "last_interest",
    "high_player_count",
    "player_count_date",
    "wish_time",
    "player_count",
    "last_payout",
    "last_pay_type",
    "last_news",
    "dragon_ball_time",
    "selfish_meter",
    "shadow_dragon_1",
    "shadow_dragon_2",
    "shadow_dragon_3",
    "shadow_dragon_4",
    "shadow_dragon_5",
    "shadow_dragon_6",
    "shadow_dragon_7",
    "era_players",
)
assert len(_TIME_NAMES) == len(TIME_FIELDS)
_ROOMS = frozenset(name for name, (_, kind) in zip(_TIME_NAMES, TIME_FIELDS, strict=True) if kind == "room")
_PLACE = re.compile(rf"({_INT}|#[A-Z]\d+:{_INT}:{_INT}:{_INT})\n")


class TimeDocument(FileModel):
    """The clock: the second the game's time began, the dates (seconds since 1970) and counters that last, and
    where the shadow dragons are (a room's number, or a tile as "#A2:59:399:2"; none for nowhere)."""

    began: int = 0
    news_update: int = 0
    board_new_mort: int = 0
    board_new_duo: int = 0
    board_new_cod: int = 0
    board_new_bui: int = 0
    board_new_imm: int = 0
    interest_time: int = 0
    last_interest: int = 0
    high_player_count: int = 0
    player_count_date: int = 0
    wish_time: int = 0
    player_count: int = 0
    last_payout: int = 0
    last_pay_type: int = 0
    last_news: int = 0
    dragon_ball_time: int = 0
    selfish_meter: int = 0
    shadow_dragon_1: str | None = None
    shadow_dragon_2: str | None = None
    shadow_dragon_3: str | None = None
    shadow_dragon_4: str | None = None
    shadow_dragon_5: str | None = None
    shadow_dragon_6: str | None = None
    shadow_dragon_7: str | None = None
    era_players: int = 0
    text: str | None = None  # the file whole, if it isn't as the game writes it


def _read_time(lines: _Lines) -> TimeDocument:
    values: dict[str, int | str | None] = {}
    for name in _TIME_NAMES:
        if name in _ROOMS:
            place = lines.take(_PLACE)[1]
            values[name] = None if place == "-1" else place
        else:
            values[name] = int(lines.take(_NUMBER)[1])
    return TimeDocument.model_validate(values)


def time_text(document: TimeDocument) -> str:
    if document.text is not None:
        return document.text
    out: list[str] = []
    for name in _TIME_NAMES:
        value = getattr(document, name)
        out.append(f"{'-1' if value is None else value}\n")
    return "".join(out)


def time_document(text: str) -> TimeDocument:
    return _checked(text, _read_time, time_text, lambda t: TimeDocument(text=t))


# ---- the toplist: who has the most points, by place ----------------------------------------------------------------


class ToplistPlaceFile(FileModel):
    name: str  # "" for a place no one has
    points: int = 0


class ToplistDocument(FileModel):
    places: list[ToplistPlaceFile] = []  # in order, first place first
    text: str | None = None


_PLACE_LINE = re.compile(rf"(\S*) ({_INT})\n")


def _read_toplist(lines: _Lines) -> ToplistDocument:
    places: list[ToplistPlaceFile] = []
    for _ in range(PLACES):
        found = lines.take(_PLACE_LINE)
        places.append(ToplistPlaceFile(name=found[1], points=int(found[2])))
    return ToplistDocument(places=places)


def toplist_text(document: ToplistDocument) -> str:
    if document.text is not None:
        return document.text
    return "".join(f"{p.name} {p.points:d}\n" for p in document.places)


def toplist_document(text: str) -> ToplistDocument:
    return _checked(text, _read_toplist, toplist_text, lambda t: ToplistDocument(text=t))


# ---- etc/badsites: the banned sites ----------------------------------------------------------------------------------


class BanFile(FileModel):
    kind: str  # what the site is banned from: "no", "new", "select" or "all"
    site: str
    banned_at: int  # seconds since 1970
    banned_by: str


class BansDocument(FileModel):
    bans: list[BanFile] = []  # oldest first
    text: str | None = None


_BAN = re.compile(rf"(\S+) (\S+) ({_INT}) (\S+)\n")
_BAN_KINDS = frozenset(k.label for k in Ban)


def _read_bans(lines: _Lines) -> BansDocument:
    bans: list[BanFile] = []
    while not lines.done():
        found = lines.take(_BAN)
        if found[1] not in _BAN_KINDS:
            raise _NotCanonical
        bans.append(BanFile(kind=found[1], site=found[2], banned_at=int(found[3]), banned_by=found[4]))
    return BansDocument(bans=bans)


def bans_text(document: BansDocument) -> str:
    if document.text is not None:
        return document.text
    return "".join(f"{b.kind} {b.site} {b.banned_at:d} {b.banned_by}\n" for b in document.bans)


def bans_document(text: str) -> BansDocument:
    return _checked(text, _read_bans, bans_text, lambda t: BansDocument(text=t))


# ---- misc/xnames: names, or parts of them, a new player can't have ---------------------------------------------------


class InvalidNameFile(FileModel):
    name: str


class InvalidNamesDocument(FileModel):
    names: list[InvalidNameFile] = []
    text: str | None = None


_NAME_LINE = re.compile(r"(\S+)\n")


def _read_invalid_names(lines: _Lines) -> InvalidNamesDocument:
    names: list[InvalidNameFile] = []
    while not lines.done():
        names.append(InvalidNameFile(name=lines.take(_NAME_LINE)[1]))
    return InvalidNamesDocument(names=names)


def invalid_names_text(document: InvalidNamesDocument) -> str:
    if document.text is not None:
        return document.text
    return "".join(f"{n.name}\n" for n in document.names)


def invalid_names_document(text: str) -> InvalidNamesDocument:
    return _checked(text, _read_invalid_names, invalid_names_text, lambda t: InvalidNamesDocument(text=t))


# ---- disabled.cmds: commands staff have turned off -------------------------------------------------------------------


class DisabledCommandFile(FileModel):
    command: str  # by its name (one the game no longer has is kept too)
    subcommand: int = 0
    level: int = 0  # the admin level it's disabled below
    disabled_by: str


class DisabledDocument(FileModel):
    commands: list[DisabledCommandFile] = []  # newest first
    text: str | None = None


_DISABLED = re.compile(rf"(\S+) ({_INT}) ({_INT}) (\S+)\n")
_END = re.compile(rf"{END_MARKER}\n")


def _read_disabled(lines: _Lines) -> DisabledDocument:
    commands: list[DisabledCommandFile] = []
    while lines.maybe(_END) is None:
        found = lines.take(_DISABLED)
        commands.append(
            DisabledCommandFile(command=found[1], subcommand=int(found[2]), level=int(found[3]), disabled_by=found[4])
        )
    return DisabledDocument(commands=commands)


def disabled_text(document: DisabledDocument) -> str:
    if document.text is not None:
        return document.text
    lines = [f"{c.command} {c.subcommand:d} {c.level:d} {c.disabled_by}\n" for c in document.commands]
    return "".join(lines) + f"{END_MARKER}\n"


def disabled_document(text: str) -> DisabledDocument:
    return _checked(text, _read_disabled, disabled_text, lambda t: DisabledDocument(text=t))


# ---- etc/hcontrol: who owns each house, and how ----------------------------------------------------------------------


class ControlledHouseFile(FileModel):
    room: int  # the house's room
    atrium: int | None = None  # the room outside
    exit: str | None = None  # the way out to it, a direction's name (or its number, if it names none)
    built_at: int = 0
    mode: str  # how it's owned: "private", "god", "clan" or "unowned"
    owner: int = 0  # the owner's id
    paid_at: int = 0  # when it was last paid for
    flags: list[str] = []
    built_by: int = 0
    guests: list[int] = []  # their ids
    spare: list[int] | None = None  # the six spare numbers, if any isn't 0


class HouseControlDocument(FileModel):
    houses: list[ControlledHouseFile] = []
    text: str | None = None


_HOUSE = re.compile(rf"#({_INT})\n")
_TAG = re.compile(rf"(\w+): ({_INT}(?: {_INT})*)\n")
_GUESTS = re.compile(rf"Guests:((?: {_INT})*)\n")
_HOUSE_TAGS = ("Atrium", "Exit", "Built", "Mode", "Owner", "Paid", "Bits", "BuiltBy")


def _exit_name(n: int) -> str | None:
    if n == -1:
        return None
    direction = Direction.by_id(n)
    return name_of(direction) if direction is not None else str(n)


def _exit_number(name: str | None) -> int:
    if name is None:
        return -1
    if name.lstrip("-").isdecimal():
        return int(name)
    return member_named(Direction, name, "direction").id


def _read_house(lines: _Lines, room: int) -> ControlledHouseFile:
    values: dict[str, int] = {}
    for tag in _HOUSE_TAGS:
        found = lines.take(_TAG)
        if found[1] != tag:
            raise _NotCanonical
        values[tag] = int(found[2])
    guests = [int(n) for n in lines.take(_GUESTS)[1].split()]
    spare = lines.maybe(re.compile(rf"Spare:((?: {_INT}){{6}})\n"))
    flags = house_flags_from_number(values["Bits"])
    if house_flags_number(flags) != values["Bits"]:
        raise _NotCanonical  # bits no flag names
    mode = HouseMode.by_id(values["Mode"])
    if mode is None:
        raise _NotCanonical
    return ControlledHouseFile(
        room=room,
        atrium=None if values["Atrium"] == -1 else values["Atrium"],
        exit=_exit_name(values["Exit"]),
        built_at=values["Built"],
        mode=name_of(mode),
        owner=values["Owner"],
        paid_at=values["Paid"],
        flags=flag_names(flags),
        built_by=values["BuiltBy"],
        guests=guests,
        spare=None if spare is None else [int(n) for n in spare[1].split()],
    )


def _read_house_control(lines: _Lines) -> HouseControlDocument:
    lines.take(re.compile(rf"{HCONTROL_HEADER}\n"))
    houses: list[ControlledHouseFile] = []
    while not lines.done():
        houses.append(_read_house(lines, int(lines.take(_HOUSE)[1])))
    return HouseControlDocument(houses=houses)


def _house_text(h: ControlledHouseFile) -> str:
    bits = house_flags_number(flags_named(HouseFlag, h.flags, "house flag"))
    out = [
        f"#{h.room:d}\n",
        f"Atrium: {-1 if h.atrium is None else h.atrium:d}\n",
        f"Exit: {_exit_number(h.exit):d}\n",
        f"Built: {h.built_at:d}\n",
        f"Mode: {member_named(HouseMode, h.mode, 'house mode').id:d}\n",
        f"Owner: {h.owner:d}\n",
        f"Paid: {h.paid_at:d}\n",
        f"Bits: {bits:d}\n",
        f"BuiltBy: {h.built_by:d}\n",
        "Guests:" + "".join(f" {guest:d}" for guest in h.guests) + "\n",
    ]
    if h.spare is not None:
        out.append("Spare:" + "".join(f" {n:d}" for n in h.spare) + "\n")
    return "".join(out)


def house_control_text(document: HouseControlDocument) -> str:
    if document.text is not None:
        return document.text
    return f"{HCONTROL_HEADER}\n" + "".join(_house_text(h) for h in document.houses)


def house_control_document(text: str) -> HouseControlDocument:
    return _checked(text, _read_house_control, house_control_text, lambda t: HouseControlDocument(text=t))


# ---- etc/plrmail: the letters waiting to be received -----------------------------------------------------------------


class LetterFile(FileModel):
    to: int  # the ids of whom it's to and from
    sender: int
    sent_at: int
    body: str


class MailDocument(FileModel):
    letters: list[LetterFile] = []  # in the order they were sent
    text: str | None = None


_LETTER = re.compile(rf"#({_INT}) ({_INT}) ({_INT}) (\d+)\n")


def _bytes(text: str) -> bytes:
    return text.encode("utf-8", "surrogateescape")


def _read_mail(lines: _Lines) -> MailDocument:
    lines.take(re.compile(rf"{MAIL_HEADER}\n"))
    letters: list[LetterFile] = []
    while not lines.done():
        found = lines.take(_LETTER)
        length = int(found[4])
        rest = _bytes(lines.text[lines.at :])
        if len(rest) < length + 1 or rest[length : length + 1] != b"\n":
            raise _NotCanonical
        body = rest[:length].decode("utf-8", "surrogateescape")
        lines.at += len(body) + 1
        letters.append(LetterFile(to=int(found[1]), sender=int(found[2]), sent_at=int(found[3]), body=body))
    return MailDocument(letters=letters)


def mail_text(document: MailDocument) -> str:
    if document.text is not None:
        return document.text
    out = [f"{MAIL_HEADER}\n"]
    out += [f"#{m.to:d} {m.sender:d} {m.sent_at:d} {len(_bytes(m.body)):d}\n{m.body}\n" for m in document.letters]
    return "".join(out)


def mail_document(text: str) -> MailDocument:
    return _checked(text, _read_mail, mail_text, lambda t: MailDocument(text=t))


# ---- etc/auction: what is up for auction (in room 80), by object ----------------------------------------------------


class AuctionLotFile(FileModel):
    object: int  # the object's unique id
    seller: str | None = None  # the seller's name (none for an object no one put up)
    seller_id: int = 0
    bidder_id: int = 0  # the highest bidder's
    starting_bid: int = 0
    bid: int = 0
    ends_at: int = 0


class AuctionDocument(FileModel):
    lots: list[AuctionLotFile] = []
    text: str | None = None


_LOT = re.compile(rf"({_INT}) (\S+) ({_INT}) ({_INT}) ({_INT}) ({_INT}) ({_INT})\n")
_AUCTION_END = re.compile(r"~END~\n")


def _read_auction(lines: _Lines) -> AuctionDocument:
    lots: list[AuctionLotFile] = []
    while lines.maybe(_AUCTION_END) is None:
        f = lines.take(_LOT)
        lots.append(
            AuctionLotFile(
                object=int(f[1]),
                seller=None if f[2] == "(null)" else f[2],
                seller_id=int(f[3]),
                bidder_id=int(f[4]),
                starting_bid=int(f[5]),
                bid=int(f[6]),
                ends_at=int(f[7]),
            )
        )
    return AuctionDocument(lots=lots)


def auction_text(document: AuctionDocument) -> str:
    if document.text is not None:
        return document.text
    lines = [
        f"{a.object:d} {a.seller or '(null)'} {a.seller_id:d} {a.bidder_id:d} {a.starting_bid:d} {a.bid:d} "
        f"{a.ends_at:d}\n"
        for a in document.lots
    ]
    return "".join(lines) + "~END~\n"


def auction_document(text: str) -> AuctionDocument:
    return _checked(text, _read_auction, auction_text, lambda t: AuctionDocument(text=t))


# ---- etc/boards/<number>: a bulletin board's messages, and who has read which ---------------------------------------


class BoardMessageFile(FileModel):
    poster: str
    posted_at: int
    subject: str
    body: str


class BoardReaderFile(FileModel):
    slot: int  # which of the board's memory lists it's in
    reader: str
    read_at: int  # the timestamp of the message read


class BoardDocument(FileModel):
    board: int  # the board object's number
    read_level: int = 0
    write_level: int = 0
    remove_level: int = 0
    saved_at: int = 0  # when it was last saved (a board with no object is deleted a week after)
    messages: list[BoardMessageFile] = []
    readers: list[BoardReaderFile] = []
    text: str | None = None


_BOARD_HEAD = re.compile(rf"Board File\n({_INT}) ({_INT}) ({_INT}) ({_INT}) ({_INT})\n")
_MESSAGE = re.compile(rf"#({_INT})\n(\S+)\n({_INT})\n([^\n]*)\n")
_READER = re.compile(rf"S({_INT}) (\S+) ({_INT})\n")


def _read_board(lines: _Lines, number: int, saved_at: int) -> BoardDocument:
    head = lines.take(_BOARD_HEAD)
    if int(head[4]) < 0 or int(head[5]) != CURRENT_BOARD_VER:
        raise _NotCanonical
    messages: list[BoardMessageFile] = []
    while (found := lines.maybe(_MESSAGE)) is not None:
        if int(found[1]) != len(messages) + 1:
            raise _NotCanonical
        body = lines.take(_TILDE)[1]
        messages.append(BoardMessageFile(poster=found[2], posted_at=int(found[3]), subject=found[4], body=body))
    readers: list[BoardReaderFile] = []
    while not lines.done():
        r = lines.take(_READER)
        readers.append(BoardReaderFile(slot=int(r[1]), reader=r[2], read_at=int(r[3])))
    return BoardDocument(
        board=number,
        read_level=int(head[1]),
        write_level=int(head[2]),
        remove_level=int(head[3]),
        saved_at=saved_at,
        messages=messages,
        readers=readers,
    )


def board_text(document: BoardDocument) -> str:
    if document.text is not None:
        return document.text
    d = document
    out = [f"Board File\n{d.read_level:d} {d.write_level:d} {d.remove_level:d} {len(d.messages):d} "
           f"{CURRENT_BOARD_VER:d}\n"]  # fmt: skip
    out += [f"#{i:d}\n{m.poster}\n{m.posted_at:d}\n{m.subject}\n{m.body}~\n" for i, m in enumerate(d.messages, 1)]
    out += [f"S{r.slot:d} {r.reader} {r.read_at:d}\n" for r in d.readers]
    return "".join(out)


def board_document(number: int, text: str, saved_at: int) -> BoardDocument:
    return _checked(
        text,
        lambda lines: _read_board(lines, number, saved_at),
        board_text,
        lambda t: BoardDocument(board=number, saved_at=saved_at, text=t),
    )


# ---- etc/levels: the level tables (read, but nothing uses them: the configuration has the experience multiplier) ---


class LevelClassFile(FileModel):
    """A class's row of the tables: its sensei's key (or its number, past the senseis), and its base hit and saving
    throws' progressions (the base hit's: 1, level * 1/2; 2, level * 3/4; 3, the level)."""

    sensei: str
    base_hit: int = 0
    fortitude: int = 0
    reflex: int = 0
    will: int = 0


class LevelsDocument(FileModel):
    version: str = ""
    experience: int = 0
    classes: list[LevelClassFile] = []  # each class's, in order
    text: str | None = None


_SECTION_ROW = re.compile(rf"(\d+) ({_INT})\n")
_BASEHIT_NOTE = "* 1 = level * 1/2\n* 2 = level * 3/4\n* 3 = level\n"
_LEVEL_SECTIONS = ("base_hit", "fortitude", "reflex", "will")


def _class_key(n: int) -> str:
    sensei = Sensei.by_id(n)
    return sensei.key if sensei is not None and sensei.id == n else str(n)


def _read_section(lines: _Lines, header: str) -> list[int]:
    lines.take(re.compile(re.escape(header)))
    values: list[int] = []
    for n in range(NUM_CLASSES):
        found = lines.take(_SECTION_ROW)
        if int(found[1]) != n:
            raise _NotCanonical
        values.append(int(found[2]))
    return values


def _read_levels(lines: _Lines) -> LevelsDocument:
    version = lines.take(re.compile(r"#VERSION\n([^\n]*)\n"))[1]
    base_hit = _read_section(lines, f"#BASEHIT\n{_BASEHIT_NOTE}")
    saves = [_read_section(lines, f"#{name.upper()}\n") for name in _LEVEL_SECTIONS[1:]]
    experience = int(lines.take(re.compile(rf"#EXPERIENCE\n({_INT})\n\$\n"))[1])
    classes = [
        LevelClassFile(sensei=_class_key(n), base_hit=base_hit[n], fortitude=saves[0][n], reflex=saves[1][n],
                       will=saves[2][n])
        for n in range(NUM_CLASSES)
    ]  # fmt: skip
    return LevelsDocument(version=version, experience=experience, classes=classes)


def levels_text(document: LevelsDocument) -> str:
    if document.text is not None:
        return document.text
    out = [f"#VERSION\n{document.version}\n"]
    for section in _LEVEL_SECTIONS:
        out.append(f"#{'BASEHIT' if section == 'base_hit' else section.upper()}\n")
        if section == "base_hit":
            out.append(_BASEHIT_NOTE)
        out += [f"{n:d} {getattr(c, section):d}\n" for n, c in enumerate(document.classes)]
    out.append(f"#EXPERIENCE\n{document.experience:d}\n$\n")
    return "".join(out)


def levels_document(text: str) -> LevelsDocument:
    return _checked(text, _read_levels, levels_text, lambda t: LevelsDocument(text=t))


# ---- text/contexthelp: the OLC's help for each context ---------------------------------------------------------------


class ContextHelpFile(FileModel):
    context: str  # its name: "oedit_main_menu"
    body: str
    before: str = ""  # lines before it the game passes over (a comment), as they are


class ContextHelpDocument(FileModel):
    entries: list[ContextHelpFile] = []
    text: str | None = None


_CONTEXT = re.compile(r"#(\d{3,}) \* CONTEXT_(\w+)\n")
_PASSED_OVER = re.compile(r"(?:[^#\n][^\n]*\n|\n)*")
# the C++'s names, in the files' notes, of those the port renamed
_CPP_CONTEXTS = {ContextHelp.MEDIT_ACCURACY: "MEDIT_HITROLL", ContextHelp.MEDIT_DAMAGE: "MEDIT_DAMROLL"}


def _note(context: ContextHelp) -> str:
    return _CPP_CONTEXTS.get(context, context.name)


def _read_context_help(lines: _Lines) -> ContextHelpDocument:
    entries: list[ContextHelpFile] = []
    while not lines.done():
        before = lines.take(_PASSED_OVER)[0]
        found = lines.take(_CONTEXT)
        context = ContextHelp.by_id(int(found[1]))
        if context is None or _note(context) != found[2]:
            raise _NotCanonical
        entries.append(ContextHelpFile(context=name_of(context), body=lines.take(_TILDE)[1], before=before))
    return ContextHelpDocument(entries=entries)


def context_help_text(document: ContextHelpDocument) -> str:
    if document.text is not None:
        return document.text
    out: list[str] = []
    for e in document.entries:
        context = member_named(ContextHelp, e.context, "context")
        out.append(f"{e.before}#{context.id:03d} * CONTEXT_{_note(context)}\n{e.body}~\n")
    return "".join(out)


def context_help_document(text: str) -> ContextHelpDocument:
    return _checked(text, _read_context_help, context_help_text, lambda t: ContextHelpDocument(text=t))


# ---- misc/bugs and the rest: what players write to staff, an entry a row --------------------------------------------

# each log's name, and its file
REPORT_LOGS: dict[str, str] = {
    "bugs": "misc/bugs",
    "typos": "misc/typos",
    "ideas": "misc/ideas",
    "request": "misc/request",
    "customs": "misc/customs",
}


class ReportEntryFile(FileModel):
    entry: str  # as it was written (an imported file is one entry, whole)


class ReportLogDocument(FileModel):
    name: str  # one of REPORT_LOGS
    entries: list[ReportEntryFile] = []  # oldest first


def report_log_text(document: ReportLogDocument) -> str:
    return "".join(e.entry for e in document.entries)


# ---- the files a document each, by kind -----------------------------------------------------------------------------

TOPLIST_FILE = player_file(PlayerFile.INTRO, "toplist", quiet=True) or ""

# each kind kept as one document: its file, its document from the file's text, and the text back
ETC_FILES: dict[str, tuple[str, Callable[[str], Any], Callable[[Any], str]]] = {
    "time": (TIME_FILE, time_document, time_text),
    "toplist": (TOPLIST_FILE, toplist_document, toplist_text),
    "bans": (BAN_FILE, bans_document, bans_text),
    "disabled": (DISABLED_FILE, disabled_document, disabled_text),
    "house_control": (HCONTROL_FILE, house_control_document, house_control_text),
    "mail": (MAIL_FILE, mail_document, mail_text),
    "auction": (AUCTION_FILE, auction_document, auction_text),
    "levels": (LEVEL_CONFIG, levels_document, levels_text),
    "context_help": (CONTEXT_HELP_FILE, context_help_document, context_help_text),
    "invalid_names": (XNAME_FILE, invalid_names_document, invalid_names_text),
}
WORLD_ETC = frozenset({"levels", "context_help", "invalid_names"})  # what the game only reads: the world's
