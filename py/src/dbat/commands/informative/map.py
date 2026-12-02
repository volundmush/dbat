"""The map, scan and search, as libs/dbat/src/commands/informative/map.cpp (split from act.informative.c): the small
map beside the exits (gen_map), the area map, scan, and searching a room or a direction."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.base import Command, Name
from dbat.consts import (
    SECT_CITY,
    SECT_DESERT,
    SECT_FIELD,
    SECT_FLYING,
    SECT_FOREST,
    SECT_HILLS,
    SECT_IMPORTANT,
    SECT_INSIDE,
    SECT_MOUNTAIN,
    SECT_SHOP,
    SECT_SPACE,
    SECT_WATER_NOSWIM,
    SECT_WATER_SWIM,
    AdminLevel,
    Direction,
    ExitFlag,
    Position,
    act_to,
)
from dbat.entities import Character
from dbat.entities.flags import has_flag, set_flag
from dbat.entities.room_utils import room_get_dir_option, room_of, room_sect, room_sunken
from dbat.net.messages import act, act_msgs, act_target
from dbat.races import Race
from dbat.skills import Skill
from dbat.structs import GameWorld
from dbat.util.formatting import str_format
from dbat.vnum import room_vnum

__all__ = ["CmdMap", "CmdScan", "gen_map", "search_in_direction", "search_room"]


def _terrain_bonus(g: GameWorld, ch: Character) -> float:
    """The terrain bonus for search_room - Iovan 12/16/2012."""
    from dbat.consts import RoomFlag

    bonus = 0.0
    sect = room_sect(g, ch.in_room)
    if sect == SECT_FOREST:
        bonus += 0.5
    elif sect == SECT_SPACE:
        bonus += -0.5
    elif sect == SECT_WATER_NOSWIM:
        bonus += 0.25
    elif sect == SECT_MOUNTAIN:
        bonus += 0.1
    else:
        bonus += 0.0
    if has_flag(room_of(g, ch.in_room), RoomFlag.SPACE):
        bonus += -0.5
    return bonus


_FOUND_HIDING = act_msgs("@YYou find @y$N@Y hiding nearby!@n", "@y$n@Y has found your hiding spot!@n",
                         "@y$n@Y has found @y$N's@Y hiding spot!@n", True)  # fmt: skip


def search_room(g: GameWorld, ch: Character) -> None:
    """Finding hidden people in a room with search - Iovan 12/16/2012. (perc and prob are ints: each step with a
    decimal in it is truncated, as C++ stores it.)"""
    from dbat import consts as c
    from dbat.entities.iterate import room_contents, room_people
    from dbat.net.messages import act_triple
    from dbat.util.rng import rand_number

    perc = int(ch.aff_abils.intel * 0.6 + ch.skill(Skill.SPOT) + ch.skill(Skill.SEARCH)
               + ch.skill(Skill.LISTEN))  # fmt: skip
    found = 0
    bonus = 1.0
    terrain = 1.0
    if ch.current_stamina() < ch.maximum_stamina() * 0.001:
        ch.send("You do not have enough stamina.\r\n")
        return
    if ch.skill(Skill.SENSE):
        bonus += ch.skill(Skill.SENSE) * 0.01
    ch.reveal_hiding(0)
    act(g, "@y$n@Y begins searching the room carefully.@n", True, ch, None, None, act_target(act_to.room))
    ch.wait = c.PULSE_1SEC

    for vict in room_people(g, ch.in_room):
        if has_flag(vict, c.AffFlag.HIDE) and vict is not ch:
            if vict.suppression >= 1:
                perc = int(perc * (vict.suppression * 0.01))
            prob = int(vict.aff_abils.dex + vict.aff_abils.intel * 0.6 + vict.skill(Skill.HIDE)
                       + vict.skill(Skill.MOVE_SILENTLY))  # fmt: skip
            if has_flag(vict, c.AffFlag.LIQUEFIED):
                prob = int(prob * 1.5)
            if ch.race is Race.MUTANT and (ch.genome[0] == 4 or ch.genome[1] == 4):
                perc += 5
            if vict.race is Race.MUTANT and (vict.genome[0] == 5 or vict.genome[1] == 5):
                prob += 10
            terrain += _terrain_bonus(g, vict)
            if perc * bonus >= prob * terrain:  # Found them.
                act_triple(g, _FOUND_HIDING, ch, None, vict)
                vict.reveal_hiding(4)
                found += 1

    for obj in room_contents(g, ch.in_room):
        if c.ExtraFlag.BURIED in obj.extra_flags and perc * bonus > rand_number(g, 50, 200):
            act(
                g, "@YYou uncover @y$p@Y, which had been burried here.@n", True, ch, obj, None, act_target(act_to.actor)
            )
            act(g, "@y$n@Y uncovers @y$p@Y, which had burried here.@n", True, ch, obj, None, act_target(act_to.room))
            set_flag(obj, c.ExtraFlag.BURIED, False)
            found += 1
    ch.lose_stamina_percent(0.001, 0)
    if found == 0:
        ch.send("You find nothing hidden.\r\n")


# Where each of the eight flat directions is on the map, from the room drawn; up, down, in and out aren't drawn.
_MAP_STEPS: tuple[tuple[int, int] | None, ...] = (
    (0, -1), (1, 0), (0, 1), (-1, 0), None, None,
    (-1, -1), (1, -1), (1, 1), (-1, 1), None, None,
)  # fmt: skip

# A room's glyph by its sector; lava (any ground effect) marks some as their lava glyph. Failing all, '-'.
_SECTOR_GLYPHS = (
    (SECT_INSIDE, "i", "2"),  # quirk: lava inside is drawn as lava on a plain
    (SECT_FIELD, "p", "2"),
    (SECT_DESERT, "!", "7"),
    (SECT_CITY, "(", "1"),
    (SECT_FOREST, "f", "6"),
    (SECT_MOUNTAIN, "^", "5"),
    (SECT_HILLS, "h", "3"),
    (SECT_FLYING, "s", "s"),
    (SECT_WATER_NOSWIM, "`", "`"),
    (SECT_WATER_SWIM, "+", "+"),
    (SECT_SHOP, "&", "&"),
    (SECT_IMPORTANT, "*", "*"),
)


def _room_glyph(g: GameWorld, room: room_vnum | None) -> str:
    if room_sunken(g, room):
        return "="
    sect = room_sect(g, room)
    found = next(((glyph, lava) for s, glyph, lava in _SECTOR_GLYPHS if s == sect), None)
    if found is None:
        return "-"
    r = room_of(g, room)
    return found[1] if (r.geffect if r is not None else 0) >= 1 else found[0]


def _map_draw_room(g: GameWorld, area: list[list[str]], x: int, y: int, rnum: room_vnum | None) -> None:
    """Draws the rooms around rnum, which is at x, y: a closed door ('8'), or the room it opens on."""
    for door in Direction:
        exit_ = room_get_dir_option(g, rnum, door)
        step = _MAP_STEPS[door.id]
        if exit_ is None or exit_.to_room is None or step is None:
            continue
        row, column = y + step[1], x + step[0]
        if ExitFlag.CLOSED in exit_.exit_info:
            if ExitFlag.SECRET not in exit_.exit_info:
                area[row][column] = "8"
            continue
        glyph = _room_glyph(g, exit_.to_room)
        if door == Direction.WEST and glyph == "2" and room_sect(g, exit_.to_room) == SECT_INSIDE:
            row, column = y + 1, x  # quirk: lava inside, to the west, is drawn to the south
        area[row][column] = glyph


class CmdMap(Command):
    names = ("map",)
    min_position = Position.STANDING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        gen_map(g, ch, 1)


# The map's glyphs as they are shown, in the order they are replaced.
_GLYPH_COLOURS = (
    ("x", "@RX"), ("&", "@m$"), ("*", "@m#"), ("+", "@c~"), ("s", "@CS"), ("i", "@wI"), ("(", "@WC"), ("^", "@DM"),
    ("h", "@yH"), ("`", "@BW"), ("=", "@bU"), ("p", "@GP"), ("f", "@gF"), ("!", "@YD"), ("-", "@w:"),
    # lava
    ("1", "@4@YC@n"), ("2", "@4@YP@n"), ("3", "@4@YH@n"), ("7", "@4@YD@n"), ("5", "@4@YM@n"), ("6", "@4@YF@n"),
    # closed doors
    ("8", "@1 @n"),
)  # fmt: skip

# The key beside each line of the small map
_MAP_KEY = (
    "    @WC: City, @wI@W: Inside, @GP@W: Plain@n\r\n",
    "    @gF@W: Forest, @DM@W: Mountain, @yH@W: Hills@n\r\n",
    "    @CS@W: Sky, @BW@W: Water, @bU@W: Underwater@n\r\n",
    "    @m$@W: Shop, @m#@W: Important, @YD@W: Desert@n\r\n",
    "    @c~@W: Shallow Water, @4 @n@W: Lava, @RX@W: You@n\r\n",
)


def _exit_visible(g: GameWorld, ch: Character, dir_: Direction) -> bool:
    exit_ = ch.exit(dir_)
    return exit_ is not None and ExitFlag.SECRET not in exit_.exit_info


def _exit_mark(
    g: GameWorld, ch: Character, dir_: Direction, shut: str, open_: str, shut_flag: ExitFlag = ExitFlag.CLOSED
) -> str:
    """An exit's mark beside the small map: shut, open, or blank where there's none to see."""
    if not _exit_visible(g, ch, dir_):
        return "   "
    exit_ = ch.exit(dir_)
    assert exit_ is not None
    return shut if shut_flag in exit_.exit_info else open_


def _exits_beside(g: GameWorld, ch: Character, i: int, line: str) -> str:
    """The exits beside line i of the small map."""
    if i == 2:
        return str_format("@w       @w|{}@w|           {}", _exit_mark(g, ch, Direction.NORTH, " @rN ", " @CN "), line)
    if i == 3:  # quirk: northeast is never shown shut
        return str_format("@w @w|{}@w| |{}@w| |{}@w|     {}", _exit_mark(g, ch, Direction.NORTHWEST, " @rNW", " @CNW"),
                          _exit_mark(g, ch, Direction.UP, " @yU ", " @YU "), _exit_mark(g, ch, Direction.NORTHEAST, "@rNE ", "@CNE ", ExitFlag.SECRET),
                          line)  # fmt: skip
    if i == 4:
        if _exit_visible(g, ch, Direction.INSIDE):
            inside = _exit_mark(g, ch, Direction.INSIDE, " @rI ", " @mI ")
        elif _exit_visible(g, ch, Direction.OUTSIDE):
            inside = _exit_mark(g, ch, Direction.OUTSIDE, "@rOUT", "@mOUT")
        else:
            inside = "@r{ }"
        return str_format("@w @w|{}@w| |{}@w| |{}@w|     {}", _exit_mark(g, ch, Direction.WEST, "  @rW", "  @CW"), inside,
                          _exit_mark(g, ch, Direction.EAST, "@rE  ", "@CE  "), line)  # fmt: skip
    if i == 5:  # quirk: southeast is never shown shut
        return str_format("@w @w|{}@w| |{}@w| |{}@w|     {}", _exit_mark(g, ch, Direction.SOUTHWEST, " @rSW", " @CSW"),
                          _exit_mark(g, ch, Direction.DOWN, " @yD ", " @YD "), _exit_mark(g, ch, Direction.SOUTHEAST, "@rSE ", "@CSE ", ExitFlag.SECRET),
                          line)  # fmt: skip
    return str_format("@w       @w|{}@w|           {}", _exit_mark(g, ch, Direction.SOUTH, " @rS ", " @CS "), line)


def gen_map(g: GameWorld, ch: Character, num: int) -> None:
    from dbat.util.stringutils import search_replace

    if num == 1:
        # Map Key
        ch.send("@W               @D-[@CArea Map@D]-\r\n")
        ch.send("@D-------------------------------------------@w\r\n")
        ch.send("@WC = City, @wI@W = Inside, @GP@W = Plain, @gF@W = Forest\r\n")
        ch.send("@DM@W = Mountain, @yH@W = Hills, @CS@W = Sky, @BW@W = Water\r\n")
        ch.send("@bU@W = Underwater, @m$@W = Shop, @m#@W = Important,\r\n")
        ch.send("@YD@W = Desert, @c~@W = Shallow Water, @4 @n@W = Lava,\r\n")
        ch.send("@WLastly @RX@W = You.\r\n")
        ch.send("@D-------------------------------------------\r\n")
        ch.send("@D                  @CNorth@w\r\n")
        ch.send("@D                    @c^@w\r\n")
        ch.send("@D             @CWest @c< O > @CEast@w\r\n")
        ch.send("@D                    @cv@w\r\n")
        ch.send("@D                  @CSouth@w\r\n")
        ch.send("@D                ---------@w\r\n")

    # blank the map
    area = [[" "] * 9 for _ in range(9)]
    # the room ch is in, and the rooms its open exits lead to
    _map_draw_room(g, area, 4, 4, ch.in_room)
    for door in Direction:
        exit_ = ch.exit(door)
        step = _MAP_STEPS[door.id]
        if (
            exit_ is not None
            and exit_.to_room is not None
            and ExitFlag.CLOSED not in exit_.exit_info
            and step is not None
        ):
            _map_draw_room(g, area, 4 + step[0], 4 + step[1], exit_.to_room)
    # make it obvious what room they are in
    area[4][4] = "x"

    # print out the map: the middle five lines
    for i in range(2, 7):
        row = "".join(area[i])
        line = str_format("@w                {}\r\n", row) if num == 1 else _exits_beside(g, ch, i, row)
        for glyph, shown in _GLYPH_COLOURS:
            line = search_replace(line, glyph, shown)
        if num == 1:
            ch.send(line)
        else:
            ch.send("{}{}", line, _MAP_KEY[i - 2])
    if num == 1:
        ch.send("@D                ---------@w\r\n")


def _scan_room(g: GameWorld, ch: Character, room: room_vnum | None, far: str, direction: str) -> None:
    """What ch sees of a room scanned: its name, what's in it, and its lava."""
    from dbat.commands.informative.show import list_char_to_char, list_obj_to_char
    from dbat.consts import SHOW_OBJ_LONG
    from dbat.entities.room_utils import room_get_name
    from dbat.registry import id_list
    from dbat.util.screen import C_NRM, CCCYN, CCNRM

    ch.send("@w-----------------------------------------@n\r\n")
    name = room_get_name(g, room) or "You don't think you saw what you just saw."
    ch.send("          {}{}{}: {} {}\n\r", CCCYN(g, ch, C_NRM), far, direction, name, CCNRM(g, ch, C_NRM))
    ch.send("@W          -----------------          @n\r\n")
    r = room_of(g, room)
    list_obj_to_char(g, r.contents if r is not None else id_list(), ch, SHOW_OBJ_LONG, False)
    list_char_to_char(g, r.people if r is not None else id_list(), ch)
    geffect = r.geffect if r is not None else 0
    if 1 <= geffect <= 5:
        ch.send("@rLava@w is pooling in someplaces here...@n\r\n")
    if geffect >= 6:
        ch.send("@RLava@r covers pretty much the entire area!@n\r\n")


