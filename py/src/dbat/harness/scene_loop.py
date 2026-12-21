"""The setups of py/tests/scenes/loop_more.scenes (PORT_HISTORY.md §8.18): the main loop's services, run straight from a
scene with the world in a state no command reaches, so each of their branches is in the techniques reference.

Most are sweeps: one scene walks through many states, runs the service in each, and tells the tester what came of it,
one line a state, so a change anywhere in the service changes the transcript."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from dbat.consts import (
    VAL_CONTAINER_CORPSE,
    VAL_HATCH_OUTSIDE,
    VAL_OTHER_GRADE,
    AffFlag,
    BonusTrait,
    Condition,
    PlayerFlag,
    Position,
    RoomFlag,
    Sector,
    Sex,
    Sky,
)
from dbat.entities import Character, Object
from dbat.entities.flags import has_flag, set_flag
from dbat.harness import scene_kit as kit
from dbat.harness.legacy_api import room_contents, room_people
from dbat.harness.scene_kit import ARENA, cast
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.systems.local_limits import gain_condition, gain_exp, gain_exp_regardless, gain_level, point_update
from dbat.util.log import mud_log
from dbat.vnum import mob_vnum, obj_vnum, room_vnum

__all__ = ["PARTS"]

_BEDS = (19090, 19091, 19092, 19093)  # the regeneration beds and tanks, and a seat that's none of them


def _tired(ch: Character) -> None:
    """ch at a tenth of each vital, fed, sober, not idle, standing, sitting on nothing."""
    ch.restore_vitals(False)
    ch.lose_health_percent(0.9, 1)
    ch.lose_ki_percent(0.9, 0)
    ch.lose_stamina_percent(0.9, 0)
    for c, v in ((Condition.HUNGER, 24), (Condition.THIRST, 24), (Condition.DRUNK, 0)):
        ch.set_condition(c, v)
    ch.timer = 0
    ch.position = Position.STANDING
    _stand_up(ch)


def _stand_up(ch: Character) -> None:
    if ch.sits is not None:
        ch.sits.sitting = None
        ch.sits = None


def _sit_on(ch: Character, vnum: int) -> Object:
    g = ch.world
    kit.stock(g, [obj_vnum(vnum)])
    seat = g.read_object(obj_vnum(vnum))
    assert seat is not None
    from dbat.harness.legacy_api import obj_to_room

    obj_to_room(seat, ch.location.vnum)
    ch.sits = seat
    seat.sitting = ch
    return seat


def _no_idling(g: GameWorld) -> None:
    """Nobody idles off to the void (idling has its own scene)."""
    for ch in g.each_character():
        ch.timer = 0


def _report(ch: Character, label: str) -> None:
    ch.send(f"{label}: pl {ch.current_power_level()} ki {ch.current_ki()} st {ch.current_stamina()}\r\n")


def _sweep(ch: Character, states: Iterable[tuple[str, Callable[[], None]]], times: int = 1) -> None:
    """For each state: ch tired, put in the state, a point_update() (times over, from the same state, for what is left
    to chance), and what ch has then."""
    g = ch.world
    for label, put in states:
        for _ in range(times):
            _no_idling(g)
            _tired(ch)
            put()
            point_update(g)
            _report(ch, label)
            _stand_up(ch)


def upkeep_positions(att: Character) -> None:
    """point_update()'s regeneration in each position, on nothing and on each bed."""

    def state(pos: Position, bed: int | None) -> Callable[[], None]:
        def put() -> None:
            att.position = pos
            if bed is not None:
                _sit_on(att, bed)

        return put

    positions = (Position.STANDING, Position.FIGHTING, Position.SLEEPING, Position.RESTING, Position.SITTING)
    _sweep(att, ((f"{p.label} on {b or 'nothing'}", state(p, b)) for p in positions for b in (None, *_BEDS)))


def upkeep_races(att: Character) -> None:
    """point_update()'s regeneration for each race, standing and asleep, in a regeneration room and out of one."""
    g = att.world
    old = att.race

    def state(race: Race, pos: Position, regen: bool) -> Callable[[], None]:
        def put() -> None:
            att.race = race
            att.position = pos
            kit.room_set_flag(g, ARENA, RoomFlag.REGEN, regen)

        return put

    _sweep(
        att,
        (
            (f"{r.name} {p.label}{' regen' if regen else ''}", state(r, p, regen))
            for r in Race.all()
            for p in (Position.STANDING, Position.SLEEPING, Position.SITTING)
            for regen in (False, True)
        ),
    )
    att.race = old
    kit.room_set_flag(g, ARENA, RoomFlag.REGEN, False)


def upkeep_places(att: Character) -> None:
    """point_update()'s regeneration as the weather, the room and the character's own state change it."""
    g = att.world
    room = g.room(ARENA)
    assert room is not None
    old_race, old_sex, old_sky = att.race, att.sex, g.weather_info.sky

    def race(r: Race) -> Callable[[], None]:
        return lambda: setattr(att, "race", r)

    def flag(f: PlayerFlag) -> Callable[[], None]:
        return lambda: set_flag(att, f, True)

    def both(*puts: Callable[[], None]) -> Callable[[], None]:
        def put() -> None:
            for p in puts:
                p()

        return put

    def rain() -> None:
        g.weather_info.sky = Sky.RAINING

    def tank() -> None:
        set_flag(att, PlayerFlag.HEALT, True)
        _sit_on(att, 65)

    def wrecked() -> None:
        att.set_bonus(BonusTrait.DESTROYER, 1)
        room.dmg = 100

    states: list[tuple[str, Callable[[], None]]] = [
        ("kanassan in the rain", both(race(Race.KANASSAN), rain)),
        ("arlian female outside", both(race(Race.ARLIAN), lambda: setattr(att, "sex", Sex.FEMALE))),
        ("hoshijin in star phase", both(race(Race.HOSHIJIN), lambda: setattr(att, "starphase", 2))),
        ("healing in a tank", tank),
        ("with regeneration 50", lambda: setattr(att, "regen", 50)),
        ("absorbing", flag(PlayerFlag.ABSORB)),
        ("in fury", flag(PlayerFlag.FURY)),
        ("a destroyer in a wrecked room", wrecked),
    ]
    for label, put in states:
        _sweep(att, [(label, put)])
        att.race, att.sex, att.starphase, att.regen = old_race, old_sex, 0, 0
        set_flag(att, PlayerFlag.HEALT, False)
        set_flag(att, PlayerFlag.ABSORB, False)
        set_flag(att, PlayerFlag.FURY, False)
        att.set_bonus(BonusTrait.DESTROYER, 0)
        room.dmg = 0
        g.weather_info.sky = old_sky


