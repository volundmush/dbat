"""The migration: the live game's old data folder made into the new game's database, in one step that can be run again
and again (on a copy of the live folder, every night if wanted) until switch day:

    python -m dbat.migrate OLD_DATA NEW_FILE [--replace] [--report FILE] [--rehearse]

OLD_DATA is only read: a copy of it is worked in, its old world files (world/zon, wld, mob, obj, shp, gld and trg)
converted afresh, as dbat.convert_world and dbat.convert_content do, and read as dbat.import_world reads them (the
planet flags made zones, the landing tables sites, the house records Save Rooms); its players and the rest of the
game's state as dbat.import_state reads them. Then the rules in dbat/migrate/spec.py are applied (dbat/migrate/rules.py)
and what names a room they delete stops it (dbat/migrate/rewrite.py); the world, the state and the accounts are put
into a new database; the pods and capsule houses made Vehicles and Structures (dbat/migrate/property.py), and what
names their rooms rewritten to name their tiles; the spec's regions and space made Areas (dbat/migrate/areas.py,
dbat/migrate/space.py), and what names their rooms rewritten too; the zones laid out as dbat/migrate/zones.toml says
(dbat/migrate/layout.py, dbat/migrate/zones.py; --no-layout keeps them as they are); the last steps
(dbat/migrate/finish.py); and the game's own boot is run on it, with every player loaded, as the check. NEW_FILE is
written only if nothing stopped it; the report (NEW_FILE.report.txt) says what each step did and what stood in the
way. --rehearse then plays it (dbat/migrate/rehearse.py). Run it on a copy of the live folder,
not the one the game is using."""
