"""The world's content in the admin panel (PYTHON_PORT.md, "Admin mode"): mob and object prototypes, each a kind of
net/admin_kinds.py's, its document its zone's file's record (storage/content_json.py).

Who may edit one is the zone rule, as for rooms: a Builder the zones holding its number that name one of their
characters, an Admin any. A document is put into the game as medit's and oedit's saves put it (put_mob_prototype,
put_object_prototype; the copies in the game given its strings, or made again, and their scripts made again from its
triggers; a board for a BOARD object), and its zone's file saved. What the editors refuse is refused
(net/admin_rules.py: their fields' limits, a trigger that isn't there).

Deleting one is as medit's and oedit's delete (every copy in the game extracted), but refused while a reset loads it,
or a shop keeps or makes it, or a guild has it as master: the editors take those out with it, and the history's undo
couldn't put them back."""

from __future__ import annotations

from typing import cast

from pydantic import BaseModel

from dbat.consts import ItemType
from dbat.entities import Character, MobPrototype, Object, ObjectPrototype, Zone
from dbat.entities.resets import (
    GiveObject,
    LoadMob,
    LoadObject,
    PutObject,
    RemoveObject,
    WearObject,
    each_reset,
)
from dbat.net import admin_rules, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import PanelKind, register
from dbat.olc.medit import MobEditor
from dbat.olc.oedit import ObjectEditor
from dbat.storage import history
from dbat.storage.boards import create_board, save_board
from dbat.storage.content_json import (
    MobPrototypeFile,
    ObjectPrototypeFile,
    read_mob,
    read_object,
)
from dbat.storage.world import save_mobiles, save_objects
from dbat.storage.world_json import BadDocument
from dbat.structs import GameWorld
from dbat.util.asserts import nn
from dbat.vnum import mob_vnum, obj_vnum, zone_vnum

__all__ = ["MobListed", "Mobs", "ObjectListed", "Objects"]


class MobListed(BaseModel):
    """A mob prototype, in its list."""

    number: int
    name: str  # its short description
    keywords: str
    level: int
    zone: int | None
    editable: bool


class ObjectListed(BaseModel):
    """An object prototype, in its list."""

    number: int
    name: str
    keywords: str
    type: str
    zone: int | None
    editable: bool


def _zone_of(g: GameWorld, singular: str, number: int) -> Zone:
    zone = g.zone_holding(number)
    if zone is None:
        raise Refused("bad_document", f"No zone holds {number}: {singular}s are numbered in their zone's range.")
    return zone


def _listed_zone(g: GameWorld, zone: int | None) -> Zone | None:
    if zone is None:
        return None
    found = g.zone(zone_vnum(zone)) if zone >= 0 else None
    if found is None:
        raise Refused("no_such_zone", f"There is no zone {zone}.")
    return found


def _matches(q: str | None, number: int, *texts: str) -> bool:
    if q is None:
        return True
    q = q.strip().lower()
    return q == str(number) or any(q in text.lower() for text in texts)


def _check(g: GameWorld, thing: history.Thing, document: MobPrototypeFile | ObjectPrototypeFile) -> None:
    now = history.document_of(g, thing, document.number)
    admin_rules.must_be_better(
        admin_rules.content_problems(g, cast("MobPrototypeFile | ObjectPrototypeFile", now))
        if now is not None
        else set(),
        admin_rules.content_problems(g, document),
    )


def _bad(e: BadDocument) -> Refused:
    return Refused("bad_document", str(e)[:1].upper() + str(e)[1:] + ".")


def _in_use(uses: list[str], singular: str, number: int) -> None:
    if uses:
        shown = ", ".join(uses[:10]) + (f" and {len(uses) - 10} more" if len(uses) > 10 else "")
        raise Refused("in_use", f"{singular.capitalize()} {number} is used by {shown}: take those out first.")