def upkeep_effects(att: Character) -> None:
    """point_update()'s timers and effects that wear off or take hold, each from a fresh start."""
    from dbat.consts import Limb

    ailments = (AffFlag.SHOCKED, AffFlag.MBREAK, AffFlag.CURSE, AffFlag.PARALYZE, AffFlag.PARA, AffFlag.BLIND)

    def healthy_asleep() -> None:
        att.set_bonus(BonusTrait.HEALTHY, 1)
        att.position = Position.SLEEPING
        for a in ailments:
            set_flag(att, a, True)

    def late_sleeper() -> None:
        att.set_bonus(BonusTrait.LATE, 1)
        att.position = Position.SLEEPING
        att.restore_vitals(False)

    def aff(a: AffFlag) -> Callable[[], None]:
        return lambda: set_flag(att, a, True)

    def saiyan_ssj() -> None:
        att.race = Race.SAIYAN
        set_flag(att, PlayerFlag.TRANS1, True)
        att.absorbs = 299

    def tailless(race: Race) -> Callable[[], None]:
        def put() -> None:
            att.race = race
            set_flag(att, PlayerFlag.STAIL, False)
            set_flag(att, PlayerFlag.TAIL, False)
            att.tail_growth = 9

        return put

    def dull() -> None:
        att.real_abils.wis = 2
        att.real_abils.intel = 2

    def no_telepathy() -> None:
        att.set_skill_base(Skill.TELEPATHY, 0)
        att.real_abils.intel = 100

    def limb(which: Limb, condition: int, pos: Position, bandaged: bool) -> Callable[[], None]:
        def put() -> None:
            att.set_limb(which, condition)
            att.position = pos
            set_flag(att, PlayerFlag.BANDAGED, bandaged)

        return put

    def barrier() -> None:
        set_flag(att, AffFlag.SANCTUARY, True)
        att.barrier = att.maximum_ki() // 2

    def aura(ki: bool) -> Callable[[], None]:
        def put() -> None:
            set_flag(att, PlayerFlag.AURALIGHT, True)
            if ki:
                att.restore_ki(False)

        return put

    def kaioken() -> None:
        att.kaioken = 3
        att.set_skill_base(Skill.KAIOKEN, 10)

    def tank(charge: int, full: bool) -> Callable[[], None]:
        def put() -> None:
            set_flag(att, PlayerFlag.HEALT, True)
            _sit_on(att, 65).healcharge = charge
            if full:
                att.restore_vitals(False)
                att.lose_health_percent(0.001, 1)

        return put

    def resting_spent() -> None:
        att.position = Position.RESTING
        att.lose_life_force_percent(0.5, 0)

    def dying_of_poison() -> None:
        set_flag(att, AffFlag.POISON, True)
        att.lose_health_percent(0.99, 1)
        att.poisonby = cast.helper

    states: list[tuple[str, Callable[[], None]]] = [
        ("healthy asleep, ailing", healthy_asleep),
        ("a late sleeper, rested", late_sleeper),
        ("burned", aff(AffFlag.BURNED)),
        ("knocked out", aff(AffFlag.KNOCKED)),
        ("with a fireshield", aff(AffFlag.FIRESHIELD)),
        ("with a zanzoken", aff(AffFlag.ZANZOKEN)),
        ("poisoned", aff(AffFlag.POISON)),
        ("a super saiyan nearly mastered", saiyan_ssj),
        ("a saiyan with no tail", tailless(Race.SAIYAN)),
        ("an icer with no tail", tailless(Race.ICER)),
        ("a bio with no tail", tailless(Race.BIO)),
        ("with no wits", dull),
        ("untaught in telepathy", no_telepathy),
        ("a broken right arm, asleep", limb(Limb.RIGHT_ARM, 45, Position.SLEEPING, False)),
        ("a broken left leg, resting, bandaged", limb(Limb.LEFT_LEG, 48, Position.RESTING, True)),
        ("a hurt left arm, sitting", limb(Limb.LEFT_ARM, 70, Position.SITTING, False)),
        ("a nearly healed right leg, asleep", limb(Limb.RIGHT_LEG, 98, Position.SLEEPING, False)),
        ("behind a barrier", barrier),
        ("lighting an aura", aura(True)),
        ("lighting an aura, spent", aura(False)),
        ("in kaioken", kaioken),
        ("ensnared", aff(AffFlag.ENSNARED)),
        ("blessed", aff(AffFlag.BLESS)),
        ("in a spent healing tank", tank(1, False)),
        ("in a healing tank, nearly healed", tank(20, True)),
        ("healing without a tank", lambda: set_flag(att, PlayerFlag.HEALT, True)),
        ("resting, life force spent", resting_spent),
        ("dying of poison", dying_of_poison),
    ]
    old_race = att.race
    for label, put in states:
        _sweep(att, [(label, put)], times=8 if label.startswith("healthy") else 4)
        att.race = old_race
        for b in (BonusTrait.HEALTHY, BonusTrait.LATE):
            att.set_bonus(b, 0)
        for a in (*ailments, AffFlag.BURNED, AffFlag.FIRESHIELD, AffFlag.ZANZOKEN, AffFlag.POISON, AffFlag.KNOCKED,
                  AffFlag.SANCTUARY, AffFlag.ENSNARED, AffFlag.BLESS):  # fmt: skip
            set_flag(att, a, False)
        for f in (PlayerFlag.AURALIGHT, PlayerFlag.HEALT, PlayerFlag.BANDAGED):
            set_flag(att, f, False)
        att.kaioken = att.barrier = 0
        att.poisonby = None
        set_flag(att, PlayerFlag.TRANS1, False)
        set_flag(att, PlayerFlag.FPSSJ, False)
        att.real_abils.wis = att.real_abils.intel = 12
        for which in Limb:
            att.set_limb(which, 100)


