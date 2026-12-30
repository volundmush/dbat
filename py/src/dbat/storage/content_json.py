"""The world's content files, beside the zone files (storage/world_json.py), one of each kind for each zone:

    world/mobs/<zone>.json       its mob prototypes
    world/objects/<zone>.json    its object prototypes
    world/shops/<zone>.json      its shops
    world/guilds/<zone>.json     its guilds
    world/triggers/<zone>.json   its triggers

The models below are the files' format, written as the zone files are: a field at its default isn't written, one the
models don't know (or of the wrong type) stops the load with where it is, flags and choices go by their names in the
code in lowercase, races and senseis by their keys, and line ends are "\\n". A record's document (the admin panel's) is
its file's part.

Loading one does what the old files' loaders did besides reading (legacy/mobiles.py and the rest): a mob's height,
weight and (for one that rolls them) abilities rolled, a portal's timer, the load rules; so a world loads the same from
either. What the old files lost is kept: a mob's experience and personality, an object's timer.

Importing this loads pydantic (a tenth of a second)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, ClassVar, Literal, cast

from pydantic import BaseModel, ValidationError, model_validator

from dbat.consts import (
    MAX_OBJ_AFFECT,
    MAX_SHOP_OBJ,
    MIN_LANGUAGES,
    NUM_FEATS_DEFINED,
    NUM_OBJ_VAL_POSITIONS,
    SKILL_LANG_COMMON,
    SPELLBOOK_SIZE,
    AffFlag,
    Apply,
    ExtraFlag,
    ItemType,
    MobFlag,
    Position,
    ScriptType,
    Sex,
    ShopFlag,
    ShopMessage,
    Size,
    TradeFlag,
    WearFlag,
    guild_default_no_gold,
    guild_default_no_skill,
    shop_default_msgs,
)
from dbat.dg.diagnostics import report_compile_errors
from dbat.dg.program import Program, lex
from dbat.dg.triggers import TriggerPrototype
from dbat.dg.wizard import type_family
from dbat.entities import Character, Guild, MobPrototype, ObjectPrototype, Shop, Zone
from dbat.entities.affect import Affect, affect_checked_specific, affect_is_loadable
from dbat.entities.characters import clear_char
from dbat.entities.flags import set_flag
from dbat.entities.object import ObjectTemplate
from dbat.entities.objects import clear_object
from dbat.entities.shop import ShopBuyType
from dbat.item_values import NamedValue, WrongValues, named_values, positional_values
from dbat.legacy.load_rules import (
    article_in_lowercase,
    autobalance_starts_bare,
    drink_container_weight,
    infravision_unless_human,
    not_dead_yet_cleared,
    object_charm_cleared,
    portal_and_hatch_dcs,
    portal_timer,
    suntzu_weapon_types,
)
from dbat.legacy.objects import check_object
from dbat.load_error import LoadError
from dbat.races import Race
from dbat.senseis import Sensei
from dbat.skills import Ability, Skill, Spell
from dbat.storage.world_json import (
    BadDocument,
    ExtraFile,
    FileModel,
    file_text,
    flag_names,
    flags_named,
    game_text,
    member_named,
    name_of,
    place_read,
    place_value,
)
from dbat.structs import ExtraDescription, GameWorld
from dbat.systems.races import set_height_and_weight_by_race
from dbat.systems.shop import npc_msg_format_problem
from dbat.util.log import mud_log
from dbat.util.stringutils import CAP
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, shop_vnum, trig_vnum

__all__ = [
    "CONTENT_KINDS",
    "ContentKind",
    "GuildFile",
    "LiveObjectDocument",
    "MobPrototypeFile",
    "ObjectPrototypeFile",
    "ShopFile",
    "TriggerPrototypeFile",
    "content_dumps",
    "content_loads",
    "empty_dumps",
    "guild_document",
    "live_object_document",
    "mob_document",
    "object_document",
    "read_guild",
    "read_mob",
    "read_object",
    "read_shop",
    "read_trigger",
    "script_text",
    "shop_document",
    "trigger_document",
]

type ContentKind = Literal["mobs", "objects", "shops", "guilds", "triggers"]
CONTENT_KINDS: tuple[ContentKind, ...] = ("triggers", "mobs", "objects", "shops", "guilds")  # the order they load in


# ---- the format --------------------------------------------------------------------------------------------------


class MobAffectFile(FileModel):
    """An affect a mob is made with."""

    ability: str | None = None  # what it comes from: "skill:<name>" or "spell:<name>"
    duration: int = 0
    modifier: int = 0
    location: str = "none"
    specific: int = 0  # the skill or feat it changes, by number
    flag: str = "dontuse"  # the affect flag it gives


class MobPrototypeFile(FileModel):
    number: int
    keywords: str
    short_description: str
    long_description: str
    description: str = ""
    flags: list[str] = []
    affect_flags: list[str] = []
    alignment: int = 0
    level: int = 0
    accuracy: int = 0
    armor: int = 0
    power: int = 0
    ki: int = 0
    stamina: int = 0
    damage_dice: int = 0  # how many
    damage_sides: int = 0
    gold: int = 0
    exp: int = 0
    race: str = "human"
    sensei: str = "roshi"
    position: str = "standing"
    default_position: str = "standing"
    sex: str = "neutral"
    size: str | None = None  # none: its race's
    attack_type: int = 0  # its bare hands', by number
    roll_abilities: bool = True  # its abilities rolled for its level and race when loaded (else all 0)
    max_hit: int = 0
    max_mana: int = 0
    max_move: int = 0
    affects: list[MobAffectFile] = []
    personality: int = 0
    triggers: list[int] = []


class ObjectAffectFile(FileModel):
    location: str = "none"
    modifier: int = 0
    specific: int = 0


class SpellFile(FileModel):
    spell: int  # by number
    pages: int = 0


class ObjectPrototypeFile(FileModel):
    number: int
    keywords: str
    short_description: str
    long_description: str
    action_description: str = ""
    type: str = "undefined"
    flags: list[str] = []
    wear: list[str] = []
    affect_flags: list[str] = []
    values: dict[str, NamedValue] = {}  # by name, as dbat.item_values has them for its type; those left out are 0
    unnamed_values: dict[str, int] = {}  # by place ("8"): those at a place its type names nothing
    weight: int = 0
    cost: int = 0
    rent: int = 0
    level: int = 0
    timer: int = 0
    size: str = "medium"
    extra_descriptions: list[ExtraFile] = []
    affects: list[ObjectAffectFile] = []  # by place: one at its default is a blank place
    spells: list[SpellFile] = []
    triggers: list[int] = []

    @model_validator(mode="before")
    @classmethod
    def _values_by_place(cls, data: object) -> object:
        """The values as a list, by place, as the files had them before they had names: given their names."""
        if not isinstance(data, dict):
            return data
        document = cast("dict[str, object]", data)
        values = document.get("values")
        item = ItemType.__members__.get(str(document.get("type", "undefined")).upper())
        if not isinstance(values, list) or item is None:
            return document
        places = cast("list[object]", values)
        if len(places) > NUM_OBJ_VAL_POSITIONS or not all(type(n) is int for n in places):
            return document  # (refused as it's read)
        named, unnamed = named_values(item, cast("list[int]", places))
        return {**document, "values": named, "unnamed_values": {str(at): n for at, n in unnamed.items()}}


class LiveObjectDocument(ObjectPrototypeFile):
    """An object in the game, as iedit edits it: as its prototype's document (its number the prototype's, its triggers
    the prototype's: neither changed here)."""


