"""Characters, as libs/dbat/include/dbat/characters.hpp's char_data, split in three (PORT_HISTORY.md §8.8):

  MobTemplate   what a mob file stores and medit edits: the part a mob prototype and its copies share
  MobPrototype  a mob template the world loaded, by vnum, with what the C++ kept in its index (count, special)
  Character     a player or a mob in the game: a template's fields (a player's too), and all the rest

The C++ used char_data for all of these, and copied a whole prototype into each new mob; the other fields a
prototype had were always a fresh character's (clear_char()'s), which is what from_prototype() gives them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.combat.kinds import AttackKind, GroupAttack, Hold
from dbat.consts import (
    AdminFlag,
    AdminLevel,
    AffFlag,
    AuraColor,
    BodyPart,
    BonusTrait,
    Condition,
    DeathType,
    Direction,
    DistinguishingFeature,
    EyeColor,
    FightPreference,
    FishState,
    HairColor,
    HairLength,
    HairStyle,
    History,
    Limb,
    MobFlag,
    Mutation,
    NewsBoard,
    PlayerFlag,
    Position,
    PrefFlag,
    Sex,
    Size,
    SkinColor,
    Song,
    Stat,
    WearSlot,
)
from dbat.dg.owners import CharacterOwner
from dbat.entities.character.affects import Affects, AffectsTemplate
from dbat.entities.character.appearance import Appearance, AppearanceTemplate
from dbat.entities.character.body import Body
from dbat.entities.character.carrying import Carrying
from dbat.entities.character.combat import Combat, CombatTemplate
from dbat.entities.character.following import Following
from dbat.entities.character.forms import Forms
from dbat.entities.character.lifecycle import Lifecycle
from dbat.entities.character.places import Places
from dbat.entities.character.senses import Senses
from dbat.entities.character.skills import SkillLevel, Skills, SkillsTemplate
from dbat.entities.character.status import Status, StatusTemplate
from dbat.entities.character.vitals import Vitals, VitalsTemplate
from dbat.entities.components import CarriedInventory, Equipment, Followers, character_leave
from dbat.entities.entity import Entity
from dbat.entities.location import NOWHERE, Location
from dbat.entities.refs import character_ref, object_ref
from dbat.races import Race
from dbat.registry import IdList
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.util.asserts import nn
from dbat.value_semantics import assign, reset
from dbat.vnum import mob_vnum, room_vnum, trig_vnum, zone_vnum
lazy from dbat.systems.aliases import Alias

if TYPE_CHECKING:
    from dbat.dg.scripts import ScriptData, ScriptMemory
    from dbat.entities import Object, Room
    from dbat.entities.affect import Affect
    from dbat.structs import GameSession

__all__ = ["AbilityScores", "Character", "MobPrototype", "MobSpecials", "MobTemplate", "PlayerSpecials", "PlayerTimes"]


@dataclass(slots=True, eq=False)
class PlayerSpecials:
    """dbat/characters.hpp"""

    poofin: str = ""
    poofout: str = ""
    aliases: list[Alias] = field(default_factory=lambda: [])
    last_tell: int = 0
    host: str = ""
    wimp_level: int = 0
    freeze_level: int = 0
    invis_level: int = 0
    load_room: Location = NOWHERE
    skills: dict[Skill, SkillLevel] = field(default_factory=lambda: {})
    pref: PrefFlag = field(default_factory=lambda: PrefFlag(0))
    player_flags: PlayerFlag = field(default_factory=lambda: PlayerFlag(0))
    bad_pws: int = 0
    conditions: dict[Condition, int] = field(default_factory=lambda: {})  # through Character.condition()
    practice_points: int = 0
    comm_hist: dict[History, list[str]] = field(default_factory=lambda: {})
    olc_zone: zone_vnum | None = zone_vnum(0)
    speaking: int = 0
    color_choices: dict[int, str] = field(default_factory=lambda: {})  # those that aren't the default
    training: dict[Stat, int] = field(default_factory=lambda: {})  # through Character.training()
    carrying_uid: int | None = None
    carried_by_uid: int | None = None
    racial_pref: int = 0
    gauntlet: int = 0
    tlevel: int = 0
    ability_trains: int = 0
    feat_points: int = 0


@dataclass(slots=True, eq=False)
class PlayerTimes:
    """dbat/characters.hpp"""

    birth: int = 0
    created: int = 0
    maxage: int = 0
    logon: int = 0
    played: int = 0


@dataclass(slots=True, eq=False)
class AbilityScores:
    """dbat/characters.hpp"""

    str: int = 0
    intel: int = 0
    wis: int = 0
    dex: int = 0
    con: int = 0
    cha: int = 0


@dataclass(slots=True, eq=False)
class MobSpecials:
    """dbat/characters.hpp"""

    memory: IdList = field(default_factory=lambda: IdList())
    attack_type: int = 0
    default_pos: Position = Position.DEAD
    damnodice: int = 0
    damsizedice: int = 0


@dataclass(slots=True, eq=False)
class MobTemplate(
    Entity, AffectsTemplate, AppearanceTemplate, CombatTemplate, SkillsTemplate, StatusTemplate, VitalsTemplate
):
    """What a mob prototype and the mobs made from it share; a player has these fields too (dbat/characters.hpp)."""

    nr: mob_vnum | None = mob_vnum(0)
    name: str = ""
    short_descr: str = ""
    long_descr: str = ""
    description: str = ""
    size: Size | None = None  # none: its race's (get_size())
    sex: Sex = Sex.NEUTRAL
    race: Race = Race.HUMAN
    sensei: Sensei = Sensei.ROSHI
    weight: int = 0
    height: int = 0
    alignment: int = 0
    real_abils: AbilityScores = field(default_factory=lambda: AbilityScores())
    aff_abils: AbilityScores = field(default_factory=lambda: AbilityScores())
    mob_specials: MobSpecials = field(default_factory=lambda: MobSpecials())
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    position: Position = Position.DEAD
    mob_flags: MobFlag = field(default_factory=lambda: MobFlag(0))
    affected_by: AffFlag = field(default_factory=lambda: AffFlag(0))
    gold: int = 0
    level: int = 0
    exp: int = 0
    race_level: int = 0
    level_adj: int = 0
    basepl: int = 0
    baseki: int = 0
    basest: int = 0
    health: float = 0.0
    energy: float = 0.0
    stamina: float = 0.0
    armor: int = 0
    accuracy_mod: int = 0
    personality: int = 0
    # an E mob's MaxHit, MaxMana, MaxMoves and Affect lines set these on the prototype
    max_hit: int = 0
    max_mana: int = 0
    max_move: int = 0
    affected: list[Affect] = field(default_factory=lambda: [])

    def copy_template(self, frm: MobTemplate) -> None:
        """self's template fields given frm's by value; the rest of self as it was."""
        assign(self, frm, only=MobTemplate)


@dataclass(slots=True, eq=False)
class MobPrototype(MobTemplate):
    """A mob as the world files define it, which the game's mobs are made from (world.mob_prototypes; the C++'s
    mob_index entry folded in)."""

    number: int = 0  # how many mobs made from it are in the game
    func: object | None = None  # its special procedure

    @property
    def vnum(self) -> mob_vnum:
        return nn(self.nr)

    def spawn(self) -> Character:
        """A new mob made from this prototype, in the game (registered) but nowhere yet."""
        from dbat.entities.characters import spawn_mobile

        return spawn_mobile(self)


@dataclass(slots=True, eq=False)
class Character(
    MobTemplate,
    Affects,
    Appearance,
    Body,
    Carrying,
    Combat,
    Following,
    Forms,
    Lifecycle,
    Places,
    Senses,
    Skills,
    Status,
    Vitals,
    CharacterOwner,
):
    """A player or a mob in the game (dbat/characters.hpp)."""

    id: int = 0
    idnum: int = 0
    pfilepos: int = 0
    location: Location = NOWHERE  # change it with put_at()
    was_in_room: Location = NOWHERE  # where they were, while idling in the void
    wait: int = 0
    title: str = ""
    admlevel: AdminLevel = AdminLevel.MORTAL
    admflags: AdminFlag = field(default_factory=lambda: AdminFlag(0))
    hometown: Location = NOWHERE  # a mob's: where a zone reset put it
    time: PlayerTimes = field(default_factory=lambda: PlayerTimes())
    hairl: HairLength = HairLength.BALD
    hairs: HairStyle = HairStyle.NONE
    hairc: HairColor = HairColor.NONE
    skin: SkinColor = SkinColor.WHITE
    eye: EyeColor = EyeColor.BLUE
    distfea: DistinguishingFeature = DistinguishingFeature.EYE
    aura: AuraColor = AuraColor.WHITE
    feature: str = ""
    rdisplay: str = ""
    voice: str = ""
    player_specials: PlayerSpecials | None = None
    worn: dict[WearSlot, Object] = field(default_factory=lambda: {})  # through equipment
    carrying: IdList = field(default_factory=lambda: IdList())
    carry_weight: int = 0
    carry_items: int = 0
    desc: GameSession | None = None
    loguser: str = ""
    script: ScriptData | None = None
    memory: list[ScriptMemory] = field(default_factory=lambda: [])  # oldest first
    follower_ids: IdList = field(default_factory=lambda: IdList())
    master_uid: int | None = None
    master_id: int = 0
    fighting_uid: int | None = None
    timer: int = 0
    sits_uid: int | None = None
    blocks_uid: int | None = None
    blocked_uid: int | None = None
    absorbing_uid: int | None = None
    absorbby_uid: int | None = None
    defender_uid: int | None = None
    defending_uid: int | None = None
    poisonby_uid: int | None = None
    hold: Hold | None = None  # the hold they have someone in, or are in
    grappling_uid: int | None = None
    grappled_uid: int | None = None
    skill_slots: int = 0
    forgeting: Skill | None = None  # the skill being forgotten
    forgetcount: int = 0
    song: Song | None = None  # the one it's playing
    combatexpertise: int = 0
    bank_gold: int = 0
    lastint: int = 0
    upgrade: int = 0
    max_ki: int = 0
    life: float = 0.0
    suppression: int = 0
    charge: int = 0
    chargeto: int = 0
    barrier: int = 0
    boosts: int = 0
    altitude: int = 0
    spam: int = 0
    lastpl: int = 0
    news_read: dict[NewsBoard, int] = field(default_factory=lambda: {})  # through last_read()
    absorbs: int = 0
    ingestLearned: int = 0
    sleeptime: int = 0
    foodr: int = 0
    overf: bool = False
    tail_growth: int = 0
    rage_meter: int = 0
    fury: int = 0
    listenroom: Location = NOWHERE  # where they're eavesdropping
    eavesdir: Direction | None = Direction.NORTH
    arenawatch: int = 0
    drag_uid: int | None = None
    dragged_uid: int | None = None
    mindlink_uid: int | None = None
    lasthit: int = 0
    limbs: dict[Limb, int] = field(default_factory=lambda: {})  # through limb()
    bodyparts: BodyPart = field(default_factory=lambda: BodyPart(0))
    rewtime: int = 0
    genomes: list[Race] = field(default_factory=lambda: [])  # a bio-android's, of races.GENOMES
    mutations: list[Mutation] = field(default_factory=lambda: [])  # a mutant's
    rp: int = 0
    trp: int = 0
    rbank: int = 0
    combo: AttackKind | None = None  # the strike a combo asks for
    lastattack: AttackKind = AttackKind.PUNCH  # through last_blow and note_attack()
    burns: int = 0  # how often their fire shield has burned someone since, less what burned_back() counted off
    combhits: int = 0
    ping: int = 0
    buoys: dict[int, Location] = field(default_factory=lambda: {})  # through buoy(): by 1 to 3
    starphase: int = 0
    mimic: Race | None = None  # the race a hoshijin mimics
    ccpoints: int = 0
    negcount: int = 0
    bonuses: dict[BonusTrait, int] = field(default_factory=lambda: {})  # (1 for a good trait, 2 for a bad one)
    choice: int = 0
    cooldown: int = 0
    backstabcool: int = 0
    con_cooldown: int = 0
    con_sdcooldown: int = 0
    gooptime: int = 0
    death_type: DeathType = DeathType.NORMAL
    dcount: int = 0
    droom: Location = NOWHERE  # where they staked out to come back to life
    deathtime: int = 0
    moltexp: int = 0
    moltlevel: int = 0
    majinizer: int = 0
    majinize: int = 0
    speedboost: int = 0
    accuracy: int = 0
    transclass: int = 0
    bought_forms: set[int] = field(default_factory=lambda: set[int]())  # the tiers paid for
    kaioken: int = 0
    fishstate: FishState = FishState.NONE
    temp_prompt: str = ""
    combine: GroupAttack | None = None  # what they've readied
    linker: bool = False
    throws: int = 0
    lifeperc: int = 0
    mobcharge: int = 0
    preference: FightPreference | None = None
    aggtimer: int = 0
    blesslvl: int = 0
    lifebonus: int = 0
    asb: int = 0
    regen: int = 0
    original_uid: int | None = None
    clones: int = 0
    relax_count: int = 0

    # The entities it points at, by the ids above
    fighting = character_ref()
    sits = object_ref()
    mindlink = character_ref()
    drag = character_ref()
    dragged = character_ref()
    grappling = character_ref()
    grappled = character_ref()
    original = character_ref()
    defender = character_ref()
    defending = character_ref()
    blocks = character_ref()
    blocked = character_ref()
    absorbing = character_ref()
    absorbby = character_ref()
    master = character_ref()
    poisonby = character_ref()

    @property
    def gauntlet(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("gauntlet")
        return ps.gauntlet if ps is not None else 0

    @gauntlet.setter
    def gauntlet(self, v: int) -> None:
        ps = self.player_data("gauntlet")
        if ps is not None:
            ps.gauntlet = v

    @property
    def tlevel(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("tlevel")
        return ps.tlevel if ps is not None else 0

    @tlevel.setter
    def tlevel(self, v: int) -> None:
        ps = self.player_data("tlevel")
        if ps is not None:
            ps.tlevel = v

    @property
    def load_room(self) -> Location:
        """A player's; for an NPC, logged, and NOWHERE."""
        ps = self.player_data("load_room")
        return ps.load_room if ps is not None else NOWHERE

    @load_room.setter
    def load_room(self, v: Location) -> None:
        ps = self.player_data("load_room")
        if ps is not None:
            ps.load_room = v

    @property
    def practice_points(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("practice_points")
        return ps.practice_points if ps is not None else 0

    @practice_points.setter
    def practice_points(self, v: int) -> None:
        ps = self.player_data("practice_points")
        if ps is not None:
            ps.practice_points = v

    @property
    def ability_trains(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("ability_trains")
        return ps.ability_trains if ps is not None else 0

    @ability_trains.setter
    def ability_trains(self, v: int) -> None:
        ps = self.player_data("ability_trains")
        if ps is not None:
            ps.ability_trains = v

    @property
    def invis_level(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("invis_level")
        return ps.invis_level if ps is not None else 0

    @invis_level.setter
    def invis_level(self, v: int) -> None:
        ps = self.player_data("invis_level")
        if ps is not None:
            ps.invis_level = v

    @property
    def wimp_level(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("wimp_level")
        return ps.wimp_level if ps is not None else 0

    @wimp_level.setter
    def wimp_level(self, v: int) -> None:
        ps = self.player_data("wimp_level")
        if ps is not None:
            ps.wimp_level = v

    @property
    def freeze_level(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("freeze_level")
        return ps.freeze_level if ps is not None else 0

    @freeze_level.setter
    def freeze_level(self, v: int) -> None:
        ps = self.player_data("freeze_level")
        if ps is not None:
            ps.freeze_level = v

    @property
    def bad_pws(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("bad_pws")
        return ps.bad_pws if ps is not None else 0

    @bad_pws.setter
    def bad_pws(self, v: int) -> None:
        ps = self.player_data("bad_pws")
        if ps is not None:
            ps.bad_pws = v

    @property
    def poofin(self) -> str:
        """A player's; for an NPC, logged, and ""."""
        ps = self.player_data("poofin")
        return ps.poofin if ps is not None else ""

    @poofin.setter
    def poofin(self, v: str) -> None:
        ps = self.player_data("poofin")
        if ps is not None:
            ps.poofin = v

    @property
    def poofout(self) -> str:
        """A player's; for an NPC, logged, and ""."""
        ps = self.player_data("poofout")
        return ps.poofout if ps is not None else ""

    @poofout.setter
    def poofout(self, v: str) -> None:
        ps = self.player_data("poofout")
        if ps is not None:
            ps.poofout = v

    @property
    def olc_zone(self) -> zone_vnum | None:
        """A player's; for an NPC, logged, and zone_vnum(0)."""
        ps = self.player_data("olc_zone")
        return ps.olc_zone if ps is not None else zone_vnum(0)

    @olc_zone.setter
    def olc_zone(self, v: zone_vnum | None) -> None:
        ps = self.player_data("olc_zone")
        if ps is not None:
            ps.olc_zone = v

    @property
    def last_tell(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("last_tell")
        return ps.last_tell if ps is not None else 0

    @last_tell.setter
    def last_tell(self, v: int) -> None:
        ps = self.player_data("last_tell")
        if ps is not None:
            ps.last_tell = v

    @property
    def host(self) -> str:
        """A player's; for an NPC, logged, and ""."""
        ps = self.player_data("host")
        return ps.host if ps is not None else ""

    @host.setter
    def host(self, v: str) -> None:
        ps = self.player_data("host")
        if ps is not None:
            ps.host = v

    @property
    def feat_points(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("feat_points")
        return ps.feat_points if ps is not None else 0

    @feat_points.setter
    def feat_points(self, v: int) -> None:
        ps = self.player_data("feat_points")
        if ps is not None:
            ps.feat_points = v

    @property
    def in_room(self) -> room_vnum | None:
        """The number of its location's room (what is left of the old way: see tools/check-location.py)."""
        return self.location.vnum

    @in_room.setter
    def in_room(self, v: room_vnum | None) -> None:
        self.location = self.world.at(v)

    def put_at(self, where: Location) -> None:
        """Puts the character, who is nowhere, at a place (that isn't there: logged, and nothing is done)."""
        from dbat.entities.components import character_to_room

        character_to_room(self, where)

    @property
    def uid(self) -> int:
        """The number DG Scripts know it by (its id)."""
        return self.id

    @property
    def inventory(self) -> CarriedInventory:
        """What it carries (not what it wears)."""
        return CarriedInventory(self)

    @property
    def equipment(self) -> Equipment:
        """What it wears, by position."""
        return Equipment(self)

    @property
    def followers(self) -> Followers:
        """Who follows it."""
        return Followers(self)

    @property
    def room(self) -> Room | None:
        """The room it's in."""
        return self.location.room

    def leave(self) -> None:
        """Out of its room, and then in none (char_from_room())."""
        character_leave(self)

    @property
    def prototype(self) -> MobPrototype | None:
        """A mob's prototype, or None (for a player)."""
        return self.world.mob_prototypes.find(self.nr) if self.nr is not None else None

    def clear(self) -> None:
        """Every field's initial value, then nowhere, standing and of no size (clear_char())."""
        reset(self)
        self.location = NOWHERE
        self.pfilepos = -1
        self.nr = None
        self.was_in_room = NOWHERE
        self.position = Position.STANDING
        self.mob_specials.default_pos = Position.STANDING
        self.size = None

    def from_prototype(self, proto: MobTemplate) -> None:
        """self made what the C++'s `*mob = *proto` made it: the template's fields, and everything else a fresh
        character's, as a prototype's own were."""
        self.clear()
        self.copy_template(proto)
