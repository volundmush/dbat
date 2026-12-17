# The Pythonic sweep: what no scene reaches, and the quirks found (PORT_HISTORY.md §8.19)

The sweep (stages X0–X9) rewrites what the subsystem plans left as the C++ translated line for line. Its safety net
is every driver, plus Python's own scenes in `sweep_more.scenes` (setups in `harness/scene_sweep.py`), run by the
techniques driver after `loop_more.scenes`. Coverage is measured across the drivers' processes with the scratchpad's
`covall/` hook (sys.monitoring, one hit file per process, folded by `covmerge.py`) and read with `covreport.py`.

At X0 (2026-12-08), across every check: 8,750 of 84,443 executable lines (10.4%) are unreached.

## How each stage is guarded

- **Pure functions turned into tables** (X1: `sense_location`, `transformation_requirement`): checked by comparing the
  old function with the new over their whole input domain, in the scratchpad, not by scenes. `sense_location` depends
  on zones the fixture world doesn't have (see S1), so no scene could reach most of it anyway.
- **`mag_affects`** became a table of spells (X1): the `spell_affects` sweep (every spell, on oneself and another)
  holds it to the old output.
- **The X1 and X2 targets that aren't pure** have sweeps in `sweep_more.scenes`:
  - `mob_talk`: every topic across races, sexes, alignments, levels and flags. `_mob_respond` is fully reached.
  - `show_obj_to_char`, `look_at_char` and `_list_one_char`: every object of the world, objects in each state, and a
    mob and a player in each position, health, body, look and state. Unreached lines went from 155, 134 and 178 to
    53, 27 and 77.
  - `mag_affects`: every spell, on oneself and another. Unreached lines went from 139 to 12.
- **`do_track`** (the sense command, split at X2) was reached by no driver: no tester has the Sense skill. The
  `sense_track` sweep covers it except the error, no-path and too-far results.
- **act()** (X3): a new signature, `act(text, ch, obj, vict, *, to=To.ROOM, hide_invisible=True, ...)`, applied to
  its 1,170 calls by a codemod that splices each call's own argument text, so no message can change; the string
  constants of every file it touched compare equal (`strcmp.py`). The `$` codes became a table worked through by a
  regex split. Every driver holds it to the old output.
- **The C library layer** (X4): `until_nul` and its inline copies went where no "\0" can come from (typed input
  drops it, and no data file holds one; `legacy/text.py` keeps one for the old readers). `str_eq_nocase`,
  `compare_nocase*` and `str_less_nocase` became `.lower()` comparisons, by a codemod; DG's string comparison keeps
  strcasecmp()'s difference, which `!=` shows. `c_atol` became `parse_int` (now a regex, fuzzed equal), `scanf` on
  typed text and the rent listing became `take_int`, `opt_*` became `vnum_range` membership and explicit comparisons,
  and `obj_get_vnum(o)` became `o.item_number` (its last caller, a C++ scene, has it in `harness/legacy_api.py`).
  `raw_or_none` stays where -1 is what's meant: the files, the object values, DG's numbers and the quirks built on it.
