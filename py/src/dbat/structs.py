"""GameWorld, which holds all the game's state, and the records it holds: the configuration, the time and weather,
the help, socials, boards, houses, mail, bans and the like (PORT_HISTORY.md §8.4). The records an entity holds are its
own module's: Exit with Room, Affect with the affects, PlayerSpecials with Character, ScriptData with the scripts.

Each record keeps the C++ struct's fields, in the same order with the same defaults (and the C++'s field names, which
the files driver's snapshots show). Unlike the C++'s, these are references: copying one, as a mob is copied from its
prototype, needs code that copies it as the C++ does (PORT_HISTORY.md §0, "Value semantics")."""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
lazy from collections.abc import Iterator

from dbat.combat.ledger import CombatLedger
from dbat.consts import (
    VAL_ALL_MATERIAL,
    AdminLevel,
    AssemblyType,
    AuctionState,
    Ban,
    ConnectionState,
    ContextHelp,
    CreationMethod,
    ItemType,
    PindexFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    SaveKind,
    ScriptType,
    Sky,
    Sun,
)
from dbat.entities.areas import Area, Coordinates, Grid, Tile
from dbat.entities.landing import LandingSite
from dbat.entities.location import NOWHERE, GridKind, GridRef, Location, means_place, read_place, read_tile
from dbat.entities.structures import Instances, Prototypes
from dbat.entities.world_edits import WorldEdits
from dbat.loop.jobs import Jobs, JobsAtOnce
from dbat.registry import IdList, IdTable, VnumTable
from dbat.skills import Skill
from dbat.vnum import guild_vnum, mob_vnum, obj_vnum, room_vnum, shop_vnum, trig_vnum, vnum, zone_vnum
lazy from dbat.commands.base import Entry
lazy from dbat.commands.table import CommandTable
lazy from dbat.consts import (
    VAL_ALL_HEALTH,
    VAL_ALL_MAXHEALTH,
    VAL_MONEY_SIZE,
    Material,
    WearFlag,
)
lazy from dbat.dg.registry import new_object_id, register_object
lazy from dbat.dg.scheduler import Scheduler
lazy from dbat.dg.triggers import Trigger, TriggerPrototype
lazy from dbat.dg.uids import Uid, UidKind, character_named, everyone, log_lookup_miss, targetable_character
lazy from dbat.entities import Character, Guild, MobPrototype, Object, ObjectPrototype, Room, Shop, Zone
lazy from dbat.entities.assemblies import assembly_place
lazy from dbat.entities.flags import has_flag, set_flag
lazy from dbat.entities.iterate import chars_in_room_list, each_member_of, objs_in_content_list, walk
lazy from dbat.entities.object_utils import money_desc
lazy from dbat.entities.objects import clear_object
lazy from dbat.entities.place import Place
lazy from dbat.net.accounts import AccountStore
lazy from dbat.net.link import Link
lazy from dbat.net.session import GameSession
lazy from dbat.net.tickets import PlayTickets
lazy from dbat.storage.changes import ChangeLog, MemoryChanges
lazy from dbat.storage.reports import add_report, report_size
lazy from dbat.storage.world_store import WorldStore
lazy from dbat.systems.search import isname
lazy from dbat.util.log import mud_log
lazy from dbat.util.rng import rand_number
lazy from dbat.util.stringutils import CAP, asctime_text
lazy from dbat.vnum import raw_or_none, vnum_range

__all__ = [
    "SIZEOF",
    "AdvanceConfig",
    "Assembly",
    "AssemblyComponent",
    "AutowizConfig",
    "BanEntry",
    "Board",
    "BoardMemory",
    "BoardMessage",
    "Config",
    "CrashSaveConfig",
    "CreationConfig",
    "DisabledCommand",
    "ExtraDescription",
    "FeatInfo",
    "GameWorld",
    "HelpEntry",
    "MailLetter",
    "OperationConfig",
    "PlayConfig",
    "PlayerIndexEntry",
    "RoomNumbers",
    "RunContext",
    "SaveListEntry",
    "SocialMessages",
    "TickConfig",
    "TimeInfo",
    "Weather",
]

# Each struct's sizeof() in the C++ (64-bit Linux), for the boot's logs of how much memory records take
SIZEOF: dict[str, int] = {
    "Account": 280,
    "extra_descr_data": 64,
    "obj_affected_type": 12,
    "affected_type": 20,
    "assembly_data": 32,
    "component_data": 8,
    "ban_list_element": 88,
    "board_msg": 120,
    "board_memory": 48,
    "board_info": 2456,
    "alias_data": 72,
    "time_data": 40,
    "abil_data": 6,
    "skill_data": 3,
    "player_special_data": 1632,
    "mob_special_data": 32,
    "Character": 1800,
    "transform_bonus": 112,
    "transforms_available": 16,
    "weather_data": 16,
    "time_info_data": 16,
    "ChargenDraft": 52,
    "QueuedLine": 40,
    "CommandQueue": 88,
    "OutputBuffer": 40,
    "GameSession": 1216,
    "act_msgs": 56,
    "game_data": 168,
    "crash_save_data": 28,
    "room_numbers": 36,
    "game_operation": 224,
    "autowiz_data": 8,
    "tick_data": 36,
    "advance_data": 2,
    "creation_data": 4,
    "config_data": 544,
    "event": 32,
    "queue": 160,
    "q_element": 32,
    "script_owner": 16,
    "reset_com": 96,
    "Zone": 144,
    "Trigger": 224,
    "script_data": 64,
    "wait_event_data": 24,
    "script_memory": 48,
    "run_result": 8,
    "dg_run_ctx": 200,
    "disabled_data": 56,
    "feat_info": 24,
    "help_index_element": 72,
    "room_direction_data": 136,
    "Room": 336,
    "Guild": 976,
    "obj_spellbook_spell": 8,
    "Object": 640,
    "shop_buy_data": 40,
    "Shop": 392,
    "house_control_rec": 216,
    "house_control_file": 32,
    "mail_letter": 56,
    "mapstruct": 8,
    "save_list_data": 8,
    "GameWorld": 815912,
    "player_index_element": 88,
    "social_messg": 608,
    "obj_index_data": 24,
    "mob_index_data": 24,
    "trig_index_data": 24,
}


