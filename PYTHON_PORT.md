# DBAT in Python

How the Python game works now, and where it is going. Andrew and Claude both edit this file.

- **How to run, set up and test it:** [README.md](README.md).
- **How it got here:** [PORT_HISTORY.md](PORT_HISTORY.md), with each finished piece of work in detail and the old
  decisions. A § with a number, here or in a comment in the code, is a section of that file.

**Keeping this file short:** it says what is true today and what is still wanted. When a piece of work is finished,
change the description here and drop its plan; git has the rest. Only Andrew marks something as decided.

## Where things stand

- **The port is done.** The game was translated from C++ one for one, checked against the C++ case by case, and then
  rewritten piece by piece as ordinary Python. The C++ is frozen, and kept as a reference.
- **The networking is redone:** telnet players come through the Portal, a process of its own, and web clients can log
  in and play over a WebSocket.
- **Accounts and the world's content are in one database** (accounts with hashed passwords; zones with their rooms,
  Areas, prototypes, mobs, objects, shops, guilds and triggers; help, socials, assemblies, the configuration and the
  text pages; the players' files, aliases, script variables, introductions and sense memory; what they carry, what
  Save Rooms keep, the Structures and Vehicles, and the rest of `etc/`: mail, boards, the clock and the rest), and the
  world and the players can be written out as files and read back. A player is their account's, and their aliases,
  variables, introductions, sense memory and rent file are theirs, by foreign keys on ids that are never given out
  twice (`Ref.as_id` in `database/documents.py`: the documents still name them); the player index, the account slots,
  a Structure's or Vehicle's owner and a Save Room's room still name what they mean by name or number.
- **Admin mode covers every OasisOLC editor:** a web panel at `/admin/`, entered by an account, edits what the telnet
  editors do, and Structures and Vehicles with their prototypes.
- **Houses and ships can be places of their own** (Structures and Vehicles). The house system is gone: a room flagged
  SAVE keeps what lies in it.
- **The switch is ready to rehearse:** `dbat.migrate` makes the whole database of the live game's old files in one
  step, re-runnable, with a report and a rehearsal; the players' pods and capsule houses become Vehicles and
  Structures. README.md has the nightly run and switch day. Its rules (`migrate/spec.py`) make space one Area of zone
  200, "Space", and move the wormholes and Low Orbits to zones of their own; Namek's surface becomes one Area that
  wraps, of zone 100, "Namekian Ocean"; the rest of the world comes over as it is. `dbat.migrate.survey` shows what
  else could be an Area.
- **Not started:** GMCP and other structured data, the new character creation, permanent ids, and a world that
  persists.

## How it works now

### Two processes

```
 telnet client ──telnet──► Portal ──REST + WebSocket──┐
                                                      ├──► game server ──► data/ (files, dbat.sqlite3)
 web client ────────────────REST + WebSocket──────────┘
```

- **The game server** (`python -m dbat`) is the whole game. It is reached only over its web port, 4080.
- **The Portal** (`python -m dbat.portal`) listens for telnet, on port 1280. To the game server it is a client like
  any other, except that the server believes the player addresses it passes on, because it is in `trusted_proxies`.

### Where the code is

Under `py/src/dbat`:

| Path | What's there |
|---|---|
| `entities/` | `Character`, `Object`, `Room`, `Zone`, `Shop`, `Guild` and `GameWorld`, with their logic as methods (§8.8) |
| `combat/` | hits, attacks, damage, death, mobs' fighting, experience (§8.13, §8.20) |
| `commands/` | a class for each command, found by itself at the start (§8.10) |
| `systems/` | shops, mail, zone resets, weather and the other services (§8.18) |
| `dg/` | DG Scripts: the language, its triggers and commands (§8.9) |
| `olc/` | the builders' editors (§8.16) |
| `loop/` | the clock, a pass of the game, the heartbeat, background jobs (§8.18) |
| `net/` | sessions, menus, character creation, messages, REST, the web port, the admin panel's API (§8.17, §8.23 to §8.25) |
| `web/` | the admin panel's page: HTML, CSS and JavaScript, served as they are |
| `portal/` | the Portal (§8.26) |
| `storage/`, `legacy/` | what the game calls to load and save, and the old file formats behind it (§8.15) |
| `database/` | the accounts' tables, the world's (`documents.py`, `world.py`), the players' (`state.py`), and their migrations (§8.25) |
| `consts/`, `flags.py`, `skills.py`, `races.py`, `senseis.py` | the game's names and tables, as enums and classes (§8.5 to §8.7, §8.11) |
| `harness/` | what the tests drive the game with; not part of the running game |

### The main loop

- **asyncio runs the server, and the game runs in passes,** ten a second. A pass reads what clients sent, runs one
  command for each player who is ready, runs the beats that are due (`loop/heartbeat.py`), and sends the output.
- **Nothing in a pass waits.** Network tasks and REST handlers never touch the world: they queue work, which a later
  pass does. Slow work, such as hashing a password, runs on a thread.
- **The one exception** is the account database, read and written inside the pass because it usually takes under a millisecond.

