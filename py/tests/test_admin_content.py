"""The world's content in the admin panel (net/admin_content.py): mobs, objects, shops, guilds and triggers. A change
made there and the same change made in its telnet editor give the same file; the copies in the game follow; a shop's
keeper and a guild's master take on its procedure; what the editors refuse is refused; who may; deleting (refused while
in use), making, and undoing; and the routes, with the forms' choices."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from admin_serving import AdminSite, admin_site_fixture, bearer_for

from dbat.consts import AdminLevel
from dbat.entities import Character
from dbat.harness import th
from dbat.net import admin_kinds, admin_writes
from dbat.net.account_service import Refused
from dbat.net.accounts import Account
from dbat.net.admin_content import MobListed, Mobs, Objects
from dbat.net.admin_kinds import PanelKind, kinds
from dbat.net.admin_writes import etag
from dbat.storage.content_json import (
    GuildFile,
    MobPrototypeFile,
    ObjectPrototypeFile,
    ShopFile,
    TriggerPrototypeFile,
    guild_document,
    mob_document,
    object_document,
    shop_document,
    trigger_document,
)
from dbat.storage.history import document_of
from dbat.structs import GameWorld
from dbat.systems.spec_procs import guild as guild_proc
from dbat.systems.spec_procs import shop_keeper
from dbat.util.asserts import nn
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, shop_vnum, trig_vnum

_FIXTURES = (admin_site_fixture,)

BOSS = Account("Boss", superuser_level=AdminLevel.IMPLEMENTOR)
STRANGER = Account("Probe", slots=["Builder", "Empty", "Empty"], superuser_level=AdminLevel.BUILDER)
FIXTURE = Account("Maker", slots=["Fixture", "Empty", "Empty"], superuser_level=AdminLevel.BUILDER)  # zone 3's builder

MOBS = kinds()["mob"]
OBJECTS = kinds()["object"]
SHOPS = kinds()["shop"]
GUILDS = kinds()["guild"]
TRIGGERS = kinds()["trigger"]


@pytest.fixture
def world() -> Iterator[GameWorld]:
    g = th.th_boot_at(1_800_000_000)
    yield g
    th.th_shutdown(g)


def _refused(code: str, work: Any, *args: Any) -> str:
    with pytest.raises(Refused) as e:
        work(*args)
    assert e.value.code == code, e.value.text
    return e.value.text


def _mob(g: GameWorld, n: int) -> MobPrototypeFile:
    return mob_document(nn(g.mob_proto(mob_vnum(n))))


def _obj(g: GameWorld, n: int) -> ObjectPrototypeFile:
    return object_document(nn(g.obj_proto(obj_vnum(n))))


def _shop(g: GameWorld, n: int) -> ShopFile:
    return shop_document(nn(g.shop(shop_vnum(n))))


def _guild(g: GameWorld, n: int) -> GuildFile:
    return guild_document(nn(g.guild(guild_vnum(n))))


def _trigger(g: GameWorld, n: int) -> TriggerPrototypeFile:
    return trigger_document(nn(g.trigger_prototypes.find(trig_vnum(n))))


def _tag(g: GameWorld, kind: PanelKind[int], n: int) -> str:
    return etag(nn(document_of(g, kind.thing, n)))


def _mason(g: GameWorld) -> Character:
    ch = th.th_player(g, "Mason", AdminLevel.IMPLEMENTOR)
    ch.leave()
    ch.put_at(g.at(300))
    th.th_take_output(ch)
    return ch


def _type(ch: Character, *lines: str) -> str:
    th.th_take_output(ch)
    for line in lines:
        th.th_type(ch, line)
    return th.th_output(ch)


def _file(g: GameWorld, kind: str) -> str:
    """Zone 3's file of the kind, as the database has it."""
    th.th_world_files(g)
    return Path(f"world/{kind}/3.json").read_text(encoding="utf-8")


