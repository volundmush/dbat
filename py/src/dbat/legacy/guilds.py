"""The guild files, world/gld/<zone>.gld, as libs/dbat/src/db/world/guilds.cpp. Each record is a "~" string; a guild
starts with "#<vnum>~".

  #<vnum>~
  <skill> 1 | <feat> 2 | <skill>                   what it teaches, any number of them, then
  -1
  <charge>
  <no such skill message>~
  <not enough gold message>~
  <minimum level>
  <guildmaster's mob vnum>
  <with whom it won't trade, the first>
  <open>
  <close>
  <with whom it won't trade, the other 3>          may be left out
  ...
  $~
"""

from __future__ import annotations

from dbat.consts import (
    FLAG_WORDS,
    NUM_FEATS_DEFINED,
    guild_default_no_gold,
    guild_default_no_skill,
)
from dbat.entities import Guild, Zone
from dbat.legacy.text import TextReader, scan_float, scanf
from dbat.olc.genolc import genolc_zone_bottom, npc_msg_format_problem
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.cint import int32, uint32
from dbat.util.ctype import is_digit
from dbat.util.log import mud_log
from dbat.util.stringutils import until_nul
from dbat.vnum import guild_vnum, mob_vnum

__all__ = ["dumps", "loads"]


def _read_number(reader: TextReader, vnum: guild_vnum, n: int, what: str) -> int:
    line = reader.line()
    s = scanf(line or "", "%d")
    if line is None or (s.read == 0 and not s.eof):  # quirk: a line of spaces leaves n as it was
        raise reader.fail(f"guild #{vnum.value:d}: expected {what}, got '{line or ''}'")
    return s.get(0, n)


def _read_message(reader: TextReader, vnum: guild_vnum, field: str, fallback: str) -> str:
    """A message, or its default if it is empty or would be an unsafe format for npc_message()."""
    text = reader.tilde_string(f"guild #{vnum.value:d}")
    if not text:
        return fallback
    problem = npc_msg_format_problem(until_nul(text), False)
    if problem is not None:
        mud_log("SYSERR: Guild #{:d} {}: {}; using the default.", vnum, field, problem)
        return fallback
    return text


def _read_teachings(reader: TextReader, guild: Guild, vnum: guild_vnum) -> None:
    """What it teaches: "<skill> 1" or "<feat> 2", or a bare "<skill>" as the oldest guilds have it."""
    kind = 0  # quirk: kept from the line before when a line has one number
    while True:
        line = reader.line()
        if line is None:
            raise reader.fail(f"guild #{vnum.value:d}: the file ends in its list of skills")
        s = scanf(line, "%d %d")
        count = -1 if s.eof else s.read
        t = [s.get(0, 0), s.get(1, kind)]
        kind = t[1]
        if t[0] <= -1:
            return
        if count == 1 or (count == 2 and t[1] == 1):
            skill = Skill.by_id(t[0])
            if skill is not None:
                guild.set_teaches(skill, True)
            else:  # (not kept)
                mud_log("SYSERR: Guild #{:d} teaches impossible skill {:d}", vnum, t[0])
        elif count == 2 and t[1] == 2:
            if t[0] < NUM_FEATS_DEFINED:
                guild.set_teaches_feat(t[0], True)
            else:
                mud_log("SYSERR: Guild #{:d} teaches impossible feat {:d}", vnum, t[0])
        elif count == 2:
            raise reader.fail(
                f"guild #{vnum.value:d}: {t[1]:d} after skill {t[0]:d} is neither 1 (a skill) nor 2 (a feat)"
            )
        else:
            raise reader.fail(f"guild #{vnum.value:d}: expected a skill or feat and 1 or 2, got '{line}'")