### Messages, colour and telnet

- **`dbat.v1`** is what the server and its clients speak: JSON messages over a WebSocket. The models are in
  `net/protocol.py`, and the schema for client authors in `py/protocol/dbat.v1.schema.json`. Within a version,
  changes only add. Today the messages carry text, prompts and what kind of input is wanted, not game data.
- **Text travels with its colour codes** (`@R`, `@n`), and the client turns them into colours. Raw ANSI escapes are
  made only in `net/colour.py`, and a test checks it.
- **Telnet is telnetlib3's.** The Portal takes window size, terminal type, end of prompt, hidden passwords, and
  compression both ways (MCCP2 and MCCP3). TLS is optional, and has no compression.

### Logging in

- **The REST API** (`/api/v1`) registers, logs in, lists characters, and gives a **play ticket**: good once, for 30
  seconds, and used to open the WebSocket.
- **Through the Portal,** the Portal asks for the name and password. The server's own text menus take over from
  there, character creation included.

### Restarts and crashes

- **Telnet players stay connected to the Portal** while the server restarts or after it crashes, for up to 10 minutes.
  A **resume token**, kept in the database, puts each one back where they were, as last saved.
- **`copyover`** restarts the server in place. **`shutdown reboot`** ends it, for `autorun.sh` to start again.
- **Restarting the Portal** does disconnect its players.

### Data

- **Accounts, refresh tokens and resume tokens** are in SQLite (`dbat.sqlite3`), through SQLAlchemy and Alembic.
- **The world is in the same database** (`g.world_store`, `database/world.py`): zones, rooms, exits, extra
  descriptions and resets; Areas and the prototypes, with their Shapes and overrides; mobs, objects, shops, guilds and
  triggers. Each kind's pydantic documents (`storage/world_json.py`, `storage/content_json.py`) are mapped to tables
  by `database/documents.py`, with foreign keys for every number naming a room, mob, object, trigger or zone, and a
  CHECK that a place is a room or a tile, not both. Boot reads each kind whole; a save writes its documents.
- **So are help, socials, assemblies, the configuration and the text pages** (`storage/game_json.py`'s documents):
  an assembly's product and components are objects (it goes with its product, a component with its object); the
  configuration is one row, read after the accounts' database is open (the data folder and log come from the settings
  and the line alone); a text page, the news too, is kept as its file had it. Context help and the level tables are
  still files.
- **The JSON files are for import and export:** `dbat.convert_world` and `dbat.convert_content` make them from the old
  files, once; `dbat.import_world` puts them in the database (the whole world replaced, or nothing), and
  `dbat.export` writes the database's world back out as the same files, byte for byte. One file a zone
  (`world/zones/<number>.json`), each kind of content a file a hundred numbers (`world/mobs/<n // 100>.json`: they
  belong to no zone), an Area or prototype a file, the named places one file (`world/named_places.json`); help, socials, assemblies, the configuration and the text pages in their old files (help all in
  `text/help/help.hlp`). The tests' world is converted and imported each time it is used, and the drivers compare it
  as files.
