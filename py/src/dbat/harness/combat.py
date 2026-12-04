"""Fights made at random, each from its own seed, and compared with the reference (PYTHON_PORT.md §8.3):

    python -m dbat.harness.combat [DIR] [--record] [ONLY]

The techniques suite tries every attack in a plain setting; these put fighters in every state there is (races, forms,
traits, wounds, gear, groups, holds, sparring, terrain), type attacks, and let rounds, balls in flight and mobs go on.
They use only commands, beats of the heartbeat and what a character is, so that how combat works inside can change. A
case is a theme and a number: the number seeds both the choices made here (a generator of its own) and the game's.

A case's record has what each player saw, the generator's state (so that any roll more or less shows), their saved
files as hashes, and what every fighter and thing there has become."""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable
from random import Random
from typing import Any

from dbat.combat.kinds import GroupAttack, Hold
from dbat.consts import (
    VAL_ALL_HEALTH,
    VAL_ALL_MATERIAL,
    VAL_WEAPON_DAMTYPE,
    AdminLevel,
    AffFlag,
    AttackType,
    BonusTrait,
    Condition,
    Direction,
    ExtraFlag,
    FightPreference,
    ItemType,
    Limb,
    Material,
    MobFlag,
    Mutation,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sector,
    Song,
    WearFlag,
    WearSlot,
)
from dbat.entities import Character, Object
from dbat.entities.field_paths import setter
from dbat.entities.flags import set_flag
from dbat.entities.room_utils import room_of, room_set_dmg, room_set_gravity
from dbat.harness import scene_kit as kit
from dbat.harness import th
from dbat.harness.cases import Tally, fork_case, read_transcripts
from dbat.races import GENOMES, Race
from dbat.senseis import Sensei
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.class_ import level_exp
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = ["THEMES", "main", "run_shard"]

TRANSCRIPT_TIME = 1800000000
ARENA = room_vnum(301)
BEAT = 20  # pulses: the rounds' and the balls' beats both fall on these

STRIKES = {
    "punch": Skill.PUNCH, "kick": Skill.KICK, "elbow": Skill.ELBOW, "knee": Skill.KNEE, "uppercut": Skill.UPPERCUT,
    "roundhouse": Skill.ROUNDHOUSE, "slam": Skill.SLAM, "heeldrop": Skill.HEELDROP, "headbutt": Skill.HEADBUTT,
    "bash": Skill.BASH, "tailwhip": Skill.TAILWHIP,
}  # fmt: skip
KI = {
    "kiball": Skill.KIBALL, "kiblast": Skill.KIBLAST, "beam": Skill.BEAM, "shogekiha": Skill.SHOGEKIHA,
    "tsuihidan": Skill.TSUIHIDAN, "renzokou": Skill.RENZOKOU_ENERGY_DAN, "kamehameha": Skill.KAMEHAMEHA,
    "masenko": Skill.MASENKO, "dodonpa": Skill.DODONPA, "galikgun": Skill.GALIK_GUN, "deathbeam": Skill.DEATHBEAM,
    "eraser": Skill.ERASER_CANNON, "twinslash": Skill.TWIN_SLASH, "psychic": Skill.PSYCHIC_BLAST,
    "honoo": Skill.HONOO, "dualbeam": Skill.DUAL_BEAM, "rogafufuken": Skill.ROGAFUFUKEN, "bigbang": Skill.BIG_BANG,
    "finalflash": Skill.FINAL_FLASH, "crusher": Skill.CRUSHER_BALL, "darkness": Skill.DARKNESS_DRAGON_SLASH,
    "barrage": Skill.PSYCHIC_BARRAGE, "hellflash": Skill.HELL_FLASH, "scatter": Skill.SCATTER_SHOT,
    "balefire": Skill.BALEFIRE, "kienzan": Skill.KIENZAN, "tribeam": Skill.TRIBEAM, "sbc": Skill.SPECIAL_BEAM_CANNON,
    "deathball": Skill.DEATHBALL, "spiritball": Skill.SPIRIT_BALL, "phoenix": Skill.PHOENIX_SLASH,
    "kousengan": Skill.KOUSENGAN, "zen": Skill.ZEN_BLADE_STRIKE, "sunder": Skill.SUNDERING_FORCE,
    "malice": Skill.MALICE_BREAKER, "seishou": Skill.SEISHOU_ENKO, "waterrazor": Skill.WATER_RAZOR,
    "waterspikes": Skill.WATER_SPIKES, "koteiru": Skill.KOTEIRU_BAKUHA, "hspiral": Skill.HELL_SPIRAL,
    "starbreaker": Skill.STAR_BREAKER, "blessedhammer": Skill.BLESSED_HAMMER, "light": Skill.LIGHT_GRENADE,
}  # fmt: skip
AREAS = {"bakuhatsuha": Skill.BAKUHATSUHA, "hellspear": Skill.HELL_SPEAR_BLAST, "kakusanha": Skill.KAKUSANHA,
         "nova": Skill.STARNOVA}  # fmt: skip
BALLS = {"genkidama": Skill.GENKI_DAMA, "genocide": Skill.GENOCIDE}
FOLLOWERS = ("spiritball", "tsuihidan", "kienzan")  # what a dodge sends round again
SPIRAL = {"spiral": Skill.SPIRAL_COMET}
SPECIALS = {**AREAS, **BALLS, **SPIRAL}

# What everyone in a case may know of, at these levels
LEVELS = (0, 10, 25, 35, 45, 50, 60, 65, 75, 80, 90, 100, 100, 101, 103)
DEFENCES = (Skill.PARRY, Skill.BLOCK, Skill.DODGE)
KNOWN = (
    *DEFENCES, Skill.FIGHTING_ARTS, Skill.FOCUS, Skill.INFUSE, Skill.HASSHUKEN, Skill.SURVIVAL, Skill.ROLL,
    Skill.HANDLING, Skill.BARRIER, Skill.AQUA_BARRIER, Skill.FIRESHIELD, Skill.NANITE_ARMOR, Skill.ABSORB,
    Skill.CONCENTRATION,
    Skill.BALANCE, Skill.DUAL_WIELD, Skill.TWOHAND, Skill.SWORD, Skill.DAGGER, Skill.CLUB, Skill.SPEAR, Skill.GUN,
    Skill.BRAWL, Skill.THROW, Skill.TELEPATHY, Skill.INSTANT_TRANSMISSION, Skill.GRAPPLE, Skill.SPOT,
    Skill.HIDE, Skill.MOVE_SILENTLY, Skill.SENSE, Skill.ZANZOKEN, Skill.TOUGH_SKIN, Skill.KAIOKEN, Skill.DISGUISE,
    Skill.DARK_METAMORPHOSIS, Skill.REGENERATE, Skill.SELF_DESTRUCT, Skill.ESCAPE, Skill.SLEIGHT_OF_HAND,
)  # fmt: skip
AFFECTS = (
    AffFlag.SANCTUARY, AffFlag.ZANZOKEN, AffFlag.KNOCKED, AffFlag.MIGHT, AffFlag.FLEX, AffFlag.GENIUS, AffFlag.BLESS,
    AffFlag.CURSE, AffFlag.BURNED, AffFlag.MBREAK, AffFlag.HASS, AffFlag.INFUSE, AffFlag.ENLIGHTEN, AffFlag.FROZEN,
    AffFlag.FIRESHIELD, AffFlag.ENSNARED, AffFlag.HAYASA, AffFlag.PURSUIT, AffFlag.POSITION, AffFlag.SHOCKED,
    AffFlag.METAMORPH, AffFlag.HEALGLOW, AffFlag.EARMOR, AffFlag.WUNJO, AffFlag.POTENT, AffFlag.ASHED, AffFlag.PUKED,
    AffFlag.LIQUEFIED, AffFlag.SHELL, AffFlag.SPIRITCONTROL, AffFlag.KYODAIKA, AffFlag.STONESKIN, AffFlag.SLEEP,
    AffFlag.POISON, AffFlag.BLIND, AffFlag.FLYING, AffFlag.HIDE, AffFlag.SNEAK, AffFlag.PARALYZE, AffFlag.SPIRIT,
    AffFlag.STUNNED, AffFlag.INVISIBLE, AffFlag.PARA, AffFlag.CHARM, AffFlag.SHADOW_STITCH,
)  # fmt: skip
PLAYER_FLAGS = (
    PlayerFlag.STAIL, PlayerFlag.TAIL, PlayerFlag.SPAR, PlayerFlag.TRANS1, PlayerFlag.TRANS2, PlayerFlag.TRANS3,
    PlayerFlag.TRANS4, PlayerFlag.TRANS5, PlayerFlag.TRANS6, PlayerFlag.ABSORB, PlayerFlag.REPAIR, PlayerFlag.SENSEM,
    PlayerFlag.IMMORTAL, PlayerFlag.DISGUISED, PlayerFlag.BANDAGED, PlayerFlag.FURY, PlayerFlag.OOZARU,
    PlayerFlag.THANDW, PlayerFlag.SPIRAL, PlayerFlag.GOOP, PlayerFlag.LSSJ, PlayerFlag.CRARM, PlayerFlag.CLARM,
    PlayerFlag.CRLEG, PlayerFlag.CLLEG, PlayerFlag.FPSSJ, PlayerFlag.MULTIHIT, PlayerFlag.AURALIGHT, PlayerFlag.PR,
    PlayerFlag.CHARGE, PlayerFlag.POWERUP, PlayerFlag.HEALT,
)  # fmt: skip
PREFS = (PrefFlag.NODEC, PrefFlag.AUTOLOOT, PrefFlag.AUTOGOLD, PrefFlag.AUTOSPLIT, PrefFlag.CARVE, PrefFlag.INSTRUCT,
         PrefFlag.NOPARRY, PrefFlag.ARENAWATCH, PrefFlag.AUTOASSIST, PrefFlag.NOMUSIC)  # fmt: skip
