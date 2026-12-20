"""The world's content in the admin panel (PYTHON_PORT.md, "Admin mode"): mob and object prototypes, shops, guilds and
triggers, each a kind of net/admin_kinds.py's, its document its zone's file's record (storage/content_json.py).

Who may edit one is the zone rule, as for rooms: a Builder the zones holding its number that name one of their
characters, an Admin any. A document is put into the game as its telnet editor's save puts it, and its zone's file
saved: a mob or object as medit's and oedit's (put_mob_prototype, put_object_prototype; the copies in the game given its
strings, or made again, and their scripts made again from its triggers; a board for a BOARD object); a shop or guild as
sedit's and gedit's (put_shop, put_guild; a new keeper or master given the shop's or guild's procedure, its own kept
behind it); a trigger as trigedit's (the prototype, and every copy in the game, take the new script for their next
run). What the editors refuse is refused (net/admin_rules.py: their fields' limits, a trigger, mob, object or room that
isn't there, a message that would be an unsafe format).

Deleting a mob or object is as medit's and oedit's delete (every copy in the game extracted), but refused while a reset
loads it, or a shop keeps or makes it, or a guild has it as master: the editors take those out with it, and the
history's undo couldn't put them back. Shops, guilds and triggers have no delete in their editors: here a shop or guild
is deleted (its keeper or master given back its own procedure), and a trigger while nothing has it or attaches it.

Houses, by their rooms, are here too (the zone rule, as hsedit), saved as hsedit saves (etc/hcontrol written if OLC
saves itself); and the objects in the game, by their ids, as iedit edits one (an Implementor only; none made or
deleted)."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import cast

from pydantic import BaseModel

from dbat.consts import MAX_HOUSES, AdminLevel, HouseMode, ItemType, LogLevel, RoomFlag
from dbat.dg.diagnostics import report_compile_errors
from dbat.dg.olc import TriggerEditor
from dbat.dg.triggers import TriggerPrototype
from dbat.entities import Character, Guild, MobPrototype, Object, ObjectPrototype, Shop, Zone
from dbat.entities.flags import set_flag
from dbat.entities.objects import obj_assign
from dbat.entities.resets import (
    AttachTrigger,
    GiveObject,
    LoadMob,
    LoadObject,
    PutObject,
    RemoveObject,
    WearObject,
    each_reset,
)
from dbat.net import admin_rules, admin_writes, staff
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_kinds import PanelKind, register
from dbat.olc.gedit import GuildEditor
from dbat.olc.hsedit import HouseEditor
from dbat.olc.medit import MobEditor
from dbat.olc.oedit import ObjectEditor, commit_individual
from dbat.olc.sedit import ShopEditor
from dbat.storage import content_json, history
from dbat.storage.boards import create_board, save_board
from dbat.storage.content_json import (
    GuildFile,
    LiveObjectDocument,
    MobPrototypeFile,
    ObjectPrototypeFile,
    ShopFile,
    TriggerPrototypeFile,
    read_guild,
    read_mob,
    read_object,
    read_shop,
    read_trigger,
)
from dbat.storage.etc import save_house_control
from dbat.storage.game_json import HouseDocument, house_from_document
from dbat.storage.houses import delete_house
from dbat.storage.world import save_guilds, save_mobiles, save_objects, save_shops, save_triggers
from dbat.storage.world_json import BadDocument
from dbat.structs import GameWorld, House
from dbat.systems.spec_procs import guild as guild_proc
from dbat.systems.spec_procs import shop_keeper
from dbat.util.asserts import nn
from dbat.util.log import mudlog
from dbat.value_semantics import assign
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, raw_or_none, room_vnum, shop_vnum, trig_vnum, zone_vnum

__all__ = [
    "GuildListed",
    "Guilds",
    "HouseListed",
    "Houses",
    "LiveObjectListed",
    "LiveObjects",
    "MobListed",
    "Mobs",
    "ObjectListed",
    "Objects",
    "ShopListed",
    "Shops",
    "TriggerListed",
    "Triggers",
]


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


class ShopListed(BaseModel):
    """A shop, in its list: its keeper's name, if it has one."""

    number: int
    name: str
    keeper: int | None
    zone: int | None
    editable: bool


