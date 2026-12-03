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
    GLD_PREFIX,
    NUM_FEATS_DEFINED,
    AdminLevel,
    LogLevel,
    SaveKind,
    guild_default_no_gold,
    guild_default_no_skill,
)
from dbat.entities import Guild, Zone
from dbat.entities.character_utils import mob_proto_of
from dbat.io.reader import fields, scan_float, scan_ints, text_reader
from dbat.io.writer import text_writer
from dbat.olc.genolc import genolc_zone_bottom, in_save_list, npc_msg_format_problem, remove_from_save_list
from dbat.olc.genzon import create_world_index
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.cint import int32, uint32
from dbat.util.ctype import is_digit
from dbat.util.log import mud_log, mudlog
from dbat.util.stringutils import until_nul
from dbat.vnum import guild_vnum, mob_vnum

__all__ = ["read_guild_file", "save_guilds"]


def _read_number(reader: text_reader, vnum: guild_vnum, n: int, what: str) -> int:
    line = reader.line()
    out = [n]
    if line is None or scan_ints(line, out) == 0:  # quirk: a line of spaces leaves n as it was
        raise reader.fail(f"guild #{vnum.value:d}: expected {what}, got '{line or ''}'")
    return out[0]


def _read_message(reader: text_reader, vnum: guild_vnum, field: str, fallback: str) -> str:
    """A message, or its default if it is empty or would be an unsafe format for npc_message()."""
    text = reader.tilde_string(f"guild #{vnum.value:d}")
    if not text:
        return fallback
    problem = npc_msg_format_problem(until_nul(text), False)
    if problem is not None:
        mud_log("SYSERR: Guild #{:d} {}: {}; using the default.", vnum, field, problem)
        return fallback
    return text


def _read_teachings(reader: text_reader, guild: Guild, vnum: guild_vnum) -> None:
    """What it teaches: "<skill> 1" or "<feat> 2", or a bare "<skill>" as the oldest guilds have it."""
    t = [0, 0]  # quirk: t[1] is kept from the line before when a line has one number
    while True:
        line = reader.line()
        if line is None:
            raise reader.fail(f"guild #{vnum.value:d}: the file ends in its list of skills")
        t[0] = 0
        count = scan_ints(line, t)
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


def _read_guild(g: GameWorld, reader: text_reader, vnum: guild_vnum) -> str:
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
    if mob_proto_of(g, guild.gm) is None:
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
            n = [0]
            if scan_ints(with_who[at:], n) != 1:
                mud_log("SYSERR: Can't parse GM_WITH_WHO line in {}: '{}'", context, with_who)
                break
            guild.with_who = guild.with_who.with_word(slot, uint32(n[0]))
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


def read_guild_file(g: GameWorld, reader: text_reader) -> None:
    context = f"beginning of GM file {reader.name}"
    following = reader.tilde_string(context)
    while following:  # quirk: an empty record ends the file, whatever is after it
        if following[0] == "$":
            return
        if following[0] == "#":
            f = fields(following[1:])
            n = f.number(0)
            if not f.count:
                raise reader.fail(f"expected a number after the '#', got '{following}'")
            following = _read_guild(g, reader, guild_vnum(n))
            continue
        following = reader.tilde_string(context)  # anything else isn't a guild, and is passed over


def save_guilds(g: GameWorld, zone: Zone | None) -> bool:
    """Writes every guild of the zone to <zone>.gld."""
    if zone is None:
        mud_log("SYSERR: no zone given.")
        return False
    out = text_writer(f"{GLD_PREFIX}{zone.number.value:d}.gld")
    for vnum in g.guilds.vnums_in(guild_vnum(genolc_zone_bottom(g, zone)), guild_vnum(zone.top)):
        guild = g.guilds.find(vnum)
        if guild is None:
            continue
        out.write(f"#{vnum.value:d}~\n")
        for skill in Skill:
            if guild.teaches(skill):
                out.write(f"{skill.id:d} 1\n")
        for feat in sorted(guild.feats):
            out.write(f"{feat:d} 2\n")
        out.write(f"-1\n{guild.charge:>1.2f}\n")
        out.write(f"{guild.no_such_skill or '%s ERROR'}~\n{guild.not_enough_gold or '%s ERROR'}~\n")
        gm = -1
        if guild.gm is not None:
            index = mob_proto_of(g, guild.gm)
            assert index is not None
            gm = index.vnum.value
        out.write(
            f"{guild.minlvl:d}\n{gm:d}\n{int32(guild.with_who.word(0)):d}\n{guild.open:d}\n{guild.close:d}\n"
        )  # the first with_who as signed, as always
        out.write(" ".join(f"{int32(guild.with_who.word(i)):d}" for i in range(1, FLAG_WORDS)) + "\n")
    out.write("$~\n")
    if not out.commit():
        mudlog(g, LogLevel.BRIEF, AdminLevel.GOD, True, "SYSERR: OLC: Cannot write guild file {}!", out.path)
    if in_save_list(g, zone.number, SaveKind.GLD):
        remove_from_save_list(g, zone.number, SaveKind.GLD)
        create_world_index(g, zone.number, "gld")
        mud_log("GenOLC: save_guilds: Saving guilds '{}'", out.path)
    return True
