"""statedump.txt, as tools/statedump.cpp writes it: a canonical text dump of what the boot loaded, compared with the
C++'s (PYTHON_PORT.md §9.1, P2). Ported a section at a time, as the loaders are; SECTIONS lists those done."""

from __future__ import annotations

from collections.abc import Callable
from typing import TextIO

from dbat.consts import (
    MAX_GUESTS,
    MAX_OBJ_AFFECT,
    NUM_CLASSES,
    NUM_CONTEXTS,
    NUM_OBJ_VAL_POSITIONS,
    SAVING_WILL,
    SPELLBOOK_SIZE,
)
from dbat.db.etc.hcontrol import house_flags_number
from dbat.dg.dg_lookup import obj_by_id
from dbat.dg.dg_scripts import trig_get_vnum
from dbat.dg.program import program
from dbat.entities.accessors import char_get_armor, char_get_cooldown
from dbat.entities.character_utils import (
    char_by_id,
    char_get_level,
    char_get_mob_vnum,
    char_get_skills_base,
    char_get_speaking,
    char_is_npc,
)
from dbat.entities.objects import obj_get_vnum
from dbat.flags import FLAG_WORDS, GameFlag
from dbat.io.files import encode
from dbat.skills import Skill
from dbat.structs import GameWorld, extra_descr_data, script_data
from dbat.util.cint import int16
from dbat.util.formatting import str_format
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


def bits(flags: GameFlag) -> str:
    return ",".join(str(flags.word(i)) for i in range(FLAG_WORDS))


def zones(g: GameWorld, out: TextIO) -> None:
    for z in g.zones.all():
        out.write(
            str_format(
                "zone {:d} {} builders {} life {:d} age {:d} rooms {:d}-{:d} mode {:d} levels {:d}-{:d} flags {}\n",
                z.number,
                text(z.name),
                text(z.builders),
                z.lifespan,
                z.age,
                z.bot,
                z.top,
                z.reset_mode,
                z.min_level,
                z.max_level,
                bits(z.zone_flags),  # pyright: ignore[reportArgumentType]
            )
        )
        for c in z.cmd:  # a command without a global name or value has none: "(null)", as the char * had it
            out.write(
                str_format(
                    "  {:c} if {:d} {:d} {:d} {:d} {:d} {:d} line {:d} {} {}\n",
                    c.command,
                    int(c.if_flag),
                    c.arg1,
                    c.arg2,
                    c.arg3,
                    c.arg4,
                    c.arg5,
                    c.line,
                    "(null)" if not c.sarg1 else text(c.sarg1),
                    "(null)" if not c.sarg2 else text(c.sarg2),
                )
            )


def ex_descs(descs: list[extra_descr_data], out: TextIO) -> None:
    for e in descs:
        out.write(f"  extra {text(e.keyword)} {text(e.description)}\n")


def scripts(protos: list[trig_vnum], out: TextIO) -> None:
    if protos:
        out.write("  triggers" + "".join(f" {t.value:d}" for t in protos) + "\n")


