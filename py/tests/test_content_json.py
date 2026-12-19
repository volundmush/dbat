"""The world's content files (storage/content_json.py): mobs, objects, shops, guilds and triggers, each kind a file a
zone. The fixture world's old files, read and written as JSON, read back the same; a record with some of everything
reads back the same; what's wrong with a file is told with where."""

from __future__ import annotations

import contextlib
import dataclasses
import json
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

from dbat.consts import (
    AffFlag,
    Apply,
    BootMode,
    ExtraFlag,
    ItemType,
    MobFlag,
    Position,
    ScriptType,
    Sex,
    ShopFlag,
    Size,
    TradeFlag,
    WearFlag,
)
from dbat.convert_world import read_old_world
from dbat.dg.program import Program, lex
from dbat.dg.triggers import TriggerPrototype
from dbat.dg.wizard import type_family
from dbat.entities import Guild, Shop
from dbat.entities.affect import Affect
from dbat.entities.game_world import game_world_create
from dbat.entities.shop import ShopBuyType
from dbat.load_error import LoadError
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Skill, Spell
from dbat.storage import content_json
from dbat.storage.content_json import CONTENT_KINDS, ContentKind, content_dumps, content_loads
from dbat.storage.world import boot_index
from dbat.structs import ExtraDescription, GameWorld
from dbat.util.asserts import nn
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, shop_vnum, trig_vnum, zone_vnum

FIXTURE = Path(__file__).resolve().parents[2] / "libs/dbat/tests/fixtures/world"

# what isn't the file's: the world, the count of copies, the special procedure; and what each load rolls
_NOT_COMPARED = frozenset({"world", "number", "func", "height", "weight", "real_abils", "aff_abils", "memory"})


def _plain(v: object) -> object:
    if isinstance(v, Program):
        return [(ln.number, ln.text) for ln in v.lines]
    if dataclasses.is_dataclass(v) and not isinstance(v, type):
        return {f.name: _plain(getattr(v, f.name)) for f in dataclasses.fields(v) if f.name not in _NOT_COMPARED}
    if isinstance(v, list):
        return [_plain(x) for x in cast(list[object], v)]
    return v


def _records(g: GameWorld) -> Iterator[tuple[str, object]]:
    yield from ((f"mob #{v}", _plain(p)) for v, p in g.mob_prototypes.visit())
    yield from ((f"object #{v}", _plain(p)) for v, p in g.object_prototypes.visit())
    yield from ((f"shop #{v}", _plain(p)) for v, p in g.shops.visit())
    yield from ((f"guild #{v}", _plain(p)) for v, p in g.guilds.visit())
    yield from ((f"trigger #{v}", _plain(p)) for v, p in g.trigger_prototypes.visit())


def _old_world(data: Path) -> GameWorld:
    g = game_world_create()
    with contextlib.chdir(data):
        read_old_world(g)
        for mode in (BootMode.MOB, BootMode.OBJ, BootMode.SHP, BootMode.GLD):
            boot_index(g, mode)
    return g


def _written(g: GameWorld) -> dict[ContentKind, list[str]]:
    return {kind: [content_dumps(g, kind, zone) for zone in g.zones.all()] for kind in CONTENT_KINDS}


def _read(texts: dict[ContentKind, list[str]], zones_of: GameWorld) -> GameWorld:
    """The files read into a new world, with zones_of's zones (their ranges say what each file holds)."""
    g = game_world_create()
    for z in zones_of.zones.all():
        zone = g.zones.emplace(z.number)
        zone.number, zone.bot, zone.top = z.number, z.bot, z.top
    for kind in CONTENT_KINDS:
        for i, text in enumerate(texts[kind]):
            content_loads(g, kind, f"{kind}/{i}.json", text)
    return g


@pytest.fixture
def old(tmp_path: Path) -> Path:
    data = tmp_path / "data"
    shutil.copytree(FIXTURE, data)
    return data


def test_the_fixture_world_reads_back_the_same(old: Path) -> None:
    g = _old_world(old)
    texts = _written(g)
    again = _read(texts, g)
    ours, theirs = dict(_records(g)), dict(_records(again))
    assert ours.keys() == theirs.keys()
    assert len(ours) > 200
    wrong = [k for k in ours if ours[k] != theirs[k]]
    assert wrong == [], (wrong[:3], wrong and ours[wrong[0]], wrong and theirs[wrong[0]])
    assert _written(again) == texts  # and written the same again


