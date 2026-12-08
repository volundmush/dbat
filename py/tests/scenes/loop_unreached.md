# The main loop's code no scene reaches, and why (PYTHON_PORT.md §8.18)

Measured in M0 (2026-12-06) over every driver (login, commands, bot, live, techniques, combat, scripts fixture and
synthetic, olc, statedump) and pytest, with functions named rather than lines, since the stages move them. A stage that
rewrites one of these either keeps it unreachable, removes it, or adds what reaches it. M0's own scenes are in
loop_more.scenes (harness/scene_loop.py), and the command line's checks in tests/test_server_options.py.

Of the 2,316 lines in the loop's own files (net/server.py, net/game_loop.py, systems/local_limits.py, systems/mobact.py,
systems/weather.py, systems/zone_reset.py, entities/zone.py), and the in-scope parts of systems/rent.py and
storage/houses.py, 284 are unreached (951 before M0's scenes). The services in other modules (the wish system, the
per-player tick, broken machines, affect_update, the auction lots, the DG id statistics) are reached in full but for
the points listed.

## Reached by unit tests since M1, and what stays unreached

- loop/game_loop.py `GameLoop.handle_signals` (the wizlists reread, the emergency unban) and loop/clock.py
  `PulseClock.next`/`owed` (time going backwards, more than 30 seconds missed): tests/test_loop.py.
- net/poll_driver.py `PollDriver`: a poll that fails or is interrupted while asleep, a connection in error or hung up,
  one lost while reading or writing. The live server runs the driver, but none of these happen to it.

## Ends of the process

- net/server.py `_Checkpoint.check` (the deadlock timer's abort), `_load_surface_map`'s missing file (exits), `GameServer.shut_down`'s
  reboot (exits 52), `main`'s data directory that can't be entered (exits) and syntax check mode (-c, boots the world
  and exits); `_set_logname`'s value (-o is checked, but the log isn't opened by the tests).
- net/server.py `_load_surface_map`'s word that isn't a number: the fixture's map has none.

## The fixture world hasn't the place

- systems/zone_reset.py `pre_reset` and `prereset_gauntlet_zone`: the Gauntlet's zone (24) isn't in it.
- systems/local_limits.py `_void_load_room`'s special rooms (the past, 2002-2011, 2069, 2070, 101-139 and the senseis'
  rooms): none is in it.
- systems/local_limits.py `run_autowiz`: the configuration doesn't ask for autowiz (it runs ../bin/autowiz).

## Dead, or nearly (for the M9 review)

- systems/mobact.py `_go_for`'s animal (the growl and the bite): no scene has an aggressive animal meet a player.
  (Before M6 this said the growl was dead; it isn't, an animal growls. What is dead is its taking off, L3.)
- systems/mobact.py `_busy`'s special procedure that keeps the mob busy: the fixture's mobs with SPEC have procedures
  that return False; `_player_present` with no room.
- systems/local_limits.py `_corpse`: a carried corpse's decay told to its room (a carried object has no room), and its
  contents falling to the carrier's room after (the carried pass counts its timer down first).
- systems/local_limits.py `_wearing_stardust`: 26 pieces with 22 places to wear them (marked quirk).
- systems/zone_reset.py `_attach_trigger`'s room trigger for a room that doesn't exist and `attach`'s missing trigger: both
  raise, as the C++ crashed.
- systems/zone_reset.py `reset_zone`'s blocked reset: only the Gauntlet blocks one.

## Left to chance, or needing several things at once

- systems/local_limits.py: `_healthy_check`'s ailments not set up by the scene (wither, hydrozap); `_heal_limb`'s
  ability loss on recovery (axion dice against constitution); `_breathe` drowning; `_lava_burns` killing; `_poison`
  without a poisoner; the regeneration functions' combinations of an android absorber with a bed (`_hit_gain`,
  `_mana_gain`, `_move_gain`); gravity wearing someone out (`_move_gain`); a late sleeper waking, a super saiyan's 300th
  absorb, and telepathy learned from mental damage (`_update_flags`); a rent-free object's extraction and a portal
  burning out in an empty room (`_point_update_objects`, `_burns_out`).