MOB_FLAGS = (MobFlag.AGGRESSIVE, MobFlag.SENTINEL, MobFlag.WIMPY, MobFlag.MEMORY, MobFlag.HELPER, MobFlag.SPAR,
             MobFlag.DUMMY, MobFlag.ABSORB, MobFlag.REPAIR, MobFlag.KNOWKAIO, MobFlag.POWERUP, MobFlag.HUSK,
             MobFlag.NOKILL, MobFlag.AGGR_EVIL, MobFlag.AGGR_GOOD, MobFlag.AGGR_NEUTRAL, MobFlag.AWARE)  # fmt: skip
ROOM_FLAGS = (RoomFlag.SPACE, RoomFlag.PEACEFUL, RoomFlag.WORKOUT, RoomFlag.HBTC, RoomFlag.RHELL, RoomFlag.AL,
              RoomFlag.EARTH, RoomFlag.NAMEK, RoomFlag.PAST, RoomFlag.AURA, RoomFlag.DARK)  # fmt: skip
SENSEIS = [s for s in (Sensei.by_id(n) for n in range(32)) if s is not None]
WEAPON_KINDS = (AttackType.SLASH, AttackType.PIERCE, AttackType.CRUSH, AttackType.STAB, AttackType.BLAST,
                AttackType.POUND)  # fmt: skip
WEAPON_LEVELS = (ExtraFlag.WEAPLVL1, ExtraFlag.WEAPLVL2, ExtraFlag.WEAPLVL3, ExtraFlag.WEAPLVL4, ExtraFlag.WEAPLVL5)
SCOUTERS = (ExtraFlag.BSCOUTER, ExtraFlag.MSCOUTER, ExtraFlag.ASCOUTER, ExtraFlag.USCOUTER)
MATERIALS = (
    Material.STEEL, Material.LEATHER, Material.COTTON, Material.SILK, Material.IRON,
    Material.STONE, Material.DIAMOND, Material.MITHRIL, Material.WOOD, Material.GLASS,
    Material.COPPER, Material.CRYSTAL, Material.ENERGY,
)  # fmt: skip
NUMBERS = (0, 1, 5, 8, 9, 15, 20, 29, 30, 49, 50, 55, 65, 75, 89, 95, 99, 100)  # levels of a character