class BuysFile(FileModel):
    type: str
    keywords: str = ""


class ShopFile(FileModel):
    number: int
    products: list[int] = []  # objects
    buy_profit: float = 0.0
    sell_profit: float = 0.0
    buys: list[BuysFile] = []
    no_such_item1: str = ""
    no_such_item2: str = ""
    do_not_buy: str = ""
    missing_cash1: str = ""
    missing_cash2: str = ""
    message_buy: str = ""
    message_sell: str = ""
    temper: int = 0
    flags: list[str] = []
    keeper: int | None = None  # a mob
    refuses: list[str] = []  # with whom it won't trade
    rooms: list[int | str] = []  # rooms, or tiles as "#A2:59:399:2"
    open1: int = 0
    close1: int = 0
    open2: int = 0
    close2: int = 0


class GuildFile(FileModel):
    number: int
    skills: list[str] = []
    feats: list[int] = []
    charge: float = 0.0
    no_such_skill: str = ""
    not_enough_gold: str = ""
    min_level: int = 0
    guildmaster: int | None = None  # a mob
    refuses: list[str] = []
    open: int = 0
    close: int = 0


class TriggerPrototypeFile(FileModel):
    number: int
    name: str
    attach: str = "mob"  # what it's attached to: mob, object or room
    types: list[str] = []  # what makes it run, by the names of its attach type's family
    narg: int = 0
    argument: str = ""
    script: str = ""  # a command to a line