- systems/mobact.py: a mob staying in its zone choosing an exit out of it, a shopkeeper's helper stealing, a junk
  collector selling.
- systems/zone_reset.py's commands (Zone.reset's since M8): 'P' into a container that has gone, 'E' refused by its
  wear trigger, 'V' for a scripted mob, the rooms' lava cooling (both chances).
- systems/weather.py: the remaining sky changes' chances; `_feel_star_phase`'s unknown phase (the wizard's set
  clamps it to 0-2; M7 dropped `_phase_powerup`'s, which nothing could reach).

## Quirks, and what M9 did with them

Kept byte-identical until M9 (2026-12-07), which proposed a fix for each and the user decided:

- Fixed: L1, L2 with L8 (-x and xap_objs removed), L4 (the full set is the ten pieces), L5, L6 (the death phase sets
  the phase to 0), L7, L9 (pulse_usage minutes, 0 for never), L10, L11 (told to the carrier and their room, or to
  whoever holds the container), L13, L14 (an Arlian's own rates, as help ARLIANS says: slow PL and ki, fast stamina),
  L15, L17.
- Kept: L3 (animals don't fly), L12 (left for now: the weather came from a 17-month calendar), L16 (nothing says
  what a 50 tier was for), L18 (resting is how players get limbs back).

```
Marked in the code (# quirk):
 L1  server.py      the -f pass knows no other option, so "-d lib -f my.cfg" takes "lib" for the port and stops
 L2  server.py      -x's message is logged before there is a log
 L3  mobact.py      an aggressive animal never takes off after flying prey: the test asks for a humanoid (it was
                    written down in M0 as never speaking; corrected in M6)
 L4  local_limits   the stardust armour's free zanzoken needs 26 pieces worn, with 22 places to wear them
 L5  local_limits   a broken limb's "feels a little better" shows the right arm's condition, and the left leg's
                    recovery says "as fully recovered"
 L6  weather.py     the Eldritch Star's death phase takes the bonus away but leaves the phase where it was
 L7  object_utils   once one gravity generator changes the gravity, every generator after it in the pass does too

Found in M0:
 L8  server.py      -x does nothing: xap_objs is set True after the options are read, whatever they say
 L9  game_loop.py   the usage report's period is pulse_sanity * 300 seconds (2.5 hours by default; the C++'s
                    comment says 5 minutes), and the configuration's pulse_usage is read but never used
 L10 local_limits   at level 100, gain_exp tells a human the full PL and a halfbreed the full stamina, though they
                    get 80% and 85% of it
 L11 local_limits   a carried corpse decaying is never told to the room (a carried object has no room)
 L12 weather.py     the pressure's season is months 9 to 16, but months run 0 to 11
 L13 player_tick    a switched-into android absorbing caps its drain by what the victim has, but takes none of it

Found in M5:
 L14 local_limits   an Arlian's own regeneration rate is set and then written over by everyone else's: in a
                    regeneration room for ki, health and stamina, and elsewhere for health (only ki elsewhere keeps it)
 L15 local_limits   a mind break wearing off costs wits by "no telepathy and 1 in 2, or no telepathy and 1 in 20": the
                    second chance (meant for telepaths, surely) can never apply to them

Found in M8:
 L16 zone_reset     a room's rebuilding tests for damage of 50 up, then 10 up, with the same mending for both (a tier
                    between 10 and 100 was surely meant)

Found in M9:
 L17 player_tick    an android that stops absorbing was meant to fight its victim, but the absorber it looks up is
                    itself, so neither fights
 L18 local_limits   resting grows a destroyed limb back, for anyone (a limb at 0 mends like the rest)
```