def test_a_change_saves_as_the_editors_do() -> None:
    """The same change, in medit and oedit, and in the panel: the same files, and the same documents."""
    g = th.th_boot_at(1_800_000_000)
    ch = _mason(g)
    alignment = nn(g.mob_proto(mob_vnum(300))).alignment
    _type(ch, "medit 300", "7", str(alignment + 10), "q", "y")
    _type(ch, "oedit 301", "2", "a renamed blade", "q", "y")
    by_editor = (_file(g, "mobs"), _file(g, "objects"), _mob(g, 300), _obj(g, 301))
    th.th_shutdown(g)

    g = th.th_boot_at(1_800_000_000)
    mob = _mob(g, 300).model_copy(update={"alignment": alignment + 10})
    admin_kinds.put(g, BOSS, MOBS, 300, mob, _tag(g, MOBS, 300))
    obj = _obj(g, 301).model_copy(update={"short_description": "a renamed blade"})
    admin_kinds.put(g, BOSS, OBJECTS, 301, obj, _tag(g, OBJECTS, 301))
    assert (_file(g, "mobs"), _file(g, "objects"), _mob(g, 300), _obj(g, 301)) == by_editor
    assert [c.key for c in g.changes.history()][:2] == ["#O301", "#M300"]
    th.th_shutdown(g)


def test_the_copies_in_the_game_follow(world: GameWorld) -> None:
    g = world
    live = [c for c in g.each_character() if c.nr == mob_vnum(300)]
    assert live
    admin_kinds.put(g, BOSS, MOBS, 300, _mob(g, 300).model_copy(update={"short_description": "a new face"}),
                    _tag(g, MOBS, 300))  # fmt: skip
    assert all(c.short_descr == "a new face" for c in live)

    copies = [o for o in g.each_object() if o.item_number == obj_vnum(300)]
    assert copies
    admin_kinds.put(g, BOSS, OBJECTS, 300, _obj(g, 300).model_copy(update={"short_description": "a new box"}),
                    _tag(g, OBJECTS, 300))  # fmt: skip
    assert all(o.short_description == "a new box" for o in copies)
    assert nn(g.obj_proto(obj_vnum(300))).short_description == "a new box"


def test_what_the_editors_refuse(world: GameWorld) -> None:
    g = world
    mob = _mob(g, 300)
    text = _refused("bad_document", admin_kinds.put, g, BOSS, MOBS, 300, mob.model_copy(update={"alignment": 5000}),
                    "*")  # fmt: skip
    assert text == "Alignment is above 1000."
    text = _refused("bad_document", admin_kinds.put, g, BOSS, MOBS, 300, mob.model_copy(update={"triggers": [999]}),
                    "*")  # fmt: skip
    assert text == "Triggers.0: there is no trigger 999."
    _refused("bad_document", admin_kinds.put, g, BOSS, MOBS, 300, mob.model_copy(update={"race": "wookiee"}), "*")
    obj = _obj(g, 301)
    _refused("bad_document", admin_kinds.put, g, BOSS, OBJECTS, 301, obj.model_copy(update={"keywords": ""}), "*")
    text = _refused("bad_document", admin_kinds.put, g, BOSS, OBJECTS, 301,
                    obj.model_copy(update={"values": {"nonsense": 5}}), "*")  # fmt: skip
    assert "has no value 'nonsense'" in text
    _refused("bad_document", admin_kinds.put, g, BOSS, OBJECTS, 301, obj.model_copy(update={"weight": -1}), "*")
    assert _mob(g, 300) == mob and _obj(g, 301) == obj  # (nothing changed)


def test_who_may(world: GameWorld) -> None:
    g = world
    mob = _mob(g, 300).model_copy(update={"alignment": 1})
    assert admin_kinds.put(g, STRANGER, MOBS, 300, mob, "*") is not None  # (any Builder: a mob is no zone's)
    assert admin_kinds.put(g, FIXTURE, MOBS, 300, mob.model_copy(update={"alignment": 2}), "*") is not None
    below = Account("Watcher", slots=["Builder", "Empty", "Empty"], superuser_level=AdminLevel.IMMORTAL)
    assert (
        _refused("not_staff", admin_kinds.put, g, below, MOBS, 300, mob, "*") == "Only staff may use the admin panel."
    )

    def editable(account: Account) -> list[bool]:
        return [MobListed.model_validate(m.model_dump()).editable for m in Mobs().listing(g, account, None, 3, 1000)]

    assert editable(STRANGER) and all(editable(STRANGER)) and all(editable(FIXTURE))