class _ZoneFile(FileModel):
    format: Literal[1]
    zone: int
    kind: ClassVar[ContentKind]


class MobsFile(_ZoneFile):
    kind = "mobs"
    mobs: list[MobPrototypeFile] = []


class ObjectsFile(_ZoneFile):
    kind = "objects"
    objects: list[ObjectPrototypeFile] = []


class ShopsFile(_ZoneFile):
    kind = "shops"
    shops: list[ShopFile] = []


class GuildsFile(_ZoneFile):
    kind = "guilds"
    guilds: list[GuildFile] = []


class TriggersFile(_ZoneFile):
    kind = "triggers"
    triggers: list[TriggerPrototypeFile] = []


_FILES: dict[ContentKind, type[_ZoneFile]] = {
    "mobs": MobsFile,
    "objects": ObjectsFile,
    "shops": ShopsFile,
    "guilds": GuildsFile,
    "triggers": TriggersFile,
}


# ---- reading -----------------------------------------------------------------------------------------------------


def _race(key: str) -> Race:
    race = Race.by_key(key)
    if race is None:
        raise BadDocument(f"there is no race {key!r}")
    return race


def _sensei(key: str) -> Sensei:
    sensei = Sensei.by_key(key)
    if sensei is None:
        raise BadDocument(f"there is no sensei {key!r}")
    return sensei


def _ability(text: str | None) -> Ability | None:
    if text is None:
        return None
    family, _, name = text.partition(":")
    if family == "skill":
        return member_named(Skill, name, "skill")
    if family == "spell":
        return member_named(Spell, name, "spell")
    raise BadDocument(f"an affect's ability is 'skill:<name>' or 'spell:<name>', not {text!r}")


def _ability_text(ability: Ability | None) -> str | None:
    if ability is None:
        return None
    return f"{'skill' if isinstance(ability, Skill) else 'spell'}:{name_of(ability)}"


def _triggers(owner: Character | ObjectPrototype, numbers: list[int]) -> None:
    """The triggers a prototype names, attached as its file's "T" lines were."""
    g = owner.world
    for n in numbers:
        trigger = g.trigger_prototypes.find(trig_vnum(n))
        if trigger is None:
            owner.log_missing_prototype_trigger(trig_vnum(n))
            continue
        owner.proto_script.append(trig_vnum(n))
        owner.take_prototype_trigger(trigger)


def _mob_affect(mob: Character, f: MobAffectFile) -> None:
    flag = flags_named(AffFlag, [f.flag], "affect flag")
    location = member_named(Apply, f.location, "apply")
    af = Affect(type=_ability(f.ability), duration=f.duration, modifier=f.modifier, location=location,
                specific=affect_checked_specific(location, f.specific), bitvector=flag)  # fmt: skip
    if affect_is_loadable(af):
        mob.add_affect(af)
    else:
        mud_log(f"SYSERR: mob {mob.display_name()} has an impossible affect: {f.model_dump_json()}")


