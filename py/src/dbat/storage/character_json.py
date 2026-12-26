"""A player's files as documents (the migration's M2a): their player file, their entry in the player index, their
aliases, script variables, introductions and sense memory, and the lockout list. The database keeps these
(dbat.database.state); dbat.export writes them as the files they were, and dbat.import_state reads those back.

A player file's document has a field for each of its tags, by name, with what the line holds: a number; a text; a
member of a family (an enum's, a race's, a skill's) by its name; flags by their names; a place as the file writes it
(a room's number, or a tile, "#A2:59:399:2"); and the lists (skills, affects, bonuses, colours). A field the file has
no line for is None. `character_document()` reads a player file's text by the rules dbat.legacy.pfile reads it by, and
`pfile_text()` writes the document back as the text the game wrote: the game still makes and reads its characters
through dbat.legacy.pfile (its rules for what a character is are there alone), and a document is what that text says,
by name.

What the reader would make of a line in its own way is kept as the reader takes it: a number naming no member is the
member it falls back to, flags the game doesn't name are dropped, a skill or affect it wouldn't load isn't kept. So a
player file read here and written again reads into the same character, and one the game wrote is written again as it
was, byte for byte."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, cast

from pydantic import BaseModel, create_model

from dbat.consts import (
    NUM_CLASSES,
    NUM_COLOR,
    PFDEF_RACE,
    SKILL_LANG_COMMON,
    SKILL_LANG_DRACONIC,
    SKILL_LANG_DWARVEN,
    SKILL_LANG_ELVEN,
    AdminFlag,
    AdminLevel,
    AffFlag,
    Apply,
    AuraColor,
    BonusTrait,
    DistinguishingFeature,
    EyeColor,
    FightPreference,
    HairColor,
    HairLength,
    HairStyle,
    Mutation,
    PindexFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    Sex,
    Size,
    SkinColor,
    Song,
)
from dbat.consts.aliases import ALIAS_COMPLEX, ALIAS_SIMPLE
from dbat.entities.affect import Affect, affect_checked_specific, affect_is_loadable
from dbat.flags import GameFlag, flag_letters
from dbat.legacy.text import TextReader, ascii_flags, c_atol, c_atoll, scanf, split_lines
from dbat.races import Race, genome_by_id, genome_id
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell, ability_by_id
from dbat.storage.world_json import BadDocument, FileModel, flag_names, member_named, name_of
from dbat.structs import PlayerIndexEntry
from dbat.systems.aliases import Alias

__all__ = [
    "AffectFile",
    "AliasFile",
    "AliasesDocument",
    "CharacterDocument",
    "IntroFile",
    "IntrosDocument",
    "LockoutDocument",
    "LockoutLine",
    "PlayerEntryFile",
    "PlayerIndexDocument",
    "SensesDocument",
    "SkillFile",
    "VariableFile",
    "VariablesDocument",
    "aliases_document",
    "aliases_of",
    "character_document",
    "entry_of",
    "index_document",
    "intros_document",
    "intros_text",
    "lockout_document",
    "lockout_text",
    "pfile_text",
    "senses_document",
    "senses_text",
    "variables_document",
    "variables_text",
]


class SkillFile(FileModel):
    skill: str  # its name
    value: int
    perfection: int = 0


class AffectFile(FileModel):
    type: str  # "skill:<name>" or "spell:<name>" (a few names are both's)
    duration: int
    modifier: int
    location: str  # what it changes, an Apply's name
    flag: str  # the affect flag it gives, by name ("dontuse" for none)
    specific: int  # what the location's change is to: a skill's number, for a skill's


# ---- a player file's tags ----


def _value(line: str) -> str:
    """What the reader takes a tag's line to hold: the rest of the line, past its ':' and spaces."""
    return line[4:].lstrip(": ")


def _raw(line: str) -> str:
    """A text as the writer wrote it (its own leading spaces too), or as the reader takes it if it wasn't so."""
    return line[6:] if line[4:6] == ": " else _value(line)