class GuildListed(BaseModel):
    """A guild, in its list: its master's name, if it has one."""

    number: int
    name: str
    guildmaster: int | None
    zone: int | None
    editable: bool


class TriggerListed(BaseModel):
    """A trigger, in its list."""

    number: int
    name: str
    attach: str  # mob, object or room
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


def _check(g: GameWorld, thing: history.Thing, document: admin_rules.ContentDocument) -> None:
    now = history.document_of(g, thing, document.number)
    admin_rules.must_be_better(
        admin_rules.content_problems(g, cast("admin_rules.ContentDocument", now)) if now is not None else set(),
        admin_rules.content_problems(g, document),
    )


def _bad(e: BadDocument) -> Refused:
    return Refused("bad_document", str(e)[:1].upper() + str(e)[1:] + ".")


def _in_use(uses: list[str], singular: str, number: int) -> None:
    if uses:
        shown = ", ".join(uses[:10]) + (f" and {len(uses) - 10} more" if len(uses) > 10 else "")
        raise Refused("in_use", f"{singular.capitalize()} {number} is used by {shown}: take those out first.")


class _InZone(PanelKind[int]):
    """A kind numbered in its zone's range, whom the zone rule lets edit, listed by zone and by a search."""

    def may_edit(self, g: GameWorld, account: Account, number: int) -> None:
        zone = _zone_of(g, self.singular, number)
        admin_writes.must_edit(account, zone, zone.number.value)

    def editor_number(self, session: object) -> int | None:
        """The number of the one a telnet editor's session has open, if it's an editor of this kind."""
        return None

    def editing(self, g: GameWorld, number: int) -> str | None:
        for d in g.each_connection():
            if d.olc is not None and self.editor_number(d.olc) == number and d.character is not None:
                return d.character.name
        return None

    def rows(self, g: GameWorld) -> list[tuple[int, tuple[str, ...], Callable[[int | None, bool], BaseModel]]]:
        """Each one's number, the texts a search finds it by, and its row in the list (given its zone and whether
        the account may edit it)."""
        return []

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        within = _listed_zone(g, zone)
        out: list[BaseModel] = []
        for n, texts, row in self.rows(g):
            if within is not None and not within.bot <= n <= within.top:
                continue
            if not _matches(q, n, *texts):
                continue
            holder = g.zone_holding(n)
            out.append(row(holder.number.value if holder else None, _editable(account, holder)))
            if len(out) >= limit:
                break
        return out


@register
class Mobs(_InZone):
    thing = "mob"
    route = "mobs"
    singular = "mob"
    model = MobPrototypeFile
    listed = MobListed

    def editor_number(self, session: object) -> int | None:
        return session.vnum.value if isinstance(session, MobEditor) else None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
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

    def rows(self, g: GameWorld) -> list[tuple[int, tuple[str, ...], Callable[[int | None, bool], BaseModel]]]:
        def row(mob: MobPrototype) -> Callable[[int | None, bool], BaseModel]:
            return lambda zone, editable: MobListed(number=mob.vnum.value, name=mob.short_descr, keywords=mob.name,
                                                    level=mob.race_level, zone=zone, editable=editable)  # fmt: skip

        return [(v.value, (mob.name, mob.short_descr), row(mob)) for v, mob in g.mob_prototypes.visit()]


