"""The admin panel's API, /api/v1/admin (PYTHON_PORT.md, "Admin mode"): for staff, by their accounts, with the access
tokens the rest of the API gives. Who may do what is net/staff.py's; what was changed is kept (storage/changes.py).

As with the rest of the API, nothing here touches the game: what a request needs is asked of a pass."""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable
from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Header, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from dbat.entities import Room, Zone
from dbat.entities.areas import Area, Coordinates
from dbat.entities.location import GridKind
from dbat.entities.structures import Prototype, Structure
from dbat.net import admin_kinds, admin_writes, staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import PanelKind
from dbat.net.admin_schema import DocumentKind, model_schema, schema
from dbat.net.admin_writes import etag
from dbat.net.rest import API, Bearer, RestApi
from dbat.storage import history
from dbat.storage.changes import Change, Kind
from dbat.storage.history import Key, Thing
from dbat.storage.structure_json import StructureDocument, panel_document
from dbat.storage.world_json import (
    AreaFile,
    RoomDocument,
    StructurePrototypeFile,
    VehiclePrototypeFile,
    ZoneSettings,
    area_document,
    prototype_document,
    room_document,
    zone_document,
)
from dbat.structs import GameWorld
from dbat.systems.room_layout import ExitFit, study
from dbat.vnum import room_vnum, zone_vnum

__all__ = ["ADMIN", "AdminApi", "etag"]

ADMIN = "/admin"


class LevelBody(BaseModel):
    level: int = Field(description="An admin level, from 0 (Mortal) to 6 (Implementor)")
    name: str = Field(description="The level's name")


def _level(account: Account) -> LevelBody:
    level = staff.level_of(account)
    return LevelBody(level=int(level), name=level.label)


class ZoneBrief(BaseModel):
    number: int
    name: str
    builders: str = Field(description="The characters who may build it, besides Admins")


class MeBody(BaseModel):
    name: str
    level: LevelBody
    zones: list[ZoneBrief] = Field(description="The zones the account may edit")
    edits_prototypes: bool = Field(description="Whether it may edit the prototypes of Structures and Vehicles")


class NewLevel(BaseModel):
    level: int = Field(description="An admin level, from 0 to 6")


class AccountLevel(BaseModel):
    name: str
    level: LevelBody


class ZoneListed(BaseModel):
    number: int
    name: str
    builders: str
    rooms: int = Field(description="How many it has")
    areas: int
    editable: bool = Field(description="Whether the account may edit it")
    parent: int | None = Field(description="The zone it is in, if any")
    planet: str | None = Field(description='The planet it is, by key ("earth"), if it is one')
    numbers: str = Field(description='Its range of numbers ("300-399"), or "none" for a zone that only holds others')


class RoomListed(BaseModel):
    number: int
    name: str
    zone: int
    sector: str
    exits: dict[str, str] = Field(description='Where each leads, by direction: "#R300", "#A2:59:399:2" or "nowhere"')
    editable: bool


class LaidRoom(BaseModel):
    number: int
    name: str
    sector: str
    at: tuple[int, int, int] = Field(description="Where its exits put it, east, north and up from the first room")
    piece: int = Field(
        description="Which piece it is in: rooms its exits don't join to the first start pieces of their own"
    )


class LaidExit(BaseModel):
    room: int
    way: str
    to: str = Field(description='Where it leads: "#R300", "#A2:59:399:2" or "nowhere"')
    fit: ExitFit = Field(
        description="fits: to the room next door that way, which leads back; one_way: the same, but it doesn't lead "
        "back; disagrees: to a room of the zone that isn't next door that way; unplaced: in or out, to a room of the "
        "zone; out: to a room of another zone, or a tile; nowhere: to nothing"
    )
    there: int | None = Field(None, description="For one that disagrees, the room next door that way, if one is")


class ZoneLayout(BaseModel):
    rooms: list[LaidRoom]
    exits: list[LaidExit]


class AreaListed(BaseModel):
    number: int
    name: str
    zone: int | None
    shapes: int
    overrides: int
    editable: bool


class PrototypeListed(BaseModel):
    number: int
    name: str
    keywords: str
    shapes: int
    overrides: int
    editable: bool


class InstanceListed(BaseModel):
    number: int
    short: str = Field(description="How it is listed where it stands")
    prototype: int
    standing: str = Field(description='Where it stands ("#R300", "#A2:1:0:0", "#S5:0:0:0")')
    owner: str = Field(description='Its owner\'s name ("" for nobody)')
    special: bool = Field(description="Whether it has a layout of its own, copied from its prototype's")
    editable: bool


