"""Looking, as libs/dbat/src/commands/informative/look.cpp (split from act.informative.c): a character's looks
(bringdesc), the exits, a room, what lies in a direction, in an object or on a target, out of a window; look, examine,
exits and autoexit."""

# ruff: noqa: E501 - made from the C++ one for one

from __future__ import annotations

from dbat.commands.command import ported
from dbat.consts import (
    DOWN,
    EAST,
    EYE_AMBER,
    EYE_AQUA,
    EYE_BLACK,
    EYE_BLUE,
    EYE_BROWN,
    EYE_CRIMSON,
    EYE_EMERALD,
    EYE_GOLD,
    EYE_GREEN,
    EYE_PINK,
    EYE_PURPLE,
    EYE_RED,
    HAIRC_BLACK,
    HAIRC_BLONDE,
    HAIRC_BLUE,
    HAIRC_BROWN,
    HAIRC_CRIMSON,
    HAIRC_GREEN,
    HAIRC_GREY,
    HAIRC_ORANGE,
    HAIRC_PINK,
    HAIRC_PURPLE,
    HAIRC_RED,
    HAIRC_SILVER,
    HAIRC_WHITE,
    HAIRL_BALD,
    HAIRL_LONG,
    HAIRL_MEDIUM,
    HAIRL_RLONG,
    HAIRL_SHORT,
    HAIRS_AFRO,
    HAIRS_CREW,
    HAIRS_CURLY,
    HAIRS_DRED,
    HAIRS_FADE,
    HAIRS_FEATHERED,
    HAIRS_MOHAWK,
    HAIRS_PLAIN,
    HAIRS_PONYTAIL,
    HAIRS_SPIKY,
    HAIRS_UNEVEN,
    INDIR,
    NORTH,
    NORTHEAST,
    NORTHWEST,
    OUTDIR,
    SKIN_AQUA,
    SKIN_BLACK,
    SKIN_BLUE,
    SKIN_GREEN,
    SKIN_GREY,
    SKIN_ORANGE,
    SKIN_PINK,
    SKIN_PURPLE,
    SKIN_RED,
    SKIN_TAN,
    SKIN_WHITE,
    SKIN_YELLOW,
    SOUTH,
    SOUTHEAST,
    SOUTHWEST,
    UP,
    WEST,
    exit_flag,
    player_flag,
)
from dbat.db.boards import board_display_msg, board_vnum_of, show_board
from dbat.entities.character_utils import char_can_see_in_dark, char_get_name, char_plr_flagged, send_to_char
from dbat.entities.room_utils import room_is_dark
from dbat.name_table import name_table
from dbat.structs import GameWorld, char_data, extra_descr_data, obj_data, room_direction_data
from dbat.util.formatting import str_format
from dbat.util.log import mud_log
from dbat.util.stringutils import fname, str_eq_nocase
from dbat.vnum import raw_or_none, room_vnum

# Portal appearance types
_portal_appearance = name_table((
    "All you can see is the glow of the portal.",
    "You see an image of yourself in the room - my, you are looking attractive today.",
    "All you can see is a swirling grey mist.",
    "The scene is of the surrounding countryside, but somehow blurry and lacking focus.",
    "The blackness appears to stretch on forever.",
    "Suddenly, out of the blackness a flaming red eye appears and fixes its gaze upon you.",
))  # fmt: skip

# A feature's word for each of its values, padded as it's shown.
type _feature_words = tuple[tuple[int, str], ...]

_HAIR_LENGTHS: _feature_words = ((HAIRL_LONG, "Long.         "), (HAIRL_BALD, "Bald.         "), (HAIRL_SHORT, "Short.        "),
                                 (HAIRL_MEDIUM, "Medium.       "), (HAIRL_RLONG, "Really Long.  "))  # fmt: skip
_HAIR_STYLES: _feature_words = ((HAIRS_PLAIN, "Plain.        "), (HAIRS_MOHAWK, "Mohawk.       "), (HAIRS_SPIKY, "Spiky.        "),
                                (HAIRS_CURLY, "Curly.        "), (HAIRS_UNEVEN, "Uneven.       "), (HAIRS_PONYTAIL, "Pony Tail.    "),
                                (HAIRS_AFRO, "Afro.         "), (HAIRS_FADE, "Fade.         "), (HAIRS_CREW, "Crew Cut.     "),
                                (HAIRS_FEATHERED, "Feathered.    "), (HAIRS_DRED, "Dread Locks.  "))  # fmt: skip
_HAIR_COLORS: _feature_words = ((HAIRC_BLACK, "Black.        "), (HAIRC_BROWN, "Brown.        "), (HAIRC_BLONDE, "Blonde.       "),
                                (HAIRC_GREY, "Grey.         "), (HAIRC_RED, "Red.          "), (HAIRC_ORANGE, "Orange.       "),
                                (HAIRC_GREEN, "Green.        "), (HAIRC_BLUE, "Blue.         "), (HAIRC_PINK, "Pink.         "),
                                (HAIRC_PURPLE, "Purple.       "), (HAIRC_SILVER, "Silver.       "), (HAIRC_CRIMSON, "Crimson.      "),
                                (HAIRC_WHITE, "White.        "))  # fmt: skip
_EYE_COLORS: _feature_words = ((EYE_BLUE, "Blue.         "), (EYE_BLACK, "Black.        "), (EYE_GREEN, "Green.        "),
                               (EYE_BROWN, "Brown.        "), (EYE_RED, "Red.          "), (EYE_AQUA, "Aqua.         "),
                               (EYE_PINK, "Pink.         "), (EYE_PURPLE, "Purple.       "), (EYE_CRIMSON, "Crimson.      "),
                               (EYE_GOLD, "Gold.         "), (EYE_AMBER, "Amber.        "), (EYE_EMERALD, "Emerald.      "))  # fmt: skip
_SKIN_COLORS: _feature_words = ((SKIN_WHITE, "White.        "), (SKIN_TAN, "Tan.          "), (SKIN_BLACK, "Black.        "),
                                (SKIN_GREEN, "Green.        "), (SKIN_ORANGE, "Orange.       "), (SKIN_YELLOW, "Yellow.       "),
                                (SKIN_RED, "Red.          "), (SKIN_GREY, "Grey.         "), (SKIN_BLUE, "Blue.         "),
                                (SKIN_AQUA, "Aqua.         "), (SKIN_PINK, "Pink.         "), (SKIN_PURPLE, "Purple.       "))  # fmt: skip
# horns, antennae and a majin's forelock go by hair length
_HORN_LENGTHS: _feature_words = ((HAIRL_BALD, "None.         "), (HAIRL_SHORT, "Short.        "), (HAIRL_MEDIUM, "Medium.       "),
                                 (HAIRL_LONG, "Long.         "), (HAIRL_RLONG, "Really Long.  "))  # fmt: skip
_ANTENNA_LENGTHS: _feature_words = ((HAIRL_BALD, "Tiny.        "), (HAIRL_SHORT, "Short.       "), (HAIRL_MEDIUM, "Medium.      "),
                                    (HAIRL_LONG, "Long.        "), (HAIRL_RLONG, "R. Long.     "))  # fmt: skip
_FORELOCK_LENGTHS: _feature_words = ((HAIRL_BALD, "Tiny.         "), (HAIRL_SHORT, "Short.        "), (HAIRL_MEDIUM, "Medium.       "),
                                     (HAIRL_LONG, "Long.         "), (HAIRL_RLONG, "R. Long.      "))  # fmt: skip


def _feature_line(g: GameWorld, ch: char_data, label: str, word: str) -> None:
    send_to_char(g, ch, "            @D[@c{:<11} @D: @W{}@D]@n\r\n", label, word)