def test_open_in_an_editor(world: GameWorld) -> None:
    g = world
    ch = _mason(g)
    _type(ch, "medit 300")
    assert "Mason has it open" in _refused("being_edited", admin_kinds.put, g, BOSS, MOBS, 300, _mob(g, 300), "*")
    _type(ch, "q")
    _type(ch, "oedit 301")
    _refused("being_edited", admin_kinds.put, g, BOSS, OBJECTS, 301, _obj(g, 301), "*")
    _type(ch, "q")
    assert admin_kinds.put(g, BOSS, OBJECTS, 301, _obj(g, 301), "*") is None  # (nothing changed)


def test_make_delete_and_undo(world: GameWorld) -> None:
    g = world
    made = nn(
        admin_kinds.create(g, BOSS, MOBS, _mob(g, 300).model_copy(update={"number": 340, "triggers": [], "armor": 10}))
    )
    assert (made.key, made.action) == ("#M340", "create")
    assert '"number": 340' in _file(g, "mobs")
    spawned = nn(g.mob_proto(mob_vnum(340))).spawn()
    spawned.put_at(g.at(300))
    gone = nn(admin_kinds.delete(g, BOSS, MOBS, 340, _tag(g, MOBS, 340)))
    assert g.mob_proto(mob_vnum(340)) is None and '"number": 340' not in _file(g, "mobs")
    assert spawned.is_dead()  # (its copies extracted, as medit's delete does)
    admin_writes.undo(g, BOSS, gone.id)
    assert nn(g.mob_proto(mob_vnum(340))).short_descr == nn(g.mob_proto(mob_vnum(300))).short_descr

    text = _refused("in_use", admin_kinds.delete, g, BOSS, MOBS, 300, "*")
    assert text.startswith("Mob 300 is used by a reset in room ")
    assert "shop 300 (its keeper)" in _refused("in_use", admin_kinds.delete, g, BOSS, MOBS, 301, "*")
    assert "guild 300 (its master)" in _refused("in_use", admin_kinds.delete, g, BOSS, MOBS, 331, "*")
    assert "shop 300 (it makes it)" in _refused("in_use", admin_kinds.delete, g, BOSS, OBJECTS, 302, "*")
    assert nn(g.mob_proto(mob_vnum(300))) and nn(g.obj_proto(obj_vnum(302)))

    changed = nn(admin_kinds.put(g, BOSS, OBJECTS, 301, _obj(g, 301).model_copy(update={"cost": 77}), "*"))
    gone = nn(admin_kinds.delete(g, BOSS, OBJECTS, 301, "*"))
    assert g.obj_proto(obj_vnum(301)) is None
    admin_writes.undo(g, BOSS, gone.id)
    admin_writes.undo(g, BOSS, changed.id)
    assert nn(g.obj_proto(obj_vnum(301))).cost != 77


def test_a_number_too_big(world: GameWorld) -> None:
    g = world
    mob = _mob(g, 300).model_copy(update={"number": 2**31, "triggers": []})
    assert (
        _refused("bad_document", admin_kinds.create, g, BOSS, MOBS, mob) == "A mob's number can't be above 2147483647."
    )


def test_a_board(world: GameWorld) -> None:
    g = world
    assert g.board(obj_vnum(353)) is None
    admin_kinds.create(g, BOSS, OBJECTS, _obj(g, 340).model_copy(update={"number": 353}))
    assert g.board(obj_vnum(353)) is not None
    assert (
        _refused("exists", admin_kinds.create, g, BOSS, OBJECTS, _obj(g, 340).model_copy(update={"number": 353}))
        == "There is an object 353 already."
    )


