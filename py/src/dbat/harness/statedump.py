"""statedump.txt, as tools/statedump.cpp writes it: a canonical text dump of what the boot loaded, compared with the
C++'s (PORT_HISTORY.md §9.1, P2). Ported a section at a time, as the loaders are; SECTIONS lists those done."""

from __future__ import annotations

import math
from collections.abc import Callable
from decimal import Decimal
from typing import TextIO

from dbat.consts import (
    NUM_CLASSES,
    NUM_OBJ_VAL_POSITIONS,
    SAVING_WILL,
    SKILL_LANG_COMMON,
    Apply,
    Direction,
    WearSlot,
)
from dbat.dg.program import Program
from dbat.dg.scripts import ScriptData
from dbat.entities import Zone
from dbat.entities.location import Location
from dbat.flags import FLAG_WORDS, GameFlag
from dbat.legacy.hcontrol import house_flags_number
from dbat.legacy.reset_commands import to_commands
from dbat.structs import ExtraDescription, GameWorld
from dbat.util.cint import int16
from dbat.util.encoding import encode
from dbat.vnum import raw_or_none, trig_vnum

__all__ = ["SECTIONS", "section_of", "state_dump"]


def text(s: str) -> str:
    """A text, short, or as its length and FNV-1a hash (of its bytes, as the C++ has them)."""
    data = encode(s)
    if len(data) <= 60 and "\r" not in s and "\n" not in s:
        return f"'{s}'"
    h = 14695981039346656037
    for c in data:
        h = ((h ^ c) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
    return f"<{len(data):d} bytes {h:016x}>"


def shortest(v: float) -> str:
    """v as the C++ dump printed a double: its shortest round-trip digits, fixed or scientific, whichever is shorter
    (fixed on a tie)."""
    if not math.isfinite(v):
        return ("-" if v < 0 else "") + ("inf" if math.isinf(v) else "nan")
    if v == 0:
        return "-0" if math.copysign(1.0, v) < 0 else "0"
    _, digit_tuple, exponent = Decimal(repr(abs(v))).normalize().as_tuple()
    assert isinstance(exponent, int)
    digits = "".join(map(str, digit_tuple))
    point = len(digits) + exponent  # where the decimal point goes in digits
    if exponent >= 0:
        fixed = digits + "0" * exponent
    elif point > 0:
        fixed = digits[:point] + "." + digits[point:]
    else:
        fixed = "0." + "0" * -point + digits
    e = point - 1
    scientific = digits[0] + ("." + digits[1:] if len(digits) > 1 else "") + ("e-" if e < 0 else "e+") + f"{abs(e):02d}"
    return ("-" if v < 0 else "") + (fixed if len(fixed) <= len(scientific) else scientific)


def bits(flags: GameFlag) -> str:
    return ",".join(str(flags.word(i)) for i in range(FLAG_WORDS))


def _span(z: Zone) -> str:
    return f"{z.numbers.bot}-{z.numbers.top}" if z.numbers is not None else "none"


def zones(g: GameWorld, out: TextIO) -> None:
    for z in g.zones.all():
        out.write(
            f"zone {z.number} {text(z.name)} builders {text(z.builders)} life {z.lifespan} age {z.age} rooms "
            f"{_span(z)} mode {z.reset_mode} levels {z.min_level}-{z.max_level} flags {bits(z.zone_flags)}\n"
        )
        # a command without a global name or value has none: "(null)", as the char * had it
        for c in [*z.commands_read, *(c for room in z.rooms() for c in to_commands(room))]:
            out.write(
                f"  {c.command} if {int(c.if_flag)} {c.arg1} {c.arg2} {c.arg3} {c.arg4} {c.arg5} "
                f"{'(null)' if not c.sarg1 else text(c.sarg1)} {'(null)' if not c.sarg2 else text(c.sarg2)}\n"
            )


def ex_descs(descs: list[ExtraDescription], out: TextIO) -> None:
    for e in descs:
        out.write(f"  extra {text(e.keyword)} {text(e.description)}\n")


def scripts(protos: list[trig_vnum], out: TextIO) -> None:
    if protos:
        out.write("  triggers" + "".join(f" {t.value:d}" for t in protos) + "\n")


def rooms(g: GameWorld, out: TextIO) -> None:
    for vnum, r in g.rooms.visit():
        out.write(
            f"room {vnum} zone {r.zone.number.value if r.zone is not None else -1} sector {r.sector_type.id} flags "
            f"{bits(r.room_flags)} light {r.light} timed {r.timed} dmg {r.dmg} gravity {r.gravity} geffect "
            f"{r.geffect} "
            f"func {int(r.func is not None)}\n"
        )
        out.write(f"  {text(r.name)} {text(r.description)}\n")
        for d in Direction:
            e = r.exit(d)
            if e is not None:
                out.write(
                    f"  exit {d.id} to {raw_or_none(e.to_room.vnum)} key {raw_or_none(e.key)} info "
                    f"{int16(e.exit_info.word(0))} dc {e.dclock} {e.dchide} {e.dcskill.id if e.dcskill else 0} "
                    f"{e.dcmove} save {e.failsavetype} {e.dcfailsave} "
                    f"fail {raw_or_none(e.failroom.vnum)} {raw_or_none(e.totalfailroom.vnum)} {text(e.keyword)} "
                    f"{text(e.general_description)}\n"
                )
        ex_descs(r.ex_description, out)
        scripts(r.proto_script, out)
        here = ""
        for id_ in r.contents.ids():
            o = g.objects.find(id_)
            if o is not None:
                here += f" o{raw_or_none(o.item_number)}"
        for id_ in r.people.ids():
            c = g.characters.find(id_)
            if c is not None:
                here += f" m{raw_or_none(c.mob_vnum()) if c.is_npc() else -1}"
        if here:
            out.write(f"  holds{here}\n")


def mobiles(g: GameWorld, out: TextIO) -> None:
    for vnum, m in g.mob_prototypes.visit():
        ix = g.mob_prototypes.find(vnum)
        out.write(
            f"mob {vnum} func {int(ix is not None and ix.func is not None)} {text(m.short_descr)} level "
            f"{m.total_level()} race {m.race.id} class {m.sensei.id} sex {m.sex.id} size "
            f"{m.size.id if m.size is not None else -1} align {m.alignment} pos "
            f"{m.position.id}/{m.mob_specials.default_pos.id}\n"
        )
        out.write(
            f"  hit {m.max_hit} ki {0} move {m.max_move} gold {m.gold} exp {m.exp} armor {m.armor} race_level "
            f"{m.race_level} class_level {m.level} adj {m.level_adj} "
            f"speaking {SKILL_LANG_COMMON}\n"
        )
        r, a = m.real_abils, m.aff_abils
        out.write(
            f"  abils {r.str} {r.intel} {r.wis} {r.dex} {r.con} {r.cha} aff {a.str} {a.intel} {a.wis} {a.dex} {a.con} "
            f"{a.cha} dice {m.mob_specials.damnodice}d{m.mob_specials.damsizedice} attack "
            f"{m.mob_specials.attack_type}\n"
        )
        out.write(f"  act {bits(m.mob_flags)} affected {bits(m.affected_by)}\n")  # pyright: ignore[reportArgumentType]
        # (no skills line: a prototype has no player data, which is where skills are kept)
        for af in m.affected:
            out.write(f"  affect {af.type.id if af.type else 0:d} {af.duration:d} {af.modifier:d} {af.location.id:d}\n")
        scripts(m.proto_script, out)


def objects(g: GameWorld, out: TextIO) -> None:
    for vnum, o in g.object_prototypes.visit():
        values = "".join(f" {v:d}" for v in o.value[:NUM_OBJ_VAL_POSITIONS])
        out.write(
            f"obj {vnum} func {int(o.func is not None)} {text(o.short_description)} type {o.type_flag.id} weight "
            f"{o.weight} cost {o.cost}/{o.cost_per_day} level {o.level} size {o.size.id} timer {o.timer} "
            f"values{values}\n"
        )
        out.write(f"  extra {bits(o.extra_flags)} wear {bits(o.wear_flags)} affects {bits(o.bitvector)}\n")  # pyright: ignore[reportArgumentType]
        for af in o.affected:
            if af.location is not Apply.NONE or af.modifier:
                out.write(f"  apply {af.location.id:d} {af.modifier:d} {af.specific:d}\n")
        for i, spell in enumerate(o.spellbook):
            if spell.spellname:
                out.write(f"  spell {i:d} {spell.spellname:d} {spell.pages:d}\n")
        ex_descs(o.ex_description, out)
        scripts(o.proto_script, out)


def triggers(g: GameWorld, out: TextIO) -> None:
    for vnum, ix in g.trigger_prototypes.visit():
        t = ix
        p = t.program
        assert p is None or isinstance(p, Program)
        out.write(
            f"trig {vnum} {text(t.name)} attach {t.attach_type.id} types {t.trigger_type} narg {t.narg} arg "
            f"{text(t.arglist)} runs {int(p is not None and p.runs())} lines {len(p.lines) if p is not None else 0}\n"
        )


def help_(g: GameWorld, out: TextIO) -> None:
    for h in g.help_table:
        out.write(f"help {text(h.keywords)} dup {h.duplicate:d} level {h.min_level:d} {text(h.entry)}\n")
    for i, entry in enumerate(g.context_help_list):
        if entry:
            out.write(f"context {i:d} {text(entry)}\n")


_SOCIAL_MESSAGES = (
    "char_no_arg",
    "others_no_arg",
    "char_found",
    "others_found",
    "vict_found",
    "char_body_found",
    "others_body_found",
    "vict_body_found",
    "not_found",
    "char_auto",
    "others_auto",
    "char_obj_found",
    "others_obj_found",
)


def socials(g: GameWorld, out: TextIO) -> None:
    for i in range(g.top_of_socialt + 1):
        s = g.soc_mess_list[i]
        out.write(
            f"social {s.act_nr:d} {text(s.command)} as {text(s.sort_as)} hide {s.hide:d} "
            f"pos {s.min_victim_position.id:d}/{s.min_char_position.id:d} level {s.min_level_char:d}\n"
        )
        for name in _SOCIAL_MESSAGES:
            m = getattr(s, name)
            out.write(f"  {'(null)' if m is None else text(m)}\n")


def tables(g: GameWorld, out: TextIO) -> None:
    out.write(f"levels {text(g.level_version)} {g.level_vernum:d}\n")
    for sv in range(SAVING_WILL + 1):
        out.write(f"  saves {sv:d}" + "".join(f" {g.save_classes[sv][c]:d}" for c in range(NUM_CLASSES)) + "\n")
    out.write("  basehit" + "".join(f" {g.basehit_classes[c]:d}" for c in range(NUM_CLASSES)) + "\n")
    for b in g.ban_list:
        out.write(f"ban {text(b.site)} type {b.type.id:d} date {b.date:d} by {text(b.name)}\n")
    for name in g.invalid_list:
        out.write(f"invalid {text(name)}\n")
    for d in g.disabled:
        command = text(d.command.name) if d.command is not None else "(null)"
        out.write(f"disabled {command} sub {d.subcmd:d} by {text(d.disabled_by)} level {d.level:d}\n")
    for a in g.assemblies:
        out.write(f"assembly {a.lVnum.value:d} type {a.uchAssemblyType.id:d} components {len(a.components):d}\n")
    for i in range(25):
        if g.topname[i]:  # none before the toplist loads, which is after the dump
            out.write(f"top {i:d} {text(g.topname[i])} {g.toppoint[i]:d}\n")
    t = g.time_info
    shadow_dragons: list[Location] = [getattr(g, f"SHADOW_DRAGON{n}") for n in range(1, 8)]
    dragons = " ".join(f"{raw_or_none(v.vnum):d}" for v in shadow_dragons)
    out.write(
        f"time {t.hours:d} {t.day:d} {t.month:d} {t.year:d} era {g.ERAPLAYERS:d} selfish {g.SELFISHMETER:d} "
        f"dballs {g.dballtime:d} dragons {dragons}\n"
    )
    for name, field in (
        ("background", "background"),
        ("credits", "credits"),
        ("handbook", "handbook"),
        ("help", "help"),
        ("ihelp", "ihelp"),
        ("immlist", "immlist"),
        ("imotd", "imotd"),
        ("info", "info"),
        ("motd", "motd"),
        ("news", "news"),
        ("policies", "policies"),
        ("wizlist", "wizlist"),
        ("greetansi", "GREETANSI"),
        ("greetings", "GREETINGS"),
    ):
        out.write(f"text {name} {text(getattr(g, field))}\n")


def houses(g: GameWorld, out: TextIO) -> None:
    for h in g.houses:
        guests = "".join(f" {guest}" for guest in h.guests)
        out.write(
            f"house {raw_or_none(h.vnum)} atrium {raw_or_none(h.atrium.vnum)} exit {h.exit_num} built {h.built_on} "
            f"mode {h.mode.id} owner {h.owner} paid {h.last_payment} bits {house_flags_number(h.bitvector)} by "
            f"{h.builtby} "
            f"guests{guests}\n"
        )


def mail(g: GameWorld, out: TextIO) -> None:
    """The letters waiting, in the order they will be received."""
    for m in g.mail:
        out.write(f"letter to {m.to} from {m.from_} at {m.time} {text(m.text)}\n")


def boards(g: GameWorld, out: TextIO) -> None:
    for b in g.bboards:
        for n, m in enumerate(b.messages):
            out.write(f"board {b.vnum} message {n} at {m.timestamp} {text(m.subject)} {text(m.data)}\n")


def _ids(ids: list[int]) -> str:
    return "".join(f" {i}" for i in ids)


def _script_of(g: GameWorld, sc: ScriptData | None, out: TextIO) -> None:
    """What a script attached to an instance holds: its triggers' vnums and its global variables, newest first."""
    if sc is None:
        return
    vnums = ""
    for t in sc.triggers:
        vnums += f" {t.vnum()}"
    out.write(f"  script types {sc.types} purged 0 triggers{vnums}\n")
    for v in sc.global_vars:
        out.write(f"  var {text(v.name)} {text(v.value)} context {v.context}\n")


def world(g: GameWorld, out: TextIO) -> None:
    """The world's counters: the RNG, the next ids, and how many instances each prototype has."""
    out.write(
        f"world seed {g.rng_seed} mob_id {g.max_mob_id} obj_id {g.max_obj_id} trig_id {g.max_trig_id} assassins "
        f"{g.number_of_assassins} boot {g.boot_time} resets {len(g.reset_q)}\n"
    )
    for vnum, ix in g.mob_prototypes.visit():
        if ix.number:
            out.write(f"count mob {vnum} {ix.number}\n")
    for vnum, oix in g.object_prototypes.visit():
        if oix.number:
            out.write(f"count obj {vnum} {oix.number}\n")
    for vnum, tix in g.trigger_prototypes.visit():
        if tix.number:
            out.write(f"count trig {vnum} {tix.number}\n")


def object_instances(g: GameWorld, out: TextIO) -> None:
    """Every object, newest first: where it is and what it is now."""
    for id_, o in g.objects.visit():
        out.write(
            f"object {id_} vnum {raw_or_none(o.item_number)} room {raw_or_none(o.location.vnum)} in "
            f"{o.in_obj.id if o.in_obj is not None else 0} carried "
            f"{o.carried_by.id if o.carried_by is not None else 0} worn {o.worn_by.id if o.worn_by is not None else 0} "
            f"on {o.worn_on.id if o.worn_on is not None else -1} loaded {raw_or_none(o.room_loaded.vnum)} "
            f"{text(o.short_description)}\n"
        )
        out.write(
            f"  type {o.type_flag.id} level {o.level} weight {o.weight} cost {o.cost}/{o.cost_per_day} timer "
            f"{o.timer} size {o.size.id} unique {o.unique_id} generation {o.generation} "
            f"lload {o.lload} values{_ids(o.value)}\n"
        )
        out.write(
            f"  extra {bits(o.extra_flags)} wear {bits(o.wear_flags)} affects {bits(o.bitvector)} name {text(o.name)} "
            f"desc {text(o.description)} healcharge {o.healcharge} foob {o.foob} posted "
            f"{o.posted_to_uid or 0}/{o.posttype}\n"
        )
        for a in o.affected:
            if a.location is not Apply.NONE or a.modifier:
                out.write(f"  apply {a.location.id} {a.modifier} {a.specific}\n")
        if o.contains:
            out.write(f"  contains{_ids(o.contains.ids())}\n")
        scripts(o.proto_script, out)
        _script_of(g, o.script, out)


def char_instances(g: GameWorld, out: TextIO) -> None:
    """Every character, newest first."""
    for id_, c in g.characters.visit():
        out.write(
            f"char {id_} vnum {raw_or_none(c.nr)} room {raw_or_none(c.location.vnum)} "
            f"home {raw_or_none(c.hometown.vnum)} pos {c.position.id} level {c.level} race {c.race.id} "
            f"class {c.sensei.id} sex {c.sex.id} size "
            f"{c.size.id if c.size is not None else -1} "
            f"align {c.alignment} {text(c.short_descr)}\n"
        )
        out.write(
            f"  base {c.basepl} {c.baseki} {c.basest} max {c.max_hit} {c.max_mana} {c.max_move} {c.max_ki} "
            f"health {shortest(c.health)} energy {shortest(c.energy)} stamina {shortest(c.stamina)} "
            f"life {shortest(c.life)} suppression {c.suppression}\n"
        )
        out.write(
            f"  gold {c.gold} exp {c.exp} looks {c.hairl.id} {c.hairs.id} {c.hairc.id} {c.skin.id} {c.eye.id} "
            f"height {c.height} weight {c.weight} carry {c.carry_weight} {c.carry_items} "
            f"lastpl {c.lastpl} timer {c.timer} cooldown {c.cooldown}\n"
        )
        t, r, a = c.time, c.real_abils, c.aff_abils
        out.write(
            f"  time {t.birth} {t.created} {t.maxage} {t.logon} {t.played} abils {r.str} {r.intel} {r.wis} {r.dex} "
            f"{r.con} {r.cha} aff {a.str} {a.intel} {a.wis} {a.dex} {a.con} "
            f"{a.cha}\n"
        )
        out.write(
            f"  act {bits(c.mob_flags)} affected {bits(c.affected_by)} body {bits(c.bodyparts)} armor {c.armor}\n"
        )
        eq = "".join(f" {i.id}={e.id}" for i in WearSlot if (e := c.worn.get(i)) is not None)
        if eq:
            out.write(f"  equipment{eq}\n")
        if c.carrying:
            out.write(f"  carrying{_ids(c.carrying.ids())}\n")
        for af in c.affected:
            out.write(f"  affect {af.type.id if af.type else 0} {af.duration} {af.modifier} {af.location.id}\n")
        scripts(c.proto_script, out)
        _script_of(g, c.script, out)


# The sections in the order the C++ writes them, by the first word of their lines; those ported so far have a
# writer. A section's indented lines belong to the line before them.
SECTIONS: list[tuple[str, tuple[str, ...], Callable[[GameWorld, TextIO], None] | None]] = [
    ("zones", ("zone",), zones),
    ("rooms", ("room",), rooms),
    ("mobiles", ("mob",), mobiles),
    ("objects", ("obj",), objects),
    ("triggers", ("trig",), triggers),
    ("help", ("help", "context"), help_),
    ("socials", ("social",), socials),
    ("tables", ("levels", "ban", "invalid", "disabled", "assembly", "top", "time", "text"), tables),
    ("houses", ("house",), houses),
    ("mail", ("letter",), mail),
    ("boards", ("board",), boards),
    ("world", ("world", "count"), world),
    ("objects instances", ("object",), object_instances),
    ("characters", ("char",), char_instances),
]


def section_of(dump: str) -> dict[str, list[str]]:
    """A dump's lines by section."""
    by_word = {w: name for name, words, _ in SECTIONS for w in words}
    out: dict[str, list[str]] = {name: [] for name, _, _ in SECTIONS}
    current = None
    for ln in dump.splitlines(keepends=True):
        if not ln.startswith(" "):
            current = by_word.get(ln.split(" ", 1)[0].rstrip("\n"))
        if current is None:
            raise ValueError(f"a line of no section: {ln!r}")
        out[current].append(ln)
    return out


def state_dump(g: GameWorld, path: str) -> list[str]:
    """Writes the ported sections to path; returns their names."""
    done: list[str] = []
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as out:
        for name, _, write in SECTIONS:
            if write is not None:
                write(g, out)
                done.append(name)
    return done
