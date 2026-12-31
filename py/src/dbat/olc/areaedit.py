"""The Area editor, areaedit (PYTHON_PORT.md, "Places"; aedit is the socials'): a copy of one Area, its Shapes and its
overrides, put into the world on saving. A builder may edit the Areas of the zones they may edit.

    areaedit 2          Area 2
    areaedit new 4      a new Area of zone 4 (numbered when it is saved)
    areaedit            the Area of the tile the builder stands in

Saving writes the Area's file at once. If a change takes away a tile someone or something is on, they go to the Area's
destination (the Void, if that has no tile either)."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dbat.consts import (
    RUNTIME_ROOM_FLAGS,
    AdminLevel,
    ConnectionState,
    ContextHelp,
    Direction,
    ExitFlag,
    LogLevel,
    PlaceSpecial,
    RoomFlag,
    ScriptType,
    Sector,
)
from dbat.entities.areas import (
    REACHES,
    Area,
    Coordinates,
    Shape,
    ShapeKind,
    TileOverride,
    copy_area,
    is_map_mark,
    put_area,
)
from dbat.entities.room import Exit
from dbat.olc.editor import Editor, clear_screen, yes_or_no
from dbat.olc.extra_desc import ExtraDescs, ExtraDescStyle
from dbat.olc.fields import Field, FieldKind, fields
from dbat.olc.improved_edit import send_editor_help
from dbat.olc.limits import MAX_EXIT_DESC, MAX_ROOM_DESC, MAX_ROOM_NAME
from dbat.olc.script_editor import ScriptList
from dbat.olc.text_editor import TextSlot, smash_tilde
from dbat.olc.widgets import ChoiceMenu, FlagMenu, room_flag_names
from dbat.structs import ExtraDescription
from dbat.util.log import mudlog
from dbat.util.stringutils import parse_int
from dbat.vnum import obj_vnum, raw_or_none, zone_vnum
lazy from dbat.net.session import GameSession
lazy from dbat.storage import history
lazy from dbat.storage.world import save_area

if TYPE_CHECKING:
    from dbat.entities import Zone

__all__ = ["AreaEditor", "start_area_editor"]

fields(
    Area,
    Field("name", FieldKind.TEXT, "Name", limit=MAX_ROOM_NAME),
    Field("zone_number", FieldKind.VNUM, "Zone"),
    Field("tile_name", FieldKind.TEXT, "Tile name", limit=MAX_ROOM_NAME),
    Field("description", FieldKind.TEXT_BLOCK, "Description", limit=MAX_ROOM_DESC),
    Field("sector", FieldKind.CHOICE, "Tile type", choices=Sector),
    Field("flags", FieldKind.FLAGS, "Room flags", choices=RoomFlag),
    Field("destination", FieldKind.TEXT, "Destination"),
    Field("wrap", FieldKind.TEXT, "Wrap"),
    Field("shapes", FieldKind.LIST, "Shapes"),
    Field("overrides", FieldKind.LIST, "Overrides"),
)
fields(
    Shape,
    Field("kind", FieldKind.CHOICE, "Kind", choices=ShapeKind),
    Field("centre", FieldKind.TEXT, "Centre"),
    Field("reach", FieldKind.LIST, "Reach"),
    Field("priority", FieldKind.NUMBER, "Priority"),
    Field("sector", FieldKind.CHOICE, "Tile type", choices=Sector),
    Field("name", FieldKind.TEXT, "Name", limit=MAX_ROOM_NAME),
    Field("description", FieldKind.TEXT_BLOCK, "Description", limit=MAX_ROOM_DESC),
    Field("flags", FieldKind.FLAGS, "Room flags", choices=RoomFlag),
    Field("gravity", FieldKind.NUMBER, "Gravity", low=0),
    Field("display", FieldKind.TEXT, "Map mark"),
)
fields(
    TileOverride,
    Field("sector", FieldKind.CHOICE, "Tile type", choices=Sector),
    Field("name", FieldKind.TEXT, "Name", limit=MAX_ROOM_NAME, empty_is_none=True),
    Field("description", FieldKind.TEXT_BLOCK, "Description", limit=MAX_ROOM_DESC),
    Field("flags", FieldKind.FLAGS, "Room flags", choices=RoomFlag),
    Field("gravity", FieldKind.NUMBER, "Gravity", low=0),
    Field("extra_descriptions", FieldKind.LIST, "Extra descriptions"),
    Field("exits", FieldKind.LIST, "Exits"),
    Field("triggers", FieldKind.LIST, "Triggers", ContextHelp.SCRIPT_MAIN_MENU),
    Field("display", FieldKind.TEXT, "Map mark"),
    Field("special", FieldKind.CHOICE, "Special procedure", choices=PlaceSpecial),
)

_KINDS = tuple(ShapeKind)
_MARK_PROMPT = "Enter its mark on a map, one character with its colour (@@GE; nothing for none) : "


def _sector_name(sector: Sector | None, none: str) -> str:
    return none if sector is None else sector.label


def _flags_name(flags: RoomFlag | None, none: str) -> str:
    return none if flags is None else flags.label_list() or "None"


def _read_coordinates(word: str) -> Coordinates | None:
    """Coordinates as "x:y:z" (or "x y z")."""
    parts = word.replace(":", " ").split()
    if len(parts) != 3 or not all(p.lstrip("-").isdigit() for p in parts):
        return None
    return Coordinates(int(parts[0]), int(parts[1]), int(parts[2]))


def _within(at: Coordinates, wrap: tuple[int, int]) -> bool:
    """Whether coordinates lie within a wrap (from 0:0, as wide and high as it is where it wraps)."""
    width, height = wrap
    return (not width or 0 <= at.x < width) and (not height or 0 <= at.y < height)


def _wrap_text(wrap: tuple[int, int]) -> str:
    width, height = wrap
    if not width and not height:
        return "None"
    return f"{width or 'no wrap'} east to west, {height or 'no wrap'} north to south"


def _reach_text(shape: Shape) -> str:
    return " ".join(f"{d.label[:1]}{shape.reach.get(d, 0)}" for d in REACHES)


def _mark_text(mark: str | None, none: str) -> str:
    """A map mark as a menu shows it: the mark, then how it is typed ("@GE@n (@@GE)")."""
    return none if mark is None else f"{mark}@n ({mark.replace('@', '@@')})"


def _exit_text(e: Exit | None) -> str:
    if e is None:
        return "@rblocked@n"
    door = f" (door{', ' + e.keyword if e.keyword else ''})" if ExitFlag.ISDOOR in e.exit_info else ""
    return f"to @c{e.to_room}@n{door}"


def _show_extra_desc(d: GameSession, desc: ExtraDescription, has_next: bool) -> None:
    clear_screen(d)
    d.send(
        f"@g1@n) Keyword: @y{desc.keyword or '<NONE>'}\r\n@g2@n) Description:\r\n@y{desc.description or '<NONE>'}\r\n"
        f"@g3@n) Goto next description: {'Set.' if has_next else 'Not Set.'}\r\nEnter choice (0 to quit) : "
    )


_EXTRA_DESCS = ExtraDescStyle(
    show=_show_extra_desc,
    keyword_prompt="Enter keywords, separated by spaces : ",
    description_prompt="Enter extra description:\r\n\r\n",
    says_unfinished=True,
    others_leave=False,
    contexts=(None, None, None),  # (no context help for areaedit yet)
)


class AreaEditor(Editor):
    """The Area editor: a copy of one Area, put into the world on saving."""

    def __init__(self, d: GameSession, area: Area, new: bool) -> None:
        super().__init__(d)
        self.area = copy_area(area)
        self.new = new  # (numbered when saved)
        self.changed = new
        self.shape: Shape | None = None
        self.at: Coordinates | None = None  # the override being edited
        self.way: Direction | None = None  # and the exit of it
        self.extras = ExtraDescs(self, _EXTRA_DESCS)
        self.script = ScriptList(self, ScriptType.ROOM)  # an override's triggers, as redit's are a room's
        self.flags = FlagMenu(
            self, room_flag_names(), RoomFlag.count(), 2,
            footer=lambda: f"\r\nRoom flags: @c{_flags_name(self._flags_target()[0], 'None')}@n\r\nEnter room flags, 0 "
            "to quit : ",
            toggle=self._toggle_flag, then=self._after_flags, invalid="That is not a valid choice!\r\n",
        )  # fmt: skip
        self._flags_then = self.menu
        self.exit_flags = FlagMenu(
            self, ("Pickproof", "Secret"), 2, 2,
            footer=lambda: f"\r\nDoor flags: @c{self._door_flags()}@n\r\nEnter door flags, 0 to quit : ",
            toggle=self._toggle_door_flag, then=self.exit_menu, invalid="That's not a valid choice!\r\n",
        )  # fmt: skip

    # ---- opening, leaving and saving ----

    @property
    def zone(self) -> Zone | None:
        return self.area.zone

    def log_leave(self) -> None:
        self.log_stops_editing(self.area.zone_number)

    def save_answer(self, line: str) -> None:
        save = yes_or_no(line)
        if save is None:
            self.send("Invalid choice!\r\nDo you wish to save your changes ? : ")
            return
        if save:
            self.save()
        self.leave()

    def save(self) -> None:
        g, ch = self.world, self.ch
        if self.new:
            self.area.number = g.next_area
            g.next_area += 1
        before = None if self.new else history.snapshot(g, "area", self.area.number)
        live = put_area(g, self.area)
        history.record(g, self.who(), "area", live.number, before)
        mudlog(g, LogLevel.COMPLETE, max(AdminLevel.BUILDER, ch.invis_level), True,
               f"OLC: {ch.display_name()} edits Area {live.number}.")  # fmt: skip
        if save_area(g, live):
            self.send(f"Area {live.number} saved to disk.\r\n")

    # ---- the main menu ----

    def menu(self) -> None:
        a = self.area
        self.clear_screen()
        number = "new" if self.new else str(a.number)
        self.send(
            f"-- Area number : [@c{number}@n]\r\n"
            f"@g1@n) Name        : @y{a.name}\r\n"
            f"@g2@n) Zone        : @c{raw_or_none(a.zone_number)}@n\r\n"
            f"@g3@n) Tile name   : @y{a.tile_name}\r\n"
            f"@g4@n) Description :\r\n@y{a.description}"
            f"@g5@n) Tile type   : @c{_sector_name(a.sector, 'None (tiles only in Shapes and overrides)')}@n\r\n"
            f"@g6@n) Room flags  : @c{_flags_name(a.flags, 'None')}@n\r\n"
            f"@g7@n) Destination : @c{a.destination}@n\r\n"
            f"@g8@n) Wrap        : @c{_wrap_text(a.wrap)}@n\r\n"
            f"@gS@n) Shapes      : @c{len(a.shapes)}@n\r\n"
            f"@gO@n) Overrides   : @c{len(a.overrides)}@n\r\n"
            "@gQ@n) Quit\r\nEnter choice : "
        )
        self.ask(self.main_choice)

    def main_choice(self, line: str) -> None:
        match line[:1].lower():
            case "q":
                if self.changed:
                    self.ask(self.save_answer, "Do you wish to save your changes? : ")
                else:
                    self.leave()
            case "1":
                self.ask(self.set_text(self.area, "name", MAX_ROOM_NAME, self.menu), "Enter the Area's name : ")
            case "2":
                self.ask(self.set_zone, "Enter the zone it belongs to : ")
            case "3":
                self.ask(self.set_text(self.area, "tile_name", MAX_ROOM_NAME, self.menu),
                         "Enter the name of a tile that has none of its own : ")  # fmt: skip
            case "4":
                self.describe(self.area, "a tile that has no description of its own", self.menu)
            case "5":
                self.choose_sector("-1 for none: tiles only in Shapes and overrides", self.set_area_sector)
            case "6":
                self._flags_then = self.menu
                self.flags.show()
            case "7":
                self.ask(self.set_destination, "Enter where #A<number> leads, as x:y:z : ")
            case "8":
                self.ask(self.set_wrap, "Enter how wide it is east to west and north to south where it wraps, "
                         "as width height (0 for not that way) : ")  # fmt: skip
            case "s":
                self.shapes_menu()
            case "o":
                self.overrides_menu()
            case _:
                self.send("Invalid choice!\r\n")
                self.menu()

    def set_text(self, owner: object, attr: str, limit: int, then: Callable0) -> Answer1:
        def answer(line: str) -> None:
            setattr(owner, attr, smash_tilde(line)[:limit])
            self.changed = True
            then()

        return answer

    def describe(self, owner: object, what: str, then: Callable0, attr: str = "description",
                 limit: int = MAX_ROOM_DESC) -> None:  # fmt: skip
        self.clear_screen()
        send_editor_help(self.d)
        self.send(f"Enter the description of {what}:\r\n\r\n")
        if text := getattr(owner, attr) or "":
            self.send(text)
        if getattr(owner, attr) is None:
            setattr(owner, attr, "")
        self.edit_text(TextSlot(owner, attr), limit, lambda _: then())
        self.changed = True

    def set_zone(self, line: str) -> None:
        zone = self.world.zone(zone_vnum(parse_int(line))) if line.strip().isdigit() else None
        if zone is None:
            self.send("There is no such zone.\r\n")
        elif not self.ch.can_edit_zone(zone):
            self.send("You can't give it to a zone you may not edit.\r\n")
        else:
            self.area.zone_number = zone.number
            self.changed = True
        self.menu()

    def set_destination(self, line: str) -> None:
        at = _read_coordinates(line)
        if at is None:
            self.send("That isn't x:y:z.\r\n")
        else:
            self.area.destination = self.area.normal(at)
            self.changed = True
        self.menu()

    def set_wrap(self, line: str) -> None:
        parts = line.replace("x", " ").replace(":", " ").split()
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            self.send("That isn't a width and a height.\r\n")
            self.menu()
            return
        wrap = (int(parts[0]), int(parts[1]))
        outside = [at for at in [*self.area.overrides, self.area.destination] if not _within(at, wrap)]
        if outside:
            self.send(f"@RWhere it wraps, its tiles are from 0:0: {', '.join(map(str, outside[:5]))} "
                      f"{'lies' if len(outside) == 1 else 'lie'} beyond that. Move or delete "
                      f"{'it' if len(outside) == 1 else 'them'} first.@n\r\n")  # fmt: skip
        else:
            self.area.wrap = wrap
            self.changed = True
        self.menu()

    def choose_sector(self, none: str, answer: Answer1) -> None:
        ChoiceMenu(self, Sector.labels(), len(Sector), 3, f"\r\nEnter tile type ({none}) : ",
                   choose=lambda n: True, then=lambda: None, invalid="").show()  # fmt: skip
        self.ask(answer)

    def set_area_sector(self, line: str) -> None:
        self.area.sector = self._read_sector(line, self.area.sector)
        self.menu()

    def _read_sector(self, line: str, was: Sector | None) -> Sector | None:
        n = parse_int(line)
        if n == -1:
            self.changed = True
            return None
        sector = Sector.by_id(n) if line.strip() else None
        if sector is None:
            self.send("Invalid choice!\r\n")
            return was
        self.changed = True
        return sector

    # ---- flags: the Area's, a Shape's or an override's ----

    def _flags_target(self) -> tuple[RoomFlag | None, object]:
        if self._flags_then == self.menu:
            return self.area.flags, self.area
        if self._flags_then == self.shape_menu:
            return nn_shape(self).flags, nn_shape(self)
        return self.override().flags, self.override()

    def _toggle_flag(self, n: int) -> None:
        if (flag := RoomFlag.from_bit(n - 1)) is not None and flag in RUNTIME_ROOM_FLAGS:
            return
        flags, owner = self._flags_target()
        setattr(owner, "flags", (flags if flags is not None else RoomFlag(0)).toggled_bit(n - 1))  # noqa: B010
        self.changed = True

    def _after_flags(self) -> None:
        self._flags_then()

    # ---- Shapes ----

    def shapes_menu(self) -> None:
        self.clear_screen()
        self.send("-- Shapes (the highest priority wins; between equals, the later one)\r\n")
        for i, s in enumerate(self.area.shapes, 1):
            self.send(
                f"@g{i:>2}@n) {s.kind.value} at @c{s.centre}@n reach {_reach_text(s)}, priority {s.priority}, "
                f"{s.sector.label}{f', @y{s.name}@n' if s.name else ''}\r\n"
            )
        self.send("@gA@n) Add a Shape\r\n@gD@n) Delete a Shape\r\n@gQ@n) Back\r\n"
                  "Enter a Shape's number to edit it, or a choice : ")  # fmt: skip
        self.ask(self.shapes_choice)

    def shapes_choice(self, line: str) -> None:
        match line[:1].lower():
            case "q":
                self.menu()
            case "a":
                sector = self.area.sector if self.area.sector is not None else Sector.INSIDE
                self.area.shapes.append(Shape(sector=sector))
                self.changed = True
                self.shape = self.area.shapes[-1]
                self.shape_menu()
            case "d":
                self.ask(self.delete_shape, "Delete which Shape? : ")
            case _:
                n = parse_int(line)
                if 1 <= n <= len(self.area.shapes):
                    self.shape = self.area.shapes[n - 1]
                    self.shape_menu()
                else:
                    self.send("Invalid choice!\r\n")
                    self.shapes_menu()

    def delete_shape(self, line: str) -> None:
        n = parse_int(line)
        if 1 <= n <= len(self.area.shapes):
            del self.area.shapes[n - 1]
            self.changed = True
        else:
            self.send("There is no such Shape.\r\n")
        self.shapes_menu()

    def shape_menu(self) -> None:
        s = nn_shape(self)
        self.clear_screen()
        self.send(
            f"@g1@n) Kind        : @c{s.kind.value}@n\r\n"
            f"@g2@n) Centre      : @c{s.centre}@n\r\n"
            f"@g3@n) Reach       : @c{_reach_text(s)}@n\r\n"
            f"@g4@n) Priority    : @c{s.priority}@n\r\n"
            f"@g5@n) Tile type   : @c{s.sector.label}@n\r\n"
            f"@g6@n) Name        : @y{s.name or "(the Area's)"}\r\n"
            f"@g7@n) Description :\r\n@y{s.description or "(the Area's)\r\n"}"
            f"@g8@n) Room flags  : @c{_flags_name(s.flags, "(the Area's)")}@n\r\n"
            f"@g9@n) Gravity     : @c{s.gravity if s.gravity is not None else "(the Area's)"}@n\r\n"
            f"@gM@n) Map mark    : {_mark_text(s.display, '(none)')}\r\n"
            "@gQ@n) Back\r\nEnter choice : "
        )
        self.ask(self.shape_choice)

    def shape_choice(self, line: str) -> None:
        s = nn_shape(self)
        match line[:1].lower():
            case "q":
                self.shapes_menu()
            case "1":
                s.kind = _KINDS[(_KINDS.index(s.kind) + 1) % len(_KINDS)]
                self.changed = True
                self.shape_menu()
            case "2":
                self.ask(self.set_centre, "Enter its centre, as x:y:z : ")
            case "3":
                self.ask(self.set_reach, "Enter how far it reaches north, east, south, west, up and down (six "
                         "numbers) : ")  # fmt: skip
            case "4":
                self.ask_number(self.set_priority, "Enter its priority : ")
            case "5":
                self.choose_sector("-1 to leave it", self.set_shape_sector)
            case "6":
                self.ask(self.set_text(s, "name", MAX_ROOM_NAME, self.shape_menu),
                         "Enter its tiles' name (nothing for the Area's) : ")  # fmt: skip
            case "7":
                self.describe(s, "its tiles (nothing for the Area's)", self.shape_menu)
            case "8":
                self._flags_then = self.shape_menu
                self.ask(self.shape_flags_answer, "Its own room flags, or the Area's? (O/A) : ")
            case "9":
                self.ask(self.set_gravity(s, self.shape_menu), "Enter its gravity (nothing for the Area's) : ")
            case "m":
                self.ask(self.set_display(s, self.shape_menu), _MARK_PROMPT)
            case _:
                self.send("Invalid choice!\r\n")
                self.shape_menu()

    def set_centre(self, line: str) -> None:
        at = _read_coordinates(line)
        if at is None:
            self.send("That isn't x:y:z.\r\n")
        else:
            nn_shape(self).centre = at
            self.changed = True
        self.shape_menu()

    def set_reach(self, line: str) -> None:
        words = line.split()
        if len(words) != len(REACHES) or not all(w.isdigit() for w in words):
            self.send("That isn't six numbers, none below 0.\r\n")
        else:
            nn_shape(self).reach = {d: int(w) for d, w in zip(REACHES, words, strict=True) if int(w)}
            self.changed = True
        self.shape_menu()

    def set_priority(self, line: str) -> None:
        nn_shape(self).priority = parse_int(line)
        self.changed = True
        self.shape_menu()

    def set_shape_sector(self, line: str) -> None:
        s = nn_shape(self)
        if parse_int(line) != -1 and (sector := self._read_sector(line, s.sector)) is not None:
            s.sector = sector
        self.shape_menu()

    def shape_flags_answer(self, line: str) -> None:
        s = nn_shape(self)
        match line[:1].lower():
            case "a":
                s.flags = None
                self.changed = True
                self.shape_menu()
            case "o":
                if s.flags is None:
                    s.flags = RoomFlag(0)
                self.flags.show()
            case _:
                self.shape_menu()

    def set_gravity(self, owner: Shape | TileOverride, then: Callable0) -> Answer1:
        def answer(line: str) -> None:
            if not line.strip():
                owner.gravity = None
            elif line.strip().isdigit():
                owner.gravity = int(line)
            else:
                self.send("That isn't a number.\r\n")
                then()
                return
            self.changed = True
            then()

        return answer

    def set_display(self, owner: Shape | TileOverride, then: Callable0) -> Answer1:
        def answer(line: str) -> None:
            mark = line.strip()
            if not mark:
                owner.display = None
            elif is_map_mark(mark):
                owner.display = mark
            else:
                self.send("A map mark is one character, with its colour (@@GE).\r\n")
                then()
                return
            self.changed = True
            then()

        return answer

    # ---- overrides ----

    def overrides_menu(self) -> None:
        self.clear_screen()
        self.send("-- Overrides (each takes what it doesn't set from the Shape under it)\r\n")
        for i, (at, o) in enumerate(sorted(self.area.overrides.items()), 1):
            exits = ", ".join(f"{d.label} {_exit_text(e)}" for d, e in o.exits.items())
            self.send(f"@g{i:>2}@n) @c{at}@n{f' @y{o.name}@n' if o.name else ''}{f'  exits: {exits}' if exits else ''}"
                      "\r\n")  # fmt: skip
        self.send("@gN@n) Edit the override at coordinates (x:y:z), or here\r\n@gD@n) Delete an override\r\n"
                  "@gQ@n) Back\r\nEnter an override's number to edit it, or a choice : ")  # fmt: skip
        self.ask(self.overrides_choice)

    def _overrides(self) -> list[Coordinates]:
        return sorted(self.area.overrides)

    def overrides_choice(self, line: str) -> None:
        match line[:1].lower():
            case "q":
                self.menu()
            case "n":
                self.ask(self.edit_override_at, "Edit the override at (x:y:z, or here) : ")
            case "d":
                self.ask(self.delete_override, "Delete which override? : ")
            case _:
                n = parse_int(line)
                if 1 <= n <= len(self.area.overrides):
                    self.at = self._overrides()[n - 1]
                    self.override_menu()
                else:
                    self.send("Invalid choice!\r\n")
                    self.overrides_menu()

    def edit_override_at(self, line: str) -> None:
        here = self.ch.location
        if line.strip().lower() == "here":
            if here.area != self.area.number or here.at is None or self.new:
                self.send("You aren't standing in this Area.\r\n")
                self.overrides_menu()
                return
            at = here.at
        else:
            found = _read_coordinates(line)
            if found is None:
                self.send("That isn't x:y:z.\r\n")
                self.overrides_menu()
                return
            at = self.area.normal(found)
        if at not in self.area.overrides:
            self.area.overrides[at] = TileOverride()
            self.changed = True
        self.at = at
        self.override_menu()

    def delete_override(self, line: str) -> None:
        n = parse_int(line)
        if 1 <= n <= len(self.area.overrides):
            del self.area.overrides[self._overrides()[n - 1]]
            self.changed = True
        else:
            self.send("There is no such override.\r\n")
        self.overrides_menu()

    def override(self) -> TileOverride:
        assert self.at is not None
        return self.area.overrides[self.at]

    def override_menu(self) -> None:
        o = self.override()
        self.clear_screen()
        under = "(the Shape's)"
        self.send(
            f"-- Override at [@c{self.at}@n]\r\n"
            f"@g1@n) Tile type   : @c{_sector_name(o.sector, under)}@n\r\n"
            f"@g2@n) Name        : @y{o.name if o.name is not None else under}\r\n"
            f"@g3@n) Description :\r\n@y{o.description if o.description is not None else under + '\r\n'}"
            f"@g4@n) Room flags  : @c{_flags_name(o.flags, under)}@n\r\n"
            f"@g5@n) Gravity     : @c{o.gravity if o.gravity is not None else under}@n\r\n"
            f"@g6@n) Extra descriptions : @c{len(o.extra_descriptions or [])}@n\r\n"
        )
        for d in Direction:
            if d in o.exits:
                self.send(f"   {d.label:<9}: {_exit_text(o.exits[d])}\r\n")
        self.send(
            f"@g7@n) Exits\r\n@g8@n) Triggers    : @c{len(o.triggers)}@n\r\n"
            f"@g9@n) Map mark    : {_mark_text(o.display, under)}\r\n"
            f"@gS@n) Special     : @c{o.special.label if o.special is not None else 'None'}@n\r\n"
            "@gQ@n) Back\r\nEnter choice : "
        )
        self.ask(self.override_choice)

    def override_choice(self, line: str) -> None:
        o = self.override()
        match line[:1].lower():
            case "q":
                self.overrides_menu()
            case "1":
                self.choose_sector("-1 for the Shape's", self.set_override_sector)
            case "2":
                self.ask(self.set_override_name, "Enter its name (nothing for the Shape's) : ")
            case "3":
                self.ask(self.override_description_answer, "Its own description, or the Shape's? (O/S) : ")
            case "4":
                self._flags_then = self.override_menu
                self.ask(self.override_flags_answer, "Its own room flags, or the Shape's? (O/S) : ")
            case "5":
                self.ask(self.set_gravity(o, self.override_menu), "Enter its gravity (nothing for the Shape's) : ")
            case "6":
                if o.extra_descriptions is None:
                    o.extra_descriptions = []
                self.changed = True
                self.extras.open(o.extra_descriptions, self.override_menu)
            case "7":
                self.ask(self.choose_exit, "Which way? (a direction) : ")
            case "8":
                self.script.triggers = list(o.triggers)
                self.script.open(then=self.triggers_done)
            case "9":
                self.ask(self.set_display(o, self.override_menu), _MARK_PROMPT.replace("none", "the Shape's"))
            case "s":
                names = ", ".join(p.name.lower() for p in PlaceSpecial)
                self.ask(self.set_special, f"Enter its special procedure ({names}; nothing for none) : ")
            case _:
                self.send("Invalid choice!\r\n")
                self.override_menu()

    def triggers_done(self) -> None:
        """The script editor left: the override takes its list (the tile in play takes it as the Area is saved)."""
        o = self.override()
        if self.script.triggers != o.triggers:
            o.triggers = list(self.script.triggers)
            self.changed = True
        self.override_menu()

    def set_special(self, line: str) -> None:
        word = line.strip().lower()
        if not word:
            self.override().special = None
        elif (found := PlaceSpecial.__members__.get(word.upper())) is not None:
            self.override().special = found
        else:
            self.send("There is no such special procedure.\r\n")
            self.override_menu()
            return
        self.changed = True
        self.override_menu()

    def set_override_sector(self, line: str) -> None:
        o = self.override()
        o.sector = self._read_sector(line, o.sector)
        self.override_menu()

    def set_override_name(self, line: str) -> None:
        self.override().name = smash_tilde(line)[:MAX_ROOM_NAME] or None
        self.changed = True
        self.override_menu()

    def override_description_answer(self, line: str) -> None:
        o = self.override()
        match line[:1].lower():
            case "s":
                o.description = None
                self.changed = True
                self.override_menu()
            case "o":
                self.describe(o, "this tile", self.override_menu)
            case _:
                self.override_menu()

    def override_flags_answer(self, line: str) -> None:
        o = self.override()
        match line[:1].lower():
            case "s":
                o.flags = None
                self.changed = True
                self.override_menu()
            case "o":
                if o.flags is None:
                    o.flags = RoomFlag(0)
                self.flags.show()
            case _:
                self.override_menu()

    # ---- an override's exits ----

    def choose_exit(self, line: str) -> None:
        way = Direction.find(line.strip())
        if way is None:
            self.send("That isn't a direction.\r\n")
            self.override_menu()
            return
        self.way = way
        self.exit_menu()

    def exit(self) -> Exit | None:
        assert self.way is not None
        return self.override().exits.get(self.way)

    def exit_menu(self) -> None:
        o, way = self.override(), self.way
        assert way is not None
        self.clear_screen()
        if way not in o.exits:
            state = "worked out (to the tile next door, if there is one)"
        else:
            state = _exit_text(o.exits[way])
        e = self.exit()
        self.send(f"-- Exit {way.label} of [@c{self.at}@n]: {state}\r\n"
                  "@g1@n) Lead to a place (a room, or #A<n>:x:y:z)\r\n@g2@n) Block it\r\n"
                  "@g3@n) Work it out again (no exit of the override's)\r\n")  # fmt: skip
        if e is not None:
            self.send(
                f"@g4@n) Door        : @c{'Yes' if ExitFlag.ISDOOR in e.exit_info else 'No'}@n\r\n"
                f"@g5@n) Door name   : @y{e.keyword or '<NONE>'}@n\r\n"
                f"@g6@n) Key         : @c{raw_or_none(e.key)}@n\r\n"
                f"@g7@n) Door flags  : @c{self._door_flags()}@n\r\n"
                f"@g8@n) Description :\r\n@y{e.general_description or '<NONE>\r\n'}"
            )
        self.send("@gQ@n) Back\r\nEnter choice : ")
        self.ask(self.exit_choice)

    def exit_choice(self, line: str) -> None:
        o, way, e = self.override(), self.way, self.exit()
        assert way is not None
        match line[:1].lower():
            case "q":
                self.override_menu()
                return
            case "1":
                self.ask(self.set_exit_to, "Lead where? (a room's number, or #A<n>:x:y:z) : ")
                return
            case "2":
                o.exits[way] = None
                self.changed = True
            case "3":
                o.exits.pop(way, None)
                self.changed = True
            case "4" if e is not None:
                e.exit_info = e.exit_info.with_flag(ExitFlag.ISDOOR, ExitFlag.ISDOOR not in e.exit_info)
                if ExitFlag.ISDOOR not in e.exit_info:
                    e.exit_info = ExitFlag(0)
                self.changed = True
            case "5" if e is not None:
                self.ask(self.set_text(e, "keyword", MAX_ROOM_NAME, self.exit_menu), "Enter the door's name : ")
                return
            case "6" if e is not None:
                self.ask_number(self.set_key, "Enter the key's number (-1 for none) : ")
                return
            case "7" if e is not None:
                self.exit_flags.show()
                return
            case "8" if e is not None:
                self.describe(e, "the exit", self.exit_menu, "general_description", MAX_EXIT_DESC)
                return
            case _:
                self.send("Invalid choice!\r\n")
        self.exit_menu()

    def set_exit_to(self, line: str) -> None:
        there = self.world.find_location(line.strip())
        if there is None:
            self.send("There is no such place.\r\n")
        else:
            o, way = self.override(), self.way
            assert way is not None
            e = o.exits.get(way)
            if e is None:
                o.exits[way] = Exit(to_room=there)
            else:
                e.to_room = there
            self.changed = True
        self.exit_menu()

    def set_key(self, line: str) -> None:
        e = self.exit()
        assert e is not None
        n = parse_int(line)
        e.key = None if n < 0 else obj_vnum(n)
        self.changed = True
        self.exit_menu()

    def _door_flags(self) -> str:
        e = self.exit()
        if e is None:
            return "None"
        names = [
            n for flag, n in ((ExitFlag.PICKPROOF, "Pickproof"), (ExitFlag.SECRET, "Secret")) if flag in e.exit_info
        ]
        return " ".join(names) or "None"

    def _toggle_door_flag(self, n: int) -> None:
        e = self.exit()
        assert e is not None
        flag = (ExitFlag.PICKPROOF, ExitFlag.SECRET)[n - 1]
        e.exit_info = e.exit_info.with_flag(flag, flag not in e.exit_info)
        if e.exit_info & (ExitFlag.PICKPROOF | ExitFlag.SECRET):
            e.exit_info |= ExitFlag.ISDOOR  # (only a door has them)
        self.changed = True


type Callable0 = Callable[[], None]
type Answer1 = Callable[[str], None]


def nn_shape(e: AreaEditor) -> Shape:
    assert e.shape is not None
    return e.shape


def start_area_editor(d: GameSession, area: Area, new: bool) -> None:
    """The editor opened on a copy of the Area (a new one isn't in the world until it is saved)."""
    g, ch = d.world, d.character
    assert ch is not None
    editor = AreaEditor(d, area, new)
    editor.attach()
    editor.menu()
    editor.open(ConnectionState.AREAEDIT)
    mudlog(g, LogLevel.COMPLETE, AdminLevel.BUILDER, True,
           f"OLC: (areaedit) {ch.display_name()} starts editing zone {raw_or_none(area.zone_number)} allowed zone "
           f"{raw_or_none(ch.olc_zone)}")  # fmt: skip
