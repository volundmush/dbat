/* ************************************************************************
 *   File: limits.c                                      Part of CircleMUD *
 *  Usage: limits & gain funcs for HMV, exp, hunger/thirst, idle time      *
 *                                                                         *
 *  All rights reserved.  See license.doc for complete information.        *
 *                                                                         *
 *  Copyright (C) 1993, 94 by the Trustees of the Johns Hopkins University *
 *  CircleMUD is based on DikuMUD, Copyright (C) 1990, 1991.               *
 ************************************************************************ */
#include <cstdlib>

#include <unistd.h>

#include "dbat/auction.hpp"
#include "dbat/iterate.hpp"
#include "dbat/config.hpp"
#include "dbat/local_limits.hpp"
#include "dbat/utils.hpp"
#include "dbat/spells.hpp"
#include "dbat/comm.hpp"
#include "dbat/broadcast.hpp"
#include "dbat/act.other.hpp"
#include "dbat/alias.hpp"
#include "dbat/act.item.hpp"
#include "dbat/vehicles.hpp"
#include "dbat/act.movement.hpp"
#include "dbat/class.hpp"
#include "dbat/fight.hpp"
#include "dbat/objsave.hpp"
#include "dbat/handler.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/game_world.hpp"

/* local defines */
constexpr int sick_fail = 2;

/* local functions */
static void heal_limb(GameWorld *g, struct char_data *ch);
static int64_t move_gain(GameWorld *g, struct char_data *ch);
static int64_t mana_gain(GameWorld *g, struct char_data *ch);
static int64_t hit_gain(GameWorld *g, struct char_data *ch);
static void update_flags(GameWorld *g, struct char_data *ch);

static bool wearing_stardust(GameWorld *g, struct char_data *ch);
static void healthy_check(GameWorld *g, struct char_data *ch);
static void barrier_shed(GameWorld *g, struct char_data *ch);
static void check_idling(GameWorld *g, struct char_data *ch);

static void barrier_shed(GameWorld *g, struct char_data *ch)
{

  if (!char_aff_flagged(ch, aff_flag::sanctuary)) {
    return;
  }

  if (char_get_skill(ch, SKILL_AQUA_BARRIER) > 0) {
    return;
  }

  int chance = axion_dice(g, 0), barrier = char_get_skill(ch, SKILL_BARRIER), concentrate = char_get_skill(ch, SKILL_CONCENTRATION);
  double rate = 0.3;

  if (barrier >= 100) {
    rate = 0.01;
  } else if (barrier >= 95) {
    rate = 0.02;
  } else if (barrier >= 90) {
    rate = 0.04;
  } else if (barrier >= 80) {
    rate = 0.08;
  } else if (barrier >= 70) {
    rate = 0.10;
  } else if (barrier >= 60) {
    rate = 0.15;
  } else if (barrier >= 50) {
    rate = 0.20;
  } else if (barrier >= 40) {
    rate = 0.25;
  } else if (barrier >= 30) {
    rate = 0.27;
  } else if (barrier >= 20) {
    rate = 0.29;
  }

  int64_t loss = (long double)(char_get_barrier(ch)) * rate, recharge = 0;

  if (concentrate >= chance) {
    recharge = loss * 0.5;
  }

  char_set_barrier(ch, char_get_barrier(ch) - (loss));

  if (char_get_barrier(ch) <= 0) {
    char_set_barrier(ch, 0);
    act(g, "@cYour barrier disappears.@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@c$n@c's barrier disappears.@n", true, ch, nullptr, nullptr, act_to::room);
  } else {
    act(g, "@cYour barrier loses some energy.@n", true, ch, nullptr, nullptr, act_to::actor);
    send_to_char(g, ch, "@D[@C{}@D]@n\r\n", add_commas(loss));
    act(g, "@c$n@c's barrier sends some sparks into the air as it seems to get a bit weaker.@n", true, ch, nullptr, nullptr, act_to::room);
  }

  if (recharge > 0 && (getCurKI(g, ch)) < getMaxKI(g, ch)) {
    incCurKI(g, ch, recharge, true);
    send_to_char(g, ch, "@CYou reabsorb some of the energy lost into your body!@n\r\n");
  }
}

/* If they have the Healthy trait then they have a chance to lose each of these */
static void healthy_check(GameWorld *g, struct char_data *ch)
{

  if (!char_get_bonuses(ch, BONUS_HEALTHY) || char_get_position(ch) != POS_SLEEPING) {
    return;
  }

  int chance = 70, roll = rand_number(g, 1, 100), change = false;

  if (char_aff_flagged(ch, aff_flag::shocked) && roll >= chance) {
    char_aff_set(ch, aff_flag::shocked, false);
    change = true;
  }
  if (char_aff_flagged(ch, aff_flag::mbreak) && roll >= chance) {
    char_aff_set(ch, aff_flag::mbreak, false);
    change = true;
  }
  if (is_affected(ch, aff_flag::wither) && roll >= chance) {
    remove_affect(g, ch, aff_flag::wither);
    save_char(g, ch);
    change = true;
  }
  if (char_aff_flagged(ch, aff_flag::curse) && roll >= chance) {
    char_aff_set(ch, aff_flag::curse, false);
    change = true;
  }
  if (char_aff_flagged(ch, aff_flag::poison) && roll >= chance) {
    null_affect(g, ch, aff_flag::poison);
    change = true;
  }
  if (char_is_affected(ch, aff_flag::paralyze) && roll >= chance) {
    null_affect(g, ch, aff_flag::paralyze);
    change = true;
  }
  if (char_is_affected(ch, aff_flag::para) && roll >= chance) {
    null_affect(g, ch, aff_flag::para);
    change = true;
  }
  if (char_aff_flagged(ch, aff_flag::blind) && roll >= chance) {
    null_affect(g, ch, aff_flag::blind);
    change = true;
  }
  if (is_affected(ch, aff_flag::hydrozap) && roll >= chance) {
    remove_affect(g, ch, aff_flag::hydrozap);
    save_char(g, ch);
    change = true;
  }
  if (char_aff_flagged(ch, aff_flag::knocked) && roll >= chance) {
    char_aff_set(ch, aff_flag::knocked, false);
    char_set_position(ch, POS_SITTING);
    change = true;
  }
  if (change == true) {
    send_to_char(g, ch, "@CYou feel your body recover from all its ailments!@n\r\n");
  }
  return;
}

static bool wearing_stardust(GameWorld *g, struct char_data *ch)
{

  int count = 0, i;

  for (i = 1; i < NUM_WEARS; i++) {
    if (char_get_equipment(ch, i)) {
      struct obj_data *obj = char_get_equipment(ch, i);
      switch (raw_or_none(obj_get_vnum(g, obj))) {
        case 1110:
        case 1111:
        case 1112:
        case 1113:
        case 1114:
        case 1115:
        case 1116:
        case 1117:
        case 1118:
        case 1119:
          count += 1;
          break;
      }
    }
  }

  if (count == 26)
    return true;
  else
    return false;
}

/*
 * The hit_limit, mana_limit, and move_limit functions are gone.  They
 * added an unnecessary level of complexity to the internal structure,
 * weren't particularly useful, and led to some annoying bugs.  From the
 * players' point of view, the only difference the removal of these
 * functions will make is that a character's age will now only affect
 * the HMV gain per tick, and _not_ the HMV maximums.
 */