def read_mob(g: GameWorld, proto: MobPrototype, f: MobPrototypeFile) -> None:
    """The mob prototype as its file or document has it, in the order the old loader read it (so the same rolls give
    the same mob); BadDocument if it can't be, with the prototype as it was."""
    vnum = mob_vnum(f.number)
    mob = Character(g)  # read into a character, with the code that works on characters, as the old loader did
    clear_char(mob)
    mob.nr = vnum
    mob.name, mob.short_descr = game_text(f.keywords), article_in_lowercase(game_text(f.short_description))
    mob.long_descr, mob.description = game_text(f.long_description), game_text(f.description)
    mob.mob_flags = flags_named(MobFlag, f.flags, "mob flag")
    mob.affected_by = flags_named(AffFlag, f.affect_flags, "affect flag")
    mob.alignment = f.alignment
    set_flag(mob, MobFlag.ISNPC, True)
    not_dead_yet_cleared(mob, vnum)

    a = mob.real_abils
    a.str = a.intel = a.wis = a.dex = a.con = a.cha = 0
    mob.race_level, mob.level_adj, mob.level = f.level, 0, 0
    mob.accuracy_mod, mob.armor = f.accuracy, f.armor
    mob.basepl, mob.baseki, mob.basest = f.power, f.ki, f.stamina
    mob.health = mob.energy = mob.stamina = 1.0
    mob.mob_specials.damnodice, mob.mob_specials.damsizedice = f.damage_dice, f.damage_sides
    mob.gold, mob.exp = f.gold, f.exp
    mob.race, mob.sensei = _race(f.race), _sensei(f.sensei)
    infravision_unless_human(mob)
    mob.set_speaking(SKILL_LANG_COMMON)
    mob.position = member_named(Position, f.position, "position")
    mob.mob_specials.default_pos = member_named(Position, f.default_position, "position")
    mob.sex = member_named(Sex, f.sex, "sex")
    mob.set_speaking(MIN_LANGUAGES)
    set_height_and_weight_by_race(mob)
    autobalance_starts_bare(mob)

    mob.size = None if f.size is None else member_named(Size, f.size, "size")
    mob.mob_specials.attack_type = f.attack_type
    mob.max_hit, mob.max_mana, mob.max_move = f.max_hit, f.max_mana, f.max_move
    for af in f.affects:
        _mob_affect(mob, af)
    mob.personality = f.personality
    if f.roll_abilities:
        mob.roll_mob_stats()
    _triggers(mob, f.triggers)
    mob.reset_affected_abilities()

    clear_char(proto)
    proto.nr = vnum
    proto.number = 0
    proto.func = None
    proto.copy_template(mob)


def _positional_values(item: ItemType, f: ObjectPrototypeFile) -> list[int]:
    if any(not at.isdigit() for at in f.unnamed_values):
        raise BadDocument("its unnamed values are by place: a number")
    try:
        return positional_values(item, f.values, {int(at): n for at, n in f.unnamed_values.items()})
    except WrongValues as e:
        raise BadDocument(str(e)) from None


def read_object(g: GameWorld, obj: ObjectPrototype, f: ObjectPrototypeFile) -> None:
    """The object prototype as its file or document has it; BadDocument if it can't be (the prototype may then be
    half read: read into a fresh one)."""
    vnum = obj_vnum(f.number)
    if not f.keywords:
        raise BadDocument("it has no keywords")
    if len(f.affects) > MAX_OBJ_AFFECT:
        raise BadDocument(f"it has {len(f.affects)} affects, and an object may have {MAX_OBJ_AFFECT}")
    if len(f.spells) > SPELLBOOK_SIZE:
        raise BadDocument(f"it has {len(f.spells)} spells, and a spellbook holds {SPELLBOOK_SIZE}")
    clear_object(obj)
    obj.item_number = vnum
    obj.number = 0
    obj.func = None
    obj.name, obj.short_description = game_text(f.keywords), article_in_lowercase(game_text(f.short_description))
    obj.description = CAP(game_text(f.long_description)) if f.long_description else ""
    obj.action_description = game_text(f.action_description)
    obj.extra_flags = flags_named(ExtraFlag, f.flags, "extra flag")
    obj.wear_flags = flags_named(WearFlag, f.wear, "wear flag")
    obj.bitvector = flags_named(AffFlag, f.affect_flags, "affect flag")
    obj.type_flag = member_named(ItemType, f.type, "item type")
    obj.value = _positional_values(obj.type_flag, f)
    portal_and_hatch_dcs(obj)
    suntzu_weapon_types(obj)
    obj.weight, obj.cost, obj.cost_per_day, obj.level, obj.timer = f.weight, f.cost, f.rent, f.level, f.timer
    obj.size = member_named(Size, f.size, "size")
    drink_container_weight(obj)
    portal_timer(obj)
    obj.ex_description = [
        ExtraDescription(game_text(x.keyword), game_text(x.description)) for x in f.extra_descriptions
    ]
    for i, af in enumerate(f.affects):
        location = member_named(Apply, af.location, "apply")
        obj.set_affect(i, location, af.modifier, affect_checked_specific(location, af.specific))
    for i, spell in enumerate(f.spells):
        obj.set_spell(i, spell.spell, spell.pages)
    _triggers(obj, f.triggers)
    object_charm_cleared(obj, vnum)
    check_object(obj)