type _Found = dict[str, Any]


@dataclass(frozen=True, slots=True)
class _Tag:
    """A tag: its field, the field's type, how a line of it is read into what the document holds (with the reader, for
    the tags followed by lines of their own), and how that is written (None: only older files have it)."""

    tag: str
    field: str
    annotation: Any
    read: Callable[[_Found, str, TextReader], None]
    write: Callable[[str, Any], str] | None
    none_as: str | None = None  # what the file says for none (the account's: "NOUSER"), read as none


def _int(tag: str, field: str, number: Callable[[str], int] = c_atol, *, written: bool = True) -> _Tag:
    def read(found: _Found, line: str, _: TextReader) -> None:
        found[field] = number(_value(line))

    return _Tag(tag, field, int, read, (lambda t, v: f"{t}: {v:d}\n") if written else None)


def _llong(tag: str, field: str) -> _Tag:
    return _int(tag, field, c_atoll)


def _number64(tag: str, field: str) -> _Tag:
    return _int(tag, field, lambda s: scanf(s, "%lld").get(0, 0))


def _text(tag: str, field: str) -> _Tag:
    def read(found: _Found, line: str, _: TextReader) -> None:
        found[field] = _raw(line)

    return _Tag(tag, field, str, read, lambda t, v: f"{t}: {v}\n")


def _account(tag: str) -> _Tag:
    """The account the player is in: none, "NOUSER" in the file (the game's account_name() of no account)."""

    def read(found: _Found, line: str, _: TextReader) -> None:
        if (v := _raw(line)) != "NOUSER":
            found["account"] = v

    return _Tag(tag, "account", str, read, lambda t, v: f"{t}: {v}\n", "NOUSER")


def _place(tag: str, field: str) -> _Tag:
    """A place, as the file writes it: a room's number, or a tile ("#A2:59:399:2"); kept as text."""
    return _text(tag, field)


def _member(
    tag: str,
    field: str,
    by_id: Callable[[int], Any],
    fallback: Any,
    none: int | None = None,
    name: Callable[[Any], str] = name_of,
) -> _Tag:
    """A member of a family by its number, kept by name: a number without one is fallback (none if fallback is), as
    the reader takes it; `none`'s number, where the reader takes it as none, is no line."""

    def read(found: _Found, line: str, _: TextReader) -> None:
        n = c_atol(_value(line))
        member = None if none is not None and n == none else by_id(n)
        if member is None and not (none is not None and n == none):
            member = fallback
        if member is None:
            found.pop(field, None)
        else:
            found[field] = name(member)

    return _Tag(tag, field, str, read, None)


def _enum(tag: str, field: str, family: Any, default: Any, none: int = -1) -> _Tag:
    """An enum_field() of dbat.legacy.pfile: a number of the family's, or none's for none where none is its default."""
    t = _member(tag, field, family.by_id, default, none if default is None else None)
    return _Tag(tag, field, str, t.read, lambda tag_, v: f"{tag_}: {member_named(family, v, field).id:d}\n")


def _flags(tag: str, field: str, family: type[GameFlag]) -> _Tag:
    def read(found: _Found, line: str, _: TextReader) -> None:
        s = scanf(_value(line), "%127s %127s %127s %127s")
        found[field] = flag_names(family.from_words([ascii_flags(s.get(i, ""), 0, "asciiflag_conv") for i in range(4)]))

    def write(t: str, v: list[str]) -> str:
        w = family.from_names(v).words()
        return f"{t}: {flag_letters(w[0])} {flag_letters(w[1])} {flag_letters(w[2])} {flag_letters(w[3])}\n"

    return _Tag(tag, field, list[str], read, write)


def _race_named(key: str) -> Race:
    race = Race.by_key(key)
    if race is None:
        raise BadDocument(f"there is no race {key!r}")
    return race


def _sensei_named(key: str) -> Sensei:
    sensei = Sensei.by_key(key)
    if sensei is None:
        raise BadDocument(f"there is no sensei {key!r}")
    return sensei