/* manapoint gain pr. game hour */
static int64_t mana_gain(GameWorld *g, struct char_data *ch)
{
  int64_t gain = 0;

  if (char_is_npc(ch)) {
    /* Neat and fast */
    gain = getMaxKI(g, ch) / 70;
  } else {
    if (room_flagged(g, char_get_in_room(ch), room_flag::regen) || (char_get_bonuses(ch, BONUS_DESTROYER) > 0 && room_get_dmg(g, char_get_in_room(ch)) >= 75)) {
      if (char_is_konatsu(ch)) {
        gain = getMaxKI(g, ch) / 12;
      }
      if (char_is_mutant(ch)) {
        gain = getMaxKI(g, ch) / 11;
      }
      if (char_is_arlian(ch)) {
        gain = getMaxKI(g, ch) / 30;
      }
      if (!char_is_konatsu(ch) && !char_is_mutant(ch)) {
        gain = getMaxKI(g, ch) / 10;
      }
    } else if (!room_flagged(g, char_get_in_room(ch), room_flag::regen)) {
      if (char_is_konatsu(ch)) {
        gain = getMaxKI(g, ch) / 15;
      }
      if (char_is_mutant(ch)) {
        gain = getMaxKI(g, ch) / 13;
      }
      if (!char_is_konatsu(ch) && !char_is_mutant(ch)) {
        gain = getMaxKI(g, ch) / 12;
      }
      if (room_flagged(g, char_get_in_room(ch), room_flag::bedroom)) {
        gain += gain * 0.25;
      }
      if (char_is_arlian(ch)) {
        gain = getMaxKI(g, ch) / 40;
      }
    }
    /* Position calculations    */
    switch (char_get_position(ch)) {
      case POS_STANDING:
        if (!char_is_hoshijin(ch) || (char_is_hoshijin(ch) && char_get_starphase(ch) <= 0)) {
          gain = gain / 4;
        } else {
          gain += (gain / 2);
        }
        break;
      case POS_FIGHTING:
        gain = gain / 4;
        break;
      case POS_SLEEPING:
        if (!char_get_sits(g, ch)) {
          gain *= 2;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090}) {
          gain *= 3;
          gain += gain * 0.1;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19092}) {
          gain *= 3;
          gain += gain * 0.3;
        } else if (char_get_sits(g, ch) || char_is_arlian(ch)) {
          gain *= 3;
        }
        break;
      case POS_RESTING:
        if (!char_get_sits(g, ch)) {
          gain += (gain / 2);
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090} && !char_is_arlian(ch)) {
          gain *= 2;
          gain += gain * 0.1;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19092} && !char_is_arlian(ch)) {
          gain *= 2;
          gain += gain * 0.3;
        } else if (char_get_sits(g, ch) || char_is_arlian(ch)) {
          gain *= 2;
        }
        break;
      case POS_SITTING:
        if (!char_get_sits(g, ch)) {
          gain += (gain / 4);
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090}) {
          gain += gain * 0.6;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19092}) {
          gain += gain * 0.8;
        } else if (char_get_sits(g, ch) || char_is_arlian(ch)) {
          gain += gain * 0.5;
        }
        break;
    }
  }

  if (char_get_in_room(ch).has_value()) {
    if (cook_element(g, char_get_in_room(ch)) == 1) {
      gain += (gain * 0.2);
    }
  }

  if (char_is_arlian(ch) && char_is_female(ch) && char_is_outside(g, ch)) {
    gain *= 4;
  }

  if (char_is_kanassan(ch) && g->weather_info.sky == SKY_RAINING && char_is_outside(g, ch)) {
    gain += gain * 0.1;
  }
  if (char_is_kanassan(ch) && room_sunken(g, char_get_in_room(ch))) {
    gain *= 16;
  }

  if (char_is_hoshijin(ch) && char_get_starphase(ch) > 0) {
    gain *= 2;
  }

  if (char_plr_flagged(ch, player_flag::healt) && char_get_sits(g, ch) != nullptr) {
    gain *= 20;
  }
  if (is_affected(ch, aff_flag::special_pose) && axion_dice(g, 0) > char_get_skill(ch, SKILL_POSE)) {
    remove_affect(g, ch, aff_flag::special_pose);
    send_to_char(g, ch, "You feel slightly less confident now.\r\n");
    save_char(g, ch);
  }
  if (is_affected(ch, aff_flag::hydrozap) && rand_number(g, 1, 4) >= 4) {
    remove_affect(g, ch, aff_flag::hydrozap);
    save_char(g, ch);
  }

  if (char_get_skill(ch, SKILL_CONCENTRATION) >= 100) {
    gain += gain / 2;
  } else if (char_get_skill(ch, SKILL_CONCENTRATION) >= 75) {
    gain += gain / 4;
  } else if (char_get_skill(ch, SKILL_CONCENTRATION) >= 50) {
    gain += gain / 6;
  } else if (char_get_skill(ch, SKILL_CONCENTRATION) >= 25) {
    gain += gain / 8;
  } else if (char_get_skill(ch, SKILL_CONCENTRATION) < 25 && char_get_skill(ch, SKILL_CONCENTRATION) > 0) {
    gain += gain / 10;
  }

  if (char_aff_flagged(ch, aff_flag::bless)) {
    gain *= 2;
  }
  if (char_aff_flagged(ch, aff_flag::curse)) {
    gain /= 5;
  }

  if (char_get_foodr(ch) > 0 && rand_number(g, 1, 2) == 2) {
    char_set_foodr(ch, char_get_foodr(ch) - (1));
  }

  if (!char_is_npc(ch) && char_prf_flagged(g, ch, pref_flag::hints) && rand_number(g, 1, 5) == 5) {
    hint_system(g, ch, 0);
  }

  if (char_aff_flagged(ch, aff_flag::poison))
    gain /= 4;

  if (cook_element(g, char_get_in_room(ch)) == 1)
    gain *= 2;

  return (gain);
}

/* Hitpoint gain pr. game hour */
int64_t hit_gain(GameWorld *g, struct char_data *ch)
{
  int64_t gain = 0;

  if (char_is_npc(ch)) {
    /* Neat and fast */
    gain = getEffMaxPL(g, ch) / 70;
  } else {
    if (room_flagged(g, char_get_in_room(ch), room_flag::regen) || (char_get_bonuses(ch, BONUS_DESTROYER) > 0 && room_get_dmg(g, char_get_in_room(ch)) >= 75)) {
      if (char_is_human(ch)) {
        gain = getEffMaxPL(g, ch) / 20;
      }
      if (char_is_arlian(ch)) {
        gain = getEffMaxPL(g, ch) / 30;
      }
      if (char_is_namek(ch)) {
        gain = getEffMaxPL(g, ch) / 2;
      }
      if (char_is_mutant(ch)) {
        gain = getEffMaxPL(g, ch) / 11;
      }
      if (!char_is_human(ch) && !char_is_namek(ch) && !char_is_mutant(ch)) {
        gain = getEffMaxPL(g, ch) / 10;
      }
    } else if (!room_flagged(g, char_get_in_room(ch), room_flag::regen)) {
      if (char_is_human(ch)) {
        gain = getEffMaxPL(g, ch) / 30;
      }
      if (char_is_namek(ch)) {
        gain = getEffMaxPL(g, ch) / 4;
      }
      if (char_is_mutant(ch)) {
        gain = getEffMaxPL(g, ch) / 16;
      }
      if (char_is_arlian(ch)) {
        gain = getEffMaxPL(g, ch) / 40;
      }
      if (!char_is_human(ch) && !char_is_namek(ch) && !char_is_mutant(ch)) {
        gain = getEffMaxPL(g, ch) / 15;
      }
      if (room_flagged(g, char_get_in_room(ch), room_flag::bedroom)) {
        gain += gain * 0.25;
      }
    }

    /* Position calculations    */
    switch (char_get_position(ch)) {
      case POS_STANDING:
        if (!char_is_hoshijin(ch) || (char_is_hoshijin(ch) && char_get_starphase(ch) <= 0)) {
          gain = gain / 4;
        } else if (char_is_android(ch) && char_plr_flagged(ch, player_flag::absorb)) {
          gain = gain / 3;
        } else {
          gain += (gain / 2);
        }
        break;
      case POS_FIGHTING:
        gain = gain / 4;
        break;
      case POS_SLEEPING:
        if (char_is_arlian(ch)) {
          gain *= 3;
        } else if (!char_get_sits(g, ch)) {
          gain *= 2;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090}) {
          gain *= 3;
          gain += gain * 0.1;
        } else if (char_get_sits(g, ch)) {
          gain *= 3;
        }
        break;
      case POS_RESTING:
        if (!char_get_sits(g, ch)) {
          gain += (gain / 2);
        } else if (char_is_android(ch) && char_plr_flagged(ch, player_flag::absorb)) {
          gain = gain * 1.5;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090} && !char_is_arlian(ch)) {
          gain += gain * 1.1;
        } else if (char_get_sits(g, ch) || char_is_arlian(ch)) {
          gain *= 2;
        }
        break;
      case POS_SITTING:
        if (!char_get_sits(g, ch)) {
          gain += (gain / 4);
        } else if (char_is_android(ch) && char_plr_flagged(ch, player_flag::absorb)) {
          gain = gain * 0.5;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090} && !char_is_arlian(ch)) {
          gain += gain * 0.6;
        } else if (char_get_sits(g, ch) || char_is_arlian(ch)) {
          gain += (gain * 0.5);
        }
    }
  }
  healthy_check(g, ch);

  if (char_is_arlian(ch) && char_is_female(ch) && char_is_outside(g, ch)) {
    gain *= 4;
  }

  if (char_is_kanassan(ch) && g->weather_info.sky == SKY_RAINING && char_is_outside(g, ch)) {
    gain += gain * 0.1;
  }
  if (char_is_kanassan(ch) && room_sunken(g, char_get_in_room(ch))) {
    gain *= 16;
  }

  if (char_is_hoshijin(ch) && char_get_starphase(ch) > 0) {
    gain *= 2;
  }
  if (char_plr_flagged(ch, player_flag::healt) && char_get_sits(g, ch) != nullptr) {
    gain *= 20;
  }

  if (char_aff_flagged(ch, aff_flag::bless)) {
    gain *= 2;
  }
  if (char_aff_flagged(ch, aff_flag::curse)) {
    gain /= 5;
  }

  /* Fury Mode Loss for halfbreeds */

  if (char_plr_flagged(ch, player_flag::fury)) {
    send_to_char(g, ch, "Your fury subsides for now. Next time try to take advantage of it before you calm down.\r\n");
    char_plr_set(ch, player_flag::fury, false);
  }

  /* Fury Mode Loss for halfbreeds */

  if (char_aff_flagged(ch, aff_flag::poison))
    gain /= 4;
  if (cook_element(g, char_get_in_room(ch)) == 1)
    gain *= 2;

  if (!char_is_npc(ch)) {
    if (char_plr_flagged(ch, player_flag::absorb)) {
      gain = gain / 8;
    }
  }

  if (char_get_regen(ch) > 0) {
    gain += (gain * 0.01) * char_get_regen(ch);
  }

  return (gain);
}

