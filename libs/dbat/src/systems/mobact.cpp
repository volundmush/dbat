/* ************************************************************************
*   File: mobact.c                                      Part of CircleMUD *
*  Usage: Functions for generating intelligent (?) behavior in mobiles    *
*                                                                         *
*  All rights reserved.  See license.doc for complete information.        *
*                                                                         *
*  Copyright (C) 1993, 94 by the Trustees of the Johns Hopkins University *
*  CircleMUD is based on DikuMUD, Copyright (C) 1990, 1991.               *
************************************************************************ */

#include "dbat/iterate.hpp"
#include "dbat/mobact.hpp"
#include "dbat/utils.hpp"
#include "dbat/db.hpp"
#include "dbat/comm.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/handler.hpp"
#include "dbat/spells.hpp"
#include "dbat/shop.hpp"
#include "dbat/combat.hpp"
#include "dbat/act.offensive.hpp"
#include "dbat/act.movement.hpp"
#include "dbat/act.other.hpp"
#include "dbat/act.item.hpp"
#include "dbat/act.social.hpp"
#include "dbat/spec_procs.hpp"
#include "dbat/class.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"

static void mob_taunt(GameWorld *g, struct char_data *ch);

/* local functions */
static bool player_present(GameWorld *g, struct char_data *ch);

static bool player_present(GameWorld *g, struct char_data *ch)
{

  bool found = false;

  if (char_get_in_room(ch) == NOWHERE)
    return false;

  for (char_data *vict : room_people(g, char_get_in_room(ch))) {
    if (!char_is_npc(vict)) {
      found = true;
    }
  }

  return (found);
}