@register
class Objects(_InZone):
    thing = "object"
    route = "objects"
    singular = "object"
    model = ObjectPrototypeFile
    listed = ObjectListed

    def editor_number(self, session: object) -> int | None:
        if isinstance(session, ObjectEditor) and not session.individual:  # (iedit's is an object in the game)
            return session.vnum.value
        return None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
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

    def rows(self, g: GameWorld) -> list[tuple[int, tuple[str, ...], Callable[[int | None, bool], BaseModel]]]:
        def row(obj: ObjectPrototype) -> Callable[[int | None, bool], BaseModel]:
            return lambda zone, editable: ObjectListed(
                number=obj.vnum.value, name=obj.short_description, keywords=obj.name, type=obj.type_flag.name.lower(),
                zone=zone, editable=editable)  # fmt: skip

        return [(v.value, (obj.name, obj.short_description), row(obj)) for v, obj in g.object_prototypes.visit()]


def _named(g: GameWorld, mob: mob_vnum | None) -> str:
    proto = g.mob_proto(mob) if mob is not None else None
    return proto.short_descr if proto is not None else ""


def _take_on(g: GameWorld, holder: Shop | Guild, before: mob_vnum | None, now: mob_vnum | None,
             procedure: Callable[..., object]) -> None:  # fmt: skip
    """A new keeper or master given the shop's or guild's procedure, its own kept behind it (as sedit's set_keeper and
    gedit's set_trainer); the same one keeps what it had; none, none."""
    if now is None:
        holder.func = None
        return
    if now == before:
        return
    index = nn(g.mob_proto(now))
    holder.func = index.func if index.func is not procedure else None
    index.func = procedure


def _give_back(g: GameWorld, holder: Shop | Guild, procedure: Callable[..., object]) -> None:
    """A deleted shop's keeper, or guild's master, given back its own procedure (unless another still uses it)."""
    who = holder.keeper if isinstance(holder, Shop) else holder.gm
    index = g.mob_proto(who) if who is not None else None
    if index is None or index.func is not procedure:
        return
    others = [s for s in g.shops.all() if s.keeper == who] if isinstance(holder, Shop) else [
        gd for gd in g.guilds.all() if gd.gm == who]  # fmt: skip
    if not others:
        index.func = holder.func


@register
class Shops(_InZone):
    thing = "shop"
    route = "shops"
    singular = "shop"
    model = ShopFile
    listed = ShopListed

    def editor_number(self, session: object) -> int | None:
        return session.number.value if isinstance(session, ShopEditor) else None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
        assert isinstance(document, ShopFile)
        _check(g, "shop", document)
        vnum = shop_vnum(document.number)
        edited = Shop(g)
        now = g.shop(vnum)
        if now is not None:
            edited.copy_from(now)  # (its procedure, and what the game keeps of it: its bank account)
        try:
            read_shop(g, edited, document)
        except BadDocument as e:
            raise _bad(e) from None
        if now is not None:
            edited.bankAccount, edited.lastsort, edited.func = now.bankAccount, now.lastsort, now.func
        _take_on(g, edited, now.keeper if now is not None else None, edited.keeper, shop_keeper)
        g.put_shop(edited)
        save_shops(g, g.zone_holding(document.number))

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        shop = nn(g.shop(shop_vnum(number)))
        g.shops.take(shop.vnum)
        _give_back(g, shop, shop_keeper)
        save_shops(g, g.zone_holding(number))

    def rows(self, g: GameWorld) -> list[tuple[int, tuple[str, ...], Callable[[int | None, bool], BaseModel]]]:
        def row(shop: Shop, name: str) -> Callable[[int | None, bool], BaseModel]:
            keeper = shop.keeper.value if shop.keeper is not None else None
            return lambda zone, editable: ShopListed(number=shop.vnum.value, name=name, keeper=keeper, zone=zone,
                                                     editable=editable)  # fmt: skip

        return [(v.value, (name := _named(g, s.keeper),), row(s, name)) for v, s in g.shops.visit()]


