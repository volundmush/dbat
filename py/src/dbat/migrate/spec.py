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

The import has already made the planets' zones of the old planet flags (storage/planets.py): the report lists every
zone, with its number and planet."""

from __future__ import annotations

from dbat.migrate.rules import Spec

__all__ = ["SPEC"]

SPEC = Spec(
    zones=[],
    parents={},
    settings={},
    moved={},
    deleted=[],
)