def test_the_rolls_are_the_old_loads() -> None:
    """A mob's height and weight, and an E mob's abilities, are rolled when it's read, from the same dice."""
    g = game_world_create()
    mobs = json.loads(content_dumps(_full(), "mobs", nn(_full().zone(zone_vnum(3)))))
    content_loads(g, "mobs", "mobs/3.json", json.dumps(mobs))
    mob = nn(g.mob_proto(mob_vnum(300)))
    assert mob.height > 0 and mob.weight > 0
    assert all(5 <= getattr(mob.real_abils, a) <= 100 for a in ("str", "intel", "wis", "dex", "con", "cha"))
    assert mob.aff_abils.str == mob.real_abils.str


def _full() -> GameWorld:
    """Zone 3 with one of each kind, with some of everything a file holds."""
    g = game_world_create()
    zone = g.zones.emplace(zone_vnum(3))
    zone.number, zone.bot, zone.top = zone_vnum(3), 300, 399

    trig = TriggerPrototype(vnum=trig_vnum(300))
    content_json.read_trigger(trig, content_json.TriggerPrototypeFile(number=300, name="greets", script=""))
    trig.attach_type, trig.narg, trig.arglist = ScriptType.OBJECT, 100, "hello\r\nthere"
    family = type_family(ScriptType.OBJECT)
    trig.trigger_type = (family.from_words([0b101])).word(0)
    trig.program = lex("say one\n\n\nsay four\r\n* five\n", "* Empty script")
    g.trigger_prototypes.insert(trig.vnum, trig)

    mob = g.mob_prototypes.emplace(mob_vnum(300))
    mob.nr, mob.name, mob.short_descr = mob_vnum(300), "guard tall", "a tall guard"
    mob.long_descr, mob.description = "A tall guard stands here.\r\n", "Tall.\r\nVery.\r\n"
    mob.mob_flags, mob.affected_by = MobFlag.ISNPC | MobFlag.SENTINEL, AffFlag.INFRAVISION | AffFlag.SANCTUARY
    mob.alignment, mob.race_level, mob.accuracy_mod, mob.armor = -300, 40, 5, 120
    mob.basepl, mob.baseki, mob.basest, mob.gold, mob.exp = 1000, 900, 800, 12, 345
    mob.mob_specials.damnodice, mob.mob_specials.damsizedice, mob.mob_specials.attack_type = 3, 6, 2
    mob.race, mob.sensei, mob.sex, mob.size = Race.SAIYAN, Sensei.PICCOLO, Sex.FEMALE, Size.LARGE
    mob.position, mob.mob_specials.default_pos = Position.SITTING, Position.RESTING
    mob.real_abils.str = 50  # rolled
    mob.health = mob.energy = mob.stamina = 1.0  # as every mob read is
    mob.max_hit, mob.max_mana, mob.max_move, mob.personality = 10, 20, 30, 2
    mob.affected = [Affect(Spell.HEAL, 3, 4, Apply.SKILL, int(Skill.BALANCE.id), AffFlag.SANCTUARY)]
    mob.proto_script = [trig_vnum(300)]

    obj = g.object_prototypes.emplace(obj_vnum(300))
    obj.item_number, obj.name, obj.short_description = obj_vnum(300), "sword long", "a long sword"
    obj.description, obj.action_description = "A long sword lies here.", "You swing it.\r\n"
    obj.type_flag, obj.extra_flags, obj.wear_flags = ItemType.WEAPON, ExtraFlag.GLOW, WearFlag.TAKE | WearFlag.WIELD
    obj.bitvector = AffFlag.INFRAVISION
    obj.value = [3, 2, 0, 5] + [0] * 12
    obj.weight, obj.cost, obj.cost_per_day, obj.level, obj.timer, obj.size = 10, 100, 5, 7, 30, Size.SMALL
    obj.ex_description = [ExtraDescription("blade", "Sharp.\r\n")]
    obj.set_affect(1, Apply.STRENGTH, 2)
    obj.set_spell(0, 7, 3)
    obj.proto_script = [trig_vnum(300)]

    shop = Shop(g)
    shop.vnum, shop.producing, shop.profit_buy, shop.profit_sell = shop_vnum(300), [obj_vnum(300)], 1.25, 0.5
    shop.type = [ShopBuyType(ItemType.WEAPON, "sword"), ShopBuyType(ItemType.ARMOR)]
    shop.no_such_item1, shop.no_such_item2, shop.do_not_buy = "%s Nope.", "%s Nah.", "%s Never."
    shop.missing_cash1, shop.missing_cash2 = "%s Poor.", "%s You're poor."
    shop.message_buy, shop.message_sell = "%s That's %d.", "%s Here's %d."
    shop.temper1, shop.bitvector, shop.keeper = 1, ShopFlag.ALLOW_STEAL, mob_vnum(300)
    shop.with_who, shop.rooms = TradeFlag.NOGOOD, [g.at(300), g.at(301)]
    shop.open1, shop.close1, shop.open2, shop.close2 = 6, 12, 13, 20
    g.shops.insert(shop.vnum, shop)

    guild = Guild(g)
    guild.vnum, guild.skills, guild.feats, guild.charge = guild_vnum(300), {Skill.BALANCE, Skill.DODGE}, {3}, 1.5
    guild.no_such_skill, guild.not_enough_gold, guild.minlvl, guild.gm = "%s What?", "%s Gold!", 5, mob_vnum(300)
    guild.with_who, guild.open, guild.close = TradeFlag.NOEVIL, 1, 23
    g.guilds.insert(guild.vnum, guild)
    return g