@register
class Guilds(_InZone):
    thing = "guild"
    route = "guilds"
    singular = "guild"
    model = GuildFile
    listed = GuildListed

    def editor_number(self, session: object) -> int | None:
        return session.number.value if isinstance(session, GuildEditor) else None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
        assert isinstance(document, GuildFile)
        _check(g, "guild", document)
        vnum = guild_vnum(document.number)
        edited = Guild(g)
        now = g.guild(vnum)
        if now is not None:
            edited.copy_from(now)
        try:
            read_guild(g, edited, document)
        except BadDocument as e:
            raise _bad(e) from None
        if now is not None:
            edited.func = now.func
        _take_on(g, edited, now.gm if now is not None else None, edited.gm, guild_proc)
        g.put_guild(edited)
        save_guilds(g, g.zone_holding(document.number))

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        guild = nn(g.guild(guild_vnum(number)))
        g.guilds.take(guild.vnum)
        _give_back(g, guild, guild_proc)
        save_guilds(g, g.zone_holding(number))

    def rows(self, g: GameWorld) -> list[tuple[int, tuple[str, ...], Callable[[int | None, bool], BaseModel]]]:
        def row(guild: Guild, name: str) -> Callable[[int | None, bool], BaseModel]:
            gm = guild.gm.value if guild.gm is not None else None
            return lambda zone, editable: GuildListed(number=guild.vnum.value, name=name, guildmaster=gm, zone=zone,
                                                      editable=editable)  # fmt: skip

        return [(v.value, (name := _named(g, gd.gm),), row(gd, name)) for v, gd in g.guilds.visit()]


@register
class Triggers(_InZone):
    thing = "trigger"
    route = "triggers"
    singular = "trigger"
    model = TriggerPrototypeFile
    listed = TriggerListed

    def editor_number(self, session: object) -> int | None:
        return session.vnum.value if isinstance(session, TriggerEditor) else None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
        assert isinstance(document, TriggerPrototypeFile)
        _check(g, "trigger", document)
        vnum = trig_vnum(document.number)
        edited = TriggerPrototype(vnum=vnum)
        try:
            read_trigger(edited, document)
        except BadDocument as e:
            raise _bad(e) from None
        # Then as trigedit's save
        index = g.trigger_prototypes.find(vnum)
        if index is not None:
            index.copy_from(edited)
            # Every copy takes the new script for its next run (one running or waiting finishes on the one it started).
            for _, live in g.triggers.visit():
                if live.prototype is index:
                    live.arglist = index.arglist
                    live.name = index.name
                    live.program = index.program
                    live.trigger_type = index.trigger_type
                    live.attach_type = index.attach_type
                    live.narg = index.narg
                    live.data_type = index.data_type
        else:
            g.trigger_prototypes.insert(vnum, edited)
        report_compile_errors(nn(g.trigger_prototypes.find(vnum)))
        save_triggers(nn(g.zone_holding(document.number)))

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        vnum = trig_vnum(number)
        index = nn(g.trigger_prototypes.find(vnum))
        uses = [f"mob {v}" for v, m in g.mob_prototypes.visit() if vnum in m.proto_script]
        uses += [f"object {v}" for v, o in g.object_prototypes.visit() if vnum in o.proto_script]
        uses += [f"room {r.number}" for r in g.rooms.all() if vnum in r.proto_script]
        uses += [f"a reset in room {room.number}" for room in g.rooms.all() for r, _ in each_reset(room.resets)
                 if isinstance(r, AttachTrigger) and r.trigger == vnum]  # fmt: skip
        uses += ["a copy in the game" for _, live in g.triggers.visit() if live.prototype is index][:1]
        _in_use(uses, self.singular, number)
        g.trigger_prototypes.take(vnum)
        save_triggers(nn(g.zone_holding(number)))

    def rows(self, g: GameWorld) -> list[tuple[int, tuple[str, ...], Callable[[int | None, bool], BaseModel]]]:
        def row(trig: TriggerPrototype) -> Callable[[int | None, bool], BaseModel]:
            return lambda zone, editable: TriggerListed(number=trig.vnum.value, name=trig.name,
                                                        attach=trig.attach_type.name.lower(), zone=zone,
                                                        editable=editable)  # fmt: skip

        return [(v.value, (t.name,), row(t)) for v, t in g.trigger_prototypes.visit()]