class ChangeBody(BaseModel):
    id: int
    account: str = Field(description="Who made it")
    time: int = Field(description="When, in seconds since 1970")
    kind: str = Field(description="zone, room, area, prototype, structure, vehicle or account")
    key: str = Field(description='Which: "30" (a zone), "#R300", "#A2", "#SP2" (a structure prototype), "#VP2", '
                     '"#S5" (a Structure), "#V7", or an account\'s name')  # fmt: skip
    action: str = Field(description="create, change, delete or undo")
    before: Any = Field(description="The document before; null if it was made")
    after: Any = Field(description="The document after; null if it was deleted")


def _change_body(c: Change) -> ChangeBody:
    return ChangeBody(
        id=c.id,
        account=c.account,
        time=c.time,
        kind=c.kind,
        key=c.key,
        action=c.action,
        before=None if c.before is None else json.loads(c.before),
        after=None if c.after is None else json.loads(c.after),
    )


def _typed[F: Callable[..., Any]](handler: F, kind: PanelKind[Any], body: bool = True) -> F:
    """The handler, its document parameter of the kind's model (so FastAPI reads and checks the body as that, and says
    so), and its number parameter of the kind's key (a number, or a name)."""
    signature = inspect.signature(handler)
    types = {"number": kind.key_type, **({"document": kind.model} if body else {})}
    params = [p.replace(annotation=types[p.name]) if p.name in types else p for p in signature.parameters.values()]
    handler.__signature__ = signature.replace(parameters=params)  # pyright: ignore[reportFunctionMemberAccess]
    return handler


def _document(document: BaseModel) -> JSONResponse:
    return JSONResponse(document.model_dump(mode="json"), headers={"ETag": etag(document)})


def _matches(q: str | None, *texts: str) -> bool:
    return q is None or any(q.lower() in text.lower() for text in texts)


def find_zone(g: GameWorld, number: int) -> Zone:
    zone = g.zone(zone_vnum(number)) if number >= 0 else None
    if zone is None:
        raise Refused("no_such_zone", f"There is no zone {number}.")
    return zone


def find_room(g: GameWorld, number: int) -> Room:
    room = g.room(room_vnum(number)) if number >= 0 else None
    if room is None:
        raise Refused("no_such_room", f"There is no room {number}.")
    return room


def find_area(g: GameWorld, number: int) -> Area:
    area = g.areas.get(number)
    if area is None:
        raise Refused("no_such_area", f"There is no Area {number}.")
    return area


def find_prototype(g: GameWorld, kind: GridKind, number: int) -> Prototype:
    p = g.prototypes(kind).get(number)
    if p is None:
        raise Refused("no_such_prototype", f"There is no {g.prototypes(kind).label} {number}.")
    return p


def _xyz(c: Coordinates) -> tuple[int, int, int]:
    return c.x, c.y, c.z


def _may_edit(account: Account, zone: Zone | None) -> bool:
    return zone is not None and staff.may_edit_zone(account, zone)


type Search = Annotated[
    str | None, Query(max_length=100, description="Only those whose name (or a room's description) holds it")
]
type InZone = Annotated[int | None, Query(description="Only those of this zone")]
type IfMatch = Annotated[str | None, Header(description="The ETag the document was read with")]
type Most = Annotated[int, Query(ge=1, le=100_000, description="At most this many")]


def _zone_read(g: GameWorld, number: int) -> BaseModel:
    return zone_document(find_zone(g, number))


def _room_read(g: GameWorld, number: int) -> BaseModel:
    return room_document(find_room(g, number))


def _area_read(g: GameWorld, number: int) -> BaseModel:
    return area_document(find_area(g, number))


def _structure_prototype_read(g: GameWorld, number: int) -> BaseModel:
    return prototype_document(find_prototype(g, GridKind.STRUCTURE, number))


def _vehicle_prototype_read(g: GameWorld, number: int) -> BaseModel:
    return prototype_document(find_prototype(g, GridKind.VEHICLE, number))


def find_instance(g: GameWorld, kind: GridKind, number: int) -> Structure:
    s = g.instances(kind).get(number)
    if s is None:
        raise Refused("no_such_structure", f"There is no {kind.name.lower()} {number}.")
    return s


def _structure_read(g: GameWorld, number: int) -> BaseModel:
    return panel_document(find_instance(g, GridKind.STRUCTURE, number))


def _vehicle_read(g: GameWorld, number: int) -> BaseModel:
    return panel_document(find_instance(g, GridKind.VEHICLE, number))


