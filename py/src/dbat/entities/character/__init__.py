"""Characters, as libs/dbat/include/dbat/characters.hpp's char_data, split in three (PYTHON_PORT.md §8.8):

  MobTemplate   what a mob file stores and medit edits: the part a mob prototype and its copies share
  MobPrototype  a mob template the world loaded, by vnum, with what the C++ kept in its index (count, special)
  Character     a player or a mob in the game: a template's fields (a player's too), and all the rest

The C++ used char_data for all of these, and copied a whole prototype into each new mob; the other fields a
prototype had were always a fresh character's (clear_char()'s), which is what from_prototype() gives them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from dbat.consts import (
    AdminFlag,
    AdminLevel,
    AffFlag,
    AuraColor,
    BodyPart,
    BonusTrait,
    DeathType,
    Direction,
    DistinguishingFeature,
    EyeColor,
    FightPreference,
    FishState,
    HairColor,
    HairLength,
    HairStyle,
    MobFlag,
    Position,
    Sex,
    Size,
    SkinColor,
    Song,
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
from dbat.entities.character.skills import Skills, SkillsTemplate
from dbat.entities.character.status import Status, StatusTemplate
from dbat.entities.character.vitals import Vitals, VitalsTemplate
from dbat.entities.components import CarriedInventory, Equipment, Followers, character_leave
from dbat.entities.entity import Entity
from dbat.races import Race
from dbat.registry import id_list
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import abil_data, mob_special_data, time_data
from dbat.util.asserts import nn
from dbat.value_semantics import assign, reset
from dbat.vnum import mob_vnum, room_vnum, trig_vnum, zone_vnum

if TYPE_CHECKING:
    from dbat.entities import Object, Room
    from dbat.structs import affected_type, descriptor_data, player_special_data, script_data, script_memory

__all__ = ["Character", "MobPrototype", "MobTemplate"]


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
    real_abils: abil_data = field(default_factory=lambda: abil_data())
    aff_abils: abil_data = field(default_factory=lambda: abil_data())
    mob_specials: mob_special_data = field(default_factory=lambda: mob_special_data())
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
    affected: list[affected_type] = field(default_factory=lambda: [])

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
    in_room: room_vnum | None = room_vnum(0)
    was_in_room: room_vnum | None = room_vnum(0)
    wait: int = 0
    title: str = ""
    admlevel: AdminLevel = AdminLevel.MORTAL
    admflags: AdminFlag = field(default_factory=lambda: AdminFlag(0))
    hometown: room_vnum | None = room_vnum(0)
    time: time_data = field(default_factory=lambda: time_data())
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
    player_specials: player_special_data | None = None
    worn: list[Object | None] = field(default_factory=lambda: [None] * len(WearSlot))
    carrying: id_list = field(default_factory=lambda: id_list())
    carry_weight: int = 0
    carry_items: int = 0
    desc: descriptor_data | None = None
    loguser: str = ""
    script: script_data | None = None
    memory: list[script_memory] = field(default_factory=lambda: [])  # oldest first
    follower_ids: id_list = field(default_factory=lambda: id_list())
    master_uid: int = 0
    master_id: int = 0
    fighting_uid: int = 0
    timer: int = 0
    sits_uid: int = 0
    blocks_uid: int = 0
    blocked_uid: int = 0
    absorbing_uid: int = 0
    absorbby_uid: int = 0
    defender_uid: int = 0
    defending_uid: int = 0
    poisonby_uid: int = 0
    grap: int = 0
    grappling_uid: int = 0
    grappled_uid: int = 0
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
    lboard: list[int] = field(default_factory=lambda: [0] * 5)
    absorbs: int = 0
    ingestLearned: int = 0
    sleeptime: int = 0
    foodr: int = 0
    overf: bool = False
    tail_growth: int = 0
    rage_meter: int = 0
    fury: int = 0
    listenroom: room_vnum | None = room_vnum(0)
    eavesdir: Direction | None = Direction.NORTH
    arenawatch: int = 0
    drag_uid: int = 0
    dragged_uid: int = 0
    mindlink_uid: int = 0
    lasthit: int = 0
    limbs: list[int] = field(default_factory=lambda: [0] * 4)
    limb_condition: list[int] = field(default_factory=lambda: [0] * 4)
    bodyparts: BodyPart = field(default_factory=lambda: BodyPart(0))
    rewtime: int = 0
    genome: list[int] = field(default_factory=lambda: [0] * 2)
    rp: int = 0
    trp: int = 0
    rbank: int = 0
    combo: int = 0
    lastattack: int = 0
    combhits: int = 0
    ping: int = 0
    radar1: room_vnum | None = room_vnum(0)
    radar2: room_vnum | None = room_vnum(0)
    radar3: room_vnum | None = room_vnum(0)
    starphase: int = 0
    mimic: Race | None = None  # the race a hoshijin mimics
    ccpoints: int = 0
    negcount: int = 0
    bonuses: list[int] = field(default_factory=lambda: [0] * len(BonusTrait))  # (a count: 1 a good trait, 2 a bad one)
    choice: int = 0
    cooldown: int = 0
    backstabcool: int = 0
    con_cooldown: int = 0
    con_sdcooldown: int = 0
    gooptime: int = 0
    death_type: DeathType = DeathType.NORMAL
    dcount: int = 0
    droom: room_vnum | None = room_vnum(0)
    deathtime: int = 0
    moltexp: int = 0
    moltlevel: int = 0
    majinizer: int = 0
    majinize: int = 0
    speedboost: int = 0
    armor_last: int = 0
    accuracy: int = 0
    transclass: int = 0
    transcost: list[int] = field(default_factory=lambda: [0] * 6)
    kaioken: int = 0
    fishstate: FishState = FishState.NONE
    temp_prompt: str = ""
    combine: int = 0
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
    original_uid: int = 0
    clones: int = 0
    relax_count: int = 0

    @property
    def fighting(self) -> Character | None:
        """By id (fighting_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.fighting_uid) if self.fighting_uid else None

    @fighting.setter
    def fighting(self, v: Character | None) -> None:
        self.fighting_uid = v.id if v is not None else 0

    @property
    def sits(self) -> Object | None:
        """By id (sits_uid): None if it's 0 or names no object now."""
        return self.world.objects.find(self.sits_uid) if self.sits_uid else None

    @sits.setter
    def sits(self, v: Object | None) -> None:
        self.sits_uid = v.id if v is not None else 0

    @property
    def mindlink(self) -> Character | None:
        """By id (mindlink_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.mindlink_uid) if self.mindlink_uid else None

    @mindlink.setter
    def mindlink(self, v: Character | None) -> None:
        self.mindlink_uid = v.id if v is not None else 0

    @property
    def drag(self) -> Character | None:
        """By id (drag_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.drag_uid) if self.drag_uid else None

    @drag.setter
    def drag(self, v: Character | None) -> None:
        self.drag_uid = v.id if v is not None else 0

    @property
    def dragged(self) -> Character | None:
        """By id (dragged_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.dragged_uid) if self.dragged_uid else None

    @dragged.setter
    def dragged(self, v: Character | None) -> None:
        self.dragged_uid = v.id if v is not None else 0

    @property
    def grappling(self) -> Character | None:
        """By id (grappling_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.grappling_uid) if self.grappling_uid else None

    @grappling.setter
    def grappling(self, v: Character | None) -> None:
        self.grappling_uid = v.id if v is not None else 0

    @property
    def grappled(self) -> Character | None:
        """By id (grappled_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.grappled_uid) if self.grappled_uid else None

    @grappled.setter
    def grappled(self, v: Character | None) -> None:
        self.grappled_uid = v.id if v is not None else 0

    @property
    def original(self) -> Character | None:
        """By id (original_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.original_uid) if self.original_uid else None

    @original.setter
    def original(self, v: Character | None) -> None:
        self.original_uid = v.id if v is not None else 0

    @property
    def defender(self) -> Character | None:
        """By id (defender_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.defender_uid) if self.defender_uid else None

    @defender.setter
    def defender(self, v: Character | None) -> None:
        self.defender_uid = v.id if v is not None else 0

    @property
    def defending(self) -> Character | None:
        """By id (defending_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.defending_uid) if self.defending_uid else None

    @defending.setter
    def defending(self, v: Character | None) -> None:
        self.defending_uid = v.id if v is not None else 0

    @property
    def blocks(self) -> Character | None:
        """By id (blocks_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.blocks_uid) if self.blocks_uid else None

    @blocks.setter
    def blocks(self, v: Character | None) -> None:
        self.blocks_uid = v.id if v is not None else 0

    @property
    def blocked(self) -> Character | None:
        """By id (blocked_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.blocked_uid) if self.blocked_uid else None

    @blocked.setter
    def blocked(self, v: Character | None) -> None:
        self.blocked_uid = v.id if v is not None else 0

    @property
    def absorbing(self) -> Character | None:
        """By id (absorbing_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.absorbing_uid) if self.absorbing_uid else None

    @absorbing.setter
    def absorbing(self, v: Character | None) -> None:
        self.absorbing_uid = v.id if v is not None else 0

    @property
    def absorbby(self) -> Character | None:
        """By id (absorbby_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.absorbby_uid) if self.absorbby_uid else None

    @absorbby.setter
    def absorbby(self, v: Character | None) -> None:
        self.absorbby_uid = v.id if v is not None else 0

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
    def load_room(self) -> room_vnum | None:
        """A player's; for an NPC, logged, and room_vnum(0)."""
        ps = self.player_data("load_room")
        return ps.load_room if ps is not None else room_vnum(0)

    @load_room.setter
    def load_room(self, v: room_vnum | None) -> None:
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
    def trainstr(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("trainstr")
        return ps.trainstr if ps is not None else 0

    @trainstr.setter
    def trainstr(self, v: int) -> None:
        ps = self.player_data("trainstr")
        if ps is not None:
            ps.trainstr = v

    @property
    def trainint(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("trainint")
        return ps.trainint if ps is not None else 0

    @trainint.setter
    def trainint(self, v: int) -> None:
        ps = self.player_data("trainint")
        if ps is not None:
            ps.trainint = v

    @property
    def traincon(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("traincon")
        return ps.traincon if ps is not None else 0

    @traincon.setter
    def traincon(self, v: int) -> None:
        ps = self.player_data("traincon")
        if ps is not None:
            ps.traincon = v

    @property
    def trainwis(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("trainwis")
        return ps.trainwis if ps is not None else 0

    @trainwis.setter
    def trainwis(self, v: int) -> None:
        ps = self.player_data("trainwis")
        if ps is not None:
            ps.trainwis = v

    @property
    def trainagl(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("trainagl")
        return ps.trainagl if ps is not None else 0

    @trainagl.setter
    def trainagl(self, v: int) -> None:
        ps = self.player_data("trainagl")
        if ps is not None:
            ps.trainagl = v

    @property
    def trainspd(self) -> int:
        """A player's; for an NPC, logged, and 0."""
        ps = self.player_data("trainspd")
        return ps.trainspd if ps is not None else 0

    @trainspd.setter
    def trainspd(self, v: int) -> None:
        ps = self.player_data("trainspd")
        if ps is not None:
            ps.trainspd = v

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
    def master(self) -> Character | None:
        """By id (master_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.master_uid) if self.master_uid else None

    @master.setter
    def master(self, v: Character | None) -> None:
        self.master_uid = v.id if v is not None else 0

    @property
    def poisonby(self) -> Character | None:
        """By id (poisonby_uid): None if it's 0 or names no character now."""
        return self.world.characters.find(self.poisonby_uid) if self.poisonby_uid else None

    @poisonby.setter
    def poisonby(self, v: Character | None) -> None:
        self.poisonby_uid = v.id if v is not None else 0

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
        return self.world.rooms.find(self.in_room) if self.in_room is not None else None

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
        self.in_room = None
        self.pfilepos = -1
        self.nr = None
        self.was_in_room = None
        self.position = Position.STANDING
        self.mob_specials.default_pos = Position.STANDING
        self.size = None

    def from_prototype(self, proto: MobTemplate) -> None:
        """self made what the C++'s `*mob = *proto` made it: the template's fields, and everything else a fresh
        character's, as a prototype's own were."""
        self.clear()
        self.copy_template(proto)
