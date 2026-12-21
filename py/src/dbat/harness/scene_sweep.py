"""The setups of py/tests/scenes/sweep_more.scenes (PORT_HISTORY.md §8.19): what the Pythonic sweep rewrites and no
other case reaches, run straight from a scene so each branch is in the techniques reference.

Each is a sweep: one scene walks through many states, runs the code in each, and tells the tester what came of it under
a label, so a change anywhere changes the transcript."""

from __future__ import annotations

from collections.abc import Callable, Iterator

from dbat.consts import (
    VAL_OTHER_GRADE,
    AdminLevel,
    AffFlag,
    ContainerFlag,
    ExtraFlag,
    ItemType,
    MobFlag,
    PlayerFlag,
    Position,
    PrefFlag,
    RoomFlag,
    Sex,
)
from dbat.consts.display import ObjectDisplay
from dbat.consts.itemdata import VAL_FOOD_FOODVAL, VAL_LIGHT_HOURS, VAL_MATURITY, VAL_WATERLEVEL
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.location import NOWHERE
from dbat.harness import scene_kit as kit
from dbat.harness.scene_kit import ARENA, cast
from dbat.races import Race
from dbat.registry import IdList
from dbat.skills import Skill, Spell
from dbat.structs import GameWorld
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum, obj_vnum

__all__ = ["PARTS"]

_TALKER = mob_vnum(310)  # critter0, a plain mob


def _label(ch: Character, text: str) -> None:
    ch.send(f"== {text}\r\n")


def _mob(g: GameWorld, vnum: mob_vnum = _TALKER) -> Character:
    from dbat.harness.legacy_api import char_to_room

    m = g.read_mobile(vnum)
    assert m is not None
    char_to_room(m, ARENA)
    return m


def _room_people_list(g: GameWorld) -> IdList:
    room = g.room(ARENA)
    assert room is not None
    return room.people


def _gone(ch: Character) -> None:
    from dbat.harness.legacy_api import char_to_room
    from dbat.vnum import room_vnum

    ch.leave()
    char_to_room(ch, room_vnum(300))


# ---- mobs answering what's said to them (entities/mob_talk.py) ----