def _race(tag: str, field: str, fallback: Race | None) -> _Tag:
    t = _member(tag, field, Race.by_id, fallback, name=lambda r: r.key)
    return _Tag(tag, field, str, t.read, lambda tag_, v: f"{tag_}: {_race_named(v).id:d}\n")


def _sensei(tag: str) -> _Tag:
    t = _member(tag, "sensei", Sensei.by_id, Sensei.COMMONER, name=lambda s: s.key)
    return _Tag(tag, "sensei", str, t.read, lambda tag_, v: f"{tag_}: {_sensei_named(v).id:d}\n")


def _skill_number(tag: str, field: str) -> _Tag:
    """A skill, by its number (0 for none): kept by name; a number naming no skill is none, as the reader takes it."""
    t = _member(tag, field, Skill.by_id, None)
    return _Tag(tag, field, str, t.read, lambda tag_, v: f"{tag_}: {member_named(Skill, v, 'skill').id:d}\n")


_LANGUAGES = {SKILL_LANG_COMMON: "common", SKILL_LANG_ELVEN: "elven", SKILL_LANG_DWARVEN: "dwarven",
              SKILL_LANG_DRACONIC: "draconic"}  # fmt: skip
_LANGUAGE_NUMBERS = {name: n for n, name in _LANGUAGES.items()}


def _language(tag: str) -> _Tag:
    """The language spoken, by its number: by name (a number naming none kept as its digits)."""

    def read(found: _Found, line: str, _: TextReader) -> None:
        n = c_atol(_value(line))
        found["speaking"] = _LANGUAGES.get(n, str(n))

    def write(t: str, v: str) -> str:
        n = _LANGUAGE_NUMBERS.get(v)
        return f"{t}: {n if n is not None else int(v):d}\n"

    return _Tag(tag, "speaking", str, read, write)


def _description(tag: str) -> _Tag:
    """The lines after the tag, up to the "~" that ends them: kept as they are if they end so, as the reader reads them
    if not."""

    def read(found: _Found, line: str, reader: TextReader) -> None:
        start = reader.here().pos
        text = reader.tilde_string("its description")
        raw = reader.text[start : reader.here().pos]
        found["description"] = raw[:-2] if raw.endswith("~\n") and "~" not in raw[:-2] else text

    return _Tag(tag, "description", str, read, lambda t, v: f"{t}:\n{v}~\n")


def _skills(tag: str, field: str) -> _Tag:
    """Lines of "<skill> <value> <perfection>", up to one whose skill is 0: those the reader loads."""

    def read(found: _Found, line: str, reader: TextReader) -> None:
        held: dict[Skill, SkillFile] = {}
        while (row := reader.line()) is not None:
            s = scanf(row, "%d %d %d")
            num = s.get(0, 0)
            skill = Skill.by_id(num)
            if skill is not None:
                held.pop(skill, None)
                held[skill] = SkillFile(skill=name_of(skill), value=s.get(1, 0), perfection=s.get(2, 0))
            if num == 0:
                break
        found[field] = list(held.values())

    def write(t: str, v: list[SkillFile]) -> str:
        rows = "".join(f"{member_named(Skill, s.skill, 'skill').id:d} {s.value:d} {s.perfection:d}\n" for s in v)
        return f"{t}:\n{rows}0 0\n"

    return _Tag(tag, field, list[SkillFile], read, write)


def _ability_name(n: int) -> str | None:
    m = ability_by_id(n)
    if m is None:
        return None
    return f"{'skill' if isinstance(m, Skill) else 'spell'}:{name_of(m)}"


def _ability(name: str) -> Skill | Spell:
    kind, _, bare = name.partition(":")
    family = {"skill": Skill, "spell": Spell}.get(kind)
    if family is None:
        raise BadDocument(f"there is no skill or spell {name!r}")
    return member_named(family, bare, kind)