def _editable(account: Account, zone: Zone | None) -> bool:
    try:
        admin_writes.must_edit(account, zone, zone.number.value if zone else None)
    except Refused:
        return False
    return True


class HouseListed(BaseModel):
    """A house, in its list: its owner's name, if it has one."""

    number: int  # its room's
    name: str  # the room's
    owner: str
    type: str
    guests: int
    zone: int | None
    editable: bool


@register
class Houses(_InZone):
    """The houses, each by its room (as hsedit edits them). A house's saved objects aren't changed here: deleted, as
    in hsedit, its record and its rooms' house flags go, and its objects' file."""

    thing = "house"
    route = "houses"
    singular = "house"
    model = HouseDocument
    listed = HouseListed

    def number_of(self, document: BaseModel) -> int:
        return cast("HouseDocument", document).room

    def editor_number(self, session: object) -> int | None:
        return session.number.value if isinstance(session, HouseEditor) else None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
        assert isinstance(document, HouseDocument)
        now = history.document_of(g, "house", number)
        admin_rules.must_be_better(
            admin_rules.house_problems(g, cast("HouseDocument", now)) if now is not None else set(),
            admin_rules.house_problems(g, document),
        )
        vnum = room_vnum(number)
        existing = g.house(vnum)
        if existing is None and len(g.houses) >= MAX_HOUSES:
            raise Refused("bad_document", f"There are {MAX_HOUSES} houses, as many as there may be.")
        base = existing or House(vnum=vnum, atrium=g.at(0), exit_num=-1, built_on=g.now(), mode=HouseMode.PRIVATE)
        try:
            house = house_from_document(g, document, base)
        except BadDocument as e:
            raise _bad(e) from None
        if new and not document.built_on:
            house.built_on = g.now()  # (as a new one in hsedit)
        # As hsedit's save
        if existing is not None:
            assign(existing, house)
        else:
            g.houses.append(house)
        set_flag(nn(g.room(vnum)), RoomFlag.HOUSE, True)
        if house.atrium.room is not None:
            set_flag(house.atrium.room, RoomFlag.ATRIUM, True)
        mudlog(g, LogLevel.COMPLETE, AdminLevel.BUILDER, True, f"OLC: {account.user} edits house {number}")
        if g.config_info.operation.auto_save_olc:
            save_house_control(g)

    def remove(self, g: GameWorld, account: Account, number: int) -> None:
        # As hsedit's delete
        found = nn(g.house(room_vnum(number)))
        room = g.room(found.vnum)
        if room is not None:
            set_flag(room, RoomFlag.HOUSE, False)
            set_flag(room, RoomFlag.HOUSE_CRASH, False)
        delete_house(g, found.vnum)
        g.houses.remove(found)
        save_house_control(g)

    def rows(self, g: GameWorld) -> list[tuple[int, tuple[str, ...], Callable[[int | None, bool], BaseModel]]]:
        def row(house: House, room: str, owner: str) -> Callable[[int | None, bool], BaseModel]:
            return lambda zone, editable: HouseListed(
                number=raw_or_none(house.vnum), name=room, owner=owner, type=house.mode.name.lower(),
                guests=len(house.guests), zone=zone, editable=editable)  # fmt: skip

        out: list[tuple[int, tuple[str, ...], Callable[[int | None, bool], BaseModel]]] = []
        for house in sorted(g.houses, key=lambda h: raw_or_none(h.vnum)):
            room = g.room(house.vnum)
            name = room.name if room is not None else ""
            owner = g.player_name(house.owner) or "" if house.owner else ""
            out.append((raw_or_none(house.vnum), (name, owner), row(house, name, owner)))
        return out


class LiveObjectListed(BaseModel):
    """An object in the game, in its list: where it is."""

    number: int  # its id
    prototype: int | None
    name: str
    keywords: str
    where: str
    editable: bool