def _message(text: str, fallback: str, allow_int: bool, what: str) -> str:
    """A shop's or guild's message, or its default if it is empty or would be an unsafe format for npc_message()."""
    if not text:
        return fallback
    problem = npc_msg_format_problem(text, allow_int)
    if problem is not None:
        mud_log(f"SYSERR: {what}: {problem}; using the default.")
        return fallback
    return text


_SHOP_MESSAGES = (
    ("no_such_item1", ShopMessage.NOITEM1),
    ("no_such_item2", ShopMessage.NOITEM2),
    ("do_not_buy", ShopMessage.NOBUY),
    ("missing_cash1", ShopMessage.NOCASH1),
    ("missing_cash2", ShopMessage.NOCASH2),
    ("message_buy", ShopMessage.BUY),
    ("message_sell", ShopMessage.SELL),
)


def read_shop(g: GameWorld, shop: Shop, f: ShopFile) -> None:
    """The shop as its file or document has it; BadDocument if it can't be. A product with no prototype, and a keeper
    with none, are left out, as the old loader did."""
    vnum = shop_vnum(f.number)
    if len(f.products) > MAX_SHOP_OBJ or len(f.buys) > MAX_SHOP_OBJ or len(f.rooms) > MAX_SHOP_OBJ:
        raise BadDocument(f"a shop's lists hold {MAX_SHOP_OBJ} each")
    shop.vnum = vnum
    shop.producing = [obj_vnum(n) for n in f.products if n >= 0 and g.object_prototypes.find(obj_vnum(n)) is not None]
    shop.profit_buy, shop.profit_sell = f.buy_profit, f.sell_profit
    shop.type = [ShopBuyType(member_named(ItemType, b.type, "item type"), game_text(b.keywords)) for b in f.buys]
    for attr, which in _SHOP_MESSAGES:
        takes_amount = which in (ShopMessage.BUY, ShopMessage.SELL)
        what = f"Shop #{vnum} message #{which.id}"
        text = _message(game_text(getattr(f, attr)), shop_default_msgs[which.id], takes_amount, what)
        setattr(shop, attr, text)
    shop.temper1 = f.temper
    shop.bitvector = flags_named(ShopFlag, f.flags, "shop flag")
    shop.keeper = None if f.keeper is None or g.mob_proto(mob_vnum(f.keeper)) is None else mob_vnum(f.keeper)
    shop.with_who = flags_named(TradeFlag, f.refuses, "trade flag")
    shop.rooms = [place_read(g, r) for r in f.rooms]
    shop.open1, shop.close1, shop.open2, shop.close2 = f.open1, f.close1, f.open2, f.close2
    shop.bankAccount = 0
    shop.lastsort = 0
    shop.func = None


def read_guild(g: GameWorld, guild: Guild, f: GuildFile) -> None:
    """The guild as its file or document has it; BadDocument if it can't be. A guildmaster with no prototype is left
    out, as the old loader did."""
    vnum = guild_vnum(f.number)
    for feat in f.feats:
        if not 0 <= feat < NUM_FEATS_DEFINED:
            raise BadDocument(f"there is no feat {feat}")
    guild.vnum = vnum
    guild.skills = {member_named(Skill, s, "skill") for s in f.skills}
    guild.feats = set(f.feats)
    guild.charge = f.charge
    guild.no_such_skill = _message(
        game_text(f.no_such_skill), guild_default_no_skill, False, f"Guild #{vnum} no_such_skill"
    )
    guild.not_enough_gold = _message(game_text(f.not_enough_gold), guild_default_no_gold, False,
                                     f"Guild #{vnum} not_enough_gold")  # fmt: skip
    guild.minlvl = f.min_level
    guild.gm = (
        None if f.guildmaster is None or g.mob_proto(mob_vnum(f.guildmaster)) is None else mob_vnum(f.guildmaster)
    )
    guild.with_who = flags_named(TradeFlag, f.refuses, "trade flag")
    guild.open, guild.close = f.open, f.close
    guild.func = None


def read_trigger(trig: TriggerPrototype, f: TriggerPrototypeFile) -> None:
    """The trigger as its file or document has it, its script compiled (what doesn't compile is logged); BadDocument
    if it can't be."""
    attach = member_named(ScriptType, f.attach, "attach type")
    types = flags_named(type_family(attach), f.types, "trigger type").word(0)
    trig.vnum = trig_vnum(f.number)
    trig.name = game_text(f.name)
    trig.attach_type = attach
    trig.trigger_type = types
    trig.narg = f.narg
    trig.arglist = game_text(f.argument)
    trig.program = lex(f.script, "* Empty script")  # an empty script gets a placeholder