def rooms(g: GameWorld, out: TextIO) -> None:
    for vnum, r in g.rooms.visit():
        out.write(
            str_format(
                "room {:d} zone {:d} sector {:d} flags {} light {:d} timed {:d} dmg {:d} gravity {:d} geffect {:d} "
                "func {:d}\n",
                vnum,
                r.zone.number.value if r.zone is not None else -1,
                r.sector_type,
                bits(r.room_flags),  # pyright: ignore[reportArgumentType]
                r.light,
                r.timed,
                r.dmg,
                r.gravity,
                r.geffect,
                int(r.func is not None),
            )
        )
        out.write(f"  {text(r.name)} {text(r.description)}\n")
        for d, e in enumerate(r.dir_option):
            if e is not None:
                out.write(
                    str_format(
                        "  exit {:d} to {:d} key {:d} info {:d} dc {:d} {:d} {:d} {:d} save {:d} {:d} "
                        "fail {:d} {:d} {} {}\n",
                        d,
                        raw_or_none(e.to_room),
                        raw_or_none(e.key),
                        int16(e.exit_info.word(0)),
                        e.dclock,
                        e.dchide,
                        e.dcskill.id if e.dcskill else 0,
                        e.dcmove,
                        e.failsavetype,
                        e.dcfailsave,
                        raw_or_none(e.failroom),
                        raw_or_none(e.totalfailroom),
                        text(e.keyword),
                        text(e.general_description),
                    )
                )
        ex_descs(r.ex_description, out)
        scripts(r.proto_script, out)
        here = ""
        for id_ in r.contents.ids():
            o = obj_by_id(g, id_)
            if o is not None:
                here += str_format(" o{:d}", raw_or_none(obj_get_vnum(g, o)))
        for id_ in r.people.ids():
            c = char_by_id(g, id_)
            if c is not None:
                here += str_format(" m{:d}", raw_or_none(char_get_mob_vnum(g, c)) if char_is_npc(c) else -1)
        if here:
            out.write(f"  holds{here}\n")


def mobiles(g: GameWorld, out: TextIO) -> None:
    for vnum, m in g.mob_proto.visit():
        ix = g.mob_index.find(vnum)
        out.write(
            str_format(
                "mob {:d} func {:d} {} level {:d} race {:d} class {:d} sex {:d} size {:d} align {:d} pos {:d}/{:d}\n",
                vnum,
                int(ix is not None and ix.func is not None),
                text(m.short_descr),
                char_get_level(m),
                m.race.id,
                m.sensei.id,
                m.sex,
                m.size,
                m.alignment,
                m.position,
                m.mob_specials.default_pos,
            )
        )
        out.write(
            str_format(
                "  hit {:d} ki {:d} move {:d} gold {:d} exp {:d} armor {:d} race_level {:d} class_level {:d} adj {:d} "
                "speaking {:d}\n",
                m.max_hit,
                m.max_ki,
                m.max_move,
                m.gold,
                m.exp,
                m.armor,
                m.race_level,
                m.level,
                m.level_adj,
                char_get_speaking(m),
            )
        )
        r, a = m.real_abils, m.aff_abils
        out.write(
            str_format(
                "  abils {:d} {:d} {:d} {:d} {:d} {:d} aff {:d} {:d} {:d} {:d} {:d} {:d} dice {:d}d{:d} attack {:d}\n",
                r.str,
                r.intel,
                r.wis,
                r.dex,
                r.con,
                r.cha,
                a.str,
                a.intel,
                a.wis,
                a.dex,
                a.con,
                a.cha,
                m.mob_specials.damnodice,
                m.mob_specials.damsizedice,
                m.mob_specials.attack_type,
            )
        )
        out.write(f"  act {bits(m.mob_flags)} affected {bits(m.affected_by)}\n")  # pyright: ignore[reportArgumentType]
        skills = "".join(f" {i.id:d}={char_get_skills_base(m, i):d}" for i in Skill if char_get_skills_base(m, i))
        if skills:
            out.write(f"  skills{skills}\n")
        for af in m.affected:
            out.write(f"  affect {af.type.id if af.type else 0:d} {af.duration:d} {af.modifier:d} {af.location:d}\n")
        scripts(m.proto_script, out)