def _affects(tag: str) -> _Tag:
    """Lines of six numbers, up to one whose first is 0: those the reader loads."""

    def read(found: _Found, line: str, reader: TextReader) -> None:
        held: list[AffectFile] = []
        while (row := reader.line()) is not None:
            s = scanf(row, "%d " * 6)
            n = [s.get(i, 0) for i in range(6)]
            if n[0] == 0:
                break
            kind, apply, bit = ability_by_id(n[0]), Apply.by_id(n[3]), AffFlag.from_bit(n[4])
            if kind is None or apply is None or bit is None:
                continue
            af = Affect(type=kind, duration=n[1], modifier=n[2], location=apply, bitvector=bit,
                        specific=affect_checked_specific(apply, n[5]))  # fmt: skip
            if affect_is_loadable(af):
                held.append(AffectFile(type=cast("str", _ability_name(n[0])), duration=n[1], modifier=n[2],
                                       location=name_of(apply), flag=flag_names(bit)[0], specific=n[5]))  # fmt: skip
        found["affects"] = held

    def write(t: str, v: list[AffectFile]) -> str:
        rows = "".join(
            f"{_ability(a.type).id:d} {a.duration:d} {a.modifier:d} {member_named(Apply, a.location, 'apply').id:d} "
            f"{AffFlag.from_names([a.flag]).bit:d} {a.specific:d}\n"
            for a in v
        )
        return f"{t}:\n{rows}0 0 0 0 0 0\n"

    return _Tag(tag, "affects", list[AffectFile], read, write)


def _bonuses(tag: str) -> _Tag:
    """A line of a number for each bonus trait (0 for one it leaves out): by the traits' names."""

    def read(found: _Found, line: str, reader: TextReader) -> None:
        s = scanf(reader.line() or "", "%d " * len(BonusTrait))
        found["bonuses"] = {name_of(trait): s.get(trait.id, 0) for trait in BonusTrait}

    def write(t: str, v: dict[str, int]) -> str:
        return f"{t}:\n" + " ".join(f"{v.get(name_of(trait), 0):d}" for trait in BonusTrait) + "\n"

    return _Tag(tag, "bonuses", dict[str, int], read, write)


def _colors(tag: str) -> _Tag:
    """A line for each colour chosen, "<slot> <colour>": by slot (from 0; the slots have no names)."""

    def read(found: _Found, line: str, _: TextReader) -> None:
        s = scanf(_value(line), "%d %127s")
        if s.read == 2 and 0 <= s[0] < NUM_COLOR:
            colors = found.setdefault("colors", {})
            colors.pop(str(s[0]), None)
            colors[str(s[0])] = s[1]

    def write(t: str, v: dict[str, str]) -> str:
        return "".join(f"{t}: {i:d} {v[str(i)]}\n" for i in range(NUM_COLOR) if str(i) in v)

    return _Tag(tag, "colors", dict[str, str], read, write)


def _bought_forms(tag: str) -> _Tag:
    """A line for each tier paid for, "<tier - 1> 1" (a "0" after it takes one off)."""

    def read(found: _Found, line: str, _: TextReader) -> None:
        s = scanf(_value(line), "%d %d")
        if s.read == 2 and 0 <= s[0] < 6:
            tiers = set(found.get("bought_forms") or [])
            if s[1]:
                tiers.add(s[0] + 1)
            else:
                tiers.discard(s[0] + 1)
            if tiers:
                found["bought_forms"] = sorted(tiers)
            else:
                found.pop("bought_forms", None)

    def write(t: str, v: list[int]) -> str:
        return "".join(f"{t}: {i:d} 1\n" for i in range(6) if i + 1 in v)

    return _Tag(tag, "bought_forms", list[int], read, write)