def _problem(kind: ContentKind, text: str, error: ValidationError) -> str:
    """The first thing wrong with a file, and where: a record by its number, if it has one."""
    from pydantic_core import from_json

    first = error.errors(include_url=False)[0]
    where: list[str] = [str(x) for x in first["loc"]]
    if where[:1] == [kind] and len(where) > 1:
        record: dict[str, Any] = from_json(text)[kind][int(where[1])]
        where[:2] = [f"#{record.get('number', '?')}"]
    return f"{', '.join(where)}: {first['msg']}" if where else first["msg"]


def _load_record(g: GameWorld, kind: ContentKind, f: Any) -> None:
    match kind:
        case "mobs":
            if g.mob_prototypes.find(mob_vnum(f.number)) is not None:
                raise BadDocument("it is defined twice")
            proto = MobPrototype(g)
            read_mob(g, proto, f)
            g.mob_prototypes.insert(mob_vnum(f.number), proto)
        case "objects":
            if g.object_prototypes.find(obj_vnum(f.number)) is not None:
                raise BadDocument("it is defined twice")
            obj = ObjectPrototype(g)
            read_object(g, obj, f)
            g.object_prototypes.insert(obj_vnum(f.number), obj)
        case "shops":
            if g.shops.find(shop_vnum(f.number)) is not None:
                raise BadDocument("it is defined twice")
            shop = Shop(g)
            read_shop(g, shop, f)
            g.shops.insert(shop_vnum(f.number), shop)
        case "guilds":
            if g.guilds.find(guild_vnum(f.number)) is not None:
                raise BadDocument("it is defined twice")
            guild = Guild(g)
            read_guild(g, guild, f)
            g.guilds.insert(guild_vnum(f.number), guild)
        case "triggers":
            if g.trigger_prototypes.find(trig_vnum(f.number)) is not None:
                raise BadDocument("it is defined twice")
            trig = TriggerPrototype(vnum=trig_vnum(f.number))
            read_trigger(trig, f)
            g.trigger_prototypes.insert(trig_vnum(f.number), trig)
            report_compile_errors(trig)


def content_loads(g: GameWorld, kind: ContentKind, path: str, text: str) -> int:
    """A content file's records, put into the world; LoadError if it can't be read. Returns its zone's number. The
    kinds are loaded in CONTENT_KINDS' order (triggers before what names them, mobs and objects before the shops and
    guilds)."""
    model = _FILES[kind]
    try:
        f = model.model_validate_json(text)
    except ValidationError as e:
        raise LoadError(path, 0, _problem(kind, text, e)) from None
    load_records(g, kind, path, getattr(f, kind))
    return f.zone


def load_records(g: GameWorld, kind: ContentKind, path: str, records: Sequence[Any]) -> None:
    """A kind's records (a file's, or the database's), put into the world; LoadError, at path, if one can't be."""
    for record in records:
        try:
            _load_record(g, kind, record)
        except BadDocument as e:
            raise LoadError(path, 0, f"#{record.number}: {e}") from None


# ---- writing -----------------------------------------------------------------------------------------------------


def _get_size(mob: MobPrototype) -> str | None:
    return None if mob.size is None or mob.size is mob.race.size else name_of(mob.size)


def _mob_affect_file(af: Affect) -> MobAffectFile:
    flag = flag_names(af.bitvector)
    return MobAffectFile(
        ability=_ability_text(af.type),
        duration=af.duration,
        modifier=af.modifier,
        location=name_of(af.location),
        specific=af.specific,
        flag=flag[0] if flag else "dontuse",
    )