def test_the_routes(admin_site: AdminSite) -> None:
    def client(c: httpx.Client) -> None:
        boss = bearer_for(c, "Boss")
        mobs = c.get("/admin/mobs", headers=boss, params={"zone": 3}).json()
        assert [m["number"] for m in mobs][:3] == [300, 301, 302]
        assert set(mobs[0]) == {"number", "name", "keywords", "level", "zone", "editable"}
        assert c.get("/admin/mobs", headers=boss, params={"q": "301"}).json()[0]["number"] == 301
        assert c.get("/admin/mobs", headers=boss, params={"zone": 99}).json()["error"] == "no_such_zone"
        objects = c.get("/admin/objects", headers=boss, params={"zone": 3, "limit": 2}).json()
        assert [(o["number"], o["type"]) for o in objects] == [(300, "container"), (301, "weapon")]

        schema = c.get("/admin/mobs/schema", headers=boss).json()
        props = schema["properties"]
        assert "saiyan" in props["race"]["enum"] and props["race"]["options"]["enum_titles"][0]
        assert props["alignment"]["maximum"] == 1000 and props["alignment"]["title"] == "Alignment"
        assert "standing" in props["position"]["enum"] and props["number"]["readOnly"]
        props = c.get("/admin/objects/schema", headers=boss).json()["properties"]
        assert "weapon" in props["type"]["enum"] and props["flags"]["format"] == "checkbox"

        r = c.get("/admin/mobs/300", headers=boss)
        body = r.json() | {"long_description": "Someone new stands here.\n"}
        put = c.put("/admin/mobs/300", json=body, headers=boss | {"If-Match": r.headers["ETag"]})
        assert put.status_code == 200 and put.json()["long_description"] == "Someone new stands here.\n"
        refused = c.delete("/admin/mobs/300", headers=boss | {"If-Match": put.headers["ETag"]})
        assert (refused.status_code, refused.json()["error"]) == (409, "in_use")
        history = c.get("/admin/history", headers=boss, params={"kind": "mob"}).json()
        assert [(h["key"], h["action"]) for h in history] == [("#M300", "change")]

    admin_site.run(client)


def test_the_kinds() -> None:
    assert isinstance(MOBS, Mobs) and isinstance(OBJECTS, Objects)


def test_shops_guilds_and_triggers_save_as_the_editors_do() -> None:
    g = th.th_boot_at(1_800_000_000)
    ch = _mason(g)
    _type(ch, "sedit 300", "5", "1.5", "q", "y")
    _type(ch, "gedit 300", "5", "2.5", "q", "y")
    _type(ch, "trigedit 300", "1", "renamed by trigedit", "q", "y")
    by_editor = (_file(g, "shops"), _file(g, "guilds"), _file(g, "triggers"), _shop(g, 300), _guild(g, 300),
                 _trigger(g, 300))  # fmt: skip
    th.th_shutdown(g)

    g = th.th_boot_at(1_800_000_000)
    admin_kinds.put(g, BOSS, SHOPS, 300, _shop(g, 300).model_copy(update={"buy_profit": 1.5}), "*")
    admin_kinds.put(g, BOSS, GUILDS, 300, _guild(g, 300).model_copy(update={"charge": 2.5}), "*")
    admin_kinds.put(g, BOSS, TRIGGERS, 300, _trigger(g, 300).model_copy(update={"name": "renamed by trigedit"}), "*")
    assert (_file(g, "shops"), _file(g, "guilds"), _file(g, "triggers"), _shop(g, 300), _guild(g, 300),
            _trigger(g, 300)) == by_editor  # fmt: skip
    assert [c.key for c in g.changes.history()][:3] == ["#T300", "#G300", "#SH300"]
    th.th_shutdown(g)


def test_a_keeper_and_a_master_take_on_the_procedure(world: GameWorld) -> None:
    g = world
    own = nn(g.mob_proto(mob_vnum(302))).func
    assert own is not shop_keeper and own is not guild_proc
    admin_kinds.put(g, BOSS, SHOPS, 300, _shop(g, 300).model_copy(update={"keeper": 302}), "*")
    shop = nn(g.shop(shop_vnum(300)))
    assert (shop.keeper, nn(g.mob_proto(mob_vnum(302))).func, shop.func) == (mob_vnum(302), shop_keeper, own)
    admin_kinds.put(g, BOSS, SHOPS, 300, _shop(g, 300).model_copy(update={"buy_profit": 2.0}), "*")
    assert nn(g.shop(shop_vnum(300))).func is own  # (the same keeper keeps what it had)
    gone = nn(admin_kinds.delete(g, BOSS, SHOPS, 300, "*"))
    assert g.shop(shop_vnum(300)) is None and nn(g.mob_proto(mob_vnum(302))).func is own
    admin_writes.undo(g, BOSS, gone.id)
    assert nn(g.shop(shop_vnum(300))).keeper == mob_vnum(302)
    assert nn(g.mob_proto(mob_vnum(302))).func is shop_keeper

    admin_kinds.put(g, BOSS, GUILDS, 300, _guild(g, 300).model_copy(update={"guildmaster": 310}), "*")
    assert nn(g.mob_proto(mob_vnum(310))).func is guild_proc
    admin_kinds.put(g, BOSS, GUILDS, 300, _guild(g, 300).model_copy(update={"guildmaster": None}), "*")
    assert nn(g.guild(guild_vnum(300))).gm is None