@dataclass(slots=True, eq=False)
class ExtraDescription:
    """dbat/extradesc.hpp"""

    keyword: str = ""
    description: str = ""


@dataclass(slots=True, eq=False)
class Assembly:
    """dbat/assemblies.hpp"""

    lVnum: obj_vnum = obj_vnum(0)
    uchAssemblyType: AssemblyType = AssemblyType.MAKE
    components: list[AssemblyComponent] = field(default_factory=lambda: [])


@dataclass(slots=True, eq=False)
class AssemblyComponent:
    """dbat/assemblies.hpp"""

    bExtract: bool = False
    bInRoom: bool = False
    lVnum: obj_vnum = obj_vnum(0)


@dataclass(slots=True, eq=False)
class BanEntry:
    """dbat/ban.hpp"""

    site: str = ""
    type: Ban = Ban.NONE
    date: int = 0
    name: str = ""


@dataclass(slots=True, eq=False)
class BoardMessage:
    """dbat/boards.hpp"""

    timestamp: int = 0
    subject: str = ""
    data: str = ""
    name: str = ""


@dataclass(slots=True, eq=False)
class BoardMemory:
    """dbat/boards.hpp"""

    timestamp: int = 0
    name: str = ""


@dataclass(slots=True, eq=False)
class Board:
    """dbat/boards.hpp"""

    read_lvl: int = 0
    write_lvl: int = 0
    remove_lvl: int = 0
    vnum: obj_vnum = obj_vnum(0)
    messages: list[BoardMessage] = field(default_factory=lambda: [])  # newest first
    version: int = 0
    memory: dict[int, list[BoardMemory]] = field(default_factory=lambda: {})  # by memory_slot(), newest first


@dataclass(slots=True, eq=False)
class Weather:
    """dbat/weather.hpp"""

    pressure: int = 0
    change: int = 0
    sky: Sky = Sky.CLOUDLESS
    sunlight: Sun = Sun.DARK


@dataclass(slots=True, eq=False)
class TimeInfo:
    """dbat/weather.hpp"""

    hours: int = 0
    day: int = 0
    month: int = 0
    year: int = 0


@dataclass(slots=True, eq=False)
class PlayConfig:
    """dbat/config.hpp"""

    pk_allowed: bool = False
    pt_allowed: bool = False
    level_can_shout: int = 0
    holler_move_cost: int = 0
    tunnel_size: int = 0
    max_exp_gain: int = 0
    max_exp_loss: int = 0
    max_npc_corpse_time: int = 0
    max_pc_corpse_time: int = 0
    idle_void: int = 0
    idle_rent_time: int = 0
    idle_max_level: int = 0
    dts_are_dumps: bool = False
    load_into_inventory: bool = False
    track_through_doors: bool = False
    level_cap: int = 0
    stack_mobs: bool = False
    stack_objs: bool = False
    mob_fighting: bool = False
    OK: str = ""
    NOPERSON: str = ""
    NOEFFECT: str = ""
    disp_closed_doors: bool = False
    reroll_player: bool = False
    initial_points: int = 0
    enable_compression: bool = False
    enable_languages: bool = False
    all_items_unique: bool = False
    exp_multiplier: float = 0.0
    combat_lessons: bool = True


@dataclass(slots=True, eq=False)
class CrashSaveConfig:
    """dbat/config.hpp"""

    free_rent: bool = False
    max_obj_save: int = 0
    min_rent_cost: int = 0
    auto_save: bool = False
    autosave_time: int = 0
    crash_file_timeout: int = 0
    rent_file_timeout: int = 0


@dataclass(slots=True, eq=False)
class RoomNumbers:
    """dbat/config.hpp"""

    mortal_start_room: Location = NOWHERE
    immort_start_room: Location = NOWHERE
    frozen_start_room: Location = NOWHERE
    donation_room_1: Location = NOWHERE
    donation_room_2: Location = NOWHERE
    donation_room_3: Location = NOWHERE


@dataclass(slots=True, eq=False)
class OperationConfig:
    """dbat/config.hpp"""

    DFLT_PORT: int = 0
    DFLT_IP: str = ""
    DFLT_DIR: str = ""
    LOGNAME: str = ""
    max_playing: int = 0
    max_filesize: int = 0
    max_bad_pws: int = 0
    siteok_everyone: bool = False
    nameserver_is_slow: bool = False
    use_new_socials: bool = False
    auto_save_olc: bool = False
    MENU: str = ""
    WELC_MESSG: str = ""
    START_MESSG: str = ""


@dataclass(slots=True, eq=False)
class AutowizConfig:
    """dbat/config.hpp"""

    use_autowiz: bool = False
    min_wizlist_lev: int = 0


