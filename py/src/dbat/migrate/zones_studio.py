"""The zone studio: laying out the new zones by hand, on a map (README.md, "Reorganising the zones").

    python -m dbat.migrate.zones_studio DATABASE [LAYOUT] [--port N]

DATABASE is one `python -m dbat.migrate OLD NEW --no-layout` made: it is read once, never written. LAYOUT is the
layout's file (dbat/migrate/zones.toml if not given; it needn't be there yet). It serves a page on 127.0.0.1
(web/zones_studio/) that shows the world's rooms laid out by their exits, a planet or a zone at a time, coloured by
the zone the layout gives each, beside the new zones' tree; rooms picked on it (by clicking, a box, a flood through
exits, or a place, old zone, numbers, sector or flag) are given to a zone, and zones made, moved, renumbered, set up
and deleted. Each change is an edit of the file (migrate/layout_edit.py: comments kept, the most lasting form), and
the page shows at once where everything now goes, what is wrong, and the report's zone sections (zones_try's). Undo
and redo are kept while it runs; Save writes the file (the last one kept as LAYOUT.bak).

Only the page it prints the address of (with its key, a random one each time) may use it, so no other web page can."""

import argparse
import secrets
import shutil
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, cast

from pydantic import BaseModel

from dbat.entities.areas import STEPS
from dbat.migrate.layout import (
    LAYOUT_FILE,
    Layout,
    LayoutError,
    layout_zones,
    planet_of,
    room_numbers,
)
from dbat.migrate.layout_edit import EDITS, Known, LayoutDocument
from dbat.migrate.zones import Rezoned, study, zones_text
from dbat.net.colour import uncoloured
from dbat.storage.world_json import AreaFile, ZoneFile
from dbat.storage.world_store import WorldKind
from dbat.systems.room_layout import lay_out_by, packed
from dbat.vnum import room_vnum

__all__ = ["STUDIO_PAGE", "Studio", "main", "studio_app"]

STUDIO_PAGE = Path(__file__).parent.parent / "web" / "zones_studio"
ADMIN_PAGE = Path(__file__).parent.parent / "web" / "admin"  # (its maps, which the studio's page uses)
KEY_HEADER = "x-studio-key"
_WAYS = {d.name.lower(): d for d in STEPS}
_KINDS: tuple[WorldKind, ...] = ("zones", "areas", "triggers", "mobs")