def mob_talk_sweep(att: Character) -> None:
    """mob_talk() for each thing a mob answers (hello, goodbye, train, spar), across the races, sexes, alignments,
    levels and flags its answers turn on, each a few times over for its rolls."""
    g = att.world
    from dbat.entities.mob_talk import mob_talk

    kit.clear_arena(g, att, None)
    old = (att.race, att.sex)

    def talk(label: str, speech: str, times: int, set_up: Callable[[Character], None]) -> None:
        for n in range(times):
            m = _mob(g)
            set_up(m)
            _label(att, f"{label} #{n}")
            mob_talk(att, speech)
            _gone(m)

    for race in Race.all():
        for mine in (Race.HUMAN, Race.SAIYAN):
            att.race = mine

            def hello(m: Character, race: Race = race) -> None:
                m.race = race

            talk(f"hello to a {race.name} from a {mine.name}", "Hello there", 4, hello)
    att.race = old[0]

    for align in (500, -500):
        for sex in (Sex.MALE, Sex.FEMALE, Sex.NEUTRAL):
            for mine in (Sex.MALE, Sex.FEMALE):
                att.sex = mine

                def bye(m: Character, align: int = align, sex: Sex = sex) -> None:
                    m.alignment = align
                    m.sex = sex

                talk(f"goodbye to a {sex.label} at {align} from a {mine.label}", "goodbye", 2, bye)
    att.sex = old[1]

    for align in (500, -500):
        for level in (1, 5, 10, 30, 60):
            for nokill in (False, True):

                def train(m: Character, align: int = align, level: int = level, nokill: bool = nokill) -> None:
                    m.alignment = align
                    m.level = level
                    set_flag(m, MobFlag.NOKILL, nokill)

                talk(f"train with a level {level} at {align}{' nokill' if nokill else ''}", "train me", 2, train)

    def spar_states() -> Iterator[tuple[str, Callable[[Character], None]]]:
        def level(n: int, align: int = 500) -> Callable[[Character], None]:
            def put(m: Character) -> None:
                m.level = n
                m.alignment = align

            return put

        def then(first: Callable[[Character], None], more: Callable[[Character], None]) -> Callable[[Character], None]:
            def put(m: Character) -> None:
                first(m)
                more(m)

            return put

        def flagged(f: MobFlag) -> Callable[[Character], None]:
            return lambda m: set_flag(m, f, True)

        def switched(m: Character) -> None:
            m.original = att

        def remembering(m: Character) -> None:
            m.remember_attacker(att)

        def strong(m: Character) -> None:
            m.basepl = att.effective_maximum_power_level() * 3
            m.restore_vitals(False)

        def weak(m: Character) -> None:
            m.basepl = max(1, att.effective_maximum_power_level() // 3)
            m.restore_vitals(False)

        def hurt(m: Character) -> None:
            m.basepl = att.effective_maximum_power_level()
            m.restore_vitals(False)
            m.lose_health_percent(0.5, 1)

        def even(m: Character) -> None:
            m.basepl = att.effective_maximum_power_level()
            m.restore_vitals(False)

        yield "switched into by the speaker", switched
        yield "a beginner", level(2)
        yield "an evil one", level(20, -500)
        yield "one remembering the speaker", then(level(20), remembering)
        yield "a nokill one", then(level(20), flagged(MobFlag.NOKILL))
        yield "an aggressive one", then(level(20), flagged(MobFlag.AGGRESSIVE))
        yield "a dummy", then(level(20), flagged(MobFlag.DUMMY))
        yield "a much weaker one", then(level(20), weak)
        yield "a much stronger one", then(level(20), strong)
        yield "a hurt one", then(level(20), hurt)
        yield "an even one", then(level(20), even)
        yield "an even one already sparring", then(then(level(20), even), flagged(MobFlag.SPAR))

    for label, put in spar_states():
        talk(f"spar with {label}", "spar with me", 4, put)

    def fighting(m: Character) -> None:
        assert cast.helper is not None
        m.fighting = cast.helper

    talk("hello to one fighting", "hello", 1, fighting)
    talk("spar with one fighting", "spar", 1, fighting)
    talk("something else", "the weather is fine", 1, lambda m: None)


# ---- how objects and characters look (commands/informative/show.py) ----


def _viewer(att: Character, seeing: bool) -> None:
    """att as a plain player, or as an immortal with room flags, item health and holy light on."""
    att.admlevel = AdminLevel.IMMORTAL if seeing else AdminLevel.MORTAL
    for f in (PrefFlag.ROOMFLAGS, PrefFlag.IHEALTH, PrefFlag.HOLYLIGHT):
        set_flag(att, f, seeing)


def _show_modes(att: Character, obj: Object, label: str) -> None:
    from dbat.commands.informative.show import show_obj_to_char

    for seeing in (False, True):
        _viewer(att, seeing)
        for mode in (ObjectDisplay.LONG, ObjectDisplay.SHORT, ObjectDisplay.ACTION):
            _label(att, f"{label}, {mode.label}{' (immortal)' if seeing else ''}")
            show_obj_to_char(obj, att, mode)
            att.send("\r\n")
    _viewer(att, False)


def show_objects(att: Character) -> None:
    """show_obj_to_char() for every object of the world, then for objects in each state it shows: closed, locked,
    buried, sheathed, thrown, duplicated, sat on, posted, of each quality, growing, eaten, lit and fuelled."""
    g = att.world
    from dbat.harness.legacy_api import obj_to_room

    old_spot = att.skill(Skill.SPOT)
    att.set_skill_base(Skill.SPOT, 0)

    def fresh(vnum: obj_vnum) -> Object:
        obj = g.read_object(vnum)
        assert obj is not None
        obj_to_room(obj, ARENA)
        return obj

    for vnum in g.object_prototypes.vnums():
        obj = fresh(vnum)
        _show_modes(att, obj, f"object {vnum.value}")
        obj.extract()

    def first_of(type_: ItemType) -> obj_vnum | None:
        return next((v for v, p in g.object_prototypes.visit() if p.type_flag == type_), None)

    def state(label: str, type_: ItemType | None, put: Callable[[Object], None], base: int = 70) -> None:
        vnum = first_of(type_) if type_ is not None else obj_vnum(base)
        if vnum is None:
            att.send(f"== no {type_.label if type_ else base} in the world\r\n")
            return
        obj = fresh(vnum)
        put(obj)
        _show_modes(att, obj, label)
        if obj.item_number != vnum:  # renumbered: counted as its own vnum again, so the index's counts stay right
            kit.renumber(obj, vnum)
        obj.extract()

    def flags(*fs: ExtraFlag | ContainerFlag) -> Callable[[Object], None]:
        def put(obj: Object) -> None:
            for f in fs:
                set_flag(obj, f, True)

        return put

    for type_ in (ItemType.CONTAINER, ItemType.HATCH, ItemType.VEHICLE):
        state(f"a closed {type_.label}", type_, flags(ContainerFlag.CLOSED))
        state(f"a locked {type_.label}", type_, flags(ContainerFlag.CLOSED, ContainerFlag.LOCKED))
        state(f"a sheathed {type_.label}", type_, flags(ExtraFlag.SHEATH, ContainerFlag.CLOSED))
    state("something buried", None, flags(ExtraFlag.BURIED))
    state("something thrown", None, flags(ExtraFlag.THROW))
    state("a duplicate", None, flags(ExtraFlag.DUPLICATE))

    def heavy(weight: int) -> Callable[[Object], None]:
        def put(obj: Object) -> None:
            set_flag(obj, ExtraFlag.BURIED, True)
            obj.weight = weight

        return put

    old_spot2 = att.skill(Skill.SPOT)
    att.set_skill_base(Skill.SPOT, 200)  # spots it, whatever the roll
    for w in (5, 20, 500, 5000):
        state(f"something of {w} buried and spotted", None, heavy(w))
    att.set_skill_base(Skill.SPOT, old_spot2)

    def sat_on(obj: Object) -> None:
        assert cast.helper is not None
        obj.sitting = cast.helper

    state("something sat on", None, sat_on)

    def posted(to: bool, kind: int) -> Callable[[Object], None]:
        def put(obj: Object) -> None:
            obj.posttype = kind
            if to:
                obj.posted_to = obj

        return put

    for to in (False, True):
        for kind in (0, 1):
            state(f"a post of kind {kind}{' posted to something' if to else ''}", None, posted(to, kind))

    def as_vnum(vnum: int, value0: int = 0, weight: int = 3) -> Callable[[Object], None]:
        def put(obj: Object) -> None:
            kit.renumber(obj, obj_vnum(vnum))
            obj.value[VAL_OTHER_GRADE] = value0
            obj.weight = weight

        return put

    for q in range(10):
        state(f"a crafted thing of quality {q}", None, as_vnum(255, q))
    for v in (11, 79, 3423, 3424):
        state(f"object {v}", None, as_vnum(v))

    def growing(water: int, maturity: int, mature: bool = False) -> Callable[[Object], None]:
        def put(obj: Object) -> None:
            obj.type_flag = ItemType.PLANT
            obj.value[VAL_WATERLEVEL] = water
            obj.value[VAL_MATURITY] = maturity
            set_flag(obj, ExtraFlag.MATURE, mature)

        return put

    state("a dead plant", None, growing(-10, 0))
    for m in range(8):
        state(f"a plant of maturity {m}", None, growing(0, m))
    state("a mature plant", None, growing(0, 3, True))

    def in_garden(obj: Object) -> None:
        growing(0, 3)(obj)
        kit.room_set_flag(g, ARENA, RoomFlag.GARDEN1, True)  # once it's a plant: a garden vaporizes anything else

    state("a plant in a garden", None, in_garden)
    kit.room_set_flag(g, ARENA, RoomFlag.GARDEN1, False)

    def food(whole: int, left: int) -> Callable[[Object], None]:
        def put(obj: Object) -> None:
            obj.type_flag = ItemType.FOOD
            obj.foob = whole
            obj.value[VAL_FOOD_FOODVAL] = left

        return put

    for whole, left in ((8, 1), (8, 3), (8, 6), (8, 8), (8, 9), (2, 1), (2, 2), (2, 3), (0, 0)):
        state(f"food of {left} in {whole}", None, food(whole, left))

    def typed(type_: ItemType, **values: int) -> Callable[[Object], None]:
        def put(obj: Object) -> None:
            obj.type_flag = type_
            for k, v in values.items():
                obj.value[int(k[1:])] = v

        return put

    state("an endless light", None, typed(ItemType.LIGHT, v2=-1))
    state("a light of 5 hours", None, typed(ItemType.LIGHT, v2=5))
    for fuel in (50, 150, 250):
        state(f"controls with {fuel} fuel", None, typed(ItemType.CONTROL, v2=fuel))

    def note(text: str) -> Callable[[Object], None]:
        def put(obj: Object) -> None:
            obj.type_flag = ItemType.NOTE
            obj.action_description = text

        return put

    state("a blank note", None, note(""))
    state("a written note", None, note("Meet me at the yard.\r\n"))
    for type_ in (ItemType.DRINK_CONTAINER, ItemType.SPELLBOOK, ItemType.SCROLL, ItemType.BOARD):
        state(f"a {type_.label}", None, typed(type_))
    assert VAL_LIGHT_HOURS == 2  # the light's hours are value 2, as typed() sets them
    att.set_skill_base(Skill.SPOT, old_spot)


def show_characters(att: Character) -> None:
    """How a mob and a player look in the room (the list) and looked at, in each position, at each health, and with
    each of the flags and states those show."""
    g = att.world
    from dbat.commands.informative.show import list_char_to_char, look_at_char

    kit.clear_arena(g, att, cast.helper)

    def show(label: str, who: Character) -> None:
        for seeing in (False, True):
            _viewer(att, seeing)
            _label(att, f"{label} in the room{' (immortal)' if seeing else ''}")
            list_char_to_char(_room_people_list(g), att)
            _label(att, f"{label} looked at{' (immortal)' if seeing else ''}")
            look_at_char(who, att)
        _viewer(att, False)

    def each_state(who: Character, what: str) -> None:
        for pos in Position:
            if pos is Position.FIGHTING:
                continue
            who.position = pos
            show(f"{what} {pos.label}", who)
        who.position = Position.STANDING
        for tenths in range(11):
            who.restore_vitals(False)
            who.lose_health_percent(tenths / 10 + 0.01 if tenths else 0, 1)
            show(f"{what} at {10 - tenths} tenths", who)
        who.restore_vitals(False)
        for f in (AffFlag.FLYING, AffFlag.SANCTUARY, AffFlag.FIRESHIELD, AffFlag.METAMORPH, AffFlag.HAYASA,
                  AffFlag.BLIND, AffFlag.INVISIBLE, AffFlag.HIDE):  # fmt: skip
            set_flag(who, f, True)
            show(f"{what} {f.label}", who)
            if f is AffFlag.FLYING:
                who.altitude = 2
                show(f"{what} high in the air", who)
                who.altitude = 1
            set_flag(who, f, False)
        who.charge = 100
        show(f"{what} charging", who)
        who.charge = 0
        who.feature = "A scar crosses $s face."
        show(f"{what} with a feature", who)
        who.feature = ""

    m = _mob(g)
    each_state(m, "a mob")
    m.long_descr = ""
    show("a mob with no long description", m)
    _gone(m)
    assert cast.helper is not None
    helper = cast.helper
    each_state(helper, "a player")
    set_flag(helper, PlayerFlag.SPIRAL, True)
    show("a player spinning", helper)
    set_flag(helper, PlayerFlag.SPIRAL, False)
    _player_bodies(att, helper, show)
    _player_looks(att, helper)
    _mob_states(att, show)


def _player_bodies(att: Character, helper: Character, show: Callable[[str, Character], None]) -> None:
    """A player looked at with each limb broken, cybernetic and gone, no head, each tail, an icer's forms, disguised,
    of each age beside the tester, and wearing and wielding things."""
    g = att.world
    from dbat.consts import SECS_PER_MUD_YEAR, Limb, WearSlot

    cyber = {Limb.RIGHT_ARM: PlayerFlag.CRARM, Limb.LEFT_ARM: PlayerFlag.CLARM, Limb.RIGHT_LEG: PlayerFlag.CRLEG,
             Limb.LEFT_LEG: PlayerFlag.CLLEG}  # fmt: skip
    for limb, flag in cyber.items():
        for label, condition, cybernetic in (("broken", 30, False), ("cybernetic", 30, True), ("gone", 0, False)):
            helper.set_limb(limb, condition)
            set_flag(helper, flag, cybernetic)
            show(f"a player with the {limb.label} {label}", helper)
        helper.set_limb(limb, 100)
        set_flag(helper, flag, False)
    set_flag(helper, PlayerFlag.HEAD, False)
    show("a player with no head", helper)
    set_flag(helper, PlayerFlag.HEAD, True)
    old_race = helper.race
    for race in (Race.SAIYAN, Race.HALFBREED, Race.ICER, Race.BIO):
        helper.race = race
        for flag in (PlayerFlag.STAIL, PlayerFlag.TAIL, PlayerFlag.TAILHIDE):
            was = has_flag(helper, PlayerFlag.STAIL)
            for on in (False, True):
                set_flag(helper, flag, on)
                show(f"a {race.name} {'with' if on else 'without'} {flag.name}", helper)
            set_flag(helper, flag, was if flag is PlayerFlag.STAIL else False)
    helper.race = Race.ICER
    for form in (PlayerFlag.TRANS4, PlayerFlag.TRANS3):  # (TRANS3 last: it crashed until S2 was fixed)
        set_flag(helper, form, True)
        show(f"an icer in {form.name}", helper)
        set_flag(helper, form, False)
    helper.race = old_race
    set_flag(helper, PlayerFlag.DISGUISED, True)
    show("a player disguised", helper)
    set_flag(helper, PlayerFlag.DISGUISED, False)
    old_birth = helper.time.birth
    for years in (-40, -27, -17, -12, -7, -3, -1, 1, 3, 7, 12, 17, 27, 40):
        helper.time.birth = att.time.birth - years * SECS_PER_MUD_YEAR
        show(f"a player {abs(years)} years {'younger' if years < 0 else 'older'}", helper)
    helper.time.birth = old_birth
    worn = kit.wearing(helper, "item70 sheath", WearSlot.BODY)
    set_flag(worn, ExtraFlag.SHEATH, True)
    blade = g.read_object(obj_vnum(70))
    assert blade is not None
    worn.inventory.add(blade)
    held = kit.wearing(helper, "item70 blade", WearSlot.WIELD)
    show("a player wearing a sheath and wielding", helper)
    set_flag(helper, PlayerFlag.THANDW, True)
    show("a player wielding with both hands", helper)
    set_flag(helper, PlayerFlag.THANDW, False)
    old_keen = att.skill(Skill.KEEN_SIGHT)
    att.set_skill_base(Skill.KEEN_SIGHT, 200)
    show("a player looked at keenly", helper)
    att.set_skill_base(Skill.KEEN_SIGHT, old_keen)
    for thing in (held, worn):
        thing.extract()


def _player_looks(att: Character, helper: Character) -> None:
    """A player in the room, of each race, by each distinguishing feature, at a few heights."""
    g = att.world
    from dbat.commands.informative.show import list_char_to_char
    from dbat.consts.appearance import DistinguishingFeature

    old = (helper.race, helper.distfea, helper.height, helper.weight, helper.sex)
    for race in Race.all():
        for feature in DistinguishingFeature:
            for height, weight in ((30, 10), (60, 20), (150, 30), (190, 70), (230, 90), (260, 110), (300, 150)):
                helper.race, helper.distfea, helper.height, helper.weight = race, feature, height, weight
                _label(att, f"a {race.name} by {feature.label} at {height} and {weight}")
                list_char_to_char(_room_people_list(g), att)
    set_flag(helper, PlayerFlag.OOZARU, True)
    for feature in DistinguishingFeature:
        for height, weight in ((100, 50), (170, 90), (190, 110), (230, 130)):
            helper.race, helper.distfea, helper.height, helper.weight = Race.SAIYAN, feature, height, weight
            _label(att, f"an oozaru by {feature.label} at {height} and {weight}")
            list_char_to_char(_room_people_list(g), att)
    set_flag(helper, PlayerFlag.OOZARU, False)
    helper.sex = Sex.NEUTRAL
    _label(att, "a neutral player")
    list_char_to_char(_room_people_list(g), att)
    helper.race, helper.distfea, helper.height, helper.weight, helper.sex = old


def _mob_states(att: Character, show: Callable[[str, Character], None]) -> None:
    """A mob listening in, in a water barrier, outlined in fire, grappled and absorbed by the tester and by another,
    sparring with them and another, and fighting while sitting or asleep."""
    g = att.world

    assert cast.helper is not None
    other = cast.helper
    m = _mob(g)
    m.long_descr = ""  # shown by its states, not its long description
    m.listenroom = g.at(301)
    show("a mob listening in", m)
    m.listenroom = NOWHERE
    set_flag(m, AffFlag.SANCTUARY, True)
    m.set_skill_base(Skill.AQUA_BARRIER, 50)
    show("a mob in a water barrier", m)
    set_flag(m, AffFlag.SANCTUARY, False)
    m.set_skill_base(Skill.AQUA_BARRIER, 0)
    for who, name in ((att, "the tester"), (other, "another")):
        m.grappled = who
        show(f"a mob grappled by {name}", m)
        m.grappled = None
        m.absorbby = who
        show(f"a mob absorbed by {name}", m)
        m.absorbby = None
        set_flag(m, MobFlag.SPAR, True)
        m.fighting = who
        show(f"a mob sparring with {name}", m)
        set_flag(m, MobFlag.SPAR, False)
        for pos in (Position.STANDING, Position.SITTING, Position.SLEEPING):
            m.position = pos
            show(f"a mob {pos.label} fighting {name}", m)
        m.position = Position.STANDING
        m.fighting = None
    _gone(m)


# ---- spells' affects (systems/magic.py) ----


def spell_affects(att: Character) -> None:
    """mag_affects() for every spell, on the tester and on the helper, then what each has."""
    from dbat.systems.magic import mag_affects

    assert cast.helper is not None
    for spell in Spell:
        for victim in (att, cast.helper):
            _label(att, f"{spell.name} on {'self' if victim is att else 'the helper'}")
            mag_affects(30, att, victim, spell)
            for af in victim.affected:
                att.send(f"  {af.type.name if af.type else 'none'} {af.location.name} {af.modifier} {af.duration}\r\n")
            while victim.affected:
                victim.remove_affect(victim.affected[0])


# ---- the wizards' views (commands/wizard/info.py) ----


def zone_commands_listed(att: Character) -> None:
    """The zone commands of the tester's room, as `zcheck` lists them: one of each letter, with and without its if-flag,
    and one the list doesn't know."""
    g = att.world
    from dbat.commands.wizard.info import _list_zone_commands_room  # pyright: ignore[reportPrivateUsage]
    from dbat.consts import ScriptType
    from dbat.legacy.reset_commands import ResetCommand, give_commands

    arena = g.room(ARENA)
    assert arena is not None and arena.zone is not None
    zone = arena.zone
    here = ARENA.value
    mob, obj = ScriptType.MOB.id, ScriptType.OBJECT.id

    def c(letter: str, if_flag: bool, a1: int, a2: int = 0, a3: int = 0, a4: int = 0, a5: int = 0, s1: str = "",
          s2: str = "") -> ResetCommand:  # fmt: skip
        return ResetCommand(letter, if_flag, a1, a2, a3, a4, a5, 0, s1, s2)

    old = arena.resets
    for if_flag in (False, True):
        commands = [
            c("M", if_flag, 300, 9, here, 2, 50),
            c("G", if_flag, 302, 5, 0, 0, 25),
            c("E", if_flag, 300, 9, 16, 0, 75),
            c("O", if_flag, 3034, 9, here, 1, 10),
            c("P", if_flag, 302, 9, 3034, 0, 20),
            c("R", if_flag, here, 300),
            c("D", if_flag, here, 2, 0),
            c("D", if_flag, here, 2, 1),
            c("D", if_flag, here, 2, 2),
            c("T", if_flag, mob, 300, here),
            c("T", if_flag, obj, 301, here),
            c("V", if_flag, mob, 0, here, s1="mood", s2="grim"),
            c("X", if_flag, here),
        ]
        arena.resets = []
        give_commands(zone, commands, mud_log)
        _label(att, f"zone commands{' with if-flags' if if_flag else ''}")
        _list_zone_commands_room(att, ARENA)
    _label(att, "no zone commands")
    arena.resets = []
    _list_zone_commands_room(att, ARENA)
    arena.resets = old


# ---- sensing (systems/graph.py) ----


def sense_track(att: Character) -> None:
    """do_track() (the sense command) without the skill and suppressing; on a foe; scanning the planet for a player at
    each alignment and power; and by name: no one, untrackable, an android, too weak, here, a step away, unreachable,
    and (as a master) on another planet."""
    g = att.world
    from dbat.consts import Direction
    from dbat.entities.room import Exit
    from dbat.harness.legacy_api import room_set_dir_option
    from dbat.systems.graph import do_track
    from dbat.vnum import room_vnum

    kit.clear_arena(g, att, cast.helper)
    assert cast.helper is not None
    helper = cast.helper

    def track(label: str, arg: str, times: int = 1) -> None:
        for n in range(times):
            _label(att, f"{label} #{n}" if times > 1 else label)
            do_track(att, arg)

    track("without the skill", "")
    att.set_skill_base(Skill.SENSE, 60)
    att.suppression = 10
    track("suppressing", "")
    att.suppression = 0
    track("no one named, not fighting", "")

    m = _mob(g)
    m.name = keyword = "quarry"
    att.fighting = m
    track("a foe", "")
    set_flag(m, AffFlag.NOTRACK, True)
    track("an untrackable foe", "")
    set_flag(m, AffFlag.NOTRACK, False)
    att.fighting = None

    arena = g.room(ARENA)
    assert arena is not None
    kit.room_set_flag(g, ARENA, RoomFlag.EARTH, True)
    for align in (600, 500, 499, 300, 100, 0, -100, -300, -600):
        helper.alignment = align
        track(f"a scan, the helper at {align}", "scan")
    helper.alignment = 0
    for times in (3, 1000, 1, 0):
        helper.basepl = max(1, att.basepl * times // 10)
        helper.restore_vitals(False)
        track(f"a scan, the helper at {times} tenths of my power", "scan")
    kit.room_set_flag(g, ARENA, RoomFlag.EARTH, False)
    track("a scan off any planet", "scan")

    track("no one by that name", "zzyzx")
    set_flag(m, AffFlag.NOTRACK, True)
    track("someone untrackable", keyword)
    set_flag(m, AffFlag.NOTRACK, False)
    strong = m.basepl
    m.basepl = 1
    m.restore_vitals(False)
    track("someone too weak, here", keyword, 2)
    m.basepl = strong
    m.restore_vitals(False)
    track("someone here", keyword, 6)

    yard = room_vnum(302)
    exit_ = Exit()
    exit_.to_room = g.at(yard)
    room_set_dir_option(g, ARENA, Direction.NORTH, exit_)
    kit.moved(m, yard)
    track("someone a step north", keyword, 6)
    m.basepl = 1
    m.restore_vitals(False)
    track("someone too weak, elsewhere", keyword)
    m.basepl = strong
    m.restore_vitals(False)
    room_set_dir_option(g, ARENA, Direction.NORTH, None)
    track("someone with no way there", keyword, 4)

    att.set_skill_base(Skill.SENSE, 100)
    there = g.room(yard)
    assert there is not None
    for flag in (RoomFlag.EARTH, RoomFlag.NAMEK, RoomFlag.ARLIA):
        kit.room_set_flag(g, yard, flag, True)
        track(f"a master sensing someone on {flag.label}", keyword)
        kit.room_set_flag(g, yard, flag, False)
    track("a master sensing someone on no planet", keyword, 2)
    _gone(m)
    att.set_skill_base(Skill.SENSE, 0)


PARTS: dict[str, Callable[..., object]] = {
    "mob_talk_sweep": mob_talk_sweep,
    "sense_track": sense_track,
    "show_characters": show_characters,
    "show_objects": show_objects,
    "spell_affects": spell_affects,
    "zone_commands_listed": zone_commands_listed,
}
