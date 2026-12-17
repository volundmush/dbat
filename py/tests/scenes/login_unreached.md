# Networking code no journey reaches, and why (PORT_HISTORY.md §8.17)

Measured in N0 over the login, commands, bot and live drivers and pytest, with the line numbers of that day. A stage
that rewrites one of these either keeps it unreachable, removes it, or adds the journey that reaches it. N0's own
journeys are in login_more.grid.

Of the 2,681 lines in scope, 205 are unreached (657 before N0's journeys); all are listed here.

## Dead code
- net/chargen.py 1242, 1244: `_next_step` from a help menu; choosing in a help menu shows the help and never steps on.
- net/chargen.py 1310, 1312, 1314: a base PL, ki or stamina of 0 or less after creation's rolls; the rolls never give
  one.
- net/chargen.py 1484-1486: stat points with an empty pool when a stat is set; the stat's old value always goes back
  into the pool first.
- net/chargen.py 866: a trait's gain that is neither a dice roll nor a fixed number; every trait is one of the two.
- net/login.py `parse_line`: a session in a state no menu knows, or a menu line with no character; every state
  that can be entered has a handler, and logging in always makes the character first.
- net/chargen.py `StatPoints.log_leave` (which logs nothing since N8, Q20): hanging up during stat points ("more:
  chargen, hanging up during stat points") frees a character who isn't playing before it lets go of the editor, so
  `Editor.leave()` finds no character and never calls it.
- net/input.py 32: a queued line longer than an input line; typed lines are cut before they're queued, and aliases
  can't grow one past it.
- net/prompt.py `_gauge`'s percentage with a maximum ki or stamina of 0 or less (305, 331 then); a playing character
  always has some.

## Failures the fixture can't produce
- structs.py `Account.load`, `save`, `create` and `delete`, net/accounts.py `finger_account`'s bugged file (N5
  moved them; 35, 37-38, 65-66, 108, 122-123 then): an account file that can't be read or written, or that's gone while
  its owner is in the account menu.
- net/connection.py `get_max_players`: a player limit of 0 or less (the server exits); `accept_waiting`: an accept()
  that fails.
- net/output.py `flush_output`'s and `send_now`'s lost client (137-138, 173-174 then), net/input.py 147: a socket
  write that fails; the harness's sockets don't.
- net/copyover.py 206-223: a copyover aborted because the server can't be run or the copyover file can't be written.

## Copyover's own process
The live check (harness/live.py) runs a real copyover, but its second process isn't measured. Recovering the players
(net/copyover.py 91-105, 129-131, 140, 149-159, 238-265) and the copyover itself (177-195, 225, 238-244) are checked
by the live check's output instead. 54-60 (an editor in REDIT, OEDIT or MEDIT, or a playing connection with no
character, told of a copyover), 73-74 (the timer running out) and 81 (the last 30 seconds' warnings) are left to it
too: running a copyover out from a journey would exec the test process.

## Needs more than a journey can set up
- net/login.py `start_room`, `_room_or_void`, `_settle_entered_player`: a start or load room that has been
  deleted, or a player put in the Void or room 1 as they enter; the scene bindings can't set a player's load room.
- net/login.py `place_player`: a charmed mob whose master logs back in; `apply_race`: entering under a full moon
  with a tail, and the innate telepathy mutation or a Kai genome (the binding sets a genome by number, not this one);
  `reset_session_state`: a character whose RP is above its total RP (the binding sets both).
- net/login.py `_pay_player_count_rewards`, `_pay_login_interest`: a player count within four of the record but below
  it, and reconnecting with no bank interest; each needs the world's counters set between two logins.
- net/login.py `_close_other_connections`: taking over your own body while an immortal is switched into it, and a
  snooped body being usurped; each needs three connections at once.
- net/login.py `_sweep_linkless_bodies`: two bodies of one player left in the game; theoretically there are none.
- net/login.py `_enter_game`: rent that couldn't be paid; needs a rent file whose cost the player can't meet.
- `Account.save` with no name, net/accounts.py `finger_account` and `reward_offline_user` (49, 62-63, 87-94 then):
  saving an account with no name, finger of an account that doesn't exist (finger checks the player first), and
  rewarding an account offline (`reward` and `rpp`, wizard commands).
- structs.py `GameWorld.accept`: the 1,000th connection number wrapping to 1. net/connection.py `close_session`: a
  snooper closing (only the snooped closing is journeyed), hanging up while writing mail, and closing while switched,
  with the body still connected.
- net/chargen.py 263-265: giving back a negative trait whose points are already spent; 634: a race that costs RPP
  (none does in the fixture); 1479: a stat set above 100 with more than 100 points in the pool.
- net/game_loop.py 59: an alias line with no first word; 156-167, 279-281: the heartbeat's UID and usage logs and the
  time save, out of scope (the heartbeat table).
- net/prompt.py (N4 made it part functions; the differential check in N4 compared 20,000 random characters'
  prompts, these parts included): `_editor_prompt` while writing a board message or mail (needs a board or a
  postmaster); `_charge_line`'s charge below 1% of the maximum; `_power_level`'s colour for a weighted or transformed
  character; `_percent_colour` above 100% for KI or STA; `_extras`' group health; the cut at MAX_PROMPT_LENGTH.
- net/output.py 50 then (now `OutputBuffer.write`'s overflow notice): one text whose colour codes grow it past the
  whole buffer; `colourize` stops counting at the buffer's size.

## Quirks reviewed in N8

Kept byte-identical through N1-N7, then reviewed in N8 (2026-12-06): the user approved every proposed fix. Each fixed
quirk's journeys were re-recorded and traced to it; the four with no journey got one ("more: input, a line too long by
one space", "more: input, history's oldest line", "more: account, deleting it, in any case", "more: stat, its lists").

```
Fixed:
 Q1  input.py    a NUL byte is dropped like any unprintable one; the rest of the line, and its newline, are kept
 Q2  input.py    "Line too long" whenever something printable is cut, not only a $ doubled into the last of the room
 Q3  colour.py   @[num] reads its digits only (atoi's leading spaces and sign gave a colour; 12 golden vectors changed)
 Q4  login.py    login interest is the bank's rate, as reconnecting and the hourly payout pay; the menu's 2% is gone
 Q5  structs.py  Account.create writes customfile 0, as memory has it; the first entry still makes the customs file
 Q6  session.py  "!text" looks back through every history slot, the oldest too
 Q7  login.py    _confirm_name (CON_NAME_CNFRM, which nothing entered) removed; the state stays in the enum
 Q8  bans.py     Valid_Name refuses a name a player with no idnum yet has in another session (it looked for -1)
 Q9  login.py    "Character missing...", "That character is already taken.", "The game is temporarily restricted...",
                 "Nothing was deleted. Phew." come before the menu they return to
 Q10 login.py    "Reconnecting to unswitched char." ends its line
 Q11 login.py    "Your account has been usurped..." ends its line
 Q12 login.py    "You want your user name to be"
 Q13 login.py    "Enter New Password, or M for menu:"
 Q14 login.py    "character slots available!"
 Q15 login.py    account and character deletion take yes and no in any case
 Q16 connection.py "Sorry, Dragonball Advent Truth is full right now"
 Q17 accounts.py finger: "That user's account file can't be read."; the unused RP Bank line is gone
 Q18 chargen.py  the android models have one message ("liking"), then "Question (1 out of 10)" with its line ending
 Q19 chargen.py  "That is not a sex."
 Q20 chargen.py  StatPoints.log_leave logs nothing (it said "OLC: ... stops editing zone", and could never run)
 Q21 prompt.py   the automatic prompt's KI compares current_ki() with maximum_ki(), as PL and STA do
 Q22 prompt.py   "FISHING - "
 Q23 login.py    the race refund on deletion, always 0, and race_rpp_refund() removed
 Q26 info.py     stat room/obj/char lists count what each name sends (colour codes too) and wrap near column 62; a
                 short last line is ended
 Q27 output.py   a lone "\r" of an interrupted prompt counts as nothing sent

Kept:
 Q24 vitals.py   set_current_stamina_percent sets nothing (entities, outside this plan)
 Q25 login.py    _motd_read takes any line on to the menu (intended)

Found in N8, fixed after it (the user's call):
 Q28 login.py    _confirm_name (Q7) held the only checks that a new character may be made. Now the account name refuses
                 only a full ban; a new character (or a deleted one remade) is refused, back to the account menu, from a
                 site banned for new characters or more, or while the game is wizlocked; a select ban still stops an
                 uncleared character's login
```