@dataclass(slots=True)
class Studio:
    """The world (the database's documents, read once), the layout's file as it is being edited, what it does to the
    world (study()), and the undo and redo kept."""

    documents: Mapping[WorldKind, list[BaseModel]]
    path: Path
    doc: LayoutDocument = field(init=False)
    known: Known = field(init=False)
    done: Rezoned = field(init=False)
    saved: str = field(init=False)
    undo: list[str] = field(default_factory=list[str])
    redo: list[str] = field(default_factory=list[str])
    _laid: dict[str, dict[str, Any]] = field(default_factory=dict[str, dict[str, Any]])

    def __post_init__(self) -> None:
        self.saved = self.path.read_text(encoding="utf-8") if self.path.is_file() else ""
        self.doc = LayoutDocument(self.saved)
        self.known = Known.of(self.zones)
        self.done = study(self.doc.layout, self.documents)

    @property
    def zones(self) -> list[ZoneFile]:
        return cast("list[ZoneFile]", self.documents.get("zones", []))

    @property
    def areas(self) -> list[AreaFile]:
        return cast("list[AreaFile]", self.documents.get("areas", []))

    # ---- what the page reads ----

    def world(self) -> dict[str, Any]:
        """Every room (number, name, place, sector, flags, old zone, old planet, exits: each way to [where, door]),
        the old zones, the places and their groups, the Areas, the planets."""
        by_number = {z.number: z for z in self.zones}
        rooms: list[dict[str, Any]] = []
        for z in self.zones:
            planet = planet_of(z, by_number)
            for r in z.rooms:
                rooms.append({
                    "n": r.number, "name": uncoloured(r.name), "place": self.known.place.get(r.number),
                    "sector": r.sector, "flags": r.flags, "old": z.number, "planet": planet,
                    "exits": {way: [e.to, e.door] for way, e in r.exits.items()},
                })  # fmt: skip
        return {
            "file": str(self.path),
            "rooms": rooms,
            "old_zones": [
                {"number": z.number, "name": uncoloured(z.name), "parent": z.parent, "planet": planet_of(z, by_number)}
                for z in self.zones
            ],
            "places": {key: {"name": self.known.spelled[key], "groups": g} for key, g in self.known.groups.items()},
            "areas": [{"number": a.number, "name": a.name, "old": a.zone} for a in self.areas],
            "planets": sorted({z.planet for z in self.zones if z.planet}),
        }

    def laid(self, scope: str) -> dict[str, Any]:
        """The rooms of a scope laid out by their exits (room_layout's, the pieces packed): "all", "planet:<key>"
        ("planet:" those on none), "old:<zone>", "new:<zone>" (and the zones in it), "place:<key>"."""
        if scope in self._laid:
            return self._laid[scope]
        members = self._members(scope)
        exits = {
            r.number: {
                way: to
                for name, e in r.exits.items()
                if (way := _WAYS.get(name)) is not None and isinstance(to := e.to, int)
            }
            for z in self.zones
            for r in z.rooms
        }

        def exits_of(n: room_vnum) -> dict[Any, room_vnum | None]:
            return {way: room_vnum(to) for way, to in exits.get(n.value, {}).items()}

        out: dict[str, Any] = {"at": {}, "pieces": 0}
        if members:
            laid = packed(lay_out_by(exits_of, room_vnum(min(members)), {room_vnum(n) for n in members}))
            out = {
                "at": {str(n.value): [c.x, c.y, c.z] for n, c in laid.at.items()},
                "pieces": len(set(laid.piece.values())),
            }
        if not scope.startswith("new:"):  # (a new zone's rooms change with each edit)
            self._laid[scope] = out
        return out

    def _members(self, scope: str) -> set[int]:
        kind, _, what = scope.partition(":")
        by_number = {z.number: z for z in self.zones}
        match kind:
            case "all":
                return set(self.known.rooms)
            case "planet":
                return {r.number for z in self.zones if (planet_of(z, by_number) or "") == what for r in z.rooms}
            case "old":
                return {r.number for z in self.zones if str(z.number) == what for r in z.rooms}
            case "place":
                return self.known.of_place(what.lower())
            case "new":
                zones = self._under(int(what)) if what.lstrip("-").isdigit() else set[int]()
                return {n for n, zn in self.done.planned.zone_of.items() if zn in zones}
            case _:
                raise LayoutError([f"there is no scope {scope!r}"])

    def _under(self, number: int) -> set[int]:
        """The zone and the zones in it, however deep (by the tree the page is shown)."""
        parent = {z["number"]: z["parent"] for z in self.tree()}
        out = {number}
        changed = True
        while changed:
            more = {n for n, p in parent.items() if p in out and n not in out}
            out |= more
            changed = bool(more)
        return out

    def tree(self) -> list[dict[str, Any]]:
        """The new zones, a zone before the zones in it, then the leftover zones: each's number, name, parent, planet,
        rooms, Areas (by name), whether it is a leftover, and its settings as the file has them."""
        planned = self.done.planned
        rooms: dict[int, int] = {}
        for zn in planned.zone_of.values():
            rooms[zn] = rooms.get(zn, 0) + 1
        areas: dict[int, list[str]] = {}
        names = {a.number: a.name for a in self.areas}
        for a, zn in planned.area_zone.items():
            areas.setdefault(zn, []).append(names.get(a, f"#A{a}"))
        out: list[dict[str, Any]] = []
        for z, parent in layout_zones(self.doc.layout):
            settings = z.model_dump(mode="json", exclude={"zone", "places", "rooms", "areas", "grows"},
                                    exclude_none=True)  # fmt: skip
            out.append({
                "number": z.number, "name": z.name, "parent": parent.number if parent else None, "planet": z.planet,
                "rooms": rooms.get(z.number, 0), "areas": sorted(areas.get(z.number, [])), "leftover": False,
                "settings": {**settings, "connected": z.grows}, "places": [_place(p) for p in z.places],
                "by_hand": len(set(room_numbers(z.rooms))),
            })  # fmt: skip
        for z in planned.leftovers:
            out.append({
                "number": z.number, "name": z.name, "parent": planned.leftover_parent.get(z.number), "planet": None,
                "rooms": rooms.get(z.number, 0), "areas": sorted(areas.get(z.number, [])), "leftover": True,
                "settings": {}, "places": [], "by_hand": 0,
            })  # fmt: skip
        return out

    def state(self) -> dict[str, Any]:
        """Where the layout as it stands puts every room and Area, the tree, what is wrong, the report, the file."""
        planned = self.done.planned
        return {
            "zone_of": {str(n): zn for n, zn in planned.zone_of.items()},
            "how": {str(n): how for n, how in planned.how.items()},
            "area_zone": {str(a): zn for a, zn in planned.area_zone.items()},
            "zones": self.tree(),
            "leftovers": self.doc.layout.leftovers,
            "problems": planned.problems,
            "report": "\n".join(zones_text(self.done)),
            "text": self.doc.text(),
            "unsaved": self.doc.text() != self.saved,
            "undo": len(self.undo),
            "redo": len(self.redo),
        }

    def area(self, number: int) -> dict[str, Any]:
        found = next((a for a in self.areas if a.number == number), None)
        if found is None:
            raise LayoutError([f"there is no Area {number}"])
        return found.model_dump(mode="json")

    # ---- what the page changes ----

    def edit(self, edits: list[Any]) -> dict[str, Any]:
        """The edits made (all or none: LayoutError), as one step to undo."""
        before = self.doc.text()
        self._set(lambda: self.doc.apply(EDITS.validate_python(edits), self.known))
        self.undo.append(before)
        self.redo.clear()
        return self.state()

    def step_back(self) -> dict[str, Any]:
        if self.undo:
            self.redo.append(self.doc.text())
            text = self.undo.pop()
            self._set(lambda: self._load(text))
        return self.state()

    def step_on(self) -> dict[str, Any]:
        if self.redo:
            self.undo.append(self.doc.text())
            text = self.redo.pop()
            self._set(lambda: self._load(text))
        return self.state()

    def save(self) -> dict[str, Any]:
        """The file written, the one it replaces kept beside it as .bak."""
        if self.path.is_file():
            shutil.copyfile(self.path, self.path.with_name(self.path.name + ".bak"))
        text = self.doc.text()
        self.path.write_text(text, encoding="utf-8")
        self.saved = text
        return self.state()

    def _load(self, text: str) -> Layout:
        self.doc = LayoutDocument(text)
        return self.doc.layout

    def _set(self, change: Callable[[], Layout]) -> None:
        layout = change()
        self.done = study(layout, self.documents)