@dataclass(slots=True, eq=False)
class TickConfig:
    """dbat/config.hpp"""

    pulse_violence: int = 0
    pulse_mobile: int = 0
    pulse_zone: int = 0
    pulse_autosave: int = 0
    pulse_idlepwd: int = 0
    pulse_sanity: int = 0
    pulse_usage: int = 0
    pulse_timesave: int = 0
    pulse_current: int = 0


@dataclass(slots=True, eq=False)
class AdvanceConfig:
    """dbat/config.hpp"""

    allow_multiclass: bool = False
    allow_prestige: bool = False


@dataclass(slots=True, eq=False)
class CreationConfig:
    """dbat/config.hpp"""

    method: CreationMethod = CreationMethod.METHOD_1


@dataclass(slots=True, eq=False)
class Config:
    """dbat/config.hpp"""

    CONFFILE: str = ""
    play: PlayConfig = field(default_factory=lambda: PlayConfig())
    csd: CrashSaveConfig = field(default_factory=lambda: CrashSaveConfig())
    room_nums: RoomNumbers = field(default_factory=lambda: RoomNumbers())
    operation: OperationConfig = field(default_factory=lambda: OperationConfig())
    autowiz: AutowizConfig = field(default_factory=lambda: AutowizConfig())
    advance: AdvanceConfig = field(default_factory=lambda: AdvanceConfig())
    ticks: TickConfig = field(default_factory=lambda: TickConfig())
    creation: CreationConfig = field(default_factory=lambda: CreationConfig())


@dataclass(slots=True, eq=False)
class RunContext:
    """dbat/dg_scripts.hpp"""

    active: bool = False
    trig_vnum: int = 0
    trig_name: str = ""
    owner_type: ScriptType = ScriptType.MOB
    owner_name: str = ""
    owner_vnum: int = 0
    owner_uid: int | str = 0  # (a tile's is its place: #A2:59:399:2)
    room_vnum: int = 0
    instance_id: int = 0
    line_number: int = 0
    line: str = ""
    actor: str = ""
    actor_uid: int = 0


@dataclass(slots=True, eq=False)
class DisabledCommand:
    """dbat/disabled.hpp"""

    command: Entry | None = None
    disabled_by: str = ""
    level: int = 0
    subcmd: int = 0


@dataclass(slots=True, eq=False)
class FeatInfo:
    """dbat/feats.hpp"""

    name: str = ""
    in_game: bool = False
    can_learn: bool = False
    can_stack: bool = False


@dataclass(slots=True, eq=False)
class HelpEntry:
    """dbat/help.hpp"""

    keywords: str = ""
    entry: str = ""
    duplicate: int = 0
    min_level: int = 0


@dataclass(slots=True, eq=False)
class MailLetter:
    """dbat/mail.hpp"""

    to: int = 0
    from_: int = 0
    time: int = 0
    text: str = ""


@dataclass(slots=True, eq=False)
class SaveListEntry:
    """What waits to be saved: a zone's files of a kind (its rooms, or the zone), or (number) one mob, object, shop or
    guild, which belongs to no zone."""

    zone: zone_vnum | None = zone_vnum(0)
    type: SaveKind = SaveKind.MOB
    number: int | None = None


