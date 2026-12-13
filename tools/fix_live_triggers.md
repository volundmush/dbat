# Trigger script fixes

`tools/fix_live_triggers.py` fixes 45 trigger scripts: the 41 that the new DG engine refuses to compile, and the 4 elevator triggers that test an exit field that doesn't exist (`%self.south(DOOR)%`). A script with compile errors never runs on the new engines (the current C++ and the Python port); `tcheck` lists them. The older C++ build on the live game runs them, reading the mistakes leniently.

Each fix uses plain DG syntax that the old and new engines read the same way: `if`, `elseif`, `else`, `end`, `done` alone on their lines, and `%room.<dir>(bits)%` for an exit's door state.

## Applying

1. `python3 tools/fix_live_triggers.py --data DIR` (a dry run; add `--diff` to see each change).
2. `python3 tools/fix_live_triggers.py --data DIR --apply`. This copies `world/trg/` to `world/trg.bak-<date>-<time>/` first.
3. Copyover or reboot straight after. Until then the server keeps the old scripts, and a trigedit save rewrites its zone's whole `.trg` file from memory, which would undo the fixes in that file.

A trigger edited since these fixes were written is skipped and reported as changed; a second run reports "already fixed".

## What changes in play

- **#48** (obj 17 (the Map), random trigger): Assassins now spawn. The old engine read `else if` as a plain `else`, so a victim without the `random1` variable only lost a variable that wasn't there, and the `elseif` that loads the assassin was never reached.
- **#50** (obj 17 (the Map), random trigger): Assassins now spawn. The old engine read `else if` as a plain `else`, so a victim without the `random1` variable only lost a variable that wasn't there, and the `elseif` that loads the assassin was never reached.
- **#68** (obj 17 (the Map), random trigger): Assassins now spawn. The old engine read `else if` as a plain `else`, so a victim without the `random1` variable only lost a variable that wasn't there, and the `elseif` that loads the assassin was never reached.
- **#1137** (11.mob (Lazy Roshi Student)): Option 3 now says its whole line. On the old engine the line ended in the middle (`...swim with  end`) and the closing `end` was part of the text.
- **#1510** (15.mob (Super Buu), greet): Only players carrying chocolate (obj 1500) hear "YOU have CHOCOLATE!"; the rest now hear the "Hmph..." speech. The old engine read `else if` as a plain `else`, so everyone without the `superbuu` variable heard the chocolate lines.
- **#2306** (215.wld, command `break seal` (a copy of trigger 62920)): Players with `good_cavern` set to Finished can now break the seal. Line 4 began with `@n`, so the old engine ran it as a command instead of an `if`; the `if`/`end` count then came out wrong, and the `good_cavern` branch was always skipped. The `evil_cavern_q1` branch plays as before.
- **#2803** (28.mob (gate guardian), leave trigger): The guardian closes and locks the gate only when someone leaves east with the `pride` variable. The old engine read `else if` as a plain `else`, so it closed and locked the gate after anyone left in any direction.
- **#13002** (130.mob (Tien), greet): Non-Crane players now wait a moment before Tien speaks. The old engine ignored the text after `else`, so `wait 1` never ran.
- **#13005** (130.mob (Tien), receive): Tien now refuses items that aren't for his quest, and the player keeps them. The old engine ignored the text after `else`, so `return 0` never ran and Tien kept whatever he was given.
- **#17001** (170.wld, command `push` (hold deck)): Pushing the button while the doors are open now says they're already open. `%self.<dir>(DOOR)%` is not an exit field: it read as empty (false) on the old engine too, so the doors-open case never happened.
- **#17002** (170.wld, command `push` (mid deck)): Pushing the button while the doors are open now says they're already open. `%self.<dir>(DOOR)%` is not an exit field: it read as empty (false) on the old engine too, so the doors-open case never happened.
- **#17003** (170.wld, command `push` (main deck)): Pushing the button while the doors are open now says they're already open. `%self.<dir>(DOOR)%` is not an exit field: it read as empty (false) on the old engine too, so the doors-open case never happened.
- **#17004** (170.wld, command `push` (elevator)): On the elevator: pushing the button for the floor it's on, with the doors open, now says so instead of opening them again; pushing another floor's button with the doors open closes them, then moves. Before, `%self.<dir>(DOOR)%` always read empty (false), so the doors-closed branch always ran.
- **#62606** (212.obj (X-Buster), random): The later checks now happen. Each of the five timed blocks opens four `if`s but closed only two, so on the old engine a failed first roll (`%num% >= 995`, almost always) skipped to the end of the script: only the 6:00 check ever ran. Now all five do (12:00, 16:00, 20:00 and 1:00 too), each with the same 0.5% chance.
- **#62992** (215.obj (dynamite), command `detonate`): Detonating now hurts every male in the room (30 damage) and shows everyone else the explosion. On the old engine it tested an unset variable (`%target.sex%`), never moved to the next person, and the `else` line had a broken `%send`.