_READERS: dict[DocumentKind, Callable[[GameWorld, int], BaseModel]] = {
    "zones": _zone_read,
    "rooms": _room_read,
    "areas": _area_read,
    "structure_prototypes": _structure_prototype_read,
    "vehicle_prototypes": _vehicle_prototype_read,
    "structures": _structure_read,
    "vehicles": _vehicle_read,
}
_MODELS: tuple[tuple[DocumentKind, type[BaseModel]], ...] = (
    ("zones", ZoneSettings),
    ("rooms", RoomDocument),
    ("areas", AreaFile),
    ("structure_prototypes", StructurePrototypeFile),
    ("vehicle_prototypes", VehiclePrototypeFile),
    ("structures", StructureDocument),
    ("vehicles", StructureDocument),
)


_PROTOTYPE_THINGS: dict[GridKind, Thing] = {
    GridKind.STRUCTURE: "structure_prototype",
    GridKind.VEHICLE: "vehicle_prototype",
}
_INSTANCE_THINGS: dict[GridKind, Thing] = {GridKind.STRUCTURE: "structure", GridKind.VEHICLE: "vehicle"}


class AdminApi:
    """Its routes, signed in as the rest of the API's are."""

    __slots__ = ("rest",)

    def __init__(self, rest: RestApi) -> None:
        self.rest = rest

    def add_to(self, routes: APIRouter, signed_in: dict[int | str, dict[str, Any]]) -> None:
        said: dict[str, Any] = signed_in[401]
        routes.add_api_route(f"{ADMIN}/me", self.me, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/accounts/{{name}}/level", self.set_level, methods=["PUT"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/zones", self.zones, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/zones/{{number}}/layout", self.zone_layout, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/rooms", self.rooms, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/areas", self.areas, methods=["GET"], responses=signed_in)
        routes.add_api_route(
            f"{ADMIN}/structure_prototypes", self.structure_prototypes, methods=["GET"], responses=signed_in
        )
        routes.add_api_route(
            f"{ADMIN}/vehicle_prototypes", self.vehicle_prototypes, methods=["GET"], responses=signed_in
        )
        routes.add_api_route(f"{ADMIN}/structures", self.structures, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/vehicles", self.vehicles, methods=["GET"], responses=signed_in)
        for kind, model in _MODELS:
            routes.add_api_route(
                f"{ADMIN}/{kind}/schema", self._schema_of(kind), methods=["GET"], responses=signed_in,
                summary=f"The JSON Schema of the {kind}' documents", name=f"{kind}_schema",
            )  # fmt: skip
            routes.add_api_route(
                f"{ADMIN}/{kind}/{{number}}", self._document_of(kind), methods=["GET"], response_model=model,
                responses=signed_in, summary=f"One of the {kind}, with its ETag", name=f"{kind}_document",
            )  # fmt: skip
        routes.add_api_route(f"{ADMIN}/history", self.history, methods=["GET"], responses=signed_in)
        writing = signed_in | {409: said, 412: said, 428: said}
        for kind, put, post, delete in (
            ("zones", self.put_zone, self.create_zone, None),
            ("rooms", self.put_room, self.create_room, self.delete_room),
            ("areas", self.put_area, self.create_area, self.delete_area),
            ("structure_prototypes", self.put_structure_prototype, self.create_structure_prototype,
             self.delete_structure_prototype),
            ("vehicle_prototypes", self.put_vehicle_prototype, self.create_vehicle_prototype,
             self.delete_vehicle_prototype),
            ("structures", self.put_structure, self.create_structure, self.delete_structure),
            ("vehicles", self.put_vehicle, self.create_vehicle, self.delete_vehicle),
        ):  # fmt: skip
            routes.add_api_route(f"{ADMIN}/{kind}/{{number}}", put, methods=["PUT"], responses=writing)
            routes.add_api_route(f"{ADMIN}/{kind}", post, methods=["POST"], status_code=201, responses=writing)
            if delete is not None:
                routes.add_api_route(
                    f"{ADMIN}/{kind}/{{number}}", delete, methods=["DELETE"], status_code=204, responses=writing
                )
        routes.add_api_route(f"{ADMIN}/history/{{change}}/undo", self.undo, methods=["POST"], responses=writing)
        for panel_kind in admin_kinds.kinds().values():
            self._add_kind(routes, panel_kind, signed_in, writing)

    def _add_kind(
        self,
        routes: APIRouter,
        kind: PanelKind[Any],
        signed_in: dict[int | str, dict[str, Any]],
        writing: dict[int | str, dict[str, Any]],
    ) -> None:
        """A kind of admin_kinds': its list, schema and documents, and changing them."""
        path = f"{ADMIN}/{kind.route}"
        routes.add_api_route(
            path, self._kind_list(kind), methods=["GET"], response_model=list[kind.listed], responses=signed_in,
            summary=f"The {kind.route}, in number order", name=f"{kind.route}_list",
        )  # fmt: skip
        routes.add_api_route(
            f"{path}/schema", self._kind_schema(kind), methods=["GET"], responses=signed_in,
            summary=f"The JSON Schema of the {kind.route}' documents", name=f"{kind.route}_schema",
        )  # fmt: skip
        routes.add_api_route(
            f"{path}/{{number}}", self._kind_document(kind), methods=["GET"], response_model=kind.model,
            responses=signed_in, summary=f"One of the {kind.route}, with its ETag", name=f"{kind.route}_document",
        )  # fmt: skip
        routes.add_api_route(
            f"{path}/{{number}}", self._kind_put(kind), methods=["PUT"], responses=writing,
            summary=f"Changes a {kind.singular}", name=f"put_{kind.route}",
        )  # fmt: skip
        routes.add_api_route(
            path, self._kind_create(kind), methods=["POST"], status_code=201, responses=writing,
            summary=f"Makes a {kind.singular}", name=f"create_{kind.route}",
        )  # fmt: skip
        routes.add_api_route(
            f"{path}/{{number}}", self._kind_delete(kind), methods=["DELETE"], status_code=204, responses=writing,
            summary=f"Deletes a {kind.singular}", name=f"delete_{kind.route}",
        )  # fmt: skip

    def _kind_list(self, kind: PanelKind[Any]) -> Callable[..., Any]:
        async def listed(
            request: Request, bearer: Bearer, zone: InZone = None, q: Search = None, limit: Most = 1000
        ) -> list[BaseModel]:
            find = self._staff(request, bearer)

            def made(g: GameWorld) -> list[BaseModel]:
                return kind.listing(g, find(g), q, zone, limit)

            return await self.rest.game.ask(made)

        return listed

    def _kind_schema(self, kind: PanelKind[Any]) -> Callable[..., Any]:
        async def schema_of(request: Request, bearer: Bearer) -> dict[str, Any]:
            find = self._staff(request, bearer)

            def made(g: GameWorld) -> dict[str, Any]:
                find(g)
                return model_schema(g, kind.model)

            return await self.rest.game.ask(made)

        return schema_of

    def _kind_document(self, kind: PanelKind[Any]) -> Callable[..., Any]:
        async def document_of(request: Request, bearer: Bearer, number: Any) -> JSONResponse:
            find = self._staff(request, bearer)

            def made(g: GameWorld) -> BaseModel:
                find(g)
                return admin_kinds.find(g, kind, number)

            return _document(await self.rest.game.ask(made))

        return _typed(document_of, kind, body=False)

    def _kind_put(self, kind: PanelKind[Any]) -> Callable[..., Any]:
        async def put(
            request: Request, bearer: Bearer, number: Any, document: BaseModel, if_match: IfMatch = None
        ) -> Response:
            def work(g: GameWorld, account: Account) -> Key:
                admin_kinds.put(g, account, kind, number, document, if_match)
                return number

            return await self._changed(request, bearer, kind.thing, work, route=kind.route)

        return _typed(put, kind)

    def _kind_create(self, kind: PanelKind[Any]) -> Callable[..., Any]:
        async def create(request: Request, bearer: Bearer, document: BaseModel) -> Response:
            def work(g: GameWorld, account: Account) -> Key:
                admin_kinds.create(g, account, kind, document)
                return kind.number_of(document)

            return await self._changed(request, bearer, kind.thing, work, made=True, route=kind.route)

        return _typed(create, kind)

    def _kind_delete(self, kind: PanelKind[Any]) -> Callable[..., Any]:
        async def delete(request: Request, bearer: Bearer, number: Any, if_match: IfMatch = None) -> Response:
            def work(g: GameWorld, account: Account) -> Key:
                admin_kinds.delete(g, account, kind, number, if_match)
                return number

            return await self._changed(request, bearer, kind.thing, work, route=kind.route)

        return _typed(delete, kind, body=False)

    def _staff(self, request: Request, bearer: Bearer) -> Callable[[GameWorld], Account]:
        """What a pass is to call for the account signed in, refused if it isn't staff."""
        find = self.rest.signed_in_as(request, bearer)

        def staff_account(g: GameWorld) -> Account:
            account = find(g)
            staff.must_be_staff(account)
            return account

        return staff_account

    async def me(self, request: Request, bearer: Bearer) -> MeBody:
        """The account signed in, its level, the zones it may edit, and whether it may edit prototypes."""
        find = self._staff(request, bearer)

        def me(g: GameWorld) -> MeBody:
            account = find(g)
            zones = [
                ZoneBrief(number=z.number.value, name=z.name, builders=z.builders)
                for z in staff.editable_zones(g, account)
            ]
            return MeBody(
                name=account.user,
                level=_level(account),
                zones=zones,
                edits_prototypes=staff.level_of(account) >= staff.ANY_ZONE,
            )

        return await self.rest.game.ask(me)

    async def set_level(self, request: Request, bearer: Bearer, name: str, new: NewLevel) -> AccountLevel:
        """An account's level in the panel (an Implementor's to change, up to their own)."""
        find = self._staff(request, bearer)

        def set_it(g: GameWorld) -> AccountLevel:
            account, _ = staff.set_level(g, find(g), name, new.level)
            return AccountLevel(name=account.user, level=_level(account))

        return await self.rest.game.ask(set_it)

    # ---- reading ----

    async def zones(self, request: Request, bearer: Bearer, q: Search = None) -> list[ZoneListed]:
        """The zones, in number order, each with the zone it is in (the panel shows them as a tree)."""
        find = self._staff(request, bearer)

        def listed(g: GameWorld) -> list[ZoneListed]:
            account = find(g)
            areas: dict[int, int] = {}
            for area in g.areas.values():
                if area.zone_number is not None:
                    areas[area.zone_number.value] = areas.get(area.zone_number.value, 0) + 1
            return [
                ZoneListed(
                    number=z.number.value,
                    name=z.name,
                    builders=z.builders,
                    rooms=len(z.room_vnums),
                    areas=areas.get(z.number.value, 0),
                    editable=staff.may_edit_zone(account, z),
                    parent=None if z.parent is None else z.parent.value,
                    planet=z.planet,
                    numbers="none" if z.numbers is None else f"{z.numbers.bot}-{z.numbers.top}",
                )
                for z in g.zones.all()
                if _matches(q, z.name)
            ]

        return await self.rest.game.ask(listed)

    async def zone_layout(self, request: Request, bearer: Bearer, number: int) -> ZoneLayout:
        """A zone's rooms laid out by their exits, as a Grid's tiles would be (systems/room_layout.py), with each of
        their exits and how it agrees: to study which rooms could become an Area."""
        find = self._staff(request, bearer)

        def laid(g: GameWorld) -> ZoneLayout:
            find(g)
            rooms = list(find_zone(g, number).rooms())
            done = study(g, rooms)
            return ZoneLayout(
                rooms=[
                    LaidRoom(
                        number=r.number.value,
                        name=r.name,
                        sector=r.sector_type.name.lower(),
                        at=_xyz(done.layout.at[r.number]),
                        piece=done.layout.piece[r.number],
                    )
                    for r in rooms
                ],
                exits=[
                    LaidExit(
                        room=e.room.value,
                        way=e.way.name.lower(),
                        to=e.to,
                        fit=e.fit,
                        there=None if e.there is None else e.there.value,
                    )
                    for e in done.exits
                ],
            )

        return await self.rest.game.ask(laid)

    async def rooms(
        self, request: Request, bearer: Bearer, zone: InZone = None, q: Search = None, limit: Most = 1000
    ) -> list[RoomListed]:
        """The rooms, in number order."""
        find = self._staff(request, bearer)

        def listed(g: GameWorld) -> list[RoomListed]:
            account = find(g)
            if zone is not None:
                rooms = list(find_zone(g, zone).rooms())
            else:
                rooms = sorted(g.rooms.all(), key=lambda r: r.number.value)
            out: list[RoomListed] = []
            for room in rooms:
                if len(out) == limit:
                    break
                if not _matches(q, room.name, room.description):
                    continue
                exits = {way.name.lower(): str(e.to_room) for way, e in room.exits.items()}
                out.append(
                    RoomListed(
                        number=room.number.value,
                        name=room.name,
                        zone=room.zone.number.value if room.zone is not None else -1,
                        sector=room.sector_type.name.lower(),
                        exits=exits,
                        editable=_may_edit(account, room.zone),
                    )
                )
            return out

        return await self.rest.game.ask(listed)

    async def areas(self, request: Request, bearer: Bearer, zone: InZone = None, q: Search = None) -> list[AreaListed]:
        """The Areas, in number order."""
        find = self._staff(request, bearer)

        def listed(g: GameWorld) -> list[AreaListed]:
            account = find(g)
            return [
                AreaListed(
                    number=a.number,
                    name=a.name,
                    zone=None if a.zone_number is None else a.zone_number.value,
                    shapes=len(a.shapes),
                    overrides=len(a.overrides),
                    editable=_may_edit(account, a.zone),
                )
                for _, a in sorted(g.areas.items())
                if (zone is None or (a.zone_number is not None and a.zone_number.value == zone)) and _matches(q, a.name)
            ]

        return await self.rest.game.ask(listed)

    async def _prototypes(
        self, request: Request, bearer: Bearer, kind: GridKind, q: str | None
    ) -> list[PrototypeListed]:
        find = self._staff(request, bearer)

        def listed(g: GameWorld) -> list[PrototypeListed]:
            editable = staff.level_of(find(g)) >= staff.ANY_ZONE  # (they belong to no zone: see MeBody)
            return [
                PrototypeListed(
                    number=p.number,
                    name=p.name,
                    keywords=p.keywords,
                    shapes=len(p.shapes),
                    overrides=len(p.overrides),
                    editable=editable,
                )
                for _, p in sorted(g.prototypes(kind).items())
                if _matches(q, p.name, p.keywords)
            ]

        return await self.rest.game.ask(listed)

    async def structure_prototypes(self, request: Request, bearer: Bearer, q: Search = None) -> list[PrototypeListed]:
        """The prototypes of Structures, in number order."""
        return await self._prototypes(request, bearer, GridKind.STRUCTURE, q)

    async def vehicle_prototypes(self, request: Request, bearer: Bearer, q: Search = None) -> list[PrototypeListed]:
        """The prototypes of Vehicles, in number order."""
        return await self._prototypes(request, bearer, GridKind.VEHICLE, q)

    async def _instances(self, request: Request, bearer: Bearer, kind: GridKind, q: str | None) -> list[InstanceListed]:
        find = self._staff(request, bearer)

        def listed(g: GameWorld) -> list[InstanceListed]:
            editable = staff.level_of(find(g)) >= staff.ANY_ZONE  # (as their prototypes)
            found: list[InstanceListed] = []
            for _, s in sorted(g.instances(kind).items()):
                owner = "" if s.owner is None else g.player_name_or(s.owner, str(s.owner))
                if not _matches(q, s.short_description, owner, s.label):
                    continue
                found.append(
                    InstanceListed(
                        number=s.number,
                        short=s.short_description,
                        prototype=s.prototype,
                        standing=str(s.standing),
                        owner=owner,
                        special=s.special is not None,
                        editable=editable,
                    )
                )
            return found

        return await self.rest.game.ask(listed)

    async def structures(self, request: Request, bearer: Bearer, q: Search = None) -> list[InstanceListed]:
        """The Structures, in number order."""
        return await self._instances(request, bearer, GridKind.STRUCTURE, q)

    async def vehicles(self, request: Request, bearer: Bearer, q: Search = None) -> list[InstanceListed]:
        """The Vehicles, in number order."""
        return await self._instances(request, bearer, GridKind.VEHICLE, q)

    def _schema_of(self, kind: DocumentKind) -> Callable[[Request, Bearer], Any]:
        async def schema_of(request: Request, bearer: Bearer) -> dict[str, Any]:
            find = self._staff(request, bearer)

            def made(g: GameWorld) -> dict[str, Any]:
                find(g)
                return schema(g, kind)

            return await self.rest.game.ask(made)

        return schema_of

    def _document_of(self, kind: DocumentKind) -> Callable[[Request, Bearer, int], Any]:
        read = _READERS[kind]

        async def document_of(request: Request, bearer: Bearer, number: int) -> JSONResponse:
            find = self._staff(request, bearer)

            def made(g: GameWorld) -> BaseModel:
                find(g)
                return read(g, number)

            return _document(await self.rest.game.ask(made))

        return document_of

    async def history(
        self,
        request: Request,
        bearer: Bearer,
        kind: Annotated[Kind | None, Query(description="Only changes to this kind of thing")] = None,
        key: Annotated[
            str | None, Query(max_length=100, description='And to this one, as written in a change: "#R300"')
        ] = None,
        limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    ) -> list[ChangeBody]:
        """The changes made, the newest first."""
        find = self._staff(request, bearer)

        def found(g: GameWorld) -> list[ChangeBody]:
            find(g)
            return [_change_body(c) for c in g.changes.history(kind, key, limit)]

        return await self.rest.game.ask(found)

    # ---- writing ----

    async def _changed(
        self,
        request: Request,
        bearer: Bearer,
        kind: Thing,
        work: Callable[[GameWorld, Account], Key],
        made: bool = False,
        route: str | None = None,
    ) -> Response:
        """The work done by a pass for the account signed in, and the document of the thing it changed (with its ETag,
        and where it is if it was made), or nothing if it was deleted."""
        find = self._staff(request, bearer)

        def run(g: GameWorld) -> tuple[Key, BaseModel | None]:
            number = work(g, find(g))
            return number, history.document_of(g, kind, number)

        number, document = await self.rest.game.ask(run)
        if document is None:
            return Response(status_code=204)
        response = _document(document)
        if made:
            response.status_code = 201
            response.headers["Location"] = f"{API}{ADMIN}/{route or kind + 's'}/{quote(str(number), safe='')}"
        return response

    async def put_zone(
        self, request: Request, bearer: Bearer, number: int, document: ZoneSettings, if_match: IfMatch = None
    ) -> Response:
        """Changes a zone's settings."""

        def work(g: GameWorld, account: Account) -> int:
            admin_writes.put_zone(g, account, number, document, if_match)
            return number

        return await self._changed(request, bearer, "zone", work)

    async def create_zone(self, request: Request, bearer: Bearer, document: ZoneSettings) -> Response:
        """Makes a zone, with its first room (an Implementor's to do)."""

        def work(g: GameWorld, account: Account) -> int:
            admin_writes.create_zone(g, account, document)
            return document.number

        return await self._changed(request, bearer, "zone", work, made=True)

    async def put_room(
        self, request: Request, bearer: Bearer, number: int, document: RoomDocument, if_match: IfMatch = None
    ) -> Response:
        """Changes a room: who and what is in it stay."""

        def work(g: GameWorld, account: Account) -> int:
            admin_writes.put_room(g, account, number, document, if_match)
            return number

        return await self._changed(request, bearer, "room", work)

    async def create_room(self, request: Request, bearer: Bearer, document: RoomDocument) -> Response:
        """Makes a room."""

        def work(g: GameWorld, account: Account) -> int:
            admin_writes.create_room(g, account, document)
            return document.number

        return await self._changed(request, bearer, "room", work, made=True)

    async def delete_room(self, request: Request, bearer: Bearer, number: int, if_match: IfMatch = None) -> Response:
        """Deletes a room: who and what is in it go to the Void, and exits to it lead nowhere."""

        def work(g: GameWorld, account: Account) -> int:
            admin_writes.delete_room(g, account, number, if_match)
            return number

        return await self._changed(request, bearer, "room", work)

    async def put_area(
        self, request: Request, bearer: Bearer, number: int, document: AreaFile, if_match: IfMatch = None
    ) -> Response:
        """Changes an Area: who and what is on a tile it no longer has go to its destination."""

        def work(g: GameWorld, account: Account) -> int:
            admin_writes.put_area(g, account, number, document, if_match)
            return number

        return await self._changed(request, bearer, "area", work)

    async def create_area(self, request: Request, bearer: Bearer, document: AreaFile) -> Response:
        """Makes an Area, numbered the next (whatever the document's number)."""

        def work(g: GameWorld, account: Account) -> int:
            return admin_writes.create_area(g, account, document)[0]

        return await self._changed(request, bearer, "area", work, made=True)

    async def delete_area(self, request: Request, bearer: Bearer, number: int, if_match: IfMatch = None) -> Response:
        """Deletes an Area: who and what is on it go to the Void, and exits to it lead nowhere."""

        def work(g: GameWorld, account: Account) -> int:
            admin_writes.delete_area(g, account, number, if_match)
            return number

        return await self._changed(request, bearer, "area", work)

    async def _put_prototype(
        self, request: Request, bearer: Bearer, kind: GridKind, number: int, document: StructurePrototypeFile,
        if_match: str | None,
    ) -> Response:  # fmt: skip
        def work(g: GameWorld, account: Account) -> int:
            admin_writes.put_prototype_document(g, account, kind, number, document, if_match)
            return number

        return await self._changed(request, bearer, _PROTOTYPE_THINGS[kind], work)

    async def _create_prototype(
        self, request: Request, bearer: Bearer, kind: GridKind, document: StructurePrototypeFile
    ) -> Response:
        def work(g: GameWorld, account: Account) -> int:
            return admin_writes.create_prototype_document(g, account, kind, document)[0]

        return await self._changed(request, bearer, _PROTOTYPE_THINGS[kind], work, made=True)

    async def _delete_prototype(
        self, request: Request, bearer: Bearer, kind: GridKind, number: int, if_match: str | None
    ) -> Response:
        def work(g: GameWorld, account: Account) -> int:
            admin_writes.delete_prototype_document(g, account, kind, number, if_match)
            return number

        return await self._changed(request, bearer, _PROTOTYPE_THINGS[kind], work)

    async def put_structure_prototype(
        self, request: Request, bearer: Bearer, number: int, document: StructurePrototypeFile, if_match: IfMatch = None
    ) -> Response:
        """Changes a structure prototype, and so every Structure made from it."""
        return await self._put_prototype(request, bearer, GridKind.STRUCTURE, number, document, if_match)

    async def create_structure_prototype(
        self, request: Request, bearer: Bearer, document: StructurePrototypeFile
    ) -> Response:
        """Makes a structure prototype, numbered the next (whatever the document's number)."""
        return await self._create_prototype(request, bearer, GridKind.STRUCTURE, document)

    async def delete_structure_prototype(
        self, request: Request, bearer: Bearer, number: int, if_match: IfMatch = None
    ) -> Response:
        """Deletes a structure prototype (its number is never used again)."""
        return await self._delete_prototype(request, bearer, GridKind.STRUCTURE, number, if_match)

    async def put_vehicle_prototype(
        self, request: Request, bearer: Bearer, number: int, document: VehiclePrototypeFile, if_match: IfMatch = None
    ) -> Response:
        """Changes a vehicle prototype, and so every Vehicle made from it."""
        return await self._put_prototype(request, bearer, GridKind.VEHICLE, number, document, if_match)

    async def create_vehicle_prototype(
        self, request: Request, bearer: Bearer, document: VehiclePrototypeFile
    ) -> Response:
        """Makes a vehicle prototype, numbered the next (whatever the document's number)."""
        return await self._create_prototype(request, bearer, GridKind.VEHICLE, document)

    async def delete_vehicle_prototype(
        self, request: Request, bearer: Bearer, number: int, if_match: IfMatch = None
    ) -> Response:
        """Deletes a vehicle prototype (its number is never used again)."""
        return await self._delete_prototype(request, bearer, GridKind.VEHICLE, number, if_match)

    async def undo(self, request: Request, bearer: Bearer, change: int) -> ChangeBody | None:
        """Undoes a change, if what it changed is still as it left it: a change of its own (null if it couldn't be
        recorded)."""
        find = self._staff(request, bearer)

        def run(g: GameWorld) -> ChangeBody | None:
            made = admin_writes.undo(g, find(g), change)
            return None if made is None else _change_body(made)

        return await self.rest.game.ask(run)

    async def _put_instance(
        self, request: Request, bearer: Bearer, kind: GridKind, number: int, document: StructureDocument,
        if_match: str | None,
    ) -> Response:  # fmt: skip
        def work(g: GameWorld, account: Account) -> int:
            admin_writes.put_instance(g, account, kind, number, document, if_match)
            return number

        return await self._changed(request, bearer, _INSTANCE_THINGS[kind], work)

    async def _create_instance(
        self, request: Request, bearer: Bearer, kind: GridKind, document: StructureDocument
    ) -> Response:
        def work(g: GameWorld, account: Account) -> int:
            return admin_writes.create_instance(g, account, kind, document)[0]

        return await self._changed(request, bearer, _INSTANCE_THINGS[kind], work, made=True)

    async def _delete_instance(
        self, request: Request, bearer: Bearer, kind: GridKind, number: int, if_match: str | None
    ) -> Response:
        def work(g: GameWorld, account: Account) -> int:
            admin_writes.delete_instance(g, account, kind, number, if_match)
            return number

        return await self._changed(request, bearer, _INSTANCE_THINGS[kind], work)

    async def put_structure(
        self, request: Request, bearer: Bearer, number: int, document: StructureDocument, if_match: IfMatch = None
    ) -> Response:
        """Changes a Structure: its owner, those authorized, where it stands, its prototype, hatch."""
        return await self._put_instance(request, bearer, GridKind.STRUCTURE, number, document, if_match)

    async def create_structure(self, request: Request, bearer: Bearer, document: StructureDocument) -> Response:
        """Makes a Structure, numbered the next (whatever the document's number), empty."""
        return await self._create_instance(request, bearer, GridKind.STRUCTURE, document)

    async def delete_structure(
        self, request: Request, bearer: Bearer, number: int, if_match: IfMatch = None
    ) -> Response:
        """Destroys a Structure: whoever is inside comes out where it stood, and what lies inside goes with it."""
        return await self._delete_instance(request, bearer, GridKind.STRUCTURE, number, if_match)

    async def put_vehicle(
        self, request: Request, bearer: Bearer, number: int, document: StructureDocument, if_match: IfMatch = None
    ) -> Response:
        """Changes a Vehicle: its owner, those authorized, where it stands, its prototype, hatch and fuel."""
        return await self._put_instance(request, bearer, GridKind.VEHICLE, number, document, if_match)

    async def create_vehicle(self, request: Request, bearer: Bearer, document: StructureDocument) -> Response:
        """Makes a Vehicle, numbered the next (whatever the document's number), empty and full of fuel."""
        return await self._create_instance(request, bearer, GridKind.VEHICLE, document)

    async def delete_vehicle(self, request: Request, bearer: Bearer, number: int, if_match: IfMatch = None) -> Response:
        """Destroys a Vehicle: whoever is inside comes out where it stood, and what lies inside goes with it."""
        return await self._delete_instance(request, bearer, GridKind.VEHICLE, number, if_match)
