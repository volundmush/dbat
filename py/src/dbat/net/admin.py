"""The admin panel's API, /api/v1/admin (PYTHON_PORT.md, "Admin mode"): for staff, by their accounts, with the access
tokens the rest of the API gives. Who may do what is net/staff.py's; what was changed is kept (storage/changes.py).

As with the rest of the API, nothing here touches the game: what a request needs is asked of a pass."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from dbat.net import staff
from dbat.net.accounts import Account
from dbat.net.rest import Bearer, RestApi
from dbat.structs import GameWorld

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


class AdminApi:
    """Its routes, signed in as the rest of the API's are."""

    __slots__ = ("rest",)

    def __init__(self, rest: RestApi) -> None:
        self.rest = rest

    def add_to(self, routes: APIRouter, signed_in: dict[int | str, dict[str, Any]]) -> None:
        routes.add_api_route(f"{ADMIN}/me", self.me, methods=["GET"], responses=signed_in)
        routes.add_api_route(f"{ADMIN}/accounts/{{name}}/level", self.set_level, methods=["PUT"], responses=signed_in)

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