def _place(p: object) -> object:
    return p.model_dump() if isinstance(p, BaseModel) else p


def studio_app(studio: Studio, key: str) -> Any:
    """The studio's page (web/zones_studio/, and web/admin/ for its maps) and its API, /api/*: every call with the
    key in the x-studio-key header."""
    from fastapi import APIRouter, Body, Depends, FastAPI, Header, HTTPException
    from fastapi.middleware.gzip import GZipMiddleware
    from fastapi.responses import JSONResponse, RedirectResponse
    from starlette.staticfiles import StaticFiles

    from dbat.net.web import page_policy

    def check(given: Annotated[str | None, Header(alias=KEY_HEADER)] = None) -> None:
        if given is None or not secrets.compare_digest(given, key):
            raise HTTPException(403, "The key is wrong: open the address the studio printed.")

    def answer(work: Callable[[], Any]) -> Any:
        try:
            return work()
        except LayoutError as e:
            return JSONResponse({"problems": e.problems}, status_code=422)
        except ValueError as e:  # (an edit that isn't one)
            return JSONResponse({"problems": [str(e)]}, status_code=422)

    app = FastAPI(title="The zone studio", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(GZipMiddleware)  # (the world is some megabytes)
    api = APIRouter(prefix="/api", dependencies=[Depends(check)])

    async def laid(scope: str) -> Any:
        return answer(lambda: studio.laid(scope))

    async def area(number: int) -> Any:
        return answer(lambda: studio.area(number))

    async def edit(edits: Annotated[list[Any], Body(embed=True)]) -> Any:
        return answer(lambda: studio.edit(edits))

    async def world() -> Any:
        return studio.world()

    async def state() -> Any:
        return studio.state()

    async def undo() -> Any:
        return studio.step_back()

    async def redo() -> Any:
        return studio.step_on()

    async def save() -> Any:
        return studio.save()

    async def home() -> Any:
        return RedirectResponse("/studio/")

    for path, call, method in (("/world", world, "GET"), ("/state", state, "GET"), ("/laid", laid, "GET"),
                               ("/area/{number}", area, "GET"), ("/edit", edit, "POST"), ("/undo", undo, "POST"),
                               ("/redo", redo, "POST"), ("/save", save, "POST")):  # fmt: skip
        api.add_api_route(path, call, methods=[method])
    app.include_router(api)
    app.add_api_route("/", home, methods=["GET"])
    app.mount("/studio", page_policy(StaticFiles(directory=STUDIO_PAGE, html=True)), name="studio")
    app.mount("/admin", page_policy(StaticFiles(directory=ADMIN_PAGE)), name="admin")
    return app


def load(database: Path) -> dict[WorldKind, list[BaseModel]]:
    """The documents the studio needs, read from the database (never written)."""
    from dbat.database.engine import open_database
    from dbat.database.world import SqlWorld

    engine = open_database(str(database))
    try:
        store = SqlWorld(engine)
        return {kind: store.all(kind) for kind in _KINDS}
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m dbat.migrate.zones_studio", description=(__doc__ or "").split(":")[0]
    )
    parser.add_argument("database", type=Path, help="a database migrated without a layout (--no-layout)")
    parser.add_argument(
        "layout", type=Path, nargs="?", default=LAYOUT_FILE, help="the layout (dbat/migrate/zones.toml)"
    )
    parser.add_argument("--port", type=int, default=8765, help="the port on 127.0.0.1 (8765)")
    args = parser.parse_args(argv)
    if not args.database.is_file():
        print(f"There is no database {args.database}.", file=sys.stderr)
        return 1
    from dbat.database.engine import DatabaseError

    try:
        studio = Studio(load(args.database.resolve()), args.layout.resolve())
    except LayoutError as e:
        print("The layout is wrong:\n" + "\n".join(f"  {p}" for p in e.problems), file=sys.stderr)
        return 1
    except DatabaseError as e:
        print(f"{e}.", file=sys.stderr)
        return 1
    key = secrets.token_urlsafe(18)
    print(f"The zone studio, on {args.layout}: http://127.0.0.1:{args.port}/studio/#k={key}")
    print("(open it in a browser; Ctrl-C stops it, and what isn't saved is lost)", flush=True)
    import weft

    return weft.run(studio_app(studio, key), host="127.0.0.1", port=args.port)  # pyright: ignore[reportUnknownMemberType]


if __name__ == "__main__":
    sys.exit(main())