def _practices(tag: str, *, written: bool = True) -> _Tag:
    """The practice points: "<class> <points>", a line for each of the old classes (Lern, older: the points)."""

    def read(found: _Found, line: str, _: TextReader) -> None:
        found["practice_points"] = scanf(_value(line), "%d %d").get(1, 0) if written else c_atol(_value(line))

    def write(t: str, v: int) -> str:
        return "".join(f"{t}: {i:d} {v:d}\n" for i in range(NUM_CLASSES))

    return _Tag(tag, "practice_points", int, read, write if written else None)


def _genome(tag: str, i: int) -> _Tag:
    """A mutant's mutations or a bio-android's genomes, by number, read into `genomes` once the race is known."""

    def read(found: _Found, line: str, _: TextReader) -> None:
        found.setdefault("_genomes", [0, 0])[i] = c_atol(_value(line))

    def write(t: str, v: list[int]) -> str:
        return f"{t}: {v[i]:d}\n" if i < len(v) else ""

    return _Tag(tag, "genomes", list[str], read, write)


def _old_max(tag: str, field: str) -> _Tag:
    """ "<current>/<max>", which only older files have: the max (0 if the line hasn't both)."""

    def read(found: _Found, line: str, _: TextReader) -> None:
        s = scanf(_value(line), "%lld/%lld")
        found[field] = s[1] if s.read == 2 else 0

    return _Tag(tag, field, int, read, None)


def _passed_over(tag: str, *, list_follows: bool = False) -> _Tag:
    """A tag only older files have, which means nothing now (Affv: and the lines after it, up to a "0")."""

    def read(found: _Found, line: str, reader: TextReader) -> None:
        if list_follows:
            while (row := reader.line()) is not None and c_atol(row) != 0:
                pass

    return _Tag(tag, "", None, read, None)


_ENUM = _enum  # (for the table's width)
_MEANING_NOTHING = ("Ecls", "Mcls", "Clan", "Clar", "Damg", "Eali", "Page", "Ship", "Shpr", "SkRc", "Stuk", "Thr1",
                    "Thr2", "Thr3", "Thr4", "Thr5", "ThB1", "ThB2", "ThB3")  # fmt: skip