_DIRNAMES = ("North", "East", "South", "West", "Up", "Down", "Northwest", "Northeast", "Southeast", "Southwest",
             "Inside", "Outside")  # fmt: skip


class CmdScan(Command):
    names = (Name("scan", "sca"),)
    min_position = Position.FIGHTING

    def execute(self) -> None:
        g, ch = self.g, self.ch
        from dbat.consts import AffFlag, PlayerFlag
        from dbat.entities.room_utils import room_is_dark
        from dbat.util.screen import C_BRI, CCCYN, CCMAG, CCNRM

        if ch.position < Position.SLEEPING:
            ch.send("You can't see anything but stars!\n\r")
            return
        if not ch.is_awake():
            ch.send("You must be dreaming.\n\r")
            return
        if has_flag(ch, AffFlag.BLIND):
            ch.send("You can't see a damn thing, you're blind!\n\r")
            return
        if has_flag(ch, PlayerFlag.EYEC):
            ch.send("You can't see a damned thing, your eyes are closed!\r\n")
            return
        for way in tuple(Direction)[:10]:  # (not inside and outside)
            if ch.exit(way) is None:
                continue
            if (
                room_is_dark(g, ch.in_room)
                and ch.admlevel < AdminLevel.IMMORTAL
                and not has_flag(ch, AffFlag.INFRAVISION)
            ):
                ch.send("{}: DARK\n\r", _DIRNAMES[way.id])
                continue
            if not ch.can_go(way):
                continue
            exit_ = room_get_dir_option(g, ch.in_room, way)
            assert exit_ is not None
            _scan_room(g, ch, exit_.to_room, "", _DIRNAMES[way.id])
            # and the room past it
            far = ch.exit_beyond(way)
            if far is None or far.to_room == room_vnum(0) or far.to_room is None or ExitFlag.CLOSED in far.exit_info:
                continue
            if room_is_dark(g, far.to_room):
                ch.send("{}<-> {}Far {}: Too dark to tell! {}<->{}\r\n", CCMAG(g, ch, C_BRI), CCCYN(g, ch, C_BRI), _DIRNAMES[way.id], CCMAG(g, ch, C_BRI), CCNRM(g, ch, C_BRI))  # fmt: skip
            else:
                _scan_room(g, ch, far.to_room, "Far ", _DIRNAMES[way.id])
        ch.send("@w-----------------------------------------@n\r\n")