def gains(att: Character) -> None:
    """gain_exp(), gain_level(), gain_exp_regardless() and gain_condition() in their cases, each told to the tester."""
    g = att.world
    from dbat.consts import WearSlot

    def tell(label: str) -> None:
        att.send(f"{label}: level {att.total_level()} exp {att.exp}\r\n")

    gain_exp(att, 1000)
    tell("1000 gained")
    gain_exp(att, -50000)
    tell("50000 lost")
    kit.stock(g, [obj_vnum(1127)])
    booster = g.read_object(obj_vnum(1127))
    assert booster is not None
    att.equipment.equip(booster, WearSlot.SHOULDERS)
    gain_exp(att, 1000)
    tell("1000 gained with the booster")
    att.exp = 10**9
    gain_level(att, None)
    tell("a level gained")
    gain_exp_regardless(att, 10**10)
    tell("gained regardless")
    for race in (Race.HUMAN, Race.KANASSAN, Race.ANDROID, Race.HALFBREED):
        att.race = race
        att.level = 100
        gain_exp(att, 100000)
        tell(f"a level 100 {race.name}")
    reader = cast.helper
    assert reader is not None
    for level, reader_level in ((100, 100), (50, 60), (50, 90)):  # a mind reader near enough, and one too far
        att.level, reader.level = level, reader_level
        att.mindlink, att.linker = reader, False
        gain_exp(att, 100000)
        tell(f"read at level {level} by level {reader_level}")
    att.mindlink = None
    att.set_condition(Condition.DRUNK, 1)
    gain_condition(att, Condition.DRUNK, -1)
    set_flag(att, PlayerFlag.WRITING, True)
    gain_condition(att, Condition.HUNGER, -1)
    set_flag(att, PlayerFlag.WRITING, False)


def upkeep_hazards(att: Character) -> None:
    """point_update()'s hazards of the room: deep water, no air, space, lava; and a house, which relaxes."""
    g = att.world
    from dbat.harness.legacy_api import room_set_geffect, room_set_sector_type

    room = g.room(ARENA)
    assert room is not None
    old_sector, old_weight = room.sector_type, att.carry_weight

    def water(carrying: int) -> Callable[[], None]:
        def put() -> None:
            room_set_sector_type(g, ARENA, Sector.WATER)
            att.carry_weight = carrying

        return put

    def sunken(ki: bool, space: bool) -> Callable[[], None]:
        def put() -> None:
            if space:
                kit.room_set_flag(g, ARENA, RoomFlag.SPACE, True)
            else:
                room_set_sector_type(g, ARENA, Sector.UNDERWATER)
            if ki:
                att.restore_ki(False)
            else:
                att.lose_ki_percent(1, 0)

        return put

    def lava(health: float) -> Callable[[], None]:
        def put() -> None:
            room_set_geffect(g, ARENA, 6)
            att.lose_health_percent(health, 1)

        return put

    def relaxing(count: int, house: bool) -> Callable[[], None]:
        def put() -> None:
            att.relax_count = count
            kit.room_set_flag(g, ARENA, RoomFlag.HOUSE, house)

        return put

    states: list[tuple[str, Callable[[], None]]] = [
        ("swimming light", water(0)),
        ("swimming laden", water(10**9)),
        ("underwater, ki to spare", sunken(True, False)),
        ("underwater, no ki", sunken(False, False)),
        ("in space, ki to spare", sunken(True, True)),
        ("in space, no ki", sunken(False, True)),
        ("on lava", lava(0)),
        ("on lava, nearly dead", lava(0.99)),
        ("in a house", relaxing(0, True)),
        ("relaxed long ago", relaxing(500, False)),
        ("relaxed a while ago", relaxing(300, False)),
        ("relaxed lately", relaxing(10, False)),
    ]
    for label, put in states:
        _sweep(att, [(label, put)], times=2)
        room_set_sector_type(g, ARENA, old_sector)
        room_set_geffect(g, ARENA, 0)
        for f in (RoomFlag.SPACE, RoomFlag.HOUSE):
            kit.room_set_flag(g, ARENA, f, False)
        att.carry_weight = old_weight
        att.relax_count = 0


def upkeep_idling(att: Character) -> None:
    """point_update()'s idle players: one pulled into the void, and another, Idler, rented out and extracted."""
    g = att.world
    from dbat.consts import AdminLevel
    from dbat.harness import th

    play = g.config_info.play
    idler = th.th_player(g, "Idler", AdminLevel.MORTAL)
    att.timer = play.idle_void
    idler.timer = play.idle_rent_time
    idler.was_in_room = idler.location  # in the void already
    point_update(g)
    att.send(f"after the void: in {att.location.vnum!s}; Idler {'gone' if idler.desc is None else 'here'}\r\n")


def upkeep_characters(att: Character) -> None:
    """point_update()'s pass over everyone: a ki fighter's charge, the incapacitated, a staff member's timer, and the
    lights and timers of what a player wears and carries."""
    g = att.world
    from dbat.consts import VAL_LIGHT_HOURS, VAL_LIGHT_TIME, AdminLevel, FightPreference, ItemType, WearSlot

    att.preference = FightPreference.KI
    att.restore_vitals(False)
    att.charge = 0
    point_update(g)
    att.send(f"charge: {att.charge}\r\n")
    for hours in (2, 1, 5):
        kit.stock(g, [obj_vnum(19094)])
        light = g.read_object(obj_vnum(19094))
        assert light is not None
        light.type_flag = ItemType.LIGHT
        light.value[VAL_LIGHT_HOURS] = hours
        light.value[VAL_LIGHT_TIME] = 0 if hours != 5 else 2
        att.equipment.equip(light, WearSlot.LIGHT)
        point_update(g)
        att.send(f"light: {light.value[VAL_LIGHT_HOURS]} hours {light.value[VAL_LIGHT_TIME]} time\r\n")
        light.leave()
        light.extract()
    timed = g.read_object(obj_vnum(19094))
    assert timed is not None
    timed.timer = 3
    att.inventory.add(timed)
    point_update(g)
    att.send(f"carried timer: {timed.timer}\r\n")
    att.position = Position.INCAPACITATED
    point_update(g)
    att.position = Position.STANDING
    att.admlevel = AdminLevel.IMPLEMENTOR
    att.timer = 0
    point_update(g)
    att.send(f"staff timer: {att.timer}\r\n")