# In the order the game writes them (dbat.legacy.pfile.PFILE_TAGS), then those only older files have
_TAGS: tuple[_Tag, ...] = (
    _text("Name", "name"),
    _account("User"),
    _text("Voic", "voice"),
    _text("RPfe", "feature"),
    _int("Trns", "ability_trains"),
    _description("Desc"),
    _text("PfIn", "poofin"),
    _text("PfOt", "poofout"),
    _ENUM("Sex ", "sex", Sex, Sex.NEUTRAL),
    _ENUM("Size", "size", Size, None),
    _sensei("Clas"),
    _race("Race", "race", Race.HUMAN),
    _int("Raci", "racial_preference"),
    _ENUM("AdmL", "admin_level", AdminLevel, AdminLevel.MORTAL),
    _int("Levl", "level"),
    _int("HitD", "race_level"),
    _int("LvlA", "level_adjustment"),
    _place("Home", "hometown"),
    _int("Id  ", "number"),  # their id
    _llong("Brth", "born"),
    _llong("Crtd", "created"),
    _llong("MxAg", "max_age"),
    _llong("Plyd", "played"),
    _llong("Last", "last_logon"),
    _text("Host", "host"),
    _int("Hite", "height"),
    _int("Wate", "weight"),
    _int("Alin", "alignment"),
    _ENUM("Aura", "aura", AuraColor, AuraColor.WHITE),
    _flags("Act ", "player_flags", PlayerFlag),
    _flags("Aff ", "affected_by", AffFlag),
    _flags("Pref", "preferences", PrefFlag),
    _flags("AdmF", "admin_flags", AdminFlag),
    _int("Wimp", "wimp_level"),
    _ENUM("PwrA", "song", Song, None, none=0),
    _int("Frez", "freeze_level"),
    _int("Invs", "invis_level"),
    _place("Room", "load_room"),
    _int("Badp", "bad_passwords"),
    _bought_forms("Tcos"),
    _practices("SkCl"),
    _int("Hung", "hunger"),
    _int("Thir", "thirst"),
    _int("Drnk", "drunk"),
    _int("Str ", "strength"),
    _int("Int ", "intelligence"),
    _int("Wis ", "wisdom"),
    _int("Dex ", "dexterity"),
    _int("Con ", "constitution"),
    _int("Cha ", "charisma"),
    _int("Cool", "con_cooldown"),
    _int("Scoo", "con_sdcooldown"),
    _int("Ac  ", "armor"),
    _int("Abso", "absorbs"),
    _int("INGl", "ingest_learned"),
    _int("Upgr", "upgrade"),
    _skill_number("Forg", "forgetting"),
    _int("Forc", "forget_count"),
    _int("Kaio", "kaioken"),
    _int("Gold", "gold"),
    _int("Bank", "bank_gold"),
    _llong("Exp ", "exp"),
    _int("Tcla", "transclass"),
    _number64("Mexp", "molt_exp"),
    _number64("Majm", "majinizer"),
    _int("Mlvl", "molt_level"),
    _int("Fisd", "accuracy_mod"),
    _int("Pole", "accuracy"),
    _ENUM("Prff", "fight_preference", FightPreference, None, none=0),
    _language("Spek"),
    _int("Olc ", "olc_zone"),
    _int("Gaun", "gauntlet"),
    _genome("Geno", 0),
    _genome("Gen1", 1),
    _ENUM("Posi", "position", Position, Position.STANDING),
    _int("LFPC", "life_percent"),
    _number64("Bpl ", "base_pl"),
    _number64("Bki ", "base_ki"),
    _number64("Bst ", "base_st"),
    _place("Droo", "death_room"),
    _ENUM("Hrl ", "hair_length", HairLength, HairLength.BALD),
    _ENUM("Hrs ", "hair_style", HairStyle, HairStyle.NONE),
    _ENUM("Hrc ", "hair_color", HairColor, HairColor.NONE),
    _ENUM("Skn ", "skin", SkinColor, SkinColor.WHITE),
    _ENUM("Eye ", "eyes", EyeColor, EyeColor.BLUE),
    _ENUM("Phas", "distinguishing_feature", DistinguishingFeature, DistinguishingFeature.EYE),
    _int("Fury", "fury"),
    _place("Rad1", "buoy_1"),
    _place("Rad2", "buoy_2"),
    _place("Rad3", "buoy_3"),
    _llong("Lpla", "last_played"),
    _llong("Lint", "last_interest"),
    _llong("Deat", "death_time"),
    _llong("Rtim", "reward_time"),
    _int("Boos", "boosts"),
    _int("Maji", "majinize"),
    _int("Blss", "bless_level"),
    _llong("Boam", "read_mortal_board"),
    _llong("Boai", "read_immortal_board"),
    _llong("Boac", "read_request_board"),
    _llong("Boad", "read_punishment_board"),
    _llong("Boab", "read_builder_board"),
    _int("Lira", "right_arm"),
    _int("Lila", "left_arm"),
    _int("Lirl", "right_leg"),
    _int("Lill", "left_leg"),
    _int("RPP ", "rpp"),
    _int("RBan", "rpp_bank"),
    _int("Supp", "suppression"),
    _int("Sups", "suppressed"),
    _int("Trp ", "total_rpp"),
    _int("Deac", "death_count"),
    _int("Trag", "agility_training"),
    _int("Trco", "constitution_training"),
    _int("Trin", "intelligence_training"),
    _int("Trsp", "speed_training"),
    _int("Trst", "strength_training"),
    _int("Trwi", "wisdom_training"),
    _int("Phse", "star_phase"),
    _race("Mimi", "mimic", None),
    _int("Slot", "skill_slots"),
    _int("Tgro", "tail_growth"),
    _text("rDis", "rdisplay"),
    _int("Rela", "relax_count"),
    _skills("Skil", "skills"),
    _bonuses("Bonu"),
    _skills("SklB", "skill_bonuses"),
    _affects("Affs"),
    _colors("Colr"),
    _practices("Lern", written=False),
    _old_max("Hit ", "max_hit"),
    _old_max("Mana", "max_mana"),
    _old_max("Move", "max_move"),
    _old_max("Ki  ", "max_ki"),
    _passed_over("LF  "),
    _passed_over("Affv", list_follows=True),
    *(_passed_over(t) for t in _MEANING_NOTHING),
)
_BY_TAG = {t.tag: t for t in _TAGS}
_FIELDS: dict[str, Any] = {}
for _t in _TAGS:
    if _t.field and _t.field not in _FIELDS:
        _FIELDS[_t.field] = _t.annotation


