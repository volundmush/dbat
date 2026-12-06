# OLC code no journey reaches, and why (PYTHON_PORT.md §8.16)

Measured in O0 over the olc, commands, bot and login drivers and pytest, with the line numbers of that day (the
modules O9 deleted are named by what replaced them). A stage
that rewrites one of these either keeps it unreachable, removes it, or adds the journey that reaches it.

## olc/hsedit.py
- 61-65 `_list_guests`: a guest who isn't a player; only a hand-edited etc/hcontrol can hold one.
- 84: `log_leaving` with no zone; the opener always sets one.
- 93: an exit number past 11; the editor sets only -1 to 11.
- 117-122, 415-416: the direction menu's own check of the house's room; the main menu checks it first (option 3).
- 179-189: saving a new house when the list is full; the opener refuses a new house then.
- 285: `parse_guests`' last return; every guest state returns before it.
- 405-409 reached by "hsedit, an atrium direction that leads nowhere".

## The openers (olc/oasis.py until O9; commands/olc.py since)
- 131-132: a zone number of -1; the C++ got it by wrapping 4294967295, and Python's numbers don't wrap.
- 198, 206, 345, 351, 522, 530: the builder in no room; a player is always in one.
- 480-481, 622-623, 696-697, 743-744: an NPC or a connectionless caller; the commands are for players at a connection.
- 488-492: the help editor's ban on two named players (Tepsih, Rogoshen); no journey's builder has those names.
- 501, 594: a help or socials save that fails; the files are always writable in the fixture.
- 576-578: aedit by one below builder; the command itself needs builder.
- 672-674: cedit by one below greater god; the command itself needs implementor.

## The text editor (olc/text_editor.py since O2; it was olc/modify.py)
- The "abort from an unknown origin" SYSERR is gone: whoever opens the editor says whether an abort restores the text.
- systems/boards.py `_post_written`'s "Unable to find your message": aborting a post whose message is gone; nothing
  removes it while it's being written.
- net/nanny.py `_description_written` on an abort: the main menu's description (CON_EXDESC), outside OLC; the login
  driver doesn't abort one.

## Not reached, by reason (the rest)

**Behind a quirk** (to come up in O10's review):
- `GameWorld.delete_mob_prototype`, and `MobEditor.confirm_delete`'s yes and no, `script_left`: medit
  asks for numbers only (`ask_gated`), so the script submenu can't be left and deleting can't be answered (the C++
  plan's unfixed "numbers-only gate").

**Failures the fixture can't produce** (a write that fails, a lookup the caller already made):
- cedit 943-944, hedit 42-43, tedit 62-64 and 125-127, dg/olc 267-268: a file write failing.
- `GameWorld.put_object_prototype`/`delete_object_prototype`/`delete_room`'s refusals, `put_shop`/`put_guild`'s zone
  not found, `mark_unsaved`'s invalid zone, medit's and oedit's failed saves, `ZoneEditor.save`'s missing room: an
  add, delete or save given something its caller has already checked.
- `GameWorld.save_all` with help or socials unsaved (both are always saved to disk), or a save that fails.

**Can't happen as the code stands:**
- `Editor.log_leave` and `OasisCommand.edit`: base-class methods every subclass overrides.
- `OasisCommand.execute`: an NPC, no connection, or a state not PLAYING. (Chargen's stat pool, `StatPoints` since O3,
  takes its lines through the Editor's parse; the login driver reaches it.)
- cedit 870-894: `config_load_option` for tags the fixture's etc/config lacks (port, float, message, string, text,
  obsolete); the real-data reference loads them.
- cedit's `save_config` and `GameWorld.show_unsaved`: the config in the save list; cedit never adds it (it saves to disk, or only to memory).
- cedit 967-968, 987-988, script_editor 29-30: leading spaces or a sign before a number; the connection takes leading
  spaces off every line before an editor sees it.
- context_help 36-37: a context help text starting with the find-help character; the driver writes its own texts.
- hedit 174-177: an entry with no keywords or text; the help file can't hold one.
- redit 261-262, oedit 553-554, tedit 96: a line typed while the text editor is open; the text editor takes it.
- tedit 55-56, 70-71, 78-82, 151-155: an empty news save, a connection not playing, an unknown terminator.
- zedit `_attached_to`'s "????", `_describe`'s "<Unknown Command>", `_command_room`'s D and R: a trigger type,
  command letter or door command the menus can't make.
- commands/olc's mob and object lists with no prototypes at all.
- obj_edit 185-188, 244-246, 318-319, 345-346: the restring shop's item vanishing, or menu steps it can't reach.
- improved_edit 114-115, 392-393: formatting or listing an empty buffer, refused before.

**Reachable, left for the stage that rewrites the code** (each stage adds a journey if it changes that code):
- improved_edit 148-150, 177-178, 209-212, 228-229: `/f` over a range that ends mid-paragraph, and a word that
  pushes a line past the page width.
- zedit 609-610: a new command replacing an N.
- `GameWorld.delete_object_prototype`'s contents and zone commands, `delete_room`'s exits and zone commands,
  `Zone.remove_room_commands` and `GameWorld.create_zone` (partly): zone commands and exits pointing at
  something deleted.
- aedit 153-158, 196-197, 209-212; dg/olc 138-139, 295-296, 340-342; oedit 531-532, 920; sedit 172-175;
  commands/olc's zone links and room list exits to other zones, and tunnel into a zone that isn't there;
  `npc_msg_format_problem`'s "%d before %s".
