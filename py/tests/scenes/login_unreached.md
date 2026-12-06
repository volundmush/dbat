# Networking code no journey reaches, and why (PYTHON_PORT.md §8.17)

Measured in N0 over the login, commands, bot and live drivers and pytest, with the line numbers of that day. A stage
that rewrites one of these either keeps it unreachable, removes it, or adds the journey that reaches it. N0's own
journeys are in login_more.grid.

Of the 2,681 lines in scope, 205 are unreached (657 before N0's journeys); all are listed here.

## Dead code (for the N8 quirk review)
- net/login.py `_confirm_name` (CON_NAME_CNFRM): nothing enters the state; a new character's name is
  confirmed by the account menu's slot instead.
- net/login.py `_start_new_character`'s and `_remake_deleted_character`'s "Invalid name" when the name is being made on
  another connection. `Valid_Name`'s check looks for a creating character's idnum of -1, but a new character's is 0, so
  two accounts can make the same name at once ("more: account, the same new name twice at once" shows it).
- net/login.py `_refund_deleted_character`: the race's own refund on deleting a character; `race_rpp_refund()` is always
  0.
- net/chargen.py 1242, 1244: `_next_step` from a help menu; choosing in a help menu shows the help and never steps on.
- net/chargen.py 1310, 1312, 1314: a base PL, ki or stamina of 0 or less after creation's rolls; the rolls never give
  one.
- net/chargen.py 1484-1486: stat points with an empty pool when a stat is set; the stat's old value always goes back
  into the pool first.
- net/chargen.py 866: a trait's gain that is neither a dice roll nor a fixed number; every trait is one of the two.
- net/login.py `parse_line`: a session in a state no menu knows, or a menu line with no character; every state
  that can be entered has a handler, and logging in always makes the character first.
- net/chargen.py 1429-1431 `StatPoints.log_leave`: hanging up during stat points ("more: chargen, hanging up during
  stat points") closes the connection, which frees a character who isn't playing before it lets go of the editor, so
  `Editor.leave()` finds no character and logs nothing.
- net/input.py 32: a queued line longer than an input line; typed lines are cut before they're queued, and aliases
  can't grow one past it.
- net/prompt.py `_auto_vitals`'s KI (57 then), which compares `ki()`, always 0 (a quirk for N8).
- net/prompt.py `_gauge`'s percentage with a maximum ki or stamina of 0 or less (305, 331 then); a playing character
  always has some.

## Failures the fixture can't produce
- structs.py `Account.load`, `save`, `create` and `delete`, net/accounts.py `finger_account`'s bugged file (N5
  moved them; 35, 37-38, 65-66, 108, 122-123 then): an account file that can't be read or written, or that's gone while
  its owner is in the account menu.
- net/connection.py 108-109: a player limit of 0 or less (the server exits); 159: an accept() that fails.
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
- net/connection.py 67: the 1,000th connection number wrapping to 1; 95: `desc_set_connected`, used only by the C++
  scenes' bindings; 211: a snooper closing (only the snooped closing is journeyed); 221: hanging up while writing
  mail; 237: closing while switched, with the body still connected.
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

## Quirks found so far (for the N8 review)

Kept byte-identical until N8, which proposes a fix for each. The list grows as the stages read the code.

```
Marked in the code (# quirk):
 Q1  input.py   a NUL byte ends what's kept of an unfinished line, and a line with a NUL before its newline has no newline
 Q2  input.py   "Line too long" only when a doubled $ fills the last of the room; any other long line is cut silently
 Q3  colour.py  a colour number read by atoi's rules (leading spaces, a sign)
 Q4  login.py   login interest: reconnecting pays the bank's rate, entering from the menu 2% (max 7,500/day)
 Q5  structs.py  Account.create: the level and customfile written aren't kept in memory; create_customs() then makes
                the file

Found in N0:
 Q6  input.py   history: "!text" searches from the newest back but never looks at the oldest slot
 Q7  login.py   CON_NAME_CNFRM's handler (_confirm_name) is dead: nothing enters the state
 Q8  bans.py/login Valid_Name's "being made on another connection" check needs idnum -1; new characters have 0, so two
                accounts can create the same name at once (login's two "Invalid name" branches dead)
 Q9  login.py   messages sent after the menu they return to: "Character missing. Emptying slot.", "That character is
                already taken.", "The game is temporarily restricted...", "Nothing was deleted. Phew."
 Q10 login.py   "Reconnecting to unswitched char." has no line ending
 Q11 login.py   "Your account has been usurped by someone who knows its password!@n" has no line ending
 Q12 login.py   "You want you user name to be" (twice) vs "You want your user name to be" (once)
 Q13 login.py   "Enter New Password, or M for menu::" (two colons)
 Q14 login.py   "You only have {} character slots avaialable!"
 Q15 login.py   account and character deletion take only "yes"/"YES" exactly ("Yes" refused)
 Q16 connection.py the full-game message says "CircleMUD is full right now"
 Q17 accounts.py finger: "That user is bugged! Report to Iovan."; "RP Bank ... (unused!)"
 Q18 chargen.py android model: option 2 says "contrary to your linking"; only option 1 shows "Question (1 out of 10)",
                and it has no line ending
 Q19 chargen.py "That is not a sex.." (two dots)
 Q20 chargen.py StatPoints.log_leave ("OLC: ... stops editing zone ...") is dead: close_socket frees the character first
 Q21 prompt.py  the automatic prompt's KI compares ki() (always 0) with max_ki (a bonus, normally 0, not the maximum),
                so it never shows; PL and STA compare the real current and maximum values
 Q22 prompt.py  "FISHING -" lacks the space the other flags have ("FISHING - ")
 Q23 login.py   _refund_deleted_character's race refund on deletion is always 0 (race_rpp_refund's table commented
                out) -- dead branch
 Q24 vitals.py  set_current_stamina_percent sets nothing (out of scope: entities; noted only)
 Q25 login.py   _motd_read ignores what's typed (any line goes to the menu) -- probably intended; note only

Found in N4:
 Q26 info.py    stat room adds send()'s return, the room left in the output, to its column count, so it wraps after
                every name (send_to_char's return in the C++ too)
 Q27 output.py  when only the "\r" of an interrupted prompt's "\r\n" is sent, it counts as one character of the output
                sent, which is then dropped
```
