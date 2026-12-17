# DBAT → Python Port: History

How the game went from C++ to Python, from November to December 2026: the first design, the plan and the results of
each piece of work, and the decisions with their dates. **Nothing here is kept up to date.** How the game works now,
and what comes next, is in [PYTHON_PORT.md](PYTHON_PORT.md).

- **§0 to §7 and §9.2 are the first design and the first route.** Much of it was written before the one-for-one port
  was decided on, and before we knew of libraries such as telnetlib3, so parts of it are wrong or were built
  differently.
- **§8 describes each piece of finished work** as it was when it was done. Comments in the code point to these
  sections by number, so the numbers don't change. (The C++'s own comments, which are frozen, still call this file
  PYTHON_PORT.md.)
- **§9.1 is the port itself,** milestone by milestone, and **§10** the quirks met and fixed.
- **The [decision log](#decision-log)** ends on 2026-12-16, with the split. Later decisions go in PYTHON_PORT.md.
- **The tags:** `[DECIDED]` was agreed, `[PROPOSED]` suggested, `[OPEN]` unanswered and `[TODO]` unwritten, when they
  were written.

---

## 0. Strategy: two steps (`[PROPOSED]`, being explored)

Doing the whole redesign in the same rewrite means everything changes at once,
with nothing to compare the result against. So the port happens in two steps:

1. **Step 1, the faithful port.** Translate the C++ server to Python, keeping
   its architecture, behaviour, files and quirks. Each part is checked against
   the C++ with the existing harness. This gets the game out of C++ without ever
   losing the ability to prove it still works.
2. **Step 2, the redesign, in Python.** Everything else in this document (§1-§7):
   permanent IDs, persistence for everything, async, the portal, chargen over an
   API, admin mode, then transformations and the rest. Each change is made with
   the game running and tested, as the C++ refactors were.

The portal (§6) works with either server, so it can be built during Step 1.

### 0.1 Step 1 rules (`[PROPOSED]`)

These suspend some of the §3 ground rules until Step 1 ends.

| Rule | Step 1 | Step 2 (§3) |
|---|---|---|
| Architecture | Same as the C++: pulses, a single synchronous loop, the same data structures, CircleMUD-style entities | Redesigned (§4) |
| Files | Read **and write** today's formats, byte for byte | Read the old formats, save JSON and sqlite |
| RNG | **Identical sequence** (port `random.c` exactly) | Free |
| Quirks | **Kept**, marked and listed, as the C++ refactors did | Fixed (§10) |
| Output | The same bytes to the player | Typed messages |
| Clean room | Yes: Python never links or embeds the C++ | Same |
| Python | 3.15, third-party packages welcome | Same |

**Translation conventions** to agree before writing code:
- **C integer semantics.** C's `/` and `%` truncate toward zero, Python's floor
  (`-7 / 2` is `-3` in C, `-7 // 2` is `-4` in Python). Measured with
  clang-query over all 237 source files (2026-11-27):

  | What | Sites | Real risk |
  |---|---|---|
  | Integer `/` and `%` | 773 (753 signed, 20 unsigned), plus 37 `/=` and `%=` | Every one needs `//` or a helper, because Python's `/` gives a float. That part is mechanical. |
  | ...of which the dividend can plausibly be negative | **About 10.** Nearly all divide PL, KI, ST, gold, levels, skills or counts, which are never negative. The real cases: the height and weight differences in `items.cpp:624-635`, `player.cpp:281/289` (max PL minus carried weight), and **DG `eval` division** (`dg_eval.cpp`), whose operands come from scripts | The ones that matter |
  | Signed overflow | 1,066 `int` `+`, `*` and `<<` sites | **None seen.** The ASan, fuzz and hunt builds run UBSan with no recovery, so an overflow would abort, and the hunts have found none |
  | Deliberate wrapping | The RNG (`random.cpp`) and DG arithmetic (`wrap_add`, `wrap_sub`, `wrap_mul` and `wrap_div` wrap at 64 bits, and divide-by-zero gives 0) | Must be copied exactly |
  | Unsigned subtraction | 94, nearly all `size_t` index and length arithmetic (`substr(a, b - a)`, `size() - 1`) | Low: these become slices. Watch for `size() - 1` on an empty string, which goes negative instead of wrapping |
  | Float → integer conversion | 408, all reported as implicit | Python's `int()` truncates like C, but an implicit conversion isn't visible in the source. Without an explicit `int()` the Python value stays a float and spreads |

  **DG `eval` division, checked script by script (2026-11-27).** The scripts
  in `data/world/trg` divide in 65 lines across 32 triggers. (`/=` is DG's
  "contains" operator, not division, so it was left out.) **None can divide a
  negative number today.** Most divide max move, max hit, cost, bet or points.
  The few that divide script variables are all non-negative:
  - #17806 subtracts each threshold only after checking it's reached;
  - #6016, #6017 and #6316 compute `%num% - %ctime%` only when
    `%num% > %ctime%`;
  - #62606 divides by 3d6;
  - #19494 divides by `%random.10%`;
  - #18605 and #16610 divide tips and levels.

  So the different rounding is only a risk for *future* scripts, and truncation
  is what builders used to C-style integer maths expect anyway.

  `[DECIDED]` The rule (Andrew isn't keen, but accepted it): **signed integer
  `/` and `%` always use `cdiv` and `cmod` in Step 1.** Andrew's note: a tiny
  rounding difference isn't an issue in itself. If a developer finds one, it's
  not a bug to agonise over, and Step 2 may simply switch to Python's
  semantics. For game maths, the point isn't the gameplay, since being off by 1
  in a value of millions doesn't matter. It's that Step 1's checks compare
  output byte for byte, so every one-off difference would be a diff to track
  down by hand. Step 2 can drop the helpers wherever floor division is fine. No site-by-site judgement is needed, and it's correct everywhere.
  Plain `//` is used only where both sides are unsigned. DG arithmetic gets
  `wrap64` helpers. Every implicit float → int conversion becomes an explicit
  `int()`, with the clang-query list of all 408 as the checklist.
- **Text encoding.** `[PROPOSED]` Andrew prefers **UTF-8 with
  `errors="ignore"`**, since any unprintable or gibberish byte is an error
  anyway. A scan of `data/` (2026-11-27) supports that:
  - Of 4,011 text files, **4,005 are already valid UTF-8**, and in practice
    plain ASCII.
  - The other 6 hold 23 bad bytes, all of them junk:
    - 4 `.cus` files (`isolani`, `naztheros`, `natalia`, `sorenthaz`) start with
      4-12 bytes of uninitialised memory before the `@D--@RUser @GCustoms`
      header. Their `…\xfd\x7f` endings look like leaked stack addresses. The
      old C code that wrote them is gone; today's `customCreate()` is clean.
    - `data/world/mob/0.mob` #25, the multiform clone's prototype, has
      garbage keywords, short description and description. The game
      overwrites them when it makes a clone, but they're still junk.
    - `data/misc/socials.save` line 4627 has `#&%£@!`, with `£` as the
      latin-1 byte `0xA3`.
  - `[PROPOSED]` **Clean those 6 files in `data/` before Step 1 starts**, so
    that both servers read the same thing and the byte-for-byte checks hold.
    After that, UTF-8 is lossless on all the data. `errors="ignore"` stays as
    the safety net for input from players.
  - **Keep `\r` exactly as it is.** 309 files (pfiles, `plrobjs`, help, boards,
    `plrmail`) store CRLF inside strings, because the game keeps text as
    `\r\n` in memory. Python's default text mode turns `\r\n` into `\n`, so
    every file must be opened with `newline=""` (or read as bytes and decoded),
    or the byte-for-byte saves break.
  - Not text: `data/etc/hcontrol.bak` and `plrmail.bak` (old binary formats;
    the live `hcontrol` and `plrmail` are text), and five `.sqlite3` files
    (`data/assets.sqlite3` and `data/state/state-2023…`). `[OPEN]` Andrew:
    are these leftovers that can be deleted?
- **Formatting.** A port of the game's `printf`- and `std::format`-style
  output, checked against golden strings, so spacing and padding match. The
  fixtures (`py/tests/golden/format.jsonl`) apply all 96 specs the C++ uses
  to ints, int64s, unsigned values, doubles, strings, chars and bools. Known
  differences from Python's `format()`: `{}` on a double gives `100`, not
  `100.0`; a bool gives `true` or `false`; a `char` prints as a character.
  **Since the sweep (§8.19, X6)** the port uses Python's own f-strings and
  `format()`; the `std::format` port is gone, and the fixture checks that
  Python's formatting of what the game formats gives the C++'s text. Widths
  count code points (B2), and a bool would print `True` (B3).
- **Character classes.** The C++ `isspace`, `isdigit`, `tolower` and friends
  run in the C locale, where no byte from 0x80 up is a space, digit or letter.
  Python's `str.isspace()`, `str.lower()` and the like follow Unicode
  (`"\xa0".isspace()` is `True`). The port uses ASCII-only helpers. The
  fixtures include `\xa0` and `\x85` inputs to catch it.
- `[DECIDED]` **Bytes or characters?** The C++ counts *bytes*: the widths and
  precisions in `{:<20.20}`, `count_color_chars`, and `colourize`'s `maxlen`.
  If the Python decodes text as UTF-8, `"über"` is 4 characters but 5 bytes,
  so padding and truncation differ for non-ASCII text. Today's data is all
  ASCII (§0.1), so this only affects player input. The fixtures include UTF-8
  and latin-1 cases so either choice gets checked.

  **Finding (2026-11-27, P1):** `std::format` doesn't count bytes after all.
  libstdc++ counts valid UTF-8 as characters: `{:<8.8}` pads `"über"` to 8
  characters (9 bytes), and `{:<3.3}` keeps `"übe"`. Invalid bytes count one
  each. So Python `str` widths match the C++'s format output exactly. Only
  two places really count bytes. `colourize`'s `maxlen` and `wanted` come
  out one higher per extra UTF-8 byte, and with a tiny `maxlen` the C++ cuts
  `"ü"` in half, which leaves broken UTF-8. `compare_nocase_n` with an `n`
  that ends inside a character is the other. They make up 21 of the 6,051
  fixture cases.

  `[DECIDED]` **Characters, not bytes** (Andrew, 2026-11-27): "Uses of
  weird strings are invalid and everything should be UTF-8." The port works
  on `str` throughout. Those 21 cases are known differences, marked as strict
  expected failures (`BYTES_NOT_CHARACTERS` in `py/tests/golden.py`), so a
  change that made them pass would be noticed. The
  fixtures hand the port each invalid byte as a surrogate escape
  (`surrogateescape`), so it counts as one character, as `std::format`
  counts it. A C++ `char` from 0x80 up prints the same way
  (`formatting.byte_char`).
- **Constant tables** (flags, races, senseis, skills, messages): generate them
  from the C++ headers with a script (clang is installed), rather than
  retyping thousands of entries. The generated Python is checked in, and the
  generator is then retired. (Retired 2026-12-02, §8.11.)

  **Done (2026-11-27, P1):** `tools/gen_py_consts.py` writes
  `py/src/dbat/consts/`. It finds the names in the headers, writes a C++
  dumper (`libs/dbat/tests/py_consts_dump.cpp`, target `dbat_py_consts`) so
  that the compiler supplies every value, and writes 88 modules from the
  dumper's output:
  - 2,316 values;
  - 35 enums, 27 of them flag families with their name tables registered;
  - all 72 `name_table`s and the other plain-typed `extern const` tables,
    such as `rev_dir`, `drink_aff`, `default_color_choices` and `config.hpp`'s
    values.

  `dbat.consts.<name>` is `consts/<name>.hpp`, `dbat.consts.other.<name>` is
  `dbat/<name>.hpp`, and `dbat.consts` re-exports all of it. Tables of
  structs (`cmd_info`, `attack_hit_text`, the transformations' bonuses,
  `pclean_criteria`) aren't generated. They come in with the code that
  defines their types.
- `[PROPOSED]` **Names stay the C++'s in Step 1**, so the two code bases can
  be read side by side and grepped across: `CAP`, `take_arg`,
  `room_flag.dark`, `room_bits`, `flag_set`. A Python keyword gets a `_`
  after it (`mob_trig.global_`), as the C++ already does for its own
  (`private_`). Step 2 renames freely.
- **Value semantics.** A C++ `flag_set`, `std::array` or struct is copied on
  assignment, but in Python `a = b.flags` *shares* the object. Where the C++
  copies a value and then changes the copy, the port must call `.copy()`.
  Watch for it in every struct port.
- **Enums hold any number.** `static_cast<E>(n)` is valid C++ for an `n` no
  member has (`mob_trig` has a gap at 18, and flag sets hand such bits
  back). Python's `IntEnum` raises `ValueError`, so the generated enums
  derived from `dbat.c_enum.c_enum`, which made an unnamed member
  (`mob_trig(18)`). Since §8.11 and §8.19 (X5) they are Python enums, keeping
  `_missing_` only where the files hold unnamed values.

### 0.2 Step 1 decisions

- `[DECIDED]` **C++ development is frozen** while the experiment runs.
- `[DECIDED]` **Oasis OLC is ported in Step 1** (milestone P7), so builders keep
  an editor until admin mode replaces it in Step 2.
- `[DECIDED]` **Copyover is ported in Step 1.** In Python it's `os.execv` with
  the listening and connection sockets made inheritable, plus the same
  `copyover.dat` handoff. It's Linux-only, as now.
- `[DECIDED]` **Transcript scenes:** commands, techniques and scripts become
  scene data that both harnesses read (§8.1, option a). Login and network
  journeys are driven over sockets (option c).

---

## 1. Goals

- `[DECIDED]` Convert the existing game (the C++ server in `libs/dbat` and
  `apps/server`, about 147k lines) to Python.
- `[DECIDED]` Use the port to change **chargen** (§5) and **networking** (§6)
  deliberately, instead of reproducing them as they are.
- `[TODO]` Other goals Andrew has in mind for the port.

Background goals the port should make easier (from earlier discussions, not
committed to as part of the port):
- `[PROPOSED]` Richer transformations and rewards, driven by data.
- `[PROPOSED]` Instanced rooms and zones (room identity separate from vnum; §4.1),
  which unblocks better houses and ships ("objects which contain rooms").

## 2. Non-goals

- `[TODO]` Things we explicitly won't do during the port.

## 3. Ground rules

These are the rules for **Step 2**, the redesign. Step 1 suspends some of them
(§0.1).

- `[DECIDED]` **Clean-room rewrite.** The Python code never links or embeds the
  C++ server. The C++ code (`libs/`, `apps/`) is reference material only.
- `[DECIDED]` **Load the existing files, save as JSON.** The port must read
  everything in `data/` as it is today, but it only ever *reads* the old
  formats. Everything it saves is JSON.
  - `[DECIDED]` **A migration tool.** The old-format readers live in a
    separate importer (`dbat.legacy`) that turns the old files into the new
    layout. The rest of the game only deals with the new format.
  - `[DECIDED]` **For now, the JSON mirrors today's layout**: the same
    directories and the same split into files, but `.json` files instead of the
    flat files.
  - `[DECIDED]` **SQL is likely later** (PostgreSQL or sqlite3), so migration is
    a permanent tool, not a one-off. `[PROPOSED]` Build it as a pipeline:
    readers (legacy flat files, JSON, later SQL) produce the same in-memory
    models, and writers (JSON, later SQL) save them. Moving JSON to SQL is then
    just another reader and writer pair. Each saved document carries a
    `"schema": N` version, so later format changes can be upgraded step by
    step.
- `[DECIDED]` **Fix quirks where possible.** Every quirk we fix goes in §10 with
  a one-line note on what changed.
- `[DECIDED]` **The RNG sequence doesn't need to match** the C++ one.
- `[DECIDED]` **Python 3.15.** Third-party packages are welcome. Each one
  should earn its place, and the main ones get listed in §4.
- `[DECIDED]` **Resource budget.** Python will use more RAM but probably not
  much more CPU. That's fine, but avoid anything excessive.
  - `[DECIDED]` Habits that keep it reasonable: `slots=True` dataclasses for
    entities (rooms, objects and characters are numerous), interned or shared
    strings for prototype text instead of copying it into every instance, and
    no polling loops. Measure the C++ server's RSS with the full world loaded,
    and use that as the baseline to compare the Python one against.

## 4. Architecture overview

- `[DECIDED]` **Package.** The Python code is the `dbat` package and its
  submodules. See §4.0.
- `[DECIDED]` **Entity model.** A superset of what exists: rooms, characters and
  objects as before. Imported things keep their vnums and scripts. **Everything
  gets a persistent ID.** Players are no longer special: a character keeps its
  ID for ever. Today, a player's ID survives but their character's ID is lost
  at logout. Offline players and their belongings are *deactivated*. See §4.1
  and §4.2.
- `[DECIDED]` **Main loop.** Asynchronous wherever possible. **Pulses are a
  thing of the past.** Commands still need a way to be queued and throttled.
  See §4.4.
- `[DECIDED]` **DgScripts.** The engine is ported in its entirety, with every
  existing script. It may be heavily optimised and reorganised, building on the
  C++ rewrite (D0-D8). See §4.5.
- `[DECIDED]` **Persistence.** Unlike today, *everything* in the game
  simulation persists, and offline players can be deactivated or hidden. A few
  things may break, and we'll deal with them as they come up. See §4.3.
- `[DECIDED]` OLC is not ported. Admin mode (§7) replaces it.

### 4.0 Package layout and tooling

- `[DECIDED]` **Tooling:** uv (environment and dependencies), ruff (lint and
  format), pyright (types), pytest (tests). Python 3.15.
- `[DECIDED]` **On disk, for now:** a self-contained `py/` folder in this repository,
  so the Python project's config doesn't mix with the C++ build:
  ```
  py/
    pyproject.toml        # uv project; ruff, pyright and pytest config
    src/dbat/             # the dbat package
    tests/                # pytest: golden fixtures, the scene runner, round trips
  ```
- `[PROPOSED]` **Step 1 submodules mirror `libs/dbat/src/`**, so each Python
  module has an obvious C++ counterpart to check against:
  `dbat.util` (RNG, `cdiv`/`cmod`, formatting, strings), `dbat.consts`
  (generated tables), `dbat.io`, `dbat.db`, `dbat.entities`, `dbat.systems`,
  `dbat.dg`, `dbat.commands`, `dbat.net`, `dbat.olc`, and `dbat.harness` (the
  Python scene runner, §8.1). Step 2 may reorganise them freely.

### 4.1 Entity identity and persistence (`[PROPOSED]`)

`[DECIDED]` Wanted: a central world that basically doesn't change, plus many
things that can be instanced, using **IDs that are never reused**.

**Every entity gets a permanent ID.** One global allocator hands out IDs to
rooms, objects, characters, structures (ships, houses), and instances.
- IDs only ever go up. An ID is never reused, even after its entity is
  destroyed. Anything left pointing at an old ID (logs, audit entries, mapper
  databases, mail) finds nothing, rather than finding the wrong thing.
- The counter is saved so it survives restarts. So it doesn't need writing on
  every allocation, the Server reserves IDs in blocks, for example 1,000 at a
  time, and records the end of each block before using it. After a crash, the
  rest of that block is skipped. Gaps are fine.
- IDs stay below 2^53 so they're exact in JavaScript and JSON (`Number`). That
  allows about 9×10^15 IDs, which can't run out.
- This takes the place of DG UIDs: scripts refer to the same ID.

**Vnum ranges are gone.**
- `[DECIDED]` Zones no longer own a range of vnums. Today, zone 30 is
  3000-3099, and anything in that range "belongs" to it. Instead:
  - **A room belongs to its zone by a direct link**, through the zone's ID
    (`room.zone = <zone id>`). Which zone a room is in is a field, not
    arithmetic on numbers.
  - **Prototypes don't belong to zones at all.** Object, mob and trigger
    prototypes (§4.5) are keyed on their own, and any zone's content may use
    any prototype.
- `[PROPOSED]` **Prototype keys.** Imported prototypes keep their vnum as their
  key (`dbat:3001`), so scripts and reset commands that name them keep
  working. New prototypes may take any unused key: a number, or a readable
  name such as `dbat:kame_house_door`. A key is only a unique name.
- `[PROPOSED]` **Rooms are not templated.** A core-world room is just an entity
  with an ID, its `room` data, and a zone. Imported rooms also keep their old
  vnum as a **legacy alias** in a lookup table. About 5,000 script lines use
  commands that take a room (`%at%` 4,052, `%teleport%` 517, `%door%` 238, plus
  `mgoto`, `wdoor`, `wteleport` and `mteleport`), many of them with a literal
  vnum such as `%teleport% %actor% 12900`. Zone reset commands name rooms by
  vnum too. DG commands that
  take a room accept a room ID (`}482113`), or a legacy vnum through the alias
  table. New rooms need no vnum.
- What follows from this:
  - Zone resets work from the zone's own list of rooms, not a range.
  - Builder permissions (§7) are granted per zone, not per vnum range.
  - The `Room.Info` `area` field is the zone's name.
  - `world_audit`-style checks of "is this vnum in its zone's range" no
    longer apply.

**Instances.**
- **The core world:** the rooms from the zone files are created once, at
  migration, and keep those IDs forever. The same room always has the same ID
  across reboots. These rooms change only through admin mode (§7).
- **Instanced content:** ships, houses, dungeon copies and the like are stamped
  from *blueprints*, each a group of room descriptions and their exits, and
  every stamp gets fresh IDs.
  - `[PROPOSED]` A stamped room links to its **region**: a zone, or the
    structure that contains it (a ship's or house's `interior`, §4.2), in the
    same way core rooms link to their zone.
  - A **persistent** instance, such as a house or a ship, is saved together
    with its anchor object, and keeps its IDs for as long as it exists.
  - A **temporary** instance, such as a dungeon run, has IDs too. Once it's
    destroyed, they're simply never used again.
- An instance remembers which blueprint it came from, so admins and scripts can
  ask "which house is this?" without decoding ID ranges. The hard-coded vnum
  ranges for houses (18800-19199) and ships (44000+) go away.
- **Players aren't special.** A character is an entity like any other, and its
  ID never changes. Today's split, where the player ID survives logout but the
  character's ID doesn't, goes away.

**Room.Info and mappers.**
- The GMCP spec doesn't say what type `num` is, but in practice clients assume
  an integer. Mudlet's mapper stores rooms by integer ID. For strings, Mudlet
  offers `setRoomIDbyHash` and `getRoomIDbyHash`, but most mapper scripts
  expect an integer `num`.
- So: send the permanent integer ID as `num`, and add string fields alongside
  it for anything else:
  ```json
  {"num": 482113, "name": "Kame House", "area": "Kame Island",
   "template": "dbat:3001", "instance": null, "temporary": false,
   "exits": {"n": 482114, "out": 7031}}
  ```
- Core-world rooms map once and stay mapped. A house or ship maps once and
  stays mapped, because its IDs persist. A temporary instance sends
  `"temporary": true`, so a smart client can keep it out of its permanent map.
- A web client can use any of the fields. It isn't held to the GMCP
  conventions.

### 4.2 Entity model (`[PROPOSED]`)

The three candidates are compared below, followed by my recommendation.

| | Typed classes (like today) | Full ECS (esper, or our own) | MUSH-style database |
|---|---|---|---|
| Shape | `Room`, `Character`, `Object` classes with fields | An entity is only an ID. Data sits in component tables, and "systems" loop over the tables. | Everything is one generic "thing" with a type, a location, contents, and a bag of attributes |
| Porting 147k lines of C++ | Easiest: `ch.hit` stays `ch.hit` | Hardest: every function becomes a query | Medium, but types are lost |
| Composition (a ship is an object *with* an interior) | Awkward: inheritance or an optional field | Natural | Natural |
| Persistence | One table or document per class | One table per component: fits SQL well | One table of things plus one of attributes: simple, but stringly typed |
| Speed in Python | Good | ECS's speed comes from cache-friendly arrays in C, C++ or Rust. In Python the indirection costs time and gains nothing. | Good, but attribute lookups go through dicts |
| Type checking (Pydantic, mypy) | Full | Full, per component | Little |

**Recommendation: a hybrid. A single ID system like a MUSH, typed components
like an ECS, and ordinary Python attributes so code reads like today's.**

```python
@dataclass(slots=True)
class Entity:
    id: int                      # permanent, global (§4.1)
    kind: Kind                   # ROOM, CHARACTER, OBJECT (and later STRUCTURE...)
    template: str | None         # prototype key ("dbat:3001") for mobs and objects; rooms: None
    zone: int | None             # rooms: the ID of their zone (or structure)
    location: int | None         # the containing entity's ID (room, container, carrier)
    active: bool = True          # False while its owning player is offline
    # components: None when absent, typed when present
    room: RoomData | None = None
    char: CharData | None = None       # stats, PL/KI/ST, race, sensei...
    obj: ObjData | None = None
    equipment: Equipment | None = None
    interior: Interior | None = None   # a ship or house: it contains rooms
    shop: Shop | None = None
    scripts: ScriptData | None = None  # attached DG triggers, plus their variables
    ...
```

- **One ID space and one containment model**, like a MUSH. Everything has a
  `location`. The world keeps a reverse index from each location to its
  contents, so a room's contents, an inventory, and a container's contents are
  all the same operation. "Objects which contain rooms" (§1) is just an object
  with an `interior` component.
- **Components are typed dataclasses or Pydantic models.** Whether something
  has a component is a matter of what it has, not what class it is. A mob that
  runs a shop has `char` and `shop`. A cursed sword that talks has `obj` and
  `scripts`.
- **Ports stay readable.** `GET_HIT(ch)` becomes `ch.char.hit`. A thin,
  per-kind facade (`Character(ent)`, which provides `.hit`) can make it read
  exactly like today where that helps.
- **Indexes rather than systems.** The world keeps sets such as "every entity
  that is fighting", "every mob with AI", and "every active player". The code
  that needs one iterates over it. That's the useful part of an ECS, without
  the rest.
- **Persistence follows the components** (§4.3). Each component is saved as
  its own JSON field, or later its own SQL table.

Prior art: Evennia (Python) already has a Portal/Server split and persistent
"typeclassed" objects on Django. Its design is worth reading, but we wouldn't
use it as a framework, since this port has its own data model and protocol.

### 4.3 Persistence (`[PROPOSED]`)

**The live world in memory is the authority. It's written behind to disk.**
- Every entity, including rooms, mobs, objects on the floor, corpses, and
  offline players, is saved with its ID and every component.
- Changing a component marks its entity **dirty**. This is the same
  dirty-marking §6.5 uses for clients, so one mechanism serves both. A
  background task writes the dirty entities every few seconds as **one
  transaction**, and again on shutdown. Serialising happens on the event loop.
  Writing happens in a worker thread, because `sqlite3` blocks.
- **Storage.** There are two kinds of data, and they suit different stores:
  - *Authored content* (templates: zones, room, object and mob prototypes,
    triggers, shops, help) is JSON files mirroring today's layout (§3). It's
    edited through admin mode, and it's easy to diff and keep in git.
  - *The running world* (every entity instance) suits a database better than
    files. A file per room would mean hundreds of thousands of files, and
    "everything persists" means they'd change all the time.
    `[DECIDED]` Use **sqlite3 now**: it's in the standard library, it's a
    single file, it has transactions, and it handles JSON well. The same writer
    interface moves to PostgreSQL later (§3). Accounts are in it since S5,
    through SQLAlchemy (§8.25).
- **Booting** loads the saved state. It no longer builds a fresh world from the
  zone files. Only the very first boot (migration) builds the world from them.
- **Zone resets on a world that persists.** Resets no longer recreate the
  world. They top it up, following the zone's reset commands as now: if the
  mob is missing, load it; if the object isn't in the room, put it there. Most
  of the "few things that may break" are likely to be here, in content that
  expects a fresh world at every boot.

**Deactivating offline players.**
- At logout, the character and everything it contains (inventory, equipment,
  containers it carries, recursively) are marked `active = False`.
- Inactive entities **stay in the database and keep their location**, but they
  leave the live indexes. They don't show in rooms, scripts can't find them,
  they get no regeneration, their timers don't run, and the "everything in
  this room" lists don't include them.
- At login they're reactivated in place, with the same IDs. If the place has
  gone (a temporary instance was destroyed), they go to a fallback room
  instead.
- A character's equipment is part of the character, so there's no rent and no
  crash-save, and the separate `plrobjs` files go away. The migration tool
  imports them once.

### 4.4 Main loop, time, and commands (`[PROPOSED]`)

**asyncio at the edges. Game logic stays synchronous inside.**
- The network, database writes, and timers are `async`.
- **Game logic is ordinary synchronous functions.** A command, a combat round,
  or a script step runs from start to finish without an `await`. While game
  state is being changed, nothing else can run halfway through. That avoids a
  whole class of race conditions, and it lets most of the C++ code port as
  plain functions. The one deliberate exception is DG `wait` (§4.5).

**A scheduler in place of pulses.** Today, every `PULSE_*` handler runs on a
fixed beat. Instead, each thing schedules itself for when it is next due:
- One central **scheduler**: a heap of (due time, callback), driven by asyncio.
  This is cheaper than thousands of asyncio tasks, and easier to inspect
  (`@timers`).
- Examples: each fight has its own round timer. An affect expires at its own
  time. A zone resets at its own interval. A mob's AI wakes on a timer it
  chooses (more often in combat, rarely when no player is in the zone).
  Regeneration ticks for each character. Corpses decay.
- **Timers persist.** Anything scheduled for an entity is stored on the entity
  as a due time, so it's rescheduled when the entity is loaded or reactivated.
  `[DECIDED]` Timers **pause while their entity is offline** (inactive) or the
  Server is down. In effect, they count down "time spent active", so a
  10-minute affect is still active after a day offline. They're stored as
  *time remaining* rather than a wall-clock due time.
- **The clock is injectable.** Tests use a virtual clock and fast-forward
  through combat rounds or resets instantly, with no real waiting.

**Queueing and throttling commands.**
- Each session has a **command queue**. Input is queued as it arrives, and a
  scheduler entry for that character takes the next command when the
  character is ready.
- **"Ready" means two things:**
  1. **Lag (the wait state).** A command can impose lag: a skill sets the
     character's `ready_at` to now + 1.5s, as `WAIT_STATE` does today but in
     seconds rather than pulses. Queued commands wait until then.
  2. **A rate limit.** A token bucket per session, for example a burst of 10
     and then 4 per second, stops input flooding. Going over it gets a
     warning, then excess commands are dropped, then the session is
     disconnected.
- A few commands **skip the queue** when the character is lagged: `who`,
  `score`, channels, and so on, with a per-command flag in the command table.
  Today's equivalent behaviour is preserved where it exists.
- Typing **`clear`** (or similar) empties the queue. That's useful when a
  speedwalk goes wrong.
- After each command or timer callback, sending output is **merged into one
  flush** (`loop.call_soon`), so a single action produces one write and one
  set of GMCP deltas (§6.5).

### 4.5 DgScripts (`[PROPOSED]`)

`[DECIDED]` The engine is ported in full, and all existing scripts (about
55,000 lines in `data/world/trg`) run unchanged. The engine can be reorganised
and optimised freely.

- `[DECIDED]` **Prototype and state are separate.**
  - A **trigger prototype** is authored content (a template, §4.1), keyed by
    its vnum (`dbat:2701`). It holds the name, the attach type (mob, object or
    room), the trigger types, `narg` and the argument list, the source lines,
    and the compiled program. There is one of each, and it's edited through
    admin mode (§7).
  - A **trigger state** is one attachment of a prototype to an owner (a mob,
    object or room). It's what waits to be triggered, and what carries a run
    while it's running or waiting: the run state (frames, passes, locals, time
    left to wait). It refers to its prototype by key, and it persists with its
    owner.
  - Each owner has **its own list** of trigger states. Prototypes and instances
    never share a list, so the kind of bug known in the C++ (`proto_script`
    trigger lists shared by pointer between prototypes and instances, which
    leaks and leaves a dangling list) can't happen in the port.
  - While a run is going, it holds on to the compiled program it started with.
    If an admin edits the prototype mid-run, the run finishes on the old
    version, as the C++ does with its `shared_ptr<const program>`. Only a run
    resumed after a reboot meets the `program_hash` check described below.
- `[DECIDED]` **The variable `context` is gone.** In the C++, a variable is
  keyed by (context, name), but the context is always 0: no trigger in
  `data/world/trg` uses the `context` command (checked 2026-11-26). In the port,
  variables are simply **name → value**. The `context` command, if a script
  ever uses it, is accepted and ignored, with a warning in the log, so old
  content can't break.
- **Compile once, run many times.** Each trigger's text is parsed once into a
  tree (statements, `%var%` expansions, expressions) and cached. It's parsed
  again only if the trigger is edited. Today the text is interpreted line by
  line on every run.
- **`wait` keeps an explicit run state, as the C++ rewrite does today.** The
  C++ `dg::run_state` (`dg/run.hpp`) is a stack of frames: which block the run
  is in (script body, if branch, while loop, switch) and the index of the next
  node in each. On `wait`, the run state is kept, a timer is scheduled (§4.4),
  and when it fires the interpreter carries on from the frames. The Python port
  keeps this design. *(An earlier draft proposed Python generators instead. It
  was dropped because a generator can't be saved, and waiting scripts must
  survive reboots.)*
- **Script state persists** along with everything else. Global variables are in
  the entity's `scripts` component.
- `[DECIDED]` **Waiting scripts survive reboots.** A waiting run is saved as
  plain data:
  ```json
  {"prototype": "dbat:2701", "program_hash": "9f3c…",
   "frames": [{"role": "script", "path": [], "next": 4},
              {"role": "loop",   "path": [3], "next": 1}],
   "passes": 12, "locals": {"count": "3"}, "remaining": 4.5}
  ```
  `path` is the route through the program tree to the block (indices instead
  of the C++ pointers). `remaining` is the time left to wait, which pauses with
  the owner (§4.4). The run resumes after a reboot, or when the owner is
  reactivated.
  - If the trigger was **edited** while a run was waiting (`program_hash`
    differs), the frames could point at code that no longer exists, so the run
    is cancelled and a note is logged.
- **UIDs.** Today, a DG UID's *range* encodes its type: rooms are
  `ROOM_ID_BASE` (1,050,000) + vnum, objects start at 1,300,000, and mobs at
  2^30. They're written in scripts with the `}` prefix. With one global ID
  space (§4.1), `}482113` is just the entity's ID, and its type is looked up
  rather than decoded from the range. Scripts that do arithmetic on UIDs or
  depend on the ranges need checking. The migration tool can scan the
  triggers and list any that do.
  - `[DECIDED]` 2026-12-01 (§8.9): a UID now says its kind (`}C305`,
    `}O1300005`, `}R300`), the ranges still standing behind it; `%x.id%`
    stays the bare number.
- **Verification.** Golden fixtures from the C++ engine: run each trigger's
  expansions and expressions (`%actor.name%`, `%random%` excepted, math,
  string functions) against a fixed world, and record the results. The Python
  engine must give the same answers. This is allowed under the clean-room rule
  (§3), because only the C++ output is used, never its code.
- **Later, optionally:** translate hot triggers to Python functions. The parser
  already produces the tree, so the interpreter can be swapped for generated
  code without touching the scripts.

## 5. Character creation (chargen)

### 5.1 How it works today

- Login and chargen live in `nanny.cpp`, `chargen.cpp` and `accounts.cpp`.
  Together they're about 3,900 lines.
- `con_states.hpp` is a registry of `CON_*` states, each with a prompt and a
  parse handler. `enter_state()` moves between them.
- Chargen is partly data already: the bonus/negative table, the questions table
  and the appearance menus. B1 added a draft character and a step list.
- Accounts own characters. The account file format is handled in
  `accounts.cpp`.
- `tests/test_login.cpp` (`dbat_test_login`) has transcripts of the current
  flow.

### 5.2 Desired changes

- `[DECIDED]` The **Telnet Portal** (§6) handles everything before play for
  telnet users: registering a user, logging into an account, chargen, and
  entering the game as a character. Once the player is in the game, the portal
  passes every command to the Server.
- `[DECIDED]` **The Server owns the rules.** Accounts, characters, and the
  chargen rules and data live on the Server and are exposed through the REST
  API (§5.4). The portal's menus are a text front end for that API. A web client
  is another front end for the same API.
- `[DECIDED]` **Accounts own characters, and several can be active at once.**
  A setting caps how many characters per account can be in the game at the
  same time. **Accounts with `superuser_level > 0` are exempt from the cap**
  and may have any number of characters in the game. Logins over the cap
  are **refused with an explanation** (how many are active, what the cap is,
  and which characters are in the game).
- `[DECIDED]` **Admin authority is a `superuser_level` on the account** (not on
  characters). It defaults to 0 (an
  ordinary player), and a higher number means more authority. The maximum isn't
  set yet. A GM logs in as a character and uses the **`@mantle`** command to take
  on admin rights and act as an admin.
  - `@mantle [level]` takes any level **≤ the account's `superuser_level`**.
    It defaults to the maximum.
  - Each time the mantle is taken or dropped, it **is logged for admins**.
  - The mantle **ends at logout**.
- `[DECIDED]` **Alts aren't allowed to interact, but the system doesn't block
  it.** Using `drop`, `give` and other commands open to abuse gets logged so
  staff can review it.
- `[DECIDED]` **The alt audit log.** Log every transfer of items or money
  between characters: give, drop and then a pickup by someone else, put into a
  shared container, shops, banks, trades. Each entry records who, to whom, what,
  where and when, plus whether the two characters share an **account** or an
  **IP address**. Staff get a command to search it (`@audit`). Grouping and
  combat between alts can be logged the same way. Treat "same IP" with care:
  households and shared networks share one.
- `[DECIDED]` **The "vaguely in-character questions" section is removed.**
- `[DECIDED]` **Starting characters get rebalanced**, and what a new character
  starts with should be data that can be tweaked somewhere.
  `[DECIDED]` It lives in a file for now. `[PROPOSED]` A file under `data/`
  (TOML or JSON) that the Server reads. It would hold, for each race and sensei: starting stats, PL/KI/ST,
  skills, equipment and room, the race/sensei pairs that are allowed, and point
  budgets. Admins could reload it without a restart. The REST schema (§5.4) is
  generated from it, so the clients always match it.
- `[DECIDED]` **A review screen at the end of chargen**, where the player sees
  the whole character and can go back to any step before confirming.
- `[DECIDED]` **Presentation depends on the client.** Over telnet, chargen
  stays text menus. Other clients can make it much richer.
- `[TODO]` Andrew: other changes to the chargen steps or choices.

### 5.3 Open questions

- `[OPEN]` What the permissions at each `superuser_level` actually are, and
  what the maximum is.
- `[OPEN]` Is the mantle visible to other players (a "(GM)" tag, the who list)?

### 5.4 How chargen over a REST API works

Nobody has written this down for DBAT yet, so here is the idea. It's a
`[PROPOSED]` design.

The Server keeps an unfinished character, a **draft**, for each account that's
creating one. Clients never compute anything themselves. They ask the Server
what the choices are, send it the player's picks, and display what comes back.

```
GET    /api/v1/chargen/schema          → steps, labels, help text, every option
POST   /api/v1/chargen/drafts          → start a draft; returns {id, step, choices so far}
GET    /api/v1/chargen/drafts/{id}     → the draft as it stands (this is the review screen)
PATCH  /api/v1/chargen/drafts/{id}     → {"race": "saiyan"}; the Server checks it, then returns
                                          the updated draft, the options still available
                                          (e.g. the senseis allowed for that race) and the
                                          derived stats
DELETE /api/v1/chargen/drafts/{id}     → abandon it
POST   /api/v1/chargen/drafts/{id}/finalize → validate everything and create the character
```

- If a pick is invalid, the PATCH is rejected with an error message. The portal
  prints the message, and a web client shows it next to the field.
- The draft lives on the Server, so a player could start on the web and finish
  over telnet. A crashed client doesn't lose the draft.
- The portal's text menus are just a loop: show the current step's options
  from the draft, read a line, send a PATCH, print the result. The rules don't
  live in the portal.
- Registration and login work the same way: `POST /api/v1/accounts`,
  `POST /api/v1/auth/login`, `GET /api/v1/accounts/me/characters`.

## 6. Networking

### 6.1 How it works today

- There's a single synchronous poll loop behind a `net::platform` layer, with
  POSIX and Winsock implementations.
- There's no real telnet negotiation. Output is text with in-band colour codes
  (`@W`, `@n`, `@C` and so on, tens of thousands of uses in code and content),
  colourized per descriptor.
- Copyover (hot reboot keeping connections open) works on Linux only.

### 6.2 Desired design

`[DECIDED]` The project is split into **two processes**:

```
 telnet client ──telnet──► Telnet Portal ──HTTP/2 / WebSocket──┐
                                                                  ├──► Server
 web client ─────────────────HTTP/2 / WebSocket / REST─────────┘
                    (later: HTTP/3 + WebTransport on both links)
```

**Telnet Portal**
- `[DECIDED]` Accepts "MUD Telnet" connections.
- `[DECIDED]` Opens **one HTTP session to the Server for each telnet session**,
  and passes the client's original IP address to the Server.
- `[DECIDED]` Has its own command handling while the user isn't playing:
  registration, account login, chargen, and entering the game as a character
  (§5).
- `[DECIDED]` During play, it passes every command to the Server.
- `[DECIDED]` Telnet options: NAWS, TTYPE/MTTS, GMCP, compression (MCCP2 and
  MCCP3, which telnetlib3 has), and optional TLS. MXP and Pueblo are stretch
  goals and may never be done.
- **Built in S6** (§8.26), but for chargen and choosing a character, which are
  still the Server's text menus, and GMCP, which waits for the Server's data
  (§6.5).

**Server**
- `[DECIDED]` Its external networking is HTTP/2 and WebSocket, plus a REST API.
  The API's scope beyond accounts and chargen isn't decided yet.
- `[DECIDED]` It moves to HTTP/3 and WebTransport as soon as the ecosystem
  allows, because they work much better on mobile (connection migration, no
  head-of-line blocking).
- `[DECIDED]` It is largely agnostic of the protocol in use, but still knows
  which one each session uses.
- `[DECIDED]` It must know each session's original IP address. It accepts a
  forwarded client IP **only from the addresses on an authorized list** (the
  `trusted_proxies` setting, §8.24), which needn't be local. For everyone else,
  it uses the address of the socket.
- `[DECIDED]` A web client can speak HTTP and WebSocket to the Server directly,
  without knowing or caring that the portal exists. To the Server, the portal is
  just another client.
- `[DECIDED]` Both processes use **asyncio**. The HTTP stack isn't chosen yet.

**Typed messages and colour**
- `[DECIDED]` **Typed messages.** The Server sends structured messages
  (prompt and vitals, comms with sender and channel, room view, act() events,
  plain text) instead of pre-rendered "MUD telnet" bytes. Messages are still
  built for each viewer on the Server, so visibility checks stay there.
- `[DECIDED]` **The client renders the colour.** The Server sends text with the
  existing colour codes untouched. The portal turns them into ANSI, and a web
  client turns them into HTML/CSS. The Server still understands the old codes,
  because there is so much content that uses them, until something better
  replaces them. It needs them for things like measuring visible text length,
  stripping codes from names and logs, and controlling which codes players may
  type.

**HTTP/3 and WebTransport readiness** (checked 2026-11-26)
- Browsers: WebTransport is Baseline as of March 2026. Safari 26.4 was the last
  major browser to ship it, and it requires iOS/macOS 26.4 or later.
- Python: `aioquic` supports QUIC, HTTP/3 and WebTransport. Hypercorn has
  experimental HTTP/3 built on aioquic. Libraries for WebTransport alone exist
  (`pywebtransport`, `webtransport-py`, `aiopquic`), but they're young.
- `[PROPOSED]` Build on HTTP/2 and WebSocket first, but keep the Server's
  session layer independent of the transport, so that adding WebTransport means
  adding a transport adapter and nothing else.

### 6.2a What the Python networking leaves for Step 2 (2026-12-06)

Step 1's networking was cleaned up (§8.17), and some of it carries over:

- **The link seam.** A `GameSession` speaks through its `Link` (§8.23): a
  `MessageLink`, which the web port serves (§8.24), to web clients and the
  Portal alike. WebTransport would be another server of the same
  `MessageLink`. `TelnetLink` is the harness's (§8.26).
- **Where a `Connection` splits off.** The session keeps the state, menus,
  buffers and prompt; a later `Connection` (one client's link, which a
  portal or a reconnect can swap under a session) takes the transport and
  the host.
- **The menus.** Login, the account menu and chargen are handlers in a
  registry by state (`@menu`), each working on the session through `send`,
  `enter` and its fields, so the portal's pre-play (§6.2) can take them as
  they are, or a REST endpoint can call the rules behind them (`Account`'s
  methods, `Valid_Name`).
- **One choke point for output.** Everything a session is sent goes through
  `GameSession.send` and its link (§8.23), and the prompt is built from
  parts (vitals, charge, barrier, status flags...), which map onto the fields
  of a prompt-and-vitals message (§6.3, §6.5).
- **The loop seam** (2026-12-07, §8.18). What a pass of the game does is
  `GameLoop` (`run_commands`, `finish_sessions`, `pulses`, `handle_signals`,
  `finish_pass`), the timing arithmetic is `PulseClock`, and `AsyncDriver`
  drives them on asyncio (§8.21). The heartbeat is a table of named beats with
  their periods, which a timer queue could take over.
- **Not ready:** `act()` and the commands write text.

### 6.3 Session protocol (`[PROPOSED]`)

`[DECIDED]` Messages are JSON. The envelope, the message types and the
versioning rules were built in S3 (§8.23), which has the full list. The types
that carry data (`room.view` and the like) and the authentication are still
proposals.

**Envelope.** Every message, in both directions, is one JSON object:

```json
{"t": "room.view", "id": 1042, "re": 17, "d": { ... }, "text": "..."}
```

- `t` is the type, namespaced with dots. Built: `welcome`, `text`, `prompt`,
  `input`, `clear`, `display`, `error`, `bye`. Later: `char.vitals`,
  `room.view`, `comm.channel`, `act`, `chargen.step`.
- `d` is the payload, whose shape depends on `t`.
- `id` is the sender's sequence number. The Server numbers every message,
  from 1; a client may leave it out.
- `re` is optional; the `id` of the message this one replies to, so commands
  and results can be matched up.
- `text` is optional: **the message already written as text, with colour
  codes**. A client that doesn't know a type prints `text`. This lets us add
  types without breaking older clients, and means the portal can show any
  message as text even before it has a renderer for it.

**Client → Server**, during play:
```json
{"t": "hello", "id": 1, "d": {"client": "web", "width": 100, "height": 40}}
{"t": "cmd", "id": 17, "d": {"line": "kamehameha goku"}}
{"t": "client.info", "d": {"width": 120}}
{"t": "gmcp", "d": {"package": "Core.Supports.Set", "data": [...]}}
```
`hello` is always first. `ttype` and `mtts` go in `hello` and `client.info`
too. `gmcp` is still to come.
The portal turns NAWS and TTYPE/MTTS into `client.info`. A web client sends the
same message itself.

**Versioning**
- The protocol version is chosen once, when the WebSocket opens, through the
  subprotocol header (`Sec-WebSocket-Protocol: dbat.v1`). The Server picks the
  newest version both sides support, or refuses the connection.
- Inside a version, changes are **only additive**: new types, and new optional
  fields in `d`. Clients ignore what they don't know. Renaming or removing
  something, or changing what it means, requires `dbat.v2`.
- The REST API is versioned by path (`/api/v1/...`) under the same rules.
- `[DECIDED]` **Each message type is a Pydantic model**, kept in one place.
  The Server, the portal, the docs and the JSON Schema for web clients are all
  generated from those models.

**Authentication** (JWT, as you suggested, with a few additions; built in S5,
§8.25, and the portal in S6, §8.26, but for the active-character cap)
- `POST /api/v1/auth/login` returns a short-lived **access JWT** (about 15
  minutes) plus a **refresh token**. The refresh token is an opaque value
  stored on the Server, so it can be revoked. JWTs alone can't be revoked
  before they expire, which matters for bans, password changes and "log out
  everywhere".
- To play, the client asks for a **play ticket**:
  `POST /api/v1/sessions {"character": 123}` returns a single-use ticket
  that expires after about 30 seconds. The client opens the WebSocket and sends
  `{"t": "hello", "d": {"ticket": "..."}}` as its first message (there is no
  separate `auth` message, so every connection opens the same way). This step
  exists because browsers can't set an `Authorization` header on a WebSocket,
  and putting tokens in URLs leaks them into logs.
- The Server checks the active-character cap (§5.2) when it issues a ticket.
- The portal logs in the same way, using the account credentials the player
  types. On top of that, it is allowed to forward an IP only because it is on
  the authorized list.

### 6.4 Updates without copyover (`[DECIDED]`, 2026-12-16)

`[DECIDED]` Copyover goes away, but we need an equivalent for deploying
updates. Built in S6 (§8.26). The `copyover` command is still there, but it
only restarts the Server in place, by the same steps.

- **Updating the Server.** An admin runs `shutdown reboot` (later, the deploy
  tool may ask the Server over an admin API).
  1. The Server warns everyone, stops accepting commands, saves the world and
     every character, and ends each session with a `bye` whose reason is
     `restart` and whose `resume` is true (§8.23). The client already has its
     **resume token**, from its `welcome`.
  2. The Server exits, and the process supervisor (systemd or similar) starts
     the new version.
  3. The portal keeps the telnet sockets open. It shows something like "The
     world shimmers...", holds the typed input, and keeps retrying the
     connection. Once the Server is back, it reconnects each session with its
     resume token, and the player lands where they stood. A web client does
     the same thing in JavaScript.
  4. A resume token is single-use and expires after a few minutes. If it's
     lost, the player simply logs in again.
- Downtime lasts as long as saving and loading take. Running old and new
  servers side by side isn't worth it, because there is only one live world.
- **Updating the Portal.** The portal is small and rarely changes. The plan is
  to restart it, which disconnects the telnet players. A later option on Linux:
  the old portal passes its sockets to the new one, the way copyover once did.
- `[DECIDED]` **A crash is handled the same way** (2026-12-16). The tokens and
  each character's room are in the database, so players are put back from
  their last save.

### 6.5 Out-of-band data: GMCP and live state

`[DECIDED]` Adopted as written below: the package registry, STATE and EVENT
packages, dirty-marking, deltas sent at the output flush, subscriptions, and
the portal translating to GMCP.

**One registry, two kinds of package.** Each piece of out-of-band data is a
*package* declared once on the Server:

```python
@package("char.vitals", gmcp="Char.Vitals", kind=STATE, max_rate=0.25)
def char_vitals(session) -> dict:
    ch = session.character
    return {"hp": ch.hit, "maxhp": ch.max_hit, "ki": ch.mana, ...}

@package("room.info", gmcp="Room.Info", kind=STATE)
def room_info(session) -> dict: ...

@package("comm.channel", gmcp="Comm.Channel.Text", kind=EVENT)
class CommChannel(BaseModel):          # the shape of the payload
    channel: str
    sender: str
    text: str                          # with colour codes
```

- A **STATE** package describes something that *is*: vitals, status, room,
  inventory, group. The Server keeps the last value it sent each session and
  sends again only when the value has changed.
- An **EVENT** package describes something that *happened*: a channel message,
  a death, a level gained. Game code emits it with
  `session.emit("comm.channel", ...)` or `room.emit(...)`, and it is sent
  straight away, never merged with others.
- The same registry produces the documentation and the schema for §6.3, so
  every package's shape is written down in one place.

**Sending only what changed.** A STATE package isn't pushed each time a field
changes, because HP can change ten times in one combat round.
1. Game code marks a package as possibly stale with
   `mark_dirty(ch, "char.vitals")`. Hooks on the relevant fields can do this
   automatically, or the Server can mark everything on every flush to start
   with.
2. At the output flush after each action (§4.4), the Server rebuilds every
   dirty package for every session that has **subscribed** to it, and compares
   the result with the last value sent.
3. If it differs, and the package's `max_rate` allows, the Server sends a
   **delta** holding only the changed keys:
   `{"t": "char.vitals", "d": {"hp": 812}}`. On subscribe and on resume it
   sends the full value marked `"full": true`.

That's simple and always correct. Rebuilding a small dict per player per flush
costs little. If profiling ever says it isn't cheap enough, more precise dirty
marking speeds it up without changing what gets sent.

**Subscribing.** A session receives only the packages it asked for.
- Telnet: the portal turns `Core.Supports.Set ["Char 1", "Room 1", ...]` into
  `{"t": "client.supports", ...}` for the Server.
- A web client sends `client.supports` itself.
- Text-only clients subscribe to nothing, and the Server does no work for them.

**Where GMCP happens.** The Server never handles GMCP itself (it's
protocol-agnostic). It sends typed messages, and the **portal translates**
them using the `gmcp=` names in the registry, which it fetches from the Server
at startup. GMCP clients such as Mudlet usually expect the whole package
rather than a delta, so the portal keeps the latest full state for each
session, applies each delta to it, and sends the complete GMCP message. A web
client applies the deltas itself.

**From the client to the Server.** GMCP a client sends (for example
`Char.Skills.Get` or custom client packages) reaches the Server as
`{"t": "gmcp", ...}`. Handlers are registered the same way:
`@gmcp_handler("Char.Skills.Get")`.

**Initial set of packages:** `Core` (Hello, Supports, Ping), `Char.Vitals`,
`Char.Status`, `Char.Base`, `Room.Info` (with exits and a room id usable by
mappers), `Comm.Channel.Text`, `Char.Items` (later), `Group` (later). Where an
IRE or Mudlet convention for a package exists, follow it so existing client
scripts and mappers work.

### 6.6 Open questions

- `[OPEN]` The HTTP stack: Hypercorn and ASGI (with Starlette or FastAPI),
  aiohttp, or raw aioquic and h2? It should be chosen with HTTP/3 and
  WebTransport in mind.
- `[OPEN]` What the REST API covers beyond accounts, chargen and admin mode
  (§7): who's online, help files, character info?
- Room IDs for mappers: answered by the proposal in §4.1.

## 7. Admin mode (replaces Oasis OLC)

### 7.1 Desired design

- `[DECIDED]` **Oasis OLC is not ported.**
- `[DECIDED]` Instead there is an **admin mode** for viewing and editing the
  game. It's entered by an **account**, not a character.
- `[DECIDED]` It doesn't need the polish players see. More detail and raw JSON
  are fine.
- `[DECIDED]` Ideally, admins use a **web client** for it rather than telnet
  text menus.

### 7.2 Proposal (`[PROPOSED]`)

**It's the REST API.** Admin mode is a set of endpoints under
`/api/v1/admin/...`, built on the same Pydantic models as everything else:

```
GET    /api/v1/admin/{kind}?zone=30&q=fountain   → list or search (rooms, objects, mobs,
                                                     zones, shops, triggers, help,
                                                     accounts, characters...)
GET    /api/v1/admin/{kind}/{id}                  → the full JSON document
GET    /api/v1/admin/{kind}/schema                → JSON Schema (from the Pydantic model)
PATCH  /api/v1/admin/{kind}/{id}                  → change some fields; validated, then saved
POST   /api/v1/admin/{kind}                       → create
DELETE /api/v1/admin/{kind}/{id}                  → delete (with a check that nothing
                                                     still refers to it)
GET    /api/v1/admin/{kind}/{id}/history          → who changed what, and when
```

- **One generic editor instead of one per kind.** OLC needed a hand-written
  menu system for each kind of thing. Here, the web admin client reads
  `/schema` and draws a form from it. Ready-made libraries do this, such as
  JSON Forms and react-jsonschema-form. Adding a field to a Pydantic model makes
  it editable everywhere, with no editor code to write.
- **Telnet still works, without menus.** For an admin on telnet, the portal's
  admin mode offers a few generic commands over the same API:
  `list rooms zone=30`, `show room 3001` (prints the JSON), `set room 3001
  name "Kame House"`, `create`, `delete`, `history`. It's ugly but complete, and
  it needs no work per kind of thing.
- **Every change is audited.** Who made it, when, and a diff of before and after,
  kept in the same audit store as the alt log (§5.2). It also gives an undo.
- **Permissions by level.** Each endpoint, or each kind of thing, declares the
  minimum `superuser_level` needed to read it and to write it. Admin mode checks
  the account's level directly; `@mantle` is only for acting in the game as a
  character.
- **Prototypes versus live things (§4.1).** Editing a prototype changes what
  *future* instances look like. Editing a live instance changes only that one.
  Rooms have no prototype, so a room is simply edited in place.
- **Zones are a containing thing.** A builder's permissions are per zone, and a
  zone's editor lists the rooms linked to it, rather than a vnum range.
- **Admin mode and play at the same time.** An admin can have admin mode open
  in the browser while playing a character over telnet or the web. They're
  separate sessions on the same account.

### 7.2a What the Python OLC leaves for admin mode (2026-12-05)

The telnet OLC was cleaned up first (§8.16), and some of it carries over:

- **The field tables** (`olc/fields.py`): `fields_of(kind)` already gives
  each editable field's attribute, kind, limits, label and help for rooms,
  exits, objects, mobs, zones, shops, guilds, triggers, help, houses,
  socials, assemblies and the config. A `/schema` endpoint and the generic
  `list`/`show`/`set` commands can start from them, and `Field.read()` is
  the validation `PATCH` needs.
- **The world edits** are `GameWorld` methods (creating and deleting rooms,
  prototypes, shops, guilds and zones; the unsaved list; zone commands as
  `Zone` methods), so `POST`, `DELETE` and saving call what the OLC calls.
- **`Character.can_edit_zone`** is the per-zone permission check to build on.
- What doesn't carry over: the menus, `Editor.ask()` dialogs and the text
  editor are telnet's.

### 7.3 Open questions

- `[OPEN]` Where do edits go: live straight away, or into a draft that an
  admin commits? Drafts fit the later move to SQL (one transaction per commit),
  and let someone build a whole zone before players can see it.
- `[OPEN]` The minimum levels for each kind of thing, once the permission
  scheme (§5.3) exists.
- `[OPEN]` DgScripts editing: a code editor in the web client (syntax
  highlighting, a test run)? This depends on the scripting decision (§4).

## 8. Verification strategy

### 8.1 Step 1: parity with the C++ (`[PROPOSED]`)

In Step 1 the Python must do *exactly* what the C++ does, so every check
compares their output. The existing harness falls into two groups.

**Checks whose output is already plain files: usable from Python as they are.**
- `verify.sh`: `statedump.txt` (everything the boot loaded) and byte-identical
  saves after loading and re-saving every player, account, zone and etc file,
  with the RNG seed and the clock pinned. The Python writes the same
  `statedump.txt` format, and its saves are compared byte for byte. **This
  checks the whole file I/O and boot layer**, the first big milestone, before
  any command runs.
- Bot journals (`tests/corpus/`) are files. With the same RNG and the same
  world, a Python replay must produce the same output fingerprints.

**Checks defined in C++ code: the hard part.** `test_commands`,
`test_techniques`, `test_scripts`, `test_login`, `test_olc` and the scene files
(`scenes_*.cpp`) run *inside* the C++ process. They boot the fixture world,
set up players, fork for each case, and write a transcript. The transcript is
text, but the **cases are C++**. Options:
- **(a) Turn the cases into data.** Write each scene as JSON or TOML: the setup
  (players, levels, states, items, rooms), the inputs, the seed, and the clock.
  Change the C++ harness to read them, and write a Python harness that reads
  the same files and writes the same transcript format. One set of cases, two
  runners. This is work in the C++ first, but it's the only option where the
  two sides can't drift apart.
- **(b) Port the scene code to Python by hand**, and compare its transcripts
  with the C++ ones. That's faster to start, but the two sets of cases can
  disagree without anyone noticing.
- **(c) Drive both servers over sockets** with scripted sessions. Simple and
  completely independent of language, but slower, and it can't fork for each
  case or freeze the clock as precisely.

`[DECIDED]` **(a) for commands, techniques and scripts, (c) for login and
network journeys** (they already use real connections).

Scale of (a), measured 2026-11-27: about **6,000 scenes** in `scenes_*.cpp`
and the test files, whose `SETUP(...)` blocks use roughly **190 different
helpers and setters** (`char_set_race`, `char_set_skills_base`,
`char_set_admlevel`, `imm`, `exercises`, `carrying`, `seated_on`...). Those
become a fixed vocabulary of setup actions, implemented in both harnesses. The
conversion is scripted where possible, and it's checked by the C++ transcripts
coming out unchanged. It's test code, so the C++ freeze doesn't cover it.

**The scene format (done 2026-11-27).** All 6,175 `test_techniques` scenes
are data, in 11 files under `libs/dbat/tests/scenes/PART.scenes`. The format
is documented in `tests/scene_lang.hpp`:
```
scene "implementor, with a snoop of another" "who" seeds=1
    char_set_admlevel(att, ADMLVL_IMPL)
    let a = nullptr
    let b = nullptr
    for c in others_of(att)
        if char_is_npc(c) || !char_get_desc(c)
            continue
        if !a
            a = c
        elif !b
            b = c
    if a && b && !is_snooped(b)
        char_get_desc(a).snooping = char_get_desc(b)
        char_get_desc(b).snoop_by = char_get_desc(a)
```
- **Setups:**
  - **Statements:** calls (the GameWorld argument is implicit), `let`,
    reassigning a local, field writes (`x.field = …`, `world.time_info.day = …`),
    and `for`, `if`, `elif`, `else`, `break` and `continue` with indented blocks.
  - **Expressions:** C's operators, plus lists `{a, b}`, records
    `{.name = "case"}` for struct parameters, and flags joined with `|`.
  - **Names:** calls go to the game's functions by their C++ names. Constants
    and enum members are spelled as in C++ (`aff_flag::zanzoken`).
  - **Ranges:** a loop over one of the game's ranges (`room_people()` and the
    like) walks it by the range's own rules: a snapshot, skipping whoever has
    gone. The interpreter keeps the real range, not a copy of its pointers.
- **C++ side:**
  - `tests/scene_lang.cpp` is the parser and interpreter. Every name, function,
    argument count and field is checked when a file loads.
  - `tests/scene_bindings.cpp` is the registry of shared functions, kit helpers
    and fields. Bindings are template-deduced, one line each, with defaults
    given explicitly.
  - `tests/scene_constants.cpp` comes from `tools/gen_scene_constants.py`: 2,161
    constants and 762 enum members from the game's headers.
  - Each file's own helpers stay in its `scenes_PART.cpp`, registered by
    `register_PART()`. They are scoped to that file: two files had different
    helpers with the same name (`account`, `seated_on`).
  - `scene_kit.hpp` gained a few helpers where the C++ used a lambda or reached
    into a struct (`others_of`, `snoop_first`, `first_named`, `fresh_affect`…).
    The C++ list of scenes is gone.
- **Python side:** `dbat.harness.scenes` parses all 11 files into the same
  structure, and its tests check that it reads all 6,175 scenes.
- **Conversion:** `tools/scenes_to_data.py` did it mechanically from
  `6b543189`, the last commit with the C++ lists. That commit was also the
  baseline.
- **Proof:** the full `test_techniques` transcript (**309,292 cases**) is
  **byte-identical** to the baseline's, after each step and at the end.
- **The other drivers' grids are data too** (`tests/scenes/*.grid`, same
  format, read by both C++ and Python):

  | File | Holds | Cases (all byte-identical to the baseline) |
  |---|---|---|
  | `commands.grid` | skipped commands, tester levels, 4 states (as setups), 19 arguments | 121,296 |
  | `techniques.grid` | 66 attacks, 4 attackers, targets, charges, levels, defences, seeds, 53 situations (setups with a `skill` input) | (part of the 309,292) |
  | `login.grid` | 210 journeys: lines, answers by state, setups | 210 |
  | `olc.grid` | 291 journeys: lines, the builder's level, setups | 291 |

  `test_scripts` needed nothing: its cases are the world's own triggers, and
  its synthetic ones in `tests/scripts/` were already data. Its driver logic
  gets a Python twin with the script engine.
- **ASan found a bug in the interpreter** that the debug build hid: a
  `std::vector<const char *>` argument pointed into strings from a temporary
  copy of the list. It's fixed, and all four drivers then ran clean under ASan
  (431,089 cases, no failures).
- **Baseline crashes:** the unchanged `HEAD` has 34 deterministic segfaults
  (exit -11) in `test_techniques`. They come from 10 scenes, each run by every
  attacker: `dc 1`/`dc 2`/`dc 3` by an implementor, `return` with someone in
  the body, `purge Victim` by an immortal, and `switch` into the dummy or into
  a body left behind. The transcripts record them, so the comparison holds,
  but they're real bugs in the game.

**Golden fixtures for the foundations:** the RNG sequence, the C integer
helpers, formatting, colour processing, `one_argument` and the other parsers,
and DG expression evaluation. A small C++ program prints results for a fixed
list of inputs, and the Python must match them all.

### 8.2 Step 2: behaviour

From Step 2 on, byte-for-byte parity with the C++ server is off the table: the
RNG differs, quirks are fixed, and saves are JSON. Checks have to be about
**behaviour**, not identical bytes. The Step 1 Python server becomes the
reference, and the Step 1 tests become its regression suite.

- `[PROPOSED]` **The importer is checked against the C++ loader.** For every file
  in `data/`, the Python importer and the C++ server must agree on what was
  loaded. A small C++ tool dumps the loaded world and players as JSON, and the
  importer's output is diffed against it. This is the strongest check
  available, because loading has nothing to do with randomness.
- `[PROPOSED]` **The cmdcompare scenes become behaviour tests.** Scenes with no
  randomness (look, inventory, movement, shops, help) should give the same text
  apart from fixed quirks. Fights and anything else random get checked by their
  outcomes (someone died, the experience landed in a range) rather than the
  exact text.
- `[PROPOSED]` **Dependency injection for the RNG**, so tests can force
  particular rolls.
- `[PROPOSED]` **Round trips**: load JSON → save JSON → identical JSON.
- `[PROPOSED]` Chargen, the portal and the session protocol get their own tests,
  written against §5 and §6.

### 8.3 Python's own reference (`[DECIDED]`, 2026-11-29)

Since the switch, the checks compare Python with **Python's own recorded output**,
not the C++'s. The reference lives in the repo, so the safety net for the
clean-up work no longer needs the C++ or a scratch directory.

- **Where:** `py/tests/reference/`, zstd-compressed transcripts (`.txt.zst`,
  through the standard library's `compression.zstd`). About 10.5 MB in all,
  where the C++'s plain transcripts took about 1 GB.

  | Set | Files | What a case is |
  |---|---|---|
  | `commands/` | `shard0..15` | a command, argument, level and state |
  | `techniques/` | `shard0..23` | an attack or a scene, with its seed |
  | `login/`, `olc/` | `shard0..7` | a login journey, an OLC journey |
  | `bot/` | `journals0..7` (the inputs), `shard0..7` | a bot journal |
  | `scripts/` | `fixture`, `synthetic` | a trigger |
  | `statedump/` | `first-reset`, `boot`, `r2` | a statedump section, a saved file |

  The shards stay as the C++ ran them: within a shard (bot aside), what one
  case saves the next finds, so the split is part of what the cases do.
- **The workflow:** a change that should change nothing must leave every
  check the same. A change meant to change what the game does is recorded:
  `uv run python -m dbat.harness.DRIVER --record` (scripts: `... scripts SET
  --record`; statedump: `... reference --record`), reviewed with `git diff`,
  and committed with the code. Recording prints how the new output compares
  with the old first. For readable diffs, once per clone: `git config
  diff.zstd.textconv "zstd -dcq"` (`.gitattributes` marks the files).
- **pytest** reads the reference with no setup. The commands, techniques and
  bot drivers take minutes each and are marked `slow`: `uv run pytest` leaves
  them out, `uv run pytest -m slow` runs them, `-m ""` runs everything.
- **What a record holds:** as before, with two additions. An exception of
  Python's is outcome `-1` with its last line, and a pending case `-2` with
  why. A bot journal's record also has each file that saving everything at the
  end changed (size and hash), then `test_bot`'s restart, ported: the game
  booted again from that save, everything saved again, whatever came out
  differently (as a diff), and any object that didn't come back. The first
  recording has 27 such changes, every one an affect saved back in another
  place (the order affects load in), which the C++ bot also allowed.
- **Real data** stays out of the repo (`data/` is gitignored and holds real
  players' files). With `DBAT_REAL_DATA` naming a copy, the real triggers
  (`scripts real`) and the real statedump stops (`reference --real`) run
  against a reference kept beside the copy, in `DIR.reference`.
- **Retired:** the stubbed script sets (scripts run as if empty, from P4) and
  the comparison of the bot's saves with the C++'s kept copies. The drivers
  still take a directory of the C++'s old transcripts (`python -m
  dbat.harness.commands DIR`), and `reference REF OUT` still compares with a
  `tools/py_ref.sh` reference, for as long as those are wanted.
- **New bot journals** still come from the C++ bot (`--make`): the twin only
  replays them. Porting the bot's play is for later.
- **First recording:** each set was recorded from Python while being compared
  with the C++'s transcripts. Every case came out byte for byte as the
  C++'s, except the 70 where the C++ crashes (36 commands, 34 techniques):
  all `dc` (disconnect a connection), where Python raises an
  `AssertionError` instead of a segfault. The reference records that (`-1`,
  `AssertionError`). Recording again gives the same bytes.

  | Set | Cases | Compressed |
  |---|---|---|
  | commands | 121,296 | 1.6 MB |
  | techniques | 309,292 | 7.9 MB |
  | login | 210 | 100 KB |
  | olc | 291 | 176 KB |
  | bot | 1,014 journals | 1.2 MB, with the journals |
  | scripts | 73 fixture, 214 synthetic | 36 KB |
  | statedump | 48 at each of 3 stops | 60 KB |

- **A trap:** case names aren't unique across shards. 92 techniques names
  appear in two shards each, never twice in one, and each shard compares
  only with its own part. Regrouping the shards would need the names made
  unique first.

### 8.5 Flags as Python flags (`[DECIDED]`, 2026-11-29)

The flag families are `enum.Flag` classes now (`dbat/flags.py`, `GameFlag`),
each self-contained: a member is `NAME = bit, label, description`, so a flag's
bit (the file format, given explicitly), its label as players see it, and what
it means are in one place.

```python
class RoomFlag(GameFlag):
    DARK = 0, "DARK", "Dark"
    DEATH = 1, "DEATH", "Death trap"
    INDOORS = 3, "LIGHT", "Indoors"      # the label is the old table's (quirk kept)
```

- **Decided:** `enum.Flag`, not IntFlag (families don't mix: testing an
  `AffFlag` against room flags is a `TypeError`, the protection that caught the
  C++'s mix-ups); `RoomFlag.DARK` naming; the names-based form uses lowercased
  member names (`{"dark", "indoors"}`), for a future save format; setting a flag
  on an entity goes through one generic `set_flag()` (Stage 3); `label_list()`
  takes a separator and gives `""` for none, each display adding its own
  `or "None "`.
- **A value** is set-like (`flags | X`, `X in flags`, `flags & ~X`, iterating
  gives the members set) and immutable: `room.room_flags |= RoomFlag.DARK`
  assigns a new value. A bit the family doesn't name doesn't exist
  (`boundary=CONFORM`, since K27 in §10): building a value drops it, and the
  loaders log a file's once per family (`TextReader.flags()`).
- **The class carries everything:** `count()`, `from_bit(n)`, `by_label()`,
  `labels()` (the old name table, derived: a gap reads "UNUSED"); per value
  `words()`/`from_words()` and `letters()`/`from_letters()` (the files' two
  forms, byte-identical), `names()`/`from_names()`, `has_bit()`/`with_bit()`/
  `toggled_bit()` (menus and scripts that go by number; an unnamed bit is never
  set), `unnamed()`, `named_bits()`,
  `label_list()`, `mask_label_list()`, and `flag.bit`, `flag.label`, `flag.doc`.
- **Stage 1:** `tools/gen_flag_classes.py` wrote the 27 families: members from
  the old enums, labels from their name tables, descriptions from the C++
  headers' comments. A test checked each against what it replaced, entry by
  entry (and past the end), before anything moved.
- **Stage 2:** every use moved (`tools/flags_codemod.py`): renames
  (`room_flag.dark` to `RoomFlag.DARK`), the constructors and free functions,
  and then the `flag_set` methods, rewritten only where pyright reported a
  `GameFlag` receiver. `flag_set.py`, `flag_traits()` and the old enums are
  gone. **Every case is identical** (the whole suite, the real data, the live
  server). The traps met, each fixed by hand:
  - **aliasing:** a function that mutated a flag set it was handed now returns
    the new value (`_change_flag`, the pfile reader, DG's `setaffects`); two
    toggles that changed a local copy (`char_plr_toggle`, `char_prf_toggle`);
    getters' results mutated in place (now real setters);
  - **ints:** `family(n)` meant bit n (now `from_bit(n)`, or `toggled_bit(n)` in
    the OLC menus, which took any number); `.value` was the bit, now the mask
    (now `.bit`, three places); `int(flag)` (now `.bit`);
  - **untyped code** (`Any`, `# type: ignore`) that pyright couldn't follow:
    found by grepping for the old methods;
  - **names:** DG's trigger kinds and the scene files (`room_flag::dark`, shared
    with the C++) look flags up by their old names, now mapped;
  - the single-flag field `affected_type.bitvector` defaulted to bit 0, not
    none.
- **Stage 3:** the ~28 per-family helpers (`char_aff_flagged`, `char_plr_set`,
  `obj_extra_toggle`, `room_flagged`, `zone_set_flag` ... about 2,300 calls)
  are one trio, `dbat/entities/flags.py`:

  ```python
  has_flag(ch, AffFlag.BLIND)
  set_flag(ch, AffFlag.BLIND)          # set_flag(ch, AffFlag.BLIND, False) clears it
  toggle_flag(obj, ExtraFlag.GLOW)     # and gives whether it's set now
  has_flag(g.room(vnum), RoomFlag.DARK)
  ```

  The entity's type and the flag's family pick the field from one table
  (`AffFlag` is a character's `affected_by` or an object's `bitvector`;
  `PlayerFlag` and `PrefFlag` a player's, which an NPC doesn't have). Each old
  helper's quirks are kept: a preference asked of an NPC logs once a call, as
  before; a mob flag on a player reads as unset, and setting `ISNPC` on one
  writes that bit of the player flags; a missing room has no flags. An
  impossible pairing (a room's affects) is a `TypeError`. `set_flag()` and
  `toggle_flag()` are the one place an entity's flags change (the game-state
  writes that set a field directly moved there too), where events can hook in.
  The scenes, shared with the C++, still call the setters by their C++ names:
  `harness/scene_kit.py` keeps those as one-line shims.
- **Stage 4:** the 27 name tables are gone; their uses read the family's
  `labels()` (shops' private copy of the trade flags' table too, identical to
  it). The flag modules in `consts/` are maintained by hand from now on.
- **Verified** after Stages 3 and 4: every case identical (the quick and slow
  suites, the statedump, the real data, the live server). **Speed:** pulses on
  the real world (10 players, 3,000 pulses) went from a mean of 3.1 ms to 3.7 ms
  and 23 to 32 over 100 ms (worst 476 ms to 522 ms): `enum.Flag` operations and
  the trio's dispatch cost more than the old int tests in hot code (combat, mob
  activity). `[TODO]` Profile and take the hot paths back (a cached dispatch, or
  plain bit tests where it matters), keeping the API.

### 8.6 Races and senseis as classes (`[DECIDED]`, 2026-11-30)

A race and a sensei are Python classes now, each one shared instance, reached
through one import:

```python
from dbat.races import Race
from dbat.senseis import Sensei

class Saiyan(Race):
    id, key, name = 1, "saiyan", "Saiyan"
    ...

if ch.race is Race.SAIYAN and ch.sensei is Sensei.BARDOCK: ...
```

- **Decided:** `Race.SAIYAN`-style access (the constants keep the old suffixes:
  `Race.NAMEK` is class `Namekian`, `Race.BIO` class `BioAndroid`); the ids stay
  only for the legacy files (pfiles, mob files, the statedump, DG's
  `%actor.race%`/`%actor.class%`, medit's numbered menus, copyover), read
  through `Race.by_id()`/`Sensei.by_id()` and written as `.id`; `Race.by_key()`
  and `Race.all()` for the rest. The hierarchy is flat for now (no
  `Halfbreed(Saiyan)`), so identity checks keep the old meaning.
- **The class carries the data** the name tables and chains held: names
  (`name`, `pc_name`, `lower_name`, `abbrev`), `playable`, `mimicable`,
  `rpp_cost`, can transform or revert, noisy transformations, size, height and
  weight, body parts; and **the rules** that differ: `allows_sex()` (Namekians
  are neutral), `soft_caps(ch)`, `soft_cap_type`, `max_transform_tier(ch)`,
  `trans_table(ch)`, `form_names(ch)`. A sensei has its names, `short`, `style`
  (its martial art), `pc_ok` and `available_for(race)` (the race-only senseis).
  `matches(ch)` stands in where a predicate is passed as a value (tables in
  shops, guilds, training).
- **Copies:** `copy`/`deepcopy` give the same instance, so a mob copied from
  its prototype keeps `ch.race is Race.X` true.
- **`partial_match(text, options, key=str, exact=False)`**
  (`dbat/util/match.py`) is the general matcher: case-insensitive by design,
  options sorted by `key` so a tie goes to the first alphabetically, an exact
  match first, then the first prefix unless `exact`; it gives the option itself
  or None.
- **Behaviour changes, reviewed and re-recorded:**
  - **The legacy senseis are Commoner.** The 16 d20 and NPC class ids (14–27,
    29, 30) read as `Sensei.COMMONER` (id 28, unselectable, the deliberate
    catch-all). 24 real mobs used them: Assassin 12400; Blackguard 6600–6604,
    19200, 19202, 19203; Dragon Disciple 6605; Mystic Theurge 7000–7003, 7007;
    NPC Expert 6165, 20099; NPC Warrior 6101, 6203; Shadowdancer 800–804. Only
    the Shadowdancers (the Shrouded Assassins, unused) had behaviour, a throw
    special and double experience, both dropped. The d20 rank checks
    (`char_is_assassin()` and the rest) were the level for any class already
    and stay so. The techniques reference was re-recorded (52 cases now read
    "Commoner begins to instruct you").
  - **Chargen and `mimic` match partial names** ("sai" picks Saiyan) over the
    choices the character has. The wizard `set race` keeps `exact=True`. No
    transcript changed (the corpus types whole names); `tests/test_races.py`
    covers it.
  - **`mimic` is a `Race | None`, None when not mimicking** (only a hoshijin
    can mimic). The C++'s int used 0 for both none and Human, so a hoshijin
    who mimicked nothing looked Human (in act messages, `status`, the form
    shown to others), and "mimic human" was always "already mimicking". Now
    they look Hoshijin and Human can be mimicked. The pfile's `Mimi` line is
    written only while mimicking, so 0 there is Human; an unknown number reads
    as none, logged (no real pfile has a `Mimi` line). The techniques
    reference was re-recorded (about 80 cases: the runic act lines, the
    hoshijin `status` and the mimic scenes). The scene runner turns a
    scene's number into a `Race` or `Sensei` where a parameter wants one.
- **Kept:** Commoner's `style` is `"\n"`, what the old table gave past its end. medit's
  "no class" test is `is Sensei.ROSHI` (the C++'s 0). Per-class arrays still
  count `NUM_CLASSES` and index by `.id`.
- **Removed:** the `RACE_*`/`CLASS_*` constants, the six name tables and the
  private ones, `sensei_style`, the `char_is_<race>`/`char_is_<sensei>` helpers
  and the old free functions (`race_name()`, `sensei_is_pc_ok()` ...).
  `tools/gen_race_classes.py` wrote the classes from the old tables (checked
  against them id by id before they went); `tools/races_codemod.py` moved the
  uses; pyright found the rest. The scene files, shared with the C++, still
  name `RACE_ANDROID`; the scene resolver maps them.
- **Verified:** the refactor stages identical in every check (the quick and
  slow suites, the statedump, the real data, the live server); the two changes
  differ only as above. **Speed:** pulses on the real world (10 players, 3,000
  pulses) a mean of 3.58 ms, 31 over 100 ms, worst 510 ms: no worse than after
  the flags (3.7 ms, 32, 522 ms).
- **The transformation texts are the races' too:** each class has its
  `forms_menu` (what `transform` alone lists), `transform_echoes` and
  `revert_echoes` (by tier, to the actor and to the room), and the unlock rules
  as methods: `unlock_problem()` (a Bio-Android's absorbs, a Majin's second
  form), `unlock_rpp_cost()`, `unlock_ps_cost()` (an Android's first upgrade).
  Saiyans pick the Legendary texts and menu in `forms()`/`transform_echo()`/
  `revert_echo()`; Halfbreeds share the Saiyans' texts (the Legendary's too,
  as before) but have their own menu. `race_display_forms()`,
  `race_echo_transform()`, `race_echo_revert()` and `race_check_trans_unlock()`
  are a few generic lines each (`systems/races.py`, 1,717 lines to 451).
  `tools/gen_race_echoes.py` moved the strings from the chains' syntax trees;
  the old functions and the new gave the same output and costs for every race,
  tier 0–7, Legendary or not, and a spread of absorbs, levels, RPP and PS
  (7,720 cases), apart from Human's impossible tiers (0, 5–7), which said
  nothing and now say the "go tell an admin" line every other race did.

### 8.7 Skills and spells as enums (`[DECIDED]`, 2026-11-30)

Skills and spells are two `enum.Enum` families now (`dbat/skills.py`), each
member carrying the data the game reads; the 600-slot `g.spell_info` table and
its 256 `spello()`/`skillo()` calls are gone.

```python
from dbat.skills import Skill, Spell

class Skill(_Ability):
    TOUGH_SKIN = 406, "tough skin", SkillFlag.STRMOD | SkillFlag.ARMORALL
    ...

char_get_skill(ch, Skill.ZANZOKEN); Skill.TOUGH_SKIN.label; Skill.find("zan")
```

- **Decided:** `enum.Enum`, not IntEnum (pyright finds every mix-up of a
  number and a skill); two families, `Skill` (154, numbers 400-557) and
  `Spell` (91, under 400; most are the d20 game's), with `type Ability = Skill
  | Spell` for what an affect comes from; readable member names, made from the
  labels (`SKILL_TSKIN` is `Skill.TOUGH_SKIN`, `SKILL_REPAIR` `Skill.FIX`,
  `SPELL_PARALYZE` `Spell.STONE`, `SPELL_DG_AFFECT` `Spell.SCRIPT_INFLICTED`).
  The name players see is `.label` (`.name` is Enum's own); `.id` is the
  files' number.
- **Lookups:** `Skill.by_id(n)`, `ability_by_id(n)` (the numbers don't
  overlap), `Skill.find(name)`/`Spell.find(name)` (find_skill_num's rule: the
  first by number whose label the name abbreviates, word by word), and for
  numbers from files and menus, `label_of(n)` (the old table's label, "!UNUSED!"
  for one it never filled), `is_spell(n)` and `skill_name(n)`.
- **What a member keeps:** only what something read. A skill: its label and
  flags. A spell: targets, routines, violent, save flags, wear-off message and
  spell level. Never read, and gone: mana and ki costs, school, domain, minimum
  levels, races' and classes' learnability (every entry's was "cross-class",
  so guild.py's checks of it were always true), position, components.
- **The table's leftovers kept as they behaved:**
  - names come from the table as built, the last registration winning (the
    C++ registered `SKILL_POISON` four times: "poison", "dark metamorphosis",
    "healing glow", "poison");
  - `Spell.POISON` (33), `Spell.STONESKIN` and `Spell.GROUP_RECALL` were never
    filled (poison's entry went under `SKILL_POISON`'s number), but the code
    uses them as affect types: members labelled "!UNUSED!", with no data,
    which `find()` skips;
  - the languages (`SKILL_LANG_COMMON`, 141, and the rest) are numbers below
    the skills', which a character's skills never held: `char_get_language()`
    is 0, as every lookup of one was, and the C++'s setting of 141 at start is
    noted where it was;
  - the `ART_*` numbers (1000 and up) were past the table, so their branches
    in the spell routines never ran: gone, noted.
- **The edges keep the numbers:** the pfiles (`Skil`/`SklB`, the affects,
  `Forg`), the mob and world files (an exit's skill check, a mob's affects, a
  magic item's spells, an object apply's `specific`), the guild files and
  gedit's menus (a guild's list stays by number), oedit's spell menus, DG
  (`%spell%`, `%actor.skill(...)%`, `dg_cast`), the statedump and copyover.
  Raw numbers in the code are named now (`attack_skills`, the majin and
  hoshijin lists, the perfectable skills, 425, 440, 481, 497, 498, 530, 531,
  539); `attack_skills` moved from `consts` to `systems/combat.py`. A ki ball's
  `kitype`, the skill being forgotten and an exit's `dcskill` are `Skill | None`.
- **Casting:** `call_magic()` takes a `Spell`, or a magic item's number: past
  the old table nothing happens; within it the cast triggers fire with the
  number and, for no spell, nothing more, as the table's empty entry did.
- **Behaviour change, reviewed:** a pfile skill numbered 400-599 that no skill
  has (only one real file has any: an odd one listing every number from 9 to
  1000) is dropped as the file is read, with a SYSERR line, where it was kept
  and written back; an affect (in a pfile or a mob file) of a number that is no
  skill or spell is not loaded, as an impossible one already wasn't (no real
  file has one). Immortals were also given 100 in those numbers; nothing showed
  it.
- **Removed:** `g.spell_info` and `spell_info_type`, `mag_assign_spells()`
  with `spello()`/`skillo()`, `find_skill_num()`, `skill_type()`, the 157
  `SKILL_*` and 102 `SPELL_*`/`ART_*`/`ABIL_*` constants (`consts/skills.py`
  keeps only `SKILL_FIRST` and `SKILL_TABLE_SIZE`, the files' range; the
  `SKILL_LANG_*` languages stay), `unused_spellname` (`UNUSED_LABEL`) and the
  unreachable `art_abundant_step()`.
- **Verified:** every check identical (the quick and slow suites, the
  statedump, the live server) but for the change above: the real data's odd
  pfile (its 46 numbers logged and dropped) and the bot's characters, which
  rolled skills in every number and kept those no skill has (954 cases differ
  only in saved files' hashes, 48 also in the state fingerprint or a saved
  file's diff line numbers, no message or result), and the techniques' test
  characters, given every number from the scenes (`for i in range(400, 560)`)
  or as immortals (the victim's file 46 lines shorter in every case, no
  message or result); the three references re-recorded. The scenes (shared
  with the C++) pass skills as numbers: the scene runner turns a number into
  the member a parameter wants, 0 into none where it takes none, and leaves
  out a call for a number no skill has.
- **Speed:** pulses on the real world (10 players, 3,000) a mean of 3.46 ms,
  31 over 100 ms, worst 506 ms (3.58, 31, 510 before).
- **Tools:** `tools/gen_skill_enums.py` wrote the enums from the built table
  and the rename table (`C_NAMES`, which the scene files' C++ names go
  through); `tools/skills_codemod.py` renamed the uses; pyright found the
  rest. A test checked every member against the table, number by number,
  before it went, and `find()` against `find_skill_num()`.

### 8.8 Entities: classes, methods, components (`[DECIDED]`, 2026-11-30)

The C structs that have a vnum or an id are Python entities now: `Character`,
`Object`, `Room`, `Zone`, `Shop`, `Guild` (`dbat/entities/`), each holding its
world, with the game's logic as their methods and what they hold as
components. The free functions taking `(g, ch, ...)` and the accessor layer
are gone.

```python
from dbat.entities import Character, Object, Room

ch.send("You feel {}.\r\n", mood)          # was send_to_char(g, ch, ...)
if ch.current_power_level() > foe.effective_maximum_power_level(): ...
ch.inventory.add(sword); sword.leave(); ch.equipment.equip(hat, WEAR_HEAD)
for mob in ch.room.occupants: ...
proto = g.mob_prototypes.find(vnum); mob = proto.spawn()
```

- **Decided:**
  - **Names:** `char_data` became `Character`, `obj_data` `Object` (not
    Python's `object`: legacy names and the C++'s comments call these objects),
    `trig_data` `Trigger` (renamed only).
  - **The world:** every entity holds `world` (its first field, no default:
    `Room(g)`), shared by copies (`assign()`), left alone by `reset()`. An
    entity's methods don't take `g`; other functions still do.
  - **Methods:** names spelled out (`getCurPL` became
    `current_power_level()`, `decCurKI` `lose_ki()`, `char_get_name`
    `display_name()`), from a table the user reviewed (`tools/e5_renames.py`).
    Computed values are methods, not properties, so a getter that later takes
    an argument changes no call, and it's plain they're getters.
  - **Character's methods** are 13 mixins in `entities/character/` (vitals,
    carrying, skills, senses, appearance, body, forms, combat, following,
    places, status, affects, lifecycle). Slots allow one base with fields, so
    a mixin has `__slots__ = ()` and its methods annotate `self: Character`,
    which pyright allows only with `reportGeneralTypeIssues` off in those
    files. What a prototype has too is in `*Template` mixins, on
    `MobTemplate`.
  - **Rooms stay referred to by vnum:** Room has its methods (`is_dark()`,
    `cooking_fire()` ...), and the null-safe helpers by vnum (`room_sect(g, v)`
    and the rest, `room_utils.py`) stay, calling them, with the old defaults
    for no room.
  - **Every setter is a place to hook client updates (GMCP) later:** the
    setters with logic are methods; a plain field (`ch.gold = v`) gets one by
    becoming a property, which changes no caller. Inventory, Equipment and
    `leave()` are where moves and holdings change.
  - **The DG `}R300` ID format** waited for its own plan: done in §8.9.
- **Prototypes:** `ObjectTemplate` (what an object file stores and oedit
  edits) is the base of `ObjectPrototype` (with the C++'s `obj_index` count
  and special folded in) and `Object` (what a live one has: location, id,
  state); mobs likewise (`MobTemplate`, `MobPrototype`, `Character`, players
  included). `world.object_prototypes`/`mob_prototypes` replace the index and
  prototype tables; `proto.spawn()` the body of `read_object()`/
  `read_mobile()`; `obj.prototype`/`ch.prototype` find one back. The C++
  copied a whole prototype into a new copy, and a prototype's other fields
  were always a fresh one's: `from_prototype()` is clear, then the template's
  fields. Copies go by kind (into a prototype the template, from one the
  template and fresh fields, live to live all). The editors keep a live-type
  working copy and commit by kind. The mob loader reads into a scratch
  Character and keeps its template; saving works a mob's points out on a
  Character made from it.
- **Components** (`entities/components.py`), views over the entity's own
  storage, so the files, copies and the statedump see only fields:
  `ch.inventory`/`obj.inventory`/`room.inventory` (adding and taking out as
  `obj_to_char()`, `obj_to_obj()`, `obj_to_room()` and their reverses did, by
  owner), `room.occupants`, `ch.followers`, `ch.equipment` (`[pos]`,
  `equip()`, `unequip()`), and `leave()`/`.room` on objects and characters.
  Walking one takes a snapshot when asked for, visiting a member only if it
  still exists and is still there (iterate.hpp's rule). The `Has*` types and
  `Placeable` are slot-less Protocols. Storage renamed for them: `equipment`
  is `worn`, `followers` `follower_ids`.
- **Accessors:** the simple ones became field reads and writes; the id
  references properties (`ch.fighting`, `obj.sitting`: by id, through the
  world); the player-only fields properties keeping the NPC SYSERR line
  (`ch.gauntlet`); the rest methods. Tables that named one field per entry
  name its path (`entities/field_paths.py`: `getter()`, `setter()`,
  `set_path()`; `"real_abils.str"`, `"genome[0]"`), through getattr and
  setattr so a property's setter runs: the pfile tags (`int_field("Sex ",
  "sex", PFDEF_SEX)`, `text_field("Voic", "voice")`; a tag whose writer isn't
  the field's own keeps it, as "Name", which reads the aliases and writes the
  display name, and the abilities, read into the real ones and written from
  the affected ones), the wizard `set` command, training, RP. Tables of
  functions take unbound methods (`Character.gain_base_power_level`).
- **Duplicates merged:** the 11 d20 prestige-class checks (all `level > 0`)
  are `has_class_ranks()`, the seven shadow dragons `is_shadow_dragon(n)`;
  `char_is_affected` was `has_flag`; `obj_container_flags` had two copies (one
  masked to 32 bits, as `with_word()` already does); `_base_pl` was `basepl`.
- **The scene files** (shared with the frozen C++) still call the old names:
  `dbat/harness/legacy_api.py` keeps each as a function, which the scene
  bindings find. A test checks every scene name resolves, and that no game
  module imports legacy_api or calls one of its names.
- **Kept on purpose:** `iterate.py`'s walks over a list held in a variable and
  rooms by vnum; `obj_to_room()`/`char_to_room()` by vnum; `character_utils`
  (415 lines: helpers about no one character, the methods' tables);
  `relocate.py`'s vehicle and weight helpers.
- **Verified:** every check identical, stage by stage (E1-E6): the quick and
  slow suites, the statedump, the real data, the live server; no reference
  re-recorded. Collapsing `obj_from_char()`/`obj_from_room()`/`obj_from_obj()`
  into `leave()` was checked first by logging, over the whole suite, every
  call where `leave()` would have gone elsewhere (none).
- **Speed:** pulses on the real world (10 players, 3,000) a mean of 3.50 ms,
  against 3.72 ms for the code before E5 and 3.76 ms before the entities, all
  timed the same day.
- **Tools:** `tools/entities_codemod.py` (`rename`, `accessors`,
  `properties`, `components`, `methods`), with `tools/e5_renames.py`,
  `tools/e5_methods.py` and `tools/e5_wire.py`; `tools/e6_pfile.py` and
  `tools/e6_accessors.py`. pyright found the rest; what it can't see (a
  name imported only for the checker but used at run time, a table keyed by
  exact type such as `flags._FIELDS`) was looked for by hand.

### 8.9 DG Scripts, Pythonic (`[DECIDED]`, 2026-12-01)

`dbat.dg` keeps the script language byte for byte, but its Python no longer
has the C++'s shape: §8.8's philosophy applied to the script engine.

```python
from dbat.dg import events

events.greet(actor, direction)              # was greet_mtrigger(g, actor, dir)
if not events.drop(obj, actor, to_floor=True): return
mob.scripts.attach(g.trigger_prototypes.find(vnum).spawn())
actor.script_field("gold", "", reader)      # what %actor.gold% reads
g.scheduler.schedule(g, func, data, pulses)
```

- **Modules named for what they are:** `program.py` (lexing, parsing),
  `interpreter.py`, `expressions.py`, `variables.py`, `fields/`,
  `triggers.py`, `owners.py`, `scripts.py`, `dispatch.py`, `events.py`,
  `scheduler.py`, `commands/`, `uids.py`, `olc.py`, `wizard.py`. Classes are
  CapWords (`Program`, `Line`, `RunState`, `Frame`, `Variables`,
  `Trigger`), from a table the user reviewed (`tools/g_renames.py`). The
  linked lists are lists: an owner's triggers, a mob's memory.
  - Quirk kept: a trigger taken off mid-walk is followed by the successor it
    had (`Trigger.removed_next`), as the C++'s frozen `next` pointer was.
- **Owners:** Character, Object (through `ObjectTemplate`) and Room each
  inherit a ScriptOwner mixin (`owners.py`: `CharacterOwner`, `ObjectOwner`,
  `RoomOwner`), which answers what differed by kind: how it finds things, its
  room, its log line, its UID. The `isinstance` branches on the owner are
  gone. `owner.scripts` is a view (`scripts.Scripts`, as §8.8's components
  are): `triggers()`, `attach()`, `detach()`, `extract()`,
  `assign_from_prototype()`. They replace `assign_triggers()`,
  `add_trigger()`, `remove_trigger()`, `dg_ensure_script()`,
  `copy_proto_script()` and `extract_script()`.
- **Triggers:** `TriggerTemplate` is the base of `TriggerPrototype` (what the
  world files define, in `world.trigger_prototypes`, with its live count and
  `spawn()`) and `Trigger` (an attached instance: its run, variables and wait;
  `.prototype`, `vnum()`). `trig_index`, `find_trigger()`, `read_trigger()`
  and `trig_data_copy()` are gone. Quirk kept: trigedit's copy of a prototype
  to its instances (`TriggerPrototype.instances_of`).
- **Commands, one implementation each** (`commands/`, by theme: messages,
  loading, moving, acting, world, tables), run against a `Runner` per kind
  (`MobRunner`, `ObjectRunner`, `RoomRunner`) that holds the per-kind
  differences: the log line, the room, how targets are found, where echoes
  go. Merged for every kind: zoneecho, recho, door, damage, load, purge; for
  objects and rooms: echo, asound, send, echoaround, force, teleport, at (the
  mob keeps its own, which check charm). The language's names (`msend`,
  `osend`, `wsend`) are unchanged.
  - Fixed (the user's decision): `oload`/`wload mob <vnum> <room>` always
    failed, as in the C++ (the room argument kept a leading space). No real
    trigger used it.
- **Events:** the game calls `dbat.dg.events`, one function per event
  (`greet`, `command`, `speech`, `drop`, `give`, `cast`, `leave`, `load`,
  `timer` ...), taking no `g`; each fires the mobs, objects and rooms it
  concerns, in the order the game always has. `dispatch.py` has the
  per-kind dispatchers (`mob_greet`, `object_drop`, `room_enter` ...) that
  the events and the scripts harness call.
  - Arrival stays several events (`entry`, `enter`, `entry_remembered`,
    `greet`, `greet_remembered`), because the call sites differ, and those
    differences are kept: portal arrivals skip the room's enter and the
    mobs' greet; login and spells run `greet_remembered` even after a
    refused greet; wizard and script teleports fire only the room's enter.
- **Fields are a method of the entity** (the user's idea):
  `entity.script_field(name, arg, reader)`, the same on Character, Object
  and Room. Each class has its table, `SCRIPT_FIELDS` (a `FieldTable`),
  filled in `fields/character.py`, `object.py` and `room.py`, so the entity
  modules import nothing from DG: a plain field is one line
  (`fields.path("alias", "name")`), the rest small functions
  (`@fields("align")`). What a table hasn't is the kind's fallback: its
  global variables, the object's "any other field starting with e" quirk,
  the void room (whose fields are the game's globals). A test checks each
  table against the C++'s field list and every path.
  - `reader` (the reading script's owner, trigger and type) wasn't in the
    plan: `canbeseen`, `global` and the error logs need who asks.
  - Not done: a field given an argument (`%actor.gold(10)%`) still assigns
    the attribute; it moves to the entity's setters once they exist (§8.8,
    client updates).
- **Variables:** `Variables.set(name, value, context)` has `add_var()`'s
  checks (no dots in a name, the length limit, both logged); `add_var()` is
  gone.
- **The scheduler:** `g.scheduler` (`Scheduler`) is one heap by due pulse,
  newest first among those due at the same pulse, as the C++'s queue put
  them. It replaces the ten bucket lists (`event_q`, `queue`, `q_element`)
  and `event_create()`/`event_cancel()`. Checked against the old queue's run
  order on 1,500 random runs of scheduling, cancelling and re-queueing.
- **UIDs** (`uids.py`; the plan's one reviewed behaviour change):
  - `%actor%` gives `}C305` (character id 305), an object `}O1300005`, a room
    `}R300` (its vnum). `Uid(kind, id)` parses and prints them; the letter is
    read in either case, as command arguments come lowercased.
  - The old `}12345` is still read, by its range; so are bare numbers where
    an id is expected (`remote`, `rdelete`, `attach`, `detach`, `makeuid`,
    `vdelete`).
  - `%x.id%` stays the bare number (the user's decision, from a survey of the
    1,833 real uses): about 1,750 feed `remote`/`rdelete`, which read either;
    one stores it in an object's cost and three show it to players, which
    need a number. 17 `%send% %x.id% ...` lines in the world were broken
    before and still are (the fix is `%x%`).
  - Lookups take a `Uid`. One of the wrong kind finds nothing without a log
    (the "belongs to a ..." line is gone); a miss reads `find_char: no
    character with uid }C335 ...`.
  - The id ranges (`MOB_ID_BASE` ...) stay until ids are persistent (§4.1).
    No saved variable held a UID (the 104 real `.mem` files).
- **Kept on purpose:** the storage the save files read (`script_data`,
  `script_memory` in `structs.py`); the OwnerRef a waiting script uses to
  find its owner again (by kind and number); the C++ file names in
  docstrings, for provenance.
- **Verified:** G1–G6 identical everywhere: the quick and slow suites, the
  statedump, the real data, the live server, and the scripts differential
  test (every real trigger, 1,831 cases, the synthetic set and the fixture's).
  The merged commands were checked with an extra trigger file run on HEAD and
  on the new code (217 cases the same). G7's re-recorded references (the
  scripts sets, bot, techniques) were reviewed case by case with old UIDs
  mapped to the new form: what's left is the lookup-miss wording and one
  echoed error line that shows the lowercased `}c2`.
  - Found on the way: E6 had removed `char_set_pc_name()`, which a scene
    helper called, so 224 technique cases had quietly gone pending. They run
    again, and a test against Python's own reference now fails on any
    pending case (`Tally.ok(pending_allowed=False)`).
- **Tools:** `tools/g_renames.py` (the reviewed table) and
  `tools/g1_rename.py` (the renames, through the AST).

### 8.10 Commands as classes (`[DECIDED]`, 2026-12-01)

Each command a player sees is a class, in a fixed collection sorted by
priority. The old table (`CMD_INFO`), its `do_x(g, ch, argument, cmd, subcmd)`
functions, `acmd()` and the `SCMD_` numbers are gone.

```python
class CmdTribeam(KiAttack):
    names = (Name("tribeam", "tribe"),)   # the first is the key; the second part is its sort_as
    priority = 10
    min_position = POS_FIGHTING
    attack = TRIBEAM

ch.execute_command("tribeam dummy")       # as typed: triggers, specials, checks
CmdTribeam.run(ch, "dummy")               # the body alone, as code calls a command
```

- **`Command`** (`commands/base.py`): the class says its names, priority and
  limits, and `can_use()`/`can_see()`; an instance runs, knowing who typed it
  (`ch`, `g`), the name it was picked by (`name`), what they typed (`typed`),
  the rest of the line (`args`) and the `match` (None when code ran it).
  `parse()` is a hook, empty for now: a way to declare argument shapes waits
  for its own plan. `find_char()` and the other finders, and `reject()`, are
  methods.
- **Discovery:** `load()` imports every module under `dbat.commands`; each
  class with `names` registers itself (a base class has none), and the list
  is then fixed. Two classes claiming a name, or a class made later, is an
  error. Every Command class lives under `dbat.commands`; the logic of some
  stays elsewhere (`olc`, `db`, `systems`, `dg`), called by thin classes.
- **Matching** (`commands/table.py`, `g.commands`): the first entry whose
  name starts with the word, and whose level and admin level the character
  reaches, in order of priority (highest first), then name; the socials come
  last. A test holds what the old table picked for every prefix at every
  level and admin level (41,377 cases).
  - Priorities step in tens, so a new command can slot in between, and
    belong to an idea, not one command: movement (100, the cardinal
    directions 105) beats everything. A step of 5 settles a tie inside a
    family (`imotd` over `immlist`).
  - `inventory`/`i` ties with movement on purpose: `i` picks it, `in` picks
    `inside`.
- **Base classes for shared code**, with class attributes in place of the
  subcommand numbers: `Move`, `DoorCommand`, `Channel`, `PrivateSay`,
  `DropBase`, `Toggle`, `NotHere`, `TextPage`, `LookBase`, `OasisCommand`,
  `MobCommand`, `WizUtil`, `KiAttack`, `Strike`, `AreaAttack`, `ChargedBall`
  and a few more.
- **Guard names:** `qui` and `shutdow` are second names of `quit` and
  `shutdown`, which refuse unless picked by the whole word.
- **`execute_command(line)`** is a method of Character, Object and Room
  alike.
- **The command number is gone:** special procedures get the `Match` (or
  None), and `cmd_is(match, "buy")` compares its name. A social is an entry
  in the table whose data is its messages, all of one class, `Social`.
- **Quirks kept:** special procedures are told the wrong name for a diagonal
  (`movement._MOVED_AS`); `%text.mudcommand%` gives `RESERVED` for a prefix
  of it.
- **Changed, with the user's agreement:** `helpcheck` and aedit's "command
  already exists" go by name, not the old table's order; `disable` works on a
  class (all its names), no longer on every row that shared a function and
  subcommand (so `buy` doesn't take every shop command with it, `grab` leaves
  `hold` on, and `quit` takes `qui`), and writes 0 in the file's subcommand
  column.
- **Not commands:** the beasts' attacks, `do_auction`, `do_gmote` and
  `do_insult` are plain functions; no player's command is made of them. The
  scene files still name C++ functions: `harness.legacy_api.command_function`
  maps those.
- **Verified:** K1 and K3-K7 identical everywhere (the commands, techniques
  and bot drivers, the statedump, real data, the live server), with nothing
  re-recorded; K2's re-recorded references were checked to differ only in
  helpcheck's order.
- **Not done:** the bodies keep their shape (each `execute()` binds `g`, `ch`
  and `argument` from `self`).

### 8.11 Constants as enums (`[DECIDED]`, 2026-12-02)

The constants that were really enums are classes: 51 `Enum` families in
`dbat.consts`, instead of about 750 ints and the tables read by them
(stages E0-E6).

- **The base** (`dbat/game_enum.py`): `GameEnum` members are
  `NAME = id, label, ...` and the family's own data (`Direction.abbr`,
  `Sex.his`, `Liquid.thirst`, `WearSlot.shown`). `.id` writes a file's
  number and `by_id()` reads one; `find()` is `search_block()`'s rule;
  `labels()` is the old table.
- **Order** is `OrderedEnum`'s, within the family (Position, Size, LogLevel,
  Ban, ShopOperator). `AdminLevel` alone is an `IntEnum`, since it is an
  amount too (a board's or a help entry's least level).
- **A number where a member belongs** is a type error. pyright misses some
  (`in (3, 4)`, an f-string, a field set by name with `setter()` or
  `set_path()`), so a member has no truth value, formatting one raises, and
  `DBAT_ENUM_STRICT=1` makes comparing one with a number raise.
- **None** is `None`: no size, no preference, no song, worn nowhere.
- **Numbers no member has:** a loader logs it and uses the default
  (`member_or()`, or `enum_field()` in player files); no file of the real
  data has one.
- **Still numbers:** `obj.value[]` (its `VAL_*` indexes wait for typed views
  of their own), read through `obj.material()`, `liquid()` and
  `attack_type()`; a zone command's arguments; `damtype()`'s attack numbers.
- **`dbat.consts`** is maintained by hand: each module lists its names in
  `__all__`, and the package exports them all. About 430 names nothing used
  are gone, and `tools/gen_py_consts.py` with them.
- **The scene files** keep the C++'s names and numbers:
  `harness.legacy_api.SCENE_CONSTANTS` has the names, and
  `scene_run.convert()` makes a number the member a parameter wants. A few
  scenes set looks or songs no member has; those get a stand-in
  (`scene_run._unknown`).
- **Changed, with the user's agreement:** `hydromancy flood` refuses an
  unknown direction; `set` refuses the one number past the last hair or eye
  (4 techniques cases); trigedit's "Intended for" refuses a number but 0 to 2
  (1 olc case, 26 bot journals, which a copy with the refusal off matched).
- **Quirk kept:** `users` shows a connection choosing a hair style as "Hair
  Color", and the other way round.

### 8.12 Entity data as Python containers (`[DECIDED]`, 2026-12-02)

The C++'s fixed-size arrays, counts and linked lists on the entities are
dicts, sets and lists of what is there, as groundwork for JSON storage
(stages D0-D7). The text files, output and scripts are as they were.

- **Sparse dicts:** absent is the old empty value, and setting that value
  removes the key (`dbat/sparse.py`, `set_or_drop()`). A character's `worn`,
  `bonuses`, `limbs`, `training`, `news_read`, `conditions`, `comm_hist`,
  `color_choices` and `buoys`, a room's `exits`; `bought_forms` is a set.
- **Order is never the dict's:** what shows, saves or rolls walks the family
  (`for slot in WearSlot`) and looks each up as it's reached, so equipment is
  still walked by wear slot, and a script may purge a worn thing on the way.
- **Reached through methods** (`ch.equipment[slot]`, `ch.limb()`,
  `ch.training()`, `room.exit()`), whose setters are the hook points for
  client updates.
- **New families:** `Limb`, `Stat`, `NewsBoard`, `Mutation`.
- **Genomes:** a bio-android's `genomes` is a list of `Race`, a mutant's
  `mutations` a list of `Mutation`; `add_genome()` and `add_mutation()` refuse
  a duplicate and a third. The files keep `Geno` and `Gen1`, read by race.
- **An object's affects and spells** go by place, with gaps, but are only as
  long as needed: `affect_at(i)` and `set_affect()`, `spell_at(i)` and
  `set_spell()`. Its bits are set whether or not it has affects.
- **A guild** has a `set[Skill]` and a set of feat numbers.
- **References** (`entities/refs.py`): `fighting = character_ref()` beside
  `fighting_uid: int | None`; None for nobody, where the C++ had 0. One gone
  from the game reads as None, though its id stays.
- **Houses, boards and their messages, bans, assemblies and disabled commands**
  are lists, with no counts or links.
- **Unused** fields and structs are gone.
- **Still as they were:** `obj.value[]` (with `VAL_*`), the id lists, flags,
  the pools of objects' unique ids. How a dict's keys are written in JSON is
  for that plan.
- **Changed, with the user's agreement:** a guild file's number that is no
  skill is logged and dropped (8 lines of the real data), and gedit takes only
  skills it lists; kyodaika is its affect, the old genome 11 being dropped (one
  player); only a bio-android's Namek gene lets a starving character drink; a
  giant's size is no longer a telepath's. The techniques recorded again: 16
  cases' text, and 4,064 saves of characters that can't be made in play.
- **Fixed:** an assembly numbered below the first of two or more overwrote
  another (a port bug: C and Python divide -1 by 2 differently).
- **Quirk kept, to be dealt with later:** kyodaika never turns off
  (`has_affect_setting()` sees only affects that change no stat). Fixed in
  §8.13: kyodaika asks `is_giant()`.

### 8.13 Pythonic combat (`[DECIDED]`, 2026-12-03)

The fighting code is a package of its own, `dbat/combat/`, written as Python
rather than as the C++'s long functions (stages C0-C11). Until C11 nothing
changed: all 65,908 combat-driver cases stayed identical through C1-C10.

- **Coverage first (C0):** a combat driver, `harness/combat.py`, with scenes
  written in Python and recorded into `tests/reference/combat`. No stage
  started before the driver reached its code.
- **Names for the numbers** (`combat/kinds.py`): `AttackKind` (with its range,
  per-level cost, whether it's physical, raged or a blow), `DamageSort`,
  `HitSpot`, `Outcome`, `Flight`, `Hold`, `GroupAttack`. Files and scenes keep
  their numbers (`.id`, `by_id()`). `combo` and `combine` are an `AttackKind`
  and a `GroupAttack`, or None; `Character.hold` is a `Hold` or None.
- **`Hit`** (`combat/hit.py`) replaces `hurt()`: `Hit(attacker, target, damage,
  sort).deal()` runs a tuple of small named steps in order, each of which may
  end the hit. Objects have steps of their own (`hit_object.py`).
- **One engine** (`combat/engine/`): `Attack` with `Strike`, `KiAttack`,
  `WeaponBlow`, `BeastAttack`, `AreaAttack` and `ChargedBall`. A command is
  made for each use, so it is the shot. Data is class attributes, a hook is an
  overridden method, and a class missing what it needs is refused at import.
- **Texts** are `AttackText` records in `commands/offense/texts/`, moved by
  codemod so that no text was retyped.
- **Death messages** are a table by terrain, sort and roll (`death_msgs.py`);
  balls in flight are a view of the object for each kind, with `tick()`
  (`flight.py`); rounds, combos, mob AI and powering up have modules of their
  own.
- **Speed:** a fight-heavy benchmark beside the pulse one. Fights ended about
  11% faster, and the pulse about 2% slower.
- **Quirks:** kept through C10, each a named flag or method. In C11 the user
  went through 71 of them: 60 fixed, 11 kept. The fixes are listed in the
  decision log and in `CHANGELOG_GAMEPLAY.md`. The combat cases were recorded
  again, and every changed case was put down to a chosen fix by its first
  difference.
- **Kept on purpose** (balance, or a choice the user made): only the last worn
  piece with a material counts for armour; only the first follower is incensed
  by a death; each spiral blast costs five times its ki; two-handing makes you
  harder to hit with; disarm gives no chance half the time; an off hand's arm
  and leg hits land on the chest; fury favours ki and weapons; mob
  counterblows go by intelligence; the costs of missing a spent victim;
  genocide's vanishing doesn't start a fight; a sadist's kill halves the mob's
  experience; heeldrop and area attacks check things in their own order.
- **Suppression** has no part in a fight any more: the reserve it would have
  used is never kept (`suppressed()` is always 0), so this changed nothing.
  The `suppression` field, and its save tags, stay.

### 8.14 The world without `g` (`[DECIDED]`, 2026-12-04)

The C++ passed the `GameWorld` (`g`) to about 2,000 functions, because its
entities had no way back to it. Python's do (`Entity.world`, §8.8), so a
function handed an entity or a connection takes the world from it (stages
W0–W7). Nothing changed in play: every stage was byte-identical.

- **The rule:** a function with a required entity or connection parameter
  takes no `GameWorld`. If its body needs one, its first line is
  `g = ch.world` (from the first such parameter), so the rest is as it was.
  `tools/check-world-param.py` counts those that still do, against a
  baseline; it is at 0.
- **Connections** carry their world: `descriptor_data.world` (now
  `GameSession.world`, §8.17) is the first field, with no default, so chargen, the nanny and every OLC editor (as
  methods too) take none.
- **`act()`** takes the world from `ch`, else `obj`, else `vict_obj` if it is
  an entity; with none of them it does nothing.
- **Callback families** changed together: a `Callable[[GameWorld, ...]]` type
  lost its `GameWorld` with all its members (`SPECIAL`, the guild, shop,
  focus, reward, wish and stat tables, the OLC menus, the nanny's states).
- **GameWorld methods** for what needs only the world: lookups (`g.room(v)`,
  `g.obj_proto(v)`, `g.mob_proto(v)`, `g.zone(v)`, `g.zone_holding(v)`,
  `g.shop(v)`, `g.character_by_uid(u)`, `g.find_character(name)`,
  `g.player_name(id)`, `g.board(v)`, `g.assembly(v)`), what is in a room
  (`g.room_people(r)`, `g.room_contents(r)`, `g.players_in_room(v)`), making
  things (`g.read_object(v)`, `g.read_mobile(v)`, `g.create_money(n)`),
  broadcasts (`g.send_to_room(...)`, `g.send_to_all(...)`, `g.send_to_imm(...)`)
  and the clock (`g.now()`). The old functions are gone; the scene files'
  names for them are one-line wrappers in `harness/legacy_api.py`.
- **An optional entity** gives the world after its None check, where the body
  needs none without it (`obj_get_vnum`, `obj_to_room`, `char_to_room`, the
  `mag_*` functions).
- **Still taking `g`:** functions with nothing to take it from (by vnum, id or
  name), the room-by-vnum field helpers (`room_sect(g, v)` and the like, left
  for a plan on locations), whole-world updates and ticks, booting, loading
  and saving, the scripts' internals, and functions that need the world when
  their entity is None (`timed_dt`, `star_phase`, `_change_door`), or roll
  dice before checking it (`roll_pursue`).
- **Speed:** unchanged within the benchmark's noise.

### 8.15 Save and load (`[DECIDED]`, 2026-12-04)

The file code that came over from the C++ (`db/` and `io/`, about 9,300
lines) read like C: scratch arrays carried from one record to the next,
`f.number(old)` returning the old value when nothing was read, `-1` returns,
and format, entity building and game logic in one function. It was rewritten
as Python in stages L0–L9, **with the file formats unchanged**, and laid out so
that JSON (§3, §4.3) can come in behind the same calls.

- **Three layers:**
  - `dbat/legacy/<kind>.py`: each old format as pure functions, shaped like
    the `json` module. `loads(...)` builds entities from text or raises
    `load_error`; `dumps(...)` returns the file's text. They know nothing of
    paths, atomic writes or what the game does about a failure.
  - `dbat/storage/<area>.py` (`world`, `players`, `rent`, `houses`, `boards`,
    `text`, `etc`): the only thing the game calls. It knows where files are,
    which format a kind uses, atomic replacement and backups, and what to log.
    A JSON writer is a new module behind it.
  - Game features that lived in `db/` moved out: `systems/boards.py`,
    `houses.py`, `mail.py`, `aliases.py` and `zone_reset.py`, and bans and
    disabled commands beside their commands. `db/` and `io/` are gone.
- **Reading primitives:**
  - `util/cscan.py` holds C's number-reading rules (`scanf(text, fmt)`
    returns a tuple with None where reading stopped, plus `c_atol`,
    `c_strtod`, `ascii_flags`), pinned by the golden `io.jsonl` cases.
  - `legacy/text.py`'s `TextReader` is iterable (`lines()`, `records(label)`,
    `tilde_string()`, `fail(msg)` with the file and line), and `LineCursor`
    looks at one line at a time.
  - `legacy/fields.py` describes "`<tag>: <value>`" records (the pfile,
    hcontrol, accounts, mob especs) once per field, with its codec and
    default; a player's defaults are a table of their own.
- **Writing:** `storage.files.replace(path, text, backup)` writes a whole file
  or nothing (`.tmp`, fsync, rename, `.bak` when asked); `append()` for logs.
  Paths are `storage.paths.player_file(PlayerFile.RENT, name)` and the like.
- **The ratchet:** `tools/check-file-io.py` counts imports of the file layers
  and direct file operations anywhere else (leaving out `net/platform.py` and
  `util/log.py`). It is at 0.
- **Names:** C names became snake_case under the seam (`Crash_load` →
  `storage.rent.load_rent`, `House_save_all` → `storage.houses.save_all_houses`,
  `readUserIndex` → `storage.players.account_exists`). Scene files' old names
  (`save_char`) are wrappers in `harness/legacy_api.py`.
- **The damaged-file driver** (`harness/files.py`, L0): each kind's fixtures
  cut at every line, with a line dropped, a line halved and a number made a
  word, 2,524 cases for 37 kinds, recorded into `tests/reference/files`.
  Every stage up to L7 left it, the statedumps, real data and a byte round
  trip of every saved file identical.
- **Quirks (L8):** kept until the review, then the user approved a fix for
  every one (A1–A15, B1–B27, and four found afterwards). They are listed under
  "Quirks fixed" in §10, and those a player can notice are in
  `CHANGELOG_GAMEPLAY.md`. The rules now are:
  - a field a line lacks takes its default, never the previous line's;
  - each line is read once and whole: no cut at a NUL or at 255 characters,
    only a real newline taken off, and no last line read twice;
  - a damaged file is logged and the game goes on; a record that can't be
    read is refused with a `load_error`, not read out of place;
  - what a file holds is kept on a save: order, unknown lines, a field the
    reader used to drop.
  The references (files, olc, bot and real data) were recorded again, and
  every changed case was put down to its fix. Of 5,098 real files, 1,900 now
  change on a load and save, against 1,937 before.
- **Kept from the C++ on purpose:** the formats themselves, and the golden
  C-rule cases, except those the port departs from (fgets() pieces, NUL and
  over-long lines), which `tests/test_io.py` skips with the reason.
- **Speed:** boot unchanged (14.5 s on the real data), save-all about 8%
  faster.

### 8.16 The OLC, Pythonic (`[DECIDED]`, 2026-12-05)

The Oasis OLC that came over from the C++ (`olc/`, 9,811 lines, plus
trigedit's 351 and chargen's stat editor) was session classes with C inside:
states numbered with `range(N)` and dispatched by long `if` chains, a
`_CONTEXTS` dict for the help, 369 `write_to_output(d, ...)` calls, menus as
one long format string each (22 files exempt from the line length), the same
flag and list menus written out in every editor, and the world edits as free
functions in `gen*.py`. It was rewritten in stages O0–O11 **with the same
commands, menus and output**, and each editable field is described once for
admin mode (§7) to read later.

- **`Editor`** (`olc/editor.py`) holds its connection and its world, so no
  method takes `d`. `ask(handler, prompt, help)` says where the next line
  goes, and the help comes with the question; `ask_number` refuses text
  that isn't a number. `parse(line)` calls the handler. A sub-dialog (extra
  descriptions, the script list, a flag menu) is asked the same way and
  returns through a `then` callback. `edit_text(slot, limit, done)` opens
  the text editor; `send`, `clear_screen`, `open`, `attach`, `leave`,
  `log_leave` and `release` are methods. The editors are `RoomEditor`,
  `ObjectEditor` (oedit and iedit), `MobEditor`, `ZoneEditor`, `ShopEditor`,
  `GuildEditor`, `ConfigEditor`, `HelpEditor`, `HouseEditor`,
  `SocialEditor`, `AssemblyEditor`, `TextFileEditor`, `TriggerEditor` and
  chargen's `StatPoints`. `ConnectionState.REDIT` and the rest stay (the
  journeys, `who` and scripts read them).
- **Widgets** (`olc/widgets.py`): `FlagMenu` and `ChoiceMenu` over
  `list_columns`, each taking its texts so every editor's output stayed the
  same. Menus with a layout of their own (redit's exits, zedit's command
  list, gedit's and hsedit's) keep their own render code.
- **Field tables** (`olc/fields.py`): `Field(attr, kind, label, help, ...)`
  with a `FieldKind` (text, text block, number, decimal, choice, flags,
  toggle, vnum, list), its limits, and `read()` turning what was typed into a
  value or `REFUSED`. `fields(kind, ...)` registers a kind's table, and
  `fields_of(kind)` returns it. There are tables for `Room` and its exits,
  `Object`, `Character` (mob prototypes), `Zone`, `Shop`, `Guild`,
  `Trigger`, help entries, houses, socials, assemblies and the config
  (cedit's options describe their own `Field`).
- **The text editor** (`olc/text_editor.py`): a `TextEditor` on the
  connection (`d.text_editor`) with its `TextSlot`, limit and a `done`
  callback, which replaces `string_add`'s choices by connection state:
  boards, mail, news, the nanny and each OLC editor pass their own. The
  improved-edit commands (`/s`, `/l`, `/f`, `/r`, ...) take the
  `TextEditor`. `modify.py` is gone, and `do_skillset` moved to the wizard
  commands.
- **World edits** are `GameWorld` methods, from the `WorldEdits` mixin in
  `entities/world_edits.py`: `put_room`/`delete_room`, putting and deleting
  object and mob prototypes, `put_shop`, `put_guild`, `create_zone`, and the
  unsaved list (`mark_unsaved`, `mark_saved`, `is_unsaved`, `save_all`).
  Copies are entity methods (`Room.copy`, `Shop.copy_from`), a zone's reset
  commands are `Zone` methods (`insert_command`, `delete_command`,
  `remove_room_commands`), and `Character.can_edit_zone` replaces the free
  function.
- **Commands**: the openers, lists (`rlist`, `olist`, ..., `links`), copy,
  `dig` and `buildwalk` are in `commands/olc.py`, with their shared checks
  as helpers (`zone_to_edit`, `zone_to_save`). `session.py`, `oasis*.py`,
  `genolc.py` and the `gen*.py` modules are gone.
- **The ratchet:** `tools/check-olc.py` counts `write_to_output(d, ...)` in
  an OLC class, states as `range()`, `noqa: E501`, `.asking`, snake_case
  class names, and imports of the deleted modules anywhere. It is at 0.
- **Verification:** O0 added 47 journeys (`py/tests/scenes/olc_more.grid`,
  since the C++ grid is frozen) for the parse cases the 291 old ones missed,
  and listed what no journey can reach in `olc_unreached.md`. The olc driver
  stayed byte-identical through O9, with every other driver and the round
  trip.
- **Quirks (O10):** kept until the review, then the user approved a fix for
  57 of 61 (T1–T3, O1–O9, S1–S4, R1, B1–B4, B6–B10, M1–M5, Z1–Z3, G1–G2,
  A1–A3, D1–D3, D5–D16, C1–C3); kept on purpose: R2 (an empty name shows
  "undefined", as saving writes), B5 (copying counts as a change), D4
  (gedit's feats list has no help entry to give) and D17 (saving writes
  "undefined" for an empty name, since the files need a text). hedit's ban on
  two named players was deleted. They are listed under "Quirks fixed" in
  §10, and those builders or players notice are in `CHANGELOG_GAMEPLAY.md`.
  The olc, login and bot references were recorded again, and every changed
  journey was put down to its fix; the bot's records changed only in their
  output fingerprints.
- **Size:** `olc/` is 7,587 lines and trigedit 327; `commands/olc.py` grew
  from 297 to 1,567 with the openers, lists and dig, and `world_edits.py` is
  506. In all, 10,459 lines became 9,987. Speed unchanged.

### 8.17 The player's networking, Pythonic (`[DECIDED]`, 2026-12-06)

The networking a player goes through came over from the C++ one for one: a
`descriptor_data` struct with C-named fields, used through free functions
(`write_to_output(d, ...)` 666 times, `desc_*` wrappers for single fields,
`d.connected = ...` assigned 177 times); `isinstance(d.sock, int)` wherever
the socket was touched; the menus as `con_state` rows found by a linear
search, their handlers named after the C (`_state_delcnf1`); the accounts as
camelCase functions on an `account` struct; `-1`/`0`/`1` returns; and
`noqa: E501` over input, the prompt, the nanny, chargen and connections. It
was rewritten in stages N0–N9 **with the same menus, output, files and
timing**, and a seam between a session and what carries its bytes.

Scope: the player's path (the session, input, output and the prompt, colour,
the login and account menus, chargen, accepting, closing and idle time-outs,
copyover, and the main loop's pass over the sessions). `platform.py`'s system
calls, `server.py`'s loop, the heartbeat and `act()` are as they were.

- **`GameSession`** (`net/session.py`, was `descriptor_data`), with its world
  as the first field. Not named `Connection`: a `Connection` is to be split
  off from it later (§6), at the transport seam. Its fields have Python
  names (`account`, `output`, `commands`, `number`, `bad_passwords`,
  `idle_ticks`, `new_slot`, `loading`, `state` for `connected`), and its
  methods are `send(fmt, *args)` (formats only with args, as
  `Character.send`; returns the room left, which `shop.py` reads), `enter(state)`
  (the state and its menu's prompt), `read()` → `ReadResult`
  (`LINES`/`WAITING`/`LOST`), `flush()` → `FlushResult` (`SENT`/`FULL`/
  `LOST`), `parse(line)` (the state's menu) and `close()`. Its parts are
  classes: `OutputBuffer` (`room`, `write`, `reset`; the overflow rules,
  counted in characters), `CommandQueue` (a deque that counts the lines
  typed, for the flood check), `History` (`record`, `recall`) and
  `QueuedLine`. `Account` (in `structs.py`, `password` for `pass_`) has
  `load`, `save`, `create`, `delete`, `set_empty` and `empty_slots_named`;
  `accounts.py` keeps only `finger_account` and `reward_offline_user`.
  `ConnectionState` is unchanged: the journeys, `who`, scripts and copyover
  read it.
- **The transport seam** (`net/transport.py`; `harness/transport.py` since S6,
  §8.26, and without the parts for a copyover): a `Transport` protocol
  (`send`, `receive`, `close`, and `handle`, the descriptor for the poll and
  copyover, or None), with `SocketTransport` over `platform`'s calls and
  `NoTransport` (`NO_TRANSPORT`) for the harness's sessions and closed ones.
  What a session does with its bytes (cleaning input, the history, buffering,
  overflow, the prompt) stays the session's; `send_now(transport, text)`
  counts what was taken back in characters.
- **Input** (`net/input.py`): `clean_line`, `substitute` (pure) and the
  typed-line rules (`!`, `!text`, `^old^new`, `--`, the flood limit) as
  named functions, with the same limits.
- **Output and the prompt** (`net/telnet_link.py` since S3, §8.23; `net/prompt.py`):
  `colour_for` and `flush_output` behind `send` and `flush`; the prompt is a
  sequence of part functions, each its text or "", over tables for the
  charge, barrier, hunger and thirst bars (checked against the old prompt on
  20,000 random characters).
- **Menus** (`net/menus.py`): a registry of `Menu(parse, prompt, help)` by
  state, filled by `@menu(ConnectionState.X, prompt=..., help=...)`;
  `find_menu(state)` imports the menu modules on first use. `nanny.py` is
  `login.py`, its handlers named for what they do (`_account_name`,
  `_password`, `_account_menu`, `_main_menu`, `_confirm_character_delete`,
  ...), with a `_Takeover` enum for reconnecting and usurping; the editors'
  states and the equipment order register there with `help=True`. Chargen's
  handlers register the same way (the help menus and the negatives menu as
  wrappers passing a flag, so no handler compares states), its tables are
  PascalCase classes (`_Trait`, `_Answer`, `_Question`, `_Step`), and its
  kinds are enums.
- **Lifecycle** (`net/connection.py`, `net/game_loop.py`):
  `GameWorld.accept(transport, host)` makes, numbers and registers a session;
  `admit()` takes a newly connected client (or refuses it, through its
  transport), `accept_waiting()` takes one from the listener, `close_all()`
  and `GameSession.close()` close; the idle time-outs are
  `time_out_passwords` and `time_out_menus`. The loop's pass is
  `run_commands` (each session's `_next_command`, then `_run_command`: the
  text editor, the menu, or the aliases and the interpreter) and
  `finish_sessions`. Copyover writes `transport.handle`; its file is
  unchanged.
- **The ratchet:** `tools/check-net.py` counts `write_to_output(`,
  `descriptor_data`, `.connected`, `isinstance(... .sock, int)` and the
  camelCase account functions anywhere, and `noqa`, `range()` states,
  snake_case classes and `con_state(` in the networking. It went from 896 to
  0.
- **Verification:** N0 measured coverage and added journeys
  (`py/tests/scenes/login_more.grid`, 50 now, since the C++ grid is frozen;
  657 unreached lines of 2,681 became 205, each listed with its reason in
  `login_unreached.md`). The login driver stayed byte-identical through N7,
  with every other driver, the live server's copyover and the round trip.
- **Quirks (N8):** 27 found, kept until the review; the user approved a fix
  for 25, and kept Q24 (`set_current_stamina_percent`, in the entities) and
  Q25 (any line leaves the MOTD, as intended). Q28, found in the review (the
  checks on making a new character lived only in a handler nothing reached),
  was fixed after it. They are under "Quirks fixed" in §10, and what players
  notice is in `CHANGELOG_GAMEPLAY.md`. The login, bot and techniques
  references were recorded again and every change put down to its fix: the
  bot's 333 changed fingerprints by replaying each journal under the old and
  new code (only the fixed texts differ), its nine changed account files to
  Q5. Twelve golden colour vectors changed by hand (Q3).
- **Size:** `net/` went from 5,858 lines to 6,039, as lines that were exempt
  from the line length were wrapped (`menus.py` 56, `session.py` 217,
  `transport.py` 75). The pulse benchmark is a little faster (about 5%).

### 8.18 The main loop and its services, Pythonic (`[DECIDED]`, 2026-12-07)

The main loop and the services it runs came over from the C++ one for one:
module globals in `server.py` (`tics_passed`, `signals_received`) and one long
`_game_loop` mixing the clock, the poll, accepting, reading, commands, output,
pulses and signals; a `_beat` table of lambdas, each importing its service
through a wrapper; options as `_NOTHING, _VALUE, _ATTACHED = range(3)`; and
the services themselves still C-shaped. `point_update` was 1,453 lines under
`noqa: E501, SIM102` with 13 `fmt: skip`, `mobile_activity` was one
function of about 340 lines, `Zone.reset` was one `if` chain over the reset
letters with its state in `nonlocal`s, and the per-player tick (`base_update`,
about 370 lines) lived in `commands/other/training.py`, with `wishSYS`,
`handle_songs`, `check_auction` and `fish_update` in other command modules.
It was rewritten in stages M0–M10 **with the same output, timing, random
order and files**, and a seam between what a pass of the game does and how
time passes and sockets are polled.

Scope: `server.py`, the heartbeat, and every service it runs. `platform.py`'s
system calls, the networking (§8.17), `act()`, the boot and the commands are
as they were.

- **The loop seam** (`dbat/loop/`, §6.2a): `PulseClock` (`clock.py`) is the
  pure timing arithmetic (when the next pulse is due, how many were missed,
  the 30-second cap, time going backwards). `GameLoop` (`game_loop.py`) is
  one pass of the game: `run_commands`, `finish_sessions`, `pulses(n)`,
  `handle_signals` and `finish_pass`, counting `passes` for the deadlock
  checkpoint. The harness's `th_pulses` drives it as the server does, so the
  pass is written once. `PollDriver` (`net/poll_driver.py`) is the
  synchronous driver: sleeping with no one connected, the poll, accepting,
  reading, flushing, then `GameLoop` in the old order. Reading the transport
  is apart from taking lines (`input.receive`, `TelnetLink` since S3), so
  an asyncio reader can push input in and the session doesn't change.
  (`AsyncDriver` took its place in S1, §8.21; `PollDriver` went in S4.)
- **The heartbeat** (`loop/heartbeat.py`): `HEARTBEAT` is a `Heartbeat` of
  named `Beat(name, every, run, when)` in the old order (it is part of the
  random sequence), each `every` worked out from the configuration and each
  service imported once (lazily) at the top.
- **The server** (`net/server.py`): `GameServer` holds the signal flags, the
  `_Checkpoint` and the loop; `serve()` is `boot()`, `run()` and
  `shut_down()`. The command line is `LaunchOptions` and a table of
  `Option(takes, missing, apply)` with a `Takes` enum; `read_options` and
  `read_config_option` are public for the tests. No globals.
- **The small services** moved out of the commands into `systems/`, named for
  what they do: `shenron.py` (`wishSYS` → `shenron_tick`), `songs.py`,
  `fishing.py`, `auction.py` (the live auction and `expire_auction_lots`);
  `Crash_crashsave`/`Crash_rentsave`/`Crash_save_all` →
  `save_belongings`/`rent_out`/`save_changed_players`, `autosave` and
  `log_usage`.
- **The per-player tick** (`systems/player_tick.py`, `tick_players`): the
  effects before the daily interest, the interest when due, and the effects
  after it, each a named function.
- **`point_update`** (`systems/local_limits.py`): the regeneration gains as
  `_Regen` tables (`_KI`, `_HEALTH`, `_STAMINA`: a regeneration room's rates,
  the rates elsewhere, the position rules, the bedroom's), the flag updates
  as a sequence, and object decay as named steps over a table of decay kinds.
  `gain_exp`, `gain_condition` and `gain_level` stay its public API.
- **`mobile_activity`** (`systems/mobact.py`): `_busy()`, then twelve named
  behaviours in the old order (scavenging, wandering, answering a huge
  attack, aggression, joining the original fight, escaping an absorber,
  waking, a shop's purge, avenging, taunting, helping, stealing). They are
  straight calls, not a table: 5,850 real mobs make a call's overhead show,
  won back by putting the cheapest pure tests first. A mob's memory is
  `Character.remember_attacker`, `remembers` and `forget_attackers`.
- **Weather and time** (`systems/weather.py`, `weather_and_time`): the hour
  as named steps over a daylight table, the moon, the calendar, plants, and
  the sky's change as a rule per sky; the Eldritch Star's phases are a table,
  with `star_phase_for_day` shared with chargen. `affect_update` walks the
  affects with `zip`. The time and weather records keep their shapes.
- **Zone resets** (`systems/zone_reset.py`): `Zone.reset()` calls
  `reset_zone`, a handler per reset letter over a `_ResetRun` (`last_cmd`,
  `mob`, `tmob`, `tobj`, the load flags; `error()`, `disable()`), then the
  room steps (`events.reset`, auras, lava, floods, rebuilding).
  `zone_update` is `_age_zones` then `_reset_queued`. The reset commands and
  the zone files are unchanged.
- **Kept on purpose:** the world's loop counters (`INTERESTTIME`, `PCOUNT`,
  `zone_update_timer`, ...) keep their names, as the time file and the frozen
  C++ scenes name them.
- **The ratchet:** `tools/check-loop.py` counts `noqa`, `global`, `= range(`
  constants, snake_case classes and functions over 120 lines in the scope,
  the C-named services anywhere, and services the heartbeat finds in
  `commands/`. It went from 63 to 0.
- **Verification:** M0 measured coverage across the drivers' shard
  processes and added Python's own scenes (`py/tests/scenes/loop_more.scenes`,
  88 cases run by the techniques driver as part "loop"); 951 unreached lines
  of 2,316 became 284, each listed with its reason in `loop_unreached.md`.
  Every driver, the real data and scripts, the live server's copyover and the
  round trip stayed byte-identical through M8. The pulse benchmark is
  unchanged (it is compared with garbage collection off, since a gen-2
  collection landing in another pulse moved its worst case).
- **Quirks (M9):** 18 found and kept until the review; the user approved a
  fix for 13 (L1, L2 with L8, L4–L7, L9–L11, L13–L15, L17) and kept L3 (an
  aggressive animal never takes off after flying prey), L12 (the pressure's
  season is months 9 to 16 of 12, left for now), L16 (two rebuilding tiers
  that mend the same) and L18 (resting regrows a destroyed limb, which is
  how players get limbs back). They are under "Quirks fixed" in §10, and what
  players notice is in `CHANGELOG_GAMEPLAY.md`. The techniques, combat and bot
  references were recorded again and each of the 188 changed cases put down
  to exactly one fix, by rerunning them with each fix reverted in turn. Open:
  help ARLIANS says Arlians regenerate stamina fast, but the C++ has an
  Arlian stamina rate only in a regeneration room.
- **Size:** the loop went from 763 lines (`server.py`, `net/game_loop.py`)
  to 772 (`server.py` 350, `loop/` 294, `poll_driver.py` 128); the services
  grew as lines exempt from the line length were wrapped and tables named
  (`local_limits.py` 1,453 → 1,601, `mobact.py` 453 → 586, `weather.py`
  259 → 328, zone resets 150 + `Zone.reset` → 562 with `zone.py` 397 → 88,
  the tick 519 in `player_tick.py` with `training.py` 1,176 → 794).

### 8.19 The last of the C: a Pythonic sweep (`[DECIDED]`, 2026-12-07)

After the subsystem plans, a survey of `py/src/dbat` (the harness aside)
found what had slipped between them:

- 64 files (44,450 lines) still marked `# ruff: noqa: E501 - made from the C++
  one for one`;
- data written as code: `sense_location`'s 79 branches, `mob_talk`'s 506-line
  responder, `transformation_requirement` and the health ladders;
- 42 functions over 100 lines, and 103 `_swN` and 37 `_rollN` temporaries;
- a C emulation layer used everywhere:
  - `str_format`, a port of `std::format`: 804 direct calls, plus every
    `send(fmt, *args)`;
  - `scanf` on what players type, `until_nul`, `str_eq_nocase` and `c_atol`;
  - `cint` widths, and `opt_lt`/`opt_gt` on vnums;
  - 49 snake_case C structs and `c_enum`;
  - `act()`'s C signature, in 1,457 calls.

It was rewritten in stages X0–X9 **with the same files and the same output**.
X6 alone was allowed to change output, and it changed none that a driver
records. The quirks the sweep found were kept until a review.

- **X0, the safety net:**
  - `tools/check-pythonic.py`, a ratchet per file of everything above: 2,835
    in 220 files at the start, with `--rank` giving the order of work;
  - Python's own scenes for unreached code
    (`py/tests/scenes/sweep_more.scenes`, part "sweep" of the techniques
    driver);
  - `sweep_unreached.md`: the quirks found and the lines no scene reaches.
- **X1, tables:**
  - `sense_location` (zone → room ranges → names) and
    `transformation_requirement` (race × tier × class), both checked
    exhaustively against the old code;
  - `mob_talk` (542 → 190 lines), the health ladders, `mag_affects` and
    `spawn_mobile`;
  - every `_swN`/`_rollN` gone.
- **X2, giant functions** split into named steps in the old order. Nothing
  over 120 lines remains.
- **X3, `act()`:**
  - the new signature is `act(text, ch, obj=None, vict=None, *, to=To.ROOM,
    hide_invisible=True, even_asleep=False, sneaking=False)`;
  - `To` is an enum, replacing `act_to`/`act_target`;
  - the `$` codes are a table of small functions over a regex split, 2.3
    times faster;
  - a codemod rewrote 1,163 calls.
- **X4, the C library layer:**
  - `until_nul` is gone (only `legacy/text.py` keeps one);
  - case-insensitive comparison is by `.lower()`;
  - `c_atol` became `parse_int`/`take_int`, and `scanf` is only in `legacy/`;
  - vnum comparisons use `vnum_range.__contains__`;
  - `obj_get_vnum` became `.item_number`.
- **X5, the C structs:**
  - about 100 classes were renamed to PascalCase and moved to the modules
    that use them (`ExtraDescription`, `Affect`, `ResetCommand`, `Exit`...);
  - `c_enum` was replaced by Python enums, and `c_enum.py` deleted;
  - `consts/other/` was folded into `consts` by topic;
  - `structs.py` keeps `GameWorld`;
  - the vnum family keeps its lowercase names, because its reprs are in the
    files driver's references, and fields keep the C++'s names, for the files
    snapshots.
- **X6, Python's own formatting:**
  - about 2,400 calls became f-strings, by a codemod that asked pyright for
    each argument's type;
  - `send()`, `mud_log()` and friends take plain text, and `vnum.__format__`
    formats its number;
  - `str_format`, `FormatError` and `Formattable` were deleted;
  - `stringutils.pad_coloured` pads text that has colour codes;
  - `test_formatting.py` checks Python's `format()` against the C++ fixture
    (§0, "Formatting").
- **X7, file by file**, worst first (X7a–X7j). No file is marked one for one.
  Each file:
  - lost its marker and its long lines;
  - gained augmented assignment, helpers for repeated blocks, and
    comprehensions and `next()` for searches;
  - had hand-written scanners replaced by regexes (shop messages and keyword
    expressions, fuzzed against the old code);
  - uses `Zone.commands()` for walks to the closing "S", and
    `ctype.SPACES` with `str.strip`;
  - had its remaining race chains turned into tables (`roll_mob_stats`,
    checked for every race).

  A temporary deprecated overload of `raw_or_none` let pyright find the 53
  calls whose vnum could never be None.
- **X8, the review:** see "Quirks" below.
- **Kept on purpose:** the ratchet's `ON_PURPOSE` table lists these, each
  with its reason:
  - the character scanners: dg expressions, dispatch, messages and program;
    colour codes; the input reader; the interpreter; help's binary search;
    the command line; `args`, `search`, `aliases`, `improved_edit`,
    `script_editor` and `stringutils`;
  - the C arithmetic in `util/rng.py` (so the same seed gives the same game);
  - `util/cint.py`, and `util/cscan.py` (the legacy readers' scanf);
  - the 16-bit exit flags in `dg/effects.py`.

  `raw_or_none()` stays for the files' −1. A `@deprecated` overload in
  `vnum.py` makes pyright fail on a call whose vnum can't be None.
- **The ratchet:** `tools/check-pythonic.py` went from 2,835 to 0.
- **Verification:**
  - every stage ran the full suite: quick, slow, statedump, the real data and
    scripts, the live server and copyover, the round trip, and the pulse
    benchmark;
  - every stage ran all seven drivers (techniques 309,404 cases, commands
    121,296, combat 65,908, olc 338, files 2,524, login 260, bot 1,014), and
    they were byte-identical through X7;
  - a string check per file (`strcheck.py`) showed that each stage's string
    constants and f-string templates were unchanged, except where meant.
- **Quirks (X8):**
  - three changes the sweep made on purpose were kept: B1, case folding covers
    every letter, not only ASCII's; B2, padded columns count code points, not
    display columns; B3, an int-typed value that is a bool prints `True`
    (`g.SHENRON` is now typed `bool`);
  - seven inherited quirks were fixed (S1–S7, §10 "Quirks fixed");
  - the techniques and bot references were recorded again, and each of the 29
    changed cases was put down to exactly one fix, by rerunning it with that
    fix reverted.
- **Size:** `py/src/dbat`, without the harness, went from 115,701 lines in 433
  files to 115,023 in 422. The lines once exempt from the line length are now
  wrapped.

### 8.20 Combat lessons (`[DECIDED]`, 2026-12-13)

The first gameplay change in the port. A kill used to be the only real reward,
and it paid the same however the fight went: a foe put to sleep with
yoikominminken, tripped, or out of reach below a flier paid in full. That made
the quick kill the way to level, against Dragon Ball, where the fight matters
more than the outcome. Fights now teach as they go, and a foe that can't fight
back teaches nothing.

- **The switch:** `PlayConfig.combat_lessons` (cedit, play menu, "U"; the
  config file's `combat_lessons`). On by default. Off is byte-identical to the
  game before the change: stages C1–C4 kept every reference with it off, and
  the references were recorded again only when the default was turned on.
- **One worth:** `kill_worth(ch, foe)` in `combat/rewards.py`, what a solo kill
  paid before (the 2M cap, the weak-foe cuts, race and husk, KNOWKAIO, gear).
  Every new reward is a share of it.
- **Can the foe threaten you?** `can_threaten(foe, target)` in
  `combat/threat.py`: the same room, not a dummy, not disabled (sitting or
  lower, KNOCKED, SLEEP, PARA, or a humanoid PARALYZE or ENSNARED), and able to
  reach (the target doesn't fly, or the foe does, or it's a humanoid above
  level 10; a player always can). Built from the reasons `mob_ai` skips a
  round, without their dice; `mob_ai` itself is unchanged.
- **The ledger:** `CombatLedger` (`combat/ledger.py`) in
  `GameWorld.combat_ledgers`, keyed by mob id, one `Lesson` per player: damage
  dealt, dealt while the mob could threaten, and what was paid each way. It
  lasts until the mob is extracted, so fleeing and healing don't reset the
  caps. Players have none: PvP pays nothing during the fight, or two friends
  could farm each other.
- **During the fight:** the `lessons` step in `CHARACTER_STEPS` (before
  `sparring`, so before `wound_or_kill`). Dealing pays
  `worth × DEALING_SHARE (0.5) × damage ÷ the mob's maximum`, only while it
  could threaten, up to `0.5 × worth`. Taking pays
  `kill_worth(you, mob) × TAKING_SHARE (0.25) × damage ÷ your maximum`, up to
  `0.25 × worth`. A clone's hits pay its maker. Shown as `[+ N Exp]`; a lesson
  that can't be held (the experience cap) stays owed. The arena teaches
  nothing.
- **The victory:** `solo_gain` and the group share pay
  `worth × 0.5 × the threat ratio` for a mob (the damage dealt while it could
  threaten ÷ all the damage dealt; a group's from all its members), and the
  whole kill XP for a player if they could threaten as they fell. At 0:
  "They never stood a chance against you. There's nothing to learn from that."
  Instant kills (beheading, cut in half, liquefy, poison, ki kills) count what
  was left of the foe as the last blow. The random lethal-blow bonus pays only
  for a foe that could threaten. Zenni, loot and scripts are unchanged.
- **Totals:** an honest fight to the kill pays `worth` to `1.25 × worth`
  (before: `worth`); a sleeping, tripped or unreachable foe pays 0.
- **Automatic sparring:** `would_spar(mob, ch)` (`entities/mob_talk.py`): a
  "people" race (`Race.people`, False for Animal, Saiba, Serpent and
  Mechanical) and none of the asked spar's refusals but the power gap. A
  willing mob takes up a sparring stance with a player in one (`offer_spar` in
  `combat/fighting.py`): from `set_fighting`, from the `spar` command
  mid-fight, and from the `spar_offered` step before the first blow counts, so
  that blow already spares. Not with a mob fighting someone else. Leaving the
  stance ends it, as before. Asking a mob to spar keeps its old rules, and the
  PS-cost spar gain is unchanged.
- **Sparring partners don't run:** a sparring mob of a people race, fighting
  one who spars too, no longer flees at a tenth of its power level
  (`_spars_to_the_end` in `combat/rounds.py`); the spar ends with a knockout or
  its defeat. A beast asked to spar still runs: it doesn't understand sparring.
- **Help:** SPARRING rewritten for players, and a paragraph on fight lessons
  in EXPERIENCE (`data/text/help/help.hlp`).
- **Verification:** `py/tests/test_combat_lessons.py` (23 tests), and the
  combat reference's 65,908 fights run with the switch forced on before the
  default changed (no crash; the differences checked were lessons).
- **Follow-ups:** whether `kill_points` and `saiyan_gain` should follow the
  threat rule; a per-round summary of gains if the per-hit lines are too many.

### 8.21 The main loop on asyncio (`[DECIDED]`, 2026-12-14)

Step 2's first phase (§9.2, S1). Every later phase needs the game on an
asyncio event loop: Weft and FastAPI (S4), websockets and httpx, asyncpg. The
loop ran on a synchronous `poll()` once a pass (`net/poll_driver.py`, kept
beside this one until S4 removed it, §8.24). It now runs on asyncio, **with
the same passes in the same order**.

- **The driver:** `net/async_driver.py`'s `AsyncDriver`. A tick task waits for
  `PulseClock` (`await asyncio.sleep`), then runs one pass in the poll driver's order: accept, read, commands,
  write, `finish_sessions`, the pulses, the signals, `finish_pass`.
- **Readiness from asyncio; reading and writing in the pass.** (Until S6, §8.26:
  the game has no sockets of its own now, so nothing is watched.)
  - `loop.add_reader` watches the listener and each session's socket. Its
    callback only flags the session and pauses that reader.
  - The pass then reads, accepts and writes synchronously, exactly as the poll
    driver does, and re-arms the reader.
  - So no byte is read outside a pass, a client with unread input can't make
    the loop spin, and the sockets stay plain descriptors. A copyover's
    `exec` still hands them across with nothing left in an asyncio buffer.
- **`WatchedSocketTransport`** (`net/transport.py`) tells the loop to stop
  watching before its socket closes, so a reused descriptor number can't
  confuse the selector. The driver adopts every session still on a plain
  `SocketTransport` at the start of each pass: new clients, and the sessions a
  copyover brings back. Copyover, `connection.py` and the harness are
  unchanged.
- **Signals:** `loop.add_signal_handler` for HUP, INT, TERM, USR1 and USR2
  sets the same `SignalFlags`, and wakes a server sleeping with nobody
  connected. `install_signals` still handles CHLD, PIPE and ALRM. The deadlock
  timer (`SIGVTALRM` on process time) is unchanged.
- **One small difference:** output is flushed every pass without asking
  whether the socket is writable. A full socket takes nothing (`FULL`), and the
  rest waits, as before; only `has_prompt` isn't set after a `FULL` flush.
- **The options:** `-A` and `-P` once chose the driver. Both are still
  accepted, because a server started with one copyovers with it. `-A` does
  nothing, and `-P` only logs that it does nothing.
- **The event loop:** the standard one. uvloop showed no gain at this load
  (below). With a web port the game runs on Weft's own loop (§8.24).
  `AsyncDriver` takes a `loop_factory`. Linux is the target; on
  Windows, `add_reader` needs the selector loop.
- **Verification** (as it was at S1, with both drivers):
  - the quick and slow tiers byte-identical (no driver of the references uses
    a network driver);
  - `tests/test_async_driver.py`: the real driver on the fixture world with
    real TCP clients (login and play, a hang-up, a 40-line paste, SIGUSR1,
    sleeping alone), each run ended by a real SIGTERM;
  - the live check (`harness/live.py --driver async|poll`), now with a new
    client after the copyover and a SIGTERM with nobody connected, passing
    for both drivers, on the fixture and on a copy of the real data;
  - pacing (`harness/pacing.py`, 10 players for 30 s, idle and busy):
    every driver held 10.00 pulses a second with no pass over 150 ms; busy
    worst gaps 125–139 ms for all three; CPU within noise (0.4% idle, about
    7% busy).

### 8.22 Process settings and logging (`[DECIDED]`, 2026-12-15)

Step 2's second phase (§9.2, S2). The later phases need settings for the
process itself, apart from the game's cedit configuration, and one log that
libraries write to as well. The live game needs no new file: with nothing set,
it starts from `etc/config` as before.

**Settings** (`dbat/settings.py`, `ServerSettings`, on pydantic-settings):

| Key | Environment | What it sets | If unset |
|---|---|---|---|
| `data_dir` | `DBAT_DATA_DIR` | the data folder | `DFLT_DIR` |
| `log_file` | `DBAT_LOG_FILE` | the game log; empty is stderr | `LOGNAME` |
| `log_json` | `DBAT_LOG_JSON` | a second log in JSON | no JSON log |

S4 added the web port's keys (§8.24) and took out `driver`, which chose the
loop's driver. S6 took out `port` and `bind_ip`, the telnet port's: a file that
still has them stops the server, which says why. `etc/config`'s `DFLT_PORT` and
`DFLT_IP` are kept, for cedit and the C++ server, and do nothing here.

- **The order, strongest first:** the command line, `DBAT_*`, `dbat.toml`,
  `etc/config`, the default. `dbat.toml` is read from the folder the server
  starts in, or `DBAT_SETTINGS` names another file. Paths are relative to that
  folder. `py/dbat.toml.example` lists every key.
- **Errors:** a misspelt key in the file, a bad value, broken TOML or a missing
  `DBAT_SETTINGS` file stops the server before it boots, with a message and
  exit code 1. A misspelt `DBAT_*` variable is not noticed.
- **Never into `etc/config`:** the settings aren't copied into `config_info`,
  so a cedit save keeps `etc/config`'s own values. `-o` used to be written
  there by a cedit save; it now lasts for the run only.
- **Copyover:** the new process starts in the same folder with the same
  environment and arguments, so it reads the same settings. The address and
  port stay as they were, because the listening socket is handed across;
  changing them takes a full restart.
- **Imported lazily:** pydantic takes about 0.1 s to import, so `net/server.py`
  imports the settings with `lazy from`, and the harness's `game_index` skips
  the module. Without that, the slow tier took 42 minutes instead of 25.

**Logging** (`util/log.py`, on loguru):

- **The same lines:** `mud_log()` goes through loguru to one sink, which writes
  `Nov 27 09:43:00 :: text` byte for byte as before. The references read these
  lines. `set_logfile()` and `setup_log()` mean what they did.
- **Levels** come from the text: `SYSERR` is an error, `WARNING` a warning,
  anything else info. They don't show in the game log; the JSON log has them.
- **Libraries:** `route_standard_logging()`, called by `main()`, sends the
  standard library's `logging`, from INFO up, into the same log, with the
  logger's name in front (`asyncio: ...`) and any traceback after.
- **Cost:** about 8 µs a line, against 1.4 µs for a plain write.

**Verification:** the quick and slow tiers pass with the references unchanged;
`tests/test_log.py` and `tests/test_settings.py`; the live check, which sets
the web port through `DBAT_WEB_PORT` and checks that it is open again after the
copyover; and a server booted from a `dbat.toml`, checked for its address, port
and JSON log.

### 8.23 The message protocol (`[DECIDED]`, 2026-12-15)

Step 2's third phase (§9.2, S3): the contract between the game and every client
that isn't telnet, and the seam that lets a session speak either. A telnet
player sees what they saw before. The endpoint that serves it is S4's (§8.24).

**No raw ANSI.** Escapes are made in one place, `net/colour.py`. Everywhere
else the game's text has colour codes (`@R`), and the screen is cleared with
`clear_screen()`. `tests/test_no_ansi.py` fails if an escape appears elsewhere.
Two things changed for telnet: the few cyan texts that used `ESC[36m` now use
`ESC[0;36m` like the rest, and a snooper sees the victim's text once, in their
own colour setting.

**The messages, `dbat.v1`** (`net/protocol.py`), in the envelope of §6.3:

| From | `t` | Carries | When |
|---|---|---|---|
| Server | `welcome` | `protocol`, `session`, `resume` (none until S6) | the answer to `hello` |
| Server | `text` | `text` | what the game says; everything since the last flush is one message |
| Server | `prompt` | `text` | when the prompt changes; it replaces the last one, and empty means none |
| Server | `input` | `mode` (`command`, `menu`, `editor`), `secret` | when what the next line is for changes; `secret` at a password |
| Server | `clear` | | the screen is to be cleared |
| Server | `display` | `colour` | at the start, and when the player changes it |
| Server | `error` | `code`, `text` | a message couldn't be used; `re` names it, and the session carries on |
| Server | `bye` | `reason`, sometimes `text` | the last message |
| Client | `hello` | `client`, `version`, `width`, `height`, `ticket`, `resume` (all optional) | first, and only first |
| Client | `cmd` | `line` | a line typed |
| Client | `client.info` | `width`, `height` | when they change |

- **Error codes:** `bad_json`, `unknown_type`, `invalid`, `too_long`,
  `unsupported`. **Reasons for `bye`:** `quit`, `refused`, `flood`, `slow`,
  `shutdown`, `restart`.
- **Text** has `\n` line ends, and no control characters but `\n`, `\t` and
  `\a`. Its colour codes are those listed at the top of `net/colour.py`, less
  `@[num]`, which is sent as the plain codes it stands for. Colour carries on
  from one `text` to the next. The client picks `@x`'s random colour, shows
  `@@` as `@`, and drops a code it doesn't know.
- **A line** is at most 16,382 characters, with no line break in it.
- **Order:** nothing is sent before `hello`, so `welcome` comes first, except
  an `error` about what came instead of it, or a `bye`. `display` and `clear`
  keep their place among the text.
- **In by a token:** a `hello` with a `ticket` (S5, §8.25) or `resume` (S6,
  §8.26) is let in without the menus, or refused with a `bye`.
- **The JSON Schema** for client authors is `py/protocol/dbat.v1.schema.json`,
  generated by `python -m dbat.net.protocol`. A test fails if it is out of date.

**The seam** (`net/link.py`): a `GameSession` keeps its state, menus, command
queue, history and character, and speaks through `d.link`. Game code still
calls `send()`.

- **`TelnetLink`** (`harness/telnet_link.py` since S6, §8.26) has what was the session's: colour
  made ANSI as text is queued, the prompt added at the flush, partial sends,
  and bytes cut into lines, over the `Transport` of §8.17. Colour is worked out
  as text is queued because `@x` draws from the game's random numbers and the
  buffer limit counts the coloured text.
- **`MessageLink`** (`net/message_link.py`) queues text with its codes and puts
  messages in an outbox at the flush. An endpoint calls `receive()`,
  `hang_up()` and `drain()`; the game reads and flushes in its pass, as for
  telnet.
- **Limits:** the same output limit and overflow notice as telnet, and the same
  100 queued commands. Over 200 messages between two passes is a `flood`, and
  with 1,024 waiting to be sent at a flush the client is `slow`; both close the
  session.
- **`d.close(reason)`** takes the reason a message client is told. Telnet
  ignores it.
- **pydantic stays out of the telnet path:** only `message_link.py` imports
  `protocol.py`, and the harness's `game_index` skips both.

**A typed `@`, fixed after S3** (2026-12-15). While a player was playing, telnet
worked the colour codes out a second time as it sent, so an `@` shown to them
could be read as a code; each piece of text is now worked out once. And a
command that ends partway through a code (`say one@`, `say one@[3`) has that
`@` doubled before it runs (`finish_codes()` in `net/colour.py`), so it can't
join the code the game puts after it.

**Verification:** the references are byte-identical but for P1's cyan and
snooping, whose every changed byte was accounted for; the live check with both
drivers; the pacing check, unchanged from S1. `tests/test_message_link.py` plays
character creation and 18 commands over both links at once, and compares what a
terminal would show from the messages with telnet's output at every flush.

### 8.24 The web port (`[DECIDED]`, 2026-12-15)

Step 2's fourth phase (§9.2, S4): a client that isn't telnet can log in and
play on the real server, over a WebSocket speaking `dbat.v1` (§8.23). It runs
inside the game process, at first beside the built-in telnet. Login is still
today's text menus, carried in messages.

**Since S6's last stage (§8.26) it is the only way in,** so it is always on.
Until then it was off unless `web_port` was set.

**Settings** (`dbat.toml` or `DBAT_*`, §8.22):

| Key | What it sets | If unset |
|---|---|---|
| `web_port` | the web port, 1–65535 | `4080` |
| `web_ip` | the address it listens on; empty is every IPv4 address | `127.0.0.1` |
| `tls_cert`, `tls_key` | PEM files, which make it `wss://`; both or neither | plain `ws://` |
| `trusted_proxies` | addresses or networks, with commas between, whose `X-Forwarded-For` is believed; empty is none | `127.0.0.1`, for a Portal on the same machine |

- `web_ip` defaults to this machine only, because passwords travel in the
  messages. Use TLS, or a proxy that has it, before opening it wider.
- `trusted_proxies` is the authorized list of §6.2, and refuses `*`: anyone
  could then claim any address, and no ban would hold.
- A bad setting stops the server before it boots. **So does a web
  port that can't be opened,** and `autorun.sh` stops with it. The port is taken
  before the world is loaded, so that this is found out at once, and refuses
  clients until the game is ready.

**The endpoint** (`net/web.py`, a FastAPI application served by Weft):

- **`/play`** is the WebSocket. A client that doesn't offer the subprotocol
  `dbat.v1` gets a 403. Messages over 128 KB close it with code 1009.
- **`GET /health`** answers 200, for a supervisor or a proxy. The REST
  API came with S5 (§8.25).
- **Two tasks a client.** One hands each message to `link.receive()`. The
  other sends what the link's outbox has, woken by `on_outbox`. Neither touches
  the world.
- **A client that stops reading** is cut off when one message has waited 5
  seconds. An address like `::ffff:1.2.3.4` is turned back to IPv4, so a ban
  matches however the client came.
- **Weft is young** (0.2.0). The application is plain ASGI, and only
  `WebServer`'s `loop_factory()`, `open()` and `close()` know Weft.

**The driver** (`net/async_driver.py`):

- **One event loop.** The game runs on `WeftEventLoop`.
- **`arrive(link, host)`** takes a client from the endpoint. The next pass
  calls `admit()`, so bans, the player limit and the limit on one address are
  telnet's. It also wakes a server asleep with nobody connected.
- **In the pass,** every link is read, and any with something waiting is flushed.
- **`net/web_port.py`** has what the server and driver know of the web port
  (`WebOptions`, and the `WebPort` protocol), so that they don't import
  `net/web.py`. Python 3.15's dataclasses look up their fields' types, which
  would import even a `lazy from` name.

**Going away:**

- **Shutdown or reboot:** while the event loop still runs, changed players are
  saved, and each message client is closed with `bye` (`shutdown`, or `restart`
  for a reboot). Up to 2 seconds are allowed for the messages to go out.
- **Copyover:** it waits for the end of the pass. Each client gets what was
  queued and a `bye` with `restart`, and its character goes link-dead and is
  saved. Then the copyover runs. Players come back with their resume tokens
  (S6, §8.26), or log in again. (Telnet players were carried across until S6's
  last stage.)
- **A copyover that can't run** is found out before anyone is sent away. If it
  fails after that, the game and the web port stay up.

**The poll driver is gone,** with `net/poll_driver.py` and the `driver`
setting (a `dbat.toml` that still has it is refused). `-A` and `-P`: §8.21.

**To try it:** start the server, and from `py/` run
`.venv/bin/python -m dbat.harness.play ws://127.0.0.1:4080/play`, a small
terminal client.

**For client authors using Python:** the threaded client of the `websockets`
library (17.4, on Python 3.15) sometimes hangs while connecting over TLS 1.3,
with any server (31 times in 600 against a plain Python one). Its asyncio
client had no failures in 1,500.

**Verification:**

- **References:** the quick and slow tiers byte-identical throughout.
- **`tests/test_web.py`,** over real sockets: playing beside a telnet player,
  who is turned away and why, hang-ups, a client that stops reading,
  forwarded addresses, TLS, shutdown, reboot and copyover.
- **Parity** (`harness/both.py`): 241 of the 260 login journeys play over
  telnet and `dbat.v1` at once. At each flush both clients must have been shown
  the same, and the journey must match the login reference. The other 19 are
  about telnet's bytes. This took the place of the planned bot driver over
  WebSocket: a bot's record is a hash of telnet's bytes, so it couldn't show
  what differed.
- **Live** (`harness/live.py`): telnet and web clients together through a
  copyover and a shutdown, on the fixture and on a copy of the real data.
- **Pacing** (`harness/pacing.py`, 10 players for 20 s, idle and busy): 10.00
  pulses a second and no late pass, with telnet on the standard loop, on
  uvloop and on Weft's, and with all 10 over WebSockets. The worst gap was
  140 ms, as before.

**Left for later:** a client closed for idling at the login is told `quit`;
an `idle` reason could be added to `dbat.v1` without breaking clients. HTTP/3
and WebTransport, which Weft has, are off.

### 8.25 Accounts in SQL (`[DECIDED]`, 2026-12-16)

Step 2's fifth phase (§9.2, S5): accounts moved from text files, with their
passwords in plain text, to an SQLite database, with the passwords hashed. A
REST API on the web port registers, logs in, lists an account's characters and
gives play tickets. The menus look and work as before.

**One store, two kinds.** `g.accounts` is an `AccountStore`
(`net/accounts.py`):

- **`SqlAccounts`** (`database/accounts.py`) is the server's.
- **`FileAccounts`** (`harness/file_accounts.py`) is the harness's: the old
  `.usr` and `.cus` files, so the references stay comparable byte for byte. The
  harness never imports SQLAlchemy or Alembic (a test checks).
- **`save()` writes only what the game changes:** the slots, how many there
  are, RPP, the level and the RP bank. The email and the password have calls
  of their own, so a session's old copy can't undo them.

**The database** (`database/`):

- **`dbat.sqlite3` in the data folder,** or where the `database` setting says
  (§8.22); readable by its owner only. WAL mode.
- **Tables:** `accounts`, `account_slots`, `account_customs` (once the `.cus`
  files) and `refresh_tokens`. Deleting an account deletes its rows in all of
  them.
- **Migrations** are Alembic's, in `database/migrations/versions`. The server
  brings the database up to date as it boots, since nobody is there to run a
  command at a copyover. A new migration also changes `HEAD` in `tables.py`.
- **Reads and writes are synchronous, in the tick:** an exception to §9.2's
  rule. They are tiny (about 0.2 ms to find an account, 0.3 ms to save one; 3 ms
  the worst of 36,000), and nothing can be lost or reordered at a copyover.
  SQLite's checkpoints, which wait for the disk, run on a thread of their own.
  PostgreSQL would need the writes moved off the tick too.

**Passwords** (`net/passwords.py`, `loop/jobs.py`):

- Argon2id. A hash or a check takes about 43 ms, so it runs on a thread.
  `GameSession.wait_for(work, done)` holds the session's lines until `done`
  runs, in a later pass.
- **Imported passwords are right in any case,** as they always were. One set
  from now on is case-sensitive.
- `finger` no longer shows a password. One that is typed stays out of the `!`
  history, and a snooper sees only that one was typed.

**The import:** `python -m dbat.import_accounts DATA_DIR` (the steps are in the
README).

- All the accounts go in, or none, and each is read back and compared with its
  file. The files aren't changed, so it can be repeated: delete the database
  and run it again. It refuses a database that already has accounts.
- **The server won't start** on a data folder with `.usr` files and no accounts
  in the database.
- **There's no way back.** A hash can't be turned into a password, so the C++
  server sees no account made or changed since the import.
- The old `.usr` files still hold the plain passwords, until someone archives
  or deletes them.

**The REST API** (`net/rest.py`), under `/api/v1`, described at
`/api/v1/openapi.json`:

| Endpoint | Does |
|---|---|
| `POST /accounts` | registers |
| `POST /auth/login` | gives an access token and a refresh token |
| `POST /auth/refresh` | exchanges a refresh token for a new pair; the old one ends |
| `POST /auth/logout` | ends a refresh token |
| `GET /accounts/me` | name, email, how many slots, RPP |
| `GET /accounts/me/characters` | each slot: name, id, level, whether missing, locked out or in the game |
| `POST /sessions` | a play ticket, for a character's id, or `null` for the account menu |

- **Handlers never touch the game.** They `ask()` the driver a question, which
  a later pass answers (10 ms of a pass at most), or at once while the server
  sleeps with nobody connected. `net/account_service.py` has the rules, which
  the menus share.
- **An error** is `{"error": code, "message": text}`, and never repeats what
  was sent.
- **Access tokens** are JWTs, good for 15 minutes, signed with a key made at
  each start and kept nowhere. After a restart a client uses its refresh token.
- **Refresh tokens** last 30 days, and are in the database by their SHA-256. An
  account has its newest 20. A new password ends every token of both kinds.
- **Limits:** 10 wrong passwords in 15 minutes for an address, and 100 for an
  account (10 until S6: so few let anyone lock a player out), then 429; and 10
  new accounts in 15 minutes for an address. An IPv6
  address counts as its /64. The counts are in memory, so a restart clears
  them, and telnet's own limits are apart from them.
- An unknown name gets a wrong password's answer, after the same work. Full
  site bans and the wizlock apply.

**Play tickets** (`net/tickets.py`): `hello` with a `ticket` (§6.3).

- Good once, for 30 seconds, and in memory only.
- **For a character:** straight into the game, with no greeting, message of the
  day or menus. A body already in the game is taken over, as from the menus.
- **For `null`:** the account menu, where a web client can still make a
  character.
- **Refused** (a `bye` with `refused`, and why): used, late or unknown; the
  password changed since; a ban, a lockout or the wizlock.
- The account's other sessions close, as at any login.

**To try it:** with the server running, from `py/`,
`.venv/bin/python -m dbat.harness.play --user NAME`.

**Verification:**

- **References:** byte-identical, but for what was meant to change. `finger`
  lost its password line. Five bot runs changed: four where an old copy of an
  account had overwritten a new password, and one where two clients were
  registering the same name, which let the second in to the first's account.
- **The same tests on both stores** (`tests/test_accounts.py`).
- **The import, on a copy of the real data:** 583 accounts and 33 customs,
  every field compared, and each password checked as typed and in capitals.
- **REST and tickets** over real sockets (`tests/test_rest.py`,
  `tests/test_tickets.py`).
- **Live** (`harness/live.py`): an account made over REST, its password changed
  over telnet, a copyover, then its refresh token and new password used, and a
  web client coming back with a ticket.
- **Pacing** (`harness/pacing.py`): 10.00 pulses a second and no late pass,
  with 10 players on and about 17 REST logins a second.

**Left for later:** making a character over REST, which comes with the
character creation redesign (§5.2); bans in the database; the cap on active
characters (§5.2).

### 8.26 The Portal (`[DECIDED]`, 2026-12-16)

Step 2's sixth phase (§9.2, S6): a second process, `python -m dbat.portal`,
holds the telnet players' connections, logs them in over REST and plays over
the WebSocket. Its players stay connected while the Server restarts or after
it crashes. How to run it is in the README.

**Decided for it** (2026-12-16):

- **After the password, the Server's own account menu.** The Portal's own menus
  for characters wait for character creation over REST (§5.4).
- **The built-in telnet and copyover stay** until the Portal has run live. It
  has, so they went in the last stage (below).
- **Players come back after a crash too,** from each character's last save.
- **No GMCP yet.** It comes with the Server's data packages (§6.5).
- **No service token.** A forwarded address is believed only from
  `trusted_proxies`, as for any proxy. The Portal checks at its start that the
  Server believes it, and its log says what to change if not.

**Resuming** (`net/resume.py`): for any `dbat.v1` client, not only the Portal.

- **Who gets a token:** a session that came in by a play ticket, or by
  resuming, in `welcome.resume`. It is good once.
- **Where it's kept:** the table `resume_tokens` (migration 0002), by its
  SHA-256, with the account, the character and its room. The row is written when
  a session enters or leaves the game, and the room also at each autosave and
  before a planned restart.
- **How long:** 5 minutes from a lost connection, or from when the Server is
  back.
- **What ends it:** quitting, idling out, being disconnected by staff, a new
  password, or another login to the account.
- **What comes back:** a player to their character and room, with its body if
  that is still in the game; someone in a menu, or making a character, to the
  account menu. One who was editing is told that the edit is lost.
- **Bans, lockouts and the wizlock still apply.** Text sent while the client was
  away isn't sent again.
- **`bye.resume`** says whether to wait: true for a copyover, a reboot, a plain
  `shutdown` or a signal; false for `shutdown die` and `shutdown pause`.

**Other additions to the Server:** `GET /api/v1/greeting` (the welcome screen,
and the address the Server takes the caller to have) and `GET
/api/v1/accounts/available?name=`; in `dbat.v1`, `display.compact`,
`hello.every_prompt` (the prompt after every burst, to mark its end), and
`ttype` and `mtts`.

**The Portal's parts** (`portal/`):

| Module | Does |
|---|---|
| `settings.py` | `portal.toml` or `DBAT_PORTAL_*` |
| `telnet.py` | the listener and each client's `Terminal`, on telnetlib3's server protocol |
| `screen.py` | messages to what a terminal shows, through `net/colour.py`. The harness's `play.py` and `both.py` use it too |
| `login.py` | the greeting, username, password and registration |
| `game.py` | the Server's REST API and WebSocket |
| `session.py` | one player's stay: login, play, and waiting for the Server |

- **Telnet:** always line mode. It takes NAWS, TTYPE/MTTS, ECHO (only to hide a
  password), EOR, BINARY, and MCCP2 and MCCP3 (compression each way, though not
  over TLS). It refuses the rest, with SGA (which with ECHO would have each key
  sent as it's typed). A prompt ends with EOR, or GA for a client that
  negotiates but hasn't EOR. The greeting waits for no answer.
- **Compression is telnetlib3's own.** It replaces the transport's `write`,
  which uvloop's transports don't allow, so `_Transport` stands in front of
  them. A client whose input unpacks to more than 4 MB waiting to be read is
  let go.
- **While the Server is away:** a try every 1 to 2 seconds, at random so that
  not everyone comes at once, for up to `hold_time` (10 minutes). Up to 20
  lines wait, only from players in the game: at a menu or in an editor they
  could mean something else afterwards. A line already sent isn't sent again.
- **Limits:** 300 clients (a setting), 10 from one address, a line of 16 KB, and
  1 MB that a client may leave unread. Three wrong passwords, or two minutes
  at a question, and the client is let go.
- **It imports nothing of the world,** SQLAlchemy or FastAPI (a test checks).
- **Restarting the Portal drops its players.** Their characters stay in the
  game a while.

**Differences from the built-in telnet:** blank lines that come with other text
are kept; a few refusals of a name are worded a little differently; and a new
email is shown as typed, not with `<AT>`.

**Verification:**

- **References:** byte-identical throughout.
- **The same screen:** `harness/both.py`'s 241 journeys, with the Portal's
  `screen.py`, show what telnet was sent. The same 21 answers typed at the
  built-in telnet and at the Portal are answered line for line alike.
- **Tests:** `test_resume.py`, `test_portal.py` (telnet, over real sockets, on
  asyncio and uvloop), `test_portal_screen.py`, `test_portal_play.py`.
- **Live** (`harness/live.py`): one telnet connection through a copyover, a
  reboot and a kill, with the same room and belongings after each, and what was
  typed meanwhile done once; on the fixture and on a copy of the real data.
- **Pacing** (`harness/pacing.py`): 10.00 pulses a second with 10 players
  through the Portal, whose answers take as long as plain telnet's (98 ms and
  92). With 99 players cut off at once, all were back in 2 seconds, and the
  longest gap between passes was 162 ms.

**The last stage (P7): the Server has no telnet of its own.** The user ran the
Portal on the real game first.

- **Gone from the Server:** the telnet listener, `accept_waiting()`, the
  sockets' system calls in `platform.py`, the driver's watching of descriptors,
  `Link.handle`, `copyover.dat` and its recovery.
- **`copyover` restarts the Server in place,** by `exec`. It sends everyone
  away with a `bye` that says they may come back, saves everything, and starts
  the new process with the same options and `-R`, which carries the wizlock
  over. It needs nothing to start the Server again, where `shutdown reboot`
  needs `autorun.sh`. The timed one and its warnings are as they were.
- **A telnet port on the command line** is passed over, and the log says so:
  `autorun.sh` gives one, for the C++ server.
- **`-C`,** which an older server's copyover gives, closes the sockets that came
  with it: nobody can take them over now, and their players would wait for
  ever.
- **`TelnetLink` and its `Transport` are in the harness,** unchanged, because the
  references are what they send. `harness/telnet_port.py` gives a driver in the
  same process a telnet port, for the tests and the pacing check.

## 9. Phases


### 8.4 Plain Python numbers (`[DECIDED]`, 2026-11-29)

Step 1 copied the C++'s arithmetic so every case matched byte for byte: C
division (`cdiv`, `cmod`), wrapping to fixed-width types (`int8` to `uint64`,
and the structs' `_narrow` tables), the 80-bit `long double` (emulated with
`Fraction`s) and C's 32-bit `float`. About 950 call sites. With Python as the
reference, the game now uses plain Python numbers, in stages, each one's
changes reviewed.

- **Decided:** division is `//` and `%`; DG Scripts get plain Python numbers
  too (no 64-bit wrap, floor division, 0 for a divisor of 0 as before); values
  may grow past the C++'s types (the file formats stay, but the C++ fallback
  could misread a value past its range).
- **Kept,** as they aren't the game's numbers: the RNG's own 32-bit arithmetic
  (the algorithm), flag words and the files' bit layouts, the harness's
  hashes, and how typed numbers are parsed (`atoi()`'s rules), but not their
  clamping.
- **What actually changes** (a probe in every helper, every driver run once,
  2026-11-29): of the ~950 sites, 30 gave a different result anywhere in the
  ~430,000 cases. The damage in `hurt()` (the `long double`, off by one, in
  14,246 cases), skills set past 127 (wrapped, 1,814), huge typed numbers
  (wrapped or clamped, ~340), negative divisions in a few attacks, the carry
  weight and the group display (2 to 18 each), the wizard `set` command's room
  and idnum and the height and weight (wrapped, 8 each), and `mud_time_passed`,
  the boards, a shop loader and DG's `+` and `*` (1 or 2 each).
- **Stage 1, division** (`tools/cdiv_to_floordiv.py`: 652 calls, each file
  checked to parse to the same expressions with the operator in place of the
  call): every committed reference is unchanged. The negative divisions in
  the commands and techniques never reach the output. Only the real data's
  triggers change (145 of 1,831): the driver's clock is earlier than that
  world's saved start, so the time passed is negative, and floor division
  gives the year -15 with the month, day and hour in range where C gave -14
  with negative remainders, which changes the light and so what the scripts
  see. One golden fixture changes by hand: `roll_aff_duration(-25, 0)` is now
  -2 (the golden fixtures are no longer the C++'s where a change is meant).
- **Stage 2, wrapping** (`tools/unwrap_calls.py`: 258 calls unwrapped, each
  file checked as in Stage 1; the structs' 17 integer `_narrow` tables and
  their `__setattr__` go, as does the accessors' narrowing; `structs.py` and
  `entities/accessors.py` are maintained by hand from now on). Kept: the RNG's
  algorithm, and every flag word and bit layout (`ascii_flags`, the wear,
  shop, guild, trigger, exit and container flags, the shop keeper's packed
  field). The parsers no longer clamp, so a value saved past the C++'s range
  loads back whole. What changed, each traced to its cause:
  - **Skills past 127** no longer wrap. The test players have a skill of 161
    (stored as -95 before), so every case's saved-player hash changes
    (121,147 commands, 308,808 techniques), `skillset` shows `161 (Grand
    Master)`, a majin's `ingest` learns differently (134 techniques), and 50
    bot journals' output changes (restoring just the skill wrap brings all 50
    back, the check that proved it).
  - **Huge typed numbers** stay huge (109 commands): `charge
    99999999999999999999` is now "too high", not "too low", `news` says the
    entry doesn't exist, and so on.
  - **Attributes:** DG's `%self.cha(1000)%` clamps to 100 (it wrapped to 3).
    A mob a builder gave 200 in an attribute keeps it (capped at 100), where
    the wrap to -56 had it re-rolled to a small number. That changes the real
    world's statedump and the damage in 17 of its triggers.
  - **DG arithmetic** past 2^63 no longer wraps (synthetic trigger 407).
  - **A trigger's attach type** typed as -3 in trigedit saves as -3 (it
    wrapped to 253).
  - The golden parsing fixtures for numbers past 32 bits (24 lines) now expect
    the number itself.
- **Stage 3, floating point** (the Stage 1 tool with `--ops`: 50
  `long_double_times`/`long_double_div`/`_f32_times` calls become `*` and
  `/`; 24 `float32()` calls unwrapped; the structs' 4 float tables go; the
  reader parses floats with `float()` and `float.fromhex()` rather than
  `Fraction`s; `util/cfloat.py` is deleted). **No reference changes at all**:
  the `hurt()` heal amount the probe found off by one in 14,246 cases never
  reaches the output, and no shop price moved. Also gone: the conversions to a
  double before comparing with an int64 (Python compares an int and a float
  exactly). One meant change no case reaches: against a victim with no speed
  at all, the attacker now counts as infinitely faster (the C++ turned the
  infinite quotient into `INT64_MIN`, as if infinitely slower). The golden `scan_float`
  fixtures (10 lines) now expect the double, not C's float.
- **Stage 4, tidying:** `nn()` moves to `util/asserts.py`; `util/cint.py`
  keeps only what the RNG, the bit layouts and the harness's scene setups use;
  `tests/test_no_c_math.py` fails if a game module imports C division or a
  fixed-width helper outside the bit-layout files (tried with a planted
  import).
- **Speed** on the real world (10 players, 3,000 pulses), before and after:
  the point update every 100 seconds 598 ms to 339 ms, the worst pulse 762 ms
  to 476 ms, pulses over 100 ms 31 to 23, the mean 3.7 ms to 3.1 ms; the boot
  17.8 s to 15.5 s.

### 9.1 Step 1 milestones (`[PROPOSED]`, draft)

Each milestone ends with its checks passing (§8.1). The order goes from the
bottom of the stack up, so every layer is proven before anything depends on it.

| # | Milestone | Done when |
|---|---|---|
| P0 (done) | Setup: the `py/` project and tooling (§4.0). C++ side, in this order (decided): the golden-fixture printer as a warm-up, then the scene cases as data (§8.1a) | C++ transcripts unchanged after the conversion. The Python harness reads the scene files and runs an empty case list |
| P1 (done) | Foundations: RNG, C integer helpers, formatting, colour codes, string utilities, the flag, enum and vnum types, generated constant tables | Golden fixtures match |
| P2 | File I/O: every loader and saver (world, players, accounts, etc files, boards, houses) | `verify.sh`-equivalent: same `statedump.txt`, byte-identical saves |
| P3 | World: the boot sequence, zone resets, the entity lifecycle (create, move, extract), the game world | The boot `statedump.txt` matches after N zone resets |
| P4 | DgScripts engine | `test_scripts` transcripts match (fixture, synthetic, real world) |
| P5 | Commands and systems, a directory at a time: informative, movement, items, comm, social, offense, fight and techniques, other, wizard | Each directory's command and technique transcripts match |
| P6 | Network, nanny, chargen, accounts, main loop, pulses | Login journeys match. Bot journals replay with the same fingerprints |
| P7 | OLC and copyover (§0.2) | `test_olc` transcripts match |
| P8 | Cut-over: Python becomes the live server. The C++ is frozen as the reference | A trial run on a copy of the real data, then the switch |

**Progress.** *2026-11-27:* the golden-fixture printer is done.
`libs/dbat/tests/golden.cpp` (`dbat_golden`) writes 6,051 cases to
`py/tests/golden/`: rng 123, cint 449, strings 877, args 124, format 3,958,
colour 520. `tools/golden.sh` regenerates them, and `--check` confirms
they're current. The output is identical in the debug and ASan/UBSan builds.
The `py/` project is set up (uv, ruff, pyright strict, pytest), with a
fixture loader (`py/tests/golden.py`) and checks that the files are well
formed. *Later on 2026-11-27:* all 6,175 `test_techniques` scenes are data, read by
both C++ and Python, and the full transcript is byte-identical (§8.1).
*Then:* the command, technique, login and OLC grids are data too, each
transcript byte-identical. **P0's C++ side is done.** The Python side reads
every scene and grid file. Running cases waits for the ported game (P1 on).
*Then (P1):* the foundations are ported and match the fixtures: 5,952
cases pass, and the 21 byte-counting ones are marked (§0, "Bytes or
characters?").
- `dbat.util.cint`: `cdiv`, `cmod`, `int8`, `int32`, `uint32`, `int64`,
  `uint64`.
- `dbat.util.ctype`: C-locale character classes.
- `dbat.util.rng`: the Park-Miller generator, with the seed folding copied.
- `dbat.util.stringutils` and `dbat.util.args`: the take functions return
  `(word, rest)`.
- `dbat.util.formatting`: `str_format`, a `std::format` port with
  grapheme-cluster widths, plus the `printf_*` helpers and `Char`.
- `dbat.io.reader`: `c_atol`.
- `dbat.net.colour`: `colourize`.
- `dbat.screen`.

The printer had recorded the seed from *before* each RNG call, because C++
doesn't fix the order a call's arguments are worked out in. That's fixed
and the fixtures regenerated (only `rng.jsonl` changed).
*Then:* the types and tables.
- `dbat.flag_set`: `flag_set`, `flag_family` and the name functions.
- `dbat.vnum`: one class per family. They never compare equal across
  families, and `str_format` prints them as numbers.
- `dbat.name_table`: reads past the end give `"\n"`, and `type_name`.
- `dbat.c_enum`.
- `dbat.consts`, generated (§0, "Constant tables").

A new fixture area, `flags.jsonl` (1,655 cases), runs every flag family's
names, lookups and word patterns, and the name-table reads past the end.
All of it matches: 7,610 pass, plus the 21 known byte-counting differences.
**P1 is done.** Next: P2, file I/O.

**P2 plan** (`[DECIDED]`, 2026-11-27). The reference is
`tools/py_ref.sh DATA OUT`. It boots the frozen C++ under gdb on a copy of
DATA, with the RNG seed pinned to 12345 as `verify.sh` pins it, and stops at
the first `reset_zone`. At that point everything has been loaded and nothing
has been reset, since resets are P3. It writes `statedump.txt`
(`tools/statedump.cpp`) and saves every file back (`tools/roundtrip.cpp`,
with the clock pinned).

Python boots `OUT/orig` the same way, and must produce the same
`statedump.txt` and the same saved tree, compared file by file. On the real
data that's 107 players, 584 accounts, 222 zones and 541,781 lines of
state. The fixture world (`libs/dbat/tests/fixtures/world`) is the quick
tier. Mob stats are rolled from the RNG as they load, so the Python must
make every RNG call the C++ boot makes before them, in the same order. The
steps mirror the C++ file I/O rewrite (F1–F9):

| Step | What | Done when |
|---|---|---|
| P2a | The reference (`py_ref.sh`) and the `io` layer: `reader`, `writer`, `paths`, `load_error` and the file encoding | `io.jsonl` fixtures match |
| P2b | The entity structs (`room_data`, `obj_data`, `char_data`, `zone_data` and the rest) generated from the headers, as the constants were, plus a `GameWorld` with the fields loading fills in | Every field is present, with its C++ default |
| P2c | Zones, triggers and the index boot | Their saved files and statedump sections match |
| P2d | Rooms, with the load rules (`load_rules.cpp`) | The same |
| P2e | Mobs and objects: the RNG order before them, and the espec table | The same |
| P2f | Shops and guilds | The same |
| P2g | Help, socials, text pages, levels, config, time, auction, toplist, bans, disabled, assemblies, context help | The same |
| P2h | Players: the pfile tag table, the player index, aliases, script variables, accounts and customs | The players' and accounts' files match |
| P2i | Rent, houses, mail and boards | Every saved file and the whole `statedump.txt` match |

`statedump.cpp` is ported a section at a time alongside, as the check.

Translation conventions this brings in (`[DECIDED]`):
- **Files are decoded with `surrogateescape`** (`dbat.io.files`). Valid
  UTF-8 becomes characters, and any other byte survives a load and save
  unchanged. Text from players is still decoded with `errors="ignore"`
  (P6), so the game never makes new junk, and the six junk files in §0 load
  and save exactly as the C++ does. No data cleaning is needed for Step 1.
- **`std::expected<T, load_error>` becomes "return T or raise
  `load_error`."**
- **An output argument becomes a return value, given the old value to
  return when nothing is read:** `bot = f.number(bot)`, as
  `io::fields::number(int &)` leaves the variable alone on failure.
- **A C++ `float` is rounded with `float32()`** (`dbat.util.cfloat`)
  wherever one is stored. Reading one from text rounds once, from the exact
  decimal, as `strtof()` does (`float32_of`).

**Progress.** *2026-11-27:* P2a is done.
- `tools/py_ref.sh` works on both the fixture world and the real data.
- `dbat.io` holds `files`, `load_error`, `reader` (`fields`, `text_reader`,
  `line_cursor`, `scan_*`, `ascii_flags`, `read_index`), `writer` and
  `paths`. `dbat.util` gains `log` and `cfloat`.
- A new fixture area, `io.jsonl` (517 cases), runs the reader's rules over
  number, float and flag texts and sample files, and covers index files and
  player paths. All 517 match.
- `gen_py_consts.py` now takes `#define`d string literals too (the path
  constants and ANSI pieces), so the hand-written `dbat.screen` is gone.

*Then:* P2b is done.
- `tools/gen_py_structs.py` writes `py/src/dbat/structs.py`: 78 dataclasses
  with 936 fields, one for each plain-data struct at global scope in the
  headers. That includes `GameWorld`, `char_data`, `obj_data`,
  `room_data`, `zone_data`, and the aliases of `basic_index`
  (`obj_index_data`, `mob_index_data`, `trig_index_data`).
- libclang reads the fields and their types (the `clang` dev dependency,
  on the system's libclang 21). A generated C++ dumper
  (`libs/dbat/tests/py_structs_dump.cpp`, target `dbat_py_structs`)
  default-constructs each struct and prints every field, so the compiler
  supplies the defaults, nested structs' included.
- Mutable defaults are factories, and repeated elements are separate
  objects; a test checks that nothing is shared.
- 8 fields are opaque (`object | None`): sockets and the DG engine's
  internals, which arrive with P4 and P6.
- Fields and enum members named like Python keywords, or Enum's own
  `name` and `value`, get a `_` (`account.pass_`).
- Classes with private state (`id_list`, `name_table`, `bag_rows`,
  `act_target`, `olc_session`) are left to hand ports. `dbat.registry`
  already has `vnum_table` (vnum order, a snapshot when a loop starts),
  `id_table` and `id_list` (newest first).
- `dbat.entities.game_world.game_world_create()` is ported.

All in one module rather than one per header, since the structs point at
each other. Next: P2c, zones, triggers and the index boot.

*Then:* P2c is done. **On the real data, the zones' and triggers'
statedump sections match the C++'s (13,111 and 1,831 lines), and all 185
saved `.trg` files and the trigger index are byte-identical.** The fixture
world matches too.
- `dbat.db.world.boot`: `boot_index`, `read_records` and the record count.
- `dbat.db.world.zones`: `read_zone_file`. Saving zones waits for P2e,
  since the saved comments name mobs, objects and rooms.
- `dbat.db.world.triggers`: `read_trigger_file` and `save_triggers`.
- `dbat.db.db.boot_world`, as far as it's ported, with the remaining steps
  listed in their places.
- Pieces of `olc/genolc`, `olc/genzon`, `dg/dg_scripts` and
  `entities/zone_utils`.
- **The DG compiler's front end comes forward from P4**, because loading a
  trigger compiles it: `dbat.dg.expr` (templates and expressions) and
  `dbat.dg.program` (the lexer and the strict parser). A new fixture area,
  `dg.jsonl` (200 cases), checks each script's lines, errors and whole
  tree: edge cases, plus every trigger in `libs/dbat/tests/scripts`.
- **The check:** `python -m dbat.harness.reference REF OUT` boots a copy
  of `REF/orig` as far as the port goes. It writes the ported sections of
  `statedump.txt` (`dbat.harness.statedump`) and saves what's ported, then
  compares them with the C++'s output in `REF/data`.
  `tests/test_reference.py` runs it when `DBAT_REF` names one or more
  references. It takes 2 seconds on the real data.
- Generator additions: `gen_py_consts.py` takes plain enums' members and
  string macros joined from others (`ZON_PREFIX`). `gen_py_structs.py`
  writes each struct's `SIZEOF` (the boot logs it), and types
  `trig_data.program` as the ported `program` (`PORTED`).
- Python 3.15's `lazy` imports break import cycles: `util.log` →
  `stringutils`, and the boot's kinds table → each kind's reader.

Next: P2d, rooms and the load rules.

*Then:* P2d is done. **On the real data, the rooms' section (502,604 lines)
and all 222 saved `.wld` files match the C++'s**, apart from what houses do
to rooms as they load. Houses are P2i, so the harness masks those effects,
says so in its report, and compares everything else strictly. The config,
which rooms depend on, comes forward from P2g, and the saved `etc/config` is
byte-identical too.
- `dbat.db.world.rooms`: `read_room_file` and `save_rooms`.
- `dbat.db.world.load_rules`: the rooms' rules.
- `dbat.db.db`: `renum_world` and `check_start_rooms`.
- `dbat.db.etc.config_file`: `load_default_config` and `load_config`.
  `dbat.olc.cedit` has the 70-row `CEDIT_OPTIONS` table,
  `config_load_option` and `save_config`; the table was converted from the
  C++ by a one-off script.
- `dbat.systems.spec_assign.assign_rooms`, with the special procedures as
  named stubs (`dbat.systems.spec_procs`) that refuse to run until P5. The
  state dump sees which rooms have one.
- A room's triggers are attached at load: `dg_db_scripts`
  (`dg_attach_proto_trigger`, `read_trigger`, `trig_data_copy`),
  `dg_wizcmd.add_trigger` and `dg_handler.dg_ensure_script`.
- `reader.c_strtod` (rounded exactly) and `cint.int16`.
- **The pending masks.** `dbat.harness.reference.PENDING` maps a section or
  directory to the step that will make it match, what that step changes,
  and a function that takes just that out on both sides. Today that's
  houses' room flags (`house`, `house_crash`, `atrium`) and the objects they
  put in rooms. A mask is deleted when its step lands.
- `[PROPOSED]` **One-line accessors aren't ported.** Where the C++ calls
  `room_set_name(g, vnum, x)` or `room_get_zone(room)`, the Python writes the
  field (`room.name = x`). Accessors with logic in them are ported as
  functions under their C++ names. *(Superseded by the generated accessors
  in P2h, below.)*
- The real-data check takes 16 seconds. Most of that is loading 59,389
  rooms and dumping 502,604 lines; the resource checks (§3, from P3) will
  look at speed properly.

Next: P2e, mobs and objects, with every RNG call the boot makes before them.

*Then:* P2e is done. **On the real data, the mobiles' (9,913 lines) and
objects' (11,168 lines) statedump sections match the C++'s, and so do all
222 saved `.mob`, `.obj` and `.zon` files and `etc/time`.** The mobs'
abilities, heights and weights come from the RNG as they load, so the RNG
order matches too. Shopkeepers' and guildmasters' procedures are masked
until P2f.
- `dbat.db.world.mobiles` (the espec table, `read_mob_file`,
  `save_mobiles`) and `dbat.db.world.objects` (`read_object_file`,
  `save_objects`). `zones.save_zone`, and `db.renum_zone_table`.
- The rest of the load rules. `dbat.entities.characters` (`clear_char`,
  `mob_stats`), `character_utils` (the race checks, levels, and current
  PL, KI and stamina through the forms), `objects` (`clear_object`) and
  `affect.affect_checked_specific`. `dbat.systems.races` (heights and
  weights, sizes, `race_current_form`), `transformations.base_form`, and
  `spec_assign`'s mobs and objects.
- `db.boot_db`, in the C++'s order as far as it's ported. **`reset_time`
  rolls the weather (`dice(1, 50 or 80)`) before anything loads.** That
  was the one RNG call the first attempt was missing, found by lining the
  C++'s first mob's abilities up against the seed's sequence. Also
  `dbat.db.etc.time_file` (`read_time_file`, `save_mud_time`) and
  `dbat.systems.time`.
- **The clock is pinned from the start of the boot** (1,800,000,000, as
  `roundtrip.cpp` pins it later), on both sides. The game time and the
  weather die come from the clock, so an unpinned reference differs from
  run to run. `tools/py_ref.sh` now sets `pinned_time` at `boot_db`.
- **Narrow fields wrap as C's do.** A store into a struct's 8- or 16-bit
  integer field (`int8`, `uint8`, `int16`, `uint16`) or `float` field
  (`float32`) goes through a generated `__setattr__` that narrows it, so
  `abil_data.str = 200` is -56, as the espec quirk needs. libclang
  checked all 162 one-line setters: each takes exactly its field's type,
  so narrowing at the field is the C++'s behaviour, and writing the field
  directly stays faithful. The generated fields are commented with their
  C++ types.
- **A `long double` is emulated exactly.** A form's `mult` is a
  `long double`, so `(bonus + base) * mult` is worked out in 80 bits,
  where a Python float would lose an int64 power level's low bits.
  `cfloat.long_double_times` rounds the exact product to 64 significant
  bits.
- `value_semantics.reset`: `*x = T{}`, for `clear_char` and
  `clear_object`.
- What isn't reached by today's data fails loudly rather than guessing.
  The `Affect` espec (no mob has one) needs `affect_to_char`, which comes
  with the affects in P3. The forms' tables (oozaru, the Hoshijin phases,
  the races' transformations) come with players in P2h. The checks of
  objects' spell numbers need the spells' table, and they only log
  (P2g).

Next: P2f, shops and guilds.

*Then:* P2f is done. **On the real data, all 222 saved `.shp` and `.gld`
files match the C++'s, and the shopkeepers' and guildmasters' special
procedures are assigned as the C++ assigns them**: the mobiles' section
matches with no mask now. Houses (P2i) are the only mask left.
- `dbat.db.world.shops`: the v3.0 shop file. Its quirks are kept: the
  flags' long spills its high 32 bits into the keeper's vnum, a line of
  spaces reads as the number before it, and an item type can be named by
  its type's name.
- `dbat.db.world.guilds`, with its quirk: a with-whom line that is really
  the next record is taken as that record.
- `olc.genolc.npc_msg_format_problem`.
- `systems.shop.assign_the_shopkeepers` and
  `systems.guild.assign_the_guilds`, with the `shop_keeper` and `guild`
  stubs. The commands they look up (`say`, `tell` and the rest) come with
  the command table in P5; nothing saved or dumped reads them.
- The boot now runs `boot_world` to the end, apart from the disabled
  commands and the shadow dragons (P2g).

Next: P2g, help, socials, text pages, levels, time, auction, toplist,
bans, disabled commands, assemblies and context help; also the spells' and
feats' tables, which `boot_db` builds before the world loads.

*Then:* P2g is done. **On the real data, the help (1,265 lines), socials
(1,246) and tables (171) sections of the statedump match the C++'s:** the
levels, saves, bans, invalid names, disabled commands, assemblies, the time
and dragons, and every text page. The saved `etc/auction` and
`etc/assemblies` are byte-identical too. Every section of the dump is now
ported except houses, mail and boards (P2i). Players and accounts (P2h)
aren't in the dump, only in their saved files.
- `dbat.db.text`: `textfiles` (the 14 pages), `levels`, `help` (with the
  boot's count and stable sort) and `socials` (read with `fscanf`'s rules).
  Also `db.context_help`, `db.disabled`, `db.etc.bans` (bans and invalid
  names), `db.etc.auction.auc_save` and `entities.assemblies` (the table's
  binary searches ported with C's division).
- **The command table comes forward from P5**, because socials are numbered
  after it (`act_nr`) and disabled commands are looked up in it.
  `dbat.commands.command.CMD_INFO`, with 535 entries, was converted from the
  C++ by a one-off script. A new fixture area, `commands.jsonl`, checks
  every entry against the C++'s. Each command's function is named, and
  `acmd(name)` gives a stub that refuses to run until P5.
  `commands.act_social.create_command_list` sorts the socials and merges
  them in.
- `gen_py_structs.py` gains `ARRAYS`: pointers to arrays made with `new[]`
  become lists (the socials, the assemblies and their components,
  `complete_cmd_info`).
- `boot_db` follows the C++'s order through the end of the bans. What's
  left is in its place: the player index (P2h), mail, boards, rent files
  and houses (P2i).
- Not needed yet, so not ported: the spells' and feats' tables
  (`mag_assign_spells`, `assign_feats`). Nothing loaded, saved or dumped
  reads them, so they come with the spells in P5; the objects' spell-number
  checks only log, and wait for them. The shadow dragons, loaded only when
  `SELFISHMETER >= 10`, raise until P3 (it's 5 in the real data). The
  toplist loads after the dump.

Next: P2h, players: the pfile tag table, the player index, aliases, script
variables, accounts and customs.

*Then:* P2h is done. **On the real data, every saved player file matches the
C++'s: the player index, all 95 `.plr`, 91 `.mem`, 40 `.alias` and 582
`.usr` files.** Players deleted by the boot's clean-up are gone on both
sides.
- `dbat.db.players`: `index` (`build_player_index`, `save_player_index`,
  `clean_pfiles` with the C++'s criteria table), `pfile` (`load_char`,
  `save_char`, and the tag table of 155 rows, converted from the C++ by a
  one-off script like the command table, with nine hand-written readers and
  writers), `aliases`, `script_vars` and `accounts` (the account fields'
  table). `net.accounts` has `load_account`, `userLoad` and `save_account`.
  `boot_db` builds the player index and cleans the player files in the
  C++'s order.
- `[DECIDED]` **Simple accessors are generated, not hand-written.**
  `tools/gen_py_accessors.py` reads the `*_utils.cpp` files with libclang
  and writes `dbat.entities.accessors`: 555 accessors whose bodies only read
  or write a field, or a player-only field through `ps_of()`. Each one
  narrows values to the C++'s parameter or return type and copies a
  `flag_set`, as the C++ copies the value. Accessors with logic, and
  overloads with different bodies, are ported by hand in
  `entities.character_utils` and the rest. This replaces the earlier "no
  accessors" proposal: the pfile table calls hundreds of them, and calling
  them by their C++ names keeps the port checkable line by line.
- `entities.affect` is complete: `affect_modify`, `affect_total`,
  `affect_to_char` (it adds a copy, newest first, like `push_front`) and
  `affect_remove` (it finds the affect by identity). Each save takes a
  character's affects off and puts them back, which reverses their order.
  The C++ roundtrip saves rented players twice, because `Crash_load` saves
  first. Until P2i ports `Crash_load`, the harness makes that extra save
  itself (`reference._crash_load_save`), reading only the rent file's
  header.
- Not needed yet, so not ported: the races' transformation tables (none of
  the players checked reach them, and the code that would raises), the
  customs files (written and shown only by commands, P5), and `equip_char`
  and `unequip_char` (no player has equipment until rent files load in
  P2i; they raise).

Next: P2i, rent files (`Crash_load`, crashsave), houses (which removes the
pending masks), mail and boards. Then the whole `statedump.txt` matches.

*Then:* P2i is done, and so is P2. **On both references the whole
`statedump.txt` matches the C++'s, every section, with no masks left
(`reference.PENDING` is empty). So does every file the C++ saves.** On the
real data that is 502,604 room lines with the houses' flags and objects, 49
board messages and the waiting mail. The saved files are the 95 rent files
(`.new`), 129 rent backups, 530 house files, 240 house backups,
`etc/hcontrol` and its backup, the 12 board files and `etc/plrmail`.
- **Object instances come forward from P3.** Houses load objects into rooms
  at boot, and rent files load them onto players. The new modules:
  - `entities.objects`: `create_obj`, `read_object` (`obj_assign` copies the
    prototype by value and shares only its pointers) and the unique-id hash.
  - `dg.dg_lookup`: uids and registration; `assign_triggers`.
  - `entities.relocate`: the obj_to/obj_from family, `equip_char` and
    `unequip_char`.
  - `entities.room_utils`: the room accessors that take a vnum.
- `db.players.object_records` holds the record reader and writer shared by
  rent and house files, and `bag_rows`, which refills containers as they
  load. `db.objsave` covers `Crash_load`, crash-saving, `auto_equip` and the
  boot's clean-up of timed-out files. `db.house` and `db.etc.hcontrol` cover
  houses, `db.boards` boards (load and save), and `db.etc.mail_file` the
  mail file.
- The races' transformation tables and `speednar()` are ported: carrying
  things asks for a player's power level. P2h's harness stand-in for
  `Crash_load`'s extra save is gone, since the real one runs now.
- **A length stored in a file counts bytes**, as the C++ writes it: the mail
  file's letter lengths. `text_reader.bytes(n)` reads n UTF-8 bytes. This
  fits the "characters, not bytes" decision: text is `str` in memory, and
  only a file's own byte counts stay bytes, so the C++ can still read what
  the port writes.
- Found on the way: a new object's unique id is a single `circle_random()`.
  The C++ has a branch that combines two calls, but it only runs where a
  `long long` is bigger than a `long`, which isn't the case on Linux.
- Generated setters now accept `None` for a pointer, since the C++ passes
  nullptr to clear one (`gen_py_accessors.py`).
- Not needed yet, so they raise until P3: the rare `obj_to_room` branches
  (garden rooms, the auction room, objects sinking or falling, which need
  `act()` and `extract_obj`), duplicate-object logging, and the Hoshijin's
  star phases. The old binary mail and hcontrol formats raise too (an empty
  file converts to nothing, as in the C++); no data uses them.

Next: P3, the world: zone resets and the entity lifecycle, checked by the
statedump after N resets.

**P3 plan** (`[PROPOSED]`):

| Step | What | Done when |
|---|---|---|
| P3a | The reference after the boot: `py_ref.sh --boot [--resets N]`, scripts stubbed; the statedump gains the world's counters and every instance | The P2 references still match with the new sections |
| P3b | Mobs: `read_mobile`, `char_to_room` | (with P3c) |
| P3c | `reset_zone` and the trigger dispatch it fires; extraction | The boot reference matches |
| P3d | N more resets; the leftover raise-until-P3 branches | The `--resets 2` reference matches |

- `[PROPOSED]` **Scripts are stubbed until P4.** Zone resets fire load,
  wear and reset triggers (90 of them in the real data), and the script
  engine is P4. So the references run every script as if it were empty:
  `py_ref.sh` patches `run_trigger()`'s first bytes in memory to return 1
  at once, and the port's `dg.run._run_trigger` does the same. Which
  triggers fire, and the chance rolls that decide it, are real and ported
  (`dg.dg_triggers`, `dg.run.script_driver`). P4 removes both stubs, and
  the same references, made again without the patch, then check the
  scripts too. (The C++ is built with `-fno-inline`, so `run_trigger()` is
  a function to patch. A breakpoint would do the same, but one hit inside a
  function gdb calls abandons the call.)

*Then:* P3 is done. **On both references, after the whole boot and after
two more rounds of resetting every zone, the whole statedump matches the
C++'s, and so does every saved file.** The statedump now ends with the
RNG's seed, the next ids, each prototype's instance count, and every
object and character instance with what it holds and wears. On the real
data that is 5,874 mobs and 5,961 objects after the boot (634,688 lines
after the two extra rounds).
- `tools/py_ref.sh` takes `--boot` (stop when `boot_db()` returns) and
  `--resets N` (then `reset_every_zone()`, a new helper in
  `tools/statedump.cpp`). It writes `OUT/mode`, so that the harness stops
  in the same place: `boot_db(stop_at_first_reset=True)` for the P2
  references. Only one reference can be made at a time, since each runs a
  server on the same port.
- `entities.characters.read_mobile` (with `char_assign`: `*mob = *proto`
  by value, sharing only the pointers, through the new
  `value_semantics.assign`), `entities.relocate.char_to_room` and
  `char_from_room`, `entities.extract` (`extract_obj`, `extract_char`,
  `extract_char_final`, `finish_extractions`), `db.reset.reset_zone`,
  `entities.object_utils.randomize_eq`, and the tail of `boot_db` (the
  reset loop, `boot_time`).
- `net.messages.act()` and `send_to_room()` go as far as finding who would
  hear: a message that reaches someone (a descriptor, or a mob with an act
  trigger) raises until P5 and P6. At boot nobody does.
- The accessor generator learnt the uid shapes (`x_uid ? char_by_id(...)`,
  and the setter), so 597 accessors are generated now.
- Ported on the way: the auction file's objects (`auc_load`, and
  `auc_save` with objects in room 80), the shadow dragons, the mob
  `Affect` espec, duplicate-object logging and the Hoshijin's star phases.
- Not in P3: `zone_update()`, which queues zones as they age, runs from the
  main loop's pulses (P6). Fights, followers, grapples, drags, carrying and
  descriptors raise wherever extraction would have to undo them (P5, P6).
- **Resource baseline (§3), measured on the real data after the boot:**
  the C++ server's RSS is 177 MB, after a 3-second boot (`-O1
  -fno-inline`). The port's is 380 MB (2.1×), after a 20.5-second boot.
  The profile puts most of the boot in reading rooms (`scan_ints`, about
  12 s) and in `reset_zone`'s whole-world loops for the room maximums (as
  the C++ does them, about 9 s). Neither needs fixing to stay faithful.
  `[DECIDED]` (2026-11-27) More memory (even a gigabyte more) and a longer
  boot are acceptable, as long as the boot shows what it is doing. What
  matters is the CPU time of the running game. Running 1:1 isn't the end
  goal, so for Step 1 the rule is "just make it work"; speed is worked out
  from there.

Next: P4, the DgScripts engine, checked by the `test_scripts` transcripts;
then the P3 references, made again without the script stub, must still
match.

**P4 plan** (`[DECIDED]`, 2026-11-27). `test_scripts` runs each trigger
(73 in the fixture, 214 with the synthetic ones, 1,831 in the real data) on
a stand-in owner with two players, Actor and Witness, beside it. Its record
of a case holds what the players saw, their saved files (as hashes) and the
room. So even a case whose script does nothing needs things the plan put
later:
- players made as the C++ makes them (`init_char`, `enter_player_game`,
  `do_start`, `admin_set`), and descriptors to collect their output (P6);
- the command interpreter, because the driver types `attach` and `detach`
  as an implementor (P5);
- and the real scripts call game commands through the interpreter: `say`
  3,325 times, `emote` 752, `give` 381, socials, movement, techniques.

So P4 is checked case by case. A case whose run reaches a game command
that isn't ported yet counts as **pending (P5)**, not as a failure. The
report gives how many cases match, how many are pending, and the first
difference of each one that fails. P4 is done when no case fails; P5 then
turns the pending ones into matches.

| Step | What | Done when |
|---|---|---|
| P4a | `dbat.harness.scripts`, the Python twin of the driver, with what an empty case needs: the boot as `th_boot_at` has it (zone commands stripped, the synthetic triggers added), players, descriptor output, the interpreter as far as `attach` and `detach`, and the case record | Every case's setup and record match where its triggers don't fire |
| P4b | The engine: run state, control flow, `wait` and the event queue, variables and `var_subst`, `eval` | The synthetic cases that test the language match |
| P4c | The script commands (`%send%`, `%echo%`, `%load%`, `%purge%`, `%force%`, `%teleport%` and the rest) and the variable fields of characters, objects and rooms | The fixture's cases match or are pending |
| P4d | Every dispatcher, and the random and time checks | No case fails, on all three transcripts |

*Then:* P4a is done. **Against transcripts made with scripts stubbed
(`tools/scripts_ref.sh`), no case differs: the fixture has 59 the same and
14 pending, the synthetic set 188 and 26, the real data 1,646 and 185.**
What a stubbed transcript checks is everything the driver does but the
engine: the boot as the test harness has it, the players made through
character creation's steps, the implementor's `detach` and `attach`
through the interpreter, every dispatcher, and the record (output, saved
files as hashes, rooms, the log).
- `tools/scripts_ref.sh` runs `dbat_test_scripts` (a debug build) under
  gdb with `run_trigger()` patched, as `py_ref.sh` does. The forked cases
  inherit the patch.
- `dbat.harness.th` is the twin of `harness.cpp` (`th_boot_at`,
  `th_player_as`, `th_type`, `th_write_case_record` and the rest), and
  `dbat.harness.scripts` the twin of `test_scripts.cpp`. Each case runs in
  a forked process, as in the C++. `tests/test_scripts.py` runs the
  transcripts that `DBAT_SCRIPTS` names.
- Ported for it:
  - players: `init_char`, `do_start` (with `advance_level`),
    `enter_player_game` (`place_player`, `reset_session_state`,
    `apply_race`, and the intro, sense and customs files), `admin_set`;
  - output: the descriptors' output buffers (`write_to_output`), and
    `mudlog` to the immortals online;
  - input: the input queue and `game_process_commands`;
  - commands: `command_interpreter` with `special()`, `command_pass` and
    the disabled commands; `attach`, `detach` and `remove_trigger`; the
    search functions (`get_char_vis` and the rest, with their by-reference
    name and count as a `search_target`); visibility (`char_can_see`,
    `room_is_dark`);
  - every trigger dispatcher (`dg_triggers.cpp` whole, which brings
    P4d's dispatch forward);
  - the shopkeepers' and guildmasters' special procedures, as far as
    telling whether a command is theirs.
- The command table's entries look up a ported function when they run
  (`commands.command.PORTED`, filled by `commands.ported`), so commands are
  ported one at a time without touching the table.
- **A generator fix:** the structs with narrowing defined `__setattr__`,
  and pyright then accepted an assignment to any attribute name, so a typo
  (`player_specials.rage_meter` for the character's own `rage_meter`) went
  unnoticed. `__setattr__` is now defined only outside type checking. No
  other such typo turned up.
- Pending, as planned: the random and time checks (P4d), and what reaches
  the game's fights, equipment slots, spells' names and arena (P5).

*Then:* P4b's code is in, but **its check has to wait for P4c.** Every
script in the fixture and the synthetic set uses the owner's commands
(`%echo%` and the rest). The fixture's room reset trigger 365 also fires
during the boot and runs `wecho` there. So against the unstubbed
transcripts the boot itself stops at a room command, and no case runs yet.
The stubbed transcripts and every reference still match (scripts are
stubbed there, as in the C++).
- Ported:
  - `dg/run.py`: the runner (frames for the script, an if's branch, a
    while's body and a switch's cases), the 40-pass rest and the
    5,000-pass limit, `script_driver` with `g.dg_ctx`, and
    `run_state.next_line`/`opened_at` for tstat;
  - `dg/dg_event.py`: the event queue whole (ten lists by key);
  - `dg/dg_scripts.py`: the DG commands (`set`, `eval`, `wait`, `global`,
    `context`, `remote`, `rdelete`, `return`, `unset`, `extract`,
    `dg_letter`, `makeuid`, `attach`, `detach`, `halt`, `nop`, `version`),
    the waits, and the random and time checks (P4d's, brought forward);
  - `dg/dg_variables.py`, `dg/dg_eval.py` and `dg/fields.py`: `var_subst`,
    the special variables, the text fields, eval with its wrapping int64
    arithmetic, and the character, object and room fields;
  - `dg/dg_find.py`: the rest of `dg_lookup.cpp` and `owner.cpp`;
  - `dg/errors.py`: the script error context and `script_log`.
- Still raising, for P4c: `dg_cast`, `dg_affect`, and the objects' and
  rooms' command interpreters. The fields that need the game's rules
  (`hitp`, `mana`, `move` and `exp` with an argument, `skill`, `skillset`,
  `tnl`) raise for P5.
- **The stub is now a switch.** `dbat.dg.run.stubbed` makes `_run_trigger`
  return 1 at once, as the patched C++ does. `dbat.harness.reference` sets
  it, and `dbat.harness.scripts --stubbed` (used by `tests/test_scripts.py`)
  sets it for the stubbed transcripts.
- The harness's `_run_queue` is the C++'s: up to 400 events or two game
  days, then "(still waiting after ...)". It also runs the random and time
  checks as the C++ driver does.
- If the boot reaches something unported, the harness reports every case
  as pending, instead of crashing.

`[DECIDED]` P4b and P4c are checked together, starting with the room
commands so that the boot gets through.

*Then:* P4b, P4c and P4d are done. **Against the real transcripts (scripts
run), no case differs: the fixture has 51 the same and 22 pending, the
synthetic set 172 and 42, the real data 1,143 and 688.** Every pending case
waits on P5: the game's commands (`say` alone holds 435 of the real data's),
fights, a spell's effect on a target, and the fields that need the game's
rules. P4d's done-when is met as well: its dispatchers came in P4a, and its
random and time checks in P4b.
- Ported for P4c:
  - `dg/dg_wldcmd.py`, `dg/dg_objcmd.py` and `dg/dg_mobcmd.py`: every
    room, object and mob command. The mob commands are game commands, and
    register in `commands.command.PORTED`. `mkill`'s attacks raise for P5.
  - `dg/dg_comm.py`: `sub_write` and `send_to_zone`.
  - `dg/dg_misc.py`: `dg_cast`, `dg_affect`, `script_damage` (a death
    raises for P5) and the door fields.
  - `net/messages.py`: `act()` whole, with `perform_act` and its `$` codes,
    the arena watchers and the eavesdroppers; plus `send_to_range`. Spotting
    rolls (`roll_skill`) and a gmote's history raise for P5.
  - `entities/iterate.py`, the twin of `iterate.hpp`. Its ranges take a
    snapshot by id and pass over a member that has gone, or moved from where
    it was, as the C++'s do.
  - `systems/spell_parser.py`: the spells' table, generated one for one from
    the C++'s 255 `spello()` and `skillo()` calls and now loaded at boot,
    plus `find_skill_num`, `skill_name` and `call_magic`. The spells'
    routines (`systems/magic.py`) go as far as returning when they have no
    target, which is all a targetless `dg_cast` reaches; their effects
    raise for P5.
  - Around them: `char_pers` and the pronouns, `is_empty` with players,
    `update_pos`, `stop_fighting`, `decCurHealth`, `affect_from_char`,
    `circle_follow`, `find_all_dots`.
- **A P4b bug the synthetic set caught:** `!=` on two texts gives the
  comparison itself (-1 when the left sorts first), not 0 or 1. It's kept as
  a quirk.
- **The C++ finders change the name they're given**, as `search.py`
  describes. So in the mob commands each name is one `search_target`, its
  count reset before each search, and the logs show the name as the
  searches left it.
- `tests/test_scripts.py` runs the real transcripts as well as the stubbed
  ones.

Next: P5, the game's commands and rules, which the pending cases are
waiting on.

**P5 plan** (`[DECIDED]`, 2026-11-27).
- **Scale:**
  - About 36,000 lines of command code, in the five command directories
    and the six `act.*.cpp` files, plus the systems they need. The biggest
    are `combat.cpp` (5,845), `fight.cpp` (2,503), `local_limits.cpp`,
    `class.cpp`, `races.cpp`, `shop.cpp`, `vehicles.cpp` and `guild.cpp`.
  - Two drivers check them: `test_commands`, 121,296 cases (every command,
    with awkward arguments, at several levels and in several states), and
    `test_techniques`, 309,292 cases (the attacks' grid plus the 6,175
    scenes).
- **The checks:** as for P4. Each driver gets a Python twin that reads the
  same grid and scene files and compares its transcript with the C++'s,
  case by case. A case that reaches unported code is pending.

| Step | What | Done when |
|---|---|---|
| P5a | The harness: the scene language's interpreter in Python (setups calling the game's functions by their C++ names, through a binding table; `scene_kit`'s helpers and each file's own); the twins of `test_commands` and `test_techniques`; a parallel runner over shards; the C++ transcripts made with `--transcript` | No case differs. The commands already ported (`attach`, `detach`, the mob commands) match |
| P5b | Communication and socials (`act.comm`, `act.social`): `say` alone holds 435 of the real scripts' pending cases | Their cases match |
| P5c | Informative (`look`, `who`, `score`...), which most other commands' output passes through | Their cases match |
| P5d | Movement (`act.movement`, `graph`): moving, doors, sitting and resting | Their cases match |
| P5e | Items (`act.item`), shops and guilds | Their cases match |
| P5f | `other` and `misc` | Their cases match |
| P5g | Wizard | Their cases match |
| P5h | Offense and fighting: `act.attack`, the `offense` directory, `fight`, `combat`, the spells' effects, `mobact` | Their cases match |
| P5i | What is left, and the pending cases of `test_scripts` | No case is pending in any of the three drivers |

- **Systems** come in with the first commands that need them.
- **The order:** chosen so that each step's output passes through what
  came before it. Fighting goes last: it is the biggest and the most random.
- **Speed:** about 35 ms a case in Python, so a full run of both drivers is
  about four hours on one core. The runner splits them into shards over up
  to 32 processes (about 15 minutes). A run limited to one command or one
  scene file is for working on a step; the full run is for its end.
- **The C++ baseline's 34 crashes** (exit -11, from 10 scenes run by each
  attacker) can't be reproduced in Python. They are listed as known
  differences, by case, and don't count as failures.

*Then:* P5a is done. **Against the C++ transcripts, no case differs:
`test_commands` has 39,387 the same and 81,909 pending, `test_techniques`
156 and 309,136.** The ported commands match wherever they're reached:
`attach`, `detach` and the mob commands, in every state but "fighting".
Fighting waits on `set_fighting` (P5h), and that alone holds 30,324 of the
commands' pending cases and 28,800 of the techniques'.
- **The harness:**
  - `dbat.harness.scene_run` is the interpreter. Values are Python's own,
    with a vnum given back as its number and a range as a lazy walk. Calls
    convert their arguments by the Python function's own annotations, as
    the C++ converts them by template deduction. `{}` and nothing are an
    empty record, as `T{}` is.
  - `dbat.harness.scene_bindings` resolves a name: the file's own helper
    (`scene_parts`), then `scene_kit`, then the port's function of that C++
    name (an index of every function in the package, with the generated
    accessors last). A command (`do_x`) is the command table's. A bound
    name not yet ported raises when it is called, so its case is pending.
    `scene_names` lists what the C++ binds.
  - `scene_kit` and `scene_parts` are line-for-line ports of `scene_kit.hpp`
    and the `scenes_PART.cpp` helpers.
  - The bindings' choice of overload is kept. Where the C++ binds
    `(GameWorld *, room vnum, ...)` versions (`room_set_sector_type`,
    `room_get_zone`, `room_set_description`), the port gained them in
    `room_utils`. `get_char_room_vis` with a name and a count, and C's
    `remove`, are in `scene_kit`.
- **The drivers:**
  - `dbat.harness.commands` and `dbat.harness.techniques` are the twins of
    the C++ drivers. `dbat.harness.cases` holds what they share: forking a
    case, reading a transcript, and the tally, which groups the port's own
    crashes by their error.
  - **Shards are run as the C++ ran them.** A shard's cases run in order and
    find what earlier cases saved on disk. So the C++ transcripts are made
    in parts (`tools/drivers_ref.sh`: 16 shards for the commands, 24 for
    the techniques, each in a directory of its own), and the Python runs
    part K as shard K of N, in a directory of its own.
  - A full run takes 3 minutes for the commands and 5½ for the techniques,
    every shard at once. That's about 12 ms a case on one core, not the
    35 ms estimated. `tests/test_drivers.py` runs both against
    `DBAT_DRIVERS`.
- **Ported for it:**
  - `world_audit`, run after every case;
  - the heartbeat's table (`game_heartbeat`), where a beat that isn't
    ported raises when it comes due;
  - `game_finish_descriptors` and `th_pulses`;
  - `bring_to_cap` with the soft caps, which an Icer's level gain needs;
  - small game helpers: `decCurKI`, `decCurST`, `char_can_carry_n`,
    `obj_extra_set`, `obj_aff_set`, `room_set_gravity`, `room_set_geffect`,
    `room_set_dir_option`, and the carrying links.
- **The C++ baseline crashes in `test_commands` too:** 36 cases (exit -11),
  from `dc 3` by an implementor and `purge victim` by an immortal. With the
  34 in `test_techniques`, they're the same bugs reached from two drivers.
  They're still pending in Python, so none is compared yet.

*Then:* P5b is done. **No case differs in any driver:**

| Driver | Same, after P5a | Same, now |
|---|---|---|
| `test_commands` | 39,387 | 42,294 |
| `test_techniques` | 156 | 1,048 |
| `test_scripts`, real data | 1,143 | 1,506 |
| `test_scripts`, synthetic | 172 | 178 |

- **Ported:**
  - `commands/act_comm.py`, all of `act.comm.cpp`: say, osay, gsay,
    tell, reply, whisper and ask, page, voice, languages, and the
    channels (music, shout, ooc, newbie, grats, gemote).
  - `commands/act_social.py`: the socials (`do_action`), gmote and
    insult.
  - `entities/mob_talk.py`: `mob_talk` and `mob_respond`, the mobs
    answering hello, spar, goodbye and train. Its 280 lines came from a
    narrow converter of the C++'s switch-and-act shape, and were reviewed
    by hand.
  - Around them: `add_history`, `act_triple`, `send_to_all`,
    `char_followers`, and `act()`'s gmote branch.
- **Where the C++ changes the text it's given,** one listener after another
  (the garbling of an unknown tongue, the letters a whisper loses), the
  text is held in a one-item list, so the change piles up as it does there.
  These are quirks, kept.
- **Still raising:**
  - writing on a board, and responding to one (P5e);
  - writing a note, which needs the text editor (P6);
  - Shenron granting a wish (P5f). Whether he hears one is ported.
- `echo` (98 of the real scripts' pending cases) is a wizard command, so it
  comes with P5g.

*Then:* P5c is done. **No case differs in any driver:**

| Driver | Same, after P5b | Same, now |
|---|---|---|
| `test_commands` | 42,294 | 50,122 |
| `test_techniques` | 1,048 | 5,792 |
| `test_scripts`, real data | 1,506 | 1,544 |
| `test_scripts`, synthetic | 178 | 185 |

- **Ported:** all of `commands/informative/`, a module per C++ file.
  - `look.py`: look, examine, exits, autoexit; a character's looks
    (`bringdesc`), a room, a direction, windows, vehicles, containers.
  - `show.py`: how objects and characters are listed and described.
  - `map.py`: map and scan, with `systems/maputils.py` (the space radar).
  - `status.py`: score, status (and `status traits`), evolve, perfect, gold,
    inventory, equipment, levels, consider, diagnose; `trans_check`.
  - `who.py`: who, users, where, finger, whois, toplist.
  - `help.py`: help, time, weather, color, toggle, commands (and socials and
    wizhelp), history; `sort_commands`, now called at boot as in the C++.
  - `rp.py`: dub, exchange, rdisplay, mimic, kyodaika, nickname, showoff,
    post, and the card games (table, draw, shuffle, hand, play).
- **Around them:**
  - `commands/cmdargs.py`, the C++'s `cmdargs.hpp`: `find_char`,
    `find_carried` and the rest return the thing or a `Rejected` holding
    the message; `reject(p, g, ch)` sends it (§10).
  - Character math that score and status read: the speed index, life
    force and its bonuses, the molt threshold, height and weight by form,
    alignment names, gold carry, bank interest.
  - `affect_join`, `assign_affect`, `remove_affect`; the race helpers
    mimic needs; `has_mail`, `rpp_to_level`; `readUserIndex`,
    `customRead`, `fingerUser`, `reward_offline_user`.
- **Tools for porting** (`tools/`, run from `py/`):
  - `cpp2py.py FILE FIRST LAST` or `cpp2py.py --fn NAME...` drafts Python
    from C++. It handles namespaces, switches with fall-through, `for`
    loops that are ranges, ternaries, vnum literals, `CONFIG_` macros, and
    `nullptr` tests. It marks what it can't settle with `# CHECK:` (C
    division, unusual `for` loops) and leaves local structs as `# ??`.
  - `fix_imports.py FILE` adds the imports a module's names need, from
    the consts, structs, vnum or any dbat module.
  - `nn_wrap.py FILE` wraps in `nn()` the arguments pyright says may be
    None, where the C++ has already checked the pointer.
  - Then by hand: tables, lambdas, int truncation where the C++ stores a
    double in an int, and `opt_lt`/`opt_gt` for optional vnums.
- **Caught by the drivers:** `flag_set == flag` (never true in Python),
  and `CAP()` changing its argument (§10).
- **Still raising:** reading a board (`show_board`, `board_display_msg`,
  P5e), and `improve_skill`'s level gain at level 100 (`gain_exp`, P5h).

*Then:* P5d is done. **No case differs in any driver:**

| Driver | Same, after P5c | Same, now |
|---|---|---|
| `test_commands` | 50,122 | 53,656 |
| `test_techniques` | 5,792 | 7,654 |
| `test_scripts`, real data | 1,544 | 1,575 |
| `test_scripts`, synthetic | 185 | 185 |

- **Ported:** `commands/act_movement.py`, all of `act.movement.cpp`:
  walking (`do_move`, `perform_move`, `do_simple_move` with its checks:
  flight, swimming, breath under water, stamina, skill exits, houses,
  tunnels, zone levels, lava, death traps), doors (open, close, lock,
  unlock, pick; ship hatches), enter and leave, fly and land, carrying,
  and stand, sit, rest, sleep, wake and follow; `handle_teleport`.
- **Around it:**
  - `systems/broadcast.py`: `fly_zone`, `send_to_sense`, `send_to_scouter`.
  - `sense_location` (where a sense or scouter places someone),
    `planet_check`, `block_calc`, `add_follower` and `stop_follower`,
    `decCurHealthPercent`, `incCurLFPercent`.
  - `group_bonus` and `death_cry` (fight), `timed_dt` (limits),
    `drive_in_direction` (vehicles), `House_can_enter`, `slot_count`,
    `find_eq_pos`, `log_death_trap`, and small accessors: rooms' timer,
    gravity and effect by vnum, `num_pc_in_room`, exit, object and zone
    flags.
  - `extract_char` now lets go of whom the character grapples, carries
    or drags, as the C++ does; these used to raise.
  - `add_follower` being ported moved 7,724 technique cases past it.
- **Still raising:**
  - what fighting does on the way, which comes with P5h: dying (drowning,
    lava), being pursued, a mob dragged waking to fight, and fleeing from
    a fight (`do_flee`, called through the command table, so it works as
    soon as it is ported);
  - buildwalk making a room, which needs OLC's redit.
- **Caught by the drivers:** `{:c}` given a string (C++ formats a char;
  the port passes the capital as text), and a sensei test reached
  through `getattr` that didn't exist (`char_is_frieza`). That one hid
  from pyright, so the port now uses a table of functions.

*Then:* P5e is done. **No case differs in any driver:**

| Driver | Same, after P5d | Same, now |
|---|---|---|
| `test_commands` | 53,656 | 56,335 |
| `test_techniques` | 7,654 | 10,674 |
| `test_scripts`, real data | 1,575 | 1,637 |
| `test_scripts`, synthetic | 185 | 186 |

- **Ported:**
  - `commands/act_item.py`, all of `act.item.cpp`:
    - get, put, drop (junk, donate), give;
    - wear, wield, grab, remove;
    - drink (sip), eat (taste), pour (fill);
    - garden, pack, deploy, refuel, twohand;
    - assemble (build and the rest), bid, auction (`check_auction`, now
      in the heartbeat).
  - `systems/shop.py`, all of `shop.cpp`: buy, sell, value, list and
    appraise at a shopkeeper, the keyword expressions a shop buys by, the
    prices (in C++'s single precision), and `show_shops`.
  - `systems/guild.py`, all of `guild.cpp` but levelling: practice,
    gain, forget, study, grand; teach; the skill lists; `show_guild` and
    `list_guilds`.
  - `db/boards.py`: reading and removing a board's messages, the login
    notices, and writing up to the text editor.
- **Around them:**
  - `gain_exp` and `gain_condition`;
  - `create_money`, `money_desc`, `is_better`, `item_check`;
  - the assemblies' component checks;
  - `incCurKI`, `incCurST`, `is_soft_cap`;
  - `log_imm_action`, `player_name_or`, `char_has_arms`;
  - `timed_dt` in the heartbeat; `assign_feats` at boot (the feats' names
    were empty, which the auction's appraisal showed).
  - The nanny's charmed followers and hayasa speed, which used to raise.
- **Still raising:**
  - gaining a level (`advance_level()`, 517 lines of class rules), P5i;
  - writing a board message or a note: the text editor, P6.
- **Caught by the drivers:**
  - The C++ driver captures each case's stderr, so `log_imm_action`'s
    "Can't stat()" line is part of the transcript. The Python harness now
    points `sys.stdout` and `sys.stderr` at the case's record.
  - `MIN()` is a macro: a majin's candy rolls its gain twice (§10).
- **The harness** now shows, when a case differs only in the RNG's final
  state, the first line of text where it parted.

*Then:* P5f's first part is done: `commands/other/` but grapple, training
and abilities, and `misc/rpp.cpp`. **No case differs in any driver:**

| Driver | Same, after P5e | Same, now |
|---|---|---|
| `test_commands` | 56,335 | 69,027 |
| `test_techniques` | 10,674 | 20,539 |
| `test_scripts`, real data | 1,637 | none differ (not counted) |
| `test_scripts`, synthetic | 186 | 189 |

- **Ported**, a module per C++ file:
  - `commands/other/player.py`: spar, quit, save, practice and skills,
    visible, title, group and ungroup, split, display (the prompt),
    bug/typo/idea, the toggles, file.
  - `commands/other/dragonballs.py`: summon, and Shenron in the heartbeat
    (`wishSYS`): his arrival, the wishes and their boons, and the balls
    scattering after.
  - `commands/other/rp.py`: rpp (the rewards menu), commune, pose, think,
    the hints, and `log_custom`.
  - `commands/misc/rpp.py`: preference, instill, arena, the RPP store and
    the extra feature.
  - `commands/other/scouter.py`: telepathy (far, link, read, or a
    message), eavesdrop, snet, scouter (a reading, or a scan of the
    planet), and `check_eq`.
  - `commands/other/focus.py`: focus, its buffs and curses as a table of
    `_focus_buff`s, and wither, yoikominminken, vigor, cure and poison.
  - `commands/other/items.py`: create (form), recharge, srepair, upgrade
    and augment, ingest, plant, forgery, appraise, disguise, use, value
    (wimpy), compare, break, fix.
- **Around them:**
  - `systems/graph.py`: `find_first_step`, the BFS a scouter's scan uses
    (and track and mob hunting, later). The rooms it walks keep their
    `bfs_mark`, as the C++'s do.
  - `can_kill` (character_utils), the checks before any attack: focus
    and ingest use it, and with it the technique cases matching nearly doubled.
  - `know_skill`, `null_affect`, `incCurLF`, `incCurHealth`,
    `char_in_zone`; `die_follower`, the `char_*_toggle`s and class and
    race abbreviations; `send_to_planet`; `Crash_rentsave` and what it
    takes off a character.
  - `util/cfloat.py`: `long_double_div`. A scouter's stamina reading is
    a `long double` percentage, so the quotient and the product are each
    rounded to 64 bits, as `long_double_times` does.
  - `tools/fix_imports.py` now passes over a name a module only imports
    (`dataclass`, `Callable`), and prefers `dbat.net.messages` for
    `act_msgs`.
- **Still raising:**
  - starting a fight (`set_fighting`) and dying: quitting while
    unconscious, poisoning an NPC, a majin's ingesting (P5h);
  - a magic item's spell (`mag_objectmagic`, P5h);
  - custom equipment and restringing from rpp, which open the custom
    object editor (P6).
- **Next in P5f:** grapple, training and abilities; then misc (songs,
  crafting, techniques).

*Then:* P5f's second part is done: the rest of `commands/other/`. **No case
differs in any driver:**

| Driver | Same, after part 1 | Same, now |
|---|---|---|
| `test_commands` | 69,027 | 71,795 |
| `test_techniques` | 20,539 | 26,285 |
| `test_scripts`, real data | none differ | none differ (not counted) |
| `test_scripts`, synthetic | 189 | 189 |

- **Ported**, a module per C++ file:
  - `commands/other/grapple.py`: grapple, trip, rip, drag, stop, escape,
    block, steal.
  - `commands/other/training.py`: train, potential, situp, pushup,
    meditate. (`base_update`, the heartbeat's player upkeep in the same
    C++ file, stays with the rest of the heartbeat in P6.)
  - `commands/other/abilities.py`: willpower, infuse, paralyze, taisha,
    kuraiiro, candy, future, suppress, hasshuken, implant, fury, majinize,
    spit, absorb, regenerate, kaioken, zanzoken, eyec, solar flare, heal,
    barrier, instant transmission, transform, aid, aura.
- **Around them:**
  - The forms (`systems/races.py`): `race_display_forms`,
    `race_echo_transform` and `race_echo_revert` (every race's messages),
    the form names, `race_find_form`, `race_flag_to_tier`, the RPP and PS
    unlock costs (`race_check_trans_unlock`); `trans_req`, the base PL
    each form needs by transformation class (character_utils).
  - `limb_ok`, `init_skill`, `check_skill`, `playing_song`,
    `sensei_location_id`; tails (`char_has_tail`, `char_lose_tail`) and
    `remove_limb` (fight.py); `apply_kaioken`, `remove_kaioken`,
    `getMaxHealth`, `decCurKIPercent`, `decCurLF`, `decCurLFPercent`,
    `loseBasePL`, `gainBasePLPercent`.
- **Kept as the C++ has them:**
  - training's `^` (exclusive or, not a power), a sensei's 8 zenni and
    1 PS, situps in an `int` and meditation in an `int64_t` (their sums
    wrap at those widths);
  - stealing runs the give and receive triggers and then goes on with the
    object as it was: a trigger that purges it leaves the C++ reading
    freed memory, and the port a stale object. A fix awaits the user.
- **Still raising:** starting a fight (`set_fighting`): trip, drag,
  escape, being caught stealing, a dodged candy beam, absorbing; a hold's
  struggle (`hurt`); and dying: candy, a bio-android's swallow and extract
  (P5h).
- **Next in P5f:** misc: songs, crafting, techniques.

*Then:* P5f is done: the last of it, `commands/misc/`. **No case differs
in any driver:**

| Driver | Same, after part 2 | Same, now |
|---|---|---|
| `test_commands` | 71,795 | 74,873 |
| `test_techniques` | 26,285 | 30,163 |
| `test_scripts`, real data | none differ | none differ (not counted) |
| `test_scripts`, synthetic | 189 | 190 |

- **Ported**, a module per C++ file:
  - `commands/misc/songs.py`: song (the ocarina's four tunes and the
    Teleportation Melody's eight destinations), and `handle_songs`, now
    in the heartbeat; `grouped_with`.
  - `commands/misc/crafting.py`: restring, fish (cast, hook, apply,
    stop) and `fish_update`, extract and combine (ink), runic (the seven
    runes), resize, bury (dig), silk (weave and bundle), cook (the 17
    dishes), feed, spoil.
  - `commands/misc/techniques.py`: spiritcontrol, tailhide, nogrow,
    multiform, moondust, shell, liquefy, lifeforce, defend, scry,
    ashcloud, healglow, metamorph, shimmer, channel, hydromancy, kanso,
    hayasa, ensnare, adrenaline, fireshield, warppool, obstruct, dimizu,
    beacon; `ash_burn`, `handle_multi_merge`.
- **Around them:**
  - `extract_char_final` now lets followers go (`die_follower`) and
    merges multiforms back (`handle_multi_merge`), as the C++ does; both
    used to raise.
  - `getPercentOfMaxKI`, `gainBaseAllPercent`.
- `fish_update` and `ash_burn` are ported, but the heartbeat calls them
  from the same beat as `base_update`, which stays in P6 with the rest of
  the per-player upkeep.
- **Still raising:**
  - restringing (the custom object editor, P6);
  - feeding a senzu (its spell, P5h);
  - what fighting does on the way (P5h): liquefy's explosion, being swept
    away by a flood (`hurt`), the gains of a kill.

*Then:* P5g's first part is done: `commands/wizard/` but `info.cpp`.
**No case differs in any driver:**

| Driver | Same, after P5f | Same, now |
|---|---|---|
| `test_commands` | 74,873 | 79,850 |
| `test_techniques` | 30,163 | 32,387 |
| `test_scripts`, real data | none differ | none differ (not counted) |
| `test_scripts`, synthetic | 190 | 191 |

- **Ported**, a module per C++ file:
  - `commands/wizard/comm.py`: news, newsedit, echo (emote, smote), send,
    syslog, gecho, ginfo, poofset, wiznet.
  - `commands/wizard/server.py`: lag, shutdown, copyover (its timer and
    notices; `net/copyover.py` has `game_info`), dc, wizlock, saveall,
    wizupdate.
  - `commands/wizard/world.py`: transobj, recall, at, goto, trans,
    teleport, snoop (`snoop_check`), switch, return, load, purge, force,
    zreset, peace, raise, zpurge.
  - `commands/wizard/players.py`: approve, reward, permission, interest,
    hell (lockout), advance, handout, restore, invis, wizutil (reroll,
    pardon, notitle, squelch, freeze, thaw, unaffect), set (its 89
    fields), chown.
- **Around them:** `restore`, `restore_by` and their parts (limbs and
  tail, status, life force), `resurrect`, `sensei_start_room`,
  `find_zone`; `gain_exp_regardless`; `sensei_exists`, `sensei_name`,
  `sensei_find`, `race_find`.
- **Caught by the drivers:** `set <player> idnum` with a value past an
  int: the C++ setter takes an `int32_t`, so the value wraps. The
  generated accessors narrow only int8, uint8, int16, uint16 and float32
  (by design), so the port wraps it where `do_set` calls the setter.
- **The C++ crashes** in 36 cases of `switch`, `purge` and `dc` (SIGSEGV);
  the harness counts those Python runs as "known". Each command rewires
  a descriptor (switching bodies, cutting a purged player's link, closing
  a connection), and the C++ test harness tearing such a case down is the
  likely cause. Python runs them to the end.
- **Still raising:**
  - running a copyover and saving the world's OLC files (`saveall`),
    writing news (the text editor): P6;
  - advancing a player, which gains them levels (P5i).
- **Next in P5g:** `info.cpp`: stat (and the DG script stats), vstat,
  varstat, show, plist, zcheck, checkload, finddoor, vnum, date, last,
  findkey, spells, audit.

*Then:* P5g is done: the last of it, `info.cpp`. **No case differs in any
driver:**

| Driver | Same, after part 1 | Same, now |
|---|---|---|
| `test_commands` | 79,850 | 81,427 |
| `test_techniques` | 32,387 | 33,055 |
| `test_scripts`, real data | none differ | none differ (not counted) |
| `test_scripts`, synthetic | 191 | 191 |

- **Ported:** `commands/wizard/info.py`: finddoor, vnum, stat (room, mob,
  player, file, object, zone, and anything by name), varstat, vstat,
  date (and uptime), last, show (its 17 fields), plist, zcheck,
  checkload, findkey, spells, audit.
- **Around it:**
  - the DG script stats (`do_sstat_room`, `_object`, `_character`,
    `find_uid_name`, `trig_type_names`) in `dg/dg_wizcmd.py`;
  - `print_zone`, in a new `olc/oasis_list.py` (the list commands come
    with OLC, P6);
  - the listings `vnum` and `show` print: `vnum_mobile`, `vnum_object`,
    `vnum_material`, `vnum_weapontype`, `vnum_armortype`,
    `sprintuniques`, `assemblyListToChar`, `hcontrol_list_houses`,
    `Crash_listrent`;
  - `real_time_passed`, `obj_get_spec`, `class_desc_str`.
- The trait names stat prints come from chargen, which is P6, so
  `info.py` keeps its own copy of the 52 names, in the same order.
- **Quirks kept:**
  - zcheck's money limit reads the last mob it checked (the C++ macro
    names `mob`), so a zone with money but no mobs crashes the C++, and
    the port raises;
  - zcheck's flag checks read one flag where several were meant (noted
    in the C++);
  - a room's "illegal bits" line doesn't set the "send now" flag, so it
    waits to be printed with the next room that has a problem.
- **Next:** P5h: fighting, spells, mobact.

*Then:* P5h's first two parts are done: `fight.cpp` and `combat.cpp`, the
machinery every attack runs on. The attack commands themselves come next,
so the techniques driver's pending cases (about 275,000, all attacks)
barely move yet. **No case differs in any driver:**

| Driver | Same, after P5g | Same, now |
|---|---|---|
| `test_commands` | 81,427 | 104,767 |
| `test_techniques` | 33,055 | 34,673 |
| `test_scripts`, real data | none differ | none differ (not counted) |
| `test_scripts`, synthetic | 191 | 194 |

- **Ported:**
  - `systems/fight.py`, the rest of `fight.cpp`: `set_fighting`,
    `appear`, the violence round (`fight_stack`) and what a mob does in it
    (`mob_attack`), the corpses, `raw_kill`, `die`, `group_gain`,
    `solo_gain`, `impact_sound`, `mutant_limb_regen`.
  - `systems/combat.py`, all of `combat.cpp`: `hurt`, `damtype`, the
    defenses (parry, block, dodge, `handle_defense`), `dodge_ki`,
    `parry_ki`, combos, `handle_cooldown`, `handle_multihit`,
    `combine_attacks`, the limb and equipment damage, the spar and saiyan
    gains, `handle_spiral`, the death messages, and the heartbeat's
    `huge_update` and `homing_update`.
  - `systems/techniques.py` (`techniques.cpp`): zanzoken, position,
    charge, targeting, burns, scenery, fire shields, absorbing.
  - Around them: `check_points`, `pcost`, `calcGravCost`, `ghostify`,
    `teleport_to`, `roll_pursue`, `sense_memory_write`,
    `handle_evolution`, `handle_speed`, `each_fighting`,
    `object_list_new_owner`, `send_to_worlds`, and `remember` (in a new
    `systems/mobact.py`).
- **Every stub that raised for fighting now calls the real thing:**
  starting a fight, dying, a kill's gains, pursuit, `char_from_room` and
  `char_to_room` of a fighter, extracting during a fight, a script's
  damage killing, liquefy, hydromancy's flood, a hold's struggle.
- **Out-parameters:** the C++ functions that fill ints through pointers
  give them back as a tuple: `handle_defense` returns (pry, blk, dge),
  and `tech_handle_posmodifier`, `tech_handle_charge` and
  `tech_handle_targeting` likewise.
- **Long doubles:** `calc_critical` returns a float, and the damage it
  multiplies goes through `long_double_times`, as the C++'s
  `int64_t *= long double` does. A share of the charge is
  `long_double_div`, rounded to a double.
- **Caught by the drivers:** a technique case ("leave by Icor, dragging
  the dummy") differed once set_fighting let it run. In a shard, player
  files persist from case to case. The instant transmission scenes call
  `sense_memory_write` in their setup, so later cases in the C++ find
  Icor's sense of the victim; Python had no `sense_memory_write`, so
  those scenes went pending and the later case missed the line. Porting
  it fixed both. The bisection that found it needed the C++ driver to run
  several commands at once: `dbat_test_techniques` now takes a list,
  `instant,leave` (test tooling only).
- **Quirks kept:** among many noted in the code:
  - `hurt_limb` always removes the left arm, and the right arm checks one
    flag but clears another;
  - `cut_limb` sets a lost right arm or leg's condition to 100;
  - `calcGravCost` squares the gravity with `^` (a xor);
  - `char_is_weighted` compares a value with itself, so it is never true;
  - the gravity thresholds are cut to 16 bits;
  - `pcost` keeps the stamina in an int.
- **Next in P5h:** the attack commands (`act.attack.cpp` and the
  `offense` directory: the strike, ki and area attack engines and their
  tables); then magic, spells and `mobact`.

*Then:* P5h's third part is done: the attacks. **No case differs in any
driver:**

| Driver | Same, after part 2 | Same, now |
|---|---|---|
| `test_commands` | 104,767 | 114,115 |
| `test_techniques` | 34,673 | 308,659 |
| `test_scripts`, real data | none differ | none differ (not counted) |
| `test_scripts`, synthetic | 194 | 194 |

The techniques driver is nearly done: 625 cases are pending, none on an
attack (postmasters, auctions, extra descriptions and other P5i pieces,
and P6's editor and sockets).

- **Ported:**
  - `commands/offense/`, the engines: `strike.py` (`perform_strike`),
    `ki_attack.py` (`perform_ki_attack`), `area.py`
    (`perform_area_attack`), each attack a frozen dataclass of messages
    and hooks, as the C++'s `strike_attack`, `ki_attack` and
    `area_attack` are.
  - Their tables and hooks: `melee.py`, `melee_special.py`, `slashes.py`,
    `beams.py`, `special_beams.py`, `kiballs.py`, `kiblasts.py`,
    `barrages.py`; weapon attacks (`attack.py`) and charge, powerup,
    rescue, assist, kill and flee (`general.py`).
  - `commands/act_attack.py` (`act.attack.cpp`): the attacks it defines
    with the engines, the beasts' attacks, light grenade, energize,
    combine, throw, self destruct, spiral.
  - Around them: `physical_cost`, `can_grav`, `chance_to_hit`,
    `setStatusKnockedOut`, `char_is_mechanical`, `obj_extra_toggle`, and
    combat's `handle_defender` and `handle_disarm`.
- **How:** the tables were converted from the C++'s designated
  initializers by a script; the hooks and the commands written by hand or
  checked line by line against the C++. A second script checked that
  every string of each C++ file is in its Python module (it is, for all
  eleven). Hooks that take an int by reference (`steady`, `defend`) give
  the new value back.
- **Caught by the drivers:** koteiru aimed at an object crashed, in its
  hook run after paying, which also runs for objects: it read the victim
  before seeing that there was none (the C++ checks first). Water razor's
  hook had the same fault. 432 cases, all fixed.
- **Quirks kept** (noted in the code): light grenade's "DGE" line left
  from debugging; a gun in the off hand alone is free; combine looks the
  attack up by the first name in it, so two-word attacks are never
  found; self destruct dies before its flags are cleared; flee reads the
  skill of whoever the fleer absorbs when someone absorbs the fleer.
- **Next in P5h:** magic, spells and `mobact`.

*Then:* P5h's fourth and last part is done: magic and what mobs do on
their own. **No case differs in any driver:**

| Driver | Same, after part 3 | Same, now |
|---|---|---|
| `test_commands` | 114,115 | 114,115 |
| `test_techniques` | 308,659 | 308,707 |
| `test_scripts`, real data | none differ | none differ (not counted) |
| `test_scripts`, synthetic | 194 | 208 |

The 48 techniques cases and 14 synthetic ones that waited on a spell's
affects or a magic item now pass. No case is pending on P5h any more.

- **Ported:**
  - `systems/magic.py` (`magic.cpp`): `affect_update()` and every
    routine `call_magic()` runs (`mag_affects()`, `mag_points()`,
    `mag_unaffects()`, `mag_alter_objs()`, `mag_groups()`,
    `mag_areas()`, `mag_creations()`, `mag_affectsv()` and the rest).
  - `systems/spells.py` (`spells.cpp`): the eleven manual spells (charm,
    summon, teleport, portal, identify, abundant step and the rest);
    `call_magic()` now runs them in place of raising.
  - `systems/spell_parser.py`: `mag_objectmagic()` (staffs, wands,
    scrolls, potions), which `use`, `quaff`, `recite` and feeding a
    senzu bean now reach; `spell_has_routine()`.
  - `systems/mobact.py` (`mobact.cpp`): `mobile_activity()` (scavenging,
    wandering, aggression, memory, helpers, the shopkeepers' daily purge,
    kabito pickpockets), the taunts, `clearMemory()`.
  - Around them: `npc_steal()`, `char_can_get_obj()`, `char_get_ki()`
    (always 0, as the C++'s is).
- **Not yet called:** `affect_update()` and `mobile_activity()` run from
  the heartbeat, which is P6's; until then nothing calls them, and no
  driver reaches them.
- **How:** drafted by `cpp2py.py` and finished by hand. The taunts' five
  switches became tables indexed by the same die, so the rolls are
  unchanged; the two "Be helpful" blocks the C++ disables with a leading
  `false` are left out, as they never run or roll. Every string of each
  C++ file is in its module, apart from those blocks and `"{}"` formats.
- **Quirks kept** (noted in the code): `mag_points()` works out the
  healing and never gives it; `mag_affectsv()` works out its affects and
  gives only the messages; portal gives the first portal a unique id
  twice and the second none; an aggressive animal's flying check asks
  whether it is humanoid, so never passes; `npc_steal()` returns at once
  for an NPC thief, so kabito mobs roll to steal and never do.
- **Next:** P5i, the rest: about 40 commands (vehicles, tracking and
  radar, the script and building wizard commands, the OLC editors' entry
  points, bans, houses, aliases) and the postmaster, the bank and extra
  descriptions.

*Then:* P5i's first part is done: the pieces that weren't commands. **No
case differs in any driver, and the scripts driver has none pending:**

| Driver | Same, after P5h | Same, now |
|---|---|---|
| `test_commands` | 114,115 | 114,131 |
| `test_techniques` | 308,707 | 309,207 |
| `test_scripts`, real data | none differ | none differ (not counted) |
| `test_scripts`, synthetic | 208 (6 pending) | 214 (none pending) |

Every case still pending in the techniques driver waits on P6 (sockets,
the text editor, restringing). The commands driver's pending cases are
the commands of P5i's next two parts, and P6's.

- **Ported:**
  - Levelling: `gain_level()` and `gain_exp_regardless()` call
    `advance_level()` (already ported with chargen).
  - Mudmail (`db/mail.py`, from `mail.cpp`): storing and reading letters
    and the postmaster. Writing a letter opens the text editor, which
    still raises for P6.
  - The other special procedures: dump, pet shops, auction, healing
    tanks, the augmenter, gravity generators, banks (and
    `num_players_in_room()`, `check_mob_in_room()`). The gravity
    generator's sixteen near-identical branches became a table;
    `rIntro()` and `get_char_room()` came with them.
  - Small pieces the scenes call: the extra description slots,
    `char_adm_set()`, `zone_set_flag()`, `pindex_set_flag()`,
    `desc_set_connected()`, `char_get_player_specials()`.
  - `copyover_check()`, the timed copyover's countdown (the copyover
    itself is P6's); act()'s spotting of a sneaking actor; extracting a
    trigger that is waiting; `mkill`'s attack; the script fields
    `%hitp%`, `%mana%`, `%move%` with an argument, `%skill%`,
    `%skillset%` and `%tnl%`.
- **A harness bug, found and fixed:** the Python scene interpreter
  converted a list argument into a new list, so a setup adding an extra
  description to a room or object added it to a copy. The C++ passes the
  list itself. 116 cases differed until the harness passed a list that
  needs no conversion as itself.
- **Quirks kept:** a bank wire to an offline player leaves the loaded
  character unfreed when the account has no user; removing a guest from
  a full house guest list reads past the list's end (noted in the code;
  the slot read is never used).
- **Next in P5i:** the wizard and OLC commands (the editors' entry
  points up to where an editor opens, which is P7's), then tracking,
  radar and vehicles.

*Then:* P5i's second part is done: the wizard and OLC commands. **No case
differs in any driver:**

| Driver | Same, after part 1 | Same, now |
|---|---|---|
| `test_commands` | 114,131 | 119,614 |
| `test_techniques` | 309,207 | 309,211 |
| `test_scripts`, synthetic | 214 | 214 |

Of the commands driver's 1,666 pending cases, 798 are the third part's
commands (track, radar, sradar, drive, warp); the rest wait on P6 (the
text editor, extracting a connected character) or P7 (an OLC editor).

- **Ported:**
  - `olc/oasis.py`: `do_oasis` and every editor's command: redit, oedit,
    iedit, medit, zedit, sedit, gedit, hedit, hsedit, aedit, trigedit,
    cedit, assedit, tedit; with astat, hindex, helpcheck. Each does its
    own checks and its saving; where the C++ opens an editor's session,
    a placeholder session is opened, a refusal after it takes it away
    again (as the C++ does), and going on to edit raises for P7.
    `zedit new` (making a zone's files) raises for P7 too.
  - The list commands (rlist, olist, mlist, tlist, slist, glist, zlist)
    and links; dig and rcopy (digging to a room that doesn't exist yet
    needs redit, P7); `save_all()`, so saveall and show_save_list work.
  - dg's vdelete, tstat (with the live instances and where each run is)
    and tcheck; ban and unban; disable; skillset; reboot; alias, and
    alias expansion in the game loop; house and hcontrol.
- **Caught by the drivers:** helpcheck treated a help entry found at
  index 0 as none found (the C++ tests an optional); the test world's
  help table has one entry, so every case differed. Fixed.
- **Harness:** `DBAT_MAX_REPORTED` sets how many differing cases each
  shard reports (50 by default).
- **Quirks kept** (noted in the code): iedit with no argument says so
  and searches all the same; after "save", redit, zedit and hsedit read
  the zone's number as a room's when checking who else edits it; gedit
  save finds the zone holding the number, not the zone of that number;
  hedit's refusal of two named builders can never apply; a full
  hsedit house list leaves the session behind.
- **Next in P5i:** tracking, radar and vehicles.

*Then:* P5i's third and last part is done, and with it **P5: every
command is ported, and no case in any driver is pending on P5.**

| Driver | Same, after part 2 | Same, now |
|---|---|---|
| `test_commands` | 119,614 | 120,412 |
| `test_techniques` | 309,211 | 309,211 |
| `test_scripts`, synthetic | 214 | 214 |

None differs. What is still pending waits on P6 (sockets, the text
editor, the menus, extracting a connected character) or P7 (the OLC
editors).

- **Ported:** track (sensing, scanning the planet), the dragon radar,
  the ship radar (sradar), piloting (drive: into and out of other ships,
  the directions, landing, launching, marker buoys) and shipwarp.
- **Tables from the C++:** the landing places (75, in eleven orbits, ten
  with a random spread) and the landing pads (39) were generated from
  the C++ by a script and checked against it; sradar's planets, warp's
  destinations, the drive directions, the launch orbits and track's
  planets are tables too. The power comparisons track repeats three
  times are one function; it compares an `int64_t` with a `double` as
  C does, through `float()`.
- **The last P5 stubs in code no driver reaches:** extracting a
  character takes their charmed followers in the room with them;
  `snoop_check()`; a Hoshijin's star phase changing; arena watchers in
  `send_to_room()`. Two stubs that are the text editor were relabelled
  P6.
- **Quirks kept** (noted in the code): Aether's landing list is shown
  twice; the death phase takes the star bonus away but leaves the phase
  as it was; an alignment of exactly 200, -200, 50 or -50 senses
  nothing; shipwarp asks whether room 0 or 1 is in space rather than the
  ship's room.
- **Next:** P6, networking and the main loop.


**P6: network, nanny, chargen, accounts, main loop, pulses.**

- **The main loop** (`[DECIDED]`, 2026-11-28): Step 1 ports the C++'s
  synchronous poll loop as it is, with `select.poll`, one pass a pulse
  ("do whatever's easiest as long as it works"). The asyncio
  design in §6.2 is Step 2's, once parity no longer ties the loop's
  order to the C++'s.
- **A new driver, the login twin** (`harness/login.py`, the twin of
  `test_login`): 210 journeys through connecting, the account and
  character menus, creation, entering the game and leaving it, with
  the network's own doings (raw bytes, flooding, stalls, EOF, a small
  send buffer). Each journey gets its own copy of the test world.
- **Ported, part 1 (sockets):** `net/platform.py` (listening, accepting,
  sending, receiving, polling, the descriptor limit, as
  `platform_posix.cpp`); new descriptors and the greeting; reading,
  cleaning and substituting input; writing output; `close_socket()`;
  the idle checks; the prompt.
- **Part 2 (the menus and accounts):** all of `nanny.cpp`: the account
  and character menus, the duplicate check, name checks, slots,
  entering the game; account creation, reading, deletion and locking.
- **Part 3 (creation):** `net/chargen.py`, all of `chargen.cpp`: race,
  looks, sensei, the ten questions, alignment, skills, genomes and the
  traits. The trait list is one table (52 traits, with what bars each);
  the questions and the order of the steps are tables too. Creation's
  stat points (`olc/statedit.cpp`) are a session in `d.olc`, and
  `close_socket()` leaves it as `leave_olc()` does.
- **Part 4 (the heartbeat and the text editor):** `base_update` and
  `fish_update`; `point_update` (regeneration, flags, idling, limbs,
  hazards, corpses, ice, portals, object timers); `zone_update`,
  `broken_update`, the toplist's writing; extracting a character who
  has a descriptor; the text editor (`string_add`, all of
  `improved-edit.cpp`), wired into mail, boards, notes, news and the
  menu's description. Where the C++ editor holds a `std::string *`, the
  Python holds a `text_slot` (an object and an attribute), and the
  boards compare slots where the C++ compares pointers.
- **Floating point:** `barrier_shed()` multiplies in a `long double`
  (`long_double_times`); C's `double`-by-zero division gives infinity or
  NaN in the KI and ST percentages rather than an error.
- **Quirks kept** (noted in the code): the trait exchange counts
  negatives from index 14 and only those taken as 2; Late Sleeper names
  itself twice; a second Innate Telepathy mutation gives nothing; an
  absorbing android stops by "fighting" itself, so neither fights;
  `demon_refill_lf()` refills the character, not the demon; full
  stardust armour needs 26 pieces, more than anyone can wear;
  `heal_limb()` shows the right arm's condition for every broken limb,
  and the left leg "as fully recovered"; format_text's planted `\0`s
  are kept, so an empty line before the range is skipped and the next
  written twice; the editor's size checks wrap around as `size_t`.

| Driver | Same, end of P5 | Same, now |
|---|---|---|
| `test_commands` | 120,412 | 120,796 |
| `test_techniques` | 309,211 | 309,245 |
| `test_scripts`, synthetic | 214 | 214 |
| `test_login` (new) | — | 210 of 210 |

None differs. Still pending on P6: restringing and custom orders (12
cases). Everything else pending waits on P7's OLC editors. The cases
the C++ crashes on went up (commands 20 to 36, techniques 26 to 34):
these used to stop at a P6 stub before reaching the crash.

*Then:* the rest of P6, and with it **P6 is done**: both of its "done
when"s hold.

| Driver | Same, after part 4 | Same, now |
|---|---|---|
| `test_commands` | 120,796 | 120,796 |
| `test_techniques` | 309,245 | 309,258 |
| `test_scripts`, synthetic | 214 | 214 |
| `test_login` | 210 of 210 | 210 of 210 |
| `test_bot` (new twin) | — | 533 of 1,014 |

None differs. Every case still pending, in every driver, waits on P7
(the OLC editors, copyover, tedit's file editor, buildwalk).

- **The bot twin** (`harness/bot.py`, the twin of `test_bot --replay`):
  `python -m dbat.harness.bot --make DIR CPP_TEST_BOT FIRST SEEDS STEPS
  SHARDS` has the C++ bot play seeds and replays each journal with the
  C++ for the transcript (the corpus journals too); `python -m
  dbat.harness.bot DIR` replays them here. A record is the audit's
  problems and the fingerprint: FNV-1a over every byte the connections
  were sent, the socket clients' bytes as read and the test
  connections' output as encoded. The 1,014 journals are 200 seeds of
  200 steps, 400 of 40 and 400 of 15, and the corpus's 14. The longer
  ones nearly all reach OLC (each batch of bots has an Implementor), so
  the short ones are what cover P6.
- **Restart left out:** a journal's `restart` (save everything, reboot,
  compare the files) is left out of the journals the twin replays, as
  it can change the fingerprint (it does in 3 of the first 20 seeds).
  The save-and-reboot round trip is its own check, done after P7 (see
  the end of P7).
- **Ported:** the hourly beat (`weather_and_time`: the hour, the sun and
  the moon, Oozaru, the star's phases for everyone, gardens, the
  weather), `check_time_triggers` and `affect_update` now running in it;
  the autosave (`Crash_save_all`, `House_save_all`); the equipment
  order menus (`olc/obj_edit.py`: custom equipment and restringing, on
  `d.pobj`, with context help first as the editors have); `context_help`
  for a topic (an editor's own context is P7); `customWrite`.
- **Quirks kept** (noted in the code): the short description's limit
  is 150 but says 200; an empty answer in the restring menu shows the
  custom menu; a custom order's quit question ignores anything but y
  or n without asking again.
- **Next:** P7, OLC and copyover.

**P7 plan** (`[DECIDED]`, 2026-11-28): done when the `test_olc` transcripts match.
In parts, each checked against every driver:

1. The twin of `test_olc` (`harness/olc.py`), the session framework,
   the shared submenus (extra descriptions, scripts), and redit with
   dig and buildwalk.
2. oedit and iedit, then medit.
3. zedit (with `zedit new`), sedit, gedit.
4. hedit, hsedit, aedit, cedit, assedit, trigedit (dg_olc and the
   script text editor), tedit's text file editor.
5. Copyover.

*Part 1:*

- **The OLC twin** (`harness/olc.py`, the twin of `test_olc`): 291
  journeys from `tests/scenes/olc.grid`. Each is a builder typing into
  the editors, with a watcher who sees the log and sometimes a second
  builder; the record has what each was sent, the connection's state,
  and every file the journey changed. The C++ points a case's stdout
  and stderr at one file, stdout buffered in blocks of 4096 bytes; the
  twin puts what the game prints to stderr where the C++ file has it,
  where the last full block of stdout ended (sometimes mid-word).
- **The session framework** (`olc/session.py`): `olc_session` (parse,
  text_done, help_context, log_leaving), `open_session`,
  `begin_editing`, `leave_olc`, `olc_parse`, `yes_or_no`. nanny sends
  the editors' states to the session, with context help first;
  `close_socket()`, the text editor and context help use it; creation's
  stat points are a session.
- **Ported:** the extra descriptions submenu (`olc/extra_desc.py`), the
  script editor (`olc/script_editor.py`), the room editor
  (`olc/redit.py`), `add_room` and `delete_room` (`olc/genwld.py`),
  `update_space`, `olc_list_columns`, dig to a new room and buildwalk,
  and the OLC limits. A room in the editor is a copy as C++ copies one:
  its exits, extra descriptions, flags and lists copied, its zone and
  script shared.
- **Caught:** astat printed a str through `{:c}`.

| Driver | Same, end of P6 | Same, now |
|---|---|---|
| `test_commands` | 120,796 | 120,836 |
| `test_techniques` | 309,258 | 309,258 |
| `test_scripts`, synthetic | 214 | 214 |
| `test_login` | 210 of 210 | 210 of 210 |
| `test_bot` | 533 of 1,014 | 583 of 1,014 |
| `test_olc` (new twin) | — | 76 of 291 (41 with the framework alone) |

None differs; everything pending waits on the other editors or copyover.

*Part 2:* oedit, iedit and medit.

- **Ported:** the object editor (`olc/oedit.py`: the values by item
  type as tables of questions and ranges, the applies, the spellbook;
  iedit's commit onto the object in the game), `add_object`,
  `delete_object` and `copy_object` (`olc/genobj.py`), the mob editor
  (`olc/medit.py`), `add_mobile`, `delete_mobile`, `copy_mobile` and
  `free_mobile` (`olc/genmob.py`), `find_feat_num`, `attack_hit_text`.
  Copies use `obj_assign`/`char_assign`, which copy as C++ does.
- **Sessions:** `olc_session.release()` stands for the C++ destructor
  (medit frees its mobile there); `open_session` and `leave_olc` call
  it.
- **Quirks kept** (noted in the code): a text left empty in oedit
  can't be given one; the extra descriptions menu always says "Set.";
  the perm and aff flag menus' last number toggles bit 79; medit's aff
  flags clear only `tamed`; medit's class choice is ignored; medit's
  script editor and delete only take numbers; iedit's quit doesn't log
  the leaving; iedit can delete the prototype.

| Driver | Same, after part 1 | Same, now |
|---|---|---|
| `test_commands` | 120,836 | 120,880 |
| `test_techniques` | 309,258 | 309,258 |
| `test_scripts`, synthetic | 214 | 214 |
| `test_login` | 210 of 210 | 210 of 210 |
| `test_bot` | 583 of 1,014 | 648 of 1,014 |
| `test_olc` | 76 of 291 | 194 of 291 |

None differs.

*Part 3:* zedit (with `zedit new`), sedit, gedit.

- **Ported:** the zone editor (`olc/zedit.py`: a reset command's
  arguments as a table of kinds and steps; saving the room's commands
  back into the zone; the range check that refuses to strand a room,
  mob, object, trigger, shop or guild), `zedit new`
  (`create_new_zone()`: the zone's world files and index entries), the
  zone command list helpers (`olc/genzon.py`), the shop editor
  (`olc/sedit.py`), the guild editor (`olc/gedit.py`), and `add_shop`,
  `add_guild`, `find_shop`, `find_guild`, `set_npc_message`
  (`olc/genshp.py`, `olc/gengld.py`).
- **Quirks kept** (noted in the code): a refused command letter is kept
  in the command; door and wear arguments take one past the last; a
  command skipped on saving still keeps its place among the room's;
  the guild's no-train menu can't choose the last flag; any skill or
  feat number toggles one, listed or not; the guild master can't be
  set to none; the feats list has no context help.

| Driver | Same, after part 2 | Same, now |
|---|---|---|
| `test_commands` | 120,880 | 120,928 |
| `test_techniques` | 309,258 | 309,258 |
| `test_scripts`, synthetic | 214 | 214 |
| `test_login` | 210 of 210 | 210 of 210 |
| `test_bot` | 648 of 1,014 | 841 of 1,014 |
| `test_olc` | 194 of 291 | 234 of 291 |

None differs.

*Part 4:* the remaining editors, and with them **every `test_olc` journey
matches** (P7's "done when"; copyover, part 5, is left).

- **Ported:** the configuration editor (`olc/cedit.py`, on the options
  table P2 brought; installed in place with `assign()`), the trigger
  editor and script formatting (`dg/dg_olc.py`), the house editor
  (`olc/hsedit.py`), the social editor (`olc/aedit.py`), the help
  editor (`olc/hedit.py`, whose session holds `g.HEDITS` until
  `release()`), the assembly editor (`olc/assedit.py`), and tedit's
  text file editor (`olc/tedit.py`). `report_compile_errors()` now
  tells trigedit's builder too. The placeholder sessions are gone.
- **Quirks kept** (noted in the code): copying a trigger copies its
  index; a trigger's intended type takes any number; hsedit's delete
  clears `bfs_mark` (the flags meant, or-ed as bits); hsedit's owner
  menu quits only on 'Q'; a cleared guest list shows the main menu
  after its own; aedit's name key is only 'n'; hedit looks only at the
  next entry for another match; an assembly's type menu ignores an out
  of range number without asking again.

| Driver | Same, after part 3 | Same, now |
|---|---|---|
| `test_commands` | 120,928 | 121,260 of 121,260 |
| `test_techniques` | 309,258 | 309,258 of 309,258 |
| `test_scripts`, synthetic | 214 | 214 of 214 |
| `test_login` | 210 of 210 | 210 of 210 |
| `test_bot` | 841 of 1,014 | 1,014 of 1,014 |
| `test_olc` | 234 of 291 | 291 of 291 |

**Nothing is pending in any driver, and nothing differs.** (The cases the
C++ itself crashes on, 36 in commands and 34 in techniques, stay known
differences.) What's left of P7 is copyover, which no driver reaches.

*Part 5:* copyover and the server itself, and with them **P7 is done**.

- **The server** (`net/server.py`, `python -m dbat`): the command line
  (`main.cpp`'s options), `init_game()`, the game loop (one synchronous
  `select.poll` a pass, as decided), the surface map, the signals
  (SIGHUP/SIGINT/SIGTERM shut down cleanly, SIGUSR1 rereads the
  wizlists, SIGUSR2 unbans) and the deadlock timer (`ITIMER_VIRTUAL`,
  180 seconds). Python retries a `poll()` a signal interrupts, so a
  signal also writes to a wakeup pipe (`signal.set_wakeup_fd`), which
  the loop's sleep with no connections polls, waking as the C++'s
  `poll()` woke with EINTR. `setup_log()` points stderr at the log file.
- **Copyover** (`net/copyover.py`): the copyover file, saving
  everyone, the exec (the interpreter again, `-m dbat -C<listener>` and
  the original arguments), and bringing the players back. Python makes
  its descriptors close on exec, so the listener and the players'
  sockets are made inheritable just before it.
- **A new check, the live server** (`harness/live.py`, `python -m
  dbat.harness.live`): the real server on a scratch copy of the
  fixture world (never the live data), a client over a socket logging
  in and playing, a copyover that keeps its connection, playing on
  after it, and SIGTERM for a clean shutdown. No driver reaches these.
- **The last stubs:** a wear trigger refusing a mob's equipment at a
  reset (the object goes to the mob's inventory), autowiz (run as the
  C++ runs it), and `mob_flag.isnpc` on a player (quirk: it writes
  `player_flag.dontset`). Every command function in the table has its
  port; the only `NotImplementedError`s left are the old binary mail
  and house files, which the C++ converts first.

| Check | Same |
|---|---|
| `test_commands` | 121,260 of 121,260 |
| `test_techniques` | 309,258 of 309,258 |
| `test_scripts`, synthetic | 214 of 214 |
| `test_login` | 210 of 210 |
| `test_bot` | 1,014 of 1,014 |
| `test_olc` | 291 of 291 |
| live server (new) | ok: boot, login, copyover, play on, SIGTERM |

*After P7:* the save-and-reboot round trip (P6's last `[TODO]`).

- **The check** (`harness/bot.py`): rather than port all of
  `test_bot`'s restart, Python compares the files it saves with the
  C++'s. `--make` now also replays each seed journal with its `restart`
  under `TH_KEEP` and keeps the C++'s `../first` in `DIR/first/<name>`.
  At the end of a journal Python does what `restart_and_compare()` does
  up to that copy: save everything, stop, copy to `../first`, boot
  again from it, take the players the boot cleaned out (too old) out of
  the copy, save every player again, bring each back into the game (so
  what they carry is saved) and put those object files in the copy.
  Then each file in the copy is compared with the C++'s, leaving out
  backups, the log, the clock, `User:` lines and an object file's
  saved-at line, as `test_bot`'s own diff does. A file that differs,
  or that only one side has, is a difference in the case's record.
- **A trap on the way:** the C++'s kept copy holds the object files
  from *after* the reboot (`return_all_players()`), not the first
  save, so Python has to go through the reload too. Python then came
  out the same, quirks included (the reloaded item 17 gains `glow`,
  as in the C++).
- **The check catches differences:** a line planted in a C++ copy's
  player index, and a flag changed in one of its object files, each
  show up as a difference.
- **Restart and fingerprints:** a restart changes the fingerprint in 3
  of the first 20 seeds, so the fingerprints are still compared on
  the journals without it, and the saves separately.

| Check | Same |
|---|---|
| `test_bot`, with the saves (new) | 1,014 of 1,014 (1,000 with a save; the corpus's 14 have no restart) |

- **Next:** P8: a trial run on a copy of the real data, then the
  switch.

**P8, part 1** (*2026-11-29*): the trial on a copy of the real data
(the scratch copy taken 2026-11-27; the switch needs a fresh one). The
live `data/` was never touched.

- **Boot and shutdown match the C++.** Both servers, each on its own
  copy, booted the real world and stopped on SIGTERM. The logs are the
  same line for line, apart from the port (552 SYSERR lines each, the
  same ones), and the files left afterwards are byte-identical apart
  from `etc/time`, the wall clock. That includes what the boot itself
  changes: the boards it rewrites, `hcontrol.bak`, and the old players
  it cleans out.
- **The real-data DgScripts set:** 1,831 the same, 0 pending, 0
  different (it hadn't been counted since P5f).
- **The live check on the real data** (`python -m dbat.harness.live
  --world DIR`): boot, login, copyover, play on, SIGTERM, all ok. The
  check needed three fixes to run there, none in the game:
  - the real data's `misc/xnames` bans any name with "test", so the
    account is now Probe;
  - the setup's clock is now the real one, or the server's boot
    cleaned Builder out as too old;
  - Builder is saved as an implementor before the world is copied (on
    the fixture he was one anyway, as its first player).
- **Fixed:** the shutdown's "Clearing game world.", "Freeing
  Assemblies." and "Clearing other memory." log lines were missing
  (`game_world_free_contents()` frees memory, which Python doesn't
  need, so only its log lines are kept).
- **Found:**
  - The world directory had to be called `data`: the C++ always reads
    the surface map from `../data/surface.map`. `[DECIDED]` That's
    dumb, so Python now reads `surface.map` from the world directory,
    whatever it is called (a change on purpose; no transcript
    mentions the path).
  - `build-release/bin/dbat`, the binary `autorun.sh` runs, is from
    2026-11-25: nine C++ commits older than the frozen C++ (the vnums
    plan among them), so its struct sizes in the boot log differ. The
    comparisons above use `build/bin/dbat`, which is current.
    `[DECIDED]` Rebuilt (2026-11-29). The new release binary boots the
    real data in 1.0 s, and its log and files match Python's as the
    debug build's do.
- **Speed** (the C++'s debug build; its release build boots in about 1
  second):

  | | C++ | Python |
  |---|---|---|
  | Boot to the game loop (and so a copyover's freeze) | 6.6 s | 17.8 s (22 s before the two speed-ups below) |
  | Memory after the boot | 174 MB | 383 MB |

  Two speed-ups, each giving the same results: `scan_ints()` reads a
  plain number in one regex match (checked against the old code on
  300,000 random inputs, and by the golden fixtures), and a reset's
  room maximum counts the room's contents rather than every object in
  the world (what the C++'s test counts comes to the same). Of the
  boot that's left, the rooms take about 9 seconds and the first
  resets about 6, spread over the whole reader rather than in one
  place.
- **Pulses** on the real world with 10 players in its busiest rooms,
  3,000 pulses (5 minutes): mean 3.7 ms, median 0.36 ms, against a
  budget of 100 ms. But 31 pulses ran over budget:
  - the point update (every 100 seconds, every character in the game,
    mobs too) about 600 ms; much of it is the emulated 80-bit
    `long double` arithmetic;
  - the autosave (every 60 seconds) about 250 ms;
  - the worst, 762 ms, where they fall on the same pulse.
- `[DECIDED]` Good enough to switch for now: what matters is that the
  server works, and copyovers should be rare. Making the slow paths
  faster (the boot's reader, the point update, the autosave) is for
  later.

| Check | Same |
|---|---|
| `test_commands` | 121,260 of 121,260 |
| `test_techniques` | 309,258 of 309,258 |
| `test_scripts`, synthetic | 214 of 214 |
| `test_scripts`, real data | 1,831 of 1,831 |
| `test_login` | 210 of 210 |
| `test_olc` | 291 of 291 |
| `test_bot`, with the saves | 1,014 of 1,014 |
| live server, fixture and real data (new) | ok, both |
| boot and shutdown against the C++, real data (new) | the same logs, the same files |

**P8, part 2: the switch** (`[DECIDED]`)

1. **One switch in `autorun.sh`:** a `SERVER` setting, the C++
   (`build-release/bin/dbat`) unless `.env` says otherwise, with
   `SERVER="py/.venv/bin/python -m dbat"` there to run Python.
   Everything else in the script stays as it is: Python takes the
   same flags (`-q`), boots `data` by default, writes the same
   `../.fastboot`, `../.killscript` and `../pause`, and logs to the
   same stderr. Going back is taking the line out again: the two write
   the same files, so each reads what the other left.
2. **Before it:** a fresh copy of the live data and the trial again on
   it (boot and shutdown against the C++, and the live check with
   `--world`), and `uv sync` so `py/.venv` is there.
3. **The switch itself is Andrew's:** stop the C++ (`shutdown reboot`
   lets `autorun.sh` start the next server after 5 seconds), with the
   `.env` line in place.
4. **After it:** watch the syslog for tracebacks. An uncaught
   exception ends the process as a crash ends the C++ (the port is
   faithful there too), and `autorun.sh` starts it again.

*Done (2026-11-29):*

- `autorun.sh` has the `SERVER` setting. Tried in a scratch root,
  each with its own copy of the world: with `SERVER` set in `.env` it
  ran Python, without it the C++; each logged to `syslog`, stopped
  cleanly on SIGTERM, had its log sorted into `log/`, and
  `.killscript` ended the script.
- The fresh copy of the live data is byte-identical to the one the
  trial used (nothing has changed since 2026-11-27), so the trial's
  results stand for it.
- What's left is Andrew's: `uv sync` in `py/` where the server runs,
  the `SERVER` line in `.env`, and `shutdown reboot`.

### 9.2 Step 2 phases (`[PROPOSED]`, 2026-12-14)

How the port gets from today's single process (one poll loop, flat files,
built-in telnet) to the end state of §4 and §6: a Portal for telnet, a Game
Server with REST and WebSocket (and later WebTransport), and a database. It is
**a sequence of plans, not a rewrite.** Each phase is its own plan, with a
survey, stages and verification, committed stage by stage like those of §8.
The seams the earlier plans left (`GameLoop`, `PulseClock`, `Transport`,
`GameSession`, the `@menu` registry, the storage modules) are where each
phase plugs in.

**Rules for every phase**

- **The simulation stays synchronous and single-threaded.** Network tasks,
  the database and REST handlers never touch the world. They put work on a
  queue that the tick drains, and read only what the tick hands them.
- **No `await` inside the tick.**
  - Saving: the tick turns entities into bytes, and an async task writes them.
  - Loading: an async task fetches before entering the game, and the tick
    adds the result to the world.
  - CPU-heavy work (Argon2 hashing, about 50 ms) runs in a thread executor.
  - **Except accounts** (S5), whose reads and writes are tiny and stay in the
    tick (§8.25).
- **The old path keeps working until the new one matches it,** behind a
  switch or on a second port, and is removed in a later stage.
- **The references stay the safety net.** The drivers call `GameLoop`
  directly, not the network driver, so phases S1–S6 should keep them
  byte-identical.

**Status:** S1 done 2026-12-14 (§8.21); S2 done 2026-12-15 (§8.22);
S3 done 2026-12-15 (§8.23); S4 done 2026-12-15 (§8.24); S5 done 2026-12-16
(§8.25); S6 done 2026-12-16 (§8.26).

**Moved out of S5** (2026-12-15):

- **Character creation over REST** (§5.4) gets a phase of its own, with the
  redesign of §5.2. It has no place in the order yet.
- **Bans** stay in their file until something needs them in the database.

**The phases**

| # | Phase | What changes | Why at this point | How it's checked |
|---|---|---|---|---|
| S1 | asyncio driver | An `AsyncDriver` beside `PollDriver`: `asyncio.start_server` for telnet, a reader task per connection filling the session's input queue, and a tick task calling the same `GameLoop` steps at the pulse rate. `PollDriver` stays as a fallback | Weft, websockets and asyncpg all need an asyncio loop; the queue seam is born here | References byte-identical; the live server and copyover test; the pulse benchmark |
| S2 | Settings and logging | pydantic-settings for each process's settings (ports, TLS, paths, the database URL), apart from the game's cedit config. loguru everywhere, with the standard library's `logging` and `mudlog` routed into it | Small and low-risk, and every later phase needs both | Existing tests; logs compared by eye |
| S3 | The message protocol | The Pydantic models of §6.3 for both directions (a typed line, text with colour codes, the prompt, hello and resume, sequence numbers). A `GameSession`'s output becomes messages, and turning them into telnet bytes moves into the transport | The contract between every later part: designed once, here | Telnet output byte-identical, since the bytes are made later |
| S4 | Weft and FastAPI in the game process | A WebSocket endpoint speaking S3's messages, beside the built-in telnet. At first, login runs as today's text menus carried in messages | Proves the protocol end to end before there's a second process | A Python websockets client that logs in and plays; the login journeys over both telnet and messages |
| S5 | Accounts in SQL | SQLite, through SQLAlchemy and Alembic. An import from `user/*/*.usr` that hashes the plaintext passwords with Argon2. REST for registering, logging in (JWT and play tickets, §6.3) and listing characters. The menus follow the same rules as REST | The Portal needs REST, and accounts are the easy, relational part | Every imported account compared with its file; the login driver unchanged |
| S6 | The Portal | Its own process: uvloop and telnetlib3; login over REST (httpx), and character creation as the text menus a `null` play ticket leads to, until it has its REST endpoints; then a WebSocket to the Server with the client's IP (believed because the Portal is in `trusted_proxies`; there is no service token); colour codes to ANSI. Resume tokens (§6.4) carry players through a Server restart. Runs on a new port beside the old telnet | Everything it needs exists by now | Login and play through the Portal; a Server restart with players on; then copyover and the built-in telnet retire |
| S7 | Stable ids | Persistent ids for rooms, objects and mobs, with vnums kept as aliases (the DG UID idea of 2026-12-13, or its successor) | S8–S10 store entities by id, and rooms that move between zones need ids not tied to vnums | References re-recorded once, every change accounted for |
| S8 | Characters in the database | Player saves (the player file, inventory, equipment) as entity documents (cattrs and orjson) behind the storage seam. Dirty tracking through the setter hooks, flushed periodically. A migration tool from the legacy files | Accounts are there; items get their one owner | Round trips against the legacy loaders; killing the process mid-flush |
| S9 | Content as files in git | Prototypes (zones, rooms, mobs, objects, shops, triggers) as JSON, migrated from the flat files; the OLC writes JSON. The room and zone rework (rooms own their resets; zones can relink rooms) happens here | Needs stable ids; a large but separate piece | Legacy loaded, saved as JSON, loaded again: the same world; the statedump reference |
| S10 | The persistent world | Dropped items, corpses, houses, mob positions as entity rows, restored at boot | The last piece, and the most behaviour to get right | A reboot test: what was where is still there |

**Storage, as planned for S5–S10**

- **Accounts, characters' index and bans:** SQL tables, relational and
  transactional.
- **Every entity** (characters' bodies, what they carry, houses, vehicles,
  items in the world): one owner, as documents in the same database, so one
  transaction can cover a `drop` or a `give`. Columns only for what's queried
  (location, owner, prototype); the rest a versioned JSON document upgraded
  on load.
- **Prototypes:** JSON files in git, for history, review and rollback.
- **Memory is the source of truth;** the database is a checkpoint.

**After S10:** structured messages instead of text (`score` as data), a web
client, and WebTransport over HTTP/3 for mobile clients (QUIC's connection
migration across Wi-Fi and mobile data), always with a WebSocket fallback.
The simulation moves to its own process only if load demands it: the queue
seam makes that a change of transport, and free-threaded Python is another
option.

**Where the risk is**

- **S3** is the design-heavy phase. With the message shape right, S4–S6 are
  mostly plumbing; it deserves a planning round of its own.
- **S7** touches everything, as vnums did, and is the one early phase that
  can't stay byte-identical. It needs the re-record discipline of the quirks
  plan.
- **S1 and S6** carry timing risk: pulse drift under asyncio, and the order
  of input against output across two processes. The pulse benchmark and the
  live/copyover test are the checks.

## 10. Known quirks and traps

- C-style integer semantics (truncating division, overflow, unsigned wrap)
  were the main trap when translating game math. Since §8.4 the game uses
  plain Python numbers instead (`//`, no fixed widths, Python floats);
  `tests/test_no_c_math.py` keeps the C helpers out of game code.
- Null versus empty strings: the C++ code mostly uses `string_view` now, but
  check what each field means.
- In the C RNG, seed 0 sticks at 2147483647 forever. (Irrelevant now that the
  RNG doesn't need to match, but the importer shouldn't copy it.)
- Quirks known from the C++ refactors, to fix in the port (§3): 15 flag mix-ups
  from the flags plan, plus those in the strings, bools, arrays and vnums
  plans. **Collected and decided** by the quirks plan (W1–W201, K1–K28,
  2026-12-09 to 2026-12-11): each fixed one is under "Quirks fixed" below, by
  stage; each kept one keeps a comment in the code saying why (`kept`).

- **`search_replace()` loops for ever if the replacement contains the search
  text** (`stringutils.cpp:128`). It searches on from `pos - (find.size() - 1)`,
  which doesn't move past its own replacement, so `("aaa", "a", "aa")` never
  ends. Found by the golden-fixture printer (2026-11-27). None of today's
  callers can trigger it: the map's glyph table and the whisper code were
  written to avoid it. But `%echoaround%`/`mechoaround` (name → `$n`) and emote
  markup (name → `$N`) would hang the server on a name of exactly `$`, `n`,
  `$n`, `N` or `$N`. A mob's short description could be one of those. Step 1
  has to decide what the port does here, since a hang can't usefully be
  copied. Suggestion: replace left to right without rescanning the
  replacement, which gives identical results for every input that terminates.
  **Fixed** (W161, quirks stage 7): `str.replace`, as suggested.

Traps met while porting the commands (P5):

- **`flag_set == flag`.** In C++ a single flag converts to a one-flag set, so
  `skilltype == skill_kind::skill` means "exactly that flag". In Python a
  `flag_set` never equals an enum member, so the test is silently always
  false. `flag_set.__eq__` now raises `TypeError` when handed a flag. Write
  `flag_set(family, [flag])`, or use `test()` if any set containing the flag
  will do.
- **`CAP()` changes its argument.** `std::string &CAP(std::string &)`
  capitalises in place, so the C++'s later uses of the same word see the
  capital (`nickname`'s second name, `exchange`'s log line). The port writes
  `arg = CAP(arg)` at the point the C++ calls it.
- **`std::expected` narrowing.** `reject(p, g, ch)` takes the value first,
  unlike the C++'s `reject(g, ch, p)`, because `TypeIs` narrows only a
  function's first argument.
- **Import cycles.** Modules that the C++ splits by topic call each other
  (show reads intros from rp, rp shows objects through show; search reads
  intros). One side imports the other inside the function that needs it,
  with a comment saying why. A module-level name that is missing (an
  `act_msgs(...)` table built at import) breaks every module that imports
  it, so check `python -c "import dbat.commands.ported"` after a new module.
- **Two functions, one name.** The C++ overloads accessors such as
  `room_get_zone`, `room_get_gravity` and `room_get_geffect` (a room, or
  a world and a vnum). The port has one in `accessors` and one in
  `room_utils`. `fix_imports` can pick the wrong one, which pyright
  reports as a wrong argument count, so check which one was imported.
- **No `getattr` for names.** A name looked up as a string isn't checked
  by pyright; a missing one only shows when a case reaches it.
- **`MIN()` and `MAX()` are macros.** `((a) < (b) ? (a) : (b))` evaluates
  the winning argument twice. With a roll inside (a majin's candy:
  `MIN(most, base + rand_number(...))`), the C++ rolls twice and uses the
  second. Only that one call in the C++ has a side effect inside the
  macro; the port spells out both rolls.
- **A finder's name.** `get_obj_in_list_vis()` with no count takes a
  "2." off the name it's handed, and later uses of the name in the C++
  see it without. The port reads `t.name` back from the `search_target`
  after the call.
- **`int * float` is single precision.** A shop's price is its cost times
  a C `float`, so the int is made a float and the product rounded to one
  (`float32()` both), before anything else is done in double.
- **Large literal unions.** A variable given more than about 100 string
  literals (`sense_location`) has an unknown type to pyright unless it
  is annotated `str`.

### Quirks fixed

| Quirk | What the C++ did | What the port does |
|---|---|---|
| `disabled.cmds` order (A1) | Reversed on every load and save; dropped commands the game no longer has. | Keeps the file's order, and saves unknown commands back. |
| House records' fourth flags word (A2) | Read as the third again. | Reads the fourth. |
| Rent records (A3, A4, A15) | Cost per day from the prototype; spellbook pages not read; objects whose container never came were lost. | Cost per day and pages from the file, as houses; orphans go to the inventory. |
| Zone D and R commands (A5) | Saved with arg4/arg5 of the command before. | Saved with their own. |
| Mob files (A6, A7) | Abilities written from the affected ones; the hit roll written but never read. | Writes the real abilities; reads the hit roll into `accuracy_mod`. |
| Player saves (A8, A9, A10) | Colour lines ended in `\r\n`; the host never changed once set; flags not cleared before a load. | `\n`; the latest host; flags cleared first. |
| Guild files (A11, A12, B9) | A failed save returned True; a new zone's path had `//`; a line of spaces kept the last number; a missing with-whom line read the next record in its place; an empty record ended the file. | Returns False; one `/`; refuses the line; refuses the record; passes over the empty one. |
| Context help (A13) | A damaged file exited the game. | Logs it; the contexts after the break have no help. |
| Sense and scouter places (S1) | Named by the zone's position among the zones. | Named by the zone's vnum (the same names in the shipped world). |
| An icer's third form (S2) | Looking at them crashed: a float height formatted as an integer. | The height as a whole number. |
| Food condition (S3) | Most lines lacked their line ending. | Every line ends. |
| A greeting to a mob with no greetings (S4) | "Hmph, yeah hi." echoed to the room by no one. | The mob says it. |
| `act()`'s result (S5) | The last message any `act()` made, so a channel's history could take a stale line. | The message this call sent, or None. |
| A social's body part (S6) | Reached mobs' act triggers as an object. | The triggers get no object. |
| Health under 0 (S7) | No diagnosis. | "is nearly dead." (health is held at 0 or more). |
| Socials (A14, B17) | The last line counted twice; the first message lost its leading spaces; at the end, the word read was the one before; the command lost its first character, whatever it was. | Counts it once; keeps the spaces; stops at the end (logged); drops only the "~". |
| Missing fields (B1–B8, B12, B20, B21, B24) | A short line kept the previous line's numbers and words (object records, auction, time, disabled, player index, player files, intros, object files, accounts, senses, lockout). | Defaults; a line that can't be read is passed over, logged. |
| hcontrol spares (B11) | Any read once the first was. | All six, or the file is refused. |
| Shops (B10, B27) | A line of spaces kept the last number; buy types counted comments; flags and keeper shared a packed field. | Refused; comments skipped; two numbers. |
| Zone files (B13) | An indented command made the count mismatch; version 1 line numbers off by three. | Counted as read; right line numbers. |
| Text files (B14–B16, B18, B19, B22, B25, B26) | Lines stopped at a NUL and at 255 characters; fgets() readers cut the last character whether or not it was the newline; record counts in 127-character pieces; a file of only `#-1` read as empty; loops read the last line twice; bans ran across lines; 200 invalid names were too many; config tags lost inner spaces; a blank line was the levels version; board subjects lost leading spaces; show rent showed a wear-flags word as cost. | Whole lines; only a newline cut; real records counted; each line once; one ban a line; 200 allowed; tags trimmed at the ends; blank lines skipped; subjects kept; cost per day shown. |
| Room exit errors (B23) | Named the vnum plus one. | The right vnum. |
| Extra descriptions | Reversed on every load of a room, object or object record. | Kept in the file's order. |
| Object affects and spells | Shared one count, so spells started after the affects. | Each its own count. |
| News headings | A heading with no title showed the one before. | Shows none. |
| OLC text editor (T1–T3) | `/f` read up to planted `\0`s and lost words; `/f` with a range skipped an empty line before it and wrote the next twice; `/r` refused a short replacement (an unsigned wrap). | A plain word-wrap; the lines before kept; the real length. |
| OLC openers and lists (O1–O9) | `redit save` saved "zone" bottom-vnum; "save N" was refused if room N was being edited; `iedit` with no name searched anyway; `gedit save N` saved the zone holding vnum N; a ban on a player named both Tepsih and Rogoshen; `links -1` and `tlist`'s "-1 to -1"; dig and buildwalk made rooms in a throwaway editor. | The builder's zone; no check for save; stops; zone N; ban deleted; the zone named; no editor. |
| OLC shared parts (S1–S4) | Column lists numbered a blank entry past the names; script position n went after the nth trigger; wiznet "z" removed every "z " in the line, and not "Z "; an off-menu number left an unfinished extra description. | Real names only; nth place; only the leading "z "/"Z "; dropped, as 0 does. |
| redit (R1) | An invalid delete answer showed the menu as if changed. | Asks again. |
| oedit and iedit (B1–B4, B6–B10) | A note's value 1 waited for an answer; "Set." always; **iedit's X deleted the prototype and every copy**; an empty text couldn't be set; material and perm affects one past the last; iedit's quit unlogged; the spell check used level, not admin level; iedit showed item 0. | Skipped; Set./Not Set.; refused in iedit; always set; capped; logged; admin level; the vnum. |
| medit (M1–M5) | **The numbers-only gate trapped the script submenu and the delete question**; wiznet marked a change; AFF flags one past the last; "cleaning" cleared TAMED; the class answer ignored. | Gate on number questions only; no change; refused; clears CHARM, POISON, GROUP, SLEEP; set by number. |
| zedit (Z1–Z3) | Door direction and wear position one past the last; a refused command letter kept; saving counted skipped G/E/P commands, putting commands out of order. | Refused; not kept; counts only those kept. |
| trigedit (G1, G2) | Copying a trigger took the source's prototype, moving its live copies on save; an out-of-range type counted as a change. | Keeps its own; ignored. |
| Small editors (A1–A3, D1–D3, D5–D16) | aedit's "N"; assedit ignored a bad type and added missing components; gedit couldn't take -1, the last trader type, or refuse unlisted feats; hedit checked one later match; hsedit's "q", dates, guest clearing, full list, per-line log and **delete clearing BFS_MARK, not HOUSE**; custom equipment's 200/150 message, restring's menu, and a purchase ignoring other answers. | Either case; asked again, refused; -1, all types, listed feats; all matches; fixed, HOUSE and HOUSE_CRASH cleared; 150, its menu, asked again. |
| Chargen (C1–C3) | Recipe Int. refused an android as suppressing; "Late Sleeper and Late Sleeper"; "enter B to switch" where N switches. | "As an android you don't eat."; "…and Insomniac"; N. |
| Typed input (Q1, Q2, Q6) | A NUL byte ended the line kept, and a line with one lost its newline; "Line too long" only when a doubled `$` filled the last place; `!text` never looked at the oldest history line. | NULs dropped like any unprintable byte; told whenever a line is cut; every history line searched. |
| Colour codes (Q3) | `@[num]` read by atoi's rules (leading spaces, a sign). | Its digits only. |
| Login interest (Q4) | Reconnecting paid the bank's 4% (at most 25,000 a day); entering from the menu 2% (at most 7,500), announced even at 0. | The bank's rate both ways, as online; nothing said for nothing. |
| Accounts (Q5, Q17) | A new account's file said its customs file existed when it didn't; finger said "That user is bugged! Report to Iovan." and showed the unused RP bank. | The file says not yet (the first entry makes it); "That user's account file can't be read."; no RP bank line. |
| Login menus (Q7, Q9–Q15, Q23) | A name-confirmation handler nothing entered; four messages came after the menu they returned to; two lines with no line ending; "you user name", "menu::", "avaialable"; deletion took only "yes"/"YES"; a race refund on deletion that was always 0. | Removed; before the menu; ended; fixed; any case; removed. |
| New names and characters (Q8, Q28) | A name being made in another session wasn't refused (it looked for idnum -1, new characters have 0); a site banned only for new characters couldn't log in at all, and a wizlock below 101 didn't stop new characters (their checks were in the unreached handler). | Refused; the account name refuses only a full ban, and a new character is refused (back to the account menu) for a new-character ban or a wizlock. |
| Full game (Q16) | "Sorry, CircleMUD is full right now". | "Sorry, Dragonball Advent Truth is full right now". |
| Chargen (Q18–Q20) | Android model 2 said "contrary to your linking", the three messages differed, and only model 1 showed "Question (1 out of 10)", with no line ending; "That is not a sex.."; stat points' leave log (an OLC zone line) could never run. | One message and the heading for all three; one dot; logs nothing. |
| The prompt (Q21, Q22) | The automatic prompt's KI compared `ki()` (always 0) with a bonus, so it never showed; "FISHING -" lacked its space. | Current against maximum ki, as PL and stamina; "FISHING - ". |
| Stat lists (Q26) | Stat room, object and char added `send()`'s return (the room left in the output) to their column, wrapping after every name. | The length sent, wrapping near column 62; a short last line ended. |
| Output (Q27) | A lone `\r` of an interrupted prompt counted as a character of output sent, which was dropped. | Counts as nothing sent. |
| Command line (L1, L2, L8) | The `-f` pass knew no other option, so `-d lib -f my.cfg` took "lib" for the port and stopped; `-x` logged before there was a log, and did nothing (`xap_objs` was set True after the options anyway). | Skips other options' values; `-x` and `xap_objs` removed. |
| Usage report (L9) | Every `pulse_sanity` × 300 seconds (2.5 hours), with `pulse_usage` read but unused. | Every `pulse_usage` minutes; 0 (the real configuration) is never. |
| Stardust armour (L4) | Its free zanzoken needed 26 pieces worn, with 22 places to wear them. | All ten pieces (1110–1119). |
| Limbs mending (L5) | A broken limb's "feels a little better" showed the right arm's condition; the left leg "as fully recovered". | Its own condition; "has". |
| The Eldritch Star (L6) | Its death phase took the bonus away but left the phase where it was. | The phase always set and saved. |
| Gravity generators (L7) | Once one changed the gravity, every one after it in the pass did too. | Each decides for itself. |
| Gains at level 100 (L10) | A human was told the full PL gained and a halfbreed the full stamina, though they get 80% and 85%. | Told what they get. |
| Rotting corpses (L11) | A carried corpse's end was told to a room it hadn't (only "decays in your hands" was heard); one in a container told no one. | The carrier and their room; or whoever holds the outermost container (none for one on the ground). |
| Android absorbing (L13, L17) | A switched-into android's absorb was capped by what the victim had but took none of it; stopping looked the absorber up as itself, so no fight began. | The victim loses what is drained; the two fight. |
| Arlian regeneration (L14) | An Arlian's own rates were written over by everyone else's (regeneration rooms; health elsewhere). | Its own, as help ARLIANS says. |
| Mind break (L15) | Its loss of wits was 1 in 2 or 1 in 20 for those without telepathy, both. | 1 in 2, or 1 in 20 for a telepath. |
| Emptying a container (W1) | Took every word of its name that started with the liquid's ("waterskin" for water). | Only the liquid's own word. |
| Gardening (W2–W5) | A careless watering said "full" only above 500; dulled clippers lost the harvest; soil of quality 0 hastened a plant as the best; a clumsy pick shredded nothing. | Full at 500 either way; harvest, then dull; quality 0 no haste (the soil-growth loop scene shows it still matures); a shred destroys and tires. |
| Auctions (W9–W11) | "Already auctioning" quoted the asker's own price; every weapon grade showed level 1; the auction house's bid log had the lot and the amount swapped. | The live bid, and whether anyone has bid; the grade; the amount, then the lot. |
| Building (W12, W13) | "Excellent" whenever `is_truffle < skill`: anyone who avoided "inferior"; everything but a campfire needed a place a fire could burn. | Only truffles make excellent things; only a campfire needs the place. |
| Hot things (W14, W16) | Taken from a container could burn the last health, from the floor couldn't; given, it burned the receiver's text and the giver's health. | Either way can burn the last of it; the receiver is burned and hurt. |
| Donating (W15) | Rolled among more rooms than were configured, failing past them or on one missing from the world. | Rolls between the junk and the donation rooms that exist, so never fails. |
| Food and drink (W17–W21) | The water around always told a wellspring user their ki was full; majin candy rolled twice (`MIN`); YUM food's bonus went to ONLY_WIZARD food (both 33); a broken non-fountain could be filled from; a pour's line had no ending. | Full only when it is; one roll; item type YUM; fountains only; `\r\n`. |
| Wielding and grabbing (W22, W23) | The unfamiliar-weapon warning tested for armour; a light that couldn't be held was lit anyway. | Tests for a weapon (no output change: `is_proficient_with_weapon` is always True); not lit. |
| Summoning Shenron (W24) | The first of each ball carried was used up, so a forged one carried before the real one went in its place. | Only real balls are used up. |
| Reviving (W25–W27) | One revived with a death room of 0 went to room 300, several to room 0; a single revive had no wait; the log of several left out the first. | Room 300 for all; the wish's wait; every name logged. |
| Wishes (W28–W30, W32) | The wisher got the senzus, with no wait; wisdom didn't save; "a constitutionwish", "a intelligence wish" and the like in the log; the first one named was saved once for each one named. | The one named gets them, with the wait; saved; "a constitution wish", "an intelligence wish"; each one named saved once. |
| Focusing (W33, W34, W36–W41) | Bless and curse told a failure without the victim (`vict_fail_unnamed`); tough skin on oneself lasted intelligence / 20 unrolled; blessing healed by "a kabito on themselves, a kai on another"; might's frail limit on oneself read strength; flex's clumsy limit on another rose by 3, not 10; "already withered" asked `has_affect_setting`, never so of a wither; vigor on oneself asked for full stamina after the roll, and gave the target's max ki. | Named ("Your blessing on $N fails!"); rolled; by the blesser's sensei; constitution; 10; the WITHER flag; before; the user's. W35 (flag before affect) kept: unseen. |
| Abilities (W42, W43, W45–W50) | Breaking a majinization paid twice; stone spit's "moving too much" went to the victim; regenerate improved twice; kaioken rolled an unused die; healing oneself left burns and hydrozap, and said "They are already at full health" when suppressed; instant transmission at exactly 25 cost nothing; a form without a flag tested, and set, KILLER. | Once; to the spitter; once; dropped; cleared, "You are..."; a tenth; no flag tested or set. W44 (limb order) kept: unseen. |
| Techniques (W51–W58) | A clone set its original's transclass to itself and missed the left leg; the ice spike's room message and the flood's "protected" went `To.VICT` with no victim; whether the flooder flew decided the victim's escape; a failed flood left `lastattack` set; adrenaline measured stamina against base PL; any other word said nothing. | The clone's transclass and all four limbs; to the room, to the protected one; the victim's flying; restored; the stamina traded; the syntax. |
| Movement (W60–W66) | Landing somewhere unknown said "You" above Earth and Frigid, "you" above the rest; the specials were told a move by the old table's row dir + 1, so northeast reached them as "nw" (and the rows after); crawling on the left arm said it fell apart by the right arm's state; a failed door pick was tried again at once; fly with another word did nothing; standing from resting picked up a chair, from sitting didn't; waking asked for the waker's lateness. | "You", with `_Orbit.unknown` gone; the direction's own name (no output change: no special reads a move's name); the left arm's; once; the syntax; neither; the sleeper's. W59 (a roll that can't fail) kept: unseen. |
| Training (W69–W71) | The just-right line said "This gravity is" when meditating; situps passed 0 for the workout room's least, so it never lifted it; a human's pushups were told the gain before the 0.8 cut. | `_challenge`'s own words; the room's least for all (`workout_least` gone); told after. W67 (`^` is xor) and W68 (four improves) kept, written plainly; W72 (clearing SHOCKED on one without it) kept: unseen. |
| Wizard commands (W73–W82) | An offline RP deduction was logged as awarded; `permission restrict` left saiyans allowed; unaffect never said the victim had none; `set race` used the setter's sex; a take found nothing but gestured; zcheck read MEMORY, TAMED and BFS_MARK for or-ed flag numbers, measured money by the last mob checked (none crashed the C++), and held a room with only illegal flags for the next; wiznet tested MAILING for WRITING or MAILING; sending an object with no prototype to all told everyone and gave nothing. | Logged as deducted; both off; says so; the victim's; refused; the flags meant, the zone's strongest mob (none: no limit), on its own (`found` gone); both flags; refused. |
| Runes (W83–W88) | Kenaz skipped the ink check; Laguz on others wrote Oagaz; Oagaz neither improved nor waited; the room saw "PUrisaz"; Purisaz on others showed the duration before it was raised to 1; the list after a bad rune left out Laguz. | `_Rune` is word, ink, effect and `on_others` (Oagaz on another still does nothing). |
| Communication (W89–W92) | Shenron didn't hear a wish said with norepeat; garbling piled up from listener to listener (gsay, channels) and a whisper's letters were lost from the whisper itself; the gsay leader heard green, followers white; gemote's off flag was BRIEF (never read: gemote is sent by `do_gmote` before either check, so unseen). | Heard; each from the original (`_overhear` takes and returns a str); green; no off flag. |
| Runes again (W201) | Oagaz written on someone else did nothing (`_Rune.on_others`). | Written as on oneself, to the target; `on_others` gone. |
| Items (W93–W96) | Ingesting matched ch's speed against ch's own; two filled token slots showed nothing; "too tired" compared stamina with itself / 50; a refreshing item measured ki against power level. | Against the victim's; "2/2"; against max stamina / 50; against max ki. |
| Roleplay (W97–W105) | Mimic stop went on to "no race"; mimic cost `1 // prob` (free above skill 1); shuffle sent the whole case to room 48 and brought back only cards; a ship nickname's interior was 999 with no prototype (unreachable: the ship is found by its vnum); the stat and aura choices said "changing alignment"; option 1 said Disabled; agility was "speed"; commune took stamina; the pose measured life force after the affect as well as before. | Returns; `1 / prob`; only the cards leave; `nn(...)`, unchanged output; their own words; the house capsule at 6500; "agility"; gives it; measured before. |
| Player commands (W106–W108) | The group leader was measured two ways; split took the gold before finding anyone; file listed by level. | One measure (the followers'); after; by admin level. |
| Status (W109–W111) | A wrong evolve choice said nothing; a sound right leg was judged by CLARM (status and look); the sheath arrow's colour was on the worn one. | Says the choices; CRLEG, and the separate "whole" flag gone; on the wielded one. |
| Grapple and steal (W112–W116) | A sleeping tail pull cost by max ki; `rand_number(1, 3)` as a truth, so always felt; the protected ranges only for worn things; a carried NOSTEAL key wasn't called a key; stealing a worn thing wasn't logged. | Max stamina; `== 3`; carried too (`worn` gone); keys first; `_theft_logged`. |
| Scouter, RPP store, songs (W117–W120) | A band echo was capitalised only if someone heard it (`said()` capitalised in place); the scan's way was sent at once, not put in `pathway`; the receipt spoke of the bank, and carrying too much sent it; an unknown song said nothing. | `said()` pure, always capitalised; into `pathway`; one receipt, the refusal; says so with the syntax. |
| Look, map, who, tailwhip (W121–W127) | Room flags looked into another room showed this room's sector and triggers; worn things didn't say their weight; lava inside was drawn as plain lava and, to the west, to the south; NE and SE exits were never shut; the action editor showed "(S Edit)"; a dodged tailwhip kept the combo. W127 kept (order only). | That room's; always; its own glyph (`9`, `@4@YI`); CLOSED for all; "(A Edit)"; the base `vanished`. |
| Magic and spells (W128–W134) | `mag_points` worked the healing out and dropped it; invisibility read INVISIBLE alone for NOINVIS or INVISIBLE; `mag_affectsv` gave only the messages; teleport read HOUSE alone for PRIVATE, DEATH or GODROOM; identify's abilities line tested an address, so always showed; the second portal's unique id went to the first. W131 kept (each roll again). | `gain_health`; both; `join_affect` as `mag_affects`; the three; only with a bitvector; `tportal`. |
| Vehicles and songs (W135–W138) | Aether listed twice; the warp asked of room 1 or 0; the Song of Safety's left leg went by the right arm; shadow stitch spared only allies with leaders (and stitched the player). | Once; the ship's room; its own limb, table of (limb, text); `vict is ch or grouped_with`. |
| Systems (W139–W147) | "buy 5 3" sliced the line by the number's length; `lasty` an int against true (unseen; a bool now); alignments of exactly ±50/±200 said nothing; ban dates cut to nine; the buyer told of the seller's deposit; text pages' docstring still described the old fgets reading (fixed by L-stages). W145–W147 kept. | `skip_spaces(rest)`; `edge_shown`; `<=` bounds; the whole date, 24 wide; the seller; docstring. |
| Entities (W148–W162) | `worn_on` LIGHT until worn; slot 2's stat not added to `has` (unseen: nothing after reads it); `set_current_stamina_percent` set nothing; the demon refill went to ch; `_cure_poison` spoke unpoisoned; the gravity table's 16-bit cut (already gone since I1, comment only); the molt gain divided after it was added; `is_weighted` always false; the intro reader (already fixed, docstring only); hair style/colour labels swapped; "\n" past a name table's end (also `GameEnum.label_of`, and `type_name`'s negative type gave the first name); `search_replace` rescanned and could loop for ever. W155, W157, W158, W162 kept. | None; added; sets it; the demon; only if poisoned; full numbers; first, least 1; deleted; —; swapped back; "UNDEFINED"; `str.replace`. |
| Combat engine (W163–W167) | The fireproof line was kept from the victim for an off hand; `_MOB_OFF_HAND` never used; `SeverText.told_to_vict` sent twin slash's room line to the victim. W166, W167 kept. | Told; deleted; the field gone. |
| DG fields (W175–W183) | The first flag never counted as set by name (also setextra/setaffects); renaming by name or shortdesc gave a global called "name", or logged (and a trigger called "Rename Object" skipped the log); vnum -1 matched things with no prototype, or players (field, uids, findmob, wizard finders); an unknown object field starting with "e" gave the extra flags; %mudcommand% answered "RESERVED"; the text fields needed the text to name something; practice points were read twice. W181, W183 kept. | Counts; the new name, the special name gone; matches nothing; logged; dropped ("" for empty); first; once. |
| DG engine (W184–W200) | `find_nocase` carried on from a failed partial match; an unclosed quote dropped its last character; an act line starting "\r\n" kept all the rest in %arg%; "until" only in lower case; `instances_of` (already unreachable since O10, so deleted); an exit field's unknown argument said nothing (the world has one: trigger 17002, "Elevator Open Mid Deck", reads `north(DOOR)`); an object's teleport all to its own room went ahead, and mteleport all greeted the mob in its own room; wload's, mdoor's and oasound's logs named mload, odoor and oecho; an exit's flags cut to 16 bits. W186, W189, W192, W195–W197, W199, W200 kept, and W170–W174 (the expression reader). | `str.find` on lowered text; the rest; cut at its own "\r"; any case; the prototype counts as itself; logged; returns, `_move`; their own; all 32 (`dg/effects` leaves ON_PURPOSE). |
| Spelling (W169) | "existant" (12, logs and the rent listing), "rejuvinate(d)" (3), "recieve(d)" (3), "sucessful" (a comment), "prefered", "posess", "agressive" (with "aggresive" beside it) and "automaticly" (5); also "You breath in". | Spelled right. |
| Kept before (K1–K28, but K27) | K1 the last material worn; K2 only the first follower; K3 spiral's later blasts at 1% for 5%; K6 off-hand limb hits on the chest; K7 fury's favourites left out weapons and the tailwhip; K8 a mob's counterblow by intelligence; K9 the spent-miss order and free strikes; K10 genocide's vanish; K12 kakusanha's order; K13 `Absorbed.ONE`, `targets_first`, `hurts_legs`, `worn_first`; K17 no 50 tier; K18 resting and songs regrew limbs, nothing heeded cybernetics; K20 oedit's copy counted as a change; K28 Commoner's "\n". K15 kept as the rule (animals don't fly); K4, K5, K11, K14, K16, K19, K21–K26 kept, comments reworded. | Best share per sort; everyone in the group, leader included; `share = 0.05`; `MainBlow.marks`; `raged` for every strike; converted first; paid, then hurt; both draw in; the common order; the flags gone (`absorbable`), with the usual behaviour; 3–10; `limb_is_cybernetic`, only the four regrowers; not a change; "Like a Bum". |
| Unnamed bits (K27) | A bit no member names was read (`has_bit`), set (`with_bit`, `toggled_bit`, `with_word`), shown ("UNDEFINED" in `mask_label_list`, "UNUSED" for a trigger family's gap, offered in trigedit's menu) and kept from load to save (`boundary=KEEP`). | It doesn't exist: `boundary=CONFORM`; the loaders (rooms, objects, mobs, zones, shops, guilds, houses, triggers' types, player files, the player index, object records) go through `TextReader.flags()`, which logs a file's unnamed bits once per family; `from_bit`/`by_label` give None for a gap; trigedit doesn't offer the gaps. The round trip loses the bits files held. |

## Decision log

| Date | Decision |
|---|---|
| 2026-11-26 | Created this document. The target language for the port is Python. |
| 2026-11-26 | Two processes: a Telnet Portal and a Server. The portal handles pre-play (registration, login, chargen, entering the game) and passes commands to the Server during play. |
| 2026-11-26 | The Server speaks HTTP/2 and WebSocket plus a REST API, moving to HTTP/3 and WebTransport when the ecosystem allows. It is protocol-agnostic but knows each session's protocol and original IP. Web clients connect to it directly. |
| 2026-11-26 | The Server owns account and chargen rules and exposes them over REST. Accounts own characters, with a configurable cap on how many are active at once (admin characters don't count). |
| 2026-11-26 | Chargen: the questions section is removed, starting characters are rebalanced from data that can be tweaked, there's a review screen, and telnet keeps text menus while other clients can be richer. |
| 2026-11-26 | Typed messages: yes. Clients turn the old colour codes into ANSI or HTML, and the Server still understands them. Copyover is removed, and an equivalent for deploying updates is needed. |
| 2026-11-26 | Forwarded IPs are trusted only from local processes on an authorized list. One HTTP session per telnet session. JSON messages, with JWT authentication. Telnet: NAWS, TTYPE/MTTS, GMCP, optional TLS (MXP, Pueblo and MCCP are stretch goals). asyncio for both processes. |
| 2026-11-26 | Ground rules: a clean-room rewrite in Python 3.15. Third-party packages welcome. Read the old `data/` files, save only JSON. Fix quirks where possible. The RNG needn't match. Avoid excessive resource use. |
| 2026-11-26 | Admin authority is `superuser_level` (0 means an ordinary player; the maximum isn't set yet), taken up with `@mantle`. Logins over the cap are refused with an explanation. Alt interaction isn't allowed but isn't blocked; drop, give and similar commands are logged. Starting-character data lives in a file for now. |
| 2026-11-26 | Migration tool decided, and permanent, because SQL (PostgreSQL or sqlite3) is likely later. For now, JSON mirrors the current layout. Resource habits adopted. |
| 2026-11-26 | `superuser_level` is on accounts. Accounts with a level above 0 are exempt from the active-character cap. Alt audit log adopted. |
| 2026-11-26 | GMCP and live state: send updates intelligently, from a registry of update types (design proposed in §6.5). |
| 2026-11-26 | `@mantle [level]` takes any level up to the account's `superuser_level`, is logged for admins, and ends at logout. Message types are Pydantic models. The GMCP and live-state design (§6.5) is adopted. |
| 2026-11-26 | Oasis OLC is not ported. An admin mode, entered by an account, replaces it: plain presentation, raw JSON is fine, ideally used from a web client. IDs are never reused, with a central world that stays put and many instanced things (design proposed in §4.1). |
| 2026-11-26 | Architecture: the entity model is a superset of today's, with persistent IDs for everything, players included. Offline players and their belongings are deactivated. Async, no pulses, commands queued and throttled. DgScripts ported in full with every script, reorganised freely. Everything in the simulation persists. |
| 2026-11-26 | Timers pause while their entity is offline or the Server is down. Waiting DG scripts survive reboots. sqlite3 for the running world. |
| 2026-11-26 | DgScripts: a trigger prototype (lines, metadata, compiled program) is separate from a trigger state (an attachment to an owner, with its run state and a link to the prototype). The variable context is removed: variables are name → value. |
| 2026-11-26 | Vnum ranges are gone. A room belongs to its zone by a direct link through the zone's ID. Prototypes aren't tied to zones. |
| 2026-11-27 | Exploring a two-step strategy: a faithful port to Python first (same behaviour, files, RNG and quirks, checked against the C++), then the redesign in Python (§0). |
| 2026-11-27 | Step 1 uses `cdiv` and `cmod` for signed integer `/` and `%`, so the byte-for-byte checks stay free of noise. A tiny rounding difference isn't an issue in itself, and Step 2 may drop the helpers. Old `.sqlite3` and `.bak` files deleted from `data/`. |
| 2026-11-27 | Step 1: C++ development frozen during the experiment. Oasis OLC and copyover are ported in Step 1. |
| 2026-11-27 | Transcript scenes for commands, techniques and scripts become data that both harnesses read. Login and network journeys are driven over sockets. |
| 2026-11-27 | The Python code is the `dbat` package. Tooling: uv, ruff, pyright, pytest. P0 starts with the golden-fixture printer, then the scene-data conversion. |
| 2026-11-27 | The Python project lives in `py/` for now, with the package at `py/src/dbat/`. |
| 2026-11-27 | Text is characters, not bytes: the port works on UTF-8-decoded `str`, and non-UTF-8 input is invalid. The 21 fixture cases where the C++ counts bytes are known differences. |
| 2026-11-27 | The P2 plan (P2a–P2i, checked against `tools/py_ref.sh`) and its conventions: files decoded with `surrogateescape`, `load_error` raised, output arguments returned, `float32()` for C++ floats. |
| 2026-11-27 | Anything that helps line-by-line checks against the C++ is good in step 1. So simple accessors are generated under their C++ names (`tools/gen_py_accessors.py`), replacing the "no accessors" proposal. |
| 2026-11-27 | The P4 plan: `test_scripts` checked case by case, a case reaching an unported game command counted as pending (P5); P4a–P4d, with what the driver needs of players, output and the interpreter brought forward. |
| 2026-11-27 | P4b and P4c checked together, the rooms' commands first, since the boot runs a room's script. |
| 2026-11-27 | Performance: memory and boot time are secondary (the boot must show its progress); the running game's CPU time is what matters. Step 1 just makes it work. |
| 2026-11-27 | The P5 plan: both drivers' twins (P5a), then the commands an area at a time (P5b–P5i), fighting last; the C++ baseline's 34 crashes are known differences. |
| 2026-11-28 | Step 1's networking stays synchronous: the C++'s poll loop ported as it is (`select.poll`), whatever is easiest as long as it works; asyncio is Step 2's. |
| 2026-11-28 | The P7 plan: the `test_olc` twin, sessions and redit; oedit, iedit and medit; zedit, sedit and gedit; the other editors; then copyover. |
| 2026-11-29 | P8: the trial's speed is good enough to switch for now (the server working comes first; copyovers should be rare); speed-ups come later. |
| 2026-11-29 | The release binary is rebuilt from the frozen C++, as the fallback. |
| 2026-11-29 | The surface map is read from the world directory, whatever it is called, rather than `../data/surface.map`. |
| 2026-11-29 | The switch: a `SERVER` setting in `autorun.sh` (the C++ unless `.env` names Python), a fresh copy and the trial again first, the switch itself Andrew's, then watching the syslog. |
| 2026-11-29 | Python's own output becomes the test reference (§8.3): zstd-compressed transcripts in plain git, the real-data checks a local opt-in, the bot's save check a Python round trip with save hashes. |
| 2026-11-29 | Plain Python numbers (§8.4): `//` and `%` for division, no fixed-width wrapping, Python floats; DG Scripts included; values may grow past the C++'s types. |
| 2026-11-29 | Flags as `enum.Flag` families (§8.5): `RoomFlag.DARK`, members `NAME = bit, label, description`, names-based form by lowercased member names, one generic `set_flag()` for entities. |
| 2026-11-30 | Races and senseis as classes (§8.6): `Race.SAIYAN`, one shared instance each, ids only for the legacy files; `partial_match()` as the general matcher, case-insensitive. |
| 2026-11-30 | The 16 legacy sensei ids fold into Commoner; the Shadowdancers' throw and double experience dropped (the Shrouded Assassins are unused). Chargen and `mimic` match partial names. |
| 2026-11-30 | Skills and spells as `enum.Enum` families (§8.7): `Skill` and `Spell`, data on the members, `g.spell_info` gone; readable member names from the labels (`Skill.TOUGH_SKIN`); ids only at the file and script edges. |
| 2026-11-30 | A pfile skill numbered 400-599 that no skill has is dropped with a SYSERR line (one real file had any). |
| 2026-11-30 | Entities (§8.8): `Character`, `Object`, `Room`, `Zone`, `Shop`, `Guild`, each holding its world; logic as methods (Character's in 13 mixins), named from a reviewed table; computed values are methods, not properties. |
| 2026-11-30 | Prototypes are their own classes: `ObjectTemplate`→`ObjectPrototype`/`Object`, `MobTemplate`→`MobPrototype`/`Character`, with `spawn()`; the index tables folded in. |
| 2026-11-30 | Components as views over the entities' storage: inventories, occupants, followers, equipment, `leave()`; every setter a place to hook client updates later; rooms stay referred to by vnum; the DG ID format waits for its own plan. |
| 2026-11-30 | `mimic` is a `Race` or None (not the C++'s 0, which was also Human): a non-mimicking hoshijin looks Hoshijin, and Human can be mimicked. |
| 2026-12-01 | DG Scripts made Pythonic (§8.9), stages G0–G8: modules and classes renamed from a reviewed table, lists for the linked lists, ScriptOwner mixins and the `owner.scripts` view, `TriggerPrototype`/`Trigger` with `spawn()`, one implementation per script command, the scheduler a heap. |
| 2026-12-01 | Dispatch is event functions (`events.greet(actor, dir)`), firing every owner kind in the game's order; fields are `entity.script_field()`, one signature on each entity, with per-class tables. |
| 2026-12-01 | `oload`/`wload mob <vnum> <room>` fixed, although no real trigger uses it: someone might. |
| 2026-12-01 | DG UIDs say their kind: `}C305`, `}O1300005`, `}R300`; the old `}12345` and bare numbers still read; `%x.id%` stays the bare number. |
| 2026-12-01 | Tests against Python's own references fail on a pending case: one that ran before and stops early now is lost coverage. |
| 2026-12-01 | Commands as classes (§8.10), stages K0–K8: one class per command a player sees, auto-discovered and fixed once loaded, sorted by priority (in tens, by idea) then name; matching picks what the old table did; `execute_command()` on Character, Object and Room. |
| 2026-12-02 | `disable`'s quirks needn't be kept: it works on the command's class. |
| 2026-12-02 | Constants as enums (§8.11), stages E0–E6: plain `Enum` with order where a family has one, `AdminLevel` an `IntEnum`; `.id` and `by_id()` at files, menus and scripts; unused names deleted; `VAL_*` waits for its own plan. |
| 2026-12-02 | A number that names nothing is refused: by `hydromancy flood`, `set`'s hair and eyes, and trigedit's "Intended for". |
| 2026-12-02 | Entity data as Python containers (§8.12), stages D0–D7: sparse dicts walked by family, so orders don't change; `bonuses` keeps its numbers; a guild teaches a set of skills; references are None for nobody; `obj.value` waits for its `VAL_*` plan. |
| 2026-12-02 | Genomes and mutations are separate lists, and never hold one twice; kyodaika is its affect, the old genome 11 dropped. |
| 2026-12-03 | Kyodaika never turning off is left for later. |
| 2026-12-04 | Pythonic combat (§8.13), stages C0–C11: a `dbat/combat/` package; names for the numbers in `kinds.py`; `Hit(...).deal()` as ordered steps; one attack engine with a class per attack and its texts beside it; tables for death messages; views for balls in flight. Byte-identical through C10. |
| 2026-12-04 | Of 71 combat quirks, 60 are fixed and 11 kept on purpose (§8.13). The fixes, each also in `CHANGELOG_GAMEPLAY.md`: (1–2) a charged ball whose target or user is gone fizzles, and one whose target dies as it lands doesn't stop the rest; (3) flee while absorbed uses the absorber's skill; (4) a mob's ethereal chains go on the mob; (5) a follower who readied nothing doesn't join a combine; (6) combine finds an attack by the start of its name without spaces (`partial_match`), so attacks of two words can be combined; (7) no "DGE:" line; (8) a combine block is told as a block; (9) water spikes is named "Water Spikes"; (10) a regrown limb is named; (11, 31, 37) a destroyed limb leaves itself, clears its own cybernetic flag, and isn't destroyed again; (12) the glacier wall's far side is told in its room; (13) the mob that stops sparring is named; (14) renzokou's mastery messages swapped back; (15) the android leader's gifts say what they give; (16) a weak hit by a mob or a NODEC player tells the victim; (17) biting an object tells the biter; (18) bonus experience says how much, for ki too; (19) 24 spellings fixed in combat texts; (20) ki armour no longer halves; (22) a shattered weapon is the attacker's to remove; (23) one burn for any attack; (24) exhaustion stops the kaioken of those using it; (25) genki dama friends give their own ki; (26) a mob's sensei special is rolled; (27) a combo with no known strike ends rather than hanging; (28) infuse stops when ki is short; (29) toughness at exactly 60 billion; (30) each charged ball its own count; (32) limbless mobs are hit where they have limbs; (33) combo and combine default to None; (34) suppression removed from fights (it never ran); (35) auction expiry in its own update; (36) a cut limb is 0; (38) deathball arm hits get the limb critical; (39) sunder damages gear where it hits; (40) beasts damage gear where the hit is told; (41) ki doesn't put a head back; (43) self-destruct learns 10–20 up to 100 and clears its flags before death; (44) throw counts wear once, level 0 gets no bonus; (46) star breaker's own skill; (47) a parried bite is a counterblow; (48) renzokou 0–5 short hits half; (49) shogekiha shatters a ball of equal charge; (50) tsuihidan and spirit ball hurt a spent victim once; (51) the spar level difference before the rolls; (52) a form costs its own stamina, down to 0; (55) backstab by the victim's dexterity; (56) spear +10% at 100, +4% at 50; (57) an off-hand gun pays and does gun damage; (58) dual wield mastery cuts each defence by its own tenth; (61) roll's own dodge tiers; (62) a combine leader not charged is stopped; (64) a strike's stamina cost is rolled once it can be made; (65) one regeneration try against a guided kienzan; (69) kakusanha not in peaceful rooms; (70) kyodaika toggles; (71) `Character.hold` is a `Hold` or None (it was never saved). |
| 2026-12-04 | Kept: armour by the last material worn (21), only the first follower incensed (42), spiral's ki cost (45), two-handing harder to hit (53), disarm's no-chance half (54), an off hand's limb hits land on the chest (58), fury's favourites (59), mob counterblows by intelligence (60), the costs of missing a spent victim (63), genocide's vanish (66), a sadist's halved experience (67), heeldrop's and area attacks' order of checks (68). |
| 2026-12-04 | The world without `g` (§8.14), stages W0–W7: a function handed an entity or a connection takes the world from it (`g = ch.world`); connections carry `world`; `act()` takes it from its actor, object or victim; world-only lookups, room contents, making things, broadcasts and the clock are `GameWorld` methods; `check-world-param` at 0. Byte-identical. |
| 2026-12-04 | Save and load made Pythonic (§8.15), stages L0–L9, formats unchanged: `dbat/legacy/<kind>.py` holds pure `loads`/`dumps`, `dbat/storage/<area>.py` is the only thing the game calls (paths, atomic writes, logging), game features left `db/`, and `db/` and `io/` are gone; `check-file-io` at 0. Byte-identical through L7. |
| 2026-12-05 | Every save/load quirk fixed (§8.15, §10 "Quirks fixed"): missing fields take defaults, never the previous line's; lines are read once and whole; damaged files log rather than exit; a save keeps what the file held. Gameplay: mobs gain their file's hit roll as accuracy (409 of 2,300 real mobs), rent keeps its cost per day, the host is always recorded. |
| 2026-12-05 | Also fixed, found after the review: extra descriptions keep the file's order (rooms, objects, object records), affects and spells are counted apart, a guild missing its with-whom line is refused and empty guild records passed over, news headings don't borrow titles. |
| 2026-12-05 | The OLC made Pythonic (§8.16), stages O0–O11, same commands, menus and output: `Editor` with `ask()` instead of numbered states, `FlagMenu`/`ChoiceMenu`, a `TextEditor` with a `done` callback, world edits as `GameWorld`/`Zone`/entity methods, openers and lists in `commands/olc.py`; `session`, `oasis`, `modify` and `gen*` gone; `check-olc` at 0. Byte-identical through O9. |
| 2026-12-05 | Admin mode's groundwork: each editable field described once (`olc/fields.py`, `fields_of(kind)`), for its schema and generic commands (§7.2a). |
| 2026-12-05 | 57 of 61 OLC and chargen quirks fixed (§10 "Quirks fixed"), among them iedit's X deleting a whole prototype, medit's trapped delete and script submenu, hsedit's delete leaving a house, and trigedit copies moving live triggers. Kept: R2, B5, D4, D17. hedit's ban on two named players deleted, as those players are gone. |
| 2026-12-05 | The player's networking made Pythonic (§8.17), stages N0–N9, same menus, output, files and timing; scope the player's path (session, input, output, prompt, colour, login and account menus, chargen, accepting and closing, idle time-outs, copyover, the loop's pass), not the poll loop, the platform calls, the heartbeat or `act()`. |
| 2026-12-05 | `descriptor_data` becomes `GameSession`, used everywhere (`d.send`, `d.enter`, `d.read`, `d.flush`, `d.parse`, `d.close`); not named `Connection`, which will be split off from it later. A transport seam (`Transport`, `SocketTransport`, `NoTransport`) as groundwork for Step 2 (§6.2a). Quirks kept byte-identical, then reviewed. |
| 2026-12-06 | The menus a registry by state (`@menu`), `nanny.py` renamed `login.py`, `Account` with methods; `check-net` at 0. Byte-identical through N7. |
| 2026-12-06 | 25 of 27 networking quirks fixed (§10 "Quirks fixed"), among them login interest at the bank's rate, two accounts no longer making one name at once, the automatic prompt's KI, and stat lists wrapping by what they send. Kept: Q24 (outside the plan), Q25 (intended). Q28, found in the review, fixed after it: new characters are refused for a new-character ban or a wizlock, and the account name refuses only a full ban. |
| 2026-12-06 | The main loop and its services made Pythonic (§8.18), stages M0–M10, same output, timing, random order and files: a `loop/` seam (`GameLoop`, `PulseClock`, `HEARTBEAT` of named beats) with `PollDriver` as its one driver; `GameServer` and an option table, no globals; the small services out of the commands into `systems/`; the tick, `point_update`, `mobile_activity`, weather and zone resets as named steps over tables; the world's loop counters keep their names. `check-loop` at 0. Byte-identical through M8. |
| 2026-12-07 | 13 of 18 loop quirks fixed (§10 "Quirks fixed"), among them the level-100 gains told as received, the stardust set's zanzoken, a corpse rotting in a container told to its holder, Arlians' own rates, and an android that stops absorbing fighting its victim. Kept: L3, L12 (for now), L16, L18 (resting is how limbs come back). `-x` removed. Open: an Arlian stamina rate outside regeneration rooms. |
| 2026-12-07 | The last of the C (§8.19), stages X0–X9: the `check-pythonic` ratchet; data as tables; giant functions split; `act()` redesigned with a `To` enum; the C library layer, the C structs and `c_enum` gone; Python's own formatting (`str_format` deleted); every file read and rewritten, none marked one for one. Byte-identical through X7. |
| 2026-12-09 | The sweep's review: B1 (Unicode case folding) and B2 (widths by code point) kept; B3 kept, with `g.SHENRON` a bool; S1–S7 fixed (sense by zone vnum, the icer height, food line endings, a mob's plain hello said aloud, `act()` returning its own message, no object from a body part, "nearly dead"). The ratchet is at 0, and what stays C-shaped is listed with its reasons. |
| 2026-12-11 | The quirks plan finished, eleven stages: W1–W201 and K1–K28 (§10 "Quirks fixed"). Fixed: the flags plan's mix-ups, the dragon balls, focus, movement, crafting, items, systems, the DG's broken parts, spelling, the balance rows (armour by best piece, group fury, spiral comet, a mob's counterblow, limbs and cybernetics) and K27, after which a bit no flag names doesn't exist (dropped on load, logged once per file and family). Kept with a reason in the code: the DG behaviours the world's scripts rely on, the balance rows Andrew kept, and what can't be seen. Left: W79 (zone money, for now) and W168 (the Arlians' help text, Andrew's). |
| 2026-12-14 | Combat lessons (§8.20), stages C0–C5: fights pay experience as they go (by damage dealt to an NPC and taken from one), a kill pays the rest by the share of damage dealt while the foe could fight back, a foe that can't fight back teaches nothing, and willing NPCs of the people races spar unasked with a player in a sparring stance. Behind the `combat_lessons` switch, on by default. PvP pays only at the kill. |
| 2026-12-14 | The Step 2 route (§9.2) added as a proposed outline: S1 an asyncio driver, S2 settings and logging, S3 the message protocol, S4 Weft and FastAPI in the game process, S5 accounts in SQL, S6 the Portal, S7 stable ids, S8 characters in the database, S9 content as JSON files in git (with the room and zone rework), S10 the persistent world. Each phase its own plan; the simulation stays single-threaded behind a queue seam. |
| 2026-12-14 | S1 done (§8.21): the main loop runs on asyncio by default (`AsyncDriver`), with the same passes in the same order; asyncio gives readiness only, and reading and writing stay in the pass, so copyover is unchanged. `-P` keeps the poll driver until S4. The standard event loop, not uvloop: the pacing check showed no difference. |
| 2026-12-15 | S2 done (§8.22): process settings come from the command line, `DBAT_*` or `dbat.toml`, with `etc/config` as the fallback, and are never written into it. The game log runs on loguru with the same lines, and the standard library's `logging` goes into it; a JSON log is optional. |
| 2026-12-15 | S3 done (§8.23): `dbat.v1`, one Pydantic model per message with a generated JSON Schema, and a `Link` under each `GameSession`, telnet's or a message client's. Raw ANSI only where colour codes are converted (`net/colour.py`). A play ticket goes in `hello`, not a separate `auth` message. No endpoint until S4. |
| 2026-12-15 | S4 done (§8.24): a web port, off unless set, serves `dbat.v1` over a WebSocket at `/play`, with FastAPI on Weft in the game's own event loop. Clients are admitted, read and flushed in the pass like telnet's. They are told `bye` at a shutdown and before a copyover, after which they log in again (until S6's resume tokens). The poll driver and the `driver` setting are gone; `-A` and `-P` are accepted and do nothing. |
| 2026-12-16 | S5 done (§8.25): accounts in SQLite (decided for the live game too, through SQLAlchemy, so PostgreSQL stays possible), passwords hashed with Argon2, and a repeatable import from the old files, after which the C++ server can't take over with current accounts. Old passwords stay right in any case; new ones are case-sensitive. REST for accounts, tokens and characters, and play tickets in `hello`. Character creation over REST and bans in the database moved out of S5. |
| 2026-12-16 | S6 done (§8.26), but for its last stage: the Portal, a process of its own, holds telnet players through a restart or a crash of the Server. Resume tokens are kept in the database, so they outlive a crash. After the password the Server's own menus carry on; no GMCP yet, and no service token. The built-in telnet and the passing of sockets go once the Portal has run live (P7). |
| 2026-12-16 | S6's last stage (§8.26), the Portal having run on the real game: the Server has no telnet port, and is reached only over its web port (4080 by default, with a Portal on the same machine trusted). `copyover` stays as a command, restarts the Server in place and passes no sockets. `TelnetLink` is the harness's, whose references are its output. |
| 2026-12-16 | The Portal offers compression, MCCP2 and MCCP3, through telnetlib3's own support for it; not over TLS, where telnetlib3 refuses it. |
| 2026-12-16 | This document split: it became the history, and PYTHON_PORT.md was written anew, short, with how the game works now and what comes next. The first design had been made before the one-for-one port was decided on, and no longer matched what was built. |