@register
class Mobs(PanelKind):
    thing = "mob"
    route = "mobs"
    singular = "mob"
    model = MobPrototypeFile
    listed = MobListed

    def may_edit(self, g: GameWorld, account: Account, number: int) -> None:
        zone = _zone_of(g, self.singular, number)
        admin_writes.must_edit(account, zone, zone.number.value)

    def editing(self, g: GameWorld, number: int) -> str | None:
        for d in g.each_connection():
            if isinstance(d.olc, MobEditor) and d.olc.vnum == mob_vnum(number) and d.character is not None:
                return d.character.name
        return None

    def write(self, g: GameWorld, account: Account, document: BaseModel, new: bool) -> None:
        assert isinstance(document, MobPrototypeFile)
        _check(g, "mob", document)
        vnum = mob_vnum(document.number)
        read = MobPrototype(g)
        try:
            read_mob(g, read, document)
        except BadDocument as e:
            raise _bad(e) from None
        # Then as medit's save: the mob it edits made from it, with its triggers apart
        mob = Character(g)
        mob.from_prototype(read)
        triggers = list(mob.proto_script)
        mob.script = None
        mob.proto_script = []
        g.put_mob_prototype(mob, vnum)
        proto = nn(g.mob_proto(vnum))
        proto.proto_script = triggers  # for new copies
        for live in list(g.each_character()):  # and those in the game
            if live.nr == vnum:
                live.scripts.extract()
                live.scripts.assign_from_prototype(proto)
        while mob.affected:  # (medit's release of the mob it edited)
            mob.remove_affect(mob.affected[0])
        mob.scripts.extract()
        save_mobiles(g, g.zone_holding(document.number))

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        vnum = mob_vnum(number)
        uses = [f"a reset in room {room.number}" for room in g.rooms.all() for r, _ in each_reset(room.resets)
                if isinstance(r, LoadMob) and r.mob == vnum]  # fmt: skip
        uses += [f"shop {s.vnum} (its keeper)" for s in g.shops.all() if s.keeper == vnum]
        uses += [f"guild {gd.vnum} (its master)" for gd in g.guilds.all() if gd.gm == vnum]
        _in_use(uses, self.singular, number)
        if g.delete_mob_prototype(vnum) is None:
            raise Refused("cannot_delete", f"Mob {number} couldn't be deleted.")
        save_mobiles(g, g.zone_holding(number))

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        within = _listed_zone(g, zone)
        out: list[BaseModel] = []
        for v, mob in g.mob_prototypes.visit():
            n = v.value
            if within is not None and not within.bot <= n <= within.top:
                continue
            if not _matches(q, n, mob.name, mob.short_descr):
                continue
            holder = g.zone_holding(n)
            out.append(MobListed(number=n, name=mob.short_descr, keywords=mob.name, level=mob.race_level,
                                 zone=holder.number.value if holder else None,
                                 editable=_editable(account, holder)))  # fmt: skip
            if len(out) >= limit:
                break
        return out


@register
class Objects(PanelKind):
    thing = "object"
    route = "objects"
    singular = "object"
    model = ObjectPrototypeFile
    listed = ObjectListed

    def may_edit(self, g: GameWorld, account: Account, number: int) -> None:
        zone = _zone_of(g, self.singular, number)
        admin_writes.must_edit(account, zone, zone.number.value)

    def editing(self, g: GameWorld, number: int) -> str | None:
        for d in g.each_connection():
            session = d.olc
            if (isinstance(session, ObjectEditor) and not session.individual and session.vnum == obj_vnum(number)
                    and d.character is not None):  # fmt: skip
                return d.character.name
        return None

    def write(self, g: GameWorld, account: Account, document: BaseModel, new: bool) -> None:
        assert isinstance(document, ObjectPrototypeFile)
        _check(g, "object", document)
        vnum = obj_vnum(document.number)
        read = ObjectPrototype(g)
        try:
            read_object(g, read, document)
        except BadDocument as e:
            raise _bad(e) from None
        # Then as oedit's save: the object it edits made from it, with its triggers apart
        obj = Object(g)
        obj.from_prototype(read)
        triggers = list(obj.proto_script)
        obj.script = None
        obj.proto_script = []
        if g.put_object_prototype(obj, vnum) is None:
            raise Refused("bad_document", f"Object {document.number} couldn't be saved.")
        proto = nn(g.obj_proto(vnum))
        proto.proto_script = triggers  # for new copies
        for live in list(g.each_object()):  # and those in the game
            if live.item_number == vnum:
                live.scripts.extract()
                live.scripts.assign_from_prototype(proto)
        save_objects(g, g.zone_holding(document.number))
        if proto.type_flag == ItemType.BOARD:
            board = g.board(vnum)
            if board is not None:
                save_board(g, board)
            else:
                create_board(g, vnum)

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        vnum = obj_vnum(number)
        uses = [f"a reset in room {room.number}" for room in g.rooms.all() for r, _ in each_reset(room.resets)
                if isinstance(r, LoadObject | GiveObject | WearObject | PutObject | RemoveObject)
                and r.obj == vnum]  # fmt: skip
        uses += [f"shop {s.vnum} (it makes it)" for s in g.shops.all() if vnum in s.producing]
        _in_use(uses, self.singular, number)
        if g.delete_object_prototype(vnum) is None:
            raise Refused("cannot_delete", f"Object {number} couldn't be deleted.")
        save_objects(g, g.zone_holding(number))

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        within = _listed_zone(g, zone)
        out: list[BaseModel] = []
        for v, obj in g.object_prototypes.visit():
            n = v.value
            if within is not None and not within.bot <= n <= within.top:
                continue
            if not _matches(q, n, obj.name, obj.short_description):
                continue
            holder = g.zone_holding(n)
            out.append(ObjectListed(number=n, name=obj.short_description, keywords=obj.name,
                                    type=obj.type_flag.name.lower(), zone=holder.number.value if holder else None,
                                    editable=_editable(account, holder)))  # fmt: skip
            if len(out) >= limit:
                break
        return out


def _editable(account: Account, zone: Zone | None) -> bool:
    try:
        admin_writes.must_edit(account, zone, zone.number.value if zone else None)
    except Refused:
        return False
    return True