def test_shops_guilds_and_triggers_refused(world: GameWorld) -> None:
    g = world
    shop = _shop(g, 300)

    def refused(kind: PanelKind[int], number: int, document: Any) -> str:
        return _refused("bad_document", admin_kinds.put, g, BOSS, kind, number, document, "*")

    assert refused(SHOPS, 300, shop.model_copy(update={"keeper": 999})) == "Keeper: there is no mob 999."
    assert refused(SHOPS, 300, shop.model_copy(update={"products": [999]})) == "Products.0: there is no object 999."
    assert refused(SHOPS, 300, shop.model_copy(update={"rooms": [98765]})) == "Rooms.0: there is no room 98765."
    assert refused(SHOPS, 300, shop.model_copy(update={"open1": 30})) == "Open1 is above 28."
    assert refused(SHOPS, 300, shop.model_copy(update={"message_buy": "%s costs %s"})).startswith("Message_buy: ")
    guild = _guild(g, 300)
    assert refused(GUILDS, 300, guild.model_copy(update={"guildmaster": 999})) == "Guildmaster: there is no mob 999."
    refused(GUILDS, 300, guild.model_copy(update={"skills": ["no such skill"]}))
    trigger = _trigger(g, 300)
    assert refused(TRIGGERS, 300, trigger.model_copy(update={"narg": 500})) == "Narg is above 100."
    refused(TRIGGERS, 300, trigger.model_copy(update={"attach": "planet"}))
    assert (_shop(g, 300), _guild(g, 300), _trigger(g, 300)) == (shop, guild, trigger)


def test_a_trigger_changed_and_deleted(world: GameWorld) -> None:
    g = world
    live = next(t for _, t in g.triggers.visit() if t.prototype is not None)
    number = nn(live.prototype).vnum.value
    script = "%echo% changed in the panel\n"
    admin_kinds.put(g, BOSS, TRIGGERS, number, _trigger(g, number).model_copy(update={"script": script}), "*")
    assert nn(live.program).script().strip() == "%echo% changed in the panel"
    assert _refused("in_use", admin_kinds.delete, g, BOSS, TRIGGERS, number, "*").startswith(
        f"Trigger {number} is used"
    )

    made = nn(admin_kinds.create(g, BOSS, TRIGGERS, _trigger(g, number).model_copy(update={"number": 399})))
    assert made.key == "#T399" and '"number": 399' in _file(g, "triggers")
    gone = nn(admin_kinds.delete(g, BOSS, TRIGGERS, 399, "*"))
    assert g.trigger_prototypes.find(trig_vnum(399)) is None
    admin_writes.undo(g, BOSS, gone.id)
    assert nn(g.trigger_prototypes.find(trig_vnum(399))).name == _trigger(g, number).name


def test_shops_guilds_and_triggers_routes(admin_site: AdminSite) -> None:
    def client(c: httpx.Client) -> None:
        boss = bearer_for(c, "Boss")
        shops = c.get("/admin/shops", headers=boss, params={"zone": 3}).json()
        assert shops[0] | {"name": ""} == {"number": 300, "name": "", "keeper": 301, "zone": 3, "editable": True}
        guilds = c.get("/admin/guilds", headers=boss).json()
        assert [(x["number"], x["guildmaster"]) for x in guilds] == [(300, 331)]
        triggers = c.get("/admin/triggers", headers=boss, params={"zone": 3, "limit": 1}).json()
        assert set(triggers[0]) == {"number", "name", "attach", "zone", "editable"}
        props = c.get("/admin/shops/schema", headers=boss).json()["properties"]
        assert props["open1"]["maximum"] == 28 and props["refuses"]["format"] == "checkbox"
        props = c.get("/admin/guilds/schema", headers=boss).json()["properties"]
        assert "punch" in props["skills"]["items"]["enum"]
        props = c.get("/admin/triggers/schema", headers=boss).json()["properties"]
        assert props["attach"]["enum"] == ["mob", "object", "room"] and props["script"]["format"] == "textarea"
        r = c.get("/admin/shops/300", headers=boss)
        put = c.put("/admin/shops/300", json=r.json() | {"temper": 1}, headers=boss | {"If-Match": r.headers["ETag"]})
        assert put.status_code == 200 and put.json()["temper"] == 1

    admin_site.run(client)