void mobile_activity(GameWorld *g)
{
  struct obj_data *best_obj;
  int door, max; bool found;

  for (char_data *ch : each_char(g)) {

    if (!char_is_mob(g, ch))
      continue;

    /* Examine call for special procedure */
    if (char_mob_flagged(ch, mob_flag::spec) && !g->no_specials) {
      if (mob_index_of(g, char_get_nr(ch))->func == nullptr) {
        mud_log("SYSERR: {} (#{:d}): Attempting to call non-existing mob function.",
                char_get_name(ch), raw_or_none(char_get_mob_vnum(g, ch)));
        char_mob_set(ch, mob_flag::spec, false);
      } else {
        if ((mob_index_of(g, char_get_nr(ch))->func)(g, ch, ch, 0, ""))
          continue; /* go to next char */
      }
    }

    /* If the mob has no specproc, do the default actions */
    if (!char_is_awake(ch))
      continue;

    /* Scavenger (picking up objects) */
    if (char_is_humanoid(ch) && !char_get_fighting(g, ch) && char_is_awake(ch) && !char_mob_flagged(ch, mob_flag::noscavenger) && !char_mob_flagged(ch, mob_flag::nokill) && (!player_present(g, ch) || axion_dice(g, 0) > 118))
      if (room_get_contents(g, char_get_in_room(ch)) && rand_number(g, 1, 100) >= 95) {
        max      = 1;
        best_obj = nullptr;
        for (obj_data *obj : room_contents(g, char_get_in_room(ch)))
          if (char_can_get_obj(g, ch, obj) && obj_get_cost(obj) > max) {
            best_obj = obj;
            max      = obj_get_cost(obj);
          }
        if (best_obj != nullptr && char_can_get_obj(g, ch, best_obj) && obj_get_type_flag(best_obj) != ITEM_BED && !obj_get_posted_to(g, best_obj) && !obj_extra_flagged(best_obj, extra_flag::nopickup)) {
          switch (rand_number(g, 1, 5)) {
            case 1:
              act(g, "$n@W says, '@CFinders keepers, losers weepers.@W'@n", true, ch, nullptr, nullptr, act_to::room);
              break;
            case 2:
              act(g, "$n@W says, '@CPeople always leaving their garbage JUST LYING AROUND. The nerve....@W'@n", true, ch, nullptr, nullptr, act_to::room);
              break;
            case 3:
              act(g, "$n@W says, '@CWho would leave this here? Oh well..@W'@n", true, ch, nullptr, nullptr, act_to::room);
              break;
            case 4:
              act(g, "$n@W says, '@CI always wanted one of these.@W'@n", true, ch, nullptr, nullptr, act_to::room);
              break;
            case 5:
              act(g, "$n@W looks around quickly to see if anyone is paying attention.@n", true, ch, nullptr, nullptr, act_to::room);
              break;
          }
          perform_get_from_room(g, ch, best_obj);
        }
      }

    /* Mob Movement */
    if (!char_mob_flagged(ch, mob_flag::sentinel) && (char_get_position(ch) == POS_STANDING) && !char_get_fighting(g, ch) &&
        (!char_aff_flagged(ch, aff_flag::tamed)) && !char_get_absorbby(g, ch) &&
        ((door = rand_number(g, 0, 18)) < NUM_OF_DIRS) && char_can_go(g, ch, door) &&
        !room_flagged(g, char_get_exit(g, ch, door)->to_room, room_flag::nomob) &&
        !room_flagged(g, char_get_exit(g, ch, door)->to_room, room_flag::death) &&
        (!char_mob_flagged(ch, mob_flag::stay_zone) ||
         (room_get_zone(g, char_get_exit(g, ch, door)->to_room) == room_get_zone(g, char_get_in_room(ch))))) {
      if (rand_number(g, 1, 2) == 2 && !char_is_affected(ch, aff_flag::paralyze) && block_calc(g, ch)) {
        perform_move(g, ch, door, true);
      }
    }

    /* RESPOND TO A HUGE ATTACK */
    for (obj_data *hugeatk : room_contents(g, char_get_in_room(ch))) {
      if (char_get_fighting(g, ch)) {
        continue;
      }
      if (char_mob_flagged(ch, mob_flag::nokill)) {
        continue;
      }
      if (obj_get_vnum(g, hugeatk) == obj_vnum{82} || obj_get_vnum(g, hugeatk) == obj_vnum{83}) {
        if (obj_get_user(g, hugeatk) != nullptr) {
          act(g, "@W$n@R leaps at @C$N@R desperately!@n", true, ch, nullptr, obj_get_user(g, hugeatk), act_to::room);
          act(g, "@W$n@R leaps at YOU desperately!@n", true, ch, nullptr, obj_get_user(g, hugeatk), act_to::vict);
          if (char_is_humanoid(ch)) {
            std::string tar = str_format("{}", char_get_name(obj_get_user(g, hugeatk)));
            do_punch(g, ch, tar, 0, 0);
          } else {
            std::string tar = str_format("{}", char_get_name(obj_get_user(g, hugeatk)));
            do_bite(g, ch, tar.c_str(), 0, 0);
          }
        }
      }
    }

    /* Aggressive Mobs */
    if (char_mob_flagged(ch, mob_flag::aggressive) && !char_is_affected(ch, aff_flag::paralyze)) {
      int spot_roll = rand_number(g, 1, char_get_level(ch) + 10);
      found         = false;
      for (char_data *vict : room_people(g, char_get_in_room(ch))) {
        if (found)
          break;
        if (vict == ch)
          continue;
        else if (char_get_fighting(g, ch))
          continue;
        else if (!char_can_see(g, ch, vict))
          continue;
        else if (char_is_npc(vict))
          continue;
        else if (char_prf_flagged(g, vict, pref_flag::nohassle))
          continue;
        else if (char_mob_flagged(ch, mob_flag::aggr_evil) && char_get_alignment(vict) < 50)
          continue;
        else if (char_mob_flagged(ch, mob_flag::aggr_good) && char_get_alignment(vict) > -50)
          continue;
        else if (char_get_level(vict) < 5)
          continue;
        else if (char_aff_flagged(vict, aff_flag::hide) && char_get_skill(vict, SKILL_HIDE) > spot_roll)
          continue;
        else if (char_aff_flagged(vict, aff_flag::sneak) && char_get_skill(vict, SKILL_MOVE_SILENTLY) > spot_roll)
          continue;
        else if (char_get_aggtimer(ch) < 8)
          char_set_aggtimer(ch, char_get_aggtimer(ch) + 1);
        else {
          char_set_aggtimer(ch, 0);
          std::string tar = str_format("{}", char_get_name(vict));
          if (char_is_humanoid(ch)) {
            if (!char_aff_flagged(vict, aff_flag::hide) && !char_aff_flagged(vict, aff_flag::sneak)) {
              act(g, "@w'I am going to get you!' @C$n@w shouts at you!@n", true, ch, nullptr, vict, act_to::vict);
              act(g, "@w'I am going to get you!' @C$n@w shouts at @c$N@w!@n", true, ch, nullptr, vict, act_to::notvict);
            } else {
              act(g, "@C$n@w notices YOU.\n@w'I am going to get you!' @C$n@w shouts at you!@n", true, ch, nullptr, vict, act_to::vict);
              act(g, "@C$n@w notices @c$N@w.\n@w'I am going to get you!' @C$n@w shouts at @c$N@w!@n", true, ch, nullptr, vict, act_to::notvict);
            }
            if (char_aff_flagged(vict, aff_flag::flying) && !char_aff_flagged(ch, aff_flag::flying) && char_is_humanoid(ch) && char_get_level(ch) > 10) {
              do_fly(g, ch, "", 0, 0);
              continue;
            }
            if (!char_aff_flagged(vict, aff_flag::flying) && char_aff_flagged(ch, aff_flag::flying)) {
              do_fly(g, ch, "", 0, 0);
              continue;
            }
            do_punch(g, ch, tar, 0, 0);
          }
          if (!char_is_humanoid(ch)) {
            if (char_aff_flagged(vict, aff_flag::flying) && !char_aff_flagged(ch, aff_flag::flying) && char_is_humanoid(ch) && char_get_level(ch) > 10) {
              do_fly(g, ch, "", 0, 0);
              continue;
            }
            if (!char_aff_flagged(vict, aff_flag::flying) && char_aff_flagged(ch, aff_flag::flying)) {
              do_fly(g, ch, "", 0, 0);
              continue;
            }
            if (!char_aff_flagged(vict, aff_flag::hide) && !char_aff_flagged(vict, aff_flag::sneak)) {
              act(g, "@C$n @wgrowls viciously at you!@n", true, ch, nullptr, vict, act_to::vict);
              act(g, "@C$n @wgrowls viciously at @c$N@w!@n", true, ch, nullptr, vict, act_to::notvict);
            } else {
              act(g, "@C$n@w notices YOU.\n@C$n @wgrowls viciously at you!@n", true, ch, nullptr, vict, act_to::vict);
              act(g, "@C$n@w notices @c$N@w.\n@C$n @wgrowls viciously at @c$N@w!@n", true, ch, nullptr, vict, act_to::notvict);
            }
            do_bite(g, ch, tar, 0, 0);
          }
          /*hit(ch, vict, TYPE_UNDEFINED);*/
          found = true;
        }
      }
    }

    if (char_get_original(g, ch) && rand_number(g, 1, 5) >= 4) {
      struct char_data *original = char_get_original(g, ch);

      if (char_get_fighting(g, original) && !char_get_fighting(g, ch)) {
        std::string target;
        struct char_data *targ = char_get_fighting(g, original);

        target = str_format("{}", char_get_alias(targ));
        if (rand_number(g, 1, 5) >= 4) {
          do_kick(g, ch, target, 0, 0);
        } else if (rand_number(g, 1, 5) >= 4) {
          do_elbow(g, ch, target, 0, 0);
        } else {
          do_punch(g, ch, target, 0, 0);
        }
      }
    }

    /* Be helpful */ /* - temporarily disabled by the first false check */
    if (false && char_is_humanoid(ch) && !char_mob_flagged(ch, mob_flag::nokill)) {
      bool done = false;
      for (char_data *ally : room_people(g, char_get_in_room(ch))) {
        if (ally == ch)
          continue;
        if (char_is_npc(ally) && race_is_people(char_get_race(ally)) && char_get_fighting(g, ally) && !done) {
          if (!is_sparring(ally) && !is_sparring(ch) && getCurPL(g, ally) < getCurPL(g, ch) * 0.6 && axion_dice(g, 0) >= 90) {
            act(g, "@c$n@C rushes to @c$N's@C aid!@n", true, ch, nullptr, ally, act_to::room);
            std::string buf = str_format("{}", char_get_name(ally));
            if (char_get_class(ch) == CLASS_KABITO || char_get_class(ch) == CLASS_NAIL) {
              do_heal(g, ch, buf, 0, 0);
            } else {
              do_rescue(g, ch, buf, 0, 0);
              if (rand_number(g, 1, 6) == 2) {
                std::string tar = str_format("{}", char_get_name(char_get_fighting(g, ally)));
                do_kiblast(g, ch, tar, 0, 0);
              } else if (rand_number(g, 1, 6) >= 4) {
                std::string tar = str_format("{}", char_get_name(char_get_fighting(g, ally)));
                do_slam(g, ch, tar.c_str(), 0, 0);
              } else {
                std::string tar = str_format("{}", char_get_name(char_get_fighting(g, ally)));
                do_punch(g, ch, tar, 0, 0);
              }
            }
          }
        }
      } /* End of for */
    }

    /* Help those under attack! */ /* - temporarily disabled by the first false check */
    if (false && !char_get_fighting(g, ch) && rand_number(g, 1, 20) >= 14 && char_is_humanoid(ch) && !char_mob_flagged(ch, mob_flag::nokill)) {
      bool done = false;
      for (char_data *ally : room_people(g, char_get_in_room(ch))) {
        if (ally == ch)
          continue;
        if (char_is_npc(ally) && race_is_people(char_get_race(ally)) && char_get_fighting(g, ally) && !done) {
          if (!is_sparring(ally) && !is_sparring(ch) && getCurPL(g, ally) < getCurPL(g, ch) * 0.6 && axion_dice(g, 0) >= 70) {
            act(g, "@c$n@C rushes to @c$N's@C aid!@n", true, ch, nullptr, ally, act_to::room);
            std::string buf = str_format("{}", char_get_name(ally));
            if (char_get_class(ch) == CLASS_KABITO || char_get_class(ch) == CLASS_NAIL) {
              do_heal(g, ch, buf.c_str(), 0, 0);
              done = true;
            } else {
              do_rescue(g, ch, buf.c_str(), 0, 0);
              done = true;
            }
          }
        }
      } /* End of for */
    }

    /* Absorb protection */
    if (char_get_absorbby(g, ch) && rand_number(g, 1, 3) == 3) {
      do_escape(g, ch, "", 0, 0);
    }
    if (char_get_position(ch) == POS_SLEEPING && rand_number(g, 1, 3) == 3) {
      do_wake(g, ch, "", 0, 0);
    }
    /* Shopkeep 24-hour Purge */
    if (char_get_mob_spec(g, ch) == shop_keeper) {
      time_t diff = 0;

      diff = game_now(g) - char_get_lastpl(ch);

      if (diff > 86400) {
        struct shop_data *shopnr = nullptr;

        char_set_lastpl(ch, game_now(g));
        for (struct shop_data *shop : g->shops.all()) {
          if (shop_get_keeper(shop) == char_get_nr(ch)) {
            shopnr = shop;
          }
        }
        for (obj_data *sobj : char_inventory(g, ch)) {
          if (shopnr && !shop_producing(g, sobj, shopnr)) { /* a builder can take a keeper's shop away */
            char_set_gold(ch, char_get_gold(ch) + (obj_get_cost(sobj)));
            extract_obj(g, sobj);
          }
        }
      }
    }

    /* Mob Memory */
    if (char_is_humanoid(ch) && char_get_mob_specials_memory(ch) && !char_mob_flagged(ch, mob_flag::dummy) && !char_is_affected(ch, aff_flag::paralyze)) {
      found = false;
      for (char_data *vict : room_people(g, char_get_in_room(ch))) {
        if (found)
          break;
        if (char_is_npc(vict) || !char_can_see(g, ch, vict) || char_prf_flagged(g, vict, pref_flag::nohassle))
          continue;
        if (char_get_fighting(g, ch))
          continue;
        if (getCurPL(g, ch) <= getEffMaxPL(g, ch) / 100)
          continue;

        if (char_get_mob_specials_memory(ch).contains(char_get_idnum(vict))) {
          found = true;
          act(g, "'Hey!  You're the fiend that attacked me!!!', exclaims $n.", false, ch, nullptr, nullptr, act_to::room);
          std::string tar = str_format("{}", char_get_name(vict));
          do_punch(g, ch, tar, 0, 0);
        }
      }
    }

    if (char_get_fighting(g, ch) && rand_number(g, 1, 30) >= 25) {
      mob_taunt(g, ch);
    }

    /* Helper Mobs */
    if (char_mob_flagged(ch, mob_flag::helper) &&
        !char_aff_flagged(ch, aff_flag::blind) &&
        !char_aff_flagged(ch, aff_flag::charm)) {
      found = false;
      for (char_data *vict : room_people(g, char_get_in_room(ch))) {
        if (found)
          break;
        if (ch == vict || !char_is_npc(vict) || !char_get_fighting(g, vict))
          continue;
        if (char_is_npc(char_get_fighting(g, vict)) || ch == char_get_fighting(g, vict))
          continue;

        if (char_is_humanoid(vict)) {
          act(g, "$n jumps to the aid of $N!", false, ch, nullptr, vict, act_to::room);
          std::string tar = str_format("{}", char_get_name(char_get_fighting(g, vict)));
          do_punch(g, ch, tar.c_str(), 0, 0);
          found = true;
        }
      }
    }

    /* Add new mobile actions here */

    if (char_is_kabito(ch)) {
      struct shop_data *shop;
      found = false;
      /* Is there a shopkeeper around? */
      for (char_data *vict : room_people(g, char_get_in_room(ch))) {
        if (found)
          break;
        if (char_get_mob_spec(g, vict) == shop_keeper) {
          /* Ok, vict is a shop keeper.  Which shop is his? */
          shop = find_first(g->shops.all(), [&](shop_data *s) { return shop_get_keeper(s) == char_get_nr(vict); });
          if (shop)
            /* Is the shopkeeper in his shop? */
            if (ok_shop_room(g, shop, char_get_in_room(vict)))
              /* Does the shopkeeper prevent stealing? */
              if (!shop_allows_steal(shop))
                found = true;
        }
        /* Note: found will be true if there the character is in a shop where
       * the shopkeeper present who doesn't allow stealing.  Don't bother 
       * running the next loop, since we can't steal from anyone anyway. 
       */
      }
      for (char_data *vict : room_people(g, char_get_in_room(ch))) {
        if (found)
          break;
        if (vict == ch)
          continue;
        if (char_mob_flagged(ch, mob_flag::wimpy) && char_is_awake(vict))
          continue;
        if (!char_is_humanoid(vict))
          continue;
        if (char_is_npc(vict) && char_mob_flagged(vict, mob_flag::nokill))
          continue;
        if (char_get_mob_vnum(g, ch) == char_get_mob_vnum(g, vict))
          continue;
        if (char_get_level(ch) >= char_get_level(vict)) {
          if (roll_skill(g, ch, SKILL_SLEIGHT_OF_HAND)) {
            npc_steal(g, ch, vict);
            found = true;
          }
        }
      }
    }

  } /* end for() */
}