def objects(g: GameWorld, out: TextIO) -> None:
    for vnum, o in g.obj_proto.visit():
        ix = g.obj_index.find(vnum)
        values = "".join(f" {v:d}" for v in o.value[:NUM_OBJ_VAL_POSITIONS])
        out.write(
            str_format(
                "obj {:d} func {:d} {} type {:d} weight {:d} cost {:d}/{:d} level {:d} size {:d} timer {:d} values{}\n",
                vnum,
                int(ix is not None and ix.func is not None),
                text(o.short_description),
                o.type_flag,
                o.weight,
                o.cost,
                o.cost_per_day,
                o.level,
                o.size,
                o.timer,
                values,
            )
        )
        out.write(f"  extra {bits(o.extra_flags)} wear {bits(o.wear_flags)} affects {bits(o.bitvector)}\n")  # pyright: ignore[reportArgumentType]
        for af in o.affected[:MAX_OBJ_AFFECT]:
            if af.location or af.modifier:
                out.write(f"  apply {af.location:d} {af.modifier:d} {af.specific:d}\n")
        if o.sbinfo is not None:
            for i, spell in enumerate(o.sbinfo[:SPELLBOOK_SIZE]):
                if spell.spellname:
                    out.write(f"  spell {i:d} {spell.spellname:d} {spell.pages:d}\n")
        ex_descs(o.ex_description, out)
        scripts(o.proto_script, out)


def triggers(g: GameWorld, out: TextIO) -> None:
    for vnum, ix in g.trig_index.visit():
        t = ix.proto
        assert t is not None
        p = t.program
        assert p is None or isinstance(p, program)
        out.write(
            str_format(
                "trig {:d} {} attach {:d} types {:d} narg {:d} arg {} runs {:d} lines {:d}\n",
                vnum,
                text(t.name),
                t.attach_type,
                t.trigger_type,
                t.narg,
                text(t.arglist),
                int(p is not None and p.runs()),
                len(p.lines) if p is not None else 0,
            )
        )


def help_(g: GameWorld, out: TextIO) -> None:
    for h in g.help_table:
        out.write(f"help {text(h.keywords)} dup {h.duplicate:d} level {h.min_level:d} {text(h.entry)}\n")
    for i in range(NUM_CONTEXTS):
        if g.context_help_list[i]:
            out.write(f"context {i:d} {text(g.context_help_list[i])}\n")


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
            f"pos {s.min_victim_position:d}/{s.min_char_position:d} level {s.min_level_char:d}\n"
        )
        for name in _SOCIAL_MESSAGES:
            m = getattr(s, name)
            out.write(f"  {'(null)' if m is None else text(m)}\n")


def tables(g: GameWorld, out: TextIO) -> None:
    out.write(f"levels {text(g.level_version)} {g.level_vernum:d}\n")
    for sv in range(SAVING_WILL + 1):
        out.write(f"  saves {sv:d}" + "".join(f" {g.save_classes[sv][c]:d}" for c in range(NUM_CLASSES)) + "\n")
    out.write("  basehit" + "".join(f" {g.basehit_classes[c]:d}" for c in range(NUM_CLASSES)) + "\n")
    b = g.ban_list
    while b is not None:
        out.write(f"ban {text(b.site)} type {b.type:d} date {b.date:d} by {text(b.name)}\n")
        b = b.next
    for name in g.invalid_list:
        out.write(f"invalid {text(name)}\n")
    d = g.disabled_first
    while d is not None:
        command = text(d.command.command) if d.command is not None else "(null)"
        out.write(f"disabled {command} sub {d.subcmd:d} by {text(d.disabled_by)} level {d.level:d}\n")
        d = d.next
    for i in range(g.g_lNumAssemblies):
        a = g.g_pAssemblyTable[i]
        out.write(f"assembly {a.lVnum.value:d} type {a.uchAssemblyType:d} components {a.lNumComponents:d}\n")
    for i in range(25):
        if g.topname[i]:  # none before the toplist loads, which is after the dump
            out.write(f"top {i:d} {text(g.topname[i])} {g.toppoint[i]:d}\n")
    t = g.time_info
    dragons = " ".join(
        f"{raw_or_none(getattr(g, f'SHADOW_DRAGON{n}')):d}"
        for n in range(1, 8)  # pyright: ignore[reportUnknownArgumentType]
    )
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
    for i in range(g.num_of_houses):
        h = g.house_control[i]
        guests = "".join(str_format(" {:d}", h.guests[j]) for j in range(min(h.num_of_guests, MAX_GUESTS)))
        out.write(
            str_format(
                "house {:d} atrium {:d} exit {:d} built {:d} mode {:d} owner {:d} paid {:d} bits {:d} by {:d} "
                "guests{}\n",
                raw_or_none(h.vnum),
                raw_or_none(h.atrium),
                h.exit_num,
                h.built_on,
                h.mode,
                h.owner,
                h.last_payment,
                house_flags_number(h.bitvector),  # pyright: ignore[reportArgumentType]
                h.builtby,
                guests,
            )
        )