- **The C structs** (X5): the classes became PascalCase by a scope-aware renamer (a local of the same spelling
  keeps its name; comments and docstrings followed, other strings didn't), six dead structs went, and the records an
  entity holds moved to its module (Exit to room.py, Affect to affect.py, ScriptData to dg/scripts.py ...).
  `structs.py` keeps GameWorld and what it holds. Fields keep the C++'s names, which the files driver's snapshots
  record, and so does the vnum family (`room_vnum(300)` is in its references). `find_dots` and `consume_cmd` became
  Enums and `c_enum` went; `consts/other` folded into `consts`, its modules named by topic. Every module imports on
  its own.
- **Python formatting** (X6): about 2,400 `str_format` and `send(fmt, *args)` calls became f-strings by a codemod,
  each field's type read from pyright (`reveal_type` on every argument); the literal text and field count of every
  template were checked equal to the old ones, file by file. An int's or vnum's "d" was dropped (a vnum formats as its
  number now; repr() still names its family). Floats, bools, chars and `Any` (about 60 fields) were done by hand, as
  were the 51 formats that weren't literals (tables of templates kept `str.format`). `test_formatting` checks Python's
  own format() against the C++ fixture for every int, string and typed-double spec; the harness's untyped doubles use
  `statedump.shortest()`. `str_format`, `FormatError`, `Formattable` and `Char` went (a reset command's letter is a
  one-letter str; the files driver records it as `.command.code`, as the references hold it), and `printf_width`
  became `pad_coloured`.
- **The X7 stages** add scenes for their own files before rewriting them. Many systems are never called by any
  driver: the shops' buy, appraise and list, the guilds' practice and teach, vehicles, the heal tank, the gravity and
  augmenter procedures, the mail's receive, and several spells (identify, charm, summon, portal, locate object).

## Unreached, with the reason

- `commands/informative/show.py`:
  - `_see_plant`: only in a garden, and only some maturities.
  - `show_obj_to_char`: the holy-light check on a "." description, vehicles seen from their own room, boards' and
    spellbooks' texts.
  - `_list_one_char`: a player buildwalking, absorbing, grappling, carrying and being carried.
- `entities/character/forms.py` `transformation_requirement`: to be checked by equivalence (above).
- `entities/character/senses.py` `sense_location`: to be checked by equivalence (above).

## Behaviour changed on purpose

```
 B1  X4  case-insensitive matching folds every letter, not only ASCII's: "É" now matches "é" where the game
         compares names, keywords and commands (and a typed KELVIN SIGN reads as "k"). Help's search orders by the
         same folding. Only text with non-ASCII letters is affected
 B2  X6  a padded or cut field counts characters (code points), not std::format's columns: a wide character
         (East Asian, emoji) counts one, not two, and a combining accent counts on its own. Only text with such
         characters in a padded column (who, OLC lists, shops, bans, the party prompt) is affected; the C++
         fixture's non-ASCII strings all came out the same
 B3  X6  a field formatted without a type the probe could see: an int-typed value that is a bool at run time now
         prints "True"/"False" (std::format printed "true"/"false"). No reached game line does; one harness scene
         did (g.SHENRON, fixed in the scene). Unreached lines with such a value would show it
```

## Quirks found (decided at X8, 2026-12-09: all fixed as proposed; B1 and B2 kept, B3 kept with g.SHENRON a bool)

Re-recorded: 28 techniques cases (S1 16: 12 scanner channels and 4 senses; S2 4, the scene now looking at TRANS3;
S3 4; S4 4) and the bot's seed1044-40 (S3), each traced to its one fix by reverting it. S5, S6, S7 and B3 change
no recorded case.

```
 S1  senses.py     sense_location names a place by the zone's position among all the zones (as when zones were an
                   array), not by its vnum: adding or removing a zone renames every place after it
 S2  show.py       looking at an icer in its third form crashes: its height is multiplied by 1.5 and shown with {:d}
                   (a float), so str_format raises (the sweep leaves TRANS3 out until the fix)
 S3  show.py       a food's condition: "Half Eaten.", "Partially Eaten." and "Whole." (and "Almost gone." for small
                   foods) lack the line ending "Almost gone." has, so the next text runs on
 S4  mob_talk.py   a hello to a mob of a race with no greetings of its own: "Hmph, yeah hi." is acted to the room as
                   it is, not said by the mob, so it reads as if no one spoke
 S5  messages.py   act() hands back the message the last act() made, even when it sent nothing: a channel message
                   with a $ code act() doesn't know ("costs $5") isn't sent to a listener, but the message before it
                   goes into their channel history
 S6  messages.py   a social with a body part puts the part's text in act()'s object slot, and it reaches the mobs' act
                   triggers as if it were an object (setting %object% from a string would crash)
 S7  show.py       a character under 0% health shows no diagnosis: "is nearly dead." is in the table, but the loop
                   stopped at its row before testing it (_CHAR_NEARLY_DEAD keeps the text)
```