def upkeep_objects(att: Character) -> None:
    """point_update()'s pass over the objects: corpses rotting (carried, on the ground, an android's), ice melting
    (carried, on the ground, a glacial wall in and out of lava), portals and flares burning out, timers running out,
    rent-free things left lying about, a hatch following its ship, and a healing tank recharging."""
    g = att.world
    from dbat.consts import VAL_HATCH_DEST, ExtraFlag, ItemType
    from dbat.harness.legacy_api import obj_to_room, room_set_geffect

    def made(vnum: int, name: str = "thing") -> Object:
        kit.stock(g, [obj_vnum(vnum)])
        obj = g.read_object(obj_vnum(vnum))
        assert obj is not None
        obj.name = obj.short_description = name
        return obj

    def corpse(name: str, timer: int, carried: bool) -> Object:
        c = made(19095, name)
        c.type_flag = ItemType.CONTAINER
        c.value[VAL_CONTAINER_CORPSE] = 1  # a corpse
        c.timer = timer
        c.inventory.add(made(19096, "a tooth"))
        if carried:
            att.inventory.add(c)
        else:
            obj_to_room(c, ARENA)
        return c

    things: list[Object] = []
    for timer in (6, 5, 3, 2, 1):
        things.append(corpse("corpse", timer, False))
    things.append(corpse("corpse", 1, True))
    things.append(corpse("android corpse", 1, False))
    for where, weight in (("carried", 500), ("carried", 1), ("ground", 500), ("ground", 1)):
        ice = made(19097, "a block of ice")
        set_flag(ice, ExtraFlag.ICE, True)
        ice.weight = weight
        if where == "carried":
            att.inventory.add(ice)
        else:
            obj_to_room(ice, ARENA)
    for geffect, weight in ((0, 1000), (3, 1000), (0, 1)):
        wall = made(79, "a glacial wall")
        set_flag(wall, ExtraFlag.ICE, True)
        wall.weight = weight
        wall.cost = 1
        obj_to_room(wall, ARENA)
        room_set_geffect(g, ARENA, geffect)
        for _ in range(4):
            _no_idling(g)
            point_update(g)
    room_set_geffect(g, ARENA, 0)
    portal = made(19098, "a portal")
    portal.type_flag = ItemType.PORTAL
    portal.timer = 1
    obj_to_room(portal, ARENA)
    flare = made(1306, "flare")
    flare.timer = 1
    obj_to_room(flare, ARENA)
    timed = made(19099, "an egg timer")
    timed.timer = 1
    obj_to_room(timed, ARENA)
    norent = made(19100, "a rent-free thing")
    set_flag(norent, ExtraFlag.NORENT, True)
    norent.lload = g.now() - 1000
    obj_to_room(norent, ARENA)
    hatch = made(19101, "a hatch")
    hatch.type_flag = ItemType.HATCH
    hatch.value[VAL_HATCH_DEST] = 19102
    ship = made(19102, "a ship")
    ship.type_flag = ItemType.VEHICLE
    obj_to_room(ship, ARENA)
    obj_to_room(hatch, ARENA)
    tank = made(65, "a healing tank")
    tank.healcharge = 5
    obj_to_room(tank, ARENA)
    for _ in range(3):
        _no_idling(g)
        point_update(g)
    att.send(f"tank charge: {tank.healcharge}, hatch at {hatch.value[VAL_HATCH_OUTSIDE]}\r\n")


def weather_days(att: Character) -> None:
    """weather_and_time() hour by hour through days across the month: sunrise and sunset, the full moon on its dates
    (a saiyan with a tail turning oozaru and back), the Eldritch Star's three phases (a hoshijin), and the year
    turning over."""
    g = att.world
    from dbat.systems.weather import weather_and_time

    t = g.time_info
    att.level = 2
    att.race = Race.SAIYAN
    set_flag(att, PlayerFlag.STAIL, True)
    kit.room_set_flag(g, ARENA, RoomFlag.EARTH, True)  # under the moon
    for day, month in ((19, 3), (20, 3), (21, 3), (22, 3), (10, 3), (15, 3), (29, 11)):
        t.day, t.month, t.hours = day, month, 0
        oozaru = has_flag(att, PlayerFlag.OOZARU)
        for _ in range(24):
            weather_and_time(g, True)
            if has_flag(att, PlayerFlag.OOZARU) != oozaru:
                oozaru = not oozaru
                att.send(f"oozaru {'true' if oozaru else 'false'} at {t.hours}:00 on day {t.day}\r\n")
        att.send(f"day {t.day} month {t.month} year {t.year}\r\n")
    att.race = Race.HOSHIJIN
    for day in (0, 10, 18, 25):
        t.day, t.hours = day, 4
        weather_and_time(g, True)
        att.send(f"star phase at day {day}: {att.starphase}\r\n")
    t.hours = 3
    weather_and_time(g, False)  # an hour that passes without the sky's turn
    att.race = Race.HUMAN
    set_flag(att, PlayerFlag.STAIL, False)
    kit.room_set_flag(g, ARENA, RoomFlag.EARTH, False)


def weather_skies(att: Character) -> None:
    """The weather's change from every sky, at pressures from the lowest to the highest, in and out of season."""
    g = att.world
    from dbat.systems.weather import weather_and_time

    w, t = g.weather_info, g.time_info
    for month in (3, 10):
        for sky in (Sky.CLOUDLESS, Sky.CLOUDY, Sky.RAINING, Sky.LIGHTNING):
            for pressure in (960, 980, 1000, 1020, 1040):
                for _ in range(3):
                    w.sky, w.pressure, w.change, t.month, t.hours = sky, pressure, 0, month, 10
                    weather_and_time(g, True)
                    att.send(f"{sky.name} at {pressure} in month {month}: {w.sky.name} at {w.pressure}\r\n")


