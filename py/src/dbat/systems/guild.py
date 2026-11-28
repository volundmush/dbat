"""Guilds, as libs/dbat/src/systems/guild.cpp: so far assigning the guildmasters."""

from __future__ import annotations

from dbat.consts import (
    SKILL_ABSORB,
    SKILL_BEAM,
    SKILL_ELBOW,
    SKILL_KIBALL,
    SKILL_KIBLAST,
    SKILL_KICK,
    SKILL_KNEE,
    SKILL_PUNCH,
    SKILL_REGENERATE,
    SKILL_RENZO,
    SKILL_SEISHOU,
    SKILL_SHOGEKIHA,
    SKILL_TABLE_SIZE,
    SKILL_TAILWHIP,
    SKILL_TELEPATHY,
)
from dbat.entities.accessors import char_get_race
from dbat.entities.character_utils import (
    char_get_level,
    char_get_skill,
    char_is_android,
    char_is_arlian,
    char_is_bio,
    char_is_icer,
    char_is_kai,
    char_is_kanassan,
    char_is_majin,
    char_is_namek,
    mob_index_of,
)
from dbat.structs import GameWorld, char_data
from dbat.systems.races import race_rpp_cost
from dbat.systems.spec_procs import guild

__all__ = [
    "assign_the_guilds",
    "rpp_to_level",
    "slot_count",
]


def assign_the_guilds(g: GameWorld) -> None:
    """Each guild's master runs guild, the guild keeping any procedure the master had. (The C++ also finds the say and
    tell commands here: that comes with the commands, P5.)"""
    for gd in g.guilds.all():
        if gd.gm is None:
            continue
        index = mob_index_of(g, gd.gm)
        assert index is not None  # the loader drops a guildmaster with no prototype
        if index.func is not None and index.func is not guild:
            gd.func = index.func
        index.func = guild


def rpp_to_level(ch: char_data) -> int:
    """(guild.cpp) The RPP the character's next level costs."""
    level = char_get_level(ch)
    if level == 2:
        return int(race_rpp_cost(char_get_race(ch)))
    if 91 <= level <= 95:
        return 3
    if 96 <= level <= 98:
        return 4
    if level == 99:
        return 5
    return 0


# The skills each counted once as a set: punches and kicks, and ki attacks
_BODY_SET = (SKILL_PUNCH, SKILL_KICK, SKILL_ELBOW, SKILL_KNEE)
_KI_SET = (SKILL_KIBALL, SKILL_KIBLAST, SKILL_BEAM, SKILL_SHOGEKIHA, SKILL_RENZO)


def slot_count(ch: char_data) -> int:
    """How many skill slots ch's skills take: the basic attacks one for each set, and a race's own skills none."""
    free_for = {
        SKILL_TELEPATHY: char_is_kanassan(ch) or char_is_kai(ch),
        SKILL_ABSORB: char_is_bio(ch) or char_is_android(ch),
        SKILL_TAILWHIP: char_is_icer(ch),
        SKILL_SEISHOU: char_is_arlian(ch),
        SKILL_REGENERATE: char_is_majin(ch) or char_is_namek(ch) or char_is_bio(ch),
    }
    known = {i for i in range(SKILL_TABLE_SIZE) if char_get_skill(ch, i) > 0}
    skills = -1 + sum(1 for i in known if i not in _BODY_SET and i not in _KI_SET and not free_for.get(i, False))
    if all(s in known for s in _BODY_SET):
        skills += 1
    if all(s in known for s in _KI_SET):
        skills += 1
    return skills