def search_in_direction(g: GameWorld, ch: Character, dir_: Direction) -> None:
    from dbat.util.stringutils import fname

    ch.send("You search for secret doors.\r\n")
    act(g, "$n searches the area intently.", True, ch, None, None, act_target(act_to.room))
    # SEARCHING is allowed untrained
    skill_lvl = ch.skill(Skill.SEARCH)
    if ch.race is Race.TRUFFLE or ch.race is Race.HUMAN:
        skill_lvl = skill_lvl + 2
    if ch.race is Race.HALFBREED:
        skill_lvl = skill_lvl + 1
    exit_ = ch.exit(dir_)
    check = skill_lvl > (exit_.dchide if exit_ is not None else 20)
    if exit_ is None:
        ch.send("There is no exit there.\r\n")
    elif exit_.general_description and ExitFlag.SECRET not in exit_.exit_info:
        ch.send("{}", exit_.general_description)
    elif ExitFlag.SECRET not in exit_.exit_info:
        ch.send("There is a normal exit there.\r\n")
    elif ExitFlag.ISDOOR in exit_.exit_info and exit_.keyword and check:
        ch.send("There is a hidden door keyword: '{}' {}there.\r\n", fname(exit_.keyword), "" if ExitFlag.CLOSED in exit_.exit_info else "open ")  # fmt: skip
    else:
        ch.send("There is no exit there.\r\n")
