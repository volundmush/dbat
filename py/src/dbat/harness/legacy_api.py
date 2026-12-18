"""The simple accessors the scene files (shared with the frozen C++) still call by their C++ names, moved here as
they were when the game's code took to reading and writing the fields themselves (PORT_HISTORY.md §8.8).
dbat.harness.scene_bindings finds them; nothing else should use them."""

from __future__ import annotations

from collections.abc import Callable, Iterator

from dbat.combat.kinds import GroupAttack, Hold
from dbat.commands.base import Command
from dbat.consts import (
    AdminLevel,
    AffFlag,
    Apply,
    AssemblyType,
    AttackType,
    AuctionState,
    AuraColor,
    Ban,
    BonusTrait,
    BootMode,
    CastType,
    Condition,
    ConnectionState,
    ContextHelp,
    CreationMethod,
    DeathType,
    Direction,
    DistinguishingFeature,
    ExitDisplay,
    EyeColor,
    FightPreference,
    FishState,
    HairColor,
    HairLength,
    HairStyle,
    History,
    HouseMode,
    ItemType,
    Limb,
    Liquid,
    LogLevel,
    Material,
    Mutation,
    ObjectDisplay,
    Position,
    Rent,
    SaveKind,
    ScriptType,
    Sector,
    Sex,
    ShopList,
    ShopMessage,
    ShopOperator,
    Size,
    SkinColor,
    Sky,
    Song,
    Stat,
    StringAdd,
    Sun,
    TradeVerdict,
    WeaponType,
    WearSlot,
    WieldEase,
)
from dbat.entities import Character, MobPrototype, MobTemplate, Object, ObjectPrototype, ObjectTemplate, Room, Zone
from dbat.entities.affect import Affect
from dbat.entities.character import PlayerSpecials
from dbat.entities.components import character_to_room, object_to_room
from dbat.entities.location import NOWHERE, Location
from dbat.entities.room import Exit
from dbat.game_enum import GameEnum
from dbat.races import Race, genome_by_id
from dbat.senseis import Sensei
from dbat.skills import Ability, Skill
from dbat.structs import ExtraDescription, GameWorld
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum, obj_vnum, raw_or_none, room_vnum
lazy from dbat.net.session import GameSession
lazy from dbat.storage.players import remember_sensed


def desc_set_connected(d: GameSession, v: ConnectionState) -> None:
    d.state = v


def char_get_in_room(ch: Character) -> room_vnum | None:
    return ch.location.vnum


def char_get_weight(ch: MobTemplate) -> int:
    return ch.weight


def char_get_height(ch: MobTemplate) -> int:
    return ch.height


