"""The migration: the live game's old data folder made into the new game's database, in one step that can be run again
and again (on a copy of the live folder, every night if wanted) until switch day:

    python -m dbat.migrate OLD_DATA NEW_FILE [--replace] [--report FILE]

OLD_DATA is only read: a copy of it is worked in, its old world files (world/zon, wld, mob, obj, shp, gld and trg)
converted afresh, as dbat.convert_world and dbat.convert_content do, and read as dbat.import_world reads them (the
planet flags made zones, the landing tables sites, the house records Save Rooms). Then the rules in
dbat/migrate/spec.py are applied (dbat/migrate/rules.py), the world is put into a new database, and the game's own
boot is run on it, as the check. NEW_FILE is written only if nothing stopped it; the report (NEW_FILE.report.txt)
says what each step did and what stood in the way. Run it on a copy of the live folder, not the one the game is using.

So far it migrates the world (the migration's M7); the players and the rest of the game's state follow."""
