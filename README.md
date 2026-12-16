# Dragon Ball Advent Truth

Dragon Ball Advent Truth (DBAT) is a MUD: a text-based multiplayer game played over telnet. It grew out of
[CircleMUD](https://www.circlemud.org/) 3.1, with DG Scripts, Oasis OLC and much more added over the years.

The game server is written in **Python**. It is a faithful port of the original C++ server: it plays the same game,
down to the dice rolls, and reads and writes the same files, except that accounts are now in a database. The C++
server is still in the repository, frozen, as a fallback and as the reference the port was checked against.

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

### Importing the accounts (once)

Accounts are kept in an SQLite database, `dbat.sqlite3` in the data folder. A world from before that has them in text
files (`user/*/*.usr`), and the server won't start on it until they are imported. With the game shut down, from the
folder the server starts in:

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

### Starting the server

From the root of the repository:

```sh
py/.venv/bin/python -m dbat -q 1280
```

That boots the world in `data/` and listens for telnet connections on port 1280 (with no port given, the world's
config decides). Connect with any MUD client or `telnet localhost 1280`. The boot takes about 20 seconds on a large
world.

| Option | Meaning |
|---|---|
| `-d DIR` | Use DIR as the world directory (default `data`) |
| `-q` | Quick boot: don't scan the rent files for object limits |
| `-r` | Restricted: no new players |
| `-m` | Mini-MUD mode |
| `-s` | Leave out the special procedures |
| `-c` | Syntax check: boot the world, check it, and exit |
| `-o FILE` | Log to FILE instead of stderr |

The server stops cleanly on `SIGTERM`, `SIGINT` or `SIGHUP`, saving everyone first. `copyover` (in the game)
restarts it without dropping any telnet player's connection. With [the Portal](#the-portal) in front, players stay
connected through a reboot or a crash too.

Settings of the server's own (ports, addresses, the log) can go in a `dbat.toml` in the folder it starts in:
[`py/dbat.toml.example`](py/dbat.toml.example) lists them. One of them, `web_port`, opens a WebSocket for clients that
speak the `dbat.v1` protocol (`PYTHON_PORT.md` §8.24). With `web_port = 4080` set, and from `py/`,
`.venv/bin/python -m dbat.harness.play` plays over it. A restart closes these clients; one that came in with a play
ticket, as below, can take its session up again once the server is back.

### The REST API

The web port also has a REST API, under `/api/v1`, for registering, logging in, listing an account's characters and
getting a ticket to play one. `http://127.0.0.1:4080/api/v1/openapi.json` describes it, for a tool that reads OpenAPI,
and `PYTHON_PORT.md` §8.25 explains it. To log in that way and go straight into the game, from `py/`:

```sh
.venv/bin/python -m dbat.harness.play --user NAME
```

Passwords travel over the web port, so give it TLS, or a proxy that has it, before opening it beyond this machine.

### The Portal

The Portal is a second process that holds the telnet players' connections. When the game server restarts, or crashes,
its players stay connected: they're told that the world shimmers, and are put back where they were once the server is
up, with any commands they typed meanwhile. The server's own telnet port still works beside it.

1. **The game server** needs a web port, and to take the Portal's word for where players connect from. In `dbat.toml`:

   ```toml
   web_port = 4080
   trusted_proxies = "127.0.0.1"
   ```

   Name only the Portal's address there: whatever is named can claim to be anyone's address, which bans go by.
2. **The Portal** needs no settings to run on the same machine, on port 4001. To change its port, add TLS, or reach a
   server elsewhere, copy [`py/portal.toml.example`](py/portal.toml.example) to `portal.toml` in the root of the
   repository.
3. **Run both**, from the root of the repository:

   ```sh
   ./autorun.sh &
   ./portal.sh &
   ```

   `portal.sh` starts the Portal again if it crashes. Its log is `log/portal`, which says at the start whether it
   found the game server, and whether the server believes it.

In VS Code, "Debug the server and the Portal" starts both under the debugger, with these settings already made.

Connect to port 4001 and log in as usual. To try it for real, use `shutdown reboot` in the game: you should be back in
your room in about 25 seconds, still connected.

**Moving your players to it.** To have the Portal answer at the address players already use, shut the game down, stop
`autorun.sh`, then:

- in `.env`, give the server another port (`PORT=1281`);
- in `dbat.toml`, set `bind_ip = "127.0.0.1"`, so that only this machine can use that port;
- in `portal.toml`, set `port = 1280`;
- start both again. To go back, undo the three and leave out `portal.sh`.

**Good to know**

- `shutdown die` and `shutdown pause` tell the Portal's players that the game has closed, and disconnect them. After
  any other end they're kept for 10 minutes (`hold_time`).
- After a crash, `autorun.sh` waits a minute before it starts the server again.
- Restarting the Portal itself (`./portal.sh restart`, for an update) does disconnect its players. Their characters stay
  in the game a while, and they log in again.
- To stop the Portal for good, send `portal.sh` a `SIGTERM`.

### Backing up

Back up the whole `data/` folder. The database in it can't safely be copied as a file while the game runs; make a copy
of it with SQLite's own command, and keep that with the rest:

```sh
sqlite3 data/dbat.sqlite3 ".backup 'accounts-backup.sqlite3'"
```

It holds everyone's email address, so keep the copy private. To restore it, shut the game down, put the copy in place of
`data/dbat.sqlite3`, and delete `dbat.sqlite3-wal` and `dbat.sqlite3-shm` if they are there.

### Running it for real: `autorun.sh`

`autorun.sh` runs the server in a loop, restarting it after a crash or a reboot and filing its log under `log/`. It
runs the C++ server unless told otherwise; to run the Python one, put this in `.env` at the root of the repository:

```sh
SERVER="py/.venv/bin/python -m dbat"
```

`.env` can also set `PORT` (default 1280) and `FLAGS` (default `-q`). Then:

```sh
./autorun.sh &
```

In the game, `shutdown reboot` restarts the server after 5 seconds, `shutdown die` stops it for good, and `shutdown
pause` holds it until the `pause` file is removed.

The C++ server can still run the same world, but it only knows the old account files: it won't see an account, a
password or a character slot added or changed since the import.

## Running the tests

The tests live in `py/` and run with uv:

```sh
cd py
uv run pytest              # the quick tests, about 30 seconds
uv run pytest -m slow      # the big case drivers, about 20 minutes
uv run pytest -m ""        # everything
```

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

- [PYTHON_PORT.md](PYTHON_PORT.md): how the port was done, the decisions behind it, and what comes next.
- [CHANGELOG_GAMEPLAY.md](CHANGELOG_GAMEPLAY.md) and [CHANGELOG_CODEBASE.md](CHANGELOG_CODEBASE.md).
- [doc/README.old.txt](doc/README.old.txt): CircleMUD's original README, and [doc/README.ziz](doc/README.ziz): the
  list of patches the code started from, with their authors.

## License

See [LICENSE](LICENSE), and CircleMUD's license in [doc/license.txt](doc/license.txt).