def char_set_aff_abils_str(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.str = v


def char_set_aff_abils_dex(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.dex = v


def char_set_aff_abils_intel(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.intel = v


def char_set_aff_abils_wis(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.wis = v


def char_set_aff_abils_con(ch: MobTemplate, v: int) -> None:
    ch.aff_abils.con = v


def char_set_sleeptime(ch: Character, v: int) -> None:
    ch.sleeptime = v


def char_set_foodr(ch: Character, v: int) -> None:
    ch.foodr = v


def char_set_altitude(ch: Character, v: int) -> None:
    ch.altitude = v


def char_set_spam(ch: Character, v: int) -> None:
    ch.spam = v


def char_set_bonuses(ch: Character, i: BonusTrait, v: int) -> None:
    ch.set_bonus(i, v)


def char_set_combine(ch: Character, v: int) -> None:
    ch.combine = GroupAttack.by_id(v)


def char_set_asb(ch: Character, v: int) -> None:
    ch.asb = v


def char_set_regen(ch: Character, v: int) -> None:
    ch.regen = v


def char_set_speedboost(ch: Character, v: int) -> None:
    ch.speedboost = v


def char_set_backstabcool(ch: Character, v: int) -> None:
    ch.backstabcool = v


def char_set_fishstate(ch: Character, v: FishState) -> None:
    ch.fishstate = v


def char_get_idnum(ch: Character) -> int:
    return ch.idnum


def char_get_id(ch: Character) -> int:
    return ch.id


def char_set_combatexpertise(ch: Character, v: int) -> None:
    ch.combatexpertise = v


def char_set_grap(ch: Character, v: int) -> None:
    ch.hold = Hold.by_id(v)


def _place(ch: Character, v: room_vnum | None) -> Location:
    """Where a scene means by a room's number: 0 was none."""
    return NOWHERE if v == room_vnum(0) else ch.world.at(v)


def char_set_listenroom(ch: Character, v: room_vnum | None) -> None:
    ch.listenroom = _place(ch, v)


def char_set_eavesdir(ch: Character, v: int) -> None:
    ch.eavesdir = Direction.by_id(v)


def char_get_equipment(ch: Character, i: WearSlot) -> Object | None:
    return ch.equipment[i]


def char_set_arenawatch(ch: Character, v: int) -> None:
    ch.arenawatch = v


def char_get_alias(ch: MobTemplate) -> str:
    return ch.name


def char_set_ddesc(ch: MobTemplate, v: str) -> None:
    ch.description = v


def char_set_class(ch: MobTemplate, v: Sensei) -> None:
    ch.sensei = v


def char_get_desc(ch: Character) -> GameSession | None:
    return ch.desc


def char_set_desc(ch: Character, v: GameSession | None) -> None:
    ch.desc = v


def char_set_health(ch: MobTemplate, v: float) -> None:
    ch.health = v


def char_set_raw_lifebonus(ch: Character, v: int) -> None:
    ch.lifebonus = v


def char_set_mimic(ch: Character, v: Race | None) -> None:
    ch.mimic = v


def char_set_race(ch: MobTemplate, v: Race) -> None:
    ch.race = v


def obj_set_level(obj: ObjectTemplate, v: int) -> None:
    obj.level = v


def obj_set_type_flag(obj: ObjectTemplate, v: ItemType) -> None:
    obj.type_flag = v


def obj_set_cost(obj: ObjectTemplate, v: int) -> None:
    obj.cost = v


def obj_set_value(obj: ObjectTemplate, i: int, v: int) -> None:
    obj.value[i] = v


def obj_set_weight(obj: ObjectTemplate, v: int) -> None:
    obj.weight = v


def obj_set_kicharge(obj: Object, v: int) -> None:
    obj.kicharge = v


def obj_set_scoutfreq(obj: Object, v: int) -> None:
    obj.scoutfreq = v


def obj_set_lload(obj: Object, v: int) -> None:
    obj.lload = v


def obj_set_size(obj: ObjectTemplate, v: Size) -> None:
    obj.size = v


def obj_get_vnum(obj: ObjectTemplate | None) -> obj_vnum | None:
    """The prototype's vnum (a prototype goes only after every copy of it), or None."""
    if obj is None:
        return None
    return obj.item_number


def obj_get_name(obj: ObjectTemplate) -> str:
    return obj.name


def obj_set_name(obj: ObjectTemplate, v: str) -> None:
    obj.name = v


def obj_set_short_description(obj: ObjectTemplate, v: str) -> None:
    obj.short_description = v


def room_set_sector_type(g: GameWorld, room: room_vnum | None, v: Sector) -> None:
    r = g.room(room)
    if r is not None:
        r.sector_type = v


def char_set_sits(ch: Character, v: Object | None) -> None:
    ch.sits = v


def char_set_mindlink(ch: Character, v: Character | None) -> None:
    ch.mindlink = v


def char_set_drag(ch: Character, v: Character | None) -> None:
    ch.drag = v


def char_set_dragged(ch: Character, v: Character | None) -> None:
    ch.dragged = v


def char_set_grappling(ch: Character, v: Character | None) -> None:
    ch.grappling = v


def char_set_grappled(ch: Character, v: Character | None) -> None:
    ch.grappled = v


def char_set_original(ch: Character, v: Character | None) -> None:
    ch.original = v


def char_set_defender(ch: Character, v: Character | None) -> None:
    ch.defender = v


def char_set_defending(ch: Character, v: Character | None) -> None:
    ch.defending = v


def char_set_blocks(ch: Character, v: Character | None) -> None:
    ch.blocks = v


def char_set_blocked(ch: Character, v: Character | None) -> None:
    ch.blocked = v


def char_set_last_tell(ch: Character, v: int) -> None:
    ps = ch.player_data("last_tell")
    if ps is not None:
        ps.last_tell = v


def obj_set_sitting(obj: Object, v: Character | None) -> None:
    obj.sitting = v


def obj_set_user(obj: Object, v: Character | None) -> None:
    obj.user = v


def obj_to_obj(obj: Object | None, obj_to: Object | None) -> None:
    """Puts an object in a container (container.inventory.add())."""
    if obj_to is None:
        mud_log(
            f"SYSERR: NULL object ({'obj'}) or same source ({'obj'}) and target ({'obj'} VNUM: {-1}) obj passed to "
            "obj_to_obj."
        )
        return
    obj_to.inventory.add(obj)


def obj_from_char(object_: Object | None) -> None:
    """Takes an object from its carrier (obj.leave())."""
    if object_ is None:
        mud_log("SYSERR: NULL object passed to obj_from_char.")
        return
    assert object_.carried_by is not None
    object_.leave()


def equip_char(ch: Character, obj: Object, pos: WearSlot) -> None:
    ch.equipment.equip(obj, pos)


def char_from_room(ch: Character | None) -> None:
    """Moves a character out of their room (ch.leave())."""
    if ch is None:
        mud_log(f"SYSERR: NULL character or NOWHERE in {'relocate.cpp'}, char_from_room")
        return
    ch.leave()


def char_inventory(ch: Character) -> Iterator[Object]:
    """What a character carries (ch.inventory)."""
    return iter(ch.inventory)


def getMaxPLTrans(ch: Character) -> int:
    return ch.maximum_power_level_in_form()


def getMaxPL(ch: Character) -> int:
    return ch.maximum_power_level()


def getEffMaxPL(ch: Character) -> int:
    return ch.effective_maximum_power_level()


def getCurPL(ch: Character) -> int:
    return ch.current_power_level()


def getMaxKI(ch: Character) -> int:
    return ch.maximum_ki()


def getCurKI(ch: Character) -> int:
    return ch.current_ki()


def getMaxST(ch: Character) -> int:
    return ch.maximum_stamina()


def getCurST(ch: Character) -> int:
    return ch.current_stamina()


def getMaxLF(ch: Character) -> int:
    return ch.maximum_life_force()


def getCurLF(ch: Character) -> int:
    return ch.current_life_force()


def getBasePL(ch: MobTemplate) -> int:
    return ch.base_power_level()


def restoreLF(ch: Character, announce: bool) -> None:
    ch.restore_life_force(announce)


def restoreVitals(ch: Character, announce: bool) -> None:
    ch.restore_vitals(announce)


def decCurHealth(ch: Character, amt: int, floor: int) -> int:
    return ch.lose_health(amt, floor)


def decCurHealthPercent(ch: Character, amt: float, floor: int) -> int:
    return ch.lose_health_percent(amt, floor)


def decCurKI(ch: Character, amt: int, floor: int) -> int:
    return ch.lose_ki(amt, floor)


def decCurST(ch: Character, amt: int, floor: int) -> int:
    return ch.lose_stamina(amt, floor)


def decCurLF(ch: Character, amt: int, floor: int) -> int:
    return ch.lose_life_force(amt, floor)


def incCurLF(ch: Character, amt: int, limit_max: bool) -> int:
    return ch.gain_life_force(amt, limit_max)


def getMaxCarryWeight(ch: Character) -> int:
    return ch.maximum_carry_weight()


def char_gold_carry(ch: Character) -> int:
    return ch.maximum_gold()


def char_set_carrying(ch: Character, v: Character | None) -> None:
    ch.set_carried_character(v)


def char_set_carried_by(ch: Character, v: Character | None) -> None:
    ch.set_carrier(v)


def char_set_skills_base(ch: Character, i: Skill, v: int) -> None:
    ch.set_skill_base(i, v)


def char_set_skills_perf(ch: Character, i: Skill, v: int) -> None:
    ch.set_skill_perfection(i, v)


def sense_memory_write(ch: Character, vict: Character) -> None:
    remember_sensed(ch, vict)


def char_get_name(ch: MobTemplate) -> str:
    return ch.display_name()


def char_body_set(ch: Character, where: WearSlot, on: bool) -> None:
    ch.set_body_part(where, on)


def char_get_speedi(ch: Character) -> float:
    return ch.speed()


def add_follower(ch: Character, leader: Character) -> None:
    ch.follow(leader)


def char_is_npc(ch: MobTemplate) -> bool:
    return ch.is_npc()


def char_get_level(ch: MobTemplate) -> int:
    return ch.total_level()


def admin_set(ch: Character, value: AdminLevel) -> None:
    ch.set_admin_level(value)


def affect_to_char(ch: Character, af: Affect) -> None:
    ch.add_affect(af)


def affect_total(ch: Character) -> None:
    ch.affect_total()


def assign_affect(
    ch: Character,
    flag: AffFlag,
    skill: Ability | None,
    dur: int,
    str_: int,
    con: int,
    intel: int,
    agl: int,
    wis: int,
    spd: int,
) -> None:
    ch.assign_affect(flag, skill, dur, str_, con, intel, agl, wis, spd)


def extract_obj(obj: Object) -> None:
    obj.extract()


def each_desc(g: GameWorld) -> Iterator[GameSession]:
    return g.each_connection()


def obj_ex_description_slot(obj: Object) -> list[ExtraDescription]:
    """The object's extra descriptions, the list itself (obj.ex_description)."""
    return obj.ex_description


def room_ex_description_slot(room: Room) -> list[ExtraDescription]:
    """The room's extra descriptions, the list itself (room.ex_description)."""
    return room.ex_description


def obj_set_posted_to(obj: Object, v: Object | None) -> None:
    obj.posted_to = v


def char_get_player_specials(ch: Character) -> PlayerSpecials | None:
    return ch.player_specials


def char_set_starphase(ch: Character, v: int) -> None:
    ch.starphase = v


def char_set_voice(ch: Character, v: str) -> None:
    ch.voice = v


def char_set_feature(ch: Character, v: str) -> None:
    ch.feature = v


def char_set_admlevel(ch: Character, v: AdminLevel) -> None:
    ch.admlevel = v


def char_set_class_level(ch: MobTemplate, v: int) -> None:
    ch.level = v


def char_set_hairl(ch: Character, v: HairLength) -> None:
    ch.hairl = v


def char_set_hairc(ch: Character, v: HairColor) -> None:
    ch.hairc = v


def char_set_hairs(ch: Character, v: HairStyle) -> None:
    ch.hairs = v


def char_set_skin(ch: Character, v: SkinColor) -> None:
    ch.skin = v


def char_set_eye(ch: Character, v: EyeColor) -> None:
    ch.eye = v


def char_set_distfea(ch: Character, v: DistinguishingFeature) -> None:
    ch.distfea = v


def char_set_weight(ch: MobTemplate, v: int) -> None:
    ch.weight = v


def char_set_height(ch: MobTemplate, v: int) -> None:
    ch.height = v


def char_set_sex(ch: MobTemplate, v: Sex) -> None:
    ch.sex = v


def char_set_rp(ch: Character, v: int) -> None:
    ch.rp = v


def char_set_rbank(ch: Character, v: int) -> None:
    ch.rbank = v


def char_set_suppression(ch: Character, v: int) -> None:
    ch.suppression = v


def char_set_rdisplay(ch: Character, v: str) -> None:
    ch.rdisplay = v


def char_get_aff_abils_str(ch: MobTemplate) -> int:
    return ch.aff_abils.str


def char_set_exp(ch: MobTemplate, v: int) -> None:
    ch.exp = v


def char_set_charge(ch: Character, v: int) -> None:
    ch.charge = v


def char_set_droom(ch: Character, v: room_vnum | None) -> None:
    ch.droom = _place(ch, v)


def char_set_lastpl(ch: Character, v: int) -> None:
    ch.lastpl = v


def char_set_dcount(ch: Character, v: int) -> None:
    ch.dcount = v


def char_set_limb_condition(ch: Character, i: Limb, v: int) -> None:
    ch.set_limb(i, v)


def char_set_powerattack(ch: Character, v: Song | None) -> None:
    ch.song = v


_genomes: dict[int, tuple[Character, list[int]]] = {}  # by id(); holding each character, so that none is another's


def char_set_genome(ch: Character, i: int, v: int) -> None:
    """The C++'s genome[i]: a mutation, a genome, or nothing, by race. It had two numbers, either of which could be
    unset, so they're kept here, and what the character has is made from them."""
    numbers = _genomes.setdefault(id(ch), (ch, [0, 0]))[1]
    numbers[i] = v
    ch.genomes.clear()
    ch.mutations.clear()
    for n in numbers:
        if ch.race is Race.MUTANT and (mutation := Mutation.by_id(n)) is not None:
            ch.add_mutation(mutation)
        elif ch.race is Race.BIO and (genome := genome_by_id(n)) is not None:
            ch.add_genome(genome)


def char_set_aura(ch: Character, v: AuraColor) -> None:
    ch.aura = v


def char_set_radar1(ch: Character, v: room_vnum | None) -> None:
    ch.set_buoy(1, _place(ch, v))


def char_set_radar2(ch: Character, v: room_vnum | None) -> None:
    ch.set_buoy(2, _place(ch, v))


def char_set_radar3(ch: Character, v: room_vnum | None) -> None:
    ch.set_buoy(3, _place(ch, v))


def char_set_skill_slots(ch: Character, v: int) -> None:
    ch.skill_slots = v


def char_set_preference(ch: Character, v: FightPreference | None) -> None:
    ch.preference = v


def char_set_relax_count(ch: Character, v: int) -> None:
    ch.relax_count = v


def char_set_con_cooldown(ch: Character, v: int) -> None:
    ch.con_cooldown = v


def char_set_barrier(ch: Character, v: int) -> None:
    ch.barrier = v


def char_set_gold(ch: MobTemplate, v: int) -> None:
    ch.gold = v


def char_set_kaioken(ch: Character, v: int) -> None:
    ch.kaioken = v


def char_set_boosts(ch: Character, v: int) -> None:
    ch.boosts = v


def char_set_majinize(ch: Character, v: int) -> None:
    ch.majinize = v


def char_set_majinizer(ch: Character, v: int) -> None:
    ch.majinizer = v


def char_set_fury(ch: Character, v: int) -> None:
    ch.fury = v


def char_set_upgrade(ch: Character, v: int) -> None:
    ch.upgrade = v


def char_set_forgeting(ch: Character, v: Skill | None) -> None:
    ch.forgeting = v


def char_set_forgetcount(ch: Character, v: int) -> None:
    ch.forgetcount = v


def char_set_accuracy(ch: Character, v: int) -> None:
    ch.accuracy = v


def char_set_moltexp(ch: Character, v: int) -> None:
    ch.moltexp = v


def char_set_moltlevel(ch: Character, v: int) -> None:
    ch.moltlevel = v


def char_set_con_sdcooldown(ch: Character, v: int) -> None:
    ch.con_sdcooldown = v


def char_set_position(ch: MobTemplate, v: Position) -> None:
    ch.position = v


def char_set_idnum(ch: Character, v: int) -> None:
    ch.idnum = v


def char_set_alignment(ch: MobTemplate, v: int) -> None:
    ch.alignment = v


def char_set_linker(ch: Character, v: bool) -> None:
    ch.linker = bool(v)


def char_set_absorbs(ch: Character, v: int) -> None:
    ch.absorbs = v


def char_set_conditions(ch: Character, i: Condition, v: int) -> None:
    ch.set_condition(i, v)


def char_set_practice_points(ch: Character, v: int) -> None:
    ps = ch.player_data("practice_points")
    if ps is not None:
        ps.practice_points = v


def char_set_trainstr(ch: Character, v: int) -> None:
    ch.set_training(Stat.STRENGTH, v)


def char_set_trainint(ch: Character, v: int) -> None:
    ch.set_training(Stat.INTELLIGENCE, v)


def char_set_traincon(ch: Character, v: int) -> None:
    ch.set_training(Stat.CONSTITUTION, v)


def char_set_trainwis(ch: Character, v: int) -> None:
    ch.set_training(Stat.WISDOM, v)


def char_set_trainagl(ch: Character, v: int) -> None:
    ch.set_training(Stat.AGILITY, v)


def char_set_trainspd(ch: Character, v: int) -> None:
    ch.set_training(Stat.SPEED, v)


def char_set_invis_level(ch: Character, v: int) -> None:
    ps = ch.player_data("invis_level")
    if ps is not None:
        ps.invis_level = v


def char_set_wimp_level(ch: Character, v: int) -> None:
    ps = ch.player_data("wimp_level")
    if ps is not None:
        ps.wimp_level = v


def char_set_freeze_level(ch: Character, v: int) -> None:
    ps = ch.player_data("freeze_level")
    if ps is not None:
        ps.freeze_level = v


def char_set_alias(ch: MobTemplate, v: str) -> None:
    ch.name = v


def char_set_sdesc(ch: MobTemplate, v: str) -> None:
    ch.short_descr = v


def char_set_ldesc(ch: MobTemplate, v: str) -> None:
    ch.long_descr = v


def char_set_baseki(ch: MobTemplate, v: int) -> None:
    ch.baseki = v


def char_set_basepl(ch: MobTemplate, v: int) -> None:
    ch.basepl = v


def char_set_basest(ch: MobTemplate, v: int) -> None:
    ch.basest = v


def char_set_real_abils_cha(ch: MobTemplate, v: int) -> None:
    ch.real_abils.cha = v


def char_set_real_abils_con(ch: MobTemplate, v: int) -> None:
    ch.real_abils.con = v


def char_set_real_abils_dex(ch: MobTemplate, v: int) -> None:
    ch.real_abils.dex = v


def char_set_real_abils_intel(ch: MobTemplate, v: int) -> None:
    ch.real_abils.intel = v


def char_set_real_abils_str(ch: MobTemplate, v: int) -> None:
    ch.real_abils.str = v


def char_set_real_abils_wis(ch: MobTemplate, v: int) -> None:
    ch.real_abils.wis = v


def char_set_size(ch: MobTemplate, v: Size | None) -> None:
    ch.size = v


def obj_set_action_description(obj: ObjectTemplate, v: str) -> None:
    obj.action_description = v


def room_set_description(g: GameWorld, room: room_vnum | None, v: str) -> None:
    r = g.room(room)
    if r is not None:
        r.description = v


def room_get_zone(g: GameWorld, room: room_vnum | None) -> Zone | None:
    r = g.room(room)
    return r.zone if r is not None else None


# ---- commands: the C++'s functions, and the subcommands the scenes pass them

# (and the numbers of the families that are classes now: a scene's number becomes the member a parameter wants)
SCENE_CONSTANTS = {
    "SCMD_SOUTH": 3,
    "SCMD_GOSSIP": 2,
    "SCMD_BAKE": 1,
    "INDIR": Direction.INSIDE.id,
    "OUTDIR": Direction.OUTSIDE.id,
    "NUM_OF_DIRS": len(Direction),
    **{d.name: d.id for d in Direction if d not in (Direction.INSIDE, Direction.OUTSIDE)},
}


_POSITIONS = {"MORTALLY_WOUNDED": "MORTALLYW", "INCAPACITATED": "INCAP"}
_LEVELS = {"MORTAL": "NONE", "IMMORTAL": "IMMORT", "VICE_ADMIN": "VICE", "GREATER_GOD": "GRGOD", "IMPLEMENTOR": "IMPL"}
SCENE_CONSTANTS.update(
    {
        **{f"POS_{_POSITIONS.get(p.name, p.name)}": p.id for p in Position},
        **{f"SEX_{s.name}": s.id for s in Sex},
        "SIZE_UNDEFINED": -1,
        **{f"SIZE_{s.name}": s.id for s in Size},
        **{f"ADMLVL_{_LEVELS.get(a.name, a.name)}": a.id for a in AdminLevel},
        "ADMLVL_FREEZE": AdminLevel.GREATER_GOD.id,
        "NUM_POSITIONS": len(Position),
        "NUM_SEX": len(Sex),
        "NUM_SIZES": len(Size),
    }
)

# The C++ names that aren't their family's prefix and the member's name
_C_NAMES: dict[type[GameEnum], tuple[str, dict[str, str]]] = {
    Sector: ("SECT", {"SHALLOWS": "WATER_SWIM", "WATER": "WATER_NOSWIM"}),
    ItemType: (
        "ITEM",
        {
            "FIRE_WEAPON": "FIREWEAPON",
            "SENSU": "POTION",
            "DRINK_CONTAINER": "DRINKCON",
            "FISHING_POLE": "FISHPOLE",
            "FISH_BAIT": "FISHBAIT",
        },
    ),
    WearSlot: (
        "WEAR",
        {
            "LIGHT": "UNUSED0",
            "FINGER_RIGHT": "FINGER_R",
            "FINGER_LEFT": "FINGER_L",
            "SHIELD": "UNUSED1",
            "WRIST_RIGHT": "WRIST_R",
            "WRIST_LEFT": "WRIST_L",
            "WIELD": "WIELD1",
            "OFFHAND": "WIELD2",
            "EAR_RIGHT": "EAR_R",
            "EAR_LEFT": "EAR_L",
            "SHOULDERS": "SH",
        },
    ),
    Apply: (
        "APPLY",
        {
            "STRENGTH": "STR",
            "AGILITY": "DEX",
            "INTELLIGENCE": "INT",
            "WISDOM": "WIS",
            "CONSTITUTION": "CON",
            "SPEED": "CHA",
            "MAX_KI": "MANA",
            "MAX_POWERLEVEL": "HIT",
            "MAX_STAMINA": "MOVE",
            "ARMOR": "AC",
            "FISHING": "ACCURACY",
            "REGENERATION": "REGEN",
            "AUTO_TRAIN": "TRAIN",
            "LIFEFORCE": "LIFEMAX",
            "ALL_SAVES": "ALLSAVES",
        },
    ),
    Material: ("MATERIAL", {}),
    Liquid: (
        "LIQ",
        {
            "DARK_ALE": "DARKALE",
            "FIREBREATHER": "FIREBRT",
            "LOCAL_SPECIALITY": "LOCALSPC",
            "JUICE": "SLIME",
            "COFFEE": "COFFE",
            "SALT_WATER": "SALTWATER",
            "CLEAR_WATER": "CLEARWATER",
        },
    ),
    WeaponType: ("WEAPON_TYPE", {}),
    AssemblyType: ("ASSM", {}),
    WieldEase: ("WIELD", {}),
    EyeColor: ("EYE", {}),
    HairLength: ("HAIRL", {"REALLY_LONG": "RLONG"}),
    HairColor: ("HAIRC", {}),
    HairStyle: ("HAIRS", {"CREW_CUT": "CREW", "DREADLOCKS": "DRED"}),
    SkinColor: ("SKIN", {}),
    AuraColor: ("AURA", {}),
    DistinguishingFeature: ("DISTFEA", {}),
    BonusTrait: (
        "BONUS",
        {
            "HARD_WORKER": "HARDWORKER",
            "THICK_SKIN": "THICKSKIN",
            "POWER_HIT": "POWERHIT",
            "GOOD_MEMORY": "GMEMORY",
            "PUNCHING_BAG": "PUNCHINGBAG",
            "POOR_DEPTH": "POORDEPTH",
            "THIN_SKIN": "THINSKIN",
            "FIRE_PRONE": "FIREPRONE",
            "BAD_MEMORY": "BMEMORY",
        },
    ),
    FightPreference: ("PREFERENCE", {"HAND_TO_HAND": "H2H"}),
    Song: ("SONG", {}),
    DeathType: ("DTYPE", {}),
    FishState: ("FISH", {"NONE": "NOFISH"}),
    AttackType: ("TYPE", {}),
    ConnectionState: (
        "CON",
        {
            "CONFIRM_NAME": "NAME_CNFRM",
            "NEW_PASSWORD": "NEWPASSWD",
            "CONFIRM_PASSWORD": "CNFPASSWD",
            "READ_MOTD": "RMOTD",
            "CHANGE_PASSWORD_OLD": "CHPWD_GETOLD",
            "CHANGE_PASSWORD_NEW": "CHPWD_GETNEW",
            "CHANGE_PASSWORD_VERIFY": "CHPWD_VRFY",
            "DELETE_CONFIRM_1": "DELCNF1",
            "DELETE_CONFIRM_2": "DELCNF2",
            "HAIR_LENGTH": "HAIRL",
            "HAIR_STYLE": "HAIRS",
            "HAIR_COLOR": "HAIRC",
            "Q10": "QX",
            "DISTINGUISHING_FEATURE": "DISTFEA",
            "HEIGHT_WEIGHT": "HW",
            "PLAYER_OBJECT": "POBJ",
        },
    ),
    LogLevel: ("LOG", {"BRIEF": "BRF", "NORMAL": "NRM", "COMPLETE": "CMP"}),
    History: ("HIST", {}),
    Rent: ("RENT", {"UNDEFINED": "UNDEF", "TIMED_OUT": "TIMEDOUT"}),
    Ban: ("BAN", {"NONE": "NOT"}),
    SaveKind: ("SL", {}),
    ExitDisplay: ("EXIT", {}),
    CastType: ("CAST", {}),
    BootMode: ("DB_BOOT", {}),
    AuctionState: ("AUC", {}),
    Sky: ("SKY", {}),
    Sun: ("SUN", {}),
    HouseMode: ("HOUSE", {}),
    CreationMethod: ("CEDIT_CREATION", {}),
    ContextHelp: ("CONTEXT", {}),
    ShopMessage: ("SHOP_MSG", {}),
    ShopList: ("LIST", {}),
    TradeVerdict: ("OBJECT", {}),
    ShopOperator: ("OPER", {}),
    StringAdd: ("STRINGADD", {}),
    ObjectDisplay: ("SHOW_OBJ", {}),
}
for _family, (_prefix, _others) in _C_NAMES.items():
    SCENE_CONSTANTS.update({f"{_prefix}_{_others.get(m.name, m.name)}": m.id for m in _family})
SCENE_CONSTANTS.update(
    {
        "NUM_ROOM_SECTORS": len(Sector),
        "NUM_ITEM_TYPES": len(ItemType),
        "NUM_WEARS": len(WearSlot),
        "NUM_APPLIES": len(Apply),
        "NUM_MATERIALS": len(Material),
        "NUM_LIQ_TYPES": len(Liquid),
        "MAX_ASSM": len(AssemblyType),
        **{c.name: c.id for c in Condition},
        "MOB_TRIGGER": ScriptType.MOB.id,
        "OBJ_TRIGGER": ScriptType.OBJECT.id,
        "WLD_TRIGGER": ScriptType.ROOM.id,
        "NUM_CON_TYPES": len(ConnectionState),
        "MAX_BONUSES": len(BonusTrait),
        "NUM_ATTACK_TYPES": len(AttackType.of_weapons()),
        "MAX_WEAPON_TYPES": len(WeaponType) - 1,
    }
)


def command_function(name: str) -> Callable[[Character, str, int, int], None]:
    """A C++ command function, do_x(ch, argument, cmd, subcmd), as a scene calls it: the command's class, or the
    function, if no player's command is made of it."""
    from dbat.commands import communication, movement, socials
    from dbat.commands.offense.beasts import Breath, CmdBite, FangStrike, Ram
    from dbat.commands.wizard.world import CmdSwitch

    classes: dict[tuple[str, int], type[Command]] = {
        ("do_bite", 0): CmdBite,
        ("do_breath", 0): Breath,
        ("do_gen_comm", SCENE_CONSTANTS["SCMD_GOSSIP"]): communication.CmdOoc,
        ("do_land", 0): movement.CmdLand,
        ("do_move", SCENE_CONSTANTS["SCMD_SOUTH"]): movement.CmdSouth,
        ("do_page", 0): communication.CmdPage,
        ("do_ram", 0): Ram,
        ("do_respond", 0): communication.CmdRespond,
        ("do_rest", 0): movement.CmdRest,
        ("do_sit", 0): movement.CmdSit,
        ("do_sleep", 0): movement.CmdSleep,
        ("do_stand", 0): movement.CmdStand,
        ("do_strike", 0): FangStrike,
        ("do_switch", 0): CmdSwitch,
        ("do_write", 0): communication.CmdWrite,
    }
    functions: dict[str, Callable[[Character, str], None]] = {
        "do_gmote": socials.do_gmote,
        "do_insult": socials.do_insult,
    }

    def call(ch: Character, argument: str, cmd: int, subcmd: int) -> None:
        function = functions.get(name)
        if function is not None:
            function(ch, argument)
        else:
            classes[name, subcmd].run(ch, argument)

    call.__name__ = name
    return call


# The world's lookups, things made and clock, which the game's code calls as GameWorld methods (PORT_HISTORY.md §8.14);
# the scene files still call them by their C++ names.


def room_of(g: GameWorld, vnum: room_vnum | None) -> Room | None:
    return g.room(vnum)


def obj_proto_of(g: GameWorld, vnum: obj_vnum | None) -> ObjectPrototype | None:
    return g.obj_proto(vnum)


def mob_proto_of(g: GameWorld, vnum: mob_vnum | None) -> MobPrototype | None:
    return g.mob_proto(vnum)


def room_people(g: GameWorld, room: room_vnum | Room | None) -> Iterator[Character]:
    """The characters in a room (by its vnum, or the room itself)."""
    r = room if isinstance(room, Room) else g.room(room)
    return iter(r.occupants) if r is not None else iter(())


def room_contents(g: GameWorld, room: room_vnum | Room | None) -> Iterator[Object]:
    """The objects lying in a room."""
    r = room if isinstance(room, Room) else g.room(room)
    return iter(r.inventory) if r is not None else iter(())


def read_object(g: GameWorld, nr: obj_vnum) -> Object | None:
    return g.read_object(nr)


def read_mobile(g: GameWorld, nr: mob_vnum) -> Character | None:
    return g.read_mobile(nr)


def create_money(g: GameWorld, amount: int) -> Object | None:
    return g.create_money(amount)


def game_now(g: GameWorld) -> int:
    return g.now()


def save_char(ch: Character) -> None:
    """The scenes' name for dbat.storage.players.save_player()."""
    from dbat.storage.players import save_player

    save_player(ch)


def player_path(mode: int, name: str, quiet: bool = False) -> str | None:
    """The file of kind mode (the C++'s numbers: PLR_FILE and the rest) for the player called name, or None (logged,
    for an empty name)."""
    from dbat.consts.paths import (
        ALIAS_FILE,
        CRASH_FILE,
        CUSTOME_FILE,
        ETEXT_FILE,
        INTRO_FILE,
        NEW_OBJ_FILES,
        PET_FILE,
        PLR_FILE,
        SCRIPT_VARS_FILE,
        SENSE_FILE,
        USER_FILE,
    )
    from dbat.storage.paths import PlayerFile, player_file

    kinds = {CRASH_FILE: PlayerFile.RENT, ALIAS_FILE: PlayerFile.ALIAS, ETEXT_FILE: PlayerFile.TEXT,
             SCRIPT_VARS_FILE: PlayerFile.VARIABLES, NEW_OBJ_FILES: PlayerFile.RENT, PLR_FILE: PlayerFile.PLAYER,
             PET_FILE: PlayerFile.PET, USER_FILE: PlayerFile.ACCOUNT, INTRO_FILE: PlayerFile.INTRO,
             SENSE_FILE: PlayerFile.SENSE, CUSTOME_FILE: PlayerFile.CUSTOMS}  # fmt: skip
    kind = kinds.get(mode)
    if not name:
        return player_file(kind or PlayerFile.PLAYER, name, quiet=quiet)  # (logs it, unless quiet)
    return None if kind is None else player_file(kind, name)


def handle_teleport(ch: Character, tar: Character | None, location: room_vnum) -> None:
    """appear_at(): at a room, or (for 0) where tar is."""
    from dbat.commands.movement import appear_at

    if location == room_vnum(0) and tar is None:
        mud_log("ERROR: handle_teleport called without a destination.")
        return
    appear_at(ch, ch.world.at(location) if tar is None or location != room_vnum(0) else tar.location)


# ---- rooms by their numbers: the game asks a Location (entities/location.py) ----


def obj_to_room(object_: Object | None, room: room_vnum | None) -> None:
    """Puts an object in a room."""
    if object_ is not None:
        object_.put_at(object_.world.at(room))
    else:
        object_to_room(None, NOWHERE)


def obj_to_char(object_: Object | None, ch: Character | None) -> None:
    """Gives an object to a character."""
    if ch is None:
        mud_log(f"SYSERR: NULL obj ({'obj'}) or char ({'ch'}) passed to obj_to_char.")
        return
    ch.inventory.add(object_)


def char_to_room(ch: Character | None, room: room_vnum | None) -> None:
    """Places a character in a room."""
    if ch is not None:
        ch.put_at(ch.world.at(room))
    else:
        character_to_room(None, NOWHERE)


def room_set_light(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = g.room(room)
    if r is not None:
        r.light = v


def room_get_dir_option(g: GameWorld, room: room_vnum | None, d: Direction) -> Exit | None:
    r = g.room(room)
    return r.exit(d) if r is not None else None


def room_is_dark(g: GameWorld, room: room_vnum | None) -> bool:
    """Room.is_dark(); no such room is logged and lit."""
    r = g.room(room)
    if r is None:
        from dbat.util.log import mud_log

        mud_log(f"room_is_dark: Invalid room {raw_or_none(room)}.")
        return False
    return r.is_dark()


def room_set_geffect(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = g.room(room)
    if r is not None:
        r.geffect = v


def room_set_gravity(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = g.room(room)
    if r is not None:
        r.gravity = v


def room_set_dir_option(g: GameWorld, room: room_vnum | None, d: Direction, v: Exit | None) -> None:
    """The exit, which the room now owns (in place of any it had)."""
    r = g.room(room)
    if r is not None:
        r.set_exit(d, v)


def room_set_dmg(g: GameWorld, room: room_vnum | None, v: int) -> None:
    r = g.room(room)
    if r is not None:
        r.dmg = v