/* move gain pr. game hour */
static int64_t move_gain(GameWorld *g, struct char_data *ch)
{
  int64_t gain = 0;

  if (char_is_npc(ch)) {
    /* Neat and fast */
    gain = getMaxST(g, ch) / 70;
  } else {
    if (room_flagged(g, char_get_in_room(ch), room_flag::regen) || (char_get_bonuses(ch, BONUS_DESTROYER) > 0 && room_get_dmg(g, char_get_in_room(ch)) >= 75)) {
      if (char_is_mutant(ch)) {
        gain = getMaxST(g, ch) / 7;
      }
      if (char_is_arlian(ch)) {
        gain = getMaxST(g, ch) / 4;
      }
      if (!char_is_mutant(ch)) {
        gain = getMaxST(g, ch) / 6;
      }
    } else if (!room_flagged(g, char_get_in_room(ch), room_flag::regen)) {
      if (char_is_mutant(ch)) {
        gain = getMaxST(g, ch) / 9;
      }
      if (!char_is_mutant(ch)) {
        gain = getMaxST(g, ch) / 8;
      }
      if (room_flagged(g, char_get_in_room(ch), room_flag::bedroom)) {
        gain += gain * 0.25;
      }
    }

    /* Position calculations    */
    switch (char_get_position(ch)) {
      case POS_STANDING:
        if (!char_is_hoshijin(ch) || (char_is_hoshijin(ch) && char_get_starphase(ch) <= 0)) {
          gain = gain / 4;
        } else {
          gain += (gain / 2);
        }
        break;
      case POS_FIGHTING:
        gain = gain / 4;
        break;
      case POS_SLEEPING:
        if (!char_get_sits(g, ch)) {
          gain *= 2;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090} && !char_is_arlian(ch)) {
          gain *= 3;
          gain += gain * 0.1;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19091} && !char_is_arlian(ch)) {
          gain *= 3;
          gain += gain * 0.3;
        } else if (char_get_sits(g, ch) || char_is_arlian(ch)) {
          gain *= 3;
        }
        break;
      case POS_RESTING:
        if (!char_get_sits(g, ch)) {
          gain += (gain / 2);
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090} && !char_is_arlian(ch)) {
          gain += gain * 1.1;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19091} && !char_is_arlian(ch)) {
          gain += gain * 1.3;
        } else if (char_get_sits(g, ch) || char_is_arlian(ch)) {
          gain += gain;
        }
        break;
      case POS_SITTING:
        if (!char_get_sits(g, ch)) {
          gain += (gain / 4);
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19090} && !char_is_arlian(ch)) {
          gain += gain * 0.6;
        } else if (obj_get_vnum(g, char_get_sits(g, ch)) == obj_vnum{19091} && !char_is_arlian(ch)) {
          gain += gain * 0.8;
        } else if (char_get_sits(g, ch) || char_is_arlian(ch)) {
          gain += (gain / 2);
        }
    }
  }

  if (char_is_arlian(ch) && char_is_female(ch) && char_is_outside(g, ch)) {
    gain *= 2;
  }

  if (char_is_namek(ch)) {
    gain = gain * 0.5;
  }

  if (char_is_kanassan(ch) && g->weather_info.sky == SKY_RAINING && char_is_outside(g, ch)) {
    gain += gain * 0.1;
  }
  if (char_is_kanassan(ch) && room_sunken(g, char_get_in_room(ch))) {
    gain *= 16;
  }

  if (char_is_hoshijin(ch) && char_get_starphase(ch) > 0) {
    gain *= 2;
  }
  if (char_plr_flagged(ch, player_flag::healt) && char_get_sits(g, ch) != nullptr) {
    gain *= 20;
  }

  if (char_aff_flagged(ch, aff_flag::bless)) {
    gain *= 2;
  }
  if (char_aff_flagged(ch, aff_flag::curse)) {
    gain /= 5;
  }

  if (char_aff_flagged(ch, aff_flag::poison))
    gain /= 4;

  if (!calcGravCost(g, ch, 0)) {
    send_to_char(g, ch, "This gravity is wearing you out!\r\n");
    gain /= 4;
  }

  if (room_flagged(g, char_get_in_room(ch), room_flag::aura)) {
    gain = getMaxST(g, ch) - (getCurST(g, ch));
  }
  if (cook_element(g, char_get_in_room(ch)) == 1)
    gain *= 2;

  if (char_get_regen(ch) > 0) {
    gain += (gain * 0.01) * char_get_regen(ch);
  }

  return (gain);
}

static void update_flags(GameWorld *g, struct char_data *ch)
{
  if (ch == nullptr) {
    send_to_imm(g, "ERROR: Empty ch variable sent to update_flags.");
    return;
  }

  if (char_get_bonuses(ch, BONUS_LATE) && char_get_position(ch) == POS_SLEEPING && rand_number(g, 1, 3) == 3) {
    if (getCurPL(g, ch) >= (getEffMaxPL(g, ch)) && (getCurST(g, ch)) >= getMaxST(g, ch) && (getCurKI(g, ch)) >= getMaxKI(g, ch)) {
      send_to_char(g, ch, "You FINALLY wake up.\r\n");
      act(g, "$n wakes up.", true, ch, nullptr, nullptr, act_to::room);
      char_set_position(ch, POS_SITTING);
    }
  }

  if (char_aff_flagged(ch, aff_flag::knocked) && !char_get_fighting(g, ch)) {
    cureStatusKnockedOut(g, ch, true);
  }

  barrier_shed(g, ch);

  if (char_aff_flagged(ch, aff_flag::fireshield) && !char_get_fighting(g, ch) && rand_number(g, 1, 101) > char_get_skill(ch, SKILL_FIRESHIELD)) {
    send_to_char(g, ch, "Your fireshield disappears.\r\n");
    char_aff_set(ch, aff_flag::fireshield, false);
  }
  if (char_aff_flagged(ch, aff_flag::zanzoken) && !char_get_fighting(g, ch) && rand_number(g, 1, 3) == 2) {
    send_to_char(g, ch, "You lose concentration and no longer are ready to zanzoken.\r\n");
    char_aff_set(ch, aff_flag::zanzoken, false);
  }
  if (char_aff_flagged(ch, aff_flag::ensnared) && rand_number(g, 1, 3) == 2) {
    send_to_char(g, ch, "The silk ensnaring your arms disolves enough for you to break it!\r\n");
    char_aff_set(ch, aff_flag::ensnared, false);
  }

  if ((char_is_saiyan(ch) || char_is_halfbreed(ch)) && char_plr_flagged(ch, player_flag::trans1) && !char_plr_flagged(ch, player_flag::fpssj)) {
    char_set_absorbs(ch, char_get_absorbs(ch) + (1));
    if (char_get_absorbs(ch) >= 300) {
      send_to_char(g, ch, "You have mastered the base Super Saiyan transformation and achieved Full Power Super Saiyan! Super Saiyan First can now be maintained effortlessly.\r\n");
      char_plr_set(ch, player_flag::fpssj, true);
      char_set_absorbs(ch, 0);
    }
  }

  if (!char_is_npc(ch) && !char_plr_flagged(ch, player_flag::stail) && !char_plr_flagged(ch, player_flag::nogrow) && (char_is_saiyan(ch) || char_is_halfbreed(ch))) {
    if (char_get_racial_pref(ch) == 1 && rand_number(g, 1, 50) >= 40) {
      char_set_tail_growth(ch, char_get_tail_growth(ch) + (1));
    } else if (char_get_racial_pref(ch) != 1 || char_is_saiyan(ch)) {
      char_set_tail_growth(ch, char_get_tail_growth(ch) + (1));
    }
    if (char_get_tail_growth(ch) >= 10) {
      send_to_char(g, ch, "@wYour tail grows back.@n\r\n");
      act(g, "$n@w's tail grows back.@n", true, ch, nullptr, nullptr, act_to::room);
      char_gain_tail(g, ch, true);
      char_set_tail_growth(ch, 0);
    }
  }
  if (!char_is_npc(ch) && !char_plr_flagged(ch, player_flag::tail) && (char_is_icer(ch) || char_is_bio(ch))) {
    char_set_tail_growth(ch, char_get_tail_growth(ch) + (1));
    if (char_get_tail_growth(ch) >= 10) {
      send_to_char(g, ch, "@wYour tail grows back.@n\r\n");
      act(g, "$n@w's tail grows back.@n", true, ch, nullptr, nullptr, act_to::room);
      char_gain_tail(g, ch, true);
      char_set_tail_growth(ch, 0);
    }
  }
  if (char_aff_flagged(ch, aff_flag::mbreak) && rand_number(g, 1, 3 + sick_fail) == 2) {
    send_to_char(g, ch, "@wYour mind is no longer in turmoil, you can charge ki again.@n\r\n");
    char_aff_set(ch, aff_flag::mbreak, false);
    if (char_get_skill(ch, SKILL_TELEPATHY) <= 0 && rand_number(g, 1, 2) == 2) {
      char_set_real_abils_intel(ch, char_get_real_abils_intel(ch) - 1);
      char_set_real_abils_wis(ch, char_get_real_abils_wis(ch) - 1);
      send_to_char(g, ch, "@RDue to the stress you've lost 1 Intelligence and Wisdom!@n\r\n");
      if (char_get_real_abils_wis(ch) < 4)
        char_set_real_abils_wis(ch, 4);
      if (char_get_real_abils_intel(ch) < 4)
        char_set_real_abils_intel(ch, 4);
    } else if (char_get_skill(ch, SKILL_TELEPATHY) <= 0 && rand_number(g, 1, 20) == 1) {
      char_set_real_abils_intel(ch, char_get_real_abils_intel(ch) - 1);
      char_set_real_abils_wis(ch, char_get_real_abils_wis(ch) - 1);
      send_to_char(g, ch, "@RDue to the stress you've lost 1 Intelligence and Wisdom!@n\r\n");
      if (char_get_real_abils_wis(ch) < 4)
        char_set_real_abils_wis(ch, 4);
      if (char_get_real_abils_intel(ch) < 4)
        char_set_real_abils_intel(ch, 4);
    }
  }
  if (char_aff_flagged(ch, aff_flag::shocked) && rand_number(g, 1, 4) == 4) {
    send_to_char(g, ch, "@wYour mind is no longer shocked.@n\r\n");
    if (char_get_skill(ch, SKILL_TELEPATHY) > 0) {
      int skill = char_get_skill(ch, SKILL_TELEPATHY), stop = false;
      improve_skill(g, ch, SKILL_TELEPATHY, 0);
      while (stop == false) {
        if (rand_number(g, 1, 8) == 5)
          stop = true;
        else
          improve_skill(g, ch, SKILL_TELEPATHY, 0);
      }
      if (skill < char_get_skill(ch, SKILL_TELEPATHY))
        send_to_char(g, ch, "Your mental damage and recovery has taught you things about your own mind.\r\n");
    }
    char_aff_set(ch, aff_flag::shocked, false);
  }
  if (char_aff_flagged(ch, aff_flag::frozen) && rand_number(g, 1, 2) == 2) {
    send_to_char(g, ch, "@wYou realize you have thawed enough and break out of the ice holding you prisoner!\r\n");
    act(g, "$n@W breaks out of the ice holding $m prisoner!", true, ch, nullptr, nullptr, act_to::room);
    char_aff_set(ch, aff_flag::frozen, false);
  }
  if (is_affected(ch, aff_flag::wither) && rand_number(g, 1, 6 + sick_fail) == 2) {
    send_to_char(g, ch, "@wYour body returns to normal and you beat the withering that plagued you.\r\n");
    act(g, "$n@W's looks more fit now.", true, ch, nullptr, nullptr, act_to::room);
    remove_affect(g, ch, aff_flag::wither);
    save_char(g, ch);
  }
  if (wearing_stardust(g, ch) == 1) {
    char_aff_set(ch, aff_flag::zanzoken, true);
    send_to_char(g, ch, "The stardust armor blesses you with a free zanzoken when you next need it.\r\n");
  }
}