def _document_fields() -> dict[str, Any]:
    # key: whose it is, the name in lower case, as their file's is; then a field for each tag (None: no line)
    return {"key": (str, ...), **{name: (annotation | None, None) for name, annotation in _FIELDS.items()}}


CharacterDocument = cast("type[BaseModel]", create_model("CharacterDocument", __base__=FileModel, **_document_fields()))


def _race_of(found: Mapping[str, Any]) -> Race:
    name = found.get("race")
    return (Race.by_id(PFDEF_RACE) or Race.HUMAN) if name is None else _race_named(name)


def _genome_names(race: Race, numbers: list[int]) -> list[str]:
    """What the reader makes of Geno and Gen1 for the race: a mutant's mutations, a bio-android's genomes."""
    out: list[str] = []
    for n in numbers:
        if race is Race.MUTANT and (mutation := Mutation.by_id(n)) is not None:
            out.append(name_of(mutation))
        elif race is Race.BIO and (genome := genome_by_id(n)) is not None:
            out.append(genome.key)
    return out


def _genome_numbers(race: Race, names: list[str]) -> list[int]:
    if race is Race.MUTANT:
        return [member_named(Mutation, n, "mutation").id for n in names]
    return [genome_id(_race_named(n)) for n in names]


def character_document(key: str, text: str) -> BaseModel:
    """A player file's text as a document, read as dbat.legacy.pfile reads it; LoadError if it is damaged where the
    reader would fail."""
    reader = TextReader(f"the player file of {key}", text)
    found: _Found = {}
    while (line := reader.line()) is not None:
        if len(line) < 4:
            continue
        t = _BY_TAG.get(line[:4])
        if t is not None:
            t.read(found, line, reader)
    numbers = found.pop("_genomes", None)
    if numbers is not None and (genomes := _genome_names(_race_of(found), numbers)):
        found["genomes"] = genomes
    return CharacterDocument.model_validate({"key": key, **found})


def pfile_text(document: BaseModel) -> str:
    """The player file the document is, as the game wrote it."""
    held = document.__dict__
    out: list[str] = []
    for t in _TAGS:
        if t.write is None:
            continue
        if (value := held.get(t.field)) is None:
            if t.none_as is not None:
                out.append(t.write(t.tag, t.none_as))
            continue
        if t.field == "genomes":
            value = _genome_numbers(_race_of(held), value)
        out.append(t.write(t.tag, value))
    return "".join(out)


# ---- the player index ----


class PlayerEntryFile(FileModel):
    """A player's entry in the player index (plrfiles/index)."""

    number: int  # their id
    name: str
    level: int = 0
    flags: list[str]
    last_logon: int = 0
    admin_level: str = "mortal"
    ship: int = 0
    ship_room: int = 0
    played: int = 0


class PlayerIndexDocument(FileModel):
    """The player index, its entries in their order (there is one, or none: no index file)."""

    players: list[PlayerEntryFile]


def index_document(table: list[PlayerIndexEntry]) -> PlayerIndexDocument:
    """The index as its file has it: every player with a name."""
    return PlayerIndexDocument(players=[
        PlayerEntryFile(number=p.id, name=p.name, level=p.level, flags=flag_names(p.flags), last_logon=p.last,
                        admin_level=p.admlevel.name.lower(), ship=p.ship, ship_room=p.shiproom, played=p.played)
        for p in table if p.name])  # fmt: skip