def _read_guild(g: GameWorld, reader: TextReader, vnum: guild_vnum) -> str:
    """One guild; returns the record after it, which the guild may have read already."""
    context = f"GM #{vnum.value:d} in GM file {reader.name}"
    guild = Guild(g)
    guild.vnum = vnum
    _read_teachings(reader, guild, vnum)

    line = reader.line()
    if line is None:
        raise reader.fail(f"guild #{vnum.value:d}: expected its charge, got ''")
    read, guild.charge = scan_float(line, guild.charge)
    if read == 0:
        raise reader.fail(f"guild #{vnum.value:d}: expected its charge, got '{line}'")
    guild.no_such_skill = _read_message(reader, vnum, "no_such_skill", guild_default_no_skill)
    guild.not_enough_gold = _read_message(reader, vnum, "not_enough_gold", guild_default_no_gold)

    guild.minlvl = _read_number(reader, vnum, guild.minlvl, "its minimum level")
    guild.gm = mob_vnum(_read_number(reader, vnum, 0, "its guildmaster's vnum"))
    if g.mob_proto(guild.gm) is None:
        guild.gm = None
    first = _read_number(reader, vnum, int32(guild.with_who.word(0)), "with whom it won't trade")
    guild.with_who = guild.with_who.with_word(0, uint32(first))
    guild.open = _read_number(reader, vnum, guild.open, "the hour it opens")
    guild.close = _read_number(reader, vnum, guild.close, "the hour it closes")
    guild.func = None

    # the rest of with whom it won't trade, if the next line isn't the next record (quirk: if it is, that line is
    # read as the next record, "~" and all)
    with_who = reader.line() or ""
    if with_who[:1] in ("#", "$"):
        following = with_who
    else:
        slot = 1
        at = 0
        while slot < FLAG_WORDS and at < len(with_who):
            (n,) = scanf(with_who[at:], "%d")
            if n is None:
                mud_log("SYSERR: Can't parse GM_WITH_WHO line in {}: '{}'", context, with_who)
                break
            guild.with_who = guild.with_who.with_word(slot, uint32(n))
            while at < len(with_who) and (is_digit(with_who[at]) or with_who[at] == "-"):
                at += 1
            while at < len(with_who) and not (is_digit(with_who[at]) or with_who[at] == "-"):
                at += 1
            slot += 1
        while slot < FLAG_WORDS:
            guild.with_who = guild.with_who.with_word(slot, 0)
            slot += 1
        following = reader.tilde_string(context)

    if g.guilds.find(vnum) is not None:
        mud_log("SYSERR: Guild #{:d} is defined twice; ignoring the second one.", vnum)
    else:
        g.guilds.insert(vnum, guild)
    return following


def loads(g: GameWorld, reader: TextReader) -> None:
    """A guild file's guilds, into g.guilds; load_error if it can't be read."""
    context = f"beginning of GM file {reader.name}"
    following = reader.tilde_string(context)
    while following:  # quirk: an empty record ends the file, whatever is after it
        if following[0] == "$":
            return
        if following[0] == "#":
            (n,) = scanf(following[1:], "%d")
            if n is None:
                raise reader.fail(f"expected a number after the '#', got '{following}'")
            following = _read_guild(g, reader, guild_vnum(n))
            continue
        following = reader.tilde_string(context)  # anything else isn't a guild, and is passed over


def dumps(g: GameWorld, zone: Zone) -> str:
    """The zone's guild file: every guild in its range."""
    out: list[str] = []
    for vnum in g.guilds.vnums_in(guild_vnum(genolc_zone_bottom(zone)), guild_vnum(zone.top)):
        guild = g.guilds.find(vnum)
        if guild is None:
            continue
        out.append(f"#{vnum.value:d}~\n")
        out += [f"{skill.id:d} 1\n" for skill in Skill if guild.teaches(skill)]
        out += [f"{feat:d} 2\n" for feat in sorted(guild.feats)]
        out.append(f"-1\n{guild.charge:>1.2f}\n")
        out.append(f"{guild.no_such_skill or '%s ERROR'}~\n{guild.not_enough_gold or '%s ERROR'}~\n")
        gm = -1
        if guild.gm is not None:
            index = g.mob_proto(guild.gm)
            assert index is not None
            gm = index.vnum.value
        out.append(
            f"{guild.minlvl:d}\n{gm:d}\n{int32(guild.with_who.word(0)):d}\n{guild.open:d}\n{guild.close:d}\n"
        )  # the first with_who as signed, as always
        out.append(" ".join(f"{int32(guild.with_who.word(i)):d}" for i in range(1, FLAG_WORDS)) + "\n")
    out.append("$~\n")
    return "".join(out)