/* ki gain pr. game hour */
void set_title(GameWorld *g, struct char_data *ch, std::string_view title)
{
  if (ch) {
    send_to_char(g, ch, "Title is disabled for the time being while Iovan works on a brand new and fancier title system.\r\n");
    return;
  }
  /*
   if (title == NULL) {
     title = class_desc_str(ch, 2, true);
   }

   if (strlen(title) > MAX_TITLE_LENGTH)
     title[MAX_TITLE_LENGTH] = '\0';

   if (GET_TITLE(ch) != NULL)
     free(GET_TITLE(ch));

   GET_TITLE(ch) = strdup(title);
  */
}

void gain_level(GameWorld *g, struct char_data *ch, int whichclass)
{
  if (whichclass < 0)
    whichclass = char_get_class(ch);
  if (char_get_level(ch) < 100 && char_get_exp(ch) >= level_exp(ch, char_get_level(ch) + 1)) {
    char_set_class_level(ch, char_get_class_level(ch) + (1));
    // GET_CLASS(ch) = whichclass; /* Now tracks latest class instead of highest */
    advance_level(g, ch, whichclass);
    mudlog(g, LOG_BRF, MAX(ADMLVL_IMMORT, char_get_invis_level(g, ch)), true, "{} advanced level to level {:d}.",
           char_get_name(ch), char_get_level(ch));
    send_to_char(g, ch, "You rise a level!\r\n");
    char_set_exp(ch, char_get_exp(ch) - (level_exp(ch, char_get_level(ch))));
    /*set_title(ch, NULL);*/
    write_aliases(g, ch);
    save_char(g, ch);
  }
}

void run_autowiz(GameWorld *g)
{
  if (CONFIG_USE_AUTOWIZ) {
    std::string cmd = str_format("nice ../bin/autowiz {:d} {} {:d} {} {:d} &",
                                 CONFIG_MIN_WIZLIST_LEV, WIZLIST_FILE, ADMLVL_IMMORT, IMMLIST_FILE, (long)getpid());

    mudlog(g, LOG_CMP, ADMLVL_IMMORT, false, "Initiating autowiz.");
    system(cmd.c_str());
    reboot_wizlists(g);
  }
}

void gain_exp(GameWorld *g, struct char_data *ch, int64_t gain)
{

  if (gain > 20000000) {
    gain = 20000000;
  }

  if (char_in_arena(g, ch)) {
    send_to_char(g, ch, "EXP CANCEL: You can not gain experience from the arena.\r\n");
    return;
  }

  if (char_aff_flagged(ch, aff_flag::wunjo)) {
    gain += gain * 0.15;
  }
  if (char_plr_flagged(ch, player_flag::immortal)) {
    gain = gain * 0.95;
  }

  int64_t diff = gain * 0.15;

  if (!char_is_npc(ch) && char_get_level(ch) < 1)
    return;

  if (char_is_npc(ch)) {
    /* A kill pays at least 1, which can be more than the mob had. */
    char_set_exp(ch, MAX(0, char_get_exp(ch) + gain));
    return;
  }

  if (gain > 0) {
    gain = MIN(CONFIG_MAX_EXP_GAIN, gain); /* put a cap on the max gain per kill */
    if (char_get_equipment(ch, WEAR_SH)) {
      struct obj_data *obj = char_get_equipment(ch, WEAR_SH);
      if (obj_get_vnum(g, obj) == obj_vnum{1127}) {
        int64_t spar = gain;
        gain += gain * 2.5;
        spar = gain - spar;
        send_to_char(g, ch, "@D[@BBooster EXP@W: @G+{}@D]\r\n", add_commas(spar));
      }
    }
    if (char_get_level(ch) < 100) {
      if (char_get_mindlink(g, ch) && gain > 0 && !char_get_linker(ch)) {
        if (char_get_level(ch) + 20 < char_get_level(char_get_mindlink(g, ch)) || char_get_level(ch) - 20 > char_get_level(char_get_mindlink(g, ch))) {
          send_to_char(g, char_get_mindlink(g, ch), "The level difference between the two of you is too great to gain from mind read.\r\n");
        } else {
          act(g, "@GYou've absorbed some new experiences from @W$n@G!@n", false, ch, nullptr, char_get_mindlink(g, ch), act_to::vict);
          int read = gain * 0.12;
          gain -= read;
          if (read == 0)
            read = 1;
          gain_exp(g, char_get_mindlink(g, ch), read);
          act(g, "@RYou sense that @W$N@R has stolen some of your experiences with $S mind!@n", false, ch, nullptr, char_get_mindlink(g, ch), act_to::actor);
        }
      }
      int64_t difff = level_exp(ch, char_get_level(ch) + 1) * 5;
      if (char_get_level(ch) <= 90 && (level_exp(ch, char_get_level(ch) + 1) - (char_get_exp(ch) + gain) <= (level_exp(ch, char_get_level(ch) + 1) - difff))) {
        send_to_char(g, ch, "@WYou -@RNEED@W- to @ylevel@W you can't hold any more experience.@n\r\n");
      } else if (char_get_level(ch) >= 91 && level_exp(ch, char_get_level(ch) + 1) - char_get_exp(ch) <= -1) {
        send_to_char(g, ch, "@WYou -@RNEED@W- to @ylevel@W you can't hold any more experience.@n\r\n");
      } else {
        char_set_exp(ch, char_get_exp(ch) + (gain));
      }
    }
    if (char_get_level(ch) < 100 && char_get_exp(ch) >= level_exp(ch, char_get_level(ch) + 1))
      send_to_char(g, ch, "@rYou have earned enough experience to gain a @ylevel@r.@n\r\n");

    if (char_get_level(ch) == 100 && char_get_admlevel(ch) < 1) {
      if (char_is_kanassan(ch) || char_is_demon(ch)) {
        diff = diff * 1.3;
      }
      if (char_is_android(ch)) {
        diff = diff * 1.2;
      }
      if (char_get_mindlink(g, ch) && gain > 0 && !char_get_linker(ch)) {
        if (char_get_level(ch) + 20 < char_get_level(char_get_mindlink(g, ch)) || char_get_level(ch) - 20 > char_get_level(char_get_mindlink(g, ch))) {
          send_to_char(g, char_get_mindlink(g, ch), "The level difference between the two of you is too great to gain from mind read.\r\n");
        } else {
          act(g, "@GYou've absorbed some new experiences from @W$n@G!@n", false, ch, nullptr, char_get_mindlink(g, ch), act_to::vict);
          int64_t read = gain * 0.12;
          diff -= (read * 0.15);
          gain -= read;
          if (read == 0)
            read = 1;
          gain_exp(g, char_get_mindlink(g, ch), read);
          act(g, "@RYou sense that @W$N@R has stolen some of your experiences with $S mind!@n", false, ch, nullptr, char_get_mindlink(g, ch), act_to::actor);
        }
      }
      if (rand_number(g, 1, 5) >= 2) {
        if (char_is_human(ch)) {
          gainBasePL(ch, diff * 0.8, false);
        } else {
          gainBasePL(ch, diff, false);
        }
        send_to_char(g, ch, "@D[@G+@Y{} @RPL@D]@n ", add_commas(diff));
      }
      if (rand_number(g, 1, 5) >= 2) {
        if (char_is_halfbreed(ch)) {
          gainBaseST(ch, diff * 0.85, false);
        } else {
          gainBaseST(ch, diff, false);
        }
        send_to_char(g, ch, "@D[@G+@Y{} @gSTA@D]@n ", add_commas(diff));
      }
      if (rand_number(g, 1, 5) >= 2) {
        gainBaseKI(ch, diff, false);
        send_to_char(g, ch, "@D[@G+@Y{} @CKi@D]@n", add_commas(diff));
      }
    }
  } else if (gain < 0) {
    gain = MAX(-CONFIG_MAX_EXP_LOSS, gain); /* Cap max exp lost per death */
    char_set_exp(ch, char_get_exp(ch) + (gain));
    if (char_get_exp(ch) < 0)
      char_set_exp(ch, 0);
  }
}

void gain_exp_regardless(GameWorld *g, struct char_data *ch, int64_t gain)
{
  bool is_altered = false;
  int num_levels = 0;

  gain = (gain * (double)CONFIG_EXP_MULTIPLIER);

  char_set_exp(ch, char_get_exp(ch) + (gain));
  if (char_get_exp(ch) < 0)
    char_set_exp(ch, 0);

  if (!char_is_npc(ch)) {
    while (char_get_level(ch) < CONFIG_LEVEL_CAP - 1 && char_get_exp(ch) >= level_exp(ch, char_get_level(ch) + 1)) {
      char_set_class_level(ch, char_get_class_level(ch) + (1));
      num_levels++;
      advance_level(g, ch, char_get_class(ch));
      is_altered = true;
    }

    if (is_altered) {
      mudlog(g, LOG_BRF, MAX(ADMLVL_IMMORT, char_get_invis_level(g, ch)), true,
             "{} advanced {:d} level{} to level {:d}.", char_get_name(ch), num_levels,
             num_levels == 1 ? "" : "s", char_get_level(ch));
      if (num_levels == 1)
        send_to_char(g, ch, "You rise a level!\r\n");
      else
        send_to_char(g, ch, "You rise {:d} levels!\r\n", num_levels);
      /*set_title(ch, NULL);*/
    }
  }
}