def _admin_level(name: str) -> AdminLevel:
    level = AdminLevel.__members__.get(name.upper())
    if level is None or name != name.lower():
        raise BadDocument(f"there is no admin level {name!r}")
    return level


def entry_of(document: PlayerEntryFile) -> PlayerIndexEntry:
    p = PlayerIndexEntry()
    p.id, p.name, p.level = document.number, document.name, document.level
    p.last, p.played = document.last_logon, document.played
    p.flags = PindexFlag.from_names(document.flags)
    p.admlevel = _admin_level(document.admin_level)
    p.ship, p.shiproom = document.ship, document.ship_room
    return p


# ---- aliases and script variables ----


class AliasFile(FileModel):
    alias: str
    replacement: str  # as typed, without the space the game puts before it
    type: str = "simple"  # or "complex": more than one command, or a $ variable


class AliasesDocument(FileModel):
    key: str  # whose: the name in lower case
    aliases: list[AliasFile]


def aliases_document(key: str, aliases: list[Alias]) -> AliasesDocument:
    return AliasesDocument(key=key, aliases=[
        AliasFile(alias=a.alias, replacement=a.replacement[1:], type="simple" if a.type == ALIAS_SIMPLE else "complex")
        for a in aliases])  # fmt: skip


def aliases_of(document: AliasesDocument) -> list[Alias]:
    return [
        Alias(
            alias=a.alias, replacement=" " + a.replacement, type=ALIAS_SIMPLE if a.type == "simple" else ALIAS_COMPLEX
        )
        for a in document.aliases
    ]


class VariableFile(FileModel):
    name: str
    context: int = 0
    value: str


class VariablesDocument(FileModel):
    key: str
    variables: list[VariableFile]


def variables_document(key: str, rows: list[tuple[str, str, int]]) -> VariablesDocument:
    """From dbat.legacy.script_vars.loads()'s rows: name, value and context."""
    return VariablesDocument(key=key, variables=[VariableFile(name=n, context=c, value=v) for n, v, c in rows])


def variables_text(document: VariablesDocument) -> str:
    return "".join(f"{v.name} {v.context:d} {v.value}\n" for v in document.variables)


# ---- introductions, sense memory and the lockout list ----


class IntroFile(FileModel):
    name: str  # who they've been introduced to
    called: str | None = None  # what they call them (None: the line had nothing after the name)


class IntrosDocument(FileModel):
    key: str
    introductions: list[IntroFile]


def intros_document(key: str, text: str) -> IntrosDocument:
    """An introductions file's lines, each as it is (dbat.legacy.intros reads them from intros_text())."""
    rows: list[IntroFile] = []
    for line in split_lines(text):
        name, space, called = line.partition(" ")
        rows.append(IntroFile(name=name, called=called if space else None))
    return IntrosDocument(key=key, introductions=rows)


def intros_text(document: IntrosDocument) -> str:
    return "".join(f"{i.name}\n" if i.called is None else f"{i.name} {i.called}\n" for i in document.introductions)


class SensesDocument(FileModel):
    key: str
    sensed: list[int]  # players' ids and mobs' numbers, as the file mixes them; the newest last


def senses_document(key: str, ids: list[int]) -> SensesDocument:
    return SensesDocument(key=key, sensed=ids)


def senses_text(document: SensesDocument) -> str:
    return "".join(f"{n:d}\n" for n in document.sensed)


class LockoutLine(FileModel):
    line: str  # a name locked out, as written (what follows the name means nothing)


class LockoutDocument(FileModel):
    """The lockout list, its lines in their order (there is one, or none: no lockout file)."""

    lines: list[LockoutLine]


def lockout_document(text: str) -> LockoutDocument:
    return LockoutDocument(lines=[LockoutLine(line=line) for line in split_lines(text)])


def lockout_text(document: LockoutDocument) -> str:
    return "".join(f"{d.line}\n" for d in document.lines)
