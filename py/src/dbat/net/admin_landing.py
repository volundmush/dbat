"""The landing sites in the admin panel (the migration's M4a), a kind of net/admin_kinds.py's, its document
storage/world_json.py's LandingSiteFile: where flyers and ships land on a planet (entities/landing.py). There is no
telnet editor for them. They are anyone's to edit who may edit every zone (a site is on any zone's room), and each is
saved at once; deleting one takes it away (made again from the history)."""

from __future__ import annotations

from typing import cast

from pydantic import BaseModel

from dbat.net import admin_rules, staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import PanelKind, register
from dbat.storage import history
from dbat.storage.world import delete_landing_site, save_landing_site
from dbat.storage.world_json import BadDocument, LandingSiteFile, landing_site_from_file
from dbat.structs import GameWorld

__all__ = ["LandingSiteListed", "LandingSites"]


class LandingSiteListed(BaseModel):
    """A landing site, in its list."""

    number: int
    name: str
    at: str  # its place, "#R300" or "#A2:59:399:2"
    planet: str | None  # the planet it is on, by key
    flyers: bool
    ships: bool
    pad: str | None
    editable: bool


@register
class LandingSites(PanelKind[int]):
    thing = "landing_site"
    route = "landing_sites"
    singular = "landing site"
    model = LandingSiteFile
    listed = LandingSiteListed

    def may_edit(self, g: GameWorld, account: Account, number: int) -> None:
        if staff.level_of(account) < staff.ANY_ZONE:
            raise Refused("not_allowed", "Only staff who may edit every zone may edit the landing sites.")

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
        assert isinstance(document, LandingSiteFile)
        now = history.document_of(g, "landing_site", number)
        admin_rules.must_be_better(
            admin_rules.landing_site_problems(g, cast("LandingSiteFile", now)) if now is not None else set(),
            admin_rules.landing_site_problems(g, document),
        )
        try:
            site = landing_site_from_file(g, document)
        except BadDocument as e:
            raise Refused("bad_document", str(e)[:1].upper() + str(e)[1:] + ".") from None
        g.landing_sites[number] = site
        g.landing_sites = dict(sorted(g.landing_sites.items()))  # (in number order: a planet's first is its default)
        save_landing_site(g, site)

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        delete_landing_site(g, number)

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        editable = staff.level_of(account) >= staff.ANY_ZONE
        out: list[BaseModel] = []
        for site in g.landing_sites.values():
            if zone is not None and (site.at.zone is None or site.at.zone.number.value != zone):
                continue
            texts = (site.name, str(site.at), site.planet or "", site.pad or "")
            asked = (q or "").strip().lower()
            if asked and asked != str(site.number) and not any(asked in t.lower() for t in texts):
                continue
            listed = LandingSiteListed(
                number=site.number, name=site.name, at=str(site.at), planet=site.planet, flyers=site.flyers,
                ships=site.ships, pad=site.pad, editable=editable,
            )  # fmt: skip
            out.append(listed)
            if len(out) >= limit:
                break
        return out