void gain_condition(GameWorld *g, struct char_data *ch, int condition, int value)
{
  bool intoxicated;

  if (char_is_npc(ch))
    return;

  if (char_is_android(ch)) {
    return;
  }

  if (char_get_conditions(g, ch, condition) < 0) { /* No change */
    return;
  }

  if (char_get_in_room(ch) <= room_vnum{1}) {
    return;
  }

  if (char_plr_flagged(ch, player_flag::writing))
    return;

  intoxicated = (char_get_conditions(g, ch, DRUNK) > 0);
  if (value > 0) {
    if (char_get_conditions(g, ch, condition) >= 0) {
      if (char_get_conditions(g, ch, condition) + value > 48) {
        char_set_conditions(g, ch, condition, 48);
      } else {
        char_set_conditions(g, ch, condition, char_get_conditions(g, ch, condition) + (value));
      }
    }
  } else {
    if (char_get_conditions(g, ch, condition) >= 0) {
      if (char_get_conditions(g, ch, condition) + value < 0) {
        char_set_conditions(g, ch, condition, 0);
      } else {
        char_set_conditions(g, ch, condition, char_get_conditions(g, ch, condition) + (value));
      }
    }
  }
  switch (condition) {
    case HUNGER:
      switch (char_get_conditions(g, ch, condition)) {
        case 0:
          //send_to_char(ch, "@RYou are feeling ravenous!@n\r\n");
          break;
        case 1:
        case 2:
        case 3:
          send_to_char(g, ch, "You are extremely hungry!\r\n");
          break;
        case 9:
        case 10:
        case 11:
          send_to_char(g, ch, "You are hungry!\r\n");
          break;
        case 19:
        case 20:
        case 21:
          send_to_char(g, ch, "You could use something to eat.\r\n");
          break;
        default:
          break;
      }
      break;
    case THIRST:
      switch (char_get_conditions(g, ch, condition)) {
        case 0:
          //send_to_char(ch, "@RYou are dehydrated!@n\r\n");
          break;
        case 1:
        case 2:
        case 3:
          send_to_char(g, ch, "You are extremely thirsty!\r\n");
          break;
        case 9:
        case 10:
        case 11:
          send_to_char(g, ch, "Your throat is pretty dry!\r\n");
          break;
        case 19:
        case 20:
        case 21:
          send_to_char(g, ch, "You could use something to drink.\r\n");
          break;
        default:
          break;
      }
      break;
    case DRUNK:
      if (intoxicated) {
        if (char_get_conditions(g, ch, DRUNK) <= 0) {
          send_to_char(g, ch, "You are now sober.\r\n");
        }
      }
      break;
    default:
      break;
  }
}

static void check_idling(GameWorld *g, struct char_data *ch)
{
  if (dball_count(g, ch)) {
    return;
  }
  char_set_timer(ch, char_get_timer(ch) + 1);
  if (char_get_timer(ch) > CONFIG_IDLE_VOID) {
    if (!char_get_was_in_room(ch) && char_get_in_room(ch).has_value()) {
      char_set_was_in_room(ch, char_get_in_room(ch));
      if (char_get_fighting(g, ch)) {
        stop_fighting(g, char_get_fighting(g, ch));
        stop_fighting(g, ch);
      }
      if (char_get_in_room(ch) == room_vnum{0} || char_get_in_room(ch) == room_vnum{1}) {
        char_set_load_room(g, ch, char_get_load_room(g, ch));
      }
      if (!room_flagged(g, char_get_in_room(ch), room_flag::past) && (char_get_in_room(ch) < room_vnum{19800} || char_get_in_room(ch) > room_vnum{19899})) {
        char_set_load_room(g, ch, char_get_in_room(ch));
      }
      if (room_flagged(g, char_get_in_room(ch), room_flag::past)) {
        char_set_load_room(g, ch, room_vnum{1561});
      }
      if (char_get_in_room(ch) >= room_vnum{2002} && char_get_in_room(ch) <= room_vnum{2011}) {
        char_set_load_room(g, ch, room_vnum{1960});
      }
      if (char_get_in_room(ch) == room_vnum{2069}) {
        char_set_load_room(g, ch, room_vnum{2017});
      }
      if (char_get_in_room(ch) == room_vnum{2070}) {
        char_set_load_room(g, ch, room_vnum{2046});
      }
      if (char_get_in_room(ch) >= room_vnum{101} && char_get_in_room(ch) <= room_vnum{139}) {
        if (char_get_level(ch) == 1) {
          char_set_load_room(g, ch, room_vnum{100});
          char_set_exp(ch, 0);
        } else {
          if (char_is_roshi(ch)) {
            char_set_load_room(g, ch, room_vnum{1130});
          }
          if (char_is_kabito(ch)) {
            char_set_load_room(g, ch, room_vnum{12098});
          }
          if (char_is_nail(ch)) {
            char_set_load_room(g, ch, room_vnum{11683});
          }
          if (char_is_bardock(ch)) {
            char_set_load_room(g, ch, room_vnum{2268});
          }
          if (char_is_krane(ch)) {
            char_set_load_room(g, ch, room_vnum{13009});
          }
          if (char_is_tapion(ch)) {
            char_set_load_room(g, ch, room_vnum{8231});
          }
          if (char_is_piccolo(ch)) {
            char_set_load_room(g, ch, room_vnum{1659});
          }
          if (char_is_andsix(ch)) {
            char_set_load_room(g, ch, room_vnum{1713});
          }
          if (char_is_dabura(ch)) {
            char_set_load_room(g, ch, room_vnum{6486});
          }
          if (char_is_frieza(ch)) {
            char_set_load_room(g, ch, room_vnum{4282});
          }
          if (char_is_ginyu(ch)) {
            char_set_load_room(g, ch, room_vnum{4289});
          }
        }
      }
      act(g, "$n disappears into the void.", true, ch, nullptr, nullptr, act_to::room);
      send_to_char(g, ch, "You have been idle, and are pulled into a void.\r\n");
      save_char(g, ch);
      char_from_room(g, ch);
      char_to_room(g, ch, room_vnum{1});
    } else if (char_get_timer(ch) > CONFIG_IDLE_RENT_TIME) {
      if (char_get_in_room(ch).has_value()) {
        char_from_room(g, ch);
        char_to_room(g, ch, room_vnum{3});
      }
      if (char_get_desc(ch)) {
        send_to_char(g, ch, "You are idle and are extracted safely from the game.\r\n");
        desc_set_connected(char_get_desc(ch), CON_DISCONNECT);
        /*
         * For the 'if (d->character)' test in close().
         * -gg 3/1/98 (Happy anniversary.)
         */
        char_get_desc(ch)->character = nullptr;
        char_set_desc(ch, nullptr);
      }
      Crash_rentsave(g, ch, 0);
      mudlog(g, LOG_CMP, ADMLVL_GOD, true, "{} force-rented and extracted (idle).", char_get_name(ch));
      extract_char(g, ch);
    }
  }
}