def _feature_value(g: GameWorld, ch: char_data, label: str, words: _feature_words, value: int) -> None:
    """The line for value, if it has one."""
    word = next((w for v, w in words if v == value), None)
    if word is not None:
        _feature_line(g, ch, label, word)


def _super_saiyan_looks(g: GameWorld, ch: char_data, tch: char_data) -> None:
    """A super saiyan's hair and eyes, by form."""
    if char_plr_flagged(tch, player_flag.trans1) or char_plr_flagged(tch, player_flag.trans2):
        _feature_value(g, ch, "Hair Length", _HAIR_LENGTHS, tch.hairl)
        _feature_line(
            g, ch, "Hair Style", "Spiky.        " if char_plr_flagged(tch, player_flag.trans1) else "Sharp Spikes. "
        )
        _feature_line(g, ch, "Hair Color", "Golden.       ")
        _feature_line(g, ch, "Eye Color", "Emerald.      ")
    elif char_plr_flagged(tch, player_flag.trans3):
        _feature_line(g, ch, "Hair Length", "Really Long.  ")
        _feature_line(g, ch, "Hair Style", "Spiky.        ")
        _feature_line(g, ch, "Hair Color", "Golden.       ")
        _feature_line(g, ch, "Eye Color", "Aqua Green.   ")
    elif char_plr_flagged(tch, player_flag.trans4):
        _feature_line(g, ch, "Hair Length", "Long.        ")
        _feature_line(g, ch, "Hair Style", "Soft Spikes. ")
        _feature_line(g, ch, "Hair Color", "Black.       ")
        _feature_line(g, ch, "Eye Color", "Amber.       ")


def bringdesc(g: GameWorld, ch: char_data, tch: char_data) -> None:
    """Used when checking status or looking at a character."""
    from dbat.entities import character_utils as cu

    if not cu.char_is_humanoid(tch):
        return
    if ch is not tch and char_plr_flagged(tch, player_flag.disguised):
        _feature_line(g, ch, "Hair Length", "Hidden.         ")
        _feature_line(g, ch, "Hair Color", "Hidden.         ")
        _feature_line(g, ch, "Hair Style", "Hidden.         ")
        _feature_line(g, ch, "Eye Color", "Hidden.         ")
        _feature_value(g, ch, "Skin Color", _SKIN_COLORS, tch.skin)
        return

    saiyan_like = cu.char_is_saiyan(tch) or cu.char_is_halfbreed(tch)
    super_ = saiyan_like and cu.char_is_transformed(tch)
    hairy = (cu.char_is_human(tch) or cu.char_is_saiyan(tch) or cu.char_is_konatsu(tch) or cu.char_is_mutant(tch)
             or cu.char_is_android(tch) or cu.char_is_kai(tch) or cu.char_is_halfbreed(tch) or cu.char_is_truffle(tch)
             or cu.char_is_hoshijin(tch))  # fmt: skip
    if hairy and super_:
        _super_saiyan_looks(g, ch, tch)
    elif hairy:
        _feature_value(g, ch, "Hair Length", _HAIR_LENGTHS, tch.hairl)
        _feature_value(g, ch, "Hair Style", _HAIR_STYLES, tch.hairs)
        _feature_value(g, ch, "Hair Color", _HAIR_COLORS, tch.hairc)
    if cu.char_is_demon(tch) or cu.char_is_icer(tch):
        _feature_value(g, ch, "Horn Length", _HORN_LENGTHS, tch.hairl)
    if cu.char_is_namek(tch) or cu.char_is_arlian(tch):
        _feature_value(g, ch, "Ant. Length", _ANTENNA_LENGTHS, tch.hairl)
    if cu.char_is_arlian(tch) and cu.char_is_female(tch):
        _feature_value(g, ch, "Wing Color", _HAIR_COLORS, tch.hairc)
    elif cu.char_is_arlian(tch):
        _feature_line(g, ch, "Wing Color", "White.        ")
    if cu.char_is_majin(tch):
        _feature_value(g, ch, "For. Length", _FORELOCK_LENGTHS, tch.hairl)
    if not super_:
        _feature_value(g, ch, "Eye Color", _EYE_COLORS, tch.eye)
    _feature_value(g, ch, "Skin Color", _SKIN_COLORS, tch.skin)
    if tch.majinize not in (0, 3):
        send_to_char(g, ch, "            @D[@cForehead    @D: @mMajin Symbol  @D]@n\r\n")


# The order exits are listed in, and each direction's name in capitals, for the error about one.
_EXIT_ORDER = (NORTHWEST, NORTH, NORTHEAST, EAST, SOUTHEAST, SOUTH, SOUTHWEST, WEST, UP, DOWN, INDIR, OUTDIR)
_DIR_SHOUTED = ("NORTH", "EAST", "SOUTH", "WEST", "UP", "DOWN", "NORTHWEST", "NORTHEAST", "SOUTHEAST", "SOUTHWEST",
                "INSIDE", "OUTSIDE")  # fmt: skip


def _exit_keyword(exit_: room_direction_data) -> str:
    from dbat.entities.accessors import exit_keyword

    return exit_keyword(exit_)


def _exit_seen_by_immortal(g: GameWorld, ch: char_data, exit_: room_direction_data, dir_: str, door: int,
                           line: list[str]) -> bool:  # fmt: skip
    """What an immortal is told of an exit: where it goes, and of its door if it has one. False if its door has no
    keyword to name it by."""
    from dbat.entities.room_utils import room_get_name

    line[0] = str_format("@c{:<9} @D- [@Y{:>5d}@D]@w {}.\r\n", dir_, raw_or_none(exit_.to_room),
                         room_get_name(g, exit_.to_room))  # fmt: skip
    if not exit_.exit_info.test(exit_flag.isdoor) and not exit_.exit_info.test(exit_flag.secret):
        return True
    # This exit has a door - tell all about it, if it has a keyword to name it by
    kw = _exit_keyword(exit_)
    if not kw:
        send_to_char(g, ch, "@RREPORT THIS ERROR IMMEADIATLY FOR DIRECTION {}@n\r\n", _DIR_SHOUTED[door])
        mud_log("ERROR: {} found error direction {} at room {:d}", char_get_name(ch), _DIR_SHOUTED[door],
                raw_or_none(ch.in_room))  # fmt: skip
        return False
    named = fname(kw) if not str_eq_nocase(fname(kw), "undefined") else "opening"
    argh = str_format("{} ", named)
    line[0] += str_format(
        "                    The {}{} {} {} {}{}.\r\n",
        "@rsecret@w " if exit_.exit_info.test(exit_flag.secret) else "",
        fname(kw) if kw and not str_eq_nocase(fname(kw), "undefined") else "opening",
        "are" if "s " in argh.split("\0", 1)[0] else "is",
        "closed" if exit_.exit_info.test(exit_flag.closed) else "open",
        "and locked" if exit_.exit_info.test(exit_flag.locked) else "and unlocked",
        " (pickproof)" if exit_.exit_info.test(exit_flag.pickproof) else "",
    )
    return True


def _exit_seen_by_mortal(g: GameWorld, ch: char_data, exit_: room_direction_data, dir_: str, has_light: bool) -> str:
    """What a mortal is told of an exit: where an open one goes, or that a door is closed, if they can see it."""
    from dbat.entities.room_utils import room_get_name

    if not exit_.exit_info.test(exit_flag.closed):
        dark = room_is_dark(g, exit_.to_room) and not char_can_see_in_dark(g, ch) and not has_light
        return str_format(
            "@c{:<9} @D-@w {}\r\n", dir_, "@bToo dark to tell.@w" if dark else room_get_name(g, exit_.to_room)
        )
    if g.config_info.play.disp_closed_doors and not exit_.exit_info.test(exit_flag.secret):
        kw = _exit_keyword(exit_)
        return str_format("@c{:<9} @D-@w The {} appears @rclosed.@n\r\n", dir_, "opening" if not kw else fname(kw))
    return ""