class Fight:
    """One case: its choices, and those in it."""

    def __init__(self, driver: Driver, rng: Random, n: int) -> None:
        self.n = n
        self.g: GameWorld = driver.g
        self.r = rng
        self.att, self.vict, self.helper, self.watcher = driver.players
        self.players = driver.players
        self.mobs: list[Character] = []
        self.told: dict[str, int] = {}  # how much of each player's output has been looked at

    def chance(self, p: float) -> bool:
        return self.r.random() < p

    # ---- who they are ----

    def abilities(self, ch: Character) -> None:
        for name in ("str", "dex", "con", "intel", "wis", "cha"):
            setter(f"real_abils.{name}")(ch, self.r.randint(5, 100))
        ch.affect_total()

    def stature(self, ch: Character, power: int | None = None) -> None:
        """How strong ch is."""
        r = self.r
        power = power if power is not None else r.choice((50, 2000, 30000, 500000, 20000000, 900000000, 70000000000))
        ch.gain_base_power_level(power, False)
        ch.gain_base_ki(int(power * r.choice((0.5, 1, 2))), False)
        ch.gain_base_stamina(int(power * r.choice((0.5, 1, 2))), False)

    def player(self, ch: Character, power: int | None = None) -> None:
        """A player made into someone else."""
        r = self.r
        ch.race = r.choice(Race.all())
        ch.sensei = r.choice(SENSEIS)
        ch.level = r.choice(NUMBERS[4:]) if self.chance(0.9) else r.choice(NUMBERS)
        ch.exp = r.choice((0, 1000, 5000000))
        ch.gold = r.choice((0, 1, 100, 100000))
        ch.alignment = r.choice((-1000, -100, 0, 100, 1000))
        ch.practice_points = r.choice((0, 5, 60, 500))
        ch.skill_slots = r.choice((10, 60))
        ch.preference = r.choice((None, None, *FightPreference))
        if ch.race is Race.BIO:
            for race in r.sample(GENOMES, 2):
                ch.add_genome(race)
        if ch.race is Race.MUTANT:
            for mutation in r.sample(list(Mutation), 2):
                ch.add_mutation(mutation)
        for trait in r.sample(list(BonusTrait), r.choice((0, 1, 3, 8))):
            ch.set_bonus(trait, 1)
        self.abilities(ch)
        self.stature(ch, power)
        for skill in r.sample(KNOWN, r.choice((4, 12, len(KNOWN)))):
            ch.set_skill_base(skill, r.choice(LEVELS))
        for skill in (*STRIKES.values(), *KI.values(), *SPECIALS.values()):
            if self.chance(0.7):
                ch.set_skill_base(skill, r.choice(LEVELS[2:]))
                ch.set_skill_perfection(skill, r.choice((0, 0, 1, 2, 3)))
        for flag in r.sample(PREFS, r.choice((0, 1, 4))):
            set_flag(ch, flag, True)
        self.state(ch, PLAYER_FLAGS)
        ch.restore_vitals(False)
        self.wounds(ch)

    def state(self, ch: Character, flags: tuple[Any, ...]) -> None:
        r = self.r
        for flag in r.sample(flags, r.choice((0, 1, 1, 2, 5))):
            set_flag(ch, flag, True)
        # (what stops a fight before it starts is left to the few)
        stops = (AffFlag.PARALYZE, AffFlag.SPIRIT, AffFlag.SLEEP, AffFlag.FROZEN, AffFlag.PARA, AffFlag.STUNNED)
        for flag in r.sample(AFFECTS, r.choice((0, 1, 2, 5))):
            if flag not in stops or self.chance(0.1):
                set_flag(ch, flag, True)
        if self.chance(0.1):
            ch.assign_affect(AffFlag.WITHER, None, 5, 0, 0, 0, 0, 0, 0)
        if self.chance(0.1):
            ch.assign_affect(AffFlag.ECHAINS, None, 5, 0, 0, 0, 0, 0, 0)
        if self.chance(0.2):
            ch.barrier = r.choice((1, 100, 100000, 10**9))
            set_flag(ch, AffFlag.SANCTUARY, True)
        if self.chance(0.15):
            ch.kaioken = r.choice((1, 10, 20))
        if self.chance(0.2):
            ch.fury = r.choice((1, 50, 99, 100))
        if self.chance(0.15):
            ch.lifeperc = r.choice((1, 50, 99))
        if self.chance(0.15):
            ch.altitude = r.choice((1, 2))
            set_flag(ch, AffFlag.FLYING, True)
        if self.chance(0.15):
            ch.speedboost = r.choice((1000, 1000000))
        if self.chance(0.15):
            ch.position = r.choice((Position.SITTING, Position.RESTING, Position.SLEEPING, Position.STANDING))
        if self.chance(0.1):
            ch.con_cooldown = 5
        if self.chance(0.3):
            ch.armor = r.choice((100, 5000, 100000))
        if self.chance(0.1):
            ch.rage_meter = r.choice((998, 999, 1500))
        if self.chance(0.1) and not ch.is_npc():
            ch.set_condition(Condition.DRUNK, r.choice((5, 20)))
        if self.chance(0.1):
            ch.gooptime = r.choice((1, 60))
        if self.chance(0.05):
            ch.song = r.choice(list(Song))
        if self.chance(0.1):
            ch.starphase = r.choice((1, 2))
        if self.chance(0.1):
            ch.combatexpertise = r.choice((5, 100))
        if self.chance(0.05):
            ch.altitude = r.choice((-1, 3))
        if self.chance(0.1):
            ch.energy = 0.005  # (just what infusing costs)

    def wounds(self, ch: Character) -> None:
        r = self.r
        if self.chance(0.4):
            for limb in Limb:
                ch.set_limb(limb, r.choice((100, 100, 49, 20, 0, -1)))
        if self.chance(0.4):
            ch.set_current_health(max(1, int(ch.maximum_health() * r.choice((0.01, 0.05, 0.2, 0.5, 0.9)))))
        if self.chance(0.2):
            ch.lose_ki(int(ch.maximum_ki() * r.choice((0.5, 0.97, 1))), 0)
        if self.chance(0.2):
            ch.lose_stamina(int(ch.maximum_stamina() * r.choice((0.5, 0.99, 1))), 0)
        ch.charge = int(ch.maximum_ki() * r.choice((0, 0.02, 0.2, 0.5, 1, 1)))

    def mob(self, vnum: int | None = None, power: int | None = None) -> Character:
        from dbat.entities.characters import read_mobile
        from dbat.entities.relocate import char_to_room

        r = self.r
        ch = read_mobile(self.g, mob_vnum(vnum if vnum is not None else r.choice((310, 311, 312, 320))))
        assert ch is not None
        if vnum is None and self.chance(0.15):
            self.renumber(ch, r.choice((25, 81, 83, 87, 17917)))
        char_to_room(self.g, ch, ARENA)
        ch.script = None
        ch.race = r.choice(Race.all())
        ch.sensei = r.choice(SENSEIS)
        ch.level = r.choice(NUMBERS[1:])
        ch.exp = r.choice((0, 1000, 5000000))
        ch.alignment = r.choice((-1000, 0, 1000))
        self.abilities(ch)
        self.stature(ch, power)
        for flag in r.sample(MOB_FLAGS, r.choice((0, 1, 1, 3))):
            set_flag(ch, flag, True)
        if self.chance(0.9):
            set_flag(ch, MobFlag.NOKILL, False)
        for limb_flag in (MobFlag.RARM, MobFlag.LARM, MobFlag.RLEG, MobFlag.LLEG):
            set_flag(ch, limb_flag, self.chance(0.8))
        self.state(ch, AFFECTS[:30])
        ch.restore_vitals(False)
        self.wounds(ch)
        if self.chance(0.3):
            ch.mobcharge = r.choice((1, 5, 6, 7))
        if self.chance(0.2):
            ch.cooldown = r.choice((1, 4))
        self.mobs.append(ch)
        return ch

    def renumber(self, ch: Character, vnum: int) -> None:
        """A mob made the shadow dragon, clone or the like of this vnum, which the fixture lacks."""
        g = self.g
        proto = g.mob_prototypes.find(mob_vnum(vnum))
        if proto is None:
            proto = g.mob_prototypes.emplace(mob_vnum(vnum))
            proto.nr = mob_vnum(vnum)
        proto.number += 1
        old = g.mob_prototypes.find(ch.nr) if ch.nr is not None else None
        if old is not None:
            old.number -= 1
        ch.nr = mob_vnum(vnum)
        if 81 <= vnum <= 87:
            setattr(g, f"SHADOW_DRAGON{vnum - 80}", ARENA)
            ch.race = Race.DRAGON
        if vnum == 25:
            ch.original = self.att
            self.att.clones = 1

    # ---- what they have, and where they are ----

    def weapon(self, ch: Character, slot: WearSlot = WearSlot.WIELD) -> Object:
        r = self.r
        obj = kit.wield(self.g, ch, r.choice(WEAPON_KINDS).number(), slot)
        obj.value[VAL_ALL_MATERIAL] = r.choice(MATERIALS).id
        obj.value[VAL_ALL_HEALTH] = r.choice((1, 5, 40, 100))
        obj.weight = r.choice((1, 5, 30))
        if self.chance(0.6):
            set_flag(obj, r.choice(WEAPON_LEVELS), True)
        for skill in (Skill.SWORD, Skill.DAGGER, Skill.CLUB, Skill.SPEAR, Skill.GUN, Skill.BRAWL, Skill.DUAL_WIELD):
            ch.set_skill_base(skill, r.choice(LEVELS))
        return obj

    def gear(self, ch: Character) -> None:
        r = self.r
        if self.chance(0.35):
            self.weapon(ch)
            if self.chance(0.5):
                self.weapon(ch, WearSlot.OFFHAND)
        for slot in r.sample(
            (WearSlot.HEAD, WearSlot.BODY, WearSlot.ARMS, WearSlot.LEGS, WearSlot.HANDS, WearSlot.FEET, WearSlot.EYE,
             WearSlot.ABOUT), r.choice((0, 1, 4)),
        ):  # fmt: skip
            if ch.equipment[slot] is not None:
                continue
            obj = self.thing(300)
            obj.leave()
            obj.type_flag = r.choice((ItemType.ARMOR, ItemType.WORN))
            obj.value[0] = r.choice((1, 40, 1000))
            obj.value[VAL_ALL_HEALTH] = r.choice((1, 5, 60, 100))
            obj.value[VAL_ALL_MATERIAL] = r.choice(MATERIALS).id
            obj.wear_flags = obj.wear_flags.with_flag(WearFlag.TAKE, True)
            if slot is WearSlot.EYE:
                set_flag(obj, r.choice(SCOUTERS), True)
            if self.chance(0.1):
                set_flag(obj, ExtraFlag.UNBREAKABLE, True)
            if self.chance(0.1):
                kit.renumber(self.g, obj, obj_vnum(r.choice((20098, 20099))))
            ch.equipment.equip(obj, slot)
        if self.chance(0.1):
            ruby = self.carried(ch, 6600)
            set_flag(ruby, ExtraFlag.HOT, True)

    def carried(self, ch: Character, vnum: int) -> Object:
        obj = kit.carries_as(self.g, ch, obj_vnum(vnum), "thing")
        return obj

    def thing(self, vnum: int) -> Object:
        from dbat.entities.objects import read_object
        from dbat.entities.relocate import obj_to_room

        obj = read_object(self.g, obj_vnum(vnum))
        assert obj is not None
        obj_to_room(self.g, obj, ARENA)
        return obj

    def target_thing(self) -> Object:
        r = self.r
        obj = self.thing(r.choice((300, 300, 301, 79)))
        obj.value[VAL_ALL_MATERIAL] = r.choice(MATERIALS).id
        obj.value[VAL_ALL_HEALTH] = r.choice((1, 50, 10**6))
        obj.weight = r.choice((1, 500, 10**7))
        obj.name = "target"
        if self.chance(0.1):
            set_flag(obj, ExtraFlag.UNBREAKABLE, True)
            if self.chance(0.5):
                kit.renumber(self.g, obj, obj_vnum(87))
        if self.chance(0.5) and obj.item_number == obj_vnum(79):
            wall = self.thing(79)
            obj.fellow_wall = wall
            wall.fellow_wall = obj
        return obj

    def place(self) -> None:
        r = self.r
        room = room_of(self.g, ARENA)
        assert room is not None
        if self.chance(0.5):
            room.sector_type = r.choice(list(Sector))
        if self.chance(0.3):
            flag = r.choice(ROOM_FLAGS)
            if flag is not RoomFlag.PEACEFUL or self.chance(0.1):
                set_flag(room, flag, True)
        if self.chance(0.1):
            room_set_gravity(self.g, ARENA, r.choice((10, 100)))
        if self.chance(0.3):
            room_set_dmg(self.g, ARENA, r.choice((10, 50, 80, 95, 99)))
        if self.chance(0.1):
            room.geffect = r.choice((-3, 1, 5))
        self.g.time_info.hours = r.choice((2, 6, 12, 18, 20, 23))
        for way, to in ((Direction.NORTH, 302), (Direction.EAST, 303)):
            kit.exit_to(self.g, way, room_vnum(to))

    def elsewhere(self, vnum: int) -> None:
        """Everyone moved to this room, made if it isn't there."""
        from dbat.entities.relocate import char_to_room

        here = room_of(self.g, ARENA)
        assert here is not None
        room = room_of(self.g, room_vnum(vnum))
        if room is None:
            room = self.g.rooms.emplace(room_vnum(vnum))
            room.number = room_vnum(vnum)
            room.zone = here.zone
            room.name = "Elsewhere"
        room.sector_type = here.sector_type
        for ch in (*self.players, *self.mobs):
            if self.alive(ch) and ch.in_room == ARENA:
                ch.leave()
                char_to_room(self.g, ch, room_vnum(vnum))

    # ---- what happens ----

    def fighting(self, a: Character, b: Character) -> None:
        from dbat.harness.scene_bindings import function

        function("set_fighting", "", "set_fighting")(self.g, a, b)

    def both_fight(self, a: Character, b: Character) -> None:
        self.fighting(a, b)
        self.fighting(b, a)

    def alive(self, ch: Character) -> bool:
        return self.g.characters.find(ch.id) is ch

    def type(self, ch: Character, line: str) -> None:
        if ch.desc is not None and self.alive(ch):
            th.th_type(self.g, ch, line)

    def beats(self, n: int, every: int = BEAT) -> None:
        """n of the beats that come every so many pulses, without the pulses between."""
        for _ in range(n):
            self.g.pulse = (self.g.pulse // every + 1) * every - 1
            th.th_pulses(self.g, 1)

    def prompted(self, ch: Character) -> str | None:
        """The attack a combo asked ch for since last looked, if it did."""
        text = re.sub(r"@.|\x1b\[[0-9;]*m", "", th.th_output(ch))
        new = text[self.told.get(ch.name, 0) :]
        self.told[ch.name] = len(text)
        found = re.findall(r"[a-z]+", new[new.lower().rindex("combo") :]) if "combo" in new.lower() else []
        return next((w for w in reversed(found) if w in STRIKES), None)

    def attack_line(self, name: str) -> str:
        r = self.r
        charge = r.choice(("", "", "", "5", "30", "100", "400"))
        table = self.r.random()
        if table < 0.35:
            return f"{r.choice(tuple(STRIKES))} {name}"
        if table < 0.8:
            return f"{r.choice(tuple(KI))} {name} {charge}"
        if table < 0.9:
            return f"{r.choice(tuple(AREAS))} {charge}"
        return f"{r.choice(('attack', 'bite', 'spiral', 'genkidama', 'genocide', 'attack'))} {name}"

    def name_of(self, ch: Character) -> str:
        """What another player calls ch by: players don't know each other's names."""
        if ch.is_npc():
            return ch.name.split()[0]
        return ch.race.name.split()[0].split("-")[0].lower()

    def record(self) -> str:
        g = self.g
        out = [th.th_write_case_record(g, [c for c in self.players if self.alive(c)], False)]
        for ch in (*self.players, *self.mobs):
            if not self.alive(ch):
                out.append(f"-- {ch.name} gone\n")
                continue
            ps = ch.player_specials
            flags = ps.player_flags.value if ps is not None else ch.mob_flags.value
            hold = ch.hold.id if ch.hold is not None else 0
            worn = " ".join(
                f"{o.worn_on.id if o.worn_on is not None else -1}:{o.value[VAL_ALL_HEALTH]}" for o in ch.equipment
            )
            out.append(
                f"-- {ch.name} in {ch.in_room} pl {ch.current_health()}/{ch.maximum_health()} ki {ch.current_ki()} "
                f"st {ch.current_stamina()} lf {ch.current_life_force()} charge {ch.charge} barrier {ch.barrier} "
                f"exp {ch.exp} gold {ch.gold} level {ch.level} ps {ch.practice_points} up {ch.upgrade} wait {ch.wait} "
                f"fury {ch.fury} rage {ch.rage_meter} cool {ch.cooldown} mobcharge {ch.mobcharge} alt {ch.altitude} "
                f"grap {hold} hits {ch.combhits} sup {ch.suppressed()} limbs {[ch.limb(x) for x in Limb]} "
                f"worn {worn} aff {ch.affected_by.value:x} act {flags:x} affects {len(ch.affected)} "
                f"death {ch.death_type.id}\n"
            )  # fmt: skip
        for _, obj in g.objects.visit():
            if obj.kicharge or obj.target is not None or obj.fellow_wall is not None or obj.in_room == ARENA:
                out.append(
                    f"++ {obj.short_description} in {obj.in_room} ki {obj.kicharge} distance {obj.distance} weight "
                    f"{obj.weight} values {[obj.value[i] for i in range(8)]} flags {obj.extra_flags.value:x}\n"
                )
        room = room_of(g, ARENA)
        assert room is not None
        out.append(f"++ arena dmg {room.dmg} effect {room.geffect}\n")
        return "".join(out)


# ---- the themes ----


def duel(f: Fight) -> None:
    """Two players, a few blows from each, and what follows."""
    r = f.r
    f.place()
    power = r.choice((None, 30000, 20000000))
    for ch in (f.att, f.vict):
        f.player(ch, power)
        f.gear(ch)
    if f.chance(0.7):
        f.both_fight(f.att, f.vict)
    for _ in range(r.randint(1, 5)):
        f.type(f.att, f.attack_line(f.name_of(f.vict)))
        f.beats(r.choice((0, 1, 2)))
        if f.chance(0.5):
            f.type(f.vict, f.attack_line(f.name_of(f.att)))
    f.beats(3)


def spar(f: Fight) -> None:
    """Two sparring, a student and an instructor perhaps."""
    r = f.r
    f.place()
    power = r.choice((2000, 500000, 20000000))
    other = f.mob(None, power) if f.chance(0.3) else f.vict
    f.player(f.att, power)
    if other is f.vict:
        f.player(other, power)
        set_flag(other, PlayerFlag.SPAR, True)
    else:
        set_flag(other, MobFlag.SPAR, True)
    set_flag(f.att, PlayerFlag.SPAR, f.chance(0.9))
    for ch in (f.att, other):
        ch.relax_count = r.choice((0, 0, 60, 120, 300, 500))
        if f.chance(0.3):
            ch.exp = 10**9
    if f.chance(0.4):
        other.level = max(1, f.att.level + r.choice((-60, -12, -5, 0, 0, 3, 12, 60)))
    if f.chance(0.3):
        set_flag(f.att, PrefFlag.INSTRUCT, True)
    if f.chance(0.2):
        for flag in (RoomFlag.WORKOUT, RoomFlag.HBTC):
            set_flag(room_of(f.g, ARENA), flag, True)
    if f.chance(0.1) and f.att.equipment[WearSlot.ABOUT] is None:
        shell = f.carried(f.att, 1127)
        shell.leave()
        f.att.equipment.equip(shell, WearSlot.ABOUT)
    f.both_fight(f.att, other)
    for _ in range(r.randint(2, 8)):
        f.type(f.att, f"{r.choice(tuple(STRIKES) + tuple(KI)[:8])} {f.name_of(other)}")
        f.beats(1)


def combo(f: Fight) -> None:
    """Blow upon blow at someone who can take it, following what the combos ask for."""
    r = f.r
    f.player(f.att, 500000)
    for skill in STRIKES.values():
        f.att.set_skill_base(skill, r.choice((0, 99, 99, 99, 100)))
    f.att.set_skill_base(Skill.FIGHTING_ARTS, r.choice(LEVELS))
    for flag in (AffFlag.PARALYZE, AffFlag.SPIRIT, AffFlag.FROZEN, AffFlag.SLEEP, AffFlag.FLYING, AffFlag.KNOCKED):
        set_flag(f.att, flag, False)
    f.att.altitude = 0
    f.att.position = Position.STANDING
    for limb in Limb:
        f.att.set_limb(limb, 100)
    setter("real_abils.cha")(f.att, 100)
    f.att.speedboost = 10**6
    f.att.restore_vitals(False)
    other = f.mob(310, 9000000000)
    set_flag(other, MobFlag.DUMMY, True)
    other.altitude = 0
    for flag in (AffFlag.FLYING, AffFlag.PARALYZE):
        set_flag(other, flag, False)
    other.set_skill_base(Skill.DODGE, 0)
    f.both_fight(f.att, other)
    last = r.choice(tuple(STRIKES))
    for _ in range(r.choice((5, 15, 60, 90))):
        asked = f.prompted(f.att)
        if asked is not None and f.chance(0.97):
            last = asked
        elif f.chance(0.3):
            last = r.choice(tuple(STRIKES))
        f.type(f.att, f"{last if f.chance(0.98) else 'kiball'} {f.name_of(other)}")
        f.att.cooldown = 0
        f.att.restore_vitals(False)
        other.restore_vitals(False)


def mobs(f: Fight) -> None:
    """A player and some mobs, for a good many rounds."""
    r = f.r
    f.place()
    f.player(f.att, r.choice((30000, 20000000, 900000000)))
    f.gear(f.att)
    f.att.wimp_level = r.choice((0, 0, 1000))
    for _ in range(r.choice((1, 1, 2))):
        m = f.mob(None, r.choice((30000, 20000000, 900000000)))
        f.gear(m)
        if f.chance(0.9):
            f.both_fight(f.att, m)
    if f.chance(0.2):
        f.player(f.helper)
        f.helper.follow(f.att)
    for _ in range(r.randint(2, 8)):
        if f.chance(0.6):
            f.type(f.att, f.attack_line(f.name_of(r.choice(f.mobs))))
        f.beats(r.choice((1, 2, 4)))
    if f.chance(0.4):
        f.beats(2, 100)


def wander(f: Fight) -> None:
    """Mobs of all tempers about a player or two, on the beats they act on."""
    r = f.r
    f.place()
    for ch in (f.att, f.vict):
        f.player(ch, r.choice((2000, 500000)))
        if f.chance(0.3):
            set_flag(ch, AffFlag.HIDE, True)
    for _ in range(r.choice((1, 2, 3))):
        m = f.mob(None, r.choice((2000, 500000)))
        set_flag(m, r.choice(MOB_FLAGS[:5] + MOB_FLAGS[13:]), True)
        if f.chance(0.4):
            f.both_fight(f.att, m)
        if f.chance(0.3):
            f.type(f.att, f"punch {f.name_of(m)}")
    if f.chance(0.3):
        f.target_thing()
    for _ in range(r.randint(1, 4)):
        f.beats(1, 100)
        f.beats(1)
        if f.chance(0.2):
            f.type(f.att, r.choice(("north", "east", "flee", "rest", "sleep", "hide")))


def ready(f: Fight, *fighters: Character) -> None:
    """Nothing that would stop these from fighting at once."""
    for ch in fighters:
        for flag in (AffFlag.SPIRIT, AffFlag.PARALYZE, AffFlag.FLYING, AffFlag.FROZEN, AffFlag.SLEEP, AffFlag.KNOCKED):
            set_flag(ch, flag, False)
        if not ch.is_npc():
            set_flag(ch, PlayerFlag.SPIRAL, False)
            set_flag(ch, PlayerFlag.HEALT, False)
        ch.altitude = 0
        ch.gooptime = 0
        ch.song = None
        ch.position = Position.STANDING
        for limb in Limb:
            ch.set_limb(limb, 100)
        ch.charge = ch.maximum_ki()


def combining(f: Fight) -> None:
    """A group's attack on one, made of each attack there is."""
    r = f.r
    for ch in (f.att, f.helper):
        f.player(ch, r.choice((500000, 20000000)))
        ready(f, ch)
        for skill in KI.values():
            ch.set_skill_base(skill, r.choice((60, 100)))
    kit.group(f.g, f.att, f.helper)
    if f.chance(0.5):
        kit.group(f.g, f.att, f.watcher)
        f.watcher.charge = f.watcher.maximum_ki()
    m = f.mob(None, r.choice((100, 500000, 900000000)))
    if f.chance(0.5):
        f.player(f.vict, r.choice((2000, 900000000)))
        ready(f, f.vict)
        m = f.vict
    for skill in (Skill.DODGE, Skill.BLOCK):
        m.set_skill_base(skill, r.choice((0, 0, 50, 127)))
    for ch in (f.att, f.helper):
        ch.charge = int(ch.maximum_ki() * r.choice((0.04, 0.06, 1)))
        if f.chance(0.4):
            for skill in KI.values():
                ch.set_skill_base(skill, 5)
    names = [a.word for a in GroupAttack]
    n = r.choice(names)
    f.type(f.helper, f"combine {n if f.chance(0.6) else r.choice(names)}")
    f.type(f.att, f"combine {n} {f.name_of(m) if f.chance(0.95) else r.choice(('', 'self', 'nobody'))}")
    f.type(f.helper, r.choice(("combine stop", "combine")))
    f.beats(1)


def crowd(f: Fight) -> None:
    """A great ball, or a blast, among so many that it counts."""
    r = f.r
    f.player(f.att, 900000000)
    f.player(f.vict, r.choice((2000, 900000000)))
    f.player(f.helper, r.choice((2000, 900000000)))
    ready(f, f.att, f.vict, f.helper)
    for _ in range(r.choice((11, 16, 21, 31))):
        m = f.mob(310, r.choice((100, 100, 900000000)))
        if f.chance(0.8):
            set_flag(m, MobFlag.NOKILL, False)
    for ch in (f.helper, *f.mobs):
        if f.chance(0.2):
            set_flag(ch, AffFlag.ZANZOKEN, True)
        ch.set_skill_base(Skill.DODGE, r.choice((0, 103)))
    f.helper.level = r.choice((5, 50))
    set_flag(f.helper, AffFlag.SPIRIT, f.chance(0.2))
    if f.chance(0.4):
        kit.group(f.g, *r.choice(((f.att, f.helper), (f.helper, f.att), (f.watcher, f.att))))
        if f.chance(0.5):
            kit.group(f.g, f.watcher, f.helper)
    if f.chance(0.7):
        loose(f, r.choice((82, 83)))
    else:
        f.type(f.att, r.choice((*AREAS, *(f"{b} {f.name_of(f.vict)}" for b in BALLS))))
    f.beats(r.choice((1, 4, 8)))


def loose(f: Fight, vnum: int) -> Object:
    """A ball already on its way."""
    r = f.r
    obj = f.thing(vnum)
    obj.name = "ball target"
    obj.kicharge = r.choice((1, 9, 5000, 10**6, 10**9))
    obj.target = f.vict
    obj.user = f.att
    obj.distance = r.choice((0, 0, 1, 2))
    obj.kitype = {80: Skill.TSUIHIDAN, 81: Skill.SPIRIT_BALL, 82: Skill.GENKI_DAMA, 83: Skill.GENOCIDE,
                  84: Skill.KIENZAN}[vnum]  # fmt: skip
    return obj


def balls(f: Fight) -> None:
    """Balls on their way to someone who may parry them, have gone, or have them smashed."""
    r = f.r
    f.place()
    for ch in (f.att, f.vict, f.helper):
        f.player(ch, r.choice((2000, 500000, 900000000)))
    ready(f, f.att)
    f.vict.race = r.choice((f.vict.race, Race.MAJIN, Race.BIO))
    f.vict.set_skill_base(Skill.REGENERATE, r.choice((0, 50, 103)))
    for skill in DEFENCES:
        f.vict.set_skill_base(skill, r.choice((0, 60, 103)))
    for flag in (PrefFlag.AUTOGOLD, PrefFlag.AUTOLOOT):
        set_flag(f.att, flag, f.chance(0.4))
    if f.chance(0.3):
        kit.group(f.g, f.att, f.helper)
    ball = loose(f, r.choice((80, 81, 84, 84, 82, 83)))
    if f.chance(0.1):
        ball.user = None
    if f.chance(0.1):
        ball.target = None
    if f.chance(0.3):
        ready(f, f.helper)
        f.helper.set_skill_base(Skill.SHOGEKIHA, 100)
        f.type(f.helper, r.choice(("shogekiha ball", "shogekiha ball", "kiball ball", "punch ball")))
    if f.chance(0.2):
        f.type(f.vict, r.choice(("north", "east")))
    f.beats(r.choice((1, 2, 5, 9)))


def slices(f: Fight) -> None:
    """Swords that take limbs off, and heads."""
    r = f.r
    f.player(f.att, 20000000)
    other = f.mob(None, 20000000) if f.chance(0.5) else f.vict
    if other is f.vict:
        f.player(other, 20000000)
    ready(f, f.att, other)
    sword = f.weapon(f.att)
    sword.value[VAL_WEAPON_DAMTYPE] = AttackType.SLASH.number()
    sword.value[VAL_ALL_HEALTH] = 10**6
    for flag in WEAPON_LEVELS:
        set_flag(sword, flag, flag is ExtraFlag.WEAPLVL5 or False)
    f.att.set_skill_base(Skill.SWORD, 100)
    f.att.set_skill_base(Skill.TWIN_SLASH, r.choice(LEVELS))
    if not other.is_npc():
        for limb in r.sample(list(Limb), r.choice((0, 2, 3))):
            other.set_limb(limb, r.choice((0, 100)))
        for flag in (PlayerFlag.CRARM, PlayerFlag.CLARM, PlayerFlag.CRLEG, PlayerFlag.CLLEG):
            set_flag(other, flag, f.chance(0.5))
    for flag in (PrefFlag.AUTOGOLD, PrefFlag.AUTOLOOT):
        set_flag(f.att, flag, f.chance(0.4))
    if f.chance(0.2):
        kit.group(f.g, f.att, f.helper)
    for _ in range(40):
        if not f.alive(other) or not f.alive(f.att):
            break
        other.restore_vitals(False)
        f.att.restore_vitals(False)
        f.type(f.att, f"attack {f.name_of(other)}")
    f.beats(1)


def bladework(f: Fight) -> None:
    """The sword's own techniques, with arms that may fail."""
    r = f.r
    for ch in (f.att, f.vict):
        f.player(ch, r.choice((2000, 20000000)))
    ready(f, f.att, f.vict)
    f.vict.race = r.choice((f.vict.race, Race.MAJIN, Race.BIO, Race.SAIYAN, Race.ICER))
    set_flag(f.vict, r.choice((PlayerFlag.TAIL, PlayerFlag.STAIL)), True)
    f.vict.set_skill_base(Skill.REGENERATE, r.choice((0, 103)))
    sword = f.weapon(f.att)
    sword.value[VAL_WEAPON_DAMTYPE] = AttackType.SLASH.number() if f.chance(0.95) else AttackType.STAB.number()
    for flag in WEAPON_LEVELS:
        set_flag(sword, flag, False)
    set_flag(sword, r.choice(WEAPON_LEVELS), f.chance(0.9))
    if f.chance(0.3):
        arms = (Limb.RIGHT_ARM, Limb.LEFT_ARM)
        one, other = arms if f.chance(0.5) else arms[::-1]
        f.att.set_limb(one, r.choice((1, 2, 30)))
        f.att.set_limb(other, -1)
    if f.chance(0.3):
        for skill in DEFENCES:
            f.vict.set_skill_base(skill, 0)
    if f.chance(0.2):
        set_flag(f.carried(f.att, 6600), ExtraFlag.HOT, True)
    if f.chance(0.2):
        kit.group(f.g, f.att, f.helper)
    if f.chance(0.5):
        f.both_fight(f.att, f.vict)
    if f.chance(0.3):
        f.target_thing()
    for _ in range(r.randint(1, 3)):
        name = r.choice(("twinslash", "phoenix", "darkness", "zen", "kienzan"))
        f.att.set_skill_base(KI[name], r.choice(LEVELS[3:]))
        f.att.charge = f.att.maximum_ki()
        target = f.name_of(f.vict) if f.chance(0.85) else "target"
        f.type(f.att, f"{name} {target} {r.choice(('', '', '10'))}")
        f.beats(1)


def school(f: Fight) -> None:
    """Each sensei's way, at each stage of it, with everything else plain."""
    r = f.r
    ch, vict = f.att, f.vict
    for who in (ch, vict):
        who.race = r.choice(Race.all())
        who.sensei = r.choice(SENSEIS)
        who.level = r.choice((20, 60, 100))
        f.stature(who, 500000)
        f.abilities(who)
        who.set_skill_base(Skill.FIGHTING_ARTS, r.choice((20, 40, 45, 60, 65, 75, 80, 100)))
        for skill in (*STRIKES.values(), *KI.values(), *AREAS.values(), Skill.INFUSE, Skill.HASSHUKEN, Skill.FOCUS,
                      Skill.AQUA_BARRIER):  # fmt: skip
            who.set_skill_base(skill, r.choice((40, 45, 60, 65, 75, 80, 100, 101, 102, 103)))
        for flag in (AffFlag.INFUSE, AffFlag.HASS):
            set_flag(who, flag, f.chance(0.3))
        who.preference = r.choice((None, *FightPreference))
        who.restore_vitals(False)
        who.charge = who.maximum_ki()
    if f.chance(0.3):
        kit.group(f.g, *r.choice(((ch, f.helper), (f.helper, ch))))
        f.helper.sensei = r.choice(SENSEIS)
    if f.chance(0.3):
        f.weapon(ch)
        set_flag(ch, PlayerFlag.THANDW, f.chance(0.5))
        ch.set_skill_base(Skill.TWOHAND, r.choice((50, 75, 80, 100)))
    f.both_fight(ch, vict)
    for _ in range(r.randint(1, 4)):
        f.type(ch, f.attack_line(f.name_of(vict)))
        ch.charge = ch.maximum_ki()
        for who in (ch, vict):
            if f.alive(who):
                who.restore_vitals(False)
        if f.chance(0.3):
            f.type(ch, f"attack {f.name_of(vict)}")
        f.beats(r.choice((0, 1)))


def dragons(f: Fight) -> None:
    """Shadow dragons and other mobs at the height of their power, their specials charged."""
    r = f.r
    f.player(f.att, 9000000000)
    ready(f, f.att)
    m = f.mob(310, 900000000)
    if f.chance(0.7):
        f.renumber(m, r.choice((81, 82, 83, 84, 85, 86, 87, 17917, 25)))
        m.race = Race.DRAGON
    else:
        m.race = r.choice((Race.ANDROID, Race.BIO, Race.MAJIN, Race.KANASSAN, Race.SERPENT, Race.ICER))
        for flag in (MobFlag.REPAIR, MobFlag.ABSORB):
            set_flag(m, flag, f.chance(0.6))
    m.level = r.choice((10, 60, 90, 100))
    set_flag(m, MobFlag.DUMMY, False)
    ready(f, m)
    if f.chance(0.4):
        m.set_current_health(int(m.maximum_health() * r.choice((0.05, 0.3))) + 1)
        m.lifeperc = r.choice((0, 90))
        if f.chance(0.5):
            m.energy = 0.01
    if f.chance(0.2):
        m.grappled = f.att
        f.att.grappling = m
        f.att.hold = m.hold = Hold.CHOKE
    if f.chance(0.2):
        f.att.altitude = 1
        set_flag(f.att, AffFlag.FLYING, True)
        m.blocked = f.att
        f.att.blocks = m
        f.att.speedboost = 10**8
    f.both_fight(f.att, m)
    for _ in range(r.choice((5, 10, 20))):
        if f.chance(0.5) and f.alive(m):
            m.mobcharge = r.choice((5, 6, 7))
        if f.alive(f.att):
            f.att.restore_vitals(False)
        f.beats(1)
    if f.chance(0.2):
        f.beats(1, 100)


def lives(f: Fight) -> None:
    """Life force keeping the dying up, by race and trait."""
    r = f.r
    for ch in (f.att, f.vict):
        f.stature(ch, r.choice((2000, 500000)))
        f.abilities(ch)
        ch.level = 50
        ch.race = r.choice((Race.HUMAN, Race.KANASSAN, Race.MUTANT, Race.SAIYAN, Race.ANDROID))
        if ch.race is Race.MUTANT:
            ch.add_mutation(r.choice((Mutation.CELL_REGENERATION, Mutation.LIMB_REGENERATION)))
        ch.set_bonus(BonusTrait.DIEHARD, int(f.chance(0.5)))
        ch.restore_vitals(False)
        ch.lifeperc = r.choice((50, 99))
        ch.set_current_health(max(1, ch.maximum_health() // r.choice((3, 20, 1000))))
        if f.chance(0.3):
            ch.lose_life_force_percent(r.choice((0.5, 0.96, 0.99)), 0)
        set_flag(ch, AffFlag.HEALGLOW, f.chance(0.2))
        ch.wimp_level = r.choice((0, 10**12))
    f.both_fight(f.att, f.vict)
    f.beats(r.choice((10, 30)))
    f.type(f.att, f.attack_line(f.name_of(f.vict)))
    f.beats(2)


def afar(f: Fight) -> None:
    """Fights where where they are matters: arenas, afterlives, the north's spaceways."""
    r = f.r
    f.place()
    f.player(f.att, r.choice((2000, 900000000)))
    f.player(f.vict, 2000)
    ready(f, f.att, f.vict)
    f.helper.gain_base_power_level(1000, False)
    set_flag(f.vict, PlayerFlag.IMMORTAL, f.chance(0.4))
    if f.chance(0.3):
        kit.group(f.g, f.att, f.helper)
    other = f.mob(None, 100) if f.chance(0.4) else f.vict
    f.elsewhere(r.choice((17875, 17800, 17800, 17810, 2002, 2005, 17900, 6000, 1561, 80)))
    for ch in (f.watcher, f.helper):
        if f.chance(0.5):
            set_flag(ch, PrefFlag.ARENAWATCH, True)
            ch.arenawatch = r.choice((f.att.idnum, f.vict.idnum))
    if f.chance(0.5):
        f.both_fight(f.att, other)
    if f.chance(0.7):
        other.set_current_health(1)
    f.att.charge = f.att.maximum_ki()
    for _ in range(r.randint(1, 4)):
        f.type(f.att, r.choice((f.attack_line(f.name_of(other)), f"selfdestruct {f.name_of(other)}",
                                f"combine {f.name_of(other)}")))  # fmt: skip
        f.beats(1)


def odds(f: Fight) -> None:
    """The rest: masters and servants, burdens, ash clouds, seats, the link-dead, and fleeing from holds."""
    r = f.r
    f.place()
    for ch in (f.att, f.vict, f.helper):
        f.player(ch, r.choice((2000, 500000)))
    ready(f, f.att, f.vict, f.helper)
    if f.chance(0.2):
        f.att.majinize = f.vict.id
    if f.chance(0.2):
        f.vict.majinize = f.att.id
    if f.chance(0.1):
        f.att.carry_weight = 10**12
    for ch in (f.att, f.vict):
        if f.chance(0.2):
            ch.altitude = r.choice((-1, 1, 2, 3))
            set_flag(ch, AffFlag.FLYING, f.chance(0.7))
    if f.chance(0.3):
        f.att.blocked = f.helper
        f.helper.blocks = f.att
        f.helper.speedboost = 10**7
        if f.chance(0.5):
            f.att.altitude = 1
            set_flag(f.att, AffFlag.FLYING, True)
    if f.chance(0.3):
        ash = f.thing(1306)
        ash.cost = r.choice((1, 2, 3))
    if f.chance(0.3):
        f.att.absorbby = f.helper
        f.helper.absorbing = f.att
        f.helper.set_skill_base(Skill.ABSORB, r.choice((0, 103)))
    elif f.chance(0.2):
        f.att.absorbing = f.vict
        f.vict.absorbby = f.att
    if f.chance(0.2):
        chair = f.thing(300)
        f.vict.sits = chair
        chair.sitting = f.vict
    f.att.wimp_level = r.choice((0, 10**12))
    f.vict.lasthit = r.choice((0, f.helper.idnum, 99))
    other = f.mob(None, r.choice((100, 500000))) if f.chance(0.5) else f.vict
    other.lasthit = r.choice((0, f.helper.idnum, 99))
    if f.chance(0.3):
        kit.group(f.g, f.helper, f.att)
        f.helper.race = r.choice((Race.ANDROID, f.helper.race))
        f.helper.starphase = r.choice((0, 1, 2))
    if f.chance(0.6):
        f.both_fight(f.att, other)
    if f.chance(0.1):
        other.set_current_health(1)
    if f.chance(0.1) and f.att.desc is not None:
        f.players = [c for c in f.players if c is not f.att]
        f.mobs.append(f.att)
        f.att.desc.character = None
        f.att.desc = None
    for _ in range(r.randint(2, 6)):
        f.type(f.att, r.choice((f.attack_line(f.name_of(other)), "flee", "flee", "north", "powerup", "charge 100",
                                "charge all", "charge -5", f"grapple {f.name_of(other)}", f"kill {f.name_of(other)}",
                                f"trip {f.name_of(other)}", f"steal zenni {f.name_of(other)}")))  # fmt: skip
        f.beats(1)


def death(f: Fight) -> None:
    """Someone near death, killed in every sort of place and way."""
    r = f.r
    f.place()
    room = room_of(f.g, ARENA)
    assert room is not None
    room.sector_type = r.choice(list(Sector))
    killer, dies = f.att, f.vict
    f.player(killer, 900000000)
    f.gear(killer)
    for flag in (AffFlag.SPIRIT, AffFlag.PARALYZE, AffFlag.FLYING):
        set_flag(killer, flag, False)
    set_flag(killer, PlayerFlag.SPAR, f.chance(0.1))
    killer.altitude = 0
    kind = r.random()
    if kind < 0.4:
        f.player(dies, 100)
        f.gear(dies)
        dies.level = r.choice(NUMBERS[4:])
        set_flag(dies, PlayerFlag.IMMORTAL, f.chance(0.1))
        set_flag(dies, AffFlag.SPIRIT, f.chance(0.1))
    else:
        dies = f.mob(None, 100)
        f.gear(dies)
        dies.gold = r.choice((0, 5, 100000))
        if f.chance(0.3):
            f.carried(dies, 17)
    for flag in (AffFlag.PARALYZE, AffFlag.SANCTUARY, AffFlag.FLYING):
        set_flag(dies, flag, False)
    if not dies.is_npc():
        set_flag(dies, PlayerFlag.SPIRAL, False)
        dies.life = r.choice((0.1, 0.5, 1.0))
        if f.chance(0.3):
            for vnum in (70, 18800, 19100, 19900, 17998):
                f.carried(dies, vnum)
    dies.altitude = 0
    dies.gooptime = 0
    dies.set_current_health(1)
    dies.lose_stamina(dies.maximum_stamina(), 0)
    if f.chance(0.4):
        f.player(f.helper)
        kit.group(f.g, *((killer, f.helper) if f.chance(0.5) else (f.helper, killer)))
        f.helper.level = max(1, killer.level + r.randint(-15, 15))
    if f.chance(0.3):
        f.both_fight(killer, dies)
    if f.chance(0.1) and not dies.is_npc():
        f.att.set_carried_character(dies)
        dies.set_carrier(f.att)
    killer.charge = killer.maximum_ki()
    for _ in range(4):
        if not f.alive(dies) or dies.in_room != ARENA:
            break
        f.type(killer, f.attack_line(f.name_of(dies)))
        f.beats(1)
    f.beats(2)


def flight(f: Fight) -> None:
    """The balls that fly on after they're fired, and whoever they're after running, parrying, or gone."""
    r = f.r
    f.place()
    f.player(f.att, r.choice((500000, 900000000)))
    f.player(f.vict, r.choice((2000, 500000, 900000000)))
    f.player(f.helper, 500000)
    for flag in (AffFlag.SPIRIT, AffFlag.PARALYZE):
        set_flag(f.att, flag, False)
        set_flag(f.vict, flag, False)
    f.att.charge = f.att.maximum_ki()
    f.att.position = Position.STANDING
    for limb in Limb:
        f.att.set_limb(limb, 100)
    line = r.choice((*BALLS, *BALLS, *FOLLOWERS))
    f.att.set_skill_base({**KI, **BALLS}[line], 100)
    dodges = r.choice((0, 100, 103))
    for skill in DEFENCES:
        f.vict.set_skill_base(skill, dodges)
    if line not in BALLS and f.chance(0.7):
        f.vict.gain_base_stamina(10**6, False)
        f.vict.restore_vitals(False)
        set_flag(f.vict, AffFlag.ZANZOKEN, True)
    if f.chance(0.3):
        kit.group(f.g, f.att, f.helper)
    if f.chance(0.4):
        f.both_fight(f.att, f.vict)
    f.type(f.att, f"{line} {f.name_of(f.vict)} {r.choice(('', '50', '100'))}")
    for _ in range(r.randint(3, 14)):
        if f.chance(0.12):
            f.type(f.vict, r.choice(("north", "east", "punch spirit", "kiball ball", "deflect ball", "zanzoken")))
        if f.chance(0.04):
            f.type(f.att, r.choice(("north", "east", "quit")))
        f.beats(1)
    if f.chance(0.3):
        f.vict.set_current_health(1)
        f.beats(4)


def wares(f: Fight) -> None:
    """Weapons, in one hand, both or two-handed, against weapons and worn things that break."""
    r = f.r
    f.player(f.att, 500000)
    other = f.mob(None, 20000000) if f.chance(0.4) else f.vict
    if other is f.vict:
        f.player(other, 20000000)
    for ch in (f.att, other):
        f.weapon(ch)
        if f.chance(0.4):
            f.weapon(ch, WearSlot.OFFHAND)
        f.gear(ch)
        ch.altitude = 0
        for flag in (AffFlag.FLYING, AffFlag.PARALYZE, AffFlag.SPIRIT):
            set_flag(ch, flag, False)
    if f.chance(0.3):
        set_flag(f.att, PlayerFlag.THANDW, True)
    if f.chance(0.6):
        for skill in DEFENCES:
            other.set_skill_base(skill, 100)
    if f.chance(0.7):
        f.both_fight(f.att, other)
    for _ in range(r.randint(2, 10)):
        f.type(f.att, f"attack {f.name_of(other)}")
        if f.chance(0.3):
            f.beats(1)


def things(f: Fight) -> None:
    """Attacks on things, of every material and health, walls of ice among them."""
    r = f.r
    f.place()
    f.player(f.att, r.choice((2000, 20000000)))
    f.gear(f.att)
    f.target_thing()
    for flag in (AffFlag.FLYING, AffFlag.SPIRIT):
        set_flag(f.att, flag, False)
    f.att.altitude = 0
    for _ in range(r.randint(1, 4)):
        f.type(f.att, f.attack_line("target"))
        f.beats(r.choice((0, 1)))


def band(f: Fight) -> None:
    """A group: its combined attacks, rescues, defending, and its share of what it kills."""
    r = f.r
    f.place()
    for ch in (f.att, f.vict, f.helper):
        f.player(ch, r.choice((500000, 20000000)))
        for flag in (AffFlag.SPIRIT, AffFlag.PARALYZE):
            set_flag(ch, flag, False)
        ch.charge = ch.maximum_ki()
    kit.group(f.g, f.att, f.helper)
    m = f.mob(None, r.choice((100, 500000, 900000000)))
    for skill in (Skill.DODGE, Skill.BLOCK):
        m.set_skill_base(skill, r.choice((0, 50, 103)))
    f.both_fight(f.att, m)
    for _ in range(r.randint(1, 5)):
        ch = r.choice((f.att, f.helper, f.vict))
        f.type(ch, r.choice((f"rescue {f.name_of(f.att)}", f"assist {f.name_of(f.att)}", f"kill {f.name_of(m)}", "flee",
                             f"defend {f.name_of(f.att)}", f.attack_line(f.name_of(m)), "charge 50", "powerup",
                             f.attack_line(f.name_of(m)))))  # fmt: skip
        f.beats(1)
        if f.chance(0.3):
            f.both_fight(m, f.helper)


def holds(f: Fight) -> None:
    """Grapples, drags and burdens among the blows."""
    r = f.r
    f.place()
    power = r.choice((2000, 20000000))
    for ch in (f.att, f.vict, f.helper):
        f.player(ch, power)
        for flag in (AffFlag.SPIRIT, AffFlag.PARALYZE):
            set_flag(ch, flag, False)
    kind = r.random()
    if kind < 0.6:
        f.att.grappling = f.vict
        f.vict.grappled = f.att
        f.att.hold = f.vict.hold = Hold.by_id(r.choice((1, 2, 3, 4)))
    elif kind < 0.8:
        f.att.drag = f.vict
        f.vict.dragged = f.att
    else:
        f.att.set_carried_character(f.vict)
        f.vict.set_carrier(f.att)
    if f.chance(0.3):
        f.att.blocks = f.helper
        f.helper.blocked = f.att
    if f.chance(0.2):
        f.helper.absorbing = f.vict
        f.vict.absorbby = f.helper
    if f.chance(0.3):
        f.vict.defender = f.helper
        f.helper.defending = f.vict
    if f.chance(0.6):
        f.both_fight(f.att, f.vict if f.chance(0.5) else f.helper)
    for _ in range(r.randint(2, 8)):
        ch = r.choice((f.att, f.vict, f.helper, f.helper))
        other = r.choice([c for c in (f.att, f.vict, f.helper) if c is not ch])
        f.type(
            ch, f.attack_line(f.name_of(other)) if f.chance(0.75) else r.choice(("escape", "north", "flee", "stand"))
        )
        f.beats(r.choice((0, 1, 2)))


def rounds(f: Fight) -> None:
    """The rounds alone: charging, powering up, forms, wounds and holds going on with no new blows."""
    r = f.r
    f.place()
    for ch in (f.att, f.vict):
        f.player(ch)
        if f.chance(0.6):
            set_flag(ch, r.choice((PlayerFlag.CHARGE, PlayerFlag.POWERUP)), True)
            ch.chargeto = int(ch.maximum_ki() * r.choice((0.1, 0.5, 1)))
        if f.chance(0.5):
            ch.restore_vitals(False)
        ch.position = r.choice(
            (Position.STANDING, Position.STANDING, Position.STANDING, Position.SITTING, Position.RESTING)
        )
    if f.chance(0.5):
        f.type(f.att, r.choice(("charge 10", "charge 50", "charge 100", "charge release", "charge cancel", "charge",
                                "powerup", "charge 5000", "charge x")))  # fmt: skip
    if f.chance(0.5):
        f.both_fight(f.att, f.vict)
    f.beats(r.choice((5, 15, 40)))
    if f.chance(0.5):
        f.type(f.att, r.choice(("charge", "charge release", "powerup", "charge cancel")))
        f.beats(3)


def endings(f: Fight) -> None:
    """Self-destruction, thrown things and people, and fleeing."""
    r = f.r
    f.place()
    for ch in (f.att, f.vict):
        f.player(ch, r.choice((2000, 20000000)))
        for flag in (AffFlag.SPIRIT, AffFlag.PARALYZE):
            set_flag(ch, flag, False)
    obj = kit.missile(f.g, f.att, r.choice(WEAPON_KINDS).number(), r.choice(MATERIALS).id,
                      r.choice((None, *WEAPON_LEVELS)))  # fmt: skip
    obj.name = "sword"
    f.att.set_skill_base(Skill.THROW, r.choice(LEVELS))
    other = f.name_of(f.vict)
    if f.chance(0.5):
        f.both_fight(f.att, f.vict)
    for _ in range(r.randint(1, 4)):
        f.type(f.att, r.choice((f"selfdestruct {other}", "selfdestruct", "selfd", f"throw sword {other}", "energize",
                                f"throw {other} {other}", "flee", "flee north", f"kill {other}", "charge 100",
                                f"spiral {other}")))  # fmt: skip
        f.beats(1)
    f.beats(3)


WORN = (WearSlot.HEAD, WearSlot.BODY, WearSlot.ARMS, WearSlot.LEGS, WearSlot.HANDS, WearSlot.FEET, WearSlot.EYE)


def _changes() -> list[Callable[[Fight, Character], None]]:
    """One thing a fighter may have or be, each."""
    out: list[Callable[[Fight, Character], None]] = []

    def race(f: Fight, ch: Character, race: Race) -> None:
        ch.race = race

    def flagged(f: Fight, ch: Character, race: Race, flag: PlayerFlag) -> None:
        ch.race = race
        set_flag(ch, flag, True)

    def trait(f: Fight, ch: Character, trait: BonusTrait) -> None:
        ch.set_bonus(trait, 1)

    def affect(f: Fight, ch: Character, flag: AffFlag) -> None:
        set_flag(ch, flag, True)
        if flag is AffFlag.SANCTUARY:
            ch.barrier = f.r.choice((1, 10**5, 10**9))

    def lasting(f: Fight, ch: Character, flag: AffFlag) -> None:
        ch.assign_affect(flag, None, 5, 0, 0, 0, 0, 0, 0)

    def player_flag(f: Fight, ch: Character, flag: PlayerFlag) -> None:
        set_flag(ch, flag, True)

    def mutation(f: Fight, ch: Character, mutation: Mutation) -> None:
        ch.race = Race.MUTANT
        ch.add_mutation(mutation)

    def genome(f: Fight, ch: Character, race: Race) -> None:
        ch.race = Race.BIO
        ch.add_genome(race)

    def sensei(f: Fight, ch: Character, sensei: Sensei, art: int) -> None:
        ch.sensei = sensei
        ch.set_skill_base(Skill.FIGHTING_ARTS, art)

    def skill(f: Fight, ch: Character, skill: Skill, level: int) -> None:
        ch.set_skill_base(skill, level)

    def number(f: Fight, ch: Character, name: str, v: int) -> None:
        setter(name)(ch, v)
        ch.affect_total()

    def preference(f: Fight, ch: Character, preference: FightPreference, share: float) -> None:
        ch.preference = preference
        ch.charge = int(ch.maximum_ki() * share)

    def power(f: Fight, ch: Character, v: int) -> None:
        ch.gain_base_power_level(v, False)
        ch.restore_vitals(False)

    def limb(f: Fight, ch: Character, limb: Limb, v: int) -> None:
        ch.set_limb(limb, v)

    def drunk(f: Fight, ch: Character, v: int) -> None:
        ch.set_condition(Condition.DRUNK, v)

    def position(f: Fight, ch: Character, v: Position) -> None:
        ch.position = v

    def worn(f: Fight, ch: Character, slot: WearSlot) -> None:
        obj = f.thing(300)
        obj.leave()
        ch.equipment.equip(obj, slot)

    def led(f: Fight, ch: Character, sensei: Sensei, leads: bool) -> None:
        kit.group(f.g, *((ch, f.helper) if leads else (f.helper, ch)))
        (ch if leads else f.helper).sensei = sensei

    def dying(f: Fight, ch: Character, share: float, lifeperc: int) -> None:
        ch.lifeperc = lifeperc
        ch.set_current_health(max(1, int(ch.maximum_health() * share)))

    def held(f: Fight, ch: Character, grap: int) -> None:
        other = f.vict if ch is f.att else f.att
        ch.grappling = other
        other.grappled = ch
        ch.hold = other.hold = Hold.by_id(grap)

    def add(change: Callable[..., None], *args: Any) -> None:
        out.append(lambda f, ch: change(f, ch, *args))

    for a in Race.all():
        add(race, a)
        for b in (PlayerFlag.STAIL, PlayerFlag.TAIL, PlayerFlag.OOZARU, PlayerFlag.FURY, PlayerFlag.SENSEM,
                  PlayerFlag.TRANS1, PlayerFlag.TRANS2, PlayerFlag.TRANS3, PlayerFlag.TRANS4):  # fmt: skip
            if a in (Race.SAIYAN, Race.HALFBREED, Race.ICER, Race.BIO, Race.ANDROID, Race.NAMEK):
                add(flagged, a, b)
    for t in BonusTrait:
        add(trait, t)
    for x in AFFECTS:
        add(affect, x)
    for x in (AffFlag.WITHER, AffFlag.ECHAINS, AffFlag.HYDROZAP):
        add(lasting, x)
    for y in PLAYER_FLAGS:
        add(player_flag, y)
    for m in Mutation:
        add(mutation, m)
    for a in GENOMES:
        add(genome, a)
    for who in SENSEIS:
        for art in (20, 40, 60, 75, 80, 100):
            add(sensei, who, art)
        add(led, who, True)
        add(led, who, False)
    for k in (*KNOWN, Skill.MULTIFORM):
        for v in (25, 40, 50, 60, 75, 80, 100, 103):
            add(skill, k, v)
    for name in ("str", "dex", "con", "intel", "wis", "cha"):
        for v in (5, 30, 70, 100):
            add(number, f"real_abils.{name}", v)
    for v in (10, 19, 20, 29, 30, 49, 50, 59, 60, 69, 70, 89, 90, 99, 100, 109, 110, 120):
        add(number, "level", v)
    for v in (500, 1000, 5000, 10000, 20000, 30000, 40000, 40001, 50000, 100000, 200000):
        add(number, "armor", v)
    for v in (1, 10, 20):
        add(number, "kaioken", v)
    for v in (463, 464):
        add(number, "relax_count", v)
    for v in (2, 6, 10, 20, 29, 30):
        add(number, "combhits", v)
    for v in (999, 1000):
        add(number, "rage_meter", v)
    for billions in (1, 3, 5, 7, 15, 25, 35, 45, 55, 70):
        add(power, billions * 10**9)
    for pref in FightPreference:
        add(preference, pref, 1)
        add(preference, pref, 0.04)
        add(preference, pref, 0)
    for lm in Limb:
        for v in (60, 49, 1, 0, -1):
            add(limb, lm, v)
    for v in (3, 5, 10, 24):
        add(drunk, v)
    for pos in (Position.SITTING, Position.RESTING, Position.SLEEPING):
        add(position, pos)
    for slot in WORN:
        add(worn, slot)
    for share in (0.00001, 0.1, 0.5):
        for lifeperc in (0, 90):
            add(dying, share, lifeperc)
    for grap in (1, 2, 3, 4):
        add(held, grap)
    return out


CHANGES = _changes()
PLAIN = ("punch", "slam", "kamehameha", "beam", "attack", "elbow", "deathbeam", "spiritball")


def plain(f: Fight) -> None:
    """Plain fighters, alike but for one thing (or, by the second thousand, two things) that one of them has."""
    r = f.r
    changes = [CHANGES[f.n // 4 % len(CHANGES)]]
    if f.n >= 4 * len(CHANGES):
        changes.append(r.choice(CHANGES))
    by_mob = f.n % 4 == 3
    for ch in (f.att, f.vict):
        f.stature(ch, 5000000)
        ch.level = 60
        ch.restore_vitals(False)
        ch.charge = ch.maximum_ki()
        for skill in (*STRIKES.values(), *KI.values(), Skill.SWORD):
            ch.set_skill_base(skill, 80)
    other = f.vict
    if by_mob:
        other = f.mobs[0] if f.mobs else kit_mob(f)
    side = f.att if f.n % 2 == 0 else other
    for change in changes:
        if side.is_npc() and change is not None:
            try:
                change(f, side)
            except AttributeError, AssertionError:  # (what only players can be)
                side = f.att
                change(f, side)
        else:
            change(f, side)
    spars = f.chance(0.2)
    for ch in (f.att, other):
        set_flag(ch, MobFlag.SPAR if ch.is_npc() else PlayerFlag.SPAR, spars)
    kit.wield(f.g, f.att, AttackType.SLASH.number())
    f.both_fight(f.att, other)
    lines = r.sample(PLAIN, 4)
    for line in lines:
        for _ in range(2):
            f.type(f.att, f"{line} {f.name_of(other)} {'20' if line in KI else ''}")
        if other.is_npc():
            f.beats(1)
        elif f.alive(other):
            f.type(other, f"{r.choice(PLAIN[:4])} {f.name_of(f.att)} 20")
    f.beats(3)


def kit_mob(f: Fight) -> Character:
    """A plain mob, as strong as the player."""
    from dbat.entities.characters import read_mobile
    from dbat.entities.relocate import char_to_room

    m = read_mobile(f.g, mob_vnum(310))
    assert m is not None
    char_to_room(f.g, m, ARENA)
    m.script = None
    m.level = 60
    f.stature(m, 5000000)
    m.restore_vitals(False)
    f.mobs.append(m)
    return m


# Either side of every line that a skill is compared with
TIERS = (1, 19, 20, 29, 30, 39, 40, 41, 49, 50, 59, 60, 69, 70, 74, 75, 79, 80, 89, 90, 99, 100)
TIERED = {**STRIKES, **KI, **SPECIALS, "attack": Skill.SWORD}


def tiers(f: Fight) -> None:
    """One attack at one level of its skill, and then how perfected it is; often enough that it lands."""
    line = list(TIERED)[f.n % len(TIERED)]
    level = TIERS[f.n // len(TIERED) % len(TIERS)]
    f.att.race = f.r.choice((Race.HUMAN, Race.ANDROID, *Race.all()))
    for ch in (f.att, f.vict):
        f.stature(ch, 5000000)
        ch.level = 60
        ch.restore_vitals(False)
        ch.charge = ch.maximum_ki()
    f.att.set_skill_base(TIERED[line], level)
    f.att.set_skill_perfection(TIERED[line], f.r.choice((0, 0, 1, 2, 3)))
    f.att.sensei = f.r.choice((Sensei.ROSHI, *SENSEIS))
    f.att.exp = level_exp(f.att, f.att.total_level() + f.r.choice((1, 1, 2))) - f.r.choice((-1, 0, 1, 5000))
    if f.chance(0.5):
        f.gear(f.vict)
    if f.chance(0.2):
        f.vict.barrier = 1
    room_set_dmg(f.g, ARENA, f.r.choice((0, 0, 94, 95, 96, 99, 100)))
    kit.wield(f.g, f.att, AttackType.SLASH.number())
    set_flag(f.att, PlayerFlag.THANDW, f.chance(0.3))
    f.both_fight(f.att, f.vict)
    for _ in range(6):
        if not f.alive(f.vict):
            break
        f.vict.restore_vitals(False)
        f.att.restore_vitals(False)
        f.att.charge = f.att.maximum_ki()
        f.att.set_skill_base(TIERED[line], level)  # (it improves)
        name = "" if line in AREAS else f.name_of(f.vict)
        f.type(f.att, f"{line} {name} {'20' if line in KI or line in SPECIALS else ''}")
        f.beats(1)
    f.beats(2)


# The themes, and how many cases each has
THEMES: dict[str, tuple[Callable[[Fight], None], int]] = {
    "plain": (plain, 4 * 3 * len(CHANGES)),
    "tiers": (tiers, 6 * len(TIERED) * len(TIERS)),
    "duel": (duel, 5000),
    "spar": (spar, 1500),
    "combo": (combo, 2000),
    "mobs": (mobs, 3000),
    "wander": (wander, 1500),
    "death": (death, 3000),
    "flight": (flight, 1500),
    "wares": (wares, 1500),
    "things": (things, 1000),
    "band": (band, 1500),
    "holds": (holds, 1500),
    "rounds": (rounds, 2000),
    "endings": (endings, 1500),
    "combining": (combining, 1500),
    "crowd": (crowd, 1500),
    "balls": (balls, 3000),
    "slices": (slices, 800),
    "afar": (afar, 1200),
    "bladework": (bladework, 2000),
    "school": (school, 5000),
    "dragons": (dragons, 1500),
    "lives": (lives, 800),
    "odds": (odds, 2500),
}


class Driver:
    """One booted game, and four players in the arena: two who fight, a third, and one who watches."""

    def __init__(self) -> None:
        from dbat.entities.relocate import char_to_room

        self.g = g = th.th_boot_at(TRANSCRIPT_TIME)
        self.players: list[Character] = []
        for name in ("Atta", "Vick", "Helga", "Watson"):
            ch = th.th_player_as(g, name, AdminLevel.MORTAL, Race.HUMAN, Sensei.ROSHI)
            ch.level = 20
            ch.leave()
            char_to_room(g, ch, ARENA)
            th.th_take_output(g, ch)
            self.players.append(ch)
        for ch in self.players:
            th.th_take_output(g, ch)

    def play(self, out: list[str], theme: str, n: int) -> None:
        from dbat.harness.techniques import seed_for
        from dbat.util.rng import circle_srandom

        what = f"{theme} {n}"
        rng = Random(what)
        circle_srandom(self.g, seed_for(what))
        kit.clear_arena(self.g, *self.players[:3])
        self.players[3].leave()
        from dbat.entities.relocate import char_to_room

        char_to_room(self.g, self.players[3], ARENA)
        f = Fight(self, rng, n)
        try:
            THEMES[theme][0](f)
        except Exception as e:  # what the game does wrong is part of the record
            out.append(f"!! {type(e).__name__}: {e}\n")
        out.append(f.record())


def run_shard(transcript: str, shard: int, shards: int, only: str | None) -> Tally:
    """Shard `shard` of `shards`: every shards'th case, compared with that part's transcript."""
    theirs = read_transcripts([transcript])
    tally = Tally()
    here = os.getcwd()
    d = Driver()
    try:
        i = 0
        for theme, (_, count) in THEMES.items():
            for n in range(count):
                i += 1
                what = f"{theme} {n}"
                if i % shards != shard or (only and not (what + " ").startswith(only)):
                    continue
                tally.add(what, fork_case(lambda out, t=theme, n=n: d.play(out, t, n)), theirs.pop(what, None))
    finally:
        th.th_shutdown(d.g)
        os.chdir(here)
    if not only:
        tally.note_gone(theirs)
    return tally


def main(argv: list[str] | None = None) -> int:
    from dbat.harness import techniques

    return techniques.main(argv, module="dbat.harness.combat", shard_fn=run_shard)


if __name__ == "__main__":
    sys.exit(main())