def mob_document(mob: MobPrototype) -> MobPrototypeFile:
    """The mob prototype as its zone's file has it."""
    ms = mob.mob_specials
    a = mob.real_abils
    rolled = any((a.str, a.intel, a.wis, a.dex, a.con, a.cha))  # one never rolled has every ability 0
    return MobPrototypeFile(
        number=mob.vnum.value,
        keywords=file_text(mob.name),
        short_description=file_text(mob.short_descr),
        long_description=file_text(mob.long_descr),
        description=file_text(mob.description),
        flags=flag_names(mob.mob_flags),
        affect_flags=flag_names(mob.affected_by),
        alignment=mob.alignment,
        level=mob.race_level,
        accuracy=mob.accuracy_mod,
        armor=mob.armor,
        power=mob.basepl,
        ki=mob.baseki,
        stamina=mob.basest,
        damage_dice=ms.damnodice,
        damage_sides=ms.damsizedice,
        gold=mob.gold,
        exp=mob.exp,
        race=mob.race.key,
        sensei=mob.sensei.key,
        position=name_of(mob.position),
        default_position=name_of(ms.default_pos),
        sex=name_of(mob.sex),
        size=_get_size(mob),
        attack_type=ms.attack_type,
        roll_abilities=rolled,
        max_hit=mob.max_hit,
        max_mana=mob.max_mana,
        max_move=mob.max_move,
        affects=[_mob_affect_file(af) for af in mob.affected],
        personality=mob.personality,
        triggers=[t.value for t in mob.proto_script],
    )


def object_document(obj: ObjectTemplate) -> ObjectPrototypeFile:
    """The object prototype as its zone's file has it (or an object in the game, as iedit edits it: its prototype's
    number, -1 if it has none)."""
    values, unnamed = named_values(obj.type_flag, obj.value)
    return ObjectPrototypeFile(
        number=obj.item_number.value if obj.item_number is not None else -1,
        keywords=file_text(obj.name),
        short_description=file_text(obj.short_description),
        long_description=file_text(obj.description),
        action_description=file_text(obj.action_description),
        type=name_of(obj.type_flag),
        flags=flag_names(obj.extra_flags),
        wear=flag_names(obj.wear_flags),
        affect_flags=flag_names(obj.bitvector),
        values=values,
        unnamed_values={str(at): n for at, n in unnamed.items()},
        weight=obj.weight,
        cost=obj.cost,
        rent=obj.cost_per_day,
        level=obj.level,
        timer=obj.timer,
        size=name_of(obj.size),
        extra_descriptions=[
            ExtraFile(keyword=file_text(x.keyword), description=file_text(x.description)) for x in obj.ex_description
        ],
        affects=[
            ObjectAffectFile(location=name_of(af.location), modifier=af.modifier, specific=af.specific)
            for af in obj.affected
        ],
        spells=[SpellFile(spell=s.spellname, pages=s.pages) for s in obj.spellbook],
        triggers=[t.value for t in obj.proto_script],
    )


def live_object_document(obj: ObjectTemplate) -> LiveObjectDocument:
    """An object in the game, as iedit edits it."""
    return LiveObjectDocument.model_validate(dict(object_document(obj)))


def shop_document(shop: Shop) -> ShopFile:
    """The shop as its zone's file has it."""
    messages = {attr: file_text(getattr(shop, attr)) for attr, _ in _SHOP_MESSAGES}
    return ShopFile(
        number=shop.vnum.value,
        products=[p.value for p in shop.producing],
        buy_profit=shop.profit_buy,
        sell_profit=shop.profit_sell,
        buys=[BuysFile(type=name_of(b.type), keywords=file_text(b.keywords)) for b in shop.type],
        **messages,
        temper=shop.temper1,
        flags=flag_names(shop.bitvector),
        keeper=None if shop.keeper is None else shop.keeper.value,
        refuses=flag_names(shop.with_who),
        rooms=[r for r in (place_value(where) for where in shop.rooms) if r is not None],
        open1=shop.open1,
        close1=shop.close1,
        open2=shop.open2,
        close2=shop.close2,
    )


def guild_document(guild: Guild) -> GuildFile:
    """The guild as its zone's file has it: its skills in the order of their numbers."""
    return GuildFile(
        number=guild.vnum.value,
        skills=[name_of(s) for s in Skill if s in guild.skills],
        feats=sorted(guild.feats),
        charge=guild.charge,
        no_such_skill=file_text(guild.no_such_skill),
        not_enough_gold=file_text(guild.not_enough_gold),
        min_level=guild.minlvl,
        guildmaster=None if guild.gm is None else guild.gm.value,
        refuses=flag_names(guild.with_who),
        open=guild.open,
        close=guild.close,
    )