def mail(g: GameWorld, out: TextIO) -> None:
    """The letters waiting, in the order they will be received."""
    for m in g.mail:
        out.write(str_format("letter to {:d} from {:d} at {:d} {}\n", m.to, m.from_, m.time, text(m.text)))


def boards(g: GameWorld, out: TextIO) -> None:
    b = g.bboards
    while b is not None:
        n = 0
        m = b.messages
        while m is not None:
            out.write(
                str_format(
                    "board {:d} message {:d} at {:d} {} {}\n", b.vnum, n, m.timestamp, text(m.subject), text(m.data)
                )
            )
            n += 1
            m = m.next
        b = b.next


def _ids(ids: list[int]) -> str:
    return "".join(str_format(" {:d}", i) for i in ids)


def _script_of(g: GameWorld, sc: script_data | None, out: TextIO) -> None:
    """What a script attached to an instance holds: its triggers' vnums and its global variables, newest first."""
    if sc is None:
        return
    vnums = ""
    t = sc.trig_list
    while t is not None:
        vnums += str_format(" {:d}", trig_get_vnum(g, t))
        t = t.next
    out.write(str_format("  script types {:d} purged {:d} triggers{}\n", sc.types, int(sc.purged), vnums))
    for v in sc.global_vars:
        out.write(str_format("  var {} {} context {:d}\n", text(v.name), text(v.value), v.context))


def world(g: GameWorld, out: TextIO) -> None:
    """The world's counters: the RNG, the next ids, and how many instances each prototype has."""
    out.write(
        str_format(
            "world seed {:d} mob_id {:d} obj_id {:d} trig_id {:d} assassins {:d} boot {:d} resets {:d}\n",
            g.rng_seed,
            g.max_mob_id,
            g.max_obj_id,
            g.max_trig_id,
            g.number_of_assassins,
            g.boot_time,
            len(g.reset_q),
        )
    )
    for vnum, ix in g.mob_index.visit():
        if ix.number:
            out.write(str_format("count mob {:d} {:d}\n", vnum, ix.number))
    for vnum, oix in g.obj_index.visit():
        if oix.number:
            out.write(str_format("count obj {:d} {:d}\n", vnum, oix.number))
    for vnum, tix in g.trig_index.visit():
        if tix.number:
            out.write(str_format("count trig {:d} {:d}\n", vnum, tix.number))


def object_instances(g: GameWorld, out: TextIO) -> None:
    """Every object, newest first: where it is and what it is now."""
    for id_, o in g.objects.visit():
        out.write(
            str_format(
                "object {:d} vnum {:d} room {:d} in {:d} carried {:d} worn {:d} on {:d} loaded {:d} {}\n",
                id_,
                raw_or_none(o.item_number),
                raw_or_none(o.in_room),
                o.in_obj.id if o.in_obj is not None else 0,
                o.carried_by.id if o.carried_by is not None else 0,
                o.worn_by.id if o.worn_by is not None else 0,
                o.worn_on,
                raw_or_none(o.room_loaded),
                text(o.short_description),
            )
        )
        out.write(
            str_format(
                "  type {:d} level {:d} weight {:d} cost {:d}/{:d} timer {:d} size {:d} unique {:d} generation {:d} "
                "lload {:d} values{}\n",
                o.type_flag,
                o.level,
                o.weight,
                o.cost,
                o.cost_per_day,
                o.timer,
                o.size,
                o.unique_id,
                o.generation,
                o.lload,
                _ids(o.value),
            )
        )
        out.write(
            str_format(
                "  extra {} wear {} affects {} name {} desc {} healcharge {:d} foob {:d} posted {:d}/{:d}\n",
                bits(o.extra_flags),  # pyright: ignore[reportArgumentType]
                bits(o.wear_flags),  # pyright: ignore[reportArgumentType]
                bits(o.bitvector),  # pyright: ignore[reportArgumentType]
                text(o.name),
                text(o.description),
                o.healcharge,
                o.foob,
                o.posted_to_uid,
                o.posttype,
            )
        )
        for a in o.affected:
            if a.location or a.modifier:
                out.write(str_format("  apply {:d} {:d} {:d}\n", a.location, a.modifier, a.specific))
        if o.contains:
            out.write(f"  contains{_ids(o.contains.ids())}\n")
        scripts(o.proto_script, out)
        _script_of(g, o.script, out)