def weather_plants(att: Character) -> None:
    """Plants in a garden as the hours pass: watered and growing, ripening, drying, withering, dead."""
    g = att.world
    from dbat.consts import VAL_GROWTH, VAL_MATGOAL, VAL_MATURITY, VAL_MAXMATURE, VAL_WATERLEVEL, ItemType
    from dbat.harness.legacy_api import obj_to_room
    from dbat.systems.weather import weather_and_time

    kit.room_set_flag(g, ARENA, RoomFlag.GARDEN1, True)
    plants: list[Object] = []
    for water, growth, goal, maturity, most in ((5, 0, 3, 0, 2), (5, 2, 3, 1, 2), (5, 0, 3, 2, 2), (-1, 0, 3, 0, 2),
                                                (-9, 0, 3, 0, 2), (-20, 0, 3, 0, 2)):  # fmt: skip
        kit.stock(g, [obj_vnum(19103)])
        plant = g.read_object(obj_vnum(19103))
        assert plant is not None
        plant.short_description = "a plant"
        plant.type_flag = ItemType.PLANT
        for slot, v in ((VAL_WATERLEVEL, water), (VAL_GROWTH, growth), (VAL_MATGOAL, goal), (VAL_MATURITY, maturity),
                        (VAL_MAXMATURE, most)):  # fmt: skip
            plant.value[slot] = v
        obj_to_room(plant, ARENA)
        plants.append(plant)
    carried = g.read_object(obj_vnum(19103))
    assert carried is not None
    carried.type_flag = ItemType.PLANT
    att.inventory.add(carried)  # carried, it doesn't grow
    for _ in range(2):
        weather_and_time(g, False)
    for p in plants:
        att.send(
            f"plant: water {p.value[VAL_WATERLEVEL]} growth {p.value[VAL_GROWTH]} maturity {p.value[VAL_MATURITY]}\r\n"
        )
    kit.room_set_flag(g, ARENA, RoomFlag.GARDEN1, False)


def soil_growth(att: Character) -> None:
    """Seedlings planted (garden ... plant) in soil of quality 0, 1 and 7, watered as they need it, grown to maturity:
    the goal each stage and how many garden checks it takes."""
    g = att.world
    from dbat.commands.interpreter import command_interpreter
    from dbat.consts import VAL_MATGOAL, VAL_MATURITY, VAL_MAXMATURE, VAL_WATERLEVEL
    from dbat.harness.legacy_api import char_to_room
    from dbat.systems.weather import _grow_plants  # pyright: ignore[reportPrivateUsage]

    for quality in (0, 1, 7):
        kit.clear_arena(g, att, None)
        plant = kit.gardening(att, 100)
        assert plant is not None
        plant.leave()
        att.inventory.add(plant)  # (planted from the inventory)
        if att.location.vnum != ARENA:
            att.leave()
            char_to_room(att, ARENA)
        kit.carries_as(att, obj_vnum(254), "item70 shovel")
        kit.carries_as(att, obj_vnum(255), "item70 soil").value[VAL_OTHER_GRADE] = quality
        for _ in range(10):  # (until it's in the ground: a clumsy dig fails)
            att.wait = 0
            att.restore_stamina(False)  # (each dig tires: rested before the next)
            command_interpreter(att, "garden seedling plant")
            if plant.location.vnum == ARENA:
                break
        checks = 0
        while plant.value[VAL_MATURITY] < plant.value[VAL_MAXMATURE] and checks < 5000:
            plant.value[VAL_WATERLEVEL] = max(plant.value[VAL_WATERLEVEL], 100)
            _grow_plants(g)
            checks += 1
        att.send(
            f"soil {quality}: goal {plant.value[VAL_MATGOAL]}, maturity {plant.value[VAL_MATURITY]} of "
            f"{plant.value[VAL_MAXMATURE]} after {checks} checks\r\n"
        )
    kit.room_set_flag(g, ARENA, RoomFlag.GARDEN1, False)


def zone_resets(att: Character) -> None:
    """Zone.reset() over a table of every command: mobs and objects loaded to their limits and their rooms' limits,
    given, worn and put inside others, removed, doors set, triggers and variables attached, the if-flag chains, and
    each error that disables a command; then the rooms' own resets (an aura fading, lava cooling, floods receding,
    damage rebuilt)."""
    g = att.world
    from dbat.consts import ScriptType, Sector
    from dbat.harness.legacy_api import room_set_geffect, room_set_sector_type
    from dbat.legacy.reset_commands import ResetCommand, give_commands
    from dbat.vnum import zone_vnum

    zone = g.zone(zone_vnum(4))
    assert zone is not None
    mob, obj, room = ScriptType.MOB.id, ScriptType.OBJECT.id, ScriptType.ROOM.id

    def c(letter: str, if_flag: int, a1: int, a2: int = 0, a3: int = 0, a4: int = 0, a5: int = 0, s1: str = "",
          s2: str = "") -> ResetCommand:  # fmt: skip
        return ResetCommand(letter, bool(if_flag), a1, a2, a3, a4, a5, 0, s1, s2)

    commands = [
        c("G", 0, 302, 5, -1),  # no mob yet: disabled
        c("E", 0, 300, 5, 1),  # no mob yet: disabled
        c("M", 0, 300, 9, 302, 0, 100),  # a 100% chance against it: not loaded
        c("G", 1, 302, 5),  # skipped: the last failed
        c("M", 0, 300, 9, 302, 1),  # loaded, a room limit of 1
        c("M", 0, 300, 9, 302, 1),  # the room's limit met: taken away again
        c("M", 0, 301, 9, 302),
        c("G", 1, 302, 9),
        c("E", 1, 300, 9, 16),  # worn
        c("E", 1, 300, 9, 99),  # no such place
        c("T", 1, mob, 300),
        c("V", 1, mob, 0, 0, s1="mood", s2="grim"),
        c("M", 0, 302, 9, 303),
        c("V", 1, mob, 0, 0, s1="mood", s2="calm"),  # a mob with no script
        c("O", 0, 3034, 9, 302, 1),  # a room limit of 1
        c("O", 0, 3034, 9, 302, 1),  # met: taken away again
        c("O", 0, 300, 9, -1),  # loaded nowhere
        c("P", 1, 302, 9, 3034),
        c("T", 1, obj, 301),
        c("V", 1, obj, 0, 0, s1="charge", s2="full"),
        c("O", 0, 300, 9, 302),
        c("V", 1, obj, 0, 0, s1="charge", s2="none"),  # an object with no script
        c("P", 0, 302, 9, 99999),  # no such container: disabled
        c("R", 0, 302, 300),
        c("D", 0, 301, 2, 1),
        c("D", 0, 301, 2, 2),
        c("D", 0, 301, 2, 0),
        c("D", 0, 301, 5, 1),  # no such door: disabled
        c("T", 0, room, 310, 302),
        c("V", 0, room, 0, 302, s1="lit", s2="yes"),
        c("V", 0, room, 0, 303, s1="lit", s2="no"),  # a room with no script
        c("V", 0, room, 0, 99999, s1="lit", s2="no"),  # no such room
        c("X", 0, 0),  # no such command: disabled
        c("*", 0, 0),
    ]
    rooms = [room for v in range(301, 306) if (room := g.room(room_vnum(v))) is not None]
    old = zone.room_vnums, [room.resets for room in rooms]
    zone.room_vnums = {room.number for room in rooms}
    for room_ in rooms:
        room_.resets = []
    give_commands(zone, commands, mud_log)
    r2, r3, r4, r5 = (g.room(room_vnum(v)) for v in (302, 303, 304, 305))
    assert r2 is not None and r3 is not None and r4 is not None and r5 is not None
    set_flag(r2, RoomFlag.AURA, True)
    r2.dmg = 120
    r3.dmg, r4.dmg, r5.dmg = 60, 5, 1
    room_set_geffect(g, room_vnum(303), -3)
    room_set_geffect(g, room_vnum(304), -1)
    room_set_sector_type(g, room_vnum(305), Sector.LAVA)
    for _ in range(3):
        zone.reset()
        att.send(
            f"reset: {len(list(g.each_character()))} characters, {len(list(g.each_object()))} objects; damage {r2.dmg} "
            f"{r3.dmg} {r4.dmg} {r5.dmg}\r\n"
        )
    zone.room_vnums, resets = old
    for room_, its_own in zip(rooms, resets, strict=True):
        room_.resets = its_own