def script_text(program: Program | None) -> str:
    """A trigger's script as its file has it: a command to a line, with the blank lines it was read with, so that a
    line's number is the same when it's read again."""
    if program is None:
        return ""
    out: list[str] = []
    for ln in program.lines:
        out += [""] * (ln.number - 1 - len(out))  # the blank lines before it
        out.append(file_text(ln.text))
    return "\n".join(out) + "\n" if out else ""


def trigger_document(trig: TriggerPrototype) -> TriggerPrototypeFile:
    """The trigger as its zone's file has it."""
    family = type_family(trig.attach_type)
    return TriggerPrototypeFile(
        number=trig.vnum.value,
        name=file_text(trig.name),
        attach=name_of(trig.attach_type),
        types=flag_names(family.from_words([trig.trigger_type])),
        narg=trig.narg,
        argument=file_text(trig.arglist),
        script=script_text(trig.program),
    )


def content_file_model(kind: ContentKind) -> type[BaseModel]:
    """The model of a zone's file of a kind."""
    return _FILES[kind]


def content_file(kind: ContentKind, zone: int, records: Sequence[BaseModel]) -> BaseModel:
    """A zone's file of a kind, holding these records."""
    return _FILES[kind](format=1, zone=zone, **{kind: list(records)})


def records_in(g: GameWorld, kind: ContentKind, low: int, high: int) -> list[BaseModel]:
    """Every record of a kind numbered from low to high, in number order, as the files have them."""
    match kind:
        case "mobs":
            table = g.mob_prototypes
            return [mob_document(m) for v in table.vnums_in(mob_vnum(low), mob_vnum(high)) if (m := table.find(v))]
        case "objects":
            objs = g.object_prototypes
            return [object_document(o) for v in objs.vnums_in(obj_vnum(low), obj_vnum(high)) if (o := objs.find(v))]
        case "shops":
            return [
                shop_document(s) for v in g.shops.vnums_in(shop_vnum(low), shop_vnum(high)) if (s := g.shops.find(v))
            ]
        case "guilds":
            guilds = g.guilds
            return [
                guild_document(x) for v in guilds.vnums_in(guild_vnum(low), guild_vnum(high)) if (x := guilds.find(v))
            ]
        case "triggers":
            triggers = g.trigger_prototypes
            return [
                trigger_document(t)
                for v in triggers.vnums_in(trig_vnum(low), trig_vnum(high))
                if (t := triggers.find(v))
            ]


def empty_dumps(kind: ContentKind, zone: int) -> str:
    """A new zone's file of a kind, with nothing in it."""
    return _FILES[kind](format=1, zone=zone).model_dump_json(indent=2, exclude_defaults=True) + "\n"


def content_dumps(g: GameWorld, kind: ContentKind, zone: Zone) -> str:
    """The zone's file of a kind: every record in its range, in number order (none for a zone of no numbers)."""
    if zone.numbers is None:
        return empty_dumps(kind, zone.number.value)
    lo, hi = zone.numbers.bot, zone.numbers.top
    match kind:
        case "mobs":
            f: _ZoneFile = MobsFile(format=1, zone=zone.number.value, mobs=[
                mob_document(m) for v in g.mob_prototypes.vnums_in(mob_vnum(lo), mob_vnum(hi))
                if (m := g.mob_prototypes.find(v)) is not None
            ])  # fmt: skip
        case "objects":
            f = ObjectsFile(format=1, zone=zone.number.value, objects=[
                object_document(o) for v in g.object_prototypes.vnums_in(obj_vnum(lo), obj_vnum(hi))
                if (o := g.object_prototypes.find(v)) is not None
            ])  # fmt: skip
        case "shops":
            f = ShopsFile(format=1, zone=zone.number.value, shops=[
                shop_document(s) for v in g.shops.vnums_in(shop_vnum(lo), shop_vnum(hi))
                if (s := g.shops.find(v)) is not None
            ])  # fmt: skip
        case "guilds":
            f = GuildsFile(format=1, zone=zone.number.value, guilds=[
                guild_document(x) for v in g.guilds.vnums_in(guild_vnum(lo), guild_vnum(hi))
                if (x := g.guilds.find(v)) is not None
            ])  # fmt: skip
        case "triggers":
            f = TriggersFile(format=1, zone=zone.number.value, triggers=[
                trigger_document(t) for n in range(lo, hi + 1)
                if (t := g.trigger_prototypes.find(trig_vnum(n))) is not None
            ])  # fmt: skip
    return f.model_dump_json(indent=2, exclude_defaults=True) + "\n"