def char_instances(g: GameWorld, out: TextIO) -> None:
    """Every character, newest first."""
    for id_, c in g.characters.visit():
        out.write(
            str_format(
                "char {:d} vnum {:d} room {:d} home {:d} pos {:d} level {:d} race {:d} class {:d} sex {:d} size {:d} "
                "align {:d} {}\n",
                id_,
                raw_or_none(c.nr),
                raw_or_none(c.in_room),
                raw_or_none(c.hometown),
                c.position,
                c.level,
                c.race.id,
                c.sensei.id,
                c.sex,
                c.size,
                c.alignment,
                text(c.short_descr),
            )
        )
        out.write(
            str_format(
                "  base {:d} {:d} {:d} max {:d} {:d} {:d} {:d} health {} energy {} stamina {} life {} "
                "suppression {:d}\n",
                c.basepl,
                c.baseki,
                c.basest,
                c.max_hit,
                c.max_mana,
                c.max_move,
                c.max_ki,
                c.health,
                c.energy,
                c.stamina,
                c.life,
                c.suppression,
            )
        )
        out.write(
            str_format(
                "  gold {:d} exp {:d} looks {:d} {:d} {:d} {:d} {:d} height {:d} weight {:d} carry {:d} {:d} "
                "lastpl {:d} timer {:d} cooldown {:d}\n",
                c.gold,
                c.exp,
                c.hairl,
                c.hairs,
                c.hairc,
                c.skin,
                c.eye,
                c.height,
                c.weight,
                c.carry_weight,
                c.carry_items,
                c.lastpl,
                c.timer,
                char_get_cooldown(c),
            )
        )
        t, r, a = c.time, c.real_abils, c.aff_abils
        out.write(
            str_format(
                "  time {:d} {:d} {:d} {:d} {:d} abils {:d} {:d} {:d} {:d} {:d} {:d} aff {:d} {:d} {:d} {:d} {:d} "
                "{:d}\n",
                t.birth,
                t.created,
                t.maxage,
                t.logon,
                t.played,
                r.str,
                r.intel,
                r.wis,
                r.dex,
                r.con,
                r.cha,
                a.str,
                a.intel,
                a.wis,
                a.dex,
                a.con,
                a.cha,
            )
        )
        out.write(
            str_format(
                "  act {} affected {} body {} armor {:d}\n",
                bits(c.mob_flags),  # pyright: ignore[reportArgumentType]
                bits(c.affected_by),  # pyright: ignore[reportArgumentType]
                bits(c.bodyparts),  # pyright: ignore[reportArgumentType]
                char_get_armor(c),
            )
        )
        eq = "".join(str_format(" {:d}={:d}", i, e.id) for i, e in enumerate(c.equipment) if e is not None)
        if eq:
            out.write(f"  equipment{eq}\n")
        if c.carrying:
            out.write(f"  carrying{_ids(c.carrying.ids())}\n")
        for af in c.affected:
            out.write(
                str_format(
                    "  affect {:d} {:d} {:d} {:d}\n",
                    af.type.id if af.type else 0,
                    af.duration,
                    af.modifier,
                    af.location,
                )
            )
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