/* This handles NPCs taunting opponents or reacting to combat. */
static void mob_taunt(GameWorld *g, struct char_data *ch)
{

  int message = 1;

  if (room_flagged(g, char_get_in_room(ch), room_flag::space)) { /* In space.... nobody cares. */
    return;
  }

  if (!char_get_fighting(g, ch)) { /* The NPC is not fighting. Error. ABORT! */
    return;
  }

  struct char_data *vict = char_get_fighting(g, ch);

  if (vict == nullptr) { /* OH NO */
    return;
  }

  if (!char_is_humanoid(ch) && !room_sunken(g, char_get_in_room(ch))) { /* They are an animal and they are not in the water. */
    message = rand_number(g, 1, 12);
    switch (message) { /* Display the appropriate message. */
      case 1:
        act(g, "@C$n@W growls viciously at @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W growls viciously at you!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 2:
        act(g, "@C$n@W snaps $s jaws at @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W snaps $s jaws at you!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 3:
        act(g, "@C$n@W is panting heavily from $s struggle with @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W is panting heavily from $s struggle with you!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 4:
        act(g, "@C$n@W circles around @c$N@W trying to get a better position!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W circles around you trying to find a weak spot!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 5:
        act(g, "@C$n@W jumps up slightly in an attempt to threaten @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W jumps up slightly in an attempt to threaten you!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 6:
        act(g, "@C$n@W turns sideways while facing @c$N@W in an attempt to appear larger and more threatening!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W turns sideways while facing you in an attempt to appear larger and more threatening!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 7:
        act(g, "@C$n@W roars with the full power of its lungs at @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W roars with the full power of its lungs at you!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 8:
        act(g, "@C$n@W staggers from the strain of fighting.@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W staggers from the strain of fighting.@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 9:
        act(g, "@C$n@W slumps down for a moment before regaining $s guard against @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W slumps down for a moment before regaining $s guard against you!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 10:
        act(g, "@C$n's@W eyes dart around as $e seems to look for safe places to run.@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n's@W eyes dart around as $e seems to look for safe places to run.@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 11:
        act(g, "@C$n@W jumps past @c$N@W before turning and facing $M again!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W jumps past you before turning and facing you again!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      default:
        act(g, "@C$n@W watches @c$N@W with a threatening gaze while $e looks for a weakness!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W watches you with a threatening gaze while $e looks for a weakness!@n", true, ch, nullptr, vict, act_to::vict);
        break;
    }
  } else if (!char_is_humanoid(ch)) { /* Animal under water */
    message = rand_number(g, 1, 7);
    switch (message) {
      case 1:
        act(g, "@C$n@W snaps $s jaws at @c$N@W which causes a torrent of bubbles to float upward!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W snaps $s jaws at you which causes a torrent of bubbles to float upward!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 2:
        act(g, "@C$n@W thrashes around in the water!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W thrashes around in the water!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 3:
        act(g, "@C$n@W swims past @c$N@W before turning and facing $M again!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W swims past you before turning and facing you again!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 4:
        act(g, "@C$n@W begins to slowly circle @c$N@W while looking for an opening!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W begins to slowly circle you while looking for an opening!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 5:
        act(g, "@C$n@W swims backward in an attempt to gain a safe distance from @C$N's@W aggression.@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W swims backward in an attempt to gain a safe distance from you.@n", true, ch, nullptr, vict, act_to::vict);
        break;
      case 6:
        act(g, "@C$n@W swims toward the side of @C$N@W in an attempt to flank $M!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W swims toward the side of you in an attempt to flank you!@n", true, ch, nullptr, vict, act_to::vict);
        break;
      default:
        act(g, "@C$n@W swims upward before darting down past @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
        act(g, "@C$n@W swims upward before darting down past you!@n", true, ch, nullptr, vict, act_to::vict);
        break;
    }
  } else if (!char_mob_flagged(ch, mob_flag::dummy)) { /* They are intelligent */
    message = rand_number(g, 1, 10);
    if (!room_sunken(g, char_get_in_room(ch))) {
      if (char_aff_flagged(ch, aff_flag::flying)) { /* They are flying */
        switch (message) {
          case 1:
            act(g, "@C$n@W flies around @c$N@W slowly while looking for an opening!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W flies around you slowly while looking for an opening!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 2:
            act(g, "@C$n@W floats slowly while scowling at @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W floats slowly while scowling at you!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 3:
            act(g, "@C$n@W spits at @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W spits at you!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 4:
            act(g, "@C$n@W looks at @c$N@W as if $e is weighing $s options.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W looks at you as if $e is weighing $s options.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 5:
            act(g, "@C$n@W scowls at @c$N@W while changing $s position carefully!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W scowls at you while changing $s position carefully!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 6:
            act(g, "@C$n@W flips backward a short way away from @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W flips backward a short way away from you!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 7:
            act(g, "@C$n@W moves slowly to the side of @c$N@W while watching $M carefully.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W moves slowly to the side of you while watching you carefully.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 8:
            act(g, "@C$n@W flexes $s arms in an attempt to threaten @C$N@W.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W flexes $s arms threaten in an attempt to threaten you@W.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 9:
            act(g, "@C$n@W raises an arm in front of $s body as a defense.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W raises an arm in front of $s body as a defense.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          default:
            act(g, "@C$n@W feints a punch toward @c$N@W that misses by a mile.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W feints a punch toward you that misses by a mile.@n", true, ch, nullptr, vict, act_to::vict);
            break;
        }

      } else { /* They are not flying. */
        message = rand_number(g, 1, 13);
        switch (message) {
          case 1:
            act(g, "@C$n@W shuffles around @c$N@W slowly while looking for an opening!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W shuffles around you slowly while looking for an opening!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 2:
            act(g, "@C$n@W scowls @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W scowls at you!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 3:
            if (char_is_android(ch)) {
              act(g, "@C$n@W has sparks come off them that land on @c$N@W!@n@n", true, ch, nullptr, vict, act_to::notvict);
              act(g, "@C$n@W has sparks come off them that land on you!@n", true, ch, nullptr, vict, act_to::vict);
            } else {
              act(g, "@C$n@W spits at @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
              act(g, "@C$n@W spits at you!@n", true, ch, nullptr, vict, act_to::vict);
            }
            break;
          case 4:
            act(g, "@C$n@W looks at @c$N@W as if $e is weighing $s options.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W looks at you as if $e is weighing $s options.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 5:
            act(g, "@C$n@W scowls at @c$N@W while changing $s position carefully!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W scowls at you while changing $s position carefully!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 6:
            act(g, "@C$n@W flips backward a short way away from @c$N@W!@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W flips backward a short way away from you!@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 7:
            act(g, "@C$n@W moves slowly to the side of @c$N@W while watching $M carefully.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W moves slowly to the side of you while watching you carefully.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 8:
            act(g, "@C$n@W crouches down cautiously.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W crouches down cautiously.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 9:
            act(g, "@C$n@W moves $s feet slowly to achieve a better balance.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W moves $s feet slowly to achieve a better balance.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 10:
            act(g, "@C$n@W leaps to a more defensible spot.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W leaps to a more defensible spot.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 11:
            act(g, "@C$n@W runs a short distance away before skidding to a halt and resuming $s fighting stance.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W runs a short distance away before skidding to a halt and resuming $s fighting stance.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          case 12:
            act(g, "@C$n@W stands up to $s full height and glares at @C$N@W with burning eyes.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W stands up to $s full height and glares at you with intense burning eyes.@n", true, ch, nullptr, vict, act_to::vict);
            break;
          default:
            act(g, "@C$n@W feints a punch toward @c$N@W that misses by a mile.@n", true, ch, nullptr, vict, act_to::notvict);
            act(g, "@C$n@W feints a punch toward you that misses by a mile.@n", true, ch, nullptr, vict, act_to::vict);
            break;
        }
      }
    }
  } /* End humanoid */
}

/* Mob Memory Routines */

/* make ch remember victim */
void remember(GameWorld *g, struct char_data *ch, struct char_data *victim)
{
  if (!char_is_npc(ch) || char_is_npc(victim) || char_prf_flagged(g, victim, pref_flag::nohassle))
    return;

  bool present = char_get_mob_specials_memory(ch).contains(char_get_idnum(victim));
  if (!present && !char_mob_flagged(ch, mob_flag::spar) && !char_plr_flagged(victim, player_flag::spar))
    char_mob_memory_slot(ch)->add(char_get_idnum(victim));
}

/* make ch forget victim */

/* erase ch's memory */
void clearMemory(struct char_data *ch)
{
  char_mob_memory_slot(ch)->clear();
}

/*
 * An aggressive mobile wants to attack something.  If
 * they're under the influence of mind altering PC, then
 * see if their master can talk them out of it, eye them
 * down, or otherwise intimidate the slave.
 */