def _buoys_here(g: GameWorld, ch: char_data, room: room_vnum | None) -> None:
    """Which of ch's buoys float here."""
    radars = (ch.radar1, ch.radar2, ch.radar3)
    here = sum(1 for r in radars if r == room)
    if here == 2:
        send_to_char(g, ch, "@CTwo of your buoys are floating here.@n\r\n")
    elif here == 3 and room != room_vnum(0):
        send_to_char(g, ch, "@CAll three of your buoys are floating here. Why?@n\r\n")
    elif ch.radar1 == room:
        send_to_char(g, ch, "@CYour @cBuoy #1@C is floating here.@n\r\n")
    elif ch.radar2 == room:
        send_to_char(g, ch, "@CYour @cBuoy #2@C is floating here.@n\r\n")
    elif ch.radar3 == room:
        send_to_char(g, ch, "@CYour @cBuoy #3@C is floating here.@n\r\n")


def _do_auto_exits(g: GameWorld, target_room: room_vnum | None, ch: char_data, exit_mode: int) -> None:
    from dbat import consts as c
    from dbat.commands.act_item import check_saveroom_count
    from dbat.commands.informative.map import gen_map
    from dbat.entities.character_utils import char_adm_flagged, char_is_affected
    from dbat.entities.room_utils import room_flagged, room_get_dir_option, room_sect
    from dbat.systems.maputils import printmap
    from dbat.util.stringutils import CAP
    from dbat.vnum import opt_ge

    if exit_mode == c.EXIT_OFF:
        send_to_char(g, ch, "@D------------------------------------------------------------------------@n\r\n")
    space = room_sect(g, target_room) == c.SECT_SPACE and opt_ge(target_room, room_vnum(20000))
    if exit_mode == c.EXIT_NORMAL and not space and ch.in_room == target_room:
        # Compass and Auto-map - Iovan 9-11-10
        send_to_char(g, ch, "@D------------------------------------------------------------------------@n\r\n")
        send_to_char(g, ch, "@w      Compass           Auto-Map            Map Key\r\n")
        send_to_char(g, ch, "@R     ---------         ----------   -----------------------------\r\n")
        gen_map(g, ch, 0)
        send_to_char(g, ch, "@D------------------------------------------------------------------------@n\r\n")
    if exit_mode == c.EXIT_NORMAL and space:
        send_to_char(g, ch, "@D------------------------------[@CRadar@D]---------------------------------@n\r\n")
        printmap(g, target_room, ch, 1, None)
        send_to_char(g, ch, "     @D[@wTurn autoexit complete on for directions instead of radar@D]@n\r\n")
        send_to_char(g, ch, "@D------------------------------------------------------------------------@n\r\n")
    if exit_mode != c.EXIT_COMPLETE and not (exit_mode == c.EXIT_NORMAL and not space and ch.in_room != target_room):
        return

    send_to_char(g, ch, "@D----------------------------[@gObvious Exits@D]-----------------------------@n\r\n")
    if char_is_affected(ch, c.aff_flag.blind):
        send_to_char(g, ch, "You can't see a damned thing, you're blind!\r\n")
        return
    if char_plr_flagged(ch, player_flag.eyec):
        send_to_char(g, ch, "You can't see a damned thing, your eyes are closed!\r\n")
        return
    if (
        room_is_dark(g, ch.in_room)
        and not char_can_see_in_dark(g, ch)
        and not char_plr_flagged(ch, player_flag.auralight)
    ):
        send_to_char(g, ch, "It is pitch black...\r\n")
        return

    # Is the character using a working light source?
    has_light = any(
        eq is not None and eq.type_flag == c.ITEM_LIGHT and eq.value[c.VAL_LIGHT_HOURS]
        for eq in ch.equipment[: c.NUM_WEARS]
    ) or char_plr_flagged(ch, player_flag.auralight)
    sees_all = char_adm_flagged(ch, c.admin_flag.seesecret) or ch.admlevel > 4  # Immortals see everything

    lines = [""] * c.NUM_OF_DIRS
    door_found = 0
    for door in range(c.NUM_OF_DIRS):
        exit_ = room_get_dir_option(g, target_room, door)
        if exit_ is None or exit_.to_room is None:
            continue
        dir_ = CAP(c.dirs[door])
        if sees_all:
            door_found += 1
            held = [lines[door]]
            if not _exit_seen_by_immortal(g, ch, exit_, dir_, door, held):
                return
            lines[door] = held[0]
        else:
            lines[door] = _exit_seen_by_mortal(g, ch, exit_, dir_, has_light)
            if lines[door]:
                door_found += 1
    if not door_found:
        send_to_char(g, ch, " None.\r\n")
    for door in _EXIT_ORDER:
        if lines[door]:
            send_to_char(g, ch, lines[door])
    send_to_char(g, ch, "@D------------------------------------------------------------------------@n\r\n")

    if room_flagged(g, target_room, c.room_flag.house):
        garden1 = room_flagged(g, target_room, c.room_flag.garden1)
        garden2 = room_flagged(g, target_room, c.room_flag.garden2)
        if not garden1 and not garden2:
            send_to_char(g, ch, "@D[@GItems Stored@D: @g{:d}@D]@n\r\n", check_saveroom_count(g, ch, None))
        elif garden1 and not garden2:
            send_to_char(
                g, ch, "@D[@GPlants Planted@D: @g{:d}@W, @GMAX@D: @R8@D]@n\r\n", check_saveroom_count(g, ch, None)
            )
        elif not garden1 and garden2:
            send_to_char(
                g, ch, "@D[@GPlants Planted@D: @g{:d}@W, @GMAX@D: @R20@D]@n\r\n", check_saveroom_count(g, ch, None)
            )
    _buoys_here(g, ch, target_room)


def _do_auto_exits2(g: GameWorld, target_room: room_vnum | None, ch: char_data) -> None:
    from dbat.consts import NUM_OF_DIRS, abbr_dirs
    from dbat.entities.room_utils import room_get_dir_option

    send_to_char(g, ch, "\nExits: ")
    shown = 0
    for door in range(NUM_OF_DIRS):
        exit_ = room_get_dir_option(g, target_room, door)
        if exit_ is None or exit_.to_room is None or exit_.exit_info.test(exit_flag.closed):
            continue
        send_to_char(g, ch, "{} ", abbr_dirs[door])
        shown += 1
    send_to_char(g, ch, "{}\r\n", "" if shown else "None!")