static void heal_limb(GameWorld *g, struct char_data *ch)
{
  int healrate = 0; bool recovered = false;

  if (char_plr_flagged(ch, player_flag::bandaged)) {
    healrate += 10;
  }

  if (char_get_position(ch) == POS_SITTING) {
    healrate += 1;
  } else if (char_get_position(ch) == POS_RESTING) {
    healrate += 3;
  } else if (char_get_position(ch) == POS_SLEEPING) {
    healrate += 5;
  }

  if (healrate > 0) {
    if (char_get_limb_condition(ch, (1) - 1) > 0 && char_get_limb_condition(ch, (1) - 1) < 50) {
      if (char_get_limb_condition(ch, (1) - 1) + healrate >= 50) {
        act(g, "You realize your right arm is no longer broken.", true, ch, nullptr, nullptr, act_to::actor);
        act(g, "$n starts moving $s right arm gingerly for a moment.", true, ch, nullptr, nullptr, act_to::room);
        char_set_limb_condition(ch, (1) - 1, char_get_limb_condition(ch, (1) - 1) + (healrate));
        recovered = true;
      } else {
        char_set_limb_condition(ch, (1) - 1, char_get_limb_condition(ch, (1) - 1) + (healrate));
        send_to_char(g, ch, "Your right arm feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", char_get_limb_condition(ch, (1) - 1), "%", "%");
      }
    } else if (char_get_limb_condition(ch, (1) - 1) + healrate < 100) {
      char_set_limb_condition(ch, (1) - 1, char_get_limb_condition(ch, (1) - 1) + (healrate));
      send_to_char(g, ch, "Your right arm feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", char_get_limb_condition(ch, (1) - 1), "%", "%");
    } else if (char_get_limb_condition(ch, (1) - 1) < 100 && char_get_limb_condition(ch, (1) - 1) + healrate >= 100) {
      char_set_limb_condition(ch, (1) - 1, 100);
      send_to_char(g, ch, "Your right arm has fully recovered.\r\n");
    }

    if (char_get_limb_condition(ch, (2) - 1) > 0 && char_get_limb_condition(ch, (2) - 1) < 50) {
      if (char_get_limb_condition(ch, (2) - 1) + healrate >= 50) {
        act(g, "You realize your left arm is no longer broken.", true, ch, nullptr, nullptr, act_to::actor);
        act(g, "$n starts moving $s left arm gingerly for a moment.", true, ch, nullptr, nullptr, act_to::room);
        char_set_limb_condition(ch, (2) - 1, char_get_limb_condition(ch, (2) - 1) + (healrate));
        recovered = true;
      } else {
        char_set_limb_condition(ch, (2) - 1, char_get_limb_condition(ch, (2) - 1) + (healrate));
        send_to_char(g, ch, "Your left arm feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", char_get_limb_condition(ch, (1) - 1), "%", "%");
      }
    } else if (char_get_limb_condition(ch, (2) - 1) + healrate < 100) {
      char_set_limb_condition(ch, (2) - 1, char_get_limb_condition(ch, (2) - 1) + (healrate));
      send_to_char(g, ch, "Your left arm feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", char_get_limb_condition(ch, (2) - 1), "%", "%");
    } else if (char_get_limb_condition(ch, (2) - 1) < 100 && char_get_limb_condition(ch, (2) - 1) + healrate >= 100) {
      char_set_limb_condition(ch, (2) - 1, 100);
      send_to_char(g, ch, "Your left arm has fully recovered.\r\n");
    }

    if (char_get_limb_condition(ch, (3) - 1) > 0 && char_get_limb_condition(ch, (3) - 1) < 50) {
      if (char_get_limb_condition(ch, (3) - 1) + healrate >= 50) {
        act(g, "You realize your right leg is no longer broken.", true, ch, nullptr, nullptr, act_to::actor);
        act(g, "$n starts moving $s right leg gingerly for a moment.", true, ch, nullptr, nullptr, act_to::room);
        char_set_limb_condition(ch, (3) - 1, char_get_limb_condition(ch, (3) - 1) + (healrate));
        recovered = true;
      } else {
        char_set_limb_condition(ch, (3) - 1, char_get_limb_condition(ch, (3) - 1) + (healrate));
        send_to_char(g, ch, "Your right leg feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", char_get_limb_condition(ch, (1) - 1), "%", "%");
      }
    } else if (char_get_limb_condition(ch, (3) - 1) + healrate < 100) {
      char_set_limb_condition(ch, (3) - 1, char_get_limb_condition(ch, (3) - 1) + (healrate));
      send_to_char(g, ch, "Your right leg feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", char_get_limb_condition(ch, (3) - 1), "%", "%");
    } else if (char_get_limb_condition(ch, (3) - 1) < 100 && char_get_limb_condition(ch, (3) - 1) + healrate >= 100) {
      char_set_limb_condition(ch, (3) - 1, 100);
      send_to_char(g, ch, "Your right leg has fully recovered.\r\n");
    }

    if (char_get_limb_condition(ch, (4) - 1) > 0 && char_get_limb_condition(ch, (4) - 1) < 50) {
      if (char_get_limb_condition(ch, (4) - 1) + healrate >= 50) {
        act(g, "You realize your left leg is no longer broken.", true, ch, nullptr, nullptr, act_to::actor);
        act(g, "$n starts moving $s left leg gingerly for a moment.", true, ch, nullptr, nullptr, act_to::room);
        char_set_limb_condition(ch, (4) - 1, char_get_limb_condition(ch, (4) - 1) + (healrate));
        recovered = true;
      } else {
        char_set_limb_condition(ch, (4) - 1, char_get_limb_condition(ch, (4) - 1) + (healrate));
        send_to_char(g, ch, "Your left leg feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", char_get_limb_condition(ch, (1) - 1), "%", "%");
      }
    } else if (char_get_limb_condition(ch, (4) - 1) + healrate < 100) {
      char_set_limb_condition(ch, (4) - 1, char_get_limb_condition(ch, (4) - 1) + (healrate));
      send_to_char(g, ch, "Your left leg feels a little better @D[@G{:d}{}@D/@g100{}@D]@n.\r\n", char_get_limb_condition(ch, (4) - 1), "%", "%");
    } else if (char_get_limb_condition(ch, (4) - 1) < 100 && char_get_limb_condition(ch, (4) - 1) + healrate >= 100) {
      char_set_limb_condition(ch, (4) - 1, 100);
      send_to_char(g, ch, "Your left leg as fully recovered.\r\n");
    }

    if (!char_plr_flagged(ch, player_flag::bandaged) && recovered) {
      if (axion_dice(g, -10) > char_get_aff_abils_con(ch)) {
        char_set_real_abils_str(ch, char_get_real_abils_str(ch) - 1);
        char_set_real_abils_dex(ch, char_get_real_abils_dex(ch) - 1);
        char_set_real_abils_cha(ch, char_get_real_abils_cha(ch) - 1);
        send_to_char(g, ch, "@RYou lose 1 Strength, Agility, and Speed!\r\n");
        if (char_get_real_abils_str(ch) < 4) {
          char_set_real_abils_str(ch, 4);
        }
        if (char_get_real_abils_con(ch) < 4) {
          char_set_real_abils_con(ch, 4);
        }
        if (char_get_real_abils_dex(ch) < 4) {
          char_set_real_abils_dex(ch, 4);
        }
        if (char_get_real_abils_cha(ch) < 4) {
          char_set_real_abils_cha(ch, 4);
        }
        save_char(g, ch);
      }
    }
  }

  if (char_plr_flagged(ch, player_flag::bandaged) && recovered) {
    char_plr_set(ch, player_flag::bandaged, false);
    send_to_char(g, ch, "You remove your bandages.\r\n");
    return;
  }
}