- **So are the players** (`database/state.py`, `storage/character_json.py`): a player's file is a document with a
  field for each of its tags, by name (skills, skill bonuses and affects as rows); the player index and the lockout
  list are one document each, in their order; aliases, script variables, introductions and sense memory are each a
  player's. The game still makes and reads a player as `legacy/pfile.py`'s text, and the document is what that text
  says (`character_document()`, `pfile_text()`): one the game wrote comes back byte for byte. A player has no
  document of a kind where they had no file of it. No foreign keys yet: the files have index entries without players,
  places that are no rooms now, and sense memory that mixes players' ids with mobs' numbers (M8 converts them).
  `dbat.import_state` puts the files in (the world's import leaves the players), and `dbat.export` writes them out.
- **So is what's kept of objects** (`storage/kept_json.py`): a rent file, what a Save Room keeps, and what lies on a Structure's or
  Vehicle's tiles are object records, a row each (values by name for the item type, affects, extra descriptions and
  spells as rows), read by the grammar the game writes them in and written back to check; one that isn't so (13 rent
  and 13 house files of the C++'s on live) is kept as its text until the game saves it again. Structures and Vehicles
  name their prototype by a foreign key (one in use can't be deleted); where they stand is as their files have it
  (M8). No backups: a save is whole or not at all, so a crash save cleared no longer comes back from its `.bak`.
- **Save Rooms** (`storage/save_rooms.py`) replace the house system: a room flagged SAVE keeps what lies in it, put
  back at boot and saved with autosave, copyover and shutdown (`game saverooms` lists them). A room whose flag is taken
  away keeps its record, unloaded. `dbat.import_world` makes each old house record's room one. `hcontrol`, `house`,
  `hsedit`, the panel's Houses and the keep-out of private houses are gone; HOUSE stays a builder's flag (relaxing,
  "Items Stored", gardens), and ATRIUM means nothing now.
- **The migration** (`dbat/migrate/`): `python -m dbat.migrate OLD_DATA NEW_FILE` makes a new database of a copy of
  the live data folder, which it only reads: the old world files converted afresh and imported as above, then the
  rules in `migrate/spec.py` applied (new zones, parents, zones' settings, rooms moved or deleted; a planet's zone named
  by its key). The accounts, then the players and the rest of the state, go in beside the world; each player is the
  account whose slots list them (or, listed by none or two, the one their file names), and one no account has is left
  out, with what is theirs (`storage/player_accounts.py`); a player's place in a
  deleted room becomes where mortals start, and a Save Room that is deleted stops it. The check is the game's whole
  boot on the result, then every player loaded as the login loads them, with what they carry. Anything that still
  names a deleted room (an exit, an orbit, a landing site, a shop, a start room, a Structure's place, an object's
  value, a script's line) stops it (`migrate/rewrite.py`); the report beside the new file lists what each step did and
  what stood in the way. `--rehearse` then plays the result with `harness.live` (`migrate/rehearse.py`, on files
  exported from it). Two runs give the same export. Pods in play and
  capsule houses become Vehicles and Structures (`migrate/property.py`, by `convert_property`'s machinery): owned by
  the key holder who logged in last, the others authorized; one with nothing stored inside isn't made; keys, hatches,
  controls and ship objects leave the rent files and Save Rooms, and the converted rooms' resets; what names their
  rooms names their tiles (a script's room, as `wteleport %actor% #V1:0:1:0`, and `%actor.room.vnum% == N` as
  `%actor.place% == #V1:0:1:0`); a value or the configuration, holding a room's number only, is listed. A command's
  room that is an exit's number (`ogoto %self.room.east(vnum)%`, the flying ships) becomes its place (`(room)`) in
  every trigger, as a tile has no number. The world's
  other ships (hatches loaded by resets in 15 zones) stay as they are until the grid is converted.
  - **A region of the spec's** (`RegionArea`: rooms, zone, start, where it goes, wrap, exits fixed to the grid) becomes
    one Area of its zone, exactly: each tile as its room was, in everything, checked tile by tile (`dbat.convert_area`,
    by the steps space's goes through too, `migrate/areas.py`). An exit that disagrees with the layout stops it unless
    fixed; so do a Save Room among the rooms and a pet shop. A `ScriptLine` changes a trigger's
    line, only if it is as the rule says.
  - **The zone layout** (`migrate/zones.toml`, read by `migrate/layout.py`, applied by `migrate/zones.py`), after
    space: every zone renumbered and replaced by the layout's tree. A zone takes rooms by hand (`rooms`, by number,
    first), by place (a room's name before
    its first colon; `{ place, room }` takes one group of a place whose rooms come in separate groups) and by
    connection (through door-free two-way exits, to the nearest named place, never across a planet's edge), and Areas
    by name; the rest are left over by old zone ("Unsorted: ..."). A zone's timing may differ (listed, not stopped);
    players' OLC zones are cleared. The report lists every zoneecho before and after, messages now heard twice, planets
    changed and the zones grown around STAY_ZONE mobs. `--no-layout` keeps the old zones; `migrate.zones_draft` draws a
    first layout from such a database, `migrate.zones_try` tries one on it in seconds, and `migrate.zones_studio` lays
    it out by hand on a map in a browser (web/zones_studio/; each change a tomlkit edit of the file, in
    `migrate/layout_edit.py`, comments kept, in the most lasting form: a place, a pick, else numbers).
  - **Last** (`migrate/finish.py`): the search marks come off every room, every empty zone is deleted (a player's OLC
    zone so deleted is cleared), and every room's resets must run as often as before (the same lifespan and reset
    mode, but for the layout's changes), or it stops.
  - **The survey,** `python -m dbat.migrate.survey NEW_FILE`, writes `survey.txt` beside it: clusters of open ground (a
    look 5 rooms or more have, joined by exits that lead back), passages (any look, joined so with no door: paths,
    roads and halls) and every zone, measured as the Area they would make, each override counted by what needs it
    (what it holds, an exit out, a look, or only a way blocked). Picking the next region is a spec change.
- **So is the rest of `etc/`** (`storage/etc_json.py`): the clock, the toplist, the bans, the disabled commands, the
  mail, the auction and the boards, each a document by name with its lists as rows, read and
  checked the same way (live's all read by name); the logs players write to (`storage/reports.py`), an entry a row, an
  imported file one entry; and, with the world, the level tables (read, but nothing uses them), the context help and
  the invalid names. The game still reads and writes each as its file's text. The server's logs stay files, and so do
  `etc/clan` and `misc/messages`, which neither the C++ nor the port reads.
- **A room knows its zone** (`room.zone`, changed with `move_to_zone()`, or in `redit`), whatever its number. A
  zone's number range is only where its new rooms are numbered, and what the list commands list; a zone may have
  none (`zone.numbers` is None: one that only holds others). A zone holds rooms, Areas and zones; one with none is
  empty.
- **Mobs, objects, shops, guilds and triggers belong to no zone:** any Builder may edit any of them
  (`can_edit_prototype`), each is saved by itself, and they are numbered up to 2147483647.
- **Zones nest** (`entities/zone.py`): a zone's `parent` (a foreign key in the database, none if the parent is
  deleted), `children()` and `ancestry()`. A zone holds what its parents hold where it says nothing: its flags
  (`zone.flagged(flag, inherit=True)`), its gravity (given at boot to its rooms that have none of their own), and the
  planet it is on (`planet_zone()`, the nearest zone marked with a planet's key; one zone a planet). Only the panel
  edits these (its zones page is the tree: `/admin/zones` gives each zone's parent); zedit and zstat
  show a zone of no numbers as "none".
- **Planets are zones** (`zone.planet`, a key such as `"earth"`). `location.planet` is the key of the planet a place
  is on (a Structure's is where it stands), and the game reads it where it read the planet room flags (EARTH and the
  rest) and `on_zenith()`; each reader keeps its own set of keys, so a new planet needs no code where it would be
  "any planet". The import makes the planet zones from the old flags (`storage/planets.py`, the flags' table in
  `legacy/planets.py`): a zone most of whose rooms are on a planet goes in its zone, and the rest of its rooms on a
  planet go to a new zone of their own in it, with their old zone's settings. Rooms are never planets. Vegeta's
  gravity of 10 is its zone's. The flags stay in `RoomFlag` for the old files (and a script's `roomflag(earth)`, which
  asks the planet), but the panel doesn't offer them. A script's `%room.planet%` is the key. `location.vicinity()` is a message's "surrounding area": a room's
  zone, a tile's Area, or where a Structure stands (`send_to_vicinity`, `fly_zone`).
- **Landing is data** (`entities/landing.py`, `g.landing_sites`): a landing site is a place with the name it is landed
  at by, for flyers, ships or both, or a ship's pad's code; it is on its place's planet. A planet's zone has its
  `orbit`, `warp_point` and `launch_from` (places), and `dragon_balls` (inherited). The import makes them of the old
  tables (`legacy/landing.py`, `storage/landing.py`), the flyers' and ships' differences kept; the panel edits them.
  `land`, `fly space`, `pilot land`, `pilot launch`, `shipwarp` and the shadow dragons' scatter read them
  (`systems/landing.py`): a planet's sites are those on it, the first of them where an unknown name lands. The fixture's
  landing rooms are on no planet, so the harness's `orbiting()` puts them on theirs.
- **A room holds its resets** (`room.resets`, `entities/resets.py`): what comes back there when its zone resets. A mob
  holds what it wears and carries, and an object its contents.
- **Characters and objects have a `location`** (`entities/location.py`), and so does whatever stores a place: exits,
  start rooms, buoys, shops. You ask it about the place (`ch.location.people`, `.name`, `.exit(way)`); to change the
  place, you change its `.place`. Nowhere is `NOWHERE`, which tests false and gives harmless answers. `ch.put_at(g.at(300))` puts
  someone in room 300. The files and the database hold rooms' numbers, and a tile as `#A2:59:399:2`.
- **A Location is a room or a tile of an Area** (`entities/areas.py`). An Area is like a zone with its rooms: one
  room-like place at each coordinate (x east, y north, z up) of its Shapes (Boxes and Rounds, the highest priority
  winning), or everywhere if it has a default sector. A TileOverride changes one tile, its exits too; the other exits
  are worked out from the tiles next door. A Tile is made when someone or something comes, and forgotten when nothing
  there matters. Areas are `world/areas/<number>.json`, belong to a zone, and are edited with `areaedit` or the admin
  panel. An override's exit to `#A:1:0:0` leads to that tile of the Area it's in, and its resets are run by the zone's
  reset after its rooms'. A Layout (an Area's, or a Structure's or Vehicle's prototype's) may wrap (`wrap`: width
  and height, 0 for not that way, its tiles from 0:0): a step off one edge comes in at the other, a place beyond the
  edge is the tile it wraps to, and the radar, the bearing and tracking go across the seam. A Shape or override may
  have a map mark (`display`: one character with its colour, `@GE`),
  which the radar draws (`systems/maputils.py`), one character a tile, with fixed stars on plain ones. A place in a zone
  flagged SPACE_MAP, or a zone in one, shows the radar where `look` would show the map.
- **A tile runs triggers as a room does** (`dg/owners.py` `TileOwner`): its override's, a Structure's or Vehicle's
  from its prototype's, each one on its own copy. A tile with triggers is kept in play from when its Grid is (an Area
  at boot, a Structure as it's made), so random and time triggers fire with nobody there; an Area's reset triggers
  fire after its zone's reset, a Structure's once as it's made. Its UID is its Location, `#A2:59:399:2`; `%self.vnum%`
  is -1 and `%self.place%` the UID. `wdoor` changes a tile's exit for its own Grid alone, unsaved (`changed_exits`).
- **A tile may have a special procedure,** named by its override (`special`: `dump` or `auction`, `PlaceSpecial`),
  where a room's is assigned by its number (`systems/spec_assign.py`); a death trap's dump, where they are dumps, is
  its flag's, as a room's. `place_special()` gives a place's. The pet shop stays a room's: its pets wait in the room
  numbered after it.
- **`.place` is the Room or the Tile, `.room` only a Room.** Most code asks `.place`. What only a room has (redit,
  Save Rooms, portals) asks `.room`, and refuses a tile. Staff are shown
  `location.shown`: a room's number, or `#A2:59:399:2`.
- **The pathfinder** (`systems/graph.py`, for `track` and hunting mobs) goes through rooms and tiles alike, by each
  place's ways, and keeps what it has been to in a set. The BFS_MARK room flag stays for the old files only: a load
  drops it, and the editors don't offer it.
- **`g.find_location(word)` reads every place someone types,** in a command, an editor or a script: `300` or `#R300`,
  `#A2` (an Area's destination) or `#A2:59:399:2`. It gives `None` if there's no such place. `str(location)` writes one
  it can read, and the files write a tile so.
- **Named places** (`world/named_places.json`, `g.named_place(name)`) are where the code sends people: the teleport
  songs (`song-teleport-namek`), instant transmission (`transmission-namek`), shimmer (`shimmer-namek`,
  `shimmer-afterlife`) and the warp pool (`warp-pool-namek`), each way its own, as they led to different rooms. The
  place is kept as written, so a room made later is found; a name that's missing is refused and logged. The import
  makes the old code's 26 (`legacy/named_places.py`). `tools/check-rooms.py` counts the room numbers still written in
  the game code (a baseline, 85), each to become a named place or keep a reason.
- **A Structure or a Vehicle is a Grid that stands in a Location** (`entities/structures.py`), entered through its
  hatch, at its destination tile. Its tiles are its prototype's Layout, shared by every one made from it, unless it has
  a special one of its own. Each kind is numbered on its own, prototypes too: `world/structure_prototypes/<n>.json`
  and `world/vehicle_prototypes/<n>.json`, edited in the admin panel; the instances are game state, in
  `structures/<n>.json` and `vehicles/<n>.json` with what lies on their tiles. A tile is written `#S5:0:1:0`, `#S5`
  is its destination, and a prototype's exit to `#S:1:0:0` leads to that tile of whichever one it's in.
- **Its owner and the players they authorize** lock and unlock it, with no key (`property`, `authorize`); staff make,
  move and destroy them (`structure`, `vehicle`). A Vehicle is driven from its controls tile (`pilot`), burning its
  own fuel, and lands, launches, warps (`iwarp`, if its prototype `warps`), marks buoys and shows the radar as a ship
  object does (`systems/vehicles.py` `_piloted`): every ship lands by the same code, at a pad by its code or a
  site by its name. The radar draws a tile among its Area's tiles. Its zone is where it stands', however deeply nested.
- **A vnum is still a room's only name,** so a room can't exist without one. Rooms and players have ids that never
  change; objects and mobs get a new one each time they're loaded.

## Rules for the code

- **Never run anything against the live `data/`.** Use a copy.
- **A change that only restructures leaves every recorded reference as it is.** One that changes the game records
  them again, and the differences are looked over (see the README).
- **Use what a library already does** before writing our own, and say so when a plan leaves one of its features off.
- **The tools in `tools/check-*.py` stay at 0.** They catch C-shaped code coming back.
- **The Portal imports nothing of the world,** the database or FastAPI (tested).
- **Imports cost start-up time.** Heavy libraries come in with `lazy from`. Python 3.15's dataclasses look up their
  fields' types, which imports even a lazy name.
- **A number is not an enum member.** `by_id()` reads one from a file, `.id` writes it.
- **The order things happen in is part of the game.** Go through a family of constants, not a dict, where it shows,
  saves or rolls dice.
- **A setter is where a change can be noticed.** Data for clients, and later saving, will hang from them.

### The admin panel

- **Staff sign in with their account** at `http://127.0.0.1:4080/admin/`. The game doesn't change: characters keep
  their admin levels and the telnet editors, which stay.
- **An account's `superuser_level`** is used only by the panel. The first boot sets it from the account's characters'
  highest level; after that an Implementor changes it (`PUT /api/v1/admin/accounts/{name}/level`, or
  `python -m dbat.staff_level` for the first one). A Builder may use the panel, for the zones that name one of the
  account's characters as a builder; an Admin, for every zone (`net/staff.py`).
- **The API** is under `/api/v1/admin` (`net/admin.py`): zones, rooms, Areas, the prototypes of Structures and
  Vehicles, and the Structures and Vehicles themselves (their owner, authorized players, place and prototype); and
  every other editor's kind, each a `PanelKind` (`net/admin_kinds.py`, the kinds in `net/admin_content.py` and
  `net/admin_game.py`): mobs, objects, shops, guilds, triggers, objects in the game, help, socials,
  assemblies, text pages and the configuration. Each is listed, read with an ETag, and put, made or deleted with it as
  `If-Match`; the history, and undo. A document is the file's own model where there is one (`storage/world_json.py`,
  `storage/content_json.py`), else one made for the panel (`storage/game_json.py`), and its JSON Schema
  (`net/admin_schema.py`) draws the page's form.
- **Who may** is the zone rule for what a zone holds (rooms, Areas), any staff for mobs, objects, shops, guilds and
  triggers, and the telnet editor's level for the rest (help Immortal, socials Builder, assemblies God, text pages tedit's level for each,
  the configuration and objects in the game Implementor).
- **A change is live at once:** it goes through what the editors use (their save steps are shared functions where they
  were long: `install_config`, `write_text_page`, `commit_individual`), is saved as its editor saves it, and is
  recorded in the `changes` table with the document before and after (`storage/history.py`). Undo puts back the before, if nothing has
  changed since. The editors' saves are recorded too, and each panel change is logged to staff.
- **It refuses what the editors refuse** (`net/admin_rules.py`): a thing open in its telnet editor, the editors'
  limits, what names a room, mob, object, trigger or player that isn't there, what would break a file read back (help
  text's `#` lines, a `~` in the configuration's texts, a social's message of more than one line), and a zone's
  builders or range changed by those zedit wouldn't let. What a thing already has is let be, so a thing can always be saved as it was loaded.
- **The page** (`web/admin/`) has no build step: ES modules, one for each family of views (`places.js`, `content.js`,
  `game.js`) beside the shared `core.js` and `forms.js`. Forms are drawn by json-editor, kept in `web/admin/vendor/` at a
  pinned version. An Area's map (`map.js`) works out its tiles as `entities/areas.py` does; a browser test checks
  the two agree.
- **A zone's page lays out its rooms by their exits** (`systems/room_layout.py`, drawn by `rooms_map.js`), as an Area's
  tiles would be and as `convert_property` places a ship's rooms. Pieces the exits don't join sit in rows, and each
  exit is marked as fitting, one way, disagreeing, In or Out, or leading out of the zone. It is for planning which
  rooms become an Area.

## What's still wanted

In no fixed order. Each becomes a plan of its own when its turn comes.

### Data for clients, and GMCP

*Agreed in outline; nothing built. The full design is §6.5.*

- **Packages** of data, each declared once on the server: those that say how something is (vitals, status, the room,
  the group), and those that say what happened (a channel message, a level gained).
- **A client gets only the packages it asked for,** and only what changed.
- **The Portal turns them into GMCP.** The server knows nothing of GMCP itself.
- **To begin with:** `Char.Vitals`, `Char.Status`, `Char.Base`, `Room.Info` and `Comm.Channel.Text`, named as other
  MUDs name them, so existing scripts and mappers work.
- **Later,** commands such as `score` and `look` can send data beside their text.

### Character creation

*Agreed in part; it needs more decisions from Andrew first. The first design is §5.*

- **Agreed:**
  - The server has the rules and offers them over REST. The Portal's menus and a web client are two fronts for them.
  - The "vaguely in-character" questions go.
  - New characters are rebalanced, and what they start with is in a file that can be edited.
  - A review at the end lets the player go back to any step.
- **Suggested:** the server keeps an unfinished character as a draft, so it can be begun on the web and finished over
  telnet.
- **Still to come:** Andrew's other changes to the steps and choices.

### Accounts and staff

*Agreed; not built, except the `superuser_level`, which only the admin panel reads so far.*

- **Staff authority belongs to the account:** a `superuser_level`, 0 for ordinary players. Today it belongs to the
  character (`AdminLevel`).
- **`@mantle [level]`** takes that authority on in the game, up to the account's level. It is logged, and ends at
  logout.
- **Several characters of an account may play at once,** up to a limit in the settings. Accounts with a
  `superuser_level` have no limit.
- **Alts may not deal with each other, but nothing stops them.** Every transfer of items or money is logged, with
  whether the two share an account or an address, and staff can search the log (`@audit`).

### Admin mode

*Every OasisOLC editor is in the panel (see "The admin panel"). What's left:*

- **Deletes that differ from the editors', for Andrew to settle:** a mob or object is refused while a reset, shop or
  guild uses it (medit and oedit take those out with it, which undo couldn't put back); shops, guilds, triggers, help
  entries, socials and assemblies may be deleted in the panel, which their editors can't do.
- **What the editors do that the panel doesn't yet:**
  - names beside the numbers in resets, as zedit lists them;
  - redit's warning for a trigger meant for something other than a room;
  - undoing a room's delete puts back the room, but not the exits that led to it from other rooms;
  - the news (newsedit adds an entry; it isn't a page to edit);
  - an object's values by what they mean for its type (they are a list of numbers, as oedit's "C" shows them).
- **The configuration** is written to its file only if OLC saves itself, as cedit does.
- **Accounts' levels** can be changed only through the API so far: the page has no screen for them.
- **The telnet editors stay** until Andrew decides otherwise.

### Places: zones, Locations and Grids

*The five phases are done, and the migration moves space and the players' houses and ships over.* Space becomes one
Area instead of 40,000 rooms, and player houses and ships places of their own. A player needn't notice whether they
are in a room or a Grid.

1. **Zones and resets:** done.
2. **Location** in place of `in_room`: done.
3. **Grids and Areas:** done (see "Data"). The migration makes space Area 1 of zone 200 (`migrate/space.py`, the
   spec's `space`): a Box, plain Rounds with map marks for planets, stars and nebulae, overrides for what must match
   its room (exits out, resets, NOMOB), each tile checked against its room. Its rooms are deleted, and what named one
   (exits in, warp points, scripts, players' places and buoys) names its tile; the space zones left owning nothing are
   deleted. On its own, `dbat.convert_space` only reports. Namek's surface is a region of the spec, one wrapping Area
   of zone 100, made exactly (`dbat.convert_area`); zones 101 to 115, left empty, are deleted.
   - **Still wanted:** the next regions, picked from the survey (Earth's South Ocean, 452 rooms over 9 zones, is the
     largest cluster); `_SEAS` in `commands/misc/techniques.py` still tests "at sea" by room ranges; named places
     edited in OLC and the panel (today only their file); a Shape along a path (its tiles joined only along it),
     for the passages' overrides only for a look or a block (2026-12-31 survey: 5,341 of their 10,317).
   - **An object's place values** (a portal's destination, a hatch's ship) hold only a room's number, not a tile. A
     portal leading only to rooms is fine for now, but they should take tiles later. The migration lists those it
     can't rewrite.
4. **Admin mode:** done for zones, rooms with their resets, and Areas, with a map of each Area (see "The admin panel").
5. **Structures and Vehicles:** done (see "Data"). The migration makes the players' pods and capsule houses into
   Vehicles and Structures where they stood (`dbat.convert_property` still makes a test copy beside the rooms).
   `deploy` makes one of the prototype that names the capsule, where its
   player stands and theirs; `pack` sells one deploy makes, for its prototype's price. A prototype's tiles may have
   resets and triggers, the resets and reset triggers run once as one is made (the capsule houses' sink).
   - **Still wanted:** driving into one of today's ship objects; help entries for `property`, `authorize`,
     `structure` and `vehicle`; the panel showing what lies inside one; the world's own ships (the Shooting Star, the
     Falcon, and the hatches and controls resets load in 15 zones), still ship objects with rooms inside. The public
     transports' scripts fly them over space's tiles.

### Ids, and a world that persists

*A rough route, with no plan yet.* Players notice little until its last steps.

- **S7, permanent ids** for objects and mobs. Areas took over its part about rooms.
- **S8, characters in the database,** with what they carry.
- **S9, the rest of the world's content as JSON files in git:** done for mobs, objects, shops, guilds and triggers
  (see "Data").
- **S10, what is lying about survives a reboot:** dropped items, corpses, mobs where they stood, and waiting scripts.

### Further off

- A web client for players.
- WebTransport over HTTP/3, for mobile clients, with the WebSocket kept for the rest.
- Richer transformations and rewards.

## Open questions

**For the game**

- The first design wanted no pulses: everything on a timer of its own. Is that still wanted? Claude suggests dropping
  it, as the passes keep time well and everything is tested with them.
- What each `superuser_level` may do, and how high they go.
- Whether other players see that someone has taken the mantle.
- How DG Scripts are edited there.
- What REST offers beyond accounts, character creation and admin mode: who is on, help files?
- Whether the gains in `kill_points` and `saiyan_gain` should need a foe that can fight back, as experience does.

**Small things left**

- `asyncpg`, `cattrs`, `orjson` and `tenacity` are installed, and nothing uses them. `cattrs` and `orjson` were meant
  for S8, `asyncpg` for PostgreSQL.
- A client let go for idling at the login is told `quit`; `bye` could have an `idle` reason.
- A misspelt `DBAT_*` environment variable isn't noticed.
- Looking at a room with very many players in it is slow.
- The old `.usr` account files still hold plain passwords, until someone archives or deletes them.
- Weft's `pathsend` stops after 64 KB, so the web port sends the admin page's files as ordinary bodies
  (`net/web.py`). Worth reporting to Weft.

## Decisions since the split

Earlier ones are in the [history's log](PORT_HISTORY.md#decision-log).

| Date | Decision |
|---|---|
| 2027-01-01 | The zones are reorganised before more Areas: a layout file the migration reads (`migrate/zones.toml`), rooms picked by place name and by connection, every zone renumbered, each zone giving its own reset timing (the rooms whose timing changes are listed). Players' OLC zones are cleared. The Gauntlet's special zone reset (zone 328, not in the data) is gone. `game zones` shows the tree. Connection never crosses a planet's edge; a place in separate groups (Gero's Lab) is picked a group at a time, by a room. |
| 2027-01-01 | The layout needs a human touch: the zone studio, a local page on a database migrated without a layout, shows the rooms laid out by exits (a planet at once), the zone tree, Areas' maps and old zones' borders; rooms picked by click, box, flood, place, old zone, numbers, sector or flag. Its work is kept in the layout file, replayed by each migration; rooms moved by hand are saved by number (only those: a whole place stays a name, a group a pick). tomlkit (a new dependency) keeps the file's comments. |
| 2026-12-30 | Places the code sends people to are named places, in data: each way of getting there has its own names, as they lead to different places even for the same planet. A "which planet" test in a script asks the planet (`%actor.room.planet% != namek`), not a room range. Zone 100 is "Namekian Ocean". |
| 2026-12-29 | A large region that becomes an Area is a single zone; Namek's surface first, one 40x40 Area that wraps, with room 10041's exit northeast fixed to the grid. Wrapping is on the Layout, so Structures and Vehicles can wrap too. |
| 2026-12-29 | Zones own only rooms and Areas: mobs, objects, triggers, shops and guilds belong to no zone, and any Builder or higher may edit any of them. Empty zones may be deleted, and the zones left must run their resets at the same interval. |
| 2026-12-29 | BFS_MARK is for the running game only: the search keeps no flag. |
| 2026-12-28 | Space becomes one Area, "Space", of zone 200, at the migration: its rooms are deleted and whatever named one names its tile; every reset, exit in and out, and player's place and buoy is carried over. The wormholes become zones in Space, each Low Orbit room goes to its planet's zone, the space zones left empty are deleted, and those still owning objects are nested in Space. |
| 2026-12-28 | Planets, stars and nebulae are plain Rounds with a map mark of their own, close to the old rooms, not exact; no room flag marks them for the radar. The radar draws one character a tile (no stretching sideways), and its stars are fixed, as many as before. |
| 2026-12-28 | Being in space is a flag or sector check, never a room number: the scripts' `%self.room.vnum% >= 20000` becomes `%self.room.roomflag(SPACE)%`, and look's radar goes by the zone flag SPACE_MAP. |
| 2026-12-28 | The public transports stay ship objects, flown by their scripts' `ogoto`, to tiles now: a Vehicle can't run scripts. |
| 2026-12-24 | The migration's rules stay empty for now: the engine first, the grid conversion later. Mobs whose sensei the game doesn't know come over as Commoners. |
| 2026-12-24 | An object's place values may stay room numbers for now (portals between rooms are fine); they should take tiles later. |
| 2026-12-26 | Triggers go on one specific tile, saved on its override; what a tile's script asks of its place, and the commands and checks that take a place, go through its Location (override, Shape, Area). |
| 2026-12-26 | Script UIDs start with `#`, as a place is written: `#C305`, `#O1300005`, `#R300`. The C++'s `}` forms aren't read: the C++ trigger files' reader and the migration (triggers and saved variables) write them as today's. |
| 2026-12-26 | A player belongs to their account, and their aliases, variables, introductions, sense memory and rent file to them, by foreign keys on ids. Places stay text like "#R300": a load that fails is handled already. The account comes from the account slots, not the file's User line (a linkless save wrote "NOUSER"); players no account has are defunct, left out of the migration. Accounts with no characters still come over. |
| 2026-12-23 | Every ship lands by a site's name, by the same code; a small ship docking in a larger one is `pilot into`. |
| 2026-12-23 | Tiles must be able to hold triggers and DG Scripts; it can wait. Prototypes may hold resets, run as one is made. |
| 2026-12-22 | A landing site is one place, with no random spread; an unknown pad code always aborts the landing. The flyers' and ships' tables keep their differences. |
| 2026-12-21 | Planets are zones marked with a key, never rooms; a zone's flags are inherited. A number that names nothing (and isn't 0 or -1) may be dropped. |
| 2026-12-20 | The migration: one SQLite file for everything; pods and capsule houses to their key holders (the last to log in owns); the house system retired for Save Rooms; keys, hatches and controls removed; `pack` sells as before; the rules a Python spec, and anything naming a deleted room stops it. |
| 2026-12-19 | Every OasisOLC editor comes to the admin panel, cedit, tedit, hsedit and iedit too. |
| 2026-12-19 | Mobs, objects, shops, guilds and triggers move to JSON first (S9 brought forward), so the panel edits their files' records. |
| 2026-12-19 | A house record whose mode is "unowned" gives a converted ship no owner: its key holders are authorized. |
| 2026-12-19 | Capsule houses wait: deploy and pack are to be reworked in the code first. |
| 2026-12-18 | Structures and Vehicles: a test copy first; the record's owner owns one, its guests and key holders are authorized; no keys; players' houses and ships only. |
| 2026-12-18 | Admin mode doesn't change the game: characters keep their levels and the editors. Accounts get a level for the panel. |
| 2026-12-18 | A panel change is live at once, with a history and undo; no drafts. |
| 2026-12-18 | The panel is a static page with no build step, for now. zedit, redit and areaedit stay. |
| 2026-12-16 | Places come next, in five phases: zones and resets, Locations, Grids and Areas, admin mode, Structures and Vehicles. |
| 2026-12-16 | Rooms and zones are saved as JSON from the first phase on; the C++ can't read them after that. |
| 2026-12-16 | Structures and Vehicles share their prototype's layout; a special one gets a prototype of its own, copied. |
| 2026-12-16 | This document replaces the first design, which became PORT_HISTORY.md. |