def _where(obj: Object) -> str:
    if obj.worn_by is not None:
        return f"worn by {obj.worn_by.name}"
    if obj.carried_by is not None:
        return f"carried by {obj.carried_by.name}"
    if obj.in_obj is not None:
        return f"in {obj.in_obj.short_description} ({obj.in_obj.id})"
    return str(obj.location)


@register
class LiveObjects(PanelKind[int]):
    """The objects in the game, each by its id, as iedit edits one (an Implementor): it becomes the document, staying
    where it is, the same object, saved as unique from then on. None is made or deleted here (that's play)."""

    thing = "live_object"
    route = "live_objects"
    singular = "object in the game"
    model = LiveObjectDocument
    listed = LiveObjectListed

    def number_of(self, document: BaseModel) -> int:
        return -1  # (an object's id isn't in its document: none is made here)

    def keeps_number(self, document: BaseModel, number: int) -> bool:
        return True  # (its prototype's number is checked as it's written)

    def may_edit(self, g: GameWorld, account: Account, number: int) -> None:
        if staff.level_of(account) < AdminLevel.IMPLEMENTOR:
            raise Refused("not_allowed", "Objects in the game are edited by Implementors and above.")

    def editing(self, g: GameWorld, number: int) -> str | None:
        for d in g.each_connection():
            if isinstance(d.olc, ObjectEditor) and d.olc.individual and d.olc.individual_id == number:
                return d.character.name if d.character is not None else "Someone"
        return None

    def write(self, g: GameWorld, account: Account, number: int, document: BaseModel, new: bool) -> None:
        assert isinstance(document, LiveObjectDocument)
        live = g.objects.find(number)
        if new or live is None:
            raise Refused("bad_document", "Objects in the game aren't made here.")
        if live.item_number is None or document.number != live.item_number.value:
            raise Refused("bad_document", f"Its prototype's number is {raw_or_none(live.item_number)}, and stays so.")
        if document.triggers != [t.value for t in live.proto_script]:
            raise Refused("bad_document", "Its triggers are its prototype's (iedit makes them again from it).")
        now = content_json.live_object_document(live)
        admin_rules.must_be_better(admin_rules.content_problems(g, now), admin_rules.content_problems(g, document))
        read = ObjectPrototype(g)
        try:
            read_object(g, read, document)
        except BadDocument as e:
            raise _bad(e) from None
        # As iedit: a copy of it, as the document has it, committed
        edited = Object(g)
        obj_assign(edited, live)
        for attr in _DOCUMENTED:
            setattr(edited, attr, copy.deepcopy(getattr(read, attr)))
        commit_individual(live, edited)
        mudlog(g, LogLevel.COMPLETE, AdminLevel.BUILDER, True,
               f"OLC: {account.user} iedit a unique #{document.number}")  # fmt: skip

    def listing(self, g: GameWorld, account: Account, q: str | None, zone: int | None, limit: int) -> list[BaseModel]:
        editable = staff.level_of(account) >= AdminLevel.IMPLEMENTOR
        out: list[BaseModel] = []
        for obj in g.each_object():
            if not _matches(q, obj.id, obj.name, obj.short_description, str(raw_or_none(obj.item_number))):
                continue
            out.append(LiveObjectListed(number=obj.id, prototype=raw_or_none(obj.item_number),
                                        name=obj.short_description, keywords=obj.name, where=_where(obj),
                                        editable=editable))  # fmt: skip
            if len(out) >= limit:
                break
        return out


# What an object's document has of it (what read_object sets), and so what the panel's iedit changes
_DOCUMENTED = ("name", "short_description", "description", "action_description", "extra_flags", "wear_flags",
               "bitvector", "type_flag", "value", "weight", "cost", "cost_per_day", "level", "timer", "size",
               "ex_description", "affected", "spellbook")  # fmt: skip