def test_everything_reads_back() -> None:
    g = _full()
    texts = _written(g)
    again = _read(texts, g)
    ours, theirs = dict(_records(g)), dict(_records(again))
    assert ours.keys() == theirs.keys() == {"mob #300", "object #300", "shop #300", "guild #300", "trigger #300"}
    for k in ours:
        assert ours[k] == theirs[k], k
    assert _written(again) == texts
    mob = json.loads(texts["mobs"][0])["mobs"][0]
    assert mob["race"] == "saiyan" and mob["sensei"] == "piccolo" and mob["size"] == "large"
    assert mob["affects"][0]["ability"] == "spell:heal" and mob["exp"] == 345 and mob["personality"] == 2
    script = json.loads(texts["triggers"][0])["triggers"][0]["script"]
    assert script == "say one\n\n\nsay four\n* five\n"  # line four is still line four
    assert nn(again.trigger_prototypes.find(trig_vnum(300))).program.lines[1].number == 4  # pyright: ignore
    obj = json.loads(texts["objects"][0])["objects"][0]
    assert obj["values"] == [3, 2, 0, 5] and obj["affects"] == [{}, {"location": "strength", "modifier": 2}]


def test_a_mob_of_no_size_of_its_own_and_never_rolled() -> None:
    g = _full()
    mob = nn(g.mob_proto(mob_vnum(300)))
    mob.size, mob.real_abils.str = None, 0
    f = json.loads(content_dumps(g, "mobs", nn(g.zone(zone_vnum(3)))))["mobs"][0]
    assert "size" not in f and f["roll_abilities"] is False
    again = game_world_create()
    content_loads(again, "mobs", "mobs/3.json", json.dumps({"format": 1, "zone": 3, "mobs": [f]}))
    made = nn(again.mob_proto(mob_vnum(300)))
    assert made.size is None and made.real_abils.str == 0


@pytest.mark.parametrize(
    ("kind", "record", "told"),
    [
        ("mobs", {"number": 5, "keywords": "x", "short_description": "x", "long_description": "x", "wings": 2},
         "#5, wings: Extra inputs are not permitted"),
        ("mobs", {"number": 5, "keywords": "x", "short_description": "x", "long_description": "x", "race": "elf"},
         "#5: there is no race 'elf'"),
        ("objects", {"number": 6, "keywords": "x", "short_description": "x", "long_description": "x",
                     "flags": ["shiny"]}, "#6: there is no extra flag 'shiny'"),
        ("objects", {"number": 6, "keywords": "", "short_description": "x", "long_description": "x"},
         "#6: it has no keywords"),
        ("shops", {"number": 7, "buys": [{"type": "Weapon"}]}, "#7: there is no item type 'Weapon'"),
        ("guilds", {"number": 8, "skills": ["juggling"]}, "#8: there is no skill 'juggling'"),
        ("triggers", {"number": 9, "name": "x", "attach": "room", "types": ["greet"]},
         "#9: there is no trigger type 'greet'"),
    ],
)  # fmt: skip
def test_what_is_wrong_is_told(kind: ContentKind, record: dict[str, object], told: str) -> None:
    text = json.dumps({"format": 1, "zone": 0, kind: [record]})
    with pytest.raises(LoadError) as e:
        content_loads(game_world_create(), kind, f"{kind}/0.json", text)
    assert told in str(e.value)


def test_defined_twice() -> None:
    record = {"number": 5, "name": "x"}
    text = json.dumps({"format": 1, "zone": 0, "triggers": [record, record]})
    with pytest.raises(LoadError, match="#5: it is defined twice"):
        content_loads(game_world_create(), "triggers", "triggers/0.json", text)


def test_a_missing_product_and_keeper_are_left_out() -> None:
    text = json.dumps({"format": 1, "zone": 0, "shops": [{"number": 7, "products": [123], "keeper": 456}]})
    g = game_world_create()
    content_loads(g, "shops", "shops/0.json", text)
    shop = nn(g.shops.find(shop_vnum(7)))
    assert shop.producing == [] and shop.keeper is None