No change in play: #451, #2398, #6040, #7617, #10901, #15939, #16305, #16403, #17514, #18601, #19700, #19704, #62607, #64703, #64704.
Not attached to any room, mob or object (they never run): #488, #1412, #2303, #2313, #9110, #15100, #15709, #17995, #19204, #19205, #19206, #19207, #19208, #19209, #62998.

## Each trigger

### #48 Generatre Assassin (0.trg)

- Where: obj 17 (the Map), random trigger.
- Compile errors: line 5: text after 'else': if (%victim.varexists(random1)% && %rand.
- Play: Assassins now spawn. The old engine read `else if` as a plain `else`, so a victim without the `random1` variable only lost a variable that wasn't there, and the `elseif` that loads the assassin was never reached.
- Note: Line 1 ends in a stray `{`, which both engines ignore; left alone.

```diff
@@ -4,3 +4,3 @@
   return 0
- else if (%victim.varexists(random1)% && %random.4% == 4)
+ elseif (%victim.varexists(random1)% && %random.4% == 4)
   rdelete random1 %victim.id%
```

### #50 Generatre Assassin (0.trg)

- Where: obj 17 (the Map), random trigger.
- Compile errors: line 5: text after 'else': if (%victim.varexists(random1)% && %rand.
- Play: Assassins now spawn. The old engine read `else if` as a plain `else`, so a victim without the `random1` variable only lost a variable that wasn't there, and the `elseif` that loads the assassin was never reached.
- Note: Line 1 ends in a stray `{`, which both engines ignore; left alone.

```diff
@@ -4,3 +4,3 @@
   return 0
- else if (%victim.varexists(random1)% && %random.4% == 4)
+ elseif (%victim.varexists(random1)% && %random.4% == 4)
   rdelete random1 %victim.id%
```

### #68 Generatre Assassin (0.trg)

- Where: obj 17 (the Map), random trigger.
- Compile errors: line 5: text after 'else': if (%victim.varexists(random1)% && %rand.
- Play: Assassins now spawn. The old engine read `else if` as a plain `else`, so a victim without the `random1` variable only lost a variable that wasn't there, and the `elseif` that loads the assassin was never reached.
- Note: Line 1 ends in a stray `{`, which both engines ignore; left alone.

```diff
@@ -4,3 +4,3 @@
   return 0
- else if (%victim.varexists(random1)% && %random.4% == 4)
+ elseif (%victim.varexists(random1)% && %random.4% == 4)
   rdelete random1 %victim.id%
```

### #451 Utility Worker Interact (4.trg)

- Where: 4.mob.
- Compile errors: line 1: 'if' never closed.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -16 +16,2 @@
 end
+end
```

### #488 Talk: [488] Busy Businessman (4.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 15: text after 'end': @R.

```diff
@@ -14,3 +14,3 @@
   end
-end @R
+end
 * @YNote: Find out how to check for zenni on hand so that this NPC has a different dialogue for "rich" players@n
```

### #1137 Talk: [1195] @rL@Razy @rR@Roshi @rS@Rtudent@n (11.trg)

- Where: 11.mob (Lazy Roshi Student).
- Compile errors: line 1: 'if' never closed.
- Play: Option 3 now says its whole line. On the old engine the line ended in the middle (`...swim with  end`) and the closing `end` was part of the text.
- Note: Not changed: line 2 tests `%arg% /= %self.alias%`, which is true for `talk student 1` too, so options 1-3 are never reached (the menu shows every time). Making them reachable means testing the options first.

```diff
@@ -19,3 +19,4 @@
     %echoaround% %actor% %actor.name% strikes up a conversation with %self.name%
-    %send% %actor% %self.name% nods towards the door. '@CIf you haven't done any situps, I recommend leaving your stuff at the door when you try to go for the shore. The more you have on your person, the harder it is to swim. Normal people don't swim with  end
+    %send% %actor% %self.name% nods towards the door. '@CIf you haven't done any situps, I recommend leaving your stuff at the door when you try to go for the shore. The more you have on your person, the harder it is to swim. Normal people don't swim with all their gear on.@n'
+  end
 end
```

### #1412 Pendulum Comp (14.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 1: 'if' never closed.

```diff
@@ -10 +10,2 @@
 %purge% self
+end
```

### #1510 Super Buu Greet (15.trg)

- Where: 15.mob (Super Buu), greet.
- Compile errors: line 12: text after 'else': if (%actor.has_item(1500)%).
- Play: Only players carrying chocolate (obj 1500) hear "YOU have CHOCOLATE!"; the rest now hear the "Hmph..." speech. The old engine read `else if` as a plain `else`, so everyone without the `superbuu` variable heard the chocolate lines.

```diff
@@ -11,3 +11,3 @@
   say What you want me to teach you?
- else if (%actor.has_item(1500)%)
+ elseif (%actor.has_item(1500)%)
   wait 1
```

### #2303 No-osay (23.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 1: 'if' never closed.

```diff
@@ -2 +2,2 @@
 return 0
+end
```

### #2306 Break Seal (Command Type) (@RCopy of 62920@n) (23.trg)

- Where: 215.wld, command `break seal` (a copy of trigger 62920).
- Compile errors: line 35: 'elseif' with no 'if' open; line 53: 'end' closes nothing.
- Play: Players with `good_cavern` set to Finished can now break the seal. Line 4 began with `@n`, so the old engine ran it as a command instead of an `if`; the `if`/`end` count then came out wrong, and the `good_cavern` branch was always skipped. The `evil_cavern_q1` branch plays as before.
- Note: Line 4 is now the same as line 4 of trigger 62920, which this was copied from.

```diff
@@ -3,3 +3,3 @@
     if (%arg% == seal)
-@n       if (!%actor.has_item% = 62926)
+      if (%object.vnum% != 62926)
         if (%actor.evil_cavern_q1% == Nearly_Done)
```

### #2313 Gravity Packing Blocker (23.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 3: text after 'else': return 0.

```diff
@@ -2,3 +2,4 @@
   %send% %actor% The generator is bolted to the ground, you cannot pack it up!
-else  return 0
+else
+  return 0
 end
```

### #2398 Cigarette Smoke (23.trg)

- Where: 23.obj (cigarette).
- Compile errors: line 13: 'else' with no 'if' open; line 15: 'end' closes nothing.
- Play: No change in play: the old engine already ran it this way.
- Note: The removed `else` branch had no `if`, and the line before it purges the cigarette, which ends the script.

```diff
@@ -12,4 +12 @@
  %purge% %self%
-else
- %send% %actor% Try to smoke the cigarette!
-end
```

### #2803 Guardian Asshole (28.trg)

- Where: 28.mob (gate guardian), leave trigger.
- Compile errors: line 7: text after 'else': if (%direction% == east).
- Play: The guardian closes and locks the gate only when someone leaves east with the `pride` variable. The old engine read `else if` as a plain `else`, so it closed and locked the gate after anyone left in any direction.

```diff
@@ -6,3 +6,3 @@
  punch %actor.name%
-else if (%direction% == east)
+elseif (%direction% == east)
  wait 1
```

### #6040 Fortune Teller Baba greet (60.trg)

- Where: 60.mob (Fortune Teller Baba).
- Compile errors: line 1: 'if' never closed.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -20 +20,2 @@
  end
+end
```

### #7617 Martuku Practice (76.trg)

- Where: 76.mob (Martuku), practice.
- Compile errors: line 1: 'if' never closed.
- Play: No change in play: the old engine already ran it this way. (`@n   end` on line 17 was run as a mob command and did nothing.)

```diff
@@ -16,3 +16,2 @@
    return 0
-@n   end
   elseif (%actor.HydraQuest% == searching)
@@ -23,2 +22,3 @@
  say Let me finish speaking!
+  end
 end
```

### #9110 Policeman Greet OmniScript (91.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 33: 'elseif' with nothing to test.

```diff
@@ -32,3 +32,3 @@
     remote justice %self.id%
-  elseif
+  else
     emote eyes %actor.name% warily, clearly afraid of %actor.himher%.  %self.name% shakes %self.hisher% head, remaining alert but too scared to do anything.
```

### #10901 Majinton Portal (109.trg)

- Where: 37.wld (Majinton portal).
- Compile errors: line 1: 'if' never closed.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -61 +61,2 @@
 End
+end
```

### #13002 Tien Newbie Quest (130.trg)

- Where: 130.mob (Tien), greet.
- Compile errors: line 80: text after 'else': wait 1.
- Play: Non-Crane players now wait a moment before Tien speaks. The old engine ignored the text after `else`, so `wait 1` never ran.

```diff
@@ -79,3 +79,4 @@
     end 
-else    wait 1 
+else
+    wait 1
     say Oh hi there. If you're here for Master Crane, he's not available.
```

### #13005 Tien Newb Quest Complete (130.trg)

- Where: 130.mob (Tien), receive.
- Compile errors: line 66: text after 'else': return 0.
- Play: Tien now refuses items that aren't for his quest, and the player keeps them. The old engine ignored the text after `else`, so `return 0` never ran and Tien kept whatever he was given.

```diff
@@ -65,3 +65,4 @@
     
-else    return 0
+else
+    return 0
     wait 1
```

### #15100 New Script (151.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 1: 'if' never closed.

```diff
@@ -4 +4,2 @@
 then set basest 500000 
+end
```

### #15709 Spawn Raditz (157.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 2: 'if' never closed.

```diff
@@ -9 +9,2 @@
   end
+end
```

### #15939 Videl Greet (159.trg)

- Where: 159.mob (Videl), greet.
- Compile errors: line 1: 'if' never closed.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -11 +11,2 @@
 end
+end
```

### #16305 Custom Skill Practice (163.trg)

- Where: 163.wld, practice (Koshou's custom skill).
- Compile errors: line 1: 'if' never closed; line 2: 'if' never closed; line 5: 'switch' never closed; line 41: 'else' with no 'if' open (the open block is the 'switch' at line 5); line 43: 'end' closes nothing (the open block is the 'switch' at line 5); line 44: 'else' with no 'if' open (the open block is the 'switch' at line 5); line 45: 'end' closes nothing (the open block is the 'switch' at line 5).
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -40,2 +40,3 @@
      break
+    done
  else
```

### #16403 Shara Greet (164.trg)

- Where: 164.mob (Shara), greet.
- Compile errors: line 1: 'if' never closed.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -19 +19,2 @@
 end
+end
```

### #17001 Elevator Open Holds (170.trg)

- Where: 170.wld, command `push` (hold deck).
- Compile errors: none (it compiles, but tests an exit field that doesn't exist).
- Play: Pushing the button while the doors are open now says they're already open. `%self.<dir>(DOOR)%` is not an exit field: it read as empty (false) on the old engine too, so the doors-open case never happened.

```diff
@@ -1,2 +1,2 @@
-if (%self.south(DOOR)%)
+if (%self.south(bits)% == DOOR)
  wait 1
```

### #17002 Elevator Open Mid Deck (170.trg)

- Where: 170.wld, command `push` (mid deck).
- Compile errors: none (it compiles, but tests an exit field that doesn't exist).
- Play: Pushing the button while the doors are open now says they're already open. `%self.<dir>(DOOR)%` is not an exit field: it read as empty (false) on the old engine too, so the doors-open case never happened.

```diff
@@ -1,2 +1,2 @@
-if (%self.north(DOOR)%)
+if (%self.north(bits)% == DOOR)
  wait 1
```

### #17003 Elevator Open Main Deck (170.trg)

- Where: 170.wld, command `push` (main deck).
- Compile errors: none (it compiles, but tests an exit field that doesn't exist).
- Play: Pushing the button while the doors are open now says they're already open. `%self.<dir>(DOOR)%` is not an exit field: it read as empty (false) on the old engine too, so the doors-open case never happened.

```diff
@@ -1,2 +1,2 @@
-if (%self.south(DOOR)%)
+if (%self.south(bits)% == DOOR)
  wait 1
```

### #17004 Elevator Travel (170.trg)

- Where: 170.wld, command `push` (elevator).
- Compile errors: none (it compiles, but tests an exit field that doesn't exist).
- Play: On the elevator: pushing the button for the floor it's on, with the doors open, now says so instead of opening them again; pushing another floor's button with the doors open closes them, then moves. Before, `%self.<dir>(DOOR)%` always read empty (false), so the doors-closed branch always ran.

```diff
@@ -5,3 +5,3 @@
  if (%arg% == one)
-  if (%self.south(DOOR)%)
+  if (%self.south(bits)% == DOOR)
    wait 1
@@ -33,3 +33,3 @@
  elseif (%arg% == two)
-  if (%self.south(DOOR)%)
+  if (%self.south(bits)% == DOOR)
    wait 1
@@ -50,3 +50,3 @@
  elseif (%arg% == three)
-  if (%self.south(DOOR)%)
+  if (%self.south(bits)% == DOOR)
    wait 1
@@ -82,3 +82,3 @@
  if (%arg% == one)
-  if (%self.north(DOOR)%)
+  if (%self.north(bits)% == DOOR)
    wait 1
@@ -99,3 +99,3 @@
  elseif (%arg% == two)
-  if (%self.north(DOOR)%)
+  if (%self.north(bits)% == DOOR)
    wait 1
@@ -127,3 +127,3 @@
  elseif (%arg% == three)
-  if (%self.north(DOOR)%)
+  if (%self.north(bits)% == DOOR)
    wait 1
@@ -159,3 +159,3 @@
  if (%arg% == one)
-  if (%self.north(DOOR)%)
+  if (%self.north(bits)% == DOOR)
    wait 1
@@ -187,3 +187,3 @@
  elseif (%arg% == two)
-  if (%self.north(DOOR)%)
+  if (%self.north(bits)% == DOOR)
    wait 1
@@ -215,3 +215,3 @@
  elseif (%arg% == three)
-  if (%self.north(DOOR)%)
+  if (%self.north(bits)% == DOOR)
    wait 1
```

### #17514 Gytalis Accept (175.trg)

- Where: 175.mob (Gytalis), greet.
- Compile errors: line 9: 'if' never closed.
- Play: No change in play: the old engine already ran it this way.
- Note: Not changed: line 28 sets `objet`, not `object`, so for the ruby step Gytalis says she's waiting on "blank".

```diff
@@ -39 +39,2 @@
   end
+end
```

### #17995 Alan Teleport Mutes (179.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 19: 'end' closes nothing.

```diff
@@ -18,2 +18 @@
 %at% 17901 %force% %actor.name% south
-end
```

### #18601 halloweeny item randoms (186.trg)

- Where: 186.obj (Halloweeny), wield.
- Compile errors: line 3: 'switch' never closed; line 35: 'end' closes nothing (the open block is the 'switch' at line 3).
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -34,2 +34,2 @@
       break
-end
+done
```

### #19204 Key-Per's Greeting (192.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 1: 'if' never closed.

```diff
@@ -5 +5,2 @@
 say What are you still doing here!?! Get me those items!
+end
```

### #19205 Key-Per Recieve (192.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 25: text after 'else': return 0; line 27: 'if' never closed; line 28: 'while' never closed; line 29: 'while' never closed; line 30: 'while' never closed; line 33: text after 'else': return 0; line 33: 'else' with no 'if' open (the open block is the 'while' at line 30); line 34: 'end' closes nothing (the open block is the 'while' at line 30).
- Note: The three `while` lines meant "and has the other three items"; the key is now loaded before it is given. The `else return 0` at the end is gone: the item was already taken and purged by then.

```diff
@@ -6,3 +6,3 @@
 say Thanks, I needed one of those. Now bring me the others!
-elseif (%object.vnum == 19215)
+elseif (%object.vnum% == 19215)
 %echo% %self.name% takes %object.shortdesc%.
@@ -24,11 +24,8 @@
 say Thanks, I needed one of those. Now bring me the others!
-else return 0
+else
+  return 0
 end
-if (%actor.varexists(blueitem)%)
- while (%actor.varexists(reditem)%)
- while (%actor.varexist (blackitem)%)
- while (%actor.varexists(purpleitem)%)
+if (%actor.varexists(blueitem)% && %actor.varexists(reditem)% && %actor.varexists(blackitem)% && %actor.varexists(purpleitem)%)
+load o 19213
 give key %actor%
-load o 19213
-else return 0
 end
```

### #19206 Key-Per Blue (192.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 9: text after 'else': return 0.

```diff
@@ -8,3 +8,4 @@
 load o 19213
-else return 0
+else
+  return 0
 end
```

### #19207 Key-Per Red (192.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 9: text after 'else': return 0.

```diff
@@ -8,3 +8,4 @@
 remote %reditem% %actor.id%
-else return 0
+else
+  return 0
 end
```

### #19208 Key-Per Black (192.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 9: text after 'else': return 0.

```diff
@@ -8,3 +8,4 @@
 remote %blackitem% %actor.id%
-else return 0
+else
+  return 0
 end
```

### #19209 Key-Per Purple (192.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 9: text after 'else': return 0.
- Note: Not changed: it checks obj 19216, not 19217, and line 8 reads `remote %purpleitem%`.

```diff
@@ -8,3 +8,4 @@
 remote %purpleitem% %actor.id%
-else return 0
+else
+  return 0
 end
```

### #19700 @YTalk Trigger@M: @gSpanika @D[@Cmob 19700@D]@n (197.trg)

- Where: 197.mob (Spanika), talk.
- Compile errors: line 90: text after 'else': @R.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -89,3 +89,3 @@
     end
-  else @R
+  else
     * @Y The following checks if the @GSword@Y is 100 or higher.@n
```

### #19704 @YQuest Trigger @D(@R1@D)@M: @gParshley@n (197.trg)

- Where: 94.mob (Parshley), quest.
- Compile errors: line 13: text after 'else': @R.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -12,3 +12,3 @@
       say Go explore Pride Cave. When you do @Rexamine@C a Red obelisk and then come back and tell me.
-    else @R
+    else
       * @YThe following fires if the player has 58 or lower Intelligence@n
```

### #62606 Buster Overload (212.trg)

- Where: 212.obj (X-Buster), random.
- Compile errors: line 3: 'if' never closed; line 11: 'if' never closed; line 44: 'if' never closed; line 52: 'if' never closed; line 85: 'if' never closed; line 93: 'if' never closed; line 126: 'if' never closed; line 134: 'if' never closed; line 167: 'if' never closed; line 175: 'if' never closed.
- Play: The later checks now happen. Each of the five timed blocks opens four `if`s but closed only two, so on the old engine a failed first roll (`%num% >= 995`, almost always) skipped to the end of the script: only the 6:00 check ever ran. Now all five do (12:00, 16:00, 20:00 and 1:00 too), each with the same 0.5% chance.

```diff
@@ -40,2 +40,4 @@
 end
+end
+end
 ************** 
@@ -81,2 +83,4 @@
 end
+end
+end
 ************** 
@@ -122,2 +126,4 @@
 end
+end
+end
 ************** 
@@ -163,2 +169,4 @@
 end
+end
+end
 ************** 
@@ -204,2 +212,4 @@
 end
-************** 
+end
+end
+************** 
```

### #62607 Locutus Death (212.trg)

- Where: 212.mob (Locutus), death.
- Compile errors: line 14: 'end' closes nothing.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -13,2 +13 @@
   End
-End
```

### #62992 @MDynamite Detonate Trigger 2@n (215.trg)

- Where: 215.obj (dynamite), command `detonate`.
- Compile errors: line 1: 'if' never closed; line 7: 'while' never closed; line 14: 'done' closes nothing (the open block is the 'if' at line 8); line 16: 'end' closes nothing (the open block is the 'while' at line 7).
- Play: Detonating now hurts every male in the room (30 damage) and shows everyone else the explosion. On the old engine it tested an unset variable (`%target.sex%`), never moved to the next person, and the `else` line had a broken `%send`.
- Note: Not changed: "grendade" in line 4. The detonating player is in the room too, so a male player hurts himself as well.

```diff
@@ -5,12 +5,12 @@
   set target_char %room_var.people%
-  set tmp_target %target_char.next_in_room%
   while %target_char%
-    if (%target.sex% == male)
+    set tmp_target %target_char.next_in_room%
+    if (%target_char.sex% == male)
       %send% %target_char% @WThe explosion hurts you!@n
       %damage% %target_char% 30
-      set target_char %tmp_target%
     else
-      %send %target% @WYou see a large explosion in the corner of your eye@n
-    done
-  end
+      %send% %target_char% @WYou see a large explosion in the corner of your eye@n
+    end
+    set target_char %tmp_target%
+  done
 end
```

### #62998 Only Sexy Baldies (215.trg)

- Where: not attached to anything; never runs.
- Compile errors: line 4: 'if' never closed; line 6: 'if' never closed.

```diff
@@ -18 +18,3 @@
     * @c Probably somewhere after this we have another else ("%elseif%" maybe?) because the actor is not Bald and Sexy or just Bald@n
+  end
+end
```

### #64703 Skill Check: Telepathy (260.trg)

- Where: 260.mob.
- Compile errors: line 39: text after 'else': @R.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -38,3 +38,3 @@
     end
-  else @R
+  else
     * @YThe below fires for anybody who doesnt have heal skill@n
```

### #64704 Talk: [64707] Bazzoon (260.trg)

- Where: 260.mob.
- Compile errors: line 40: text after 'else': @R.
- Play: No change in play: the old engine already ran it this way.

```diff
@@ -39,3 +39,3 @@
   end
-else @R
+else
   * @YThe below should only be on PCs who CAN NOT HEAL@n
```
