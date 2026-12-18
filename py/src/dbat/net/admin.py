"""The admin panel's API, /api/v1/admin (PYTHON_PORT.md, "Admin mode"): for staff, by their accounts, with the access
tokens the rest of the API gives. Who may do what is net/staff.py's; what was changed is kept (storage/changes.py).

As with the rest of the API, nothing here touches the game: what a request needs is asked of a pass."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from dbat.entities import Room, Zone
from dbat.entities.areas import Area
from dbat.net import staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_schema import DocumentKind, schema
from dbat.net.rest import Bearer, RestApi
from dbat.storage.changes import Change, Kind
from dbat.storage.world_json import AreaFile, RoomDocument, ZoneSettings, area_document, room_document, zone_document
from dbat.structs import GameWorld
from dbat.vnum import room_vnum, zone_vnum

__all__ = ["ADMIN", "AdminApi"]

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


class RoomListed(BaseModel):
    number: int
    name: str
    zone: int
    sector: str
    exits: dict[str, str] = Field(description='Where each leads, by direction: "#R300", "#A2:59:399:2" or "nowhere"')
    editable: bool


class AreaListed(BaseModel):
    number: int
    name: str
    zone: int | None
    shapes: int
    overrides: int
    editable: bool


class ChangeBody(BaseModel):
    id: int
    account: str = Field(description="Who made it")
    time: int = Field(description="When, in seconds since 1970")
    kind: str = Field(description="zone, room, area or account")
    key: str = Field(description='Which: "30" (a zone), "#R300", "#A2", or an account\'s name')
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


def etag(document: BaseModel) -> str:
    """What a document is now, for If-Match: a hash of its JSON."""
    return '"' + hashlib.sha256(document.model_dump_json().encode()).hexdigest()[:32] + '"'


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


def _may_edit(account: Account, zone: Zone | None) -> bool:
    return zone is not None and staff.may_edit_zone(account, zone)


type Search = Annotated[
    str | None, Query(max_length=100, description="Only those whose name (or a room's description) holds it")
]
type InZone = Annotated[int | None, Query(description="Only those of this zone")]
type Most = Annotated[int, Query(ge=1, le=100_000, description="At most this many")]


def _zone_read(g: GameWorld, number: int) -> BaseModel:
    return zone_document(find_zone(g, number))


def _room_read(g: GameWorld, number: int) -> BaseModel:
    return room_document(find_room(g, number))


def _area_read(g: GameWorld, number: int) -> BaseModel:
    return area_document(find_area(g, number))


_READERS: dict[DocumentKind, Callable[[GameWorld, int], BaseModel]] = {
    "zones": _zone_read,
    "rooms": _room_read,
    "areas": _area_read,
}
_MODELS: tuple[tuple[DocumentKind, type[BaseModel]], ...] = (
    ("zones", ZoneSettings),
    ("rooms", RoomDocument),
    ("areas", AreaFile),
)


class AdminApi:
    """Its routes, signed in as the rest of the API's are."""

    __slots__ = ("rest",)

    def __init__(self, rest: RestApi) -> None:
        self.rest = rest

    def add_to(self, routes: APIRouter, signed_in: dict[int | str, dict[str, Any]]) -> None:
        routes.add_api_route(f"{ADMIN}/me", self.me, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/accounts/{{name}}/level", self.set_level, methods=["PUT"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/zones", self.zones, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/rooms", self.rooms, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/areas", self.areas, methods=["GET"], responses=signed_in)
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

    def _staff(self, request: Request, bearer: Bearer) -> Callable[[GameWorld], Account]:
        """What a pass is to call for the account signed in, refused if it isn't staff."""
        find = self.rest.signed_in_as(request, bearer)

        def staff_account(g: GameWorld) -> Account:
            account = find(g)
            staff.must_be_staff(account)
            return account

        return staff_account

    async def me(self, request: Request, bearer: Bearer) -> MeBody:
        """The account signed in, its level, and the zones it may edit."""
        find = self._staff(request, bearer)

        def me(g: GameWorld) -> MeBody:
            account = find(g)
            zones = [
                ZoneBrief(number=z.number.value, name=z.name, builders=z.builders)
                for z in staff.editable_zones(g, account)
            ]
            return MeBody(name=account.user, level=_level(account), zones=zones)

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
        """The zones, in number order."""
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
                )
                for z in g.zones.all()
                if _matches(q, z.name)
            ]

        return await self.rest.game.ask(listed)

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
