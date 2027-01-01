# Dragon Ball Advent Truth

Dragon Ball Advent Truth (DBAT) is a MUD: a text-based multiplayer game played over telnet. It grew out of
[CircleMUD](https://www.circlemud.org/) 3.1, with DG Scripts, Oasis OLC and much more added over the years.

The game server is written in **Python**. It is a faithful port of the original C++ server: it plays the same game,
down to the dice rolls, and reads the same files, except that accounts and the world are now in a database. The C++ server is still in the repository, frozen, as a fallback and as the reference the port was checked
against.

- [Running the game](#running-the-game)
- [Running the tests](#running-the-tests)
- [Repository layout](#repository-layout)
- [Building the C++ server](#building-the-c-server)
- [Further reading](#further-reading)

## Running the game

### Requirements

- [uv](https://docs.astral.sh/uv/), which installs Python 3.15 and everything else the game needs.
- A game world: a `data/` directory at the root of the repository. It holds the areas, the players and their saves,
  so it isn't in the repository (`.gitignore` leaves it out). Get a copy from whoever runs the game.

### Setup

```sh
cd py
uv sync --no-dev     # just the game (on a server)
uv sync              # the game plus the development tools: pytest, ruff, pyright
```

This creates `py/.venv`, downloading Python 3.15 first if the machine doesn't have it. If uv says it can't find
3.15, update uv (`uv self update`) and run it again.

### Moving the live game over: the migration

The live game runs the C++ server, on the old files. `dbat.migrate` makes the Python server's whole database of them in
one step: the accounts, the world, the players and what they carry, the rest of what the game saves, and the players'
pods and capsule houses as Vehicles and Structures. It does what the next two sections do one at a time, and more. It
only reads the folder it is given, and gives the same result each time, so it can be run again and again until the
switch.

**Every night, on a copy.** While the C++ server runs, copy its data folder and migrate the copy:

```sh
cp -a data /tmp/dbat-copy
py/.venv/bin/python -m dbat.migrate /tmp/dbat-copy /tmp/dbat-new.sqlite3 --replace --rehearse
rm -rf /tmp/dbat-copy
```

- **It takes about two minutes** on the live data, and five with the rehearsal. A copy taken in the middle of a save
  may be a little off; switch day's isn't.
- **The new database is written only if nothing stood in the way.** What stops it, each listed with where it is: a
  mistake in the rules, something that names a room the rules delete (an exit, a landing site, a shop, a start room, a
  Structure's place, an object's value, a script's line), a deleted Save Room, a player listed in two accounts'
  slots whose file names neither, or the game failing to boot on the result.
- **Each player is the account whose slots list them,** as the account menu shows; only if no slots list them, or two
  do, the one their file names (it says only who was connected at their last save, "NOUSER" after a lost link or a
  copyover). A player no account has is left out, with their aliases, variables and what they carry; so is anything
  of a player's whose player isn't there. The report counts both.
- **The report** goes beside it either way (`/tmp/dbat-new.sqlite3.report.txt`, or where `--report` says). Read it each
  time: what the game's boot found wrong; every player loaded as the login loads them, with what they carry; each pod
  and capsule house and what became of it; the keys, hatches and controls taken out; players whose place is now a
  pod's tile, or gone (they enter where mortals start); space made an Area (its tiles, each checked against its room,
  the exits and resets carried over, the zones deleted or kept, the players' places and buoys moved); each region made
  an Area the same way; the named places and where they lead; the last steps (the empty zones deleted, every room's
  resets checked to run as often as before); and script lines rewritten or changed by a rule, or left as they were. It holds players' names, so keep it private.
- **`--rehearse` then plays it:** the real server and Portal on what was migrated, logging in and playing, through a
  copyover, a reboot and a crash, as the tests' `dbat.harness.live` does. It says whether it passed, and the report
  gets what it printed.
- **The rules for the switch** (new zones and what holds them, rooms moved to other zones or deleted, planets, landing
  sites, space, regions, script lines) go in `py/src/dbat/migrate/spec.py`. Today they make space one Area of zone
  200, "Space" (from the old `surface.map`), with the wormholes as its zones, and put each Low Orbit room in its
  planet's zone; they make Namek's surface (rooms 10000 to 11599) one Area of zone 100, "Namekian Ocean", that wraps
  every way, and change one line of a script that tested for Namek by room numbers; the rest of the world comes over
  as it is.
- **A region becomes an Area by a rule,** a `RegionArea` in the spec's `areas`: its rooms (a range), the zone it goes
  in, the room it is laid out from and where that goes, its wrap (width and height, if it wraps), and any compass
  exits to fix to the grid. Each tile is made exactly as its room was and checked against it; an exit that disagrees
  with the layout, a Save Room or a pet shop stops it, listed. To pick the next region, survey
  a migrated database (below).
- **To look around the result yourself,** make a folder holding it as `dbat.sqlite3`, and start a server on it (`py/.venv/bin/python -m dbat -q -d that/folder`) with ports the live game isn't using.

**Switch day:**

1. A day or so before, stop building, so the last nightly report is what you'll get.
2. Shut the C++ server down (`shutdown die` in the game), so everything is saved and nothing changes.
3. Migrate its data folder once more, as above, and read the report.
4. Put the old folder aside and make the new one. The database is all the Python server needs; it makes the rest:

   ```sh
   mv data data-cpp
   mkdir data
   cp /tmp/dbat-new.sqlite3 data/dbat.sqlite3
   ```

5. Start the Python server and the Portal (see [below](#running-it-for-real-autorunsh-and-portalsh)). If players
   connected to the C++ on another port than 1280, put that port in `portal.toml` first.

**Keep `data-cpp`** somewhere safe and private: its `user/` files hold every password in plain text. It is the only way
back, as the C++ server can't read the new database. Going back means stopping the Python server and putting
`data-cpp` back as `data`, which loses everything since the switch.

### Importing the accounts (once)

For a world of your own, or to do the migration's steps one at a time. Accounts are kept in an SQLite database,
`dbat.sqlite3` in the data folder. A world from before that has them in text files (`user/*/*.usr`), and the server
won't start on it until they are imported. With the game shut down, from the folder the server starts in:

```sh
py/.venv/bin/python -m dbat.import_accounts data
```

It says how many accounts came in, and lists any customs files it couldn't use. All the accounts go in, or none.
Everyone's password still works.

- **The old files aren't changed.** To do it again, delete `data/dbat.sqlite3` (and `dbat.sqlite3-wal` and
  `dbat.sqlite3-shm` beside it, if they are there) and run it again. That also deletes every account made or changed
  since the first import.
- **The old `.usr` files still hold everyone's password in plain text.** The server no longer uses them: archive them
  somewhere safe, or delete them, once you're happy with the import.

### Converting the world (once)

The game keeps its world in the database (`data/dbat.sqlite3`, with the accounts): zones, rooms and their resets, mobs,
objects, shops, guilds, triggers, Areas, and the prototypes of Structures and Vehicles; and help, socials, assemblies,
the configuration and the text pages. It gets there from files:

- `data/world/zones/` holds zones, their rooms, and what resets put back in them, in JSON, one file per zone;
- `data/world/mobs/`, `objects/`, `shops/`, `guilds/` and `triggers/` hold the rest of the world, the same way;
- help (`text/help/`, the files its `index` names), socials (`misc/socials.new`, or `misc/socials`), assemblies
  (`etc/assemblies`), the configuration (`etc/config`), the text pages (`text/motd`, `text/news` and the rest), the
  level tables (`etc/levels`), the OLC's context help (`text/contexthelp`) and the invalid names (`misc/xnames`) are
  read from the files the game always had.

The players are in the same database: each player's file, the player index, their aliases, script variables,
introductions and sense memory, and the lockout list; what they carry and wear; what lies in houses; and the
Structures and Vehicles, with what lies on their tiles. They are read from the files the game always had
(`plrfiles/`, with its `index`, `plralias/`, `plrvars/`, `intro/`, `sense/`, `plrobjs/` and `house/`), and
`structures/` and `vehicles/`. So is the rest of what the game saves: the clock (`etc/time`), the mail
(`etc/plrmail`), the boards (`etc/boards/`), the bans (`etc/badsites`), the house records (`etc/hcontrol`), the
auction (`etc/auction`), the disabled commands (`disabled.cmds`), the toplist, and the logs players write to staff
(`misc/bugs`, `typos`, `ideas`, `request` and `customs`; the `file` command shows them). The server's own logs
(`log/`, `syslog`) stay files.

A world from before that has them in the old text files (`data/world/zon/`, `wld/`, `mob/`, `obj/`, `shp/`, `gld/` and
`trg/`), and the server won't start on it until it is converted and imported. With the game shut down, from the same
folder, the zones first:

```sh
py/.venv/bin/python -m dbat.convert_world data
py/.venv/bin/python -m dbat.convert_content data
py/.venv/bin/python -m dbat.import_world data
py/.venv/bin/python -m dbat.import_state data
```

The first two take under a minute each, compare what they wrote with the old files, and list anything in them that the
game couldn't use. The world's import takes about 20 seconds on a large world, the players' a few, and each reads
everything back to check it. Each puts in everything, or nothing. Import the accounts first: each player goes in as
the account's whose slots list them (or the one their file names), or with none, and what is a player's whose player
isn't there is left out.

- **The database is the world from then on,** and the players': the game, the editors and the admin panel save there,
  and the files aren't read again. To see them as files, for review or for git, write them out (`world/`, `plrfiles/`
  and the others in the folder given, as they were; help all in `text/help/help.hlp`, and the players' files as the
  Python game writes them, which reads the same as the C++'s):

  ```sh
  py/.venv/bin/python -m dbat.export data some/folder
  ```

- **To edit files by hand,** export them, edit them, and import that folder with the game shut down
  (`python -m dbat.import_world some/folder --database data/dbat.sqlite3`): it replaces the whole world in the
  database, and leaves the accounts and the players. `dbat.import_state` replaces the players the same way, and
  leaves the world.

- **The old files aren't changed,** and the game no longer reads them. Keep them somewhere safe until you're happy with
  the result.
- **It's one way.** The C++ server goes on reading the old files, so it won't see anything edited since.
- **To convert again,** delete the new folders (`data/world/zones/` for the first, the other five for the second), run
  them again, and import. That also loses every change made to the world since the first time.
- **A file with a mistake** isn't imported: the import says where, and changes nothing.
- **What the old files lost on a reboot is kept now:** a mob's experience and personality, and an object's timer, as
  medit and oedit set them.

### What Space would be as an Area (optional)

The migration (above) makes space's 40,000 rooms into one Area, "Space". On its own, `convert_space` only reports
what that Area would be, and writes nothing. On a converted world:

```sh
py/.venv/bin/python -m dbat.convert_space data
```

It takes a few seconds and checks every tile against its room. It counts the Area's Shapes, its overrides, the exits
out of space and the resets. It also lists what the Shapes reshaped: planets, stars and nebulae become plain Rounds,
close to the rooms but not always the same. It goes in the zone with the most space rooms, or the one `--zone` names.

### Reorganising the zones: the layout (optional until the switch)

The migration can replace the old zones (blocks of 100 numbers) with a tree of its own: the layout,
`py/src/dbat/migrate/zones.toml`. Each zone there has a number and a name, may be a planet's, may hold zones, and
takes rooms by their place (the part of a room's name before its first colon, `"Heaven's Gate Dojo"`) and, with
`connected = true`, the unnamed rooms reached from them without going through a door (never across a planet's edge).
A place whose rooms come in separate groups (three Gero's Labs: the old one, the Redux, the holodeck's) is picked a
group at a time, by one of its rooms: `{ place = "Gero's Lab", room = 7701 }`. It may name Areas, and give a
reset timing, builders, flags, gravity and levels; what it doesn't give comes from the old zone most of its rooms came
from. Rooms can also be given to a zone by number, `rooms = [1716, "1720-1729"]`: these go first, before places and
connection (the studio below writes them). The rooms no zone takes stay together by old zone, as "Unsorted: ..."
zones. The file's head says it all.

To make one, on a copy of the data as above:

```sh
py/.venv/bin/python -m dbat.migrate /tmp/dbat-copy /tmp/dbat-base.sqlite3 --replace --no-layout
py/.venv/bin/python -m dbat.migrate.zones_draft /tmp/dbat-base.sqlite3      # writes /tmp/zones_draft.toml
py/.venv/bin/python -m dbat.migrate.zones_try /tmp/dbat-base.sqlite3 /tmp/zones_draft.toml   # /tmp/zones_try.txt
```

To lay it out by hand, on a map, open the zone studio on that database and the layout (the draft, or
`py/src/dbat/migrate/zones.toml`; it needn't exist yet):

```sh
py/.venv/bin/python -m dbat.migrate.zones_studio /tmp/dbat-base.sqlite3 /tmp/zones_draft.toml
```

It prints an address on 127.0.0.1 (with a key; open it in a browser) and serves a page: the new zones' tree on the
left, the rooms laid out by their exits in the middle (a planet, an old zone, a new zone, a place, or everything; by
new zone's colour, or old zone's, sector's, place's, or how each was placed; old and new zones' borders if you like),
and the room or Area clicked, what's wrong, the try's report and the file on the right. Pick rooms by clicking
(shift-click adds), a shift-dragged box, a flood from a room (stopping at doors, other zones, a planet's edge, one-way
exits, as you tick), or Select (a place or one group of it, an old zone, numbers, a sector, a room flag); then give
them to a zone or make a new zone of them. Click a zone in the tree to see what it holds (double-click to show it on
the map); zones are made, dragged into other zones, renumbered, set up and deleted there, and an Area is dragged onto
its zone. A grey zone is a leftover (what no zone takes of an old zone): change it in any of those ways and it is
written into the layout first, with its rooms by number. Each change edits the file as you would (your comments stay; a whole place
goes in as its name, a group of one as a pick, other rooms by number) and the page shows at once where everything
goes. Undo and Redo work while it runs; Save writes the file and keeps the last one as `.bak`. The database is never
written.

Edit the draft and try it again as often as you like; each try takes seconds and changes nothing. `zones_try.txt` has
the new tree, how every room got where it is, the leftovers, the rooms whose resets or planet change, every
`zoneecho` (which zone hears it before and after: a message once echoed into each of several old zones may now be
heard several times in one, and a `ScriptLine` in the spec can drop the repeats), and the zones that grew around
STAY_ZONE mobs. When it's right, copy it to `py/src/dbat/migrate/zones.toml`: the migration then applies it (or
`--layout FILE` names another). In the game, `game zones` shows the tree, `game zones <n>` a zone's rooms by place,
its Areas and its zones, and `game zones <n> tree` its part of the tree.

### What else could be an Area: the survey (optional)

On a database the migration made (it is only read):

```sh
py/.venv/bin/python -m dbat.migrate.survey /tmp/dbat-new.sqlite3
```

It takes a few seconds and writes `survey.txt` beside the database (or where `--out` says), with world content only.
It lists the clusters of open ground (rooms whose look 5 or more rooms share, joined by exits that lead both ways, 25
rooms or more), ranked by how many rooms each override would stand for; then the passages (rooms of any look joined
by such exits with no door, 25 rooms or more: paths, roads and halls), ranked by the exits an Area would drop; and
then every zone. For each, it gives the size, whether it wraps, whether its room numbers make a regular grid, the
exits that disagree with the layout, and the Boxes, overrides, exits in and out, resets and triggers its Area would
have, with the overrides counted by what needs them: what they hold, an exit out or a door, a look no Box gives, or
only a way blocked (a neighbour on the grid the room didn't lead to). A cluster worth making an Area
becomes a `RegionArea` in the spec. `py/.venv/bin/python -m dbat.convert_area` reports on one region the same way
(`--help` gives its arguments).

### Ships and houses as Structures and Vehicles, as a test (optional)

The migration (above) does this for real, with each pod where it stood and its rooms gone. On its own, the players'
ships and houses can be made into Structures and Vehicles, beside the rooms they are today, to try them out on real
data. Nothing in the game uses them yet: they stand nowhere, and the rooms and the ship objects stay. On a
converted world, its players imported too (it needs them, for whose each is), with the game shut down:

```sh
py/.venv/bin/python -m dbat.convert_property data
```

It takes a few seconds and saves a prototype for each capsule house kind and each ship model in the database, and a
Vehicle for each player ship and a Structure for each other house with what lay in its rooms. Every tile is
checked against its room, and every object against its room's, before anything is written; it prints counts only, and
what it left out. A ship's owner comes from its house records (none, for an "unowned" one), and whoever holds its key
is authorized. To make them again, delete them and the prototypes in the admin panel. Staff can visit one with `goto #V1`.

New ones need no conversion: an Admin makes a prototype in the admin panel, and then one of it, standing where they
are, with `structure make <prototype> [owner]` or `vehicle make <prototype> [owner]`.

### Starting the game

The game is two processes: the **server**, which is the game itself, and the **Portal**, which telnet players connect
to. From the root of the repository, each in a terminal of its own:

```sh
py/.venv/bin/python -m dbat -q
py/.venv/bin/python -m dbat.portal
```

Then connect to port 1280 with any MUD client, or `telnet localhost 1280`. The server boots the world in `data/`, which
takes about 20 seconds on a large world. Either can be started first. In VS Code, "Debug the server and the Portal"
starts both under the debugger. To keep them running, see [below](#running-it-for-real-autorunsh-and-portalsh).

The server's options:

| Option | Meaning |
|---|---|
| `-d DIR` | Use DIR as the world directory (default `data`) |
| `-q` | Quick boot: don't scan the rent files for object limits |
| `-r` | Restricted: no new players |
| `-m` | Mini-MUD mode |
| `-s` | Leave out the special procedures |
| `-c` | Syntax check: boot the world, check it, and exit |
| `-o FILE` | Log to FILE instead of stderr |

The server stops cleanly on `SIGTERM`, `SIGINT` or `SIGHUP`, saving everyone first. In the game, `copyover` restarts it
in place, and `shutdown reboot` ends it for `autorun.sh` to start again. Players stay connected to the Portal through
both.

Settings of the server's own (its port, its data folder, the log) can go in a `dbat.toml` in the folder it starts in:
[`py/dbat.toml.example`](py/dbat.toml.example) lists them. None are needed. They and the line are all it goes by for
its data folder and log: the configuration is in the database, inside that folder, so cedit's are no longer used. Its clients, the Portal among them, reach it
on its web port, 4080 unless `web_port` says otherwise, over a WebSocket that speaks the `dbat.v1` protocol
(`PORT_HISTORY.md` §8.24). Only this machine can reach that port unless `web_ip` opens it.

### The REST API

The web port also has a REST API, under `/api/v1`, for registering, logging in, listing an account's characters and
getting a ticket to play one. `http://127.0.0.1:4080/api/v1/openapi.json` describes it, for a tool that reads OpenAPI,
and `PORT_HISTORY.md` §8.25 explains it. To log in that way and go straight into the game, from `py/`:

```sh
.venv/bin/python -m dbat.harness.play --user NAME
```

Passwords travel over the web port, so give it TLS, or a proxy that has it, before opening it beyond this machine.

### The admin panel

Staff edit the world in a browser, at `http://127.0.0.1:4080/admin/`, signing in with their **account's** name and
password: zones, rooms (with their exits, resets and triggers), Areas, mobs, objects, shops, guilds, triggers, houses,
help entries, socials, assemblies, the text pages, the game's configuration, and single objects in the game, as each
telnet editor does. Each change is live at once, saved as its editor saves it, and recorded in a history it can be
undone from (the editors' saves are in it too). The telnet editors stay, and characters keep their admin levels: the
panel goes by the account's own level.

- **Who may:** what a zone holds (its rooms and Areas), a Builder, for the zones that name one of the account's
  characters as a builder, and an Admin or higher, for every zone. Mobs, objects, shops, guilds and triggers belong to
  no zone: any Builder or higher edits them. Only an Admin
  or higher edits the prototypes of Structures and Vehicles and the Structures and Vehicles themselves (their owner,
  authorized players, place and prototype). The rest go by their telnet editor's level: help an Immortal, socials a
  Builder, assemblies a God, each text page tedit's level for it, the configuration and objects in the game an
  Implementor. Only an Implementor makes zones, changes a zone's range, or changes an account's level.
- **The configuration** and **the house records** are saved in the database only if
  OLC saves itself (cedit's "Operation options"), as the editors do; otherwise `saveall` saves them.
- **The first boot** gives each account the highest admin level among its characters, so an account with an
  Implementor character is an Implementor. That level is the account's from then on: changing a character's level
  later doesn't change it.
- **To make an account an Implementor** (the first one, or if none is left), from the root of the repository:

  ```sh
  py/.venv/bin/python -m dbat.staff_level data NAME implementor
  ```

  LEVEL can be `mortal`, `immortal`, `builder`, `god`, `vice_admin`, `greater_god` or `implementor`, or 0 to 6.
- **After that,** an Implementor changes levels through the API (the page has no screen for it yet):

  ```sh
  TOKEN=$(curl -s localhost:4080/api/v1/auth/login -H 'Content-Type: application/json' \
    -d '{"name": "YOU", "password": "..."}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
  curl -X PUT localhost:4080/api/v1/admin/accounts/NAME/level -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/json' -d '{"level": 2}'
  ```

The page fetches nothing from outside: its form library, json-editor, is kept in
[`py/src/dbat/web/admin/vendor/`](py/src/dbat/web/admin/vendor/README.md). Like the REST API, it sends passwords, so
give the web port TLS before opening it beyond this machine.

### The Portal

The Portal holds the telnet players' connections. When the game server restarts, or crashes, its players stay
connected: they're told that the world shimmers, and are put back where they were once the server is up, with any
commands they typed meanwhile.

**Settings.** It needs none to run beside the server. To change its port (1280), add TLS, or reach a server elsewhere,
copy [`py/portal.toml.example`](py/portal.toml.example) to `portal.toml` in the root of the repository.

**On another machine,** the Portal's address must be named in the server's `trusted_proxies`, or every player seems to
come from that one address. Name no more than that: whatever is named can claim to be anyone's address, which bans go
by.

**Good to know**

- `shutdown die` and `shutdown pause` tell the Portal's players that the game has closed, and disconnect them. After
  any other end they're kept for 10 minutes (`hold_time`).
- Restarting the Portal itself does disconnect its players. Their characters stay in the game a while, and they log in
  again.
- Its log says at the start whether it found the game server, and whether the server believes the addresses it gives.

### Backing up

Back up the whole `data/` folder. The database in it can't safely be copied as a file while the game runs; make a copy
of it with SQLite's own command, and keep that with the rest:

```sh
sqlite3 data/dbat.sqlite3 ".backup 'game-backup.sqlite3'"
```

It holds everyone's email address, and the players, so keep the copy private. To restore it, shut the game down, put
the copy in place of `data/dbat.sqlite3`, and delete `dbat.sqlite3-wal` and `dbat.sqlite3-shm` if they are there.
Saving a player, what they carry, a house or the house records no longer leaves a `.bak` of the last file beside it:
each save is whole, or not at all.

### Running it for real: `autorun.sh` and `portal.sh`

`autorun.sh` runs the server in a loop, restarting it after a crash or a reboot and filing its log under `log/`. It
runs the C++ server unless told otherwise; to run the Python one, put this in `.env` at the root of the repository:

```sh
SERVER="py/.venv/bin/python -m dbat"
```

`portal.sh` does the same for the Portal, whose log is `log/portal`. Run both:

```sh
./autorun.sh &
./portal.sh &
```

`.env` can also set `FLAGS`, the server's options (default `-q`), and `PORT`, which only the C++ server uses. To restart
only the Portal, for an update, use `./portal.sh restart`. To stop it for good, send `portal.sh` a `SIGTERM`.

**Updating from a version whose server had a telnet port of its own:**

- Take `port` and `bind_ip` out of `dbat.toml` if they're there (and `DBAT_PORT` and `DBAT_BIND_IP` out of the
  environment). The server won't start with them in the file.
- The Portal's port is 1280. If yours was another, put it in `portal.toml` as `port`, so players needn't change theirs.
- `shutdown reboot` or `copyover` then brings in the new version. Players on the Portal stay connected; anyone still on
  the old telnet port is disconnected.

In the game, `shutdown reboot` restarts the server after 5 seconds (after a crash, it is a minute), `shutdown die` stops it for good, and `shutdown
pause` holds it until the `pause` file is removed.

The C++ server can still run the same world, but it only knows the old files of accounts, zones and rooms: it won't see
an account, a password or a character slot added or changed since the import, or a room or zone edited since the world
was converted.

## Running the tests

The tests live in `py/` and run with uv:

```sh
cd py
uv run pytest              # the quick tests, about 30 seconds
uv run pytest -m slow      # the big case drivers, about 20 minutes
uv run pytest -m ""        # everything
```

The slow tier also drives the admin page in headless Firefox, through geckodriver, if both are installed; without
them that test is skipped.

They compare the game with **recorded reference output**, in `py/tests/reference/`. About 430,000 cases cover every
command, every attack and technique, the login and character creation menus, the OLC editors, every DG Script
trigger, bot play sessions, and loading and saving the world. Each case's output must match its recording byte for
byte.

### Running one set on its own

Each set has a driver that reports the cases that differ and the first line where each one parts:

```sh
uv run python -m dbat.harness.commands          # every command (or name one: ... commands look)
uv run python -m dbat.harness.techniques        # every attack and scene
uv run python -m dbat.harness.login             # the login and chargen journeys
uv run python -m dbat.harness.olc               # the OLC editors
uv run python -m dbat.harness.bot               # the bot journals, with a save-and-reboot round trip
uv run python -m dbat.harness.scripts fixture   # every trigger (also: synthetic)
uv run python -m dbat.harness.reference         # loading and saving the world
uv run python -m dbat.harness.both              # the login journeys, over telnet and dbat.v1 at once
uv run python -m dbat.harness.live              # a real server and Portal: login, copyover, crash, shutdown
```

### When a change is meant to change the output

A change that only restructures code must leave every case the same. When a change *should* change what the game
does, record the new output, look it over, and commit it with the code:

```sh
uv run python -m dbat.harness.commands --record   # or any other driver; scripts: ... scripts fixture --record
git diff py/tests/reference
```

The reference files are compressed. To make `git diff` show them as text, run this once in your clone:

```sh
git config diff.zstd.textconv "zstd -dcq"
```

### Checks on the real world

The world in `data/` isn't in the repository, so the checks that use it are opt-in. Point `DBAT_REAL_DATA` at a
copy of it (it is only ever read); its reference is kept beside it, in `DIR.reference`:

```sh
DBAT_REAL_DATA=/path/to/copy/data uv run python -m dbat.harness.scripts real --record   # once, to make it
DBAT_REAL_DATA=/path/to/copy/data uv run pytest tests/test_scripts.py tests/test_reference.py
```

### Lint, format and types

```sh
uv run ruff check
uv run ruff format
uv run pyright
```

## Repository layout

| Path | What's there |
|---|---|
| `py/src/dbat/` | The Python game server |
| `py/src/dbat/harness/` | The test drivers |
| `py/tests/` | The tests and their reference output |
| `libs/dbat/`, `apps/server/` | The C++ server (frozen) and its tests |
| `libs/dbat/tests/scenes/`, `libs/dbat/tests/fixtures/world/` | The test cases and the small test world, shared by both |
| `tools/` | Development scripts (see [tools/README.md](tools/README.md)) |
| `doc/` | The CircleMUD documentation and the old READMEs |
| `py/src/dbat/portal/` | The Portal |
| `autorun.sh`, `portal.sh` | Run the server, and the Portal, in a restart loop |

## Building the C++ server

Only needed as a fallback, or to convert old binary files the Python server doesn't read (the old mail and house
formats: boot the C++ server once on that world and shut it down cleanly). It needs CMake 3.31 or newer and a
compiler with C++26 support, such as a recent g++.

```sh
cmake --preset release
cmake --build --preset release --target dbat_server -j
```

That builds `build-release/bin/dbat`, which `autorun.sh` runs by default.

## Further reading

- [PYTHON_PORT.md](PYTHON_PORT.md): how the Python game works, and what comes next.
- [PORT_HISTORY.md](PORT_HISTORY.md): how the port was done, piece by piece, and the decisions behind it.
- [CHANGELOG_GAMEPLAY.md](CHANGELOG_GAMEPLAY.md) and [CHANGELOG_CODEBASE.md](CHANGELOG_CODEBASE.md).
- [doc/README.old.txt](doc/README.old.txt): CircleMUD's original README, and [doc/README.ziz](doc/README.ziz): the
  list of patches the code started from, with their authors.

## License

See [LICENSE](LICENSE), and CircleMUD's license in [doc/license.txt](doc/license.txt).