static void point_update_characters(GameWorld *g)
{
  bool change = false;
  for (char_data *i : each_char(g)) {

    if (!char_is_npc(i) && char_get_in_room(i).has_value()) {
      if (room_flagged(g, char_get_in_room(i), room_flag::house)) {
        char_set_relax_count(i, char_get_relax_count(i) + (1));
      } else if (char_get_relax_count(i) >= 464) {
        char_set_relax_count(i, char_get_relax_count(i) - (4));
      } else if (char_get_relax_count(i) >= 232) {
        char_set_relax_count(i, char_get_relax_count(i) - (3));
      } else if (char_get_relax_count(i) > 0 && rand_number(g, 1, 3) == 3) {
        char_set_relax_count(i, char_get_relax_count(i) - (2));
      } else {
        char_set_relax_count(i, char_get_relax_count(i) - (1));
      }

      if (char_get_relax_count(i) < 0) {
        char_set_relax_count(i, 0);
      }
    }
    if (rand_number(g, 1, 2) == 2) {
      gain_condition(g, i, HUNGER, -1);
    }
    if (rand_number(g, 1, 2) == 2) {
      gain_condition(g, i, THIRST, -1);
    }
    if (rand_number(g, 1, 2) == 2) {
      gain_condition(g, i, DRUNK, -1);
    }
    if (char_is_npc(i)) {
      char_set_aggtimer(i, 0);
    }

    if (char_get_position(i) >= POS_STUNNED) {
      change = false;
      update_flags(g, i);
      if (!char_is_npc(i)) {
        if (!isFullVitals(i)) {
          change = true;
        }
      }

      if (char_plr_flagged(i, player_flag::auralight)) {
        if ((getCurKI(g, i)) > (mana_gain(g, i) + getPercentOfMaxKI(g, i, .05))) {
          send_to_char(g, i, "You send more energy into your aura to keep the light active.\r\n");
          decCurKI(g, i, mana_gain(g, i) + getPercentOfMaxKI(g, i, .05), 0);
        } else {
          send_to_char(g, i, "You don't have enough energy to keep the aura active.\r\n");
          act(g, "$n's aura slowly stops shining and fades.\r\n", true, i, nullptr, nullptr, act_to::room);
          char_plr_set(i, player_flag::auralight, false);
          room_set_light(g, char_get_in_room(i), room_get_light(g, char_get_in_room(i)) - 1);
        }
      }
      if (char_is_mutant(i) && (char_get_genome(i, 0) == 6 || char_get_genome(i, 1) == 6)) {
        mutant_limb_regen(g, i);
      }

      int x = (char_get_kaioken(i) * 5) + 5;

      if (char_get_sleeptime(i) > 0 && char_get_position(i) != POS_SLEEPING) {
        char_set_sleeptime(i, char_get_sleeptime(i) - (1));
      }
      if (char_get_sleeptime(i) < 8 && char_get_position(i) == POS_SLEEPING) {
        char_set_sleeptime(i, char_get_sleeptime(i) + (rand_number(g, 2, 4)));
        if (char_get_sleeptime(i) > 8) {
          char_set_sleeptime(i, 8);
        }
      }

      if (char_get_kaioken(i) > 0) {
        improve_skill(g, i, SKILL_KAIOKEN, -1);
        if ((char_get_skill(i, SKILL_KAIOKEN) < rand_number(g, 1, x) || (getCurST(g, i)) <= getMaxST(g, i) / 10))
          remove_kaioken(g, i, 2);
      }

      if (char_aff_flagged(i, aff_flag::burned)) {
        if (rand_number(g, 1, 5) >= 4) {
          send_to_char(g, i, "Your burns are healed now.\r\n");
          act(g, "$n@w's burns are now healed.@n", true, i, nullptr, nullptr, act_to::room);
          char_aff_set(i, aff_flag::burned, false);
        }
      }

      incCurHealth(g, i, hit_gain(g, i), true);
      incCurST(g, i, move_gain(g, i), true);
      incCurKI(g, i, mana_gain(g, i), true);

      if (!char_is_npc(i)) {
        heal_limb(g, i);
      }

      if (room_sect(g, char_get_in_room(i)) == SECT_WATER_NOSWIM && !char_get_carried_by(g, i) && !char_is_kanassan(i)) {
        if ((getCurST(g, i)) >= (getCurCarriedWeight(i))) {
          act(g, "@bYou swim in place.@n", true, i, nullptr, nullptr, act_to::actor);
          act(g, "@C$n@b swims in place.@n", true, i, nullptr, nullptr, act_to::room);
          decCurST(g, i, getCurCarriedWeight(i), 0);
        } else {
          decCurST(g, i, getCurCarriedWeight(i), 0);
          act(g, "@RYou are drowning!@n", true, i, nullptr, nullptr, act_to::actor);
          act(g, "@C$n@b gulps water as $e struggles to stay above the water line.@n", true, i, nullptr, nullptr, act_to::room);
          if (getCurPL(g, i) - ((getEffMaxPL(g, i)) / 3) <= 0) {
            act(g, "@rYou drown!@n", true, i, nullptr, nullptr, act_to::actor);
            act(g, "@R$n@r drowns!@n", true, i, nullptr, nullptr, act_to::room);
            die(g, i, nullptr);
          } else {
            decCurHealth(g, i, (getEffMaxPL(g, i)) / 3, 0);
          }
        }
      }
      if (!has_o2(i) && room_sunken(g, char_get_in_room(i)) && !room_flagged(g, char_get_in_room(i), room_flag::space)) {
        if (((getCurKI(g, i)) - mana_gain(g, i)) > getMaxKI(g, i) / 200) {
          send_to_char(g, i, "Your ki holds an atmosphere around you.\r\n");
          decCurKI(g, i, mana_gain(g, i) + getPercentOfMaxKI(g, i, .005), 0);
        } else {
          if ((getCurPL(g, i) - hit_gain(g, i)) > (getEffMaxPL(g, i)) * 0.05) {
            send_to_char(g, i, "You struggle trying to hold your breath!\r\n");
            decCurHealth(g, i, hit_gain(g, i) + getPercentOfMaxHealth(g, i, .05), 0);
          } else if (getCurPL(g, i) <= getEffMaxPL(g, i) / 20) {
            send_to_char(g, i, "You have drowned!\r\n");
            act(g, "@W$n@W drowns right in front of you.@n", false, i, nullptr, nullptr, act_to::room);
            die(g, i, nullptr);
          }
        }
      }
      if (!has_o2(i) && room_flagged(g, char_get_in_room(i), room_flag::space)) {
        if (((getCurKI(g, i)) - mana_gain(g, i)) > getMaxKI(g, i) * 0.005) {
          send_to_char(g, i, "Your ki holds an atmosphere around you.\r\n");
          decCurKI(g, i, mana_gain(g, i) + getPercentOfMaxKI(g, i, .005), 0);
        } else {
          if ((getCurPL(g, i) - hit_gain(g, i)) > (getEffMaxPL(g, i)) * 0.05) {
            send_to_char(g, i, "You struggle trying to hold your breath!\r\n");
            decCurHealth(g, i, hit_gain(g, i) + getPercentOfMaxHealth(g, i, .05), 0);
          } else if (getCurPL(g, i) <= getEffMaxPL(g, i) / 20) {
            send_to_char(g, i, "You have drowned!\r\n");
            decCurHealthPercent(g, i, 1, 1);
            act(g, "@W$n@W drowns right in front of you.@n", false, i, nullptr, nullptr, act_to::room);
            die(g, i, nullptr);
          }
        }
      }
      if (!char_aff_flagged(i, aff_flag::flying) && room_get_geffect(g, char_get_in_room(i)) == 6 && !char_mob_flagged(i, mob_flag::nokill) && !char_is_demon(i)) {
        act(g, "@rYour legs are burned by the lava!@n", true, i, nullptr, nullptr, act_to::actor);
        act(g, "@R$n@r's legs are burned by the lava!@n", true, i, nullptr, nullptr, act_to::room);
        if (char_is_npc(i) && char_is_humanoid(i) && rand_number(g, 1, 2) == 2) {
          do_fly(g, i, "", 0, 0);
        }
        decCurHealthPercent(g, i, .05, 0);
        if (getCurPL(g, i) < 0) {
          act(g, "@rYou have burned to death!@n", true, i, nullptr, nullptr, act_to::actor);
          act(g, "@R$n@r has burned to death!@n", true, i, nullptr, nullptr, act_to::room);
          die(g, i, nullptr);
        }
      }
      if (change && !char_aff_flagged(i, aff_flag::poison)) {
        if (char_plr_flagged(i, player_flag::healt) && char_get_sits(g, i) != nullptr) {
          send_to_char(g, i, "@wThe healing tank works wonders on your injuries.@n\r\n");
          obj_set_healcharge(char_get_sits(g, i), obj_get_healcharge(char_get_sits(g, i)) - (rand_number(g, 1, 2)));
          if (obj_get_healcharge(char_get_sits(g, i)) == 0) {
            send_to_char(g, i, "@wThe healing tank is now too low on energy to heal you.\r\n");
            act(g, "You step out of the now empty healing tank.", true, i, nullptr, nullptr, act_to::actor);
            act(g, "@C$n@w steps out of the now empty healing tank.@n", true, i, nullptr, nullptr, act_to::room);
            char_plr_set(i, player_flag::healt, false);
            obj_set_sitting(char_get_sits(g, i), nullptr);
            char_set_sits(i, nullptr);
          } else if (isFullVitals(i)) {
            send_to_char(g, i, "@wYou are fully recovered now.\r\n");
            act(g, "You step out of the now empty healing tank.", true, i, nullptr, nullptr, act_to::actor);
            act(g, "@C$n@w steps out of the now empty healing tank.@n", true, i, nullptr, nullptr, act_to::room);
            char_plr_set(i, player_flag::healt, false);
            obj_set_sitting(char_get_sits(g, i), nullptr);
            char_set_sits(i, nullptr);
          }
        } else if (char_plr_flagged(i, player_flag::healt) && char_get_sits(g, i) == nullptr) {
          char_plr_set(i, player_flag::healt, false);
        } else if (char_get_position(i) == POS_SLEEPING) {
          send_to_char(g, i, "@wYour sleep does you some good.@n\r\n");
          if (!char_is_android(i) && !char_get_fighting(g, i))
            restoreLF(i, false);
        } else if (char_get_position(i) == POS_RESTING) {
          send_to_char(g, i, "@wYou feel relaxed and better.@n\r\n");
          if (!isFullLF(i)) {
            if (!char_is_android(i) && !char_get_fighting(g, i) && char_get_suppression(i) <= 0 && getCurPL(g, i) != (getEffMaxPL(g, i))) {
              incCurLFPercent(g, i, .15, true);
              send_to_char(g, i, "@CYou feel more lively.@n\r\n");
            }
          }
        } else if (char_get_position(i) == POS_SITTING)
          send_to_char(g, i, "@wYou feel rested and better.@n\r\n");
        else
          send_to_char(g, i, "You feel slightly better.\r\n");
      }
      if (char_aff_flagged(i, aff_flag::poison)) {
        double cost = 0.0;
        if (char_get_aff_abils_con(i) >= 100) {
          cost = 0.01;
        } else if (char_get_aff_abils_con(i) >= 80) {
          cost = 0.02;
        } else if (char_get_aff_abils_con(i) >= 50) {
          cost = 0.03;
        } else if (char_get_aff_abils_con(i) >= 30) {
          cost = 0.04;
        } else if (char_get_aff_abils_con(i) >= 20) {
          cost = 0.05;
        } else {
          cost = 0.06;
        }
        if (getCurPL(g, i) - getEffMaxPL(g, i) * cost > 0) {
          send_to_char(g, i, "You puke as the poison burns through your blood.\r\n");
          act(g, "$n shivers and then pukes.", true, i, nullptr, nullptr, act_to::room);
          decCurHealth(g, i, getEffMaxPL(g, i) * cost, 0);
        } else {
          send_to_char(g, i, "The poison claims your life!\r\n");
          act(g, "$n pukes up blood and falls down dead!", true, i, nullptr, nullptr, act_to::room);
          if (char_get_poisonby(g, i)) {
            if (char_aff_flagged(char_get_poisonby(g, i), aff_flag::group)) {
              group_gain(g, char_get_poisonby(g, i), i);
            } else {
              solo_gain(g, char_get_poisonby(g, i), i);
            }
            die(g, i, char_get_poisonby(g, i));
          } else {
            die(g, i, nullptr);
          }
        }
      }
      if (char_get_position(i) <= POS_STUNNED)
        update_pos(g, i);
    } else if (char_get_position(i) == POS_INCAP) {
      continue;
    } else if (char_get_position(i) == POS_MORTALLYW) {
      continue;
    }
    if ((getCurKI(g, i)) >= getMaxKI(g, i) * 0.5 && char_get_charge(i) < getMaxKI(g, i) * 0.1 && char_get_preference(i) == PREFERENCE_KI && !char_plr_flagged(i, player_flag::auralight)) {
      char_set_charge(i, getMaxKI(g, i) * 0.1);
    }
    if (!char_is_npc(i)) {
      update_char_objects(g, i);
      if (char_get_admlevel(i) < CONFIG_IDLE_MAX_LEVEL)
        check_idling(g, i);
      else
        char_set_timer(i, char_get_timer(i) + 1);
    }
  }
}