def zone_updates(att: Character) -> None:
    """zone_update(): a minute's ageing, a zone queued when it's due, reset when it's empty (or whatever its mode),
    left queued while a player is in it, and an immortal with nohassle not counting as one."""
    g = att.world
    from dbat.consts import AdminLevel, PrefFlag
    from dbat.systems.zone_reset import zone_update
    from dbat.vnum import zone_vnum

    zone = g.zone(zone_vnum(3))
    assert zone is not None
    old = zone.age, zone.lifespan, zone.reset_mode
    resets = [(room, room.resets) for room in zone.rooms()]
    for room, _ in resets:
        room.resets = []
    every = g.config_info.ticks.pulse_zone
    for mode, staff in ((1, False), (1, True), (2, False), (0, False)):
        zone.reset_mode, zone.lifespan, zone.age = mode, 2, 1
        att.admlevel = AdminLevel.GREATER_GOD if staff else AdminLevel.MORTAL
        set_flag(att, PrefFlag.NOHASSLE, staff)
        for _ in range(60 // max(every, 1) + 2):
            zone_update(g)
        att.send(f"mode {mode}{' (staff)' if staff else ''}: age {zone.age}, queued {g.reset_q.count(zone.number)}\r\n")
        g.reset_q.clear()
    zone.age, zone.lifespan, zone.reset_mode = old
    for room, its_own in resets:
        room.resets = its_own
    att.admlevel = AdminLevel.MORTAL
    set_flag(att, PrefFlag.NOHASSLE, False)


def mob_behaviours(att: Character) -> None:
    """mobile_activity() for mobs in the states its checks turn on: a special procedure that's gone, an aggressive mob
    against a hidden player and a flying one, a mob held by an absorber, one that keeps to its zone, and a mob that
    remembers the tester."""
    g = att.world
    from dbat.consts import MobFlag
    from dbat.harness import scene_kit as k
    from dbat.systems.mobact import mobile_activity
    from dbat.vnum import mob_vnum

    def mob(*flags: MobFlag) -> Character:
        m = g.read_mobile(mob_vnum(310))
        assert m is not None
        from dbat.harness.legacy_api import char_to_room

        char_to_room(m, ARENA)
        for f in flags:
            set_flag(m, f, True)
        return m

    gone = mob(MobFlag.SPEC)
    proto = g.mob_proto(gone.nr)
    assert proto is not None
    old_func = proto.func
    proto.func = None
    keeper = mob(MobFlag.STAY_ZONE)
    angry = mob(MobFlag.AGGRESSIVE)
    angry.level = 20
    held = mob()
    assert cast.helper is not None
    k.absorbed_by(held, cast.helper)
    memory = mob(MobFlag.MEMORY)
    memory.mob_specials.memory.add(att.idnum)
    for hidden, flying in ((True, False), (False, True), (False, False)):
        set_flag(att, AffFlag.HIDE, hidden)
        set_flag(att, AffFlag.FLYING, flying)
        for _ in range(4):
            mobile_activity(g)
    set_flag(att, AffFlag.HIDE, False)
    set_flag(att, AffFlag.FLYING, False)
    proto.func = old_func
    att.send(f"mobs: {', '.join(m.display_name() for m in (gone, keeper, angry, held, memory))}\r\n")


def wishes(att: Character) -> None:
    """The wish system's seconds: Shenron rising, speaking and leaving as his count runs down, with both wishes made
    cutting it short; and, wished on too selfishly, breaking into the seven shadow dragons."""
    g = att.world
    from dbat.consts import SHADOW_DRAGON1_VNUM
    from dbat.harness import scene_kit as k
    from dbat.systems.shenron import shenron_tick
    from dbat.vnum import mob_vnum

    dragon = cast.helper
    assert dragon is not None
    k.before_shenron(att, dragon)
    g.SELFISHMETER = 0
    g.DRAGONC = 301
    for _ in range(302):
        shenron_tick(g)
    att.send(f"count {g.DRAGONC}, shenron {'true' if g.SHENRON else 'false'}\r\n")
    k.before_shenron(att, dragon, 2)
    g.DRAGONC = 100
    shenron_tick(g)
    att.send(f"both wishes made: count {g.DRAGONC}\r\n")
    for v in range(7):
        k.mob_stock(g, mob_vnum(SHADOW_DRAGON1_VNUM.value + v))
    for v in (302, 303, 304):
        kit.room_set_flag(g, room_vnum(v), RoomFlag.EARTH, True)
    k.before_shenron(att, dragon)
    g.SELFISHMETER = 10
    shenron_tick(g)
    att.send(f"scattered: {', '.join(str(getattr(g, f'SHADOW_DRAGON{n}').vnum) for n in range(1, 8))}\r\n")


def forged_summons(att: Character) -> None:
    """Shenron summoned with all seven real dragon balls and a forged one star, carried before and then after the
    real one star: which balls are used up."""
    g = att.world
    from dbat.commands.interpreter import command_interpreter
    from dbat.consts import ExtraFlag
    from dbat.harness.legacy_api import room_set_sector_type

    kit.room_set_flag(g, ARENA, RoomFlag.EARTH, True)
    room_set_sector_type(g, ARENA, Sector.FIELD)
    for forged_first in (True, False):
        for obj in list(att.inventory):
            obj.leave()
            obj.extract()
        if forged_first:
            kit.dragon_balls(att, [1], 1)
        kit.dragon_balls(att, [1, 2, 3, 4, 5, 6, 7])
        if not forged_first:
            kit.dragon_balls(att, [1], 1)
        att.wait = 0
        command_interpreter(att, "summon")
        left = [f"{obj.item_number}{' forged' if has_flag(obj, ExtraFlag.FORGED) else ''}" for obj in att.inventory]
        att.send(f"forged {'first' if forged_first else 'last'}: left {', '.join(left) or 'nothing'}\r\n")


def flex_the_clumsy(att: Character, victim: Character) -> None:
    """Flex on a clumsy victim whose agility (affected) is 60 to 69: refused once it would pass 70."""
    from dbat.commands.interpreter import command_interpreter
    from dbat.harness.legacy_api import char_to_room

    kit.focuses(att, 100)
    if victim.location.vnum != att.location.vnum:
        victim.leave()
        char_to_room(victim, att.location.vnum)
    victim.set_bonus(BonusTrait.CLUMSY, 1)
    for dex in (60, 63, 65, 69):
        victim.remove_affects_setting(AffFlag.FLEX)
        set_flag(victim, AffFlag.FLEX, False)
        victim.real_abils.dex = dex
        victim.affect_total()
        att.restore_vitals(False)
        att.wait = 0
        command_interpreter(att, "focus flex namek")  # (the victim, by their race: unintroduced)
        att.send(f"agility {dex}: flexed {'true' if has_flag(victim, AffFlag.FLEX) else 'false'}\r\n")


def heal_oneself(att: Character) -> None:
    """A healer healing themselves: burned and thirsting, then suppressed to 30% with health at half."""
    from dbat.commands.interpreter import command_interpreter

    att.set_skill_base(Skill.HEAL, 100)
    att.lose_health(att.current_power_level() // 2, 0)
    set_flag(att, AffFlag.BURNED, True)
    att.assign_affect(AffFlag.HYDROZAP, None, 3, 0, 0, 0, 0, 0, 0)
    for _ in range(5):  # (until it takes)
        att.wait = 0
        command_interpreter(att, "heal self")
        if not has_flag(att, AffFlag.BURNED):
            break
    att.send(f"burned {'true' if has_flag(att, AffFlag.BURNED) else 'false'}\r\n")
    att.restore_vitals(False)
    att.suppression = 30
    att.lose_health(att.effective_maximum_power_level() // 2, 0)
    att.wait = 0
    command_interpreter(att, "heal self")


def multiform_clone(att: Character) -> None:
    """A multiform clone of someone with a hurt left leg and a transformation class: what it takes of them."""
    from dbat.commands.interpreter import command_interpreter
    from dbat.consts import Limb

    att.set_skill_base(Skill.MULTIFORM, 100)
    kit.mob_stock(att.world, mob_vnum(25))
    att.set_limb(Limb.LEFT_LEG, 40)
    att.set_limb(Limb.RIGHT_ARM, 70)
    att.transclass = 2
    att.wait = 0
    command_interpreter(att, "multiform split")
    for clone in room_people(att.world, att.location.vnum):
        if clone.original is att:
            limbs = " ".join(str(clone.limb(limb)) for limb in Limb)
            att.send(f"clone: limbs {limbs}, transclass {clone.transclass}; original's {att.transclass}\r\n")


def adrenaline_short(att: Character) -> None:
    """An arlian trading half their stamina's worth, with base stamina and base powerlevel far apart."""
    from dbat.commands.interpreter import command_interpreter

    att.race = Race.ARLIAN
    for basepl, basest in ((att.basest * 4, att.basest), (att.basest // 4, att.basest)):
        att.restore_vitals(False)
        att.basepl = basepl
        att.wait = 0
        command_interpreter(att, "adrenaline ki 50")
        att.send(f"base pl {basepl}, base st {basest}: stamina {att.current_stamina()}\r\n")


def broken_machines(att: Character) -> None:
    """broken_update(): gravity generators and ATMs on the ground at every state of disrepair, over many passes."""
    g = att.world
    from dbat.consts import VAL_ALL_HEALTH
    from dbat.entities.object_utils import broken_update
    from dbat.harness.legacy_api import obj_to_room

    kit.stock(g, [obj_vnum(11), obj_vnum(3034)])
    for vnum in (11, 3034):
        for health in (5, 30, 60, 90, 100):
            machine = g.read_object(obj_vnum(vnum))
            assert machine is not None
            machine.value[VAL_ALL_HEALTH] = health
            obj_to_room(machine, ARENA)
    carried = g.read_object(obj_vnum(11))
    assert carried is not None
    att.inventory.add(carried)
    for _ in range(12):
        broken_update(g)
    room = g.room(ARENA)
    assert room is not None
    att.send(f"gravity {room.gravity}\r\n")


def affects_wearing_off(att: Character) -> None:
    """affect_update(): affects counting down, wearing off with their message, a spell's two affects ending as one,
    a skill's ending silently, and hayasa taking its speed boost with it."""
    g = att.world
    from dbat.consts import Apply
    from dbat.skills import Spell
    from dbat.systems.magic import affect_update

    att.assign_affect(AffFlag.HAYASA, Spell.HAYASA, 0, 0, 0, 0, 0, 0, 0)
    att.speedboost = 5
    att.assign_affect(AffFlag.BLESS, Spell.BLESSED, 0, 0, 0, 0, 0, 0, 0)
    att.assign_affect(AffFlag.BLESS, Spell.BLESSED, 0, 0, 0, 0, 0, 0, 0)
    att.assign_affect(AffFlag.ZANZOKEN, Skill.ZANZOKEN, 0, 0, 0, 0, 0, 0, 0)
    att.assign_affect(AffFlag.BLIND, Spell.BLINDNESS, 2, 0, 0, 0, 0, 0, 0)
    att.assign_affect(AffFlag.SANCTUARY, None, -1, 0, 0, 0, 0, 0, 0)
    for _ in range(4):
        affect_update(g)
        att.send(f"affects: {len(list(att.affected))}, speed boost {att.speedboost}\r\n")
    del Apply


def auction_lots(att: Character) -> None:
    """The auction room's lots: one whose time is up taken away, one still running left."""
    g = att.world
    from dbat.harness.legacy_api import obj_to_room
    from dbat.systems.auction import expire_auction_lots
    from dbat.systems.spec_procs import AUCTION_ROOM, AUCTION_TIME

    kit.room_stock(g, AUCTION_ROOM)
    kit.stock(g, [obj_vnum(19104)])
    for started in (g.now() - AUCTION_TIME - 1, g.now()):
        lot = g.read_object(obj_vnum(19104))
        assert lot is not None
        lot.aucter = 1
        lot.aucTime = started
        obj_to_room(lot, AUCTION_ROOM)
    expire_auction_lots(g)
    att.send(f"lots left: {len(list(room_contents(g, AUCTION_ROOM)))}\r\n")


def player_ticks(att: Character) -> None:
    """tick_players(): the day's interest and player count coming due, the top lists' countdown, and each player's tick
    in the states it looks at (cooldowns ending, a carried, defended or blocked partner gone elsewhere, a seat left
    behind, the radar ready, a self-destruct readied, a combo dropped, an overflow logged); and an absorbing android
    switched into."""
    g = att.world
    from dbat.consts import PlayerFlag
    from dbat.systems.player_tick import tick_players

    def tick(label: str) -> None:
        tick_players(g)
        att.send(f"{label}\r\n")

    g.INTERESTTIME = g.now() - 1
    att.bank_gold = 1000
    tick("interest due")
    g.TOPCOUNTDOWN = 2
    tick("the top lists' countdown")
    att.con_cooldown, att.con_sdcooldown = 1, 5
    tick("cooldowns ending")
    att.ping = 1
    set_flag(att, PlayerFlag.PILOTING, True)
    tick("the radar ready")
    set_flag(att, PlayerFlag.PILOTING, False)
    set_flag(att, PlayerFlag.SELFD, True)
    att.set_skill_base(Skill.SELF_DESTRUCT, 100)
    tick("a self-destruct readied")
    for f in (PlayerFlag.SELFD, PlayerFlag.SELFD2):
        set_flag(att, f, False)
    att.overf = True
    att.spam = 3
    tick("an overflow")
    att.backstabcool = 2
    set_flag(att, AffFlag.CURSE, True)
    tick("cursed, a backstab cooling")
    set_flag(att, AffFlag.CURSE, False)
    _switched_absorbing(att, tick)


def _switched_absorbing(att: Character, tick: Callable[[str], None]) -> None:
    """The tester switched into an android mob that is absorbing the helper: the tick's NPC branch."""
    g = att.world
    from dbat.harness.legacy_api import char_to_room
    from dbat.vnum import mob_vnum

    d, helper = att.desc, cast.helper
    assert d is not None and helper is not None
    android = g.read_mobile(mob_vnum(310))
    assert android is not None
    char_to_room(android, ARENA)
    android.race = Race.ANDROID
    android.lose_ki_percent(0.5, 0)
    android.absorbing, helper.absorbby = helper, android
    d.character, d.original, android.desc, att.desc = android, att, d, None
    for _ in range(6):
        tick("switched, absorbing")
    d.character, d.original, att.desc, android.desc = att, None, d, None
    android.absorbing, helper.absorbby = None, None


def uid_stats(att: Character) -> None:
    """The heartbeat's hourly log of the DG ids used."""
    from dbat.dg.registry import log_id_stats

    log_id_stats(att.world)


def heartbeat_all(att: Character) -> None:
    """The heartbeat at pulse 0, where every beat is due: the hourly and daily ones too, and autosave (on, its minute
    come round), saving a house."""
    g = att.world
    from dbat.loop.heartbeat import HEARTBEAT
    from dbat.structs import House

    csd = g.config_info.csd
    csd.auto_save = True
    g.mins_since_crashsave = csd.autosave_time - 1
    g.houses.append(House(vnum=ARENA, owner=att.idnum))
    _no_idling(g)
    HEARTBEAT.run(g, 0)
    att.send(f"autosaved: {'true' if g.mins_since_crashsave == 0 else 'false'}\r\n")


PARTS: dict[str, Callable[..., object]] = {
    "affects_wearing_off": affects_wearing_off,
    "auction_lots": auction_lots,
    "broken_machines": broken_machines,
    "gains": gains,
    "heartbeat_all": heartbeat_all,
    "mob_behaviours": mob_behaviours,
    "player_ticks": player_ticks,
    "uid_stats": uid_stats,
    "upkeep_characters": upkeep_characters,
    "upkeep_effects": upkeep_effects,
    "upkeep_hazards": upkeep_hazards,
    "upkeep_idling": upkeep_idling,
    "upkeep_objects": upkeep_objects,
    "upkeep_places": upkeep_places,
    "upkeep_positions": upkeep_positions,
    "upkeep_races": upkeep_races,
    "weather_days": weather_days,
    "soil_growth": soil_growth,
    "weather_plants": weather_plants,
    "weather_skies": weather_skies,
    "wishes": wishes,
    "forged_summons": forged_summons,
    "flex_the_clumsy": flex_the_clumsy,
    "heal_oneself": heal_oneself,
    "multiform_clone": multiform_clone,
    "adrenaline_short": adrenaline_short,
    "zone_resets": zone_resets,
    "zone_updates": zone_updates,
}
