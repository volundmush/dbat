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

from dbat.consts import POS_STANDING, SIZE_UNDEFINED, AdminFlag, AffFlag, BodyPart, MobFlag
from dbat.entities.entity import Entity
from dbat.races import Race
from dbat.registry import id_list
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import abil_data, mob_special_data, time_data
from dbat.util.asserts import nn
from dbat.value_semantics import assign, reset
from dbat.vnum import mob_vnum, room_vnum, trig_vnum

if TYPE_CHECKING:
    from dbat.entities import Object
    from dbat.structs import affected_type, descriptor_data, player_special_data, script_data, script_memory

__all__ = ["Character", "MobPrototype", "MobTemplate"]


@dataclass(slots=True, eq=False)
class MobTemplate(Entity):
    """What a mob prototype and the mobs made from it share; a player has these fields too (dbat/characters.hpp)."""

    nr: mob_vnum | None = mob_vnum(0)
    name: str = ""
    short_descr: str = ""
    long_descr: str = ""
    description: str = ""
    size: int = 0
    sex: int = 0
    race: Race = Race.HUMAN
    sensei: Sensei = Sensei.ROSHI
    weight: int = 0
    height: int = 0
    alignment: int = 0
    real_abils: abil_data = field(default_factory=lambda: abil_data())
    aff_abils: abil_data = field(default_factory=lambda: abil_data())
    mob_specials: mob_special_data = field(default_factory=lambda: mob_special_data())
    proto_script: list[trig_vnum] = field(default_factory=lambda: [])
    position: int = 0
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
class Character(MobTemplate):
    """A player or a mob in the game (dbat/characters.hpp)."""

    id: int = 0
    idnum: int = 0
    pfilepos: int = 0
    in_room: room_vnum | None = room_vnum(0)
    was_in_room: room_vnum | None = room_vnum(0)
    wait: int = 0
    title: str = ""
    admlevel: int = 0
    admflags: AdminFlag = field(default_factory=lambda: AdminFlag(0))
    hometown: room_vnum | None = room_vnum(0)
    time: time_data = field(default_factory=lambda: time_data())
    hairl: int = 0
    hairs: int = 0
    hairc: int = 0
    skin: int = 0
    eye: int = 0
    distfea: int = 0
    aura: int = 0
    feature: str = ""
    rdisplay: str = ""
    voice: str = ""
    player_specials: player_special_data | None = None
    equipment: list[Object | None] = field(default_factory=lambda: [None] * 23)
    carrying: id_list = field(default_factory=lambda: id_list())
    carry_weight: int = 0
    carry_items: int = 0
    desc: descriptor_data | None = None
    loguser: str = ""
    script: script_data | None = None
    memory: script_memory | None = None
    followers: id_list = field(default_factory=lambda: id_list())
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
    song: int = 0
    powerattack: int = 0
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
    eavesdir: int = 0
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
    bonuses: list[int] = field(default_factory=lambda: [0] * 52)
    choice: int = 0
    cooldown: int = 0
    backstabcool: int = 0
    con_cooldown: int = 0
    con_sdcooldown: int = 0
    gooptime: int = 0
    death_type: int = 0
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
    fishstate: int = 0
    temp_prompt: str = ""
    combine: int = 0
    linker: bool = False
    throws: int = 0
    lifeperc: int = 0
    mobcharge: int = 0
    preference: int = 0
    aggtimer: int = 0
    blesslvl: int = 0
    lifebonus: int = 0
    asb: int = 0
    regen: int = 0
    original_uid: int = 0
    clones: int = 0
    relax_count: int = 0

    @property
    def uid(self) -> int:
        """The number DG Scripts know it by (its id)."""
        return self.id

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
        self.position = POS_STANDING
        self.mob_specials.default_pos = POS_STANDING
        self.size = SIZE_UNDEFINED

    def from_prototype(self, proto: MobTemplate) -> None:
        """self made what the C++'s `*mob = *proto` made it: the template's fields, and everything else a fresh
        character's, as a prototype's own were."""
        self.clear()
        self.copy_template(proto)