@dataclass(slots=True, eq=False)
class GameWorld(WorldEdits):
    """dbat/game_world.hpp (and what the editors change, from WorldEdits)"""

    rooms: VnumTable[room_vnum, Room] = field(init=False)  # the entity tables: made in __post_init__, for the world
    characters: IdTable[Character] = field(default_factory=lambda: IdTable[Character]())
    objects: IdTable[Object] = field(default_factory=lambda: IdTable[Object]())
    extracted_objects: list[Object | None] = field(default_factory=lambda: [])
    affect_list: IdTable[Character] = field(default_factory=lambda: IdTable[Character]())
    combat_list: IdTable[Character] = field(default_factory=lambda: IdTable[Character]())
    combat_ledgers: dict[int, CombatLedger] = field(default_factory=lambda: {})  # by mob id (combat/ledger.py)
    mob_prototypes: VnumTable[mob_vnum, MobPrototype] = field(init=False)  # with what the C++'s mob_index held
    max_mob_id: int = 0
    object_prototypes: VnumTable[obj_vnum, ObjectPrototype] = field(init=False)  # with what the C++'s obj_index held
    max_obj_id: int = 0
    obj_unique_hash_pools: object | None = None
    mob_specials_used: int = 0
    number_of_assassins: int = 0
    zones: VnumTable[zone_vnum, Zone] = field(init=False)
    reset_q: list[zone_vnum] = field(default_factory=lambda: [])
    shops: VnumTable[shop_vnum, Shop] = field(init=False)
    guilds: VnumTable[guild_vnum, Guild] = field(init=False)
    trigger_prototypes: VnumTable[trig_vnum, TriggerPrototype] = field(
        default_factory=lambda: VnumTable[trig_vnum, TriggerPrototype](TriggerPrototype)
    )
    triggers: IdTable[Trigger] = field(default_factory=lambda: IdTable[Trigger]())
    max_trig_id: int = 0
    extracted_triggers: list[Trigger | None] = field(default_factory=lambda: [])
    dg_ctx: RunContext = field(default_factory=lambda: RunContext())
    dg_owner_purged: bool = False
    dg_eval_depth: int = 0
    dg_act_check: int = 0
    script_depth: int = 0
    warned_mob_lookup: bool = False
    warned_obj_lookup: bool = False
    scheduler: Scheduler = field(default_factory=lambda: Scheduler())  # timed events: the scripts' waits
    accounts: AccountStore = field(init=False)  # (set by what makes the world: the server, or the harness)
    world_store: WorldStore = field(init=False)  # the world's documents, in the database (set as the accounts are)
    jobs: Jobs = field(default_factory=JobsAtOnce)  # (the driver's, while one runs)
    tickets: PlayTickets = field(default_factory=lambda: PlayTickets())  # (what web clients come in with)
    changes: ChangeLog = field(default_factory=lambda: MemoryChanges())  # their history (the server's: in its database)
    player_table: list[PlayerIndexEntry] = field(default_factory=lambda: [])
    top_of_p_table: int = 0
    top_of_p_file: int = 0
    top_idnum: int = 0
    descriptors: IdTable[GameSession] = field(default_factory=lambda: IdTable[GameSession]())
    buf_large_in_use: int = 0
    buf_largecount: int = 0
    buf_overflows: int = 0
    buf_switches: int = 0
    max_players: int = 0
    fCopyOver: bool = False
    launch_args: list[str] = field(default_factory=lambda: [])
    launch_dir: str = ""
    last_desc: int = 0
    circle_shutdown: int = 0
    circle_reboot: int = 0
    circle_restrict: int = 0
    copyover_timer: int = 0
    staying_down: bool = False  # it is shutting down, and won't be back by itself
    copyover_due: bool = False  # the driver is to do one once the pass is done (net/copyover.py)
    boot_time: int = 0
    pulse: int = 0
    mins_since_crashsave: int = 0
    mini_mud: int = 0
    no_mail: int = 0
    no_rent_check: int = 0
    no_specials: int = 0
    scheck: int = 0
    time_info: TimeInfo = field(default_factory=lambda: TimeInfo())
    weather_info: Weather = field(default_factory=lambda: Weather())
    rng_seed: int = 0
    pinned_time: int = 0
    config_info: Config = field(default_factory=lambda: Config())
    exp_multiplier: float = 0.0
    r_mortal_start_room: Location = NOWHERE
    r_immort_start_room: Location = NOWHERE
    r_frozen_start_room: Location = NOWHERE
    level_version: str = ""
    level_vernum: int = 0
    save_classes: list[list[int]] = field(default_factory=lambda: [[0] * 31 for _ in range(3)])
    basehit_classes: list[int] = field(default_factory=lambda: [0] * 31)
    commands: CommandTable = field(default_factory=lambda: CommandTable(()))  # what a typed word names
    feat_list: list[FeatInfo] = field(default_factory=lambda: [FeatInfo() for _ in range(252)])
    feat_sort_info: list[int] = field(default_factory=lambda: [0] * 750)
    disabled: list[DisabledCommand] = field(default_factory=lambda: [])  # newest first
    disabled_unknown: list[str] = field(default_factory=lambda: [])  # disabled.cmds' lines for commands the game hasn't
    soc_mess_list: list[SocialMessages] = field(default_factory=lambda: [])
    top_of_socialt: int = 0
    background: str = ""
    credits: str = ""
    handbook: str = ""
    help: str = ""
    ihelp: str = ""
    immlist: str = ""
    imotd: str = ""
    info: str = ""
    motd: str = ""
    news: str = ""
    policies: str = ""
    wizlist: str = ""
    GREETANSI: str = ""
    GREETINGS: str = ""
    help_table: list[HelpEntry] = field(default_factory=lambda: [])
    context_help_list: list[str] = field(default_factory=lambda: [""] * (len(ContextHelp) + 1))
    bboards: list[Board] = field(default_factory=lambda: [])  # newest first
    BOARDNEWBUI: int = 0
    BOARDNEWCOD: int = 0
    BOARDNEWDUO: int = 0
    BOARDNEWIMM: int = 0
    BOARDNEWMORT: int = 0
    mail: list[MailLetter] = field(default_factory=lambda: [])
    areas: dict[int, Area] = field(default_factory=lambda: {})  # by number (entities/areas.py)
    next_area: int = 1  # the next new Area's number: one is never used again
    landing_sites: dict[int, LandingSite] = field(default_factory=lambda: {})  # by number (entities/landing.py)
    named_places: dict[str, Location] = field(default_factory=lambda: {})  # by name: named_place()
    structure_prototypes: Prototypes = field(default_factory=lambda: Prototypes(GridKind.STRUCTURE))
    vehicle_prototypes: Prototypes = field(default_factory=lambda: Prototypes(GridKind.VEHICLE))
    structures: Instances = field(default_factory=lambda: Instances(GridKind.STRUCTURE))  # (entities/structures.py)
    vehicles: Instances = field(default_factory=lambda: Instances(GridKind.VEHICLE))
    _places: dict[int, Location] = field(default_factory=lambda: {}, repr=False)  # at()'s, made once each
    ban_list: list[BanEntry] = field(default_factory=lambda: [])  # newest first
    invalid_list: list[str] = field(default_factory=lambda: [])
    assemblies: list[Assembly] = field(default_factory=lambda: [])  # in vnum order
    SHENRON: bool = False
    DRAGONC: int = 0
    dballtime: int = 0
    WISHTIME: int = 0
    DRAGONR: Location = NOWHERE
    DRAGONZ: zone_vnum = zone_vnum(0)
    WISH: list[int] = field(default_factory=lambda: [0] * 2)
    EDRAGON_uid: int | None = None
    SHADOW_DRAGON1: Location = NOWHERE
    SHADOW_DRAGON2: Location = NOWHERE
    SHADOW_DRAGON3: Location = NOWHERE
    SHADOW_DRAGON4: Location = NOWHERE
    SHADOW_DRAGON5: Location = NOWHERE
    SHADOW_DRAGON6: Location = NOWHERE
    SHADOW_DRAGON7: Location = NOWHERE
    ERAPLAYERS: int = 0
    HEDITS: int = 0
    HIGHPCOUNT: int = 0
    LASTNEWS: int = 0
    LASTPAYTYPE: int = 0
    MAJIN_ALLOWED: int = 0
    MOON_UP: int = 0
    PCOUNT: int = 0
    SAIYAN_ALLOWED: int = 0
    SELFISHMETER: int = 0
    TOPCOUNTDOWN: int = 0
    TOPLOADED: int = 0
    TOP_OF_NEWS: int = 0
    INTERESTTIME: int = 0
    LASTINTEREST: int = 0
    LASTPAYOUT: int = 0
    NEWSUPDATE: int = 0
    PCOUNTDATE: int = 0
    PCOUNTDAY: int = 0
    topname: list[str] = field(default_factory=lambda: [""] * 25)
    toppoint: list[int] = field(default_factory=lambda: [0] * 25)
    ch_selling_uid: int | None = None
    ch_buying_uid: int | None = None
    obj_selling_uid: int | None = None
    aucstat: AuctionState = AuctionState.NULL_STATE
    curbid: int = 0
    save_list: list[SaveListEntry] = field(default_factory=lambda: [])
    extractions_pending: int = 0
    zone_update_timer: int = 0

    def __post_init__(self) -> None:
        """The entity tables, whose entities are made knowing this world."""
        self.rooms = VnumTable[room_vnum, Room](lambda: Room(self))
        self.mob_prototypes = VnumTable[mob_vnum, MobPrototype](lambda: MobPrototype(self))
        self.object_prototypes = VnumTable[obj_vnum, ObjectPrototype](lambda: ObjectPrototype(self))
        self.zones = VnumTable[zone_vnum, Zone](lambda: Zone(self))
        self.shops = VnumTable[shop_vnum, Shop](lambda: Shop(self))
        self.guilds = VnumTable[guild_vnum, Guild](lambda: Guild(self))

    def each_character(self) -> Iterator[Character]:
        """Every character in the game, NPCs and players alike."""
        return walk(
            [(id_, 0) for id_, _ in self.characters.visit()], lambda id_: self.characters.find(id_), lambda _: 0
        )

    def each_object(self) -> Iterator[Object]:
        """Every object in the game, wherever it is."""
        return walk([(id_, 0) for id_, _ in self.objects.visit()], lambda id_: self.objects.find(id_), lambda _: 0)

    def each_connection(self) -> Iterator[GameSession]:
        """Every connection, playing or not."""
        return walk([(num, 0) for num, _ in self.descriptors.visit()], self.descriptors.find, lambda _: 0)

    def accept(self, link: Link, host: str) -> GameSession:
        """A new session on link, from host, at the account name's prompt (its first prompt is the greeting's).
        Numbers run from 1 to 999 and wrap, skipping any still in use."""
        from dbat.consts import HOST_LENGTH, ConnectionState
        from dbat.net.session import GameSession

        d = GameSession(self, link, host[:HOST_LENGTH])
        d.login_time = self.now()
        d.has_prompt = True
        d.state = ConnectionState.GET_USER
        while True:
            self.last_desc += 1
            if self.last_desc == 1000:
                self.last_desc = 1
            if not (self.descriptors.find(self.last_desc) is not None and self.descriptors.size() < 999):
                break
        d.number = self.last_desc
        self.descriptors.add(d.number, d)
        return d

    def each_fighting(self) -> Iterator[Character]:
        return each_member_of(self.combat_list)

    def each_affected(self) -> Iterator[Character]:
        return each_member_of(self.affect_list)

    def room(self, vnum: room_vnum | None) -> Room | None:
        return self.rooms.find(vnum) if vnum is not None else None

    def at(self, room: room_vnum | int | None) -> Location:
        """The place that is the room of that number (whether or not there is one); NOWHERE for None."""
        if room is None:
            return NOWHERE
        n = room if isinstance(room, int) else room.value
        made = self._places.get(n)
        if made is None:  # (a Location can't change, so each room's is made once: boot asks for millions)
            made = self._places[n] = Location(self, room_vnum(n))
        return made

    def tile_at(self, area: int, at: Coordinates) -> Location:
        """The place that is the tile at those coordinates of that Area (whether or not there is one); where it wraps,
        the coordinates taken back within it."""
        return self.grid_tile(GridRef(GridKind.AREA, area), at)

    def grid_tile(self, grid: GridRef, at: Coordinates) -> Location:
        """The place that is the tile at those coordinates of that Grid, of any kind (whether or not there is one);
        where it wraps, the coordinates taken back within it."""
        found = self.grid(grid)
        return Location(self, None, grid, found.normal(at) if found is not None else at)

    def grid(self, ref: GridRef) -> Grid | None:
        """The Area, Structure or Vehicle of that kind and number, if there is one."""
        if ref.number is None:
            return None
        if ref.kind is GridKind.AREA:
            return self.areas.get(ref.number)
        return self.instances(ref.kind).get(ref.number)

    def prototypes(self, kind: GridKind) -> Prototypes:
        """The prototypes of Structures, or of Vehicles."""
        return self.vehicle_prototypes if kind is GridKind.VEHICLE else self.structure_prototypes

    def instances(self, kind: GridKind) -> Instances:
        """The Structures, or the Vehicles."""
        return self.vehicles if kind is GridKind.VEHICLE else self.structures

    def sweep_tiles(self) -> None:
        """Forgets the tiles in play where nothing matters any more (Area.sweep(), Structure.sweep())."""
        for area in self.areas.values():
            area.sweep()
        for kind in (GridKind.STRUCTURE, GridKind.VEHICLE):
            for s in self.instances(kind).values():
                s.sweep()

    def grids(self) -> list[Grid]:
        """Every Area, then every Structure and Vehicle, by number."""
        return [*(self.areas[n] for n in sorted(self.areas)),
                *(s for kind in (GridKind.STRUCTURE, GridKind.VEHICLE)
                  for s in (self.instances(kind)[n] for n in sorted(self.instances(kind))))]  # fmt: skip

    def scripted_tiles(self) -> list[Tile]:
        """The tiles in play with a script (a list, as scripts may change what's in play): by Grid, then
        coordinates."""
        return [grid.tiles[at] for grid in self.grids() for at in sorted(grid.tiles) if grid.tiles[at].script]

    def place_named(self, word: str) -> Location | None:
        """The place a whole word names, as str() writes it, "#R300" (or "300"), "#A2:59:399:2" or "#A2" (or "#S5:..."
        and "#V7:..." for a Structure's and a Vehicle's), whether or not there is one, for files; None if it names none
        ("#A2" also if there's no Area 2, to have a destination)."""
        vnum = read_place(word)
        if vnum is not None:
            return self.at(vnum)
        tile = read_tile(word)
        if tile is None:
            return None
        ref, at = tile
        if at is not None:
            return self.grid_tile(ref, Coordinates(*at))
        grid = self.grid(ref)
        return self.grid_tile(ref, grid.destination) if grid is not None else None

    def named_place(self, name: str) -> Location | None:
        """The place the game sends someone to by that name ("shimmer-namek", world/named_places.json), whether or not
        there is one there (a room may be made after); None, having logged it, if no place has the name."""
        where = self.named_places.get(name)
        if where is None:
            mud_log(f"SYSERR: no place is named {name!r} (world/named_places.json)")
        return where

    def find_location(self, word: str) -> Location | None:
        """The place a whole word names, as someone typed it: a room, as "300" or "#R300", or a tile of an Area, as
        "#A2:59:399:2", or "#A2" for its destination (and so on for "#S" and "#V"). None if it names none, or there is
        no such place. Everything that takes a place reads it with this."""
        where = self.place_named(word)
        return where if where is not None and where.exists() else None

    def obj_proto(self, vnum: obj_vnum | None) -> ObjectPrototype | None:
        return self.object_prototypes.find(vnum) if vnum is not None else None

    def mob_proto(self, vnum: mob_vnum | None) -> MobPrototype | None:
        return self.mob_prototypes.find(vnum) if vnum is not None else None

    def zone(self, vnum: zone_vnum) -> Zone | None:
        """(zones.cpp)"""
        return self.zones.find(vnum)

    def zone_holding(self, vnum: int | vnum | None) -> Zone | None:
        """The first zone, in vnum order, whose range holds vnum: an object's, a mob's, a shop's... A room knows its
        own zone; for the number of one that may not exist, zone_for_room()."""
        n = raw_or_none(vnum) if not isinstance(vnum, int) else vnum
        for _, zone in self.zones.visit():  # no snapshot: nothing changes the zones meanwhile
            if zone.holds_number(n):
                return zone
        return None

    def zone_for_room(self, vnum: room_vnum) -> Zone | None:
        """The zone of the room numbered vnum; if there is no such room, the one whose range a new one would be in."""
        room = self.rooms.find(vnum)
        return room.zone if room is not None else self.zone_holding(vnum)

    def guild(self, vnum: guild_vnum) -> Guild | None:
        """The guild numbered vnum, or None."""
        return self.guilds.find(vnum)

    def shop(self, vnum: shop_vnum) -> Shop | None:
        """The shop numbered vnum, or None."""
        return self.shops.find(vnum)

    def vehicle(self, vnum: obj_vnum) -> Object | None:
        """(systems/vehicles.cpp) A vehicle of that vnum lying in a room, if there is one."""
        for _, i in self.objects.visit():
            if i.type_flag == ItemType.VEHICLE and i.location and i.item_number == vnum:
                return i
        return None

    def character_by_uid(self, uid: Uid) -> Character | None:
        """The character uid names (none, quietly, if it names something else)."""
        if uid.kind is not UidKind.CHARACTER:
            return None
        ch = self.characters.find(uid.id)
        if ch is None:
            log_lookup_miss(self, "find_char", "character", uid)
        return ch

    def object_by_uid(self, uid: Uid) -> Object | None:
        """The object uid names (none, quietly, if it names something else)."""
        if uid.kind is not UidKind.OBJECT:
            return None
        obj = self.objects.find(uid.id)
        if obj is None:
            log_lookup_miss(self, "find_obj", "object", uid)
        return obj

    def room_by_uid(self, uid: Uid) -> Room | None:
        """The room uid names."""
        return self.room(room_vnum(uid.id)) if uid.kind is UidKind.ROOM and uid.id >= 0 else None

    def tile_by_uid(self, uid: Uid) -> Tile | None:
        """The tile in play uid names (made if it isn't yet), if there is one."""
        if uid.kind is not UidKind.TILE or uid.grid is None or uid.at is None:
            return None
        grid = self.grid(uid.grid)
        return grid.tile(uid.at) if grid is not None else None

    def by_uid(self, uid: Uid) -> Character | Object | Place | None:
        """Whatever uid names."""
        if uid.kind is UidKind.CHARACTER:
            return self.character_by_uid(uid)
        if uid.kind is UidKind.OBJECT:
            return self.object_by_uid(uid)
        if uid.kind is UidKind.TILE:
            return self.tile_by_uid(uid)
        return self.room_by_uid(uid)

    def object_by_id(self, id_: int) -> Object | None:
        """The object of that id (a miss logged, as by UID)."""
        return self.object_by_uid(Uid(UidKind.OBJECT, id_))

    def find_character(self, name: str) -> Character | None:
        """The first character in the world by name, or by UID."""
        if (uid := Uid.parse(name)) is not None:
            return targetable_character(self.character_by_uid(uid))
        return character_named(self, name, everyone(self))

    def find_object(self, name: str) -> Object | None:
        """The object in the world with that name, or UID."""
        if (uid := Uid.parse(name)) is not None:
            return self.object_by_uid(uid)
        return next((o for _, o in list(self.objects.visit()) if isname(name, o.name)), None)

    def find_script_place(self, name: str) -> Place | None:
        """A room or a tile, as find_room() reads one."""
        if (uid := Uid.parse(name)) is not None and uid.kind is UidKind.TILE:
            return self.tile_by_uid(uid)
        if uid is None and (there := self.find_location(name)) is not None and there.grid is not None:
            return there.place
        return self.find_room(name)

    def find_room(self, name: str) -> Room | None:
        """A room by UID, or as find_location() reads it."""
        if (uid := Uid.parse(name)) is not None:
            return self.room_by_uid(uid)
        there = self.find_location(name)
        if there is None and not means_place(name) and not name.startswith("-"):
            # a word that isn't a number is 0, the void, as atoi() read it (kept: what a script asks of a text that has
            # no such field, %text.strlen%, is the void's, its global variables)
            there = self.at(0)
        return there.room if there is not None else None

    def player_index(self, name: str) -> int:
        for i in range(self.top_of_p_table + 1):
            if self.player_table[i].name.lower() == name.lower():
                return i
        return -1

    def player_name(self, id_: int) -> str | None:
        for i in range(self.top_of_p_table + 1):
            if self.player_table[i].id == id_:
                return self.player_table[i].name
        return None

    def player_id(self, name: str) -> int:
        i = self.player_index(name)
        return self.player_table[i].id if i >= 0 else -1

    def player_name_or(self, id_: int, otherwise: str) -> str:
        """(players.cpp) The name of the player of that idnum, or otherwise."""
        name = self.player_name(id_)
        return name if name is not None else otherwise

    def board(self, board_vnum: obj_vnum) -> Board | None:
        return next((board for board in self.bboards if board.vnum == board_vnum), None)

    def board_proto(self, vnum: obj_vnum) -> ObjectPrototype | None:
        """The prototype of a board's object, or None if it has none."""
        return self.object_prototypes.find(vnum)

    def assembly(self, v: obj_vnum) -> Assembly | None:
        i = assembly_place(self, v)
        return self.assemblies[i] if i < len(self.assemblies) and self.assemblies[i].lVnum == v else None

    def find_assembly(self, pszAssemblyName: str) -> obj_vnum | None:
        """The first assembly whose object is named so."""
        from dbat.systems.search import isname

        if not pszAssemblyName:
            return None
        for a in self.assemblies:
            proto = self.obj_proto(a.lVnum)
            if proto is None:
                mud_log(f"SYSERR: assemblyFindAssembly(): Invalid vnum #{a.lVnum} in assembly table.")
            elif isname(pszAssemblyName, proto.name):
                return a.lVnum
        return None

    def shop_count(self, range_: vnum_range) -> int:
        return sum(1 for shop in self.shops.all() if range_.holds(shop.vnum))

    def guild_count(self, range_: vnum_range) -> int:
        return sum(1 for guild in self.guilds.all() if range_.holds(guild.vnum))

    def first_char(self, list_: IdList) -> Character | None:
        return self.characters.find(list_.newest()) if list_ else None

    def first_obj(self, list_: IdList) -> Object | None:
        """The newest member of a list, as the head of the old linked lists was, or None if it is empty."""
        return self.objects.find(list_.newest()) if list_ else None

    def characters_in(self, list_: IdList) -> Iterator[Character]:
        """The characters in list, which must be a room's people, for code that is handed one."""
        return chars_in_room_list(self, list_)

    def objects_in(self, list_: IdList) -> Iterator[Object]:
        """The objects in list: any of the three lists above, for code that is handed one."""
        return objs_in_content_list(self, list_)

    def read_object(self, nr: obj_vnum) -> Object | None:
        """A new object from the prototype nr, or None (logged) if there's no such prototype."""
        proto = self.obj_proto(nr)
        if proto is None:
            mud_log(f"Object (V) {nr} does not exist in database.")
            return None
        return proto.spawn()

    def read_mobile(self, nr: mob_vnum) -> Character | None:
        """A new mob from the prototype nr, or None (logged) if there's no such prototype."""
        proto = self.mob_proto(nr)
        if proto is None:
            mud_log(f"WARNING: Mobile vnum {nr} does not exist in database.")
            return None
        return proto.spawn()

    def create_object(self) -> Object:
        """A new object of no prototype, added to the object list."""
        obj = Object(self)
        clear_object(obj)
        obj.id = new_object_id(self)
        register_object(obj)
        obj.generation = self.now()
        obj.unique_id = -1
        obj.scripts.assign_from_prototype()
        return obj

    def create_money(self, amount: int) -> Object | None:
        """A pile of so much money, made from nothing (no prototype)."""

        if amount <= 0:
            mud_log(f"SYSERR: Try to create negative or 0 money. ({amount})")
            return None
        obj = self.create_object()
        descr = ExtraDescription()

        obj.name = "zenni money"
        descr.keyword = "zenni money"
        if amount == 1:
            obj.short_description = "a single zenni"
            obj.description = "One miserable zenni is lying here"
            descr.description = "It's just one miserable little zenni."
        else:
            obj.short_description = money_desc(amount)
            obj.description = CAP(f"{money_desc(amount)} is lying here")
            if amount < 10:
                descr.description = f"There is {amount} zenni."
            elif amount < 100:
                descr.description = f"There is about {10 * (amount // 10)} zenni."
            elif amount < 1000:
                descr.description = f"It looks to be about {100 * (amount // 100)} zenni."
            elif amount < 100000:
                descr.description = (
                    "You guess there is, maybe, "
                    f"{1000 * (amount // 1000 + rand_number(self, 0, amount // 1000))} zenni."
                )
            else:
                descr.description = "There are is LOT of zenni."

        obj.ex_description = [descr]
        obj.type_flag = ItemType.MONEY
        obj.value[VAL_ALL_MATERIAL] = Material.GOLD.id
        obj.value[VAL_ALL_MAXHEALTH] = 100
        obj.value[VAL_ALL_HEALTH] = 100
        obj.wear_flags = WearFlag(0)
        set_flag(obj, WearFlag.TAKE, True)
        obj.value[VAL_MONEY_SIZE] = amount
        obj.cost = amount
        obj.item_number = None
        return obj

    def send_to_all(self, text: str) -> None:
        """text to everyone playing."""

        for i in self.each_connection():
            if i.state != ConnectionState.PLAYING:
                continue
            i.send(text)

    def send_to_outdoor(self, text: str) -> None:
        """text to everyone playing who's awake and outdoors."""

        if not text:
            return
        for i in self.each_connection():
            if i.state != ConnectionState.PLAYING or i.character is None:
                continue
            if not i.character.is_awake() or not i.character.is_outside():
                continue
            i.send(text)

    def send_to_moon(self, text: str) -> None:
        """text to everyone playing who's awake and can see a moon."""

        if not text:
            return
        for i in self.each_connection():
            if i.state != ConnectionState.PLAYING or i.character is None:
                continue
            if not i.character.is_awake() or not i.character.has_moon():
                continue
            i.send(text)

    def send_to_planet(self, type_: int, planet: str, text: str) -> None:
        """text to everyone awake on the planet, by its key (type 0), or to those outside there who spot it."""
        from dbat.util.rng import axion_dice

        if not text:
            return
        for i in self.each_connection():
            tch = i.character
            if i.state != ConnectionState.PLAYING or tch is None:
                continue
            if not tch.is_awake() or tch.location.planet != planet:
                continue
            if type_ == 0 or (tch.is_outside() and tch.skill(Skill.SPOT) >= axion_dice(self, -5)):
                i.send(text)

    def send_to_range(self, start: room_vnum, finish: room_vnum, text: str) -> None:
        """text to everyone with a descriptor in the rooms from start to finish (Thx to Jamie Nelson of 4D)."""
        from dbat.util.log import mud_log

        if start > finish:
            mud_log("send_to_range passed start room value greater then finish.")
            return
        for j in self.rooms.vnums():
            if start <= j <= finish:
                for i in self.at(j).people:
                    if i.desc is not None:
                        i.desc.send(text)

    def send_to_imm(self, text: str) -> None:
        """(broadcast.cpp) text to the immortals playing who log, and to the log."""
        if not text:
            return

        for _, i in self.descriptors.visit():
            c = i.character
            if i.state != ConnectionState.PLAYING or c is None:
                continue
            if c.admlevel == AdminLevel.MORTAL or not has_flag(c, PrefFlag.LOG2) or has_flag(c, PlayerFlag.WRITING):
                continue
            i.send("@g[ Log: ")
            i.send(text)
            i.send(" ]@n\n")
        mud_log(f"{text}")

    def log_imm_action(self, text: str) -> None:
        """An immortal's deed, written to the request log (unless it has grown too big)."""
        if report_size(self, "request") >= self.config_info.operation.max_filesize * 4:
            return
        if not add_report(self, "request", f"{asctime_text(self.now())[4:]:<15.15} :: {text}\n"):
            print("SYSERR: log_imm_action", file=sys.stderr)

    def now(self) -> int:
        """The time, as the game sees it: pinned_time if it's set (for the tests), else the clock."""
        return self.pinned_time if self.pinned_time else int(time.time())


@dataclass(slots=True, eq=False)
class PlayerIndexEntry:
    """dbat/players.hpp"""

    name: str = ""
    id: int = 0
    level: int = 0
    admlevel: AdminLevel = AdminLevel.MORTAL
    flags: PindexFlag = field(default_factory=lambda: PindexFlag(0))
    last: int = 0
    ship: int = 0
    shiproom: int = 0
    played: int = 0


@dataclass(slots=True, eq=False)
class SocialMessages:
    """dbat/social.hpp"""

    act_nr: int = 0
    command: str = ""
    sort_as: str = ""
    hide: int = 0
    min_victim_position: Position = Position.DEAD
    min_char_position: Position = Position.DEAD
    min_level_char: int = 0
    char_no_arg: str | None = None
    others_no_arg: str | None = None
    char_found: str | None = None
    others_found: str | None = None
    vict_found: str | None = None
    char_body_found: str | None = None
    others_body_found: str | None = None
    vict_body_found: str | None = None
    not_found: str | None = None
    char_auto: str | None = None
    others_auto: str | None = None
    char_obj_found: str | None = None
    others_obj_found: str | None = None
