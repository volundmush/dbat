"""Modifying characters, as libs/dbat/src/olc/modify.cpp: so far skillset."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.consts import ADMLVL_IMMORT, LOG_BRF, SKILL_TABLE_SIZE, find_flag, skill_kind, unused_spellname
from dbat.entities.character_utils import char_get_name, char_is_npc, char_set_skills_base, send_to_char
from dbat.structs import GameWorld, char_data, flag_set
from dbat.systems.search import get_char_vis, search_target
from dbat.systems.spell_parser import find_skill_num
from dbat.util.args import skip_spaces, take_arg
from dbat.util.log import mudlog
from dbat.util.stringutils import parse_int
lazy from dbat.systems.guild import print_skills_by_type

__all__ = ["do_skillset"]


def do_skillset(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    name, rest = take_arg(argument)

    if not name:  # no arguments. print an informative text
        send_to_char(g, ch, "Syntax: skillset <name> '<skill>' <value>\r\nSkill being one of the following:\r\n")
        qend = 0
        for i in range(SKILL_TABLE_SIZE):
            if g.spell_info[i].name == unused_spellname:  # This is valid.
                continue
            send_to_char(g, ch, "{:>18}", g.spell_info[i].name)
            if qend % 4 == 3:
                send_to_char(g, ch, "\r\n")
            qend += 1
        if qend % 4 != 0:
            send_to_char(g, ch, "\r\n")
        return

    vict = get_char_vis(g, ch, search_target(name), find_flag.char_world)
    if vict is None:
        send_to_char(g, ch, g.config_info.play.NOPERSON)
        return
    if char_is_npc(vict):
        send_to_char(g, ch, "NPCs don't have skills.\r\n")
        return
    rest = skip_spaces(rest)

    # If there is no chars in argument
    if not rest:
        text = "\r\nSkills:\r\n"
        text += print_skills_by_type(g, vict, flag_set(skill_kind, [skill_kind.skill]), "")
        text += "\r\nSpells:\r\n"
        text += print_skills_by_type(g, vict, flag_set(skill_kind, [skill_kind.spell]), "")
        if g.config_info.play.enable_languages:
            text += "\r\nLanguages:\r\n"
            text += print_skills_by_type(g, vict, flag_set(skill_kind, [skill_kind.skill, skill_kind.lang]), "")
        send_to_char(g, ch, text)
        return

    if rest[0] != "'":
        send_to_char(g, ch, "Skill must be enclosed in: ''\r\n")
        return
    # Locate the closing quote; the magic words between are lowercased
    close = rest.find("'", 1)
    if close == -1:
        send_to_char(g, ch, "Skill must be enclosed in: ''\r\n")
        return
    skillname = rest[1:close].lower()
    skill = find_skill_num(g, skillname, flag_set(skill_kind, [skill_kind.skill]))
    if skill <= 0:
        send_to_char(g, ch, "Unrecognized skill.\r\n")
        return
    rest = rest[close + 1 :]  # skip to next parameter
    buf, rest = take_arg(rest)

    if not buf:
        send_to_char(g, ch, "Learned value expected.\r\n")
        return
    value = parse_int(buf)
    if value < 0:
        send_to_char(g, ch, "Minimum value for learned is 0.\r\n")
        return

    # find_skill_num() guarantees a valid spell_info[] index, or -1, and we checked for the -1 above so we are safe here.
    char_set_skills_base(vict, skill, value)
    mudlog(g, LOG_BRF, ADMLVL_IMMORT, True, "skillset: {} changed {}'s '{}' to {:d}.", char_get_name(ch),
           char_get_name(vict), g.spell_info[skill].name, value)  # fmt: skip
    send_to_char(g, ch, "You change {}'s {} to {:d}.\r\n", char_get_name(vict), g.spell_info[skill].name, value)
