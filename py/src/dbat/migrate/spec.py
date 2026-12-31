"""The migration's rules: what the old world becomes (Andrew's to change). Each run of dbat.migrate applies them to a
fresh copy of the old world, so changing one and running again is how to try it; the report beside the new database
says what each did, and what stood in the way.

What they can say (dbat/migrate/rules.py):

- zones: new zones, to hold others or rooms moved to them.
      NewZone(700, "The Afterlife"), NewZone(701, "King Kai's Planet", parent=700, settings={"gravity": 10})
- parents: the zone each is in (None: in none). A planet's zone is named by its key.
      {612: Planet("earth"), 345: None}
- settings: a zone's settings to change, by their names in world_json.ZoneSettings.
      {Planet("vegeta"): {"gravity": 10}, 610: {"dragon_balls": False}}
- moved: rooms to put in another zone; their numbers stay.
      {12345: 700, Rooms(12400, 12499): Planet("namek")}
- deleted: rooms to delete. Anything that still leads to one (an exit, a landing site, a shop, a start room) stops
  the migration, listed in the report, until the spec or the world changes.
      [Rooms(9900, 9999), 4321]
- scripts: a trigger's line changed, which must be as the rule says it was (else the migration stops): before the
  regions are made Areas, for a test the rewriting can't change (a room's number compared by order).
      ScriptLine(13309, 5, was="if %actor.room.vnum% < 10000", now="if %actor.room.planet% != namek")
- areas: a region's rooms made one Area of a zone, exactly (dbat/migrate/areas.py): laid out by their compass exits
  from start, put at `at`, within the wrap; an exit that disagrees with the layout stops it, unless fixed to the grid
  (to_grid). The zones left with no rooms, and holding no zone or Area, are deleted.
      RegionArea("Namek", Rooms(10000, 11599), zone=100, start=10000, at=(0, 39), wrap=(40, 40),
                 to_grid=[(10041, "northeast")])
- space: the rooms the old map (surface.map) places made one Area of a zone, after everything else: what names one
  names its tile then (dbat/migrate/space.py); the space zones left with no rooms, and owning nothing, are deleted.
      SpaceArea(zone=200, first=20000)

The import has already made the planets' zones of the old planet flags (storage/planets.py): the report lists every
zone, with its number and planet. After every rule, each empty zone is deleted (no rooms, Areas or zones in it), and
every room's resets are checked to run as they did (dbat/migrate/finish.py)."""

from __future__ import annotations

from dbat.legacy.landing import ORBITS
from dbat.migrate.rules import NewZone, Planet, RegionArea, Rooms, ScriptLine, SpaceArea, Spec

__all__ = ["SPEC"]

SPACE, BLUE_WORMHOLE, RED_WORMHOLE, LOW_VEGETA_ORBIT = 200, 213, 214, 216

SPEC = Spec(
    zones=[
        NewZone(BLUE_WORMHOLE, "Blue Wormhole", parent=SPACE),
        NewZone(RED_WORMHOLE, "Red Wormhole", parent=SPACE),
        # (Vegeta's gravity is 10: its low orbit keeps the none it had)
        NewZone(LOW_VEGETA_ORBIT, "Low Vegeta Orbit", parent=Planet("vegeta"), settings={"gravity": 0}),
    ],
    parents={203: SPACE, 204: SPACE, 206: SPACE},
    settings={
        SPACE: {"name": "Space", "flags": ["space_map"]},
        203: {"name": "Space: spare objects"},
        204: {"name": "Ship windows and controls"},
        206: {"name": "Saiyan pods"},
        100: {"name": "Namekian Ocean"},  # Namek's surface, its Area (its rooms were "Namek: Miscellaneous")
    },
    moved={
        Rooms(60, 65): BLUE_WORMHOLE,
        Rooms(66, 70): RED_WORMHOLE,
        **{room: (LOW_VEGETA_ORBIT if key == "vegeta" else Planet(key)) for key, room in ORBITS.items()},
    },
    deleted=[],
    scripts=[
        # the Ajissa Plant Trigger's test of being on Namek, by its rooms' numbers: false on its tiles
        ScriptLine(
            13309,
            5,
            was="elseif (%actor.room.vnum% > 11999 || %actor.room.vnum% < 10000)",
            now="elseif %actor.room.planet% != namek",
        ),
    ],
    areas=[
        # Namek's surface: 40 by 40 rooms that wrap every way, in zones 100 to 115 (101 to 115 are deleted, left empty)
        RegionArea(
            "Namek",
            Rooms(10000, 11599),
            zone=100,
            start=10000,
            at=(0, 39),
            wrap=(40, 40),
            to_grid=[(10041, "northeast")],
        ),
    ],
    space=SpaceArea(zone=SPACE, first=20000),
)