@ported("do_exits")
def do_exits(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.consts import EXIT_COMPLETE, pref_flag
    from dbat.entities.character_utils import char_prf_flagged

    if not char_prf_flagged(g, ch, pref_flag.nodec):
        _do_auto_exits(g, ch.in_room, ch, EXIT_COMPLETE)
    else:
        _do_auto_exits2(g, ch.in_room, ch)


_exitlevels = name_table(("off", "normal", "n/a", "complete"))


@ported("do_autoexit")
def do_autoexit(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat.consts import EXIT_COMPLETE, EXIT_NORMAL, EXIT_OFF, pref_flag
    from dbat.entities.character_utils import char_exit_level, char_is_npc, char_prf_set
    from dbat.util.args import take_arg
    from dbat.util.stringutils import search_block

    if char_is_npc(ch):
        return
    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Your current autoexit level is {}.\r\n", _exitlevels[char_exit_level(g, ch)])
        return
    tp = search_block(arg, _exitlevels, False)
    if tp == -1:
        send_to_char(g, ch, "Usage: Autoexit { Off | Normal | Complete }\r\n")
        return
    if tp in (EXIT_OFF, EXIT_NORMAL, EXIT_COMPLETE):  # "n/a" changes nothing
        char_prf_set(g, ch, pref_flag.autoexit, tp != EXIT_OFF)
        char_prf_set(g, ch, pref_flag.full_exit, tp == EXIT_COMPLETE)
    send_to_char(g, ch, "Your @rautoexit level@n is now {}.\r\n", _exitlevels[char_exit_level(g, ch)])


def _places() -> tuple[tuple[object, str], ...]:
    """Where a room is, the first that it's in: a room flag, or a test."""
    from dbat.consts import room_flag as rf
    from dbat.entities.character_utils import room_planet_zenith

    return (
        (rf.earth, "Planet: @GEarth"), (rf.cerria, "Planet: @RCerria"), (room_planet_zenith, "Planet: @BZenith"),
        (rf.aether, "Planet: @MAether"), (rf.frigid, "Planet: @CFrigid"), (rf.space, "Planet: @DNone"),
        (rf.vegeta, "Planet: @YVegeta"), (rf.namek, "Planet: @gNamek"), (rf.konack, "Planet: @MKonack"),
        (rf.neo, "Planet: @WNeo Nirvana"), (rf.al, "Dimension: @yA@Yf@yt@Ye@yr@Yl@yi@Yf@ye"),
        (rf.hell, "Dimension: @RPunishment Hell"), (rf.rhell, "Dimension: @RH@re@Dl@Rl"),
        (rf.yardrat, "Planet: @mYardrat"), (rf.kanassa, "Planet: @BKanassa"), (rf.arlia, "Planet: @GArlia"),
    )  # fmt: skip


# The gravities a room is told to have; any other says nothing
_GRAVITIES = ((10, "10x"), (20, "20x"), (30, "30x"), (40, "40x"), (50, "50x"), (100, "100x"), (200, "200x"),
              (300, "300x"), (400, "400x"), (500, "500x"), (1000, "1,000x"), (5000, "5,000x"), (10000, "10,000x"))  # fmt: skip

# How a room's damage shows, by its terrain: at most 2, 4, 6, 10, 20, 30, 50, 75 and 99, then anything more
_DAMAGE_STEPS = (2, 4, 6, 10, 20, 30, 50, 75, 99)
_FLOOR_DAMAGE = (
    "@wA small hole with chunks of debris that can be seen scarring the floor.@n",
    "@wA couple small holes with chunks of debris that can be seen scarring the floor.@n",
    "@wA few small holes with chunks of debris that can be seen scarring the floor.@n",
    "@wThere are several small holes with chunks of debris that can be seen scarring the floor.@n",
    "@wMany holes fill the floor of this area, many of which have burn marks.@n",
    "@wThe floor is severely damaged with many large holes.@n",
    "@wBattle damage covers the entire area. Displayed as a tribute to the battles that have\r\nbeen waged here.@n",
    "@wThis entire area is falling apart, it has been damaged so badly.@n",
    "@wThis area can not withstand much more damage. Everything has been damaged so badly it\r\nis hard to recognise any particular details about their former quality.@n",
    "@wThis area is completely destroyed. Nothing is recognisable. Chunks of debris\r\nlitter the ground, filling up holes, and overflowing onto what is left of the\r\nfloor. A haze of smoke is wafting through the air, creating a chilling atmosphere..@n",
)
_GROUND_DAMAGE = (
    "@wA small hole with chunks of debris that can be seen scarring the ground.@n",
    "@wA couple small craters with chunks of debris that can be seen scarring the ground.@n",
    "@wA few small craters with chunks of debris that can be seen scarring the ground.@n",
    "@wThere are several small craters with chunks of debris that can be seen scarring the ground.@n",
    "@wMany craters fill the ground of this area, many of which have burn marks.@n",
    "@wThe ground is severely damaged with many large craters.@n",
    "@wBattle damage covers the entire area. Displayed as a tribute to the battles that have\r\nbeen waged here.@n",
    "@wThis entire area is falling apart, it has been damaged so badly.@n",
    "@wThis area can not withstand much more damage. Everything has been damaged so badly it\r\nis hard to recognise any particular details about their former quality.@n",
    "@wThis area is completely destroyed. Nothing is recognisable. Chunks of debris\r\nlitter the ground, filling up craters, and overflowing onto what is left of the\r\nground. A haze of smoke is wafting through the air, creating a chilling atmosphere..@n",
)
_FOREST_DAMAGE = (
    "@wA small tree sits in a little crater here.@n",
    "@wTrees have been uprooted by craters in the ground.@n",
    "@wSeveral trees have been reduced to chunks of debris and are\r\nlaying in a few craters here. @n",
    "@wA large patch of trees have been destroyed and are laying in craters here.@n",
    "@wSeveral craters have merged into one large crater in one part of this forest.@n",
    "@wThe open sky can easily be seen through a hole of trees destroyed\r\nand resting at the bottom of several craters here.@n",
    "@wA good deal of burning tree pieces can be found strewn across the cratered ground here.@n",
    "@wVery few trees are left standing in this area, replaced instead by large craters.@n",
    "@wSingle solitary trees can be found still standing here or there in the area.\r\nThe rest have been almost completely obliterated in recent conflicts.@n",
    "@w  One massive crater fills this area. This desolate crater leaves no\r\nevidence of what used to be found in the area. Smoke slowly wafts into\r\nthe sky from the central point of the crater, creating an oppressive\r\natmosphere.@n",
)
_MOUNTAIN_DAMAGE = (
    "@wA small crater has been burned into the side of this mountain.@n",
    "@wA couple craters have been burned into the side of this mountain.@n",
    "@wBurned bits of boulders can be seen lying at the bottom of a few nearby craters.@n",
    "@wSeveral bad craters can be seen in the side of the mountain here.@n",
    "@wLarge boulders have rolled down the mountain side and collected in many nearby craters.@n",
    "@wMany craters are covering the mountainside here.@n",
    "@wThe mountain side has partially collapsed, shedding rubble down towards its base.@n",
    "@wA peak of the mountain has been blown off, leaving behind a smoldering tip.@n",
    "@wThe mountain side here has completely collapsed, shedding dangerous rubble down to its base.@n",
    "@w  Half the mountain has been blown away, leaving a scarred and jagged\r\nrock in its place. Billowing smoke wafts up from several parts of the\r\nmountain, filling the nearby skies and blotting out the sun.@n",
)


def _damage_shown(sect: int) -> tuple[str, ...]:
    from dbat import consts as c

    if sect == c.SECT_INSIDE:
        return _FLOOR_DAMAGE
    if sect in (c.SECT_CITY, c.SECT_FIELD, c.SECT_HILLS, c.SECT_IMPORTANT):
        return _GROUND_DAMAGE
    if sect == c.SECT_FOREST:
        return _FOREST_DAMAGE
    if sect == c.SECT_MOUNTAIN:
        return _MOUNTAIN_DAMAGE
    return ()


def _room_header(g: GameWorld, ch: char_data, target_room: room_vnum | None) -> None:
    from dbat.consts import pref_flag, room_flag, sector_types
    from dbat.dg.dg_scripts import trig_get_vnum
    from dbat.entities.character_utils import char_is_npc, char_prf_flagged
    from dbat.entities.room_utils import room_flagged, room_get_name, room_of
    from dbat.flag_set import flag_names
    from dbat.name_table import type_name

    decorated = not char_is_npc(ch) and not char_prf_flagged(g, ch, pref_flag.nodec)
    if not char_is_npc(ch) and char_prf_flagged(g, ch, pref_flag.roomflags):
        rm = room_of(g, ch.in_room)  # quirk: the sector and triggers are those of the room ch is in
        target = room_of(g, target_room)
        assert rm is not None and target is not None
        flags = flag_names(target.room_flags)  # type: ignore[arg-type]
        sector = type_name(sector_types, rm.sector_type)
        if decorated:
            send_to_char(g, ch, "\r\n@wO----------------------------------------------------------------------O@n\r\n")
        send_to_char(g, ch, "@wLocation: @G{:<70}@w\r\n", room_get_name(g, target_room))
        if rm.script is not None:
            send_to_char(g, ch, "@D[@GTriggers")
            t = rm.script.trig_list
            while t is not None:
                send_to_char(g, ch, " {:d}", trig_get_vnum(g, t))
                t = t.next
            send_to_char(g, ch, "@D] ")
        send_to_char(g, ch, "@wFlags: {:<70}@w\r\n", str_format("@D[ @G{}@D] @wSector: @D[ @G{} @D] @wVnum: @D[@G{:>5d}@D]@n",
                                                              flags, sector, raw_or_none(target_room)))  # fmt: skip
        if decorated:
            send_to_char(g, ch, "@wO----------------------------------------------------------------------O@n\r\n")
        return

    if decorated:
        send_to_char(g, ch, "@wO----------------------------------------------------------------------O@n\r\n")
    send_to_char(g, ch, "@wLocation: {:<70}@n\r\n", room_get_name(g, target_room))
    place = next((says for is_, says in _places()
                  if (room_flagged(g, target_room, is_) if isinstance(is_, room_flag) else is_(g, target_room))), None)  # type: ignore[operator]  # fmt: skip
    send_to_char(g, ch, "@w{}@n\r\n", "Planet: @WUNKNOWN" if place is None else place)
    r = room_of(g, target_room)
    gravity = r.gravity if r is not None else 0
    if gravity <= 0:
        send_to_char(g, ch, "@wGravity: @WNormal@n\r\n")
    else:
        told = next((says for v, says in _GRAVITIES if v == gravity), None)
        if told is not None:
            send_to_char(g, ch, "@wGravity: @W{}@n\r\n", told)
    if room_flagged(g, target_room, room_flag.regen):
        send_to_char(g, ch, "@CA feeling of calm and relaxation fills this room.@n\r\n")
    if room_flagged(g, target_room, room_flag.aura):
        send_to_char(g, ch, "@GAn aura of @gregeneration@G surrounds this area.@n\r\n")
    if room_flagged(g, target_room, room_flag.hbtc):
        send_to_char(g, ch, "@rThis room feels like it opperates in a different time frame.@n\r\n")
    if decorated:
        send_to_char(g, ch, "@wO----------------------------------------------------------------------O@n\r\n")


def _room_description(g: GameWorld, ch: char_data, target_room: room_vnum | None) -> None:
    from dbat import consts as c
    from dbat.entities.room_utils import room_of, room_sect, room_sunken

    r = room_of(g, target_room)
    dmg = r.dmg if r is not None else 0
    sect = room_sect(g, target_room)
    description = r.description if r is not None else ""
    if dmg <= 99:
        send_to_char(g, ch, "@w{}@n", description)
    if dmg == 100 and (sect == c.SECT_WATER_SWIM or room_sunken(g, target_room) or sect == c.SECT_FLYING
                       or sect == c.SECT_SHOP or sect == c.SECT_IMPORTANT):  # fmt: skip
        send_to_char(g, ch, "@w{}@n", description)
    shown = _damage_shown(sect)
    if shown and dmg > 0:
        step = next((k for k, most in enumerate(_DAMAGE_STEPS) if dmg <= most), len(_DAMAGE_STEPS))
        send_to_char(g, ch, "\r\n")
        send_to_char(g, ch, shown[step])
        send_to_char(g, ch, "\r\n")
    geffect = r.geffect if r is not None else 0
    if 1 <= geffect <= 5:
        send_to_char(g, ch, "@rLava@w is pooling in someplaces here...@n\r\n")
    if geffect >= 6:
        send_to_char(g, ch, "@RLava@r covers pretty much the entire area!@n\r\n")
    if geffect < 0:
        send_to_char(g, ch, "@cThe entire area is flooded with a @Cmystical@c cube of @Bwater!@n\r\n")


def look_at_room(g: GameWorld, target_room: room_vnum | None, ch: char_data, ignore_brief: int) -> None:
    from dbat import consts as c
    from dbat.commands.act_item import check_saveroom_count
    from dbat.commands.informative.show import list_char_to_char, list_obj_to_char
    from dbat.entities.character_utils import char_aff_flagged, char_exit_level, char_is_npc, char_prf_flagged
    from dbat.entities.room_utils import room_flagged, room_of
    from dbat.registry import id_list

    del ignore_brief
    if ch.desc is None:
        return
    if (
        room_is_dark(g, target_room)
        and not char_can_see_in_dark(g, ch)
        and not char_plr_flagged(ch, player_flag.auralight)
    ):
        send_to_char(g, ch, "It is pitch black...\r\n")
        return
    if char_aff_flagged(ch, c.aff_flag.blind):
        send_to_char(g, ch, "You see nothing but infinite darkness...\r\n")
        return
    if char_plr_flagged(ch, player_flag.eyec):
        send_to_char(g, ch, "You can't see a damned thing, your eyes are closed!\r\n")
        return

    _room_header(g, ch, target_room)
    if (not char_is_npc(ch) and not char_prf_flagged(g, ch, c.pref_flag.brief)) or room_flagged(
        g, target_room, c.room_flag.death
    ):
        _room_description(g, ch, target_room)

    # autoexits
    if not char_is_npc(ch) and char_prf_flagged(g, ch, c.pref_flag.nodec):
        _do_auto_exits2(g, target_room, ch)
    if not char_is_npc(ch) and not char_prf_flagged(g, ch, c.pref_flag.nodec):
        _do_auto_exits(g, target_room, ch, char_exit_level(g, ch))

    # now list characters & objects
    if room_flagged(g, target_room, c.room_flag.garden1):
        send_to_char(g, ch, "@D[@GPlants Planted@D: @g{:d}@W, @GMAX@D: @R8@D]@n\r\n", check_saveroom_count(g, ch, None))
    elif room_flagged(g, target_room, c.room_flag.garden2):
        send_to_char(
            g, ch, "@D[@GPlants Planted@D: @g{:d}@W, @GMAX@D: @R20@D]@n\r\n", check_saveroom_count(g, ch, None)
        )
    elif room_flagged(g, target_room, c.room_flag.house):
        send_to_char(g, ch, "@D[@GItems Stored@D: @g{:d}@D]@n\r\n", check_saveroom_count(g, ch, None))
    r = room_of(g, target_room)
    list_obj_to_char(g, r.contents if r is not None else id_list(), ch, c.SHOW_OBJ_LONG, False)
    list_char_to_char(g, r.people if r is not None else id_list(), ch)


def _look_in_direction(g: GameWorld, ch: char_data, dir_: int) -> None:
    from dbat.entities.character_utils import char_get_exit
    from dbat.entities.iterate import char_inventory
    from dbat.entities.objects import obj_get_vnum, read_object
    from dbat.entities.relocate import obj_to_char
    from dbat.vnum import obj_vnum

    exit_ = char_get_exit(g, ch, dir_)
    if exit_ is None:
        send_to_char(g, ch, "Nothing special there...\r\n")
        return
    if exit_.general_description:
        send_to_char(g, ch, "{}", exit_.general_description)
    elif next((o for o in char_inventory(g, ch) if obj_get_vnum(g, o) == obj_vnum(17)), None) is None:
        send_to_char(g, ch, "You were unable to discern anything about that direction. Try looking again...\r\n")
        obj_to_char(g, read_object(g, obj_vnum(17)), ch)
    kw = _exit_keyword(exit_)
    if exit_.exit_info.test(exit_flag.isdoor) and kw:
        if not exit_.exit_info.test(exit_flag.secret) and exit_.exit_info.test(exit_flag.closed):
            send_to_char(g, ch, "The {} is closed.\r\n", fname(kw))
        elif not exit_.exit_info.test(exit_flag.closed):
            send_to_char(g, ch, "The {} is open.\r\n", fname(kw))


def _look_through_portal(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    """Looking through a portal that lets one: what's at the other end."""
    from dbat.consts import MAX_PORTAL_TYPES, VAL_PORTAL_APPEAR, VAL_PORTAL_DEST
    from dbat.entities.room_utils import room_get_name, room_of

    appear = obj.value[VAL_PORTAL_APPEAR]
    if appear >= 0:
        # the appearance it has, or a default we shouldn't really get
        send_to_char(
            g,
            ch,
            "{}\r\n",
            _portal_appearance[appear] if appear < MAX_PORTAL_TYPES else "All you can see is the glow of the portal.",
        )
        return
    portal_dest = room_vnum(obj.value[VAL_PORTAL_DEST])
    if room_of(g, portal_dest) is None or (room_is_dark(g, portal_dest) and not char_can_see_in_dark(g, ch)
                                           and not char_plr_flagged(ch, player_flag.auralight)):  # fmt: skip
        send_to_char(g, ch, "You see nothing but infinite darkness...\r\n")
    else:
        send_to_char(
            g, ch, "After seconds of concentration you see the image of {}.\r\n", room_get_name(g, portal_dest)
        )


def _look_in_vehicle(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    from dbat.consts import VAL_VEHICLE_APPEAR, VAL_VEHICLE_ROOM, container_flag
    from dbat.entities.object_utils import obj_val_flagged
    from dbat.entities.room_utils import room_of

    if obj_val_flagged(obj, container_flag.closed):
        send_to_char(g, ch, "It is closed.\r\n")
        return
    inside = room_vnum(obj.value[VAL_VEHICLE_ROOM])
    if obj.value[VAL_VEHICLE_APPEAR] >= 0 or room_of(g, inside) is None:
        send_to_char(g, ch, "You cannot see inside that.\r\n")
    elif (
        room_is_dark(g, inside) and not char_can_see_in_dark(g, ch) and not char_plr_flagged(ch, player_flag.auralight)
    ):
        send_to_char(g, ch, "It is pitch black...\r\n")
    else:
        send_to_char(g, ch, "You look inside and see:\r\n")
        look_at_room(g, inside, ch, 0)


# The containers whose looking in is seen
_WATCHED_CONTAINERS = (697, 698, 682, 683, 684)


def _look_in_container(g: GameWorld, ch: char_data, obj: obj_data, bits: object | None) -> None:
    from dbat.commands.informative.show import list_obj_to_char
    from dbat.consts import ITEM_CONTAINER, SHOW_OBJ_SHORT, act_to, container_flag, find_flag
    from dbat.entities.object_utils import obj_val_flagged
    from dbat.entities.objects import obj_get_vnum
    from dbat.net.messages import act, act_target

    if obj_val_flagged(obj, container_flag.closed):
        send_to_char(g, ch, "It is closed.\r\n")
        return
    send_to_char(g, ch, "{}", obj.short_description)
    v = obj_get_vnum(g, obj)
    if obj.type_flag == ITEM_CONTAINER and v is not None and v.value in _WATCHED_CONTAINERS:
        act(g, "$n looks in $p.", True, ch, obj, None, act_target(act_to.room))
    if bits == find_flag.obj_inv:
        send_to_char(g, ch, " (carried): \r\n")
    elif bits == find_flag.obj_room:
        send_to_char(g, ch, " (here): \r\n")
    elif bits == find_flag.obj_equip:
        send_to_char(g, ch, " (used): \r\n")
    list_obj_to_char(g, obj.contains, ch, SHOW_OBJ_SHORT, True)


def _look_in_drink(g: GameWorld, ch: char_data, obj: obj_data) -> None:
    """How full a drink container or fountain is."""
    from dbat.consts import VAL_DRINKCON_CAPACITY, VAL_DRINKCON_HOWFULL, VAL_DRINKCON_LIQUID, color_liquid
    from dbat.name_table import type_name

    capacity = obj.value[VAL_DRINKCON_CAPACITY]
    leftin = obj.value[VAL_DRINKCON_HOWFULL]
    if leftin <= 0 and capacity == 0:
        send_to_char(g, ch, "It is empty.\r\n")
        return
    if capacity >= 0 and leftin > capacity:
        send_to_char(g, ch, "Its contents seem somewhat murky.\r\n")  # BUG
        return
    liquid = type_name(color_liquid, obj.value[VAL_DRINKCON_LIQUID])
    if capacity < 0 or leftin == capacity:
        send_to_char(g, ch, "It's full of a {} liquid.\r\n", liquid)
    elif leftin >= capacity * 0.8:
        send_to_char(g, ch, "It's almost full of a {} liquid.\r\n", liquid)
    elif leftin >= capacity * 0.5:
        send_to_char(g, ch, "It's about half full of a {} liquid.\r\n", liquid)
    elif leftin >= capacity * 0.2:
        send_to_char(g, ch, "It's less than half full of a {} liquid.\r\n", liquid)
    elif leftin > 0:
        send_to_char(g, ch, "It's barely filled with a {} liquid.\r\n", liquid)
    else:
        send_to_char(g, ch, "It's empty.\r\n")


def _look_in_obj(g: GameWorld, ch: char_data, arg: str) -> None:
    from dbat import consts as c
    from dbat.entities.object_utils import obj_val_flagged
    from dbat.flag_set import flag_set
    from dbat.systems.search import generic_find
    from dbat.util.stringutils import AN

    if not arg:
        send_to_char(g, ch, "Look in what?\r\n")
        return
    bits, _, obj = generic_find(
        g, arg, flag_set(c.find_flag, [c.find_flag.obj_inv, c.find_flag.obj_room, c.find_flag.obj_equip]), ch
    )
    if bits is None or obj is None:
        send_to_char(g, ch, "There doesn't seem to be {} {} here.\r\n", AN(arg), arg)
        return
    type_ = obj.type_flag
    if type_ == c.ITEM_PORTAL and not obj_val_flagged(obj, c.container_flag.closeable):
        _look_through_portal(g, ch, obj)
    elif type_ == c.ITEM_VEHICLE:
        _look_in_vehicle(g, ch, obj)
    elif type_ == c.ITEM_WINDOW:
        look_out_window(g, ch, arg)
    elif type_ in (c.ITEM_CONTAINER, c.ITEM_PORTAL):
        _look_in_container(g, ch, obj, bits)
    elif type_ in (c.ITEM_DRINKCON, c.ITEM_FOUNTAIN):
        _look_in_drink(g, ch, obj)
    else:
        send_to_char(g, ch, "There's nothing inside that!\r\n")


def find_exdesc(word: str, list_: list[extra_descr_data]) -> str | None:
    """The description of the first extra description that word names (a keyword list may start with '.')."""
    from dbat.systems.search import isname

    for e in list_:
        keywords = e.keyword[1:] if e.keyword.startswith(".") else e.keyword
        if isname(word, keywords):
            return e.description
    return None


def _tell_of_item(g: GameWorld, ch: char_data, obj: obj_data, with_weight: bool) -> None:
    """What's told of a thing carried or worn, looked at by name: its sort, condition and make."""
    from dbat.commands.informative.show import diag_obj_to_char, display_scroll, display_spells
    from dbat.consts import ITEM_SCROLL, ITEM_SPELLBOOK, ITEM_WEAPON, VAL_WEAPON_SKILL, material_names, weapon_type
    from dbat.util.stringutils import add_commas

    if obj.type_flag == ITEM_WEAPON:
        send_to_char(
            g, ch, "The weapon type of {} is a {}.\r\n", obj.short_description, weapon_type[obj.value[VAL_WEAPON_SKILL]]
        )
    if obj.type_flag == ITEM_SPELLBOOK:
        display_spells(g, ch, obj)
    if obj.type_flag == ITEM_SCROLL:
        display_scroll(g, ch, obj)
    diag_obj_to_char(g, obj, ch)
    if with_weight:
        send_to_char(
            g, ch, "It appears to be made of {}, and weights {}", material_names[obj.value[7]], add_commas(obj.weight)
        )
    else:  # quirk: worn things don't say what they weigh
        send_to_char(g, ch, "It appears to be made of {}", material_names[obj.value[7]])


def _hatch_syntax(g: GameWorld, ch: char_data, last: str) -> None:
    send_to_char(g, ch, "@YSyntax@D: @CUnlock hatch\r\n")
    send_to_char(g, ch, "@YSyntax@D: @COpen hatch\r\n")
    send_to_char(g, ch, "@YSyntax@D: @CClose hatch\r\n")
    send_to_char(g, ch, "@YSyntax@D: @CUnlock hatch\r\n")
    send_to_char(g, ch, last)


def _tell_of_thing(g: GameWorld, ch: char_data, thing: obj_data) -> None:
    """What's told of a thing in the room, looked at by name."""
    from dbat import consts as c
    from dbat.commands.informative.show import diag_obj_to_char
    from dbat.util.stringutils import add_commas

    if thing.type_flag == c.ITEM_VEHICLE:
        _hatch_syntax(g, ch, "@YSyntax@D: @CEnter hatch\r\n")
    elif thing.type_flag == c.ITEM_HATCH:
        _hatch_syntax(g, ch, "@YSyntax@D: @CLeave@n\r\n")
    elif thing.type_flag == c.ITEM_WINDOW:
        look_out_window(g, ch, thing.name)
    if thing.type_flag == c.ITEM_CONTROL:
        fuel = thing.value[2]
        send_to_char(
            g, ch, "@RFUEL@D: {}{}@n\r\n", "@G" if fuel >= 200 else "@Y" if fuel >= 100 else "@r", add_commas(fuel)
        )
    if thing.type_flag == c.ITEM_WEAPON:
        send_to_char(g, ch, "The weapon type of {} is a {}.\r\n", thing.short_description,
                     c.weapon_type[thing.value[c.VAL_WEAPON_SKILL]])  # fmt: skip
    diag_obj_to_char(g, thing, ch)
    send_to_char(
        g, ch, "It appears to be made of {}, and weights {}", c.material_names[thing.value[7]], add_commas(thing.weight)
    )


def _read_board(g: GameWorld, ch: char_data, arg: str) -> None:
    """Reading: the board ch carries or sees, its message number, or else what's named looked at."""
    from dbat.consts import ITEM_BOARD
    from dbat.entities.iterate import char_inventory, room_contents
    from dbat.systems.search import isname
    from dbat.util.args import take_arg
    from dbat.util.ctype import is_digit
    from dbat.util.stringutils import parse_int

    obj = next((o for o in char_inventory(g, ch) if o.type_flag == ITEM_BOARD), None)
    if obj is None:
        obj = next((o for o in room_contents(g, ch.in_room) if o.type_flag == ITEM_BOARD), None)
    if obj is None:
        return
    number, rest = take_arg(arg)
    if not number:
        send_to_char(g, ch, "Read what?\r\n")
        return
    # "read 5" or "read 4.mail": a period means a name
    if isname(number, obj.name):
        show_board(g, board_vnum_of(g, obj), ch)
    elif not is_digit(number[0]) or not parse_int(number) or "." in number:
        _look_at_target(g, ch, number + " " + rest, False)
    else:
        board_display_msg(g, board_vnum_of(g, obj), ch, parse_int(number))


def _look_at_target(g: GameWorld, ch: char_data, arg: str, cmread: bool) -> None:
    """Given the argument "look at <target>", figure out what object or char matches the target. First, see if there
    is another char in the room with the name. Then check local objs for exdescs. (Thanks to Angus Mezick for the
    suggested fix to this problem.)"""
    from dbat import consts as c
    from dbat.commands.informative.show import look_at_char, show_obj_modifiers, show_obj_to_char
    from dbat.entities.character_utils import char_aff_flagged, char_can_see_obj
    from dbat.entities.iterate import char_inventory, room_contents
    from dbat.entities.room_utils import room_of
    from dbat.flag_set import flag_set
    from dbat.net.messages import act_msgs, act_triple
    from dbat.systems.search import generic_find, get_number, isname, search_target

    if ch.desc is None:
        return
    if not arg:
        send_to_char(g, ch, "Look at what?\r\n")
        return
    if cmread:
        _read_board(g, ch, arg)
        return

    where = flag_set(
        c.find_flag, [c.find_flag.obj_inv, c.find_flag.obj_room, c.find_flag.obj_equip, c.find_flag.char_room]
    )
    bits, found_char, found_obj = generic_find(g, arg, where, ch)

    # Is the target a character?
    if found_char is not None:
        look_at_char(g, found_char, ch)
        if ch is not found_char and not char_aff_flagged(ch, c.aff_flag.hide):
            act_triple(g, act_msgs("", "$n looks at you.", "$n looks at $N.", True), ch, None, found_char)
        return

    # Strip off "number." from 2.foo and friends.
    t = search_target(arg)
    fnum = get_number(t)
    arg = t.name
    if not fnum:
        send_to_char(g, ch, "Look at what?\r\n")
        return

    # The fnum-th extra description by that name: the room's, then what ch wears, carries and sees around
    i = 0
    room = room_of(g, ch.in_room)
    desc = find_exdesc(arg, room.ex_description if room is not None else [])
    if desc is not None:
        i += 1
        if i == fnum:
            send_to_char(g, ch, "{}", desc)
            return

    found = False
    j = 0
    while j < c.NUM_WEARS and not found:
        eq = ch.equipment[j]
        j += 1
        if eq is None or not char_can_see_obj(g, ch, eq):
            continue
        desc = find_exdesc(arg, eq.ex_description)
        if desc is None:
            continue
        i += 1
        if i != fnum:
            continue
        send_to_char(g, ch, "{}", desc)
        if isname(arg, eq.name):
            _tell_of_item(g, ch, eq, False)
        found = True
    for item in char_inventory(g, ch):
        if found:
            break
        if not char_can_see_obj(g, ch, item):
            continue
        desc = find_exdesc(arg, item.ex_description)
        if desc is None:
            continue
        i += 1
        if i != fnum:
            continue
        if item.type_flag == c.ITEM_BOARD:
            show_board(g, board_vnum_of(g, item), ch)
        else:
            send_to_char(g, ch, "{}", desc)
            if isname(arg, item.name):
                _tell_of_item(g, ch, item, True)
        found = True
    for thing in room_contents(g, ch.in_room):
        if found:
            break
        if not char_can_see_obj(g, ch, thing):
            continue
        desc = find_exdesc(arg, thing.ex_description)
        if desc is None:
            continue
        i += 1
        if i != fnum:
            continue
        if thing.type_flag == c.ITEM_BOARD:
            show_board(g, board_vnum_of(g, thing), ch)
        else:
            send_to_char(g, ch, "{}", desc)
            _tell_of_thing(g, ch, thing)
        found = True

    # If an object was found back in generic_find
    if bits is not None:
        assert found_obj is not None
        if not found:
            show_obj_to_char(g, found_obj, ch, c.SHOW_OBJ_ACTION)
        elif show_obj_modifiers(g, found_obj, ch):
            send_to_char(g, ch, "\r\n")
    elif not found:
        send_to_char(g, ch, "You do not see that here.\r\n")


def look_out_window(g: GameWorld, ch: char_data, arg: str) -> None:
    from dbat import consts as c
    from dbat.entities.character_utils import char_get_exit, char_is_outside
    from dbat.entities.iterate import room_contents
    from dbat.entities.object_utils import obj_val_flagged
    from dbat.entities.relocate import find_vehicle_by_vnum
    from dbat.entities.room_utils import room_flagged, room_of
    from dbat.flag_set import flag_set
    from dbat.net.messages import act, act_target
    from dbat.systems.search import generic_find, isname
    from dbat.vnum import obj_vnum

    viewport: obj_data | None = None
    # First, lets find something to look out of or through.
    if arg:
        bits, _, viewport = generic_find(
            g, arg, flag_set(c.find_flag, [c.find_flag.obj_room, c.find_flag.obj_inv, c.find_flag.obj_equip]), ch
        )
        if bits is None or viewport is None:
            send_to_char(g, ch, "You don't see that here.\r\n")
            return
        if viewport.type_flag != c.ITEM_WINDOW:
            send_to_char(g, ch, "You can't look out that!\r\n")
            return
    elif char_is_outside(g, ch):
        send_to_char(g, ch, "But you are already outside.\r\n")
        return
    else:
        # the last window in the room
        for i in room_contents(g, ch.in_room):
            if i.type_flag == c.ITEM_WINDOW and isname("window", i.name):
                viewport = i
    if viewport is None:
        send_to_char(g, ch, "You don't seem to be able to see outside.\r\n")
        return
    if obj_val_flagged(viewport, c.container_flag.closeable) and obj_val_flagged(viewport, c.container_flag.closed):
        send_to_char(g, ch, "It is closed.\r\n")
        return

    target_room: room_vnum | None = None
    if viewport.value[c.VAL_WINDOW_UNUSED1] >= 0:
        # We are looking out of a vehicle
        vehicle = find_vehicle_by_vnum(g, obj_vnum(viewport.value[c.VAL_WINDOW_UNUSED1]))
        if vehicle is not None:
            target_room = vehicle.in_room
    elif viewport.value[c.VAL_WINDOW_UNUSED4] >= 0:
        target_room = room_vnum(viewport.value[c.VAL_WINDOW_UNUSED4])
    else:
        # the default "outside": the last way out to a room not indoors
        for door in range(c.NUM_OF_DIRS):
            exit_ = char_get_exit(g, ch, door)
            if (
                exit_ is not None
                and exit_.to_room is not None
                and not room_flagged(g, exit_.to_room, c.room_flag.indoors)
            ):
                target_room = exit_.to_room
    if room_of(g, target_room) is None:
        send_to_char(g, ch, "You don't seem to be able to see outside.\r\n")
        return
    if viewport.action_description:
        act(g, viewport.action_description, True, ch, viewport, None, act_target(c.act_to.actor))
    else:
        act(g, "$n looks out the window.", True, ch, None, None, act_target(c.act_to.room))
    send_to_char(g, ch, "You look outside and see:\r\n")
    look_at_room(g, target_room, ch, 0)


def _direction_named(word: str) -> int:
    """A direction named, or -1."""
    from dbat.consts import abbr_dirs, dirs
    from dbat.util.stringutils import search_block

    dir_ = search_block(word, dirs, False)
    return dir_ if dir_ >= 0 else search_block(word, abbr_dirs, False)


@ported("do_look")
def do_look(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat import consts as c
    from dbat.commands.informative.map import search_in_direction, search_room
    from dbat.commands.informative.show import list_char_to_char
    from dbat.entities.character_utils import char_aff_flagged, char_get_exit
    from dbat.entities.room_utils import room_of
    from dbat.registry import id_list
    from dbat.util.args import take_arg, take_word
    from dbat.util.stringutils import is_abbrev

    if ch.desc is None:
        return
    if ch.position < c.POS_SLEEPING:
        send_to_char(g, ch, "You can't see anything but stars!\r\n")
        return
    if char_aff_flagged(ch, c.aff_flag.blind):
        send_to_char(g, ch, "You can't see a damned thing, you're blind!\r\n")
        return
    if char_plr_flagged(ch, player_flag.eyec):
        send_to_char(g, ch, "You can't see a damned thing, your eyes are closed!\r\n")
        return
    room = room_of(g, ch.in_room)
    if (
        room_is_dark(g, ch.in_room)
        and not char_can_see_in_dark(g, ch)
        and not char_plr_flagged(ch, player_flag.auralight)
    ):
        send_to_char(g, ch, "It is pitch black...\r\n")
        list_char_to_char(g, room.people if room is not None else id_list(), ch)  # glowing red eyes
        return

    if subcmd == c.SCMD_READ:
        arg, _ = take_arg(argument)
        if not arg:
            send_to_char(g, ch, "Read what?\r\n")
        else:
            _look_at_target(g, ch, arg, True)
        return
    arg, rest = take_word(argument)
    arg2, rest = take_arg(rest)
    search = subcmd == c.SCMD_SEARCH

    def toward(dir_: int) -> None:
        if search:
            search_in_direction(g, ch, dir_)
        else:
            _look_in_direction(g, ch, dir_)

    exdescs = room.ex_description if room is not None else []
    if not arg:
        if search:
            search_room(g, ch)
        else:
            look_at_room(g, ch.in_room, ch, 1)
    elif is_abbrev(arg, "inside") and not arg2 and (char_get_exit(g, ch, c.INDIR) is not None or search):
        toward(c.INDIR)
    elif is_abbrev(arg, "inside") or is_abbrev(arg, "into") or is_abbrev(arg, "onto"):
        _look_in_obj(g, ch, arg2)
    elif (
        (is_abbrev(arg, "outside") or is_abbrev(arg, "through") or is_abbrev(arg, "thru"))
        and subcmd == c.SCMD_LOOK
        and arg2
    ) or (is_abbrev(arg, "outside") and subcmd == c.SCMD_LOOK and char_get_exit(g, ch, c.OUTDIR) is None):
        look_out_window(g, ch, arg2)
    elif (dir_ := _direction_named(arg)) >= 0 or (is_abbrev(arg, "towards") and (dir_ := _direction_named(arg2)) >= 0):
        toward(dir_)
    elif is_abbrev(arg, "at"):
        if search:
            send_to_char(g, ch, "That is not a direction!\r\n")
        else:
            _look_at_target(g, ch, arg2, False)
    elif is_abbrev(arg, "around"):
        found = False
        for i in exdescs:
            if i.keyword[:1] == ".":
                continue
            send_to_char(g, ch, "{}{}:\r\n{}", "\r\n" if found else "", i.keyword, i.description)
            found = True
        if not found:
            send_to_char(g, ch, "You couldn't find anything noticeable.\r\n")
    elif find_exdesc(arg, exdescs) is not None or not search:
        _look_at_target(g, ch, arg, False)
    else:
        send_to_char(g, ch, "That is not a direction!\r\n")


@ported("do_examine")
def do_examine(g: GameWorld, ch: char_data, argument: str, cmd: int, subcmd: int) -> None:
    from dbat import consts as c
    from dbat.flag_set import flag_set
    from dbat.systems.search import generic_find
    from dbat.util.args import take_arg

    arg, _ = take_arg(argument)
    if not arg:
        send_to_char(g, ch, "Examine what?\r\n")
        return
    # look_at_target() eats the number.
    _look_at_target(g, ch, arg, False)
    where = flag_set(
        c.find_flag, [c.find_flag.obj_inv, c.find_flag.obj_room, c.find_flag.char_room, c.find_flag.obj_equip]
    )
    _, _, tmp_object = generic_find(g, arg, where, ch)
    if tmp_object is not None and tmp_object.type_flag in (c.ITEM_DRINKCON, c.ITEM_FOUNTAIN, c.ITEM_CONTAINER):
        send_to_char(g, ch, "When you look inside, you see:\r\n")
        _look_in_obj(g, ch, arg)