static void point_update_objects(GameWorld *g)
{
  struct obj_data *vehicle = nullptr;

  /* objects */
  for (obj_data *j : each_obj(g)) {

    /* Let's get rid of dropped norent items. */
    if (obj_extra_flagged(j, extra_flag::norent) && obj_get_worn_by(j) == nullptr && obj_get_carried_by(j) == nullptr && auction_obj(g) != j && obj_get_vnum(g, j) != obj_vnum{7200}) {
      time_t diff = 0;

      diff = game_now(g) - obj_get_lload(j);
      if (diff > 240 && obj_get_lload(j) > 0) {
        mud_log("No rent object ({}) extracted from room ({:d})", obj_get_short_description(j), raw_or_none(obj_get_in_room(j)));
        extract_obj(g, j);
        continue;
      }
    }

    if (obj_get_type_flag(j) == ITEM_HATCH) {
      if ((vehicle = find_vehicle_by_vnum(g, obj_vnum{obj_get_value(j, VAL_HATCH_DEST)}))) {
        obj_set_value(j, 3, raw_or_none(obj_get_in_room(vehicle)));
      }
    }

    /* If this is a corpse */
    if (obj_is_corpse(j)) {
      /* timer count down */
      if (obj_get_timer(j) > 0)
        obj_set_timer(j, obj_get_timer(j) - 1);
      if (!obj_get_name(j).contains("android") && !obj_get_name(j).contains("Android") && !obj_extra_flagged(j, extra_flag::buried)) {
        if (obj_get_timer(j) == 5) {
          if ((obj_get_in_room(j).has_value()) && (room_get_people(g, obj_get_in_room(j)))) {
            act(g, "@DFlies start to gather around $p@D.@n", true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::actor);
            act(g, "@DFlies start to gather around $p@D.@n", true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::room);
          }
        }
        if (obj_get_timer(j) == 3) {
          if ((obj_get_in_room(j).has_value()) && (room_get_people(g, obj_get_in_room(j)))) {
            act(g, "@DA cloud of flies has formed over $p@D.@n", true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::actor);
            act(g, "@DA cloud of flies has formed over $p@D.@n", true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::room);
          }
        }
        if (obj_get_timer(j) == 2) {
          if ((obj_get_in_room(j).has_value()) && (room_get_people(g, obj_get_in_room(j)))) {
            act(g, "@DMaggots can be seen crawling all over $p@D.@n", true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::actor);
            act(g, "@DMaggots can be seen crawling all over $p@D.@n", true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::room);
          }
        }
        if (obj_get_timer(j) == 1) {
          if ((obj_get_in_room(j).has_value()) && (room_get_people(g, obj_get_in_room(j)))) {
            act(g, "@DMaggots have nearly stripped $p of all its flesh@D.@n", true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::actor);
            act(g, "@DMaggots have nearly stripped $p of all its flesh@D.@n", true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::room);
          }
        }
      }
      if (!obj_get_timer(j)) {

        if (obj_get_carried_by(j)) {
          if (!obj_get_name(j).contains("android")) {
            act(g, "$p decays in your hands.", false, obj_get_carried_by(j), j, nullptr, act_to::actor);
            if ((obj_get_in_room(j).has_value()) && (room_get_people(g, obj_get_in_room(j)))) {
              act(g, "A quivering horde of maggots consumes $p.",
                  true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::room);
              act(g, "A quivering horde of maggots consumes $p.",
                  true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::actor);
            }
          } else {
            act(g, "$p decays in your hands.", false, obj_get_carried_by(j), j, nullptr, act_to::actor);
            if ((obj_get_in_room(j).has_value()) && (room_get_people(g, obj_get_in_room(j)))) {
              act(g, "$p breaks down completely into a pile of junk.",
                  true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::room);
              act(g, "$p breaks down completely into a pile of junk.",
                  true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::actor);
            }
          }
        }
        for (obj_data *jj : obj_contents(g, j)) {
          obj_from_obj(g, jj);

          if (obj_get_in_obj(j))
            obj_to_obj(g, jj, obj_get_in_obj(j));
          else if (obj_get_carried_by(j))
            obj_to_room(g, jj, char_get_in_room(obj_get_carried_by(j)));
          else if (obj_get_in_room(j).has_value())
            obj_to_room(g, jj, obj_get_in_room(j));
          else
            core_dump();
        }
        extract_obj(g, j);
        continue;
      }
    }

    if (obj_get_vnum(g, j) == obj_vnum{65}) {
      if (obj_get_healcharge(j) < 20 && !obj_get_sitting(g, j)) {
        obj_set_healcharge(j, obj_get_healcharge(j) + (rand_number(g, 0, 1)));
      }
    }
    if (obj_get_type_flag(j) == ITEM_PORTAL) {
      if (obj_get_timer(j) > 0)
        obj_set_timer(j, obj_get_timer(j) - 1);

      if (obj_get_timer(j) == 0) {
        if (obj_get_in_room(j).has_value()) {
          act(g, "A glowing portal fades from existence.",
              true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::room);
          act(g, "A glowing portal fades from existence.",
              true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::actor);
        }
        extract_obj(g, j);
        continue;
      }
    } else if (obj_get_vnum(g, j) == obj_vnum{1306}) {
      if (obj_get_timer(j) > 0)
        obj_set_timer(j, obj_get_timer(j) - 1);

      if (obj_get_timer(j) == 0) {
        if (obj_get_in_room(j).has_value()) {
          act(g, "The $p@n settles to the ground and goes out.",
              true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::room);
          act(g, "A $p@n settles to the ground and goes out.",
              true, first_char(g, room_get_people(g, obj_get_in_room(j))), j, nullptr, act_to::actor);
        }
        extract_obj(g, j);
        continue;
      }
    } else if (obj_extra_flagged(j, extra_flag::ice)) {
      if (obj_get_vnum(g, j) == obj_vnum{79} && obj_get_in_room(j).has_value() && rand_number(g, 1, 2) == 2) {
        if (room_get_geffect(g, obj_get_in_room(j)) >= 1 && room_get_geffect(g, obj_get_in_room(j)) <= 5) {
          send_to_room(g, obj_get_in_room(j), "The heat from the lava melts a great deal of the glacial wall and the lava cools a bit in turn.\r\n");
          room_set_geffect(g, obj_get_in_room(j), room_get_geffect(g, obj_get_in_room(j)) - (1));
          if (obj_get_weight(j) - (5 + (obj_get_weight(j) * 0.025)) > 0) {
            obj_set_weight(j, obj_get_weight(j) - (5 + (obj_get_weight(j) * 0.025)));
          } else {
            send_to_room(g, obj_get_in_room(j), "The glacial wall blocking off the {} direction melts completely away.\r\n", dirs[obj_get_cost(j)]);
            extract_obj(g, j);
            continue;
          }
        } else if (obj_get_weight(j) - (5 + (obj_get_weight(j) * 0.025)) > 0) {
          obj_set_weight(j, obj_get_weight(j) - (5 + (obj_get_weight(j) * 0.025)));
          send_to_room(g, obj_get_in_room(j), "The glacial wall blocking off the {} direction melts some what.\r\n", dirs[obj_get_cost(j)]);
        } else {
          send_to_room(g, obj_get_in_room(j), "The glacial wall blocking off the {} direction melts completely away.\r\n", dirs[obj_get_cost(j)]);
          extract_obj(g, j);
          continue;
        }
      } else if (obj_get_vnum(g, j) != obj_vnum{79}) {
        if (obj_get_carried_by(j) && !obj_get_in_obj(j)) {
          int melt = 5 + (obj_get_weight(j) * 0.02);
          if (obj_get_weight(j) - (5 + (obj_get_weight(j) * 0.02)) > 0) {
            obj_set_weight(j, obj_get_weight(j) - (melt));
            send_to_char(g, obj_get_carried_by(j), "{} @wmelts a little.\r\n", obj_get_short_description(j));
            char_set_carry_weight(obj_get_carried_by(j), char_get_carry_weight(obj_get_carried_by(j)) - (melt));
          } else {
            send_to_char(g, obj_get_carried_by(j), "{} @wmelts completely away.\r\n", obj_get_short_description(j));
            extract_obj(g, j);
            continue;
          }
        } else if (obj_get_in_room(j).has_value()) {
          if (obj_get_weight(j) - (5 + (obj_get_weight(j) * 0.02)) > 0) {
            obj_set_weight(j, obj_get_weight(j) - (5 + (obj_get_weight(j) * 0.02)));
            send_to_room(g, obj_get_in_room(j), "{} @wmelts a little.\r\n", obj_get_short_description(j));
          } else {
            send_to_room(g, obj_get_in_room(j), "{} @wmelts completely away.\r\n", obj_get_short_description(j));
            extract_obj(g, j);
            continue;
          }
        }
      }
    }

    /* If the timer is set, count it down and at 0, try the trigger */
    /* note to .rej hand-patchers: make this last in your point-update() */
    else if (obj_get_timer(j) > 0) {
      obj_set_timer(j, obj_get_timer(j) - 1);
      if (!obj_get_timer(j)) {
        timer_otrigger(g, j); /* it can purge anything: the loop passes over whatever goes */
      }
    }
  }
}

void point_update(GameWorld *g)
{
  point_update_characters(g);
  point_update_objects(g);
}

void timed_dt(GameWorld *g, struct char_data *ch)
{

  if (ch == nullptr) {
    /* BY -WELCOR
      first make sure all rooms in the world have thier 'timed'
      value decreased if its not -1.
      */

    for (room_vnum rrnum : g->rooms.vnums())
      room_set_timed(g, rrnum, room_get_timed(g, rrnum) - ((room_get_timed(g, rrnum) != -1)));

    for (char_data *vict : each_char(g)) {
      if (char_is_npc(vict))
        continue;

      if (!char_get_in_room(vict))
        continue;

      if (!room_flagged(g, char_get_in_room(vict), room_flag::timed_dt))
        continue;

      timed_dt(g, vict);
    }
    return;
  }

  /*Called with a non-null ch. let's check the room. */

  /*if the room wasn't triggered (i.e timed wasn't set), just set it
    and return again.
  */

  if (room_get_timed(g, char_get_in_room(ch)) < 0) {
    room_set_timed(g, char_get_in_room(ch), rand_number(g, 2, 5));
    return;
  }

  /* We know ch is in a dt room with timed >= 0 - see if its the end.
   *
   */
  if (room_get_timed(g, char_get_in_room(ch)) == 0) {
    for (char_data *vict : room_people(g, char_get_in_room(ch))) {
      if (char_is_npc(vict))
        continue;
      if (char_get_admlevel(vict) >= ADMLVL_IMMORT)
        continue;

      /* Skip those alread dead people */
      /* extract char() jest sets the bit*/
      if (char_plr_flagged(vict, player_flag::notdeadyet))
        continue;

      log_death_trap(g, vict);
      death_cry(g, vict);
      extract_char(g, vict);
    }
  }
}
