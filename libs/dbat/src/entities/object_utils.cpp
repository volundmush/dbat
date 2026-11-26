#include <algorithm>
#include <array>
#include <cstdlib>
#include <cstring>

#include "dbat/objects.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/utils.hpp"
#include "dbat/db.hpp"
#include "dbat/consts/maximums.hpp"
#include "dbat/consts/itemdata.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/game_world.hpp"

bool wearable_obj(struct obj_data *obj)
{
  bool pass = false;

  if (obj_wear_flagged(obj, wear_flag::finger))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::neck))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::body))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::head))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::legs))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::feet))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::hands))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::arms))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::shield))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::about))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::waist))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::wrist))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::wield))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::eye))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::pack))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::sh))
    pass = true;
  if (obj_wear_flagged(obj, wear_flag::ear))
    pass = true;

  if (pass)
    return true;
  else
    return false;
}

void randomize_eq(GameWorld *g, struct obj_data *obj)
{
  if (wearable_obj(obj) && !obj_extra_flagged(obj, extra_flag::norandom)) {
    int value = 0, slot = 0, roll = rand_number(g, 2, 12), slot1 = 1, slot2 = 1;
    int stat     = 0;
    bool strength = false, wisdom = false, intelligence = false, dexterity = false, speed = false, constitution = false;
    // Setting the strength stats
    int i;
    for (i = 0; i < 6; i++) {
      stat  = obj->affected[slot].location;
      value = obj->affected[slot].modifier;
      if (stat == 1) { /* Strength */
        if (roll == 12) {
          value += 3;
        } else if (roll >= 9) {
          value += 2;
        } else if (roll >= 6) {
          value += 1;
        } else if (roll == 3) {
          value -= 1;
        } else if (roll <= 2) {
          value -= 2;
        }
        if (obj->level >= 80) {
          if (value <= 0) {
            value = 1;
          }
        } else if (obj->level >= 60) {
          if (value < 0) {
            value = 0;
          }
        }
        if (value == 0) {
          obj->affected[slot].location = 0;
          obj->affected[slot].modifier = 0;
        } else {
          obj->affected[slot].modifier = value;
          strength                     = true;
        }
      } else if (stat == 2) { /* Agility */
        if (roll == 12) {
          value += 3;
        } else if (roll >= 9) {
          value += 2;
        } else if (roll >= 6) {
          value += 1;
        } else if (roll == 3) {
          value -= 1;
        } else if (roll <= 2) {
          value -= 2;
        }
        if (obj->level >= 80) {
          if (value <= 0) {
            value = 1;
          }
        } else if (obj->level >= 60) {
          if (value < 0) {
            value = 0;
          }
        }
        if (value == 0) {
          obj->affected[slot].location = 0;
          obj->affected[slot].modifier = 0;
        } else {
          obj->affected[slot].modifier = value;
          dexterity                    = true;
        }
      } else if (stat == 3) { /* Intelligence */
        if (roll == 12) {
          value += 3;
        } else if (roll >= 9) {
          value += 2;
        } else if (roll >= 6) {
          value += 1;
        } else if (roll == 3) {
          value -= 1;
        } else if (roll <= 2) {
          value -= 2;
        }
        if (obj->level >= 80) {
          if (value <= 0) {
            value = 1;
          }
        } else if (obj->level >= 60) {
          if (value < 0) {
            value = 0;
          }
        }
        if (value == 0) {
          obj->affected[slot].location = 0;
          obj->affected[slot].modifier = 0;
        } else {
          obj->affected[slot].modifier = value;
          intelligence                 = true;
        }
      } else if (stat == 4) { /* Wisdom */
        if (roll == 12) {
          value += 3;
        } else if (roll >= 9) {
          value += 2;
        } else if (roll >= 6) {
          value += 1;
        } else if (roll == 3) {
          value -= 1;
        } else if (roll <= 2) {
          value -= 2;
        }
        if (obj->level >= 80) {
          if (value <= 0) {
            value = 1;
          }
        } else if (obj->level >= 60) {
          if (value < 0) {
            value = 0;
          }
        }
        if (value == 0) {
          obj->affected[slot].location = 0;
          obj->affected[slot].modifier = 0;
        } else {
          obj->affected[slot].modifier = value;
          wisdom                       = true;
        }
      } else if (stat == 5) { /* Constitution */
        if (roll == 12) {
          value += 3;
        } else if (roll >= 9) {
          value += 2;
        } else if (roll >= 6) {
          value += 1;
        } else if (roll == 3) {
          value -= 1;
        } else if (roll <= 2) {
          value -= 2;
        }
        if (obj->level >= 80) {
          if (value <= 0) {
            value = 1;
          }
        } else if (obj->level >= 60) {
          if (value < 0) {
            value = 0;
          }
        }
        if (value == 0) {
          obj->affected[slot].location = 0;
          obj->affected[slot].modifier = 0;
        } else {
          obj->affected[slot].modifier = value;
          constitution                 = true;
        }
      } else if (stat == 6) { /* Speed */
        if (roll == 12) {
          value += 3;
        } else if (roll >= 9) {
          value += 2;
        } else if (roll >= 6) {
          value += 1;
        } else if (roll == 3) {
          value -= 1;
        } else if (roll <= 2) {
          value -= 2;
        }
        if (obj->level >= 80) {
          if (value <= 0) {
            value = 1;
          }
        } else if (obj->level >= 60) {
          if (value < 0) {
            value = 0;
          }
        }
        if (value == 0) {
          obj->affected[slot].location = 0;
          obj->affected[slot].modifier = 0;
        } else {
          obj->affected[slot].modifier = value;
          speed                        = true;
        }
      } else if (stat == 0) {
        switch (slot) {
          case 1:
            slot1 = 0;
            break;
          case 2:
            slot2 = 0;
            break;
          case 3:
            break;
          case 4:
            break;
          case 5:
            break;
          case 6:
            break;
        }
      }
      slot += 1;
      roll = rand_number(g, 2, 12);
    }

    if (slot1 == 0) {
      if (!strength && rand_number(g, 1, 6) == 1) {
        strength                  = true;
        obj->affected[0].location = 1;
        obj->affected[0].modifier = 1;
      } else if (!dexterity && rand_number(g, 1, 6) == 1) {
        dexterity                 = true;
        obj->affected[0].location = 2;
        obj->affected[0].modifier = 1;
      } else if (!intelligence && rand_number(g, 1, 6) == 1) {
        intelligence              = true;
        obj->affected[0].location = 3;
        obj->affected[0].modifier = 1;
      } else if (!wisdom && rand_number(g, 1, 6) == 1) {
        wisdom                    = true;
        obj->affected[0].location = 4;
        obj->affected[0].modifier = 1;
      } else if (!constitution && rand_number(g, 1, 6) == 1) {
        constitution              = true;
        obj->affected[0].location = 5;
        obj->affected[0].modifier = 1;
      } else if (!speed && rand_number(g, 1, 6) == 1) {
        speed                     = true;
        obj->affected[0].location = 6;
        obj->affected[0].modifier = 1;
      }
    }
    if (slot2 == 0 && roll >= 10) {
      if (!strength && rand_number(g, 1, 6) == 1) {
        obj->affected[1].location = 1;
        obj->affected[1].modifier = 1;
      } else if (!dexterity && rand_number(g, 1, 6) == 1) {
        obj->affected[1].location = 2;
        obj->affected[1].modifier = 1;
      } else if (!intelligence && rand_number(g, 1, 6) == 1) {
        obj->affected[1].location = 3;
        obj->affected[1].modifier = 1;
      } else if (!wisdom && rand_number(g, 1, 6) == 1) {
        obj->affected[1].location = 4;
        obj->affected[1].modifier = 1;
      } else if (!constitution && rand_number(g, 1, 6) == 1) {
        obj->affected[1].location = 5;
        obj->affected[1].modifier = 1;
      } else if (!speed && rand_number(g, 1, 6) == 1) {
        obj->affected[1].location = 6;
        obj->affected[1].modifier = 1;
      }
    }
    int dice = rand_number(g, 2, 12);
    if (dice >= 10) {
      obj_extra_set(obj, extra_flag::slot2, true);
    } else if (dice >= 7) {
      obj_extra_set(obj, extra_flag::slot1, true);
    }
  }
}

std::string_view money_desc(int amount)
{
  struct pile {
    int limit;
    std::string_view description;
  };
  static constexpr std::array<pile, 14> piles{{
      {1,     "a single zenni"               },
      {10,    "a tiny pile of zenni"         },
      {20,    "a handful of zenni"           },
      {75,    "a little pile of zenni"       },
      {150,   "a small pile of zenni"        },
      {250,   "a pile of zenni"              },
      {500,   "a big pile of zenni"          },
      {1000,  "a large heap of zenni"        },
      {5000,  "a huge mound of zenni"        },
      {10000, "an enormous mound of zenni"   },
      {15000, "a small mountain of zenni"    },
      {20000, "a mountain of zenni"          },
      {25000, "a huge mountain of zenni"     },
      {50000, "an enormous mountain of zenni"},
  }};

  if (amount <= 0) {
    mud_log("SYSERR: Try to create negative or 0 money ({:d}).", amount);
    return {}; /* every caller has checked amount > 0 already */
  }
  auto found = std::ranges::find_if(piles, [amount](const pile &p) { return amount <= p.limit; });
  return found == piles.end() ? "an absolutely colossal mountain of zenni" : found->description;
}

struct obj_data *create_money(GameWorld *g, int amount)
{
  struct obj_data *obj;
  extra_descr_data descr;
  std::string buf;

  if (amount <= 0) {
    mud_log("SYSERR: Try to create negative or 0 money. ({:d})", amount);
    return (nullptr);
  }
  obj = create_obj(g);

  if (amount == 1) {
    obj->name              = "zenni money";
    obj->short_description = "a single zenni";
    obj->description       = "One miserable zenni is lying here";
    descr.keyword          = "zenni money";
    descr.description      = "It's just one miserable little zenni.";
  } else {
    obj->name              = "zenni money";
    obj->short_description = money_desc(amount);
    buf                    = str_format("{} is lying here", money_desc(amount));
    obj->description = CAP(buf);

    descr.keyword = "zenni money";
    if (amount < 10)
      buf = str_format("There is {:d} zenni.", amount);
    else if (amount < 100)
      buf = str_format("There is about {:d} zenni.", 10 * (amount / 10));
    else if (amount < 1000)
      buf = str_format("It looks to be about {:d} zenni.", 100 * (amount / 100));
    else if (amount < 100000)
      buf = str_format("You guess there is, maybe, {:d} zenni.",
                       1000 * ((amount / 1000) + rand_number(g, 0, (amount / 1000))));
    else
      buf = "There are is LOT of zenni.";
    descr.description = buf;
  }

  obj->ex_description = {descr};

  obj_set_type_flag(obj, ITEM_MONEY);
  obj_set_value(obj, 7, MATERIAL_GOLD);
  obj_set_value(obj, VAL_ALL_MAXHEALTH, 100);
  obj_set_value(obj, VAL_ALL_HEALTH, 100);
  obj->wear_flags = {};
  obj_wear_set(obj, wear_flag::take, true);
  obj_set_value(obj, VAL_MONEY_SIZE, amount);
  obj_set_cost(obj, amount);
  obj->item_number = std::nullopt;

  return (obj);
}

bool is_better(struct obj_data *object, struct obj_data *object2)
{
  int value1 = 0, value2 = 0;

  switch (obj_get_type_flag(object)) {
    case ITEM_ARMOR:
      value1 = obj_get_value(object, VAL_ARMOR_APPLYAC);
      value2 = obj_get_value(object2, VAL_ARMOR_APPLYAC);
      break;
    case ITEM_WEAPON:
      value1 = (1 + obj_get_value(object, VAL_WEAPON_DAMSIZE)) * obj_get_value(object, VAL_WEAPON_DAMDICE);
      value2 = (1 + obj_get_value(object2, VAL_WEAPON_DAMSIZE)) * obj_get_value(object2, VAL_WEAPON_DAMDICE);
      break;
    default:
      break;
  }

  if (value1 > value2)
    return true;
  else
    return false;
}

static bool obj_is_valid(const struct obj_data *obj)
{
  return obj != nullptr;
}

std::optional<obj_vnum> obj_get_vnum(GameWorld *g, const struct obj_data *obj)
{
  if (!obj_is_valid(obj)) return std::nullopt;
  return obj->item_number; /* the prototype's vnum: a prototype goes only after every copy of it */
}

/* Formerly macros in object_utils.hpp. */

bool obj_aff_flagged(const struct obj_data *obj, aff_flag flag)
{
  return obj->bitvector.test(flag);
}

bool obj_val_flagged(const struct obj_data *obj, container_flag flag)
{
  return obj_container_flags(obj).test(flag);
}

flag_set<container_flag> obj_container_flags(const struct obj_data *obj)
{
  flag_set<container_flag> flags;
  flags.set_word(0, static_cast<bitvector_t>(obj_get_value(obj, VAL_CONTAINER_FLAGS)));
  return flags;
}

void obj_set_container_flags(struct obj_data *obj, const flag_set<container_flag> &flags)
{
  obj_set_value(obj, VAL_CONTAINER_FLAGS, static_cast<int>(flags.word(0)));
}

bool obj_extra_flagged(const struct obj_data *obj, extra_flag flag)
{
  return obj->extra_flags.test(flag);
}

static bool obj_valid_rnum(GameWorld *g, const struct obj_data *obj)
{
  return obj_proto_of(g, obj_get_item_number(obj)) != nullptr;
}

spec_proc_func obj_get_spec(GameWorld *g, const struct obj_data *obj)
{
  return (obj_valid_rnum(g, obj) ? obj_index_of(g, obj_get_item_number(obj))->func : nullptr);
}

bool obj_is_corpse(const struct obj_data *obj)
{
  return (obj_get_type_flag(obj) == ITEM_CONTAINER && obj_get_value((obj), VAL_CONTAINER_CORPSE) == 1);
}

bool obj_wear_flagged(const struct obj_data *obj, wear_flag part)
{
  return obj->wear_flags.test(part);
}

std::string_view obj_sana(const struct obj_data *obj)
{
  char first = first_char(obj->name);
  return first == '\0' || std::string_view("aeiouAEIOU").contains(first) ? "an" : "a"; /* quirk: "an" for no name, where
                                                                                            strchr() found its '\0' */
}

/* Field accessors (formerly accessor macros). */

int obj_get_level(const struct obj_data *obj)
{
  return obj->level;
}

void obj_set_level(struct obj_data *obj, int v)
{
  obj->level = v;
}

const flag_set<aff_flag> &obj_get_bitvector(const struct obj_data *obj)
{
  return obj->bitvector;
}

flag_set<aff_flag> &obj_get_bitvector(struct obj_data *obj)
{
  return obj->bitvector;
}

int8_t obj_get_type_flag(const struct obj_data *obj)
{
  return obj->type_flag;
}

void obj_set_type_flag(struct obj_data *obj, int8_t v)
{
  obj->type_flag = v;
}

int obj_get_cost(const struct obj_data *obj)
{
  return obj->cost;
}

void obj_set_cost(struct obj_data *obj, int v)
{
  obj->cost = v;
}

int obj_get_cost_per_day(const struct obj_data *obj)
{
  return obj->cost_per_day;
}

void obj_set_cost_per_day(struct obj_data *obj, int v)
{
  obj->cost_per_day = v;
}

const flag_set<extra_flag> &obj_get_extra_flags(const struct obj_data *obj)
{
  return obj->extra_flags;
}

flag_set<extra_flag> &obj_get_extra_flags(struct obj_data *obj)
{
  return obj->extra_flags;
}

const flag_set<wear_flag> &obj_get_wear_flags(const struct obj_data *obj)
{
  return obj->wear_flags;
}

flag_set<wear_flag> &obj_get_wear_flags(struct obj_data *obj)
{
  return obj->wear_flags;
}

int obj_get_value(const struct obj_data *obj, int i)
{
  return obj->value[i];
}

void obj_set_value(struct obj_data *obj, int i, int v)
{
  obj->value[i] = v;
}

int64_t obj_get_weight(const struct obj_data *obj)
{
  return obj->weight;
}

void obj_set_weight(struct obj_data *obj, int64_t v)
{
  obj->weight = v;
}

int obj_get_timer(const struct obj_data *obj)
{
  return obj->timer;
}

void obj_set_timer(struct obj_data *obj, int v)
{
  obj->timer = v;
}

struct char_data *obj_get_sitting(GameWorld *g, const struct obj_data *obj)
{
  return obj->sitting_uid ? char_by_id(g, obj->sitting_uid) : nullptr;
}

void obj_set_sitting(struct obj_data *obj, struct char_data *v)
{
  obj->sitting_uid = v ? char_get_id(v) : 0;
}

int obj_get_posttype(const struct obj_data *obj)
{
  return obj->posttype;
}

void obj_set_posttype(struct obj_data *obj, int v)
{
  obj->posttype = v;
}

struct obj_data *obj_get_posted_to(GameWorld *g, const struct obj_data *obj)
{
  return obj->posted_to_uid ? obj_by_id(g, obj->posted_to_uid) : nullptr;
}

void obj_set_posted_to(struct obj_data *obj, struct obj_data *v)
{
  obj->posted_to_uid = v ? obj_get_id(v) : 0;
}

struct obj_data *obj_get_fellow_wall(GameWorld *g, const struct obj_data *obj)
{
  return obj->fellow_wall_uid ? obj_by_id(g, obj->fellow_wall_uid) : nullptr;
}

void obj_set_fellow_wall(struct obj_data *obj, struct obj_data *v)
{
  obj->fellow_wall_uid = v ? obj_get_id(v) : 0;
}

int32_t obj_get_aucter(const struct obj_data *obj)
{
  return obj->aucter;
}

void obj_set_aucter(struct obj_data *obj, int32_t v)
{
  obj->aucter = v;
}

int32_t obj_get_curBidder(const struct obj_data *obj)
{
  return obj->curBidder;
}

void obj_set_curBidder(struct obj_data *obj, int32_t v)
{
  obj->curBidder = v;
}

std::string_view obj_get_auctname(const struct obj_data *obj)
{
  return obj->auctname;
}

void obj_set_auctname(struct obj_data *obj, std::string_view v)
{
  obj->auctname = v;
}

time_t obj_get_aucTime(const struct obj_data *obj)
{
  return obj->aucTime;
}

void obj_set_aucTime(struct obj_data *obj, time_t v)
{
  obj->aucTime = v;
}

int obj_get_bid(const struct obj_data *obj)
{
  return obj->bid;
}

void obj_set_bid(struct obj_data *obj, int v)
{
  obj->bid = v;
}

int obj_get_startbid(const struct obj_data *obj)
{
  return obj->startbid;
}

void obj_set_startbid(struct obj_data *obj, int v)
{
  obj->startbid = v;
}

int obj_get_foob(const struct obj_data *obj)
{
  return obj->foob;
}

void obj_set_foob(struct obj_data *obj, int v)
{
  obj->foob = v;
}

struct char_data *obj_get_target(GameWorld *g, const struct obj_data *obj)
{
  return obj->target_uid ? char_by_id(g, obj->target_uid) : nullptr;
}

void obj_set_target(struct obj_data *obj, struct char_data *v)
{
  obj->target_uid = v ? char_get_id(v) : 0;
}

int64_t obj_get_kicharge(const struct obj_data *obj)
{
  return obj->kicharge;
}

void obj_set_kicharge(struct obj_data *obj, int64_t v)
{
  obj->kicharge = v;
}

int obj_get_kitype(const struct obj_data *obj)
{
  return obj->kitype;
}

void obj_set_kitype(struct obj_data *obj, int v)
{
  obj->kitype = v;
}

struct char_data *obj_get_user(GameWorld *g, const struct obj_data *obj)
{
  return obj->user_uid ? char_by_id(g, obj->user_uid) : nullptr;
}

void obj_set_user(struct obj_data *obj, struct char_data *v)
{
  obj->user_uid = v ? char_get_id(v) : 0;
}

int obj_get_distance(const struct obj_data *obj)
{
  return obj->distance;
}

void obj_set_distance(struct obj_data *obj, int v)
{
  obj->distance = v;
}

int obj_get_scoutfreq(const struct obj_data *obj)
{
  return obj->scoutfreq;
}

void obj_set_scoutfreq(struct obj_data *obj, int v)
{
  obj->scoutfreq = v;
}

int obj_get_healcharge(const struct obj_data *obj)
{
  return obj->healcharge;
}

void obj_set_healcharge(struct obj_data *obj, int v)
{
  obj->healcharge = v;
}

time_t obj_get_lload(const struct obj_data *obj)
{
  return obj->lload;
}

void obj_set_lload(struct obj_data *obj, time_t v)
{
  obj->lload = v;
}

int obj_get_size(const struct obj_data *obj)
{
  return obj->size;
}

void obj_set_size(struct obj_data *obj, int v)
{
  obj->size = v;
}

std::optional<obj_vnum> obj_get_item_number(const struct obj_data *obj)
{
  return obj->item_number;
}

void obj_set_item_number(struct obj_data *obj, std::optional<obj_vnum> v)
{
  obj->item_number = v;
}

std::string_view obj_get_short_description(const struct obj_data *obj)
{
  return obj->short_description; /* empty for none, as the files have it */
}

std::optional<room_vnum> obj_get_room_loaded(const struct obj_data *obj)
{
  return obj->room_loaded;
}

void obj_set_room_loaded(struct obj_data *obj, std::optional<room_vnum> v)
{
  obj->room_loaded = v;
}

int32_t obj_get_id(const struct obj_data *obj)
{
  return obj->id;
}

void obj_set_id(struct obj_data *obj, int32_t v)
{
  obj->id = v;
}

std::optional<room_vnum> obj_get_in_room(const struct obj_data *obj)
{
  return obj->in_room;
}

void obj_set_in_room(struct obj_data *obj, std::optional<room_vnum> v)
{
  obj->in_room = v;
}

struct room_direction_data *obj_get_exit(GameWorld *g, const struct obj_data *obj, int door)
{
  return room_get_dir_option(g, obj_get_in_room(obj), door);
}

/* Flag setters and toggles. */

void obj_extra_set(struct obj_data *obj, extra_flag flag, bool on)
{
  obj->extra_flags.set(flag, on);
}

bool obj_extra_toggle(struct obj_data *obj, extra_flag flag)
{
  obj->extra_flags.toggle(flag);
  return obj->extra_flags.test(flag);
}

void obj_aff_set(struct obj_data *obj, aff_flag flag, bool on)
{
  obj->bitvector.set(flag, on);
}

bool obj_aff_toggle(struct obj_data *obj, aff_flag flag)
{
  obj->bitvector.toggle(flag);
  return obj->bitvector.test(flag);
}

void obj_wear_set(struct obj_data *obj, wear_flag flag, bool on)
{
  obj->wear_flags.set(flag, on);
}

bool obj_wear_toggle(struct obj_data *obj, wear_flag flag)
{
  obj->wear_flags.toggle(flag);
  return obj->wear_flags.test(flag);
}

id_list *obj_contains_slot(struct obj_data *obj)
{
  return &obj->contains;
}

ex_desc_list *obj_ex_description_slot(struct obj_data *obj)
{
  return &obj->ex_description;
}

struct script_data **obj_script_slot(struct obj_data *obj)
{
  return &obj->script;
}

std::string *obj_action_description_slot(struct obj_data *obj)
{
  return &obj->action_description;
}

struct obj_spellbook_spell *obj_make_sbinfo(struct obj_data *obj)
{
  if (!obj->sbinfo)
    obj->sbinfo.make();
  return obj->sbinfo->data();
}

std::string_view obj_get_action_description(const struct obj_data *obj)
{
  return obj->action_description; /* empty for none, as the files have it */
}

void obj_set_action_description(struct obj_data *obj, std::string_view v)
{
  obj->action_description = v;
}

std::span<obj_affected_type> obj_get_affected(struct obj_data *obj)
{
  return obj->affected;
}

struct char_data *obj_get_carried_by(const struct obj_data *obj)
{
  return obj->carried_by;
}

void obj_set_carried_by(struct obj_data *obj, struct char_data *v)
{
  obj->carried_by = v;
}

const id_list &obj_get_contains(const struct obj_data *obj)
{
  return obj->contains;
}

std::string_view obj_get_description(const struct obj_data *obj)
{
  return obj->description; /* empty for none, as the files have it */
}

void obj_set_description(struct obj_data *obj, std::string_view v)
{
  obj->description = v;
}

const ex_desc_list &obj_get_ex_description(const struct obj_data *obj)
{
  return obj->ex_description;
}

time_t obj_get_generation(const struct obj_data *obj)
{
  return obj->generation;
}

void obj_set_generation(struct obj_data *obj, time_t v)
{
  obj->generation = v;
}

struct obj_data *obj_get_in_obj(const struct obj_data *obj)
{
  return obj->in_obj;
}

void obj_set_in_obj(struct obj_data *obj, struct obj_data *v)
{
  obj->in_obj = v;
}

std::string_view obj_get_name(const struct obj_data *obj)
{
  return obj->name; /* empty for none, as the files have it */
}

void obj_set_name(struct obj_data *obj, std::string_view v)
{
  obj->name = v;
}

const std::vector<trig_vnum> &obj_get_proto_script(const struct obj_data *obj)
{
  return obj->proto_script;
}

std::vector<trig_vnum> &obj_proto_script(struct obj_data *obj)
{
  return obj->proto_script;
}

void obj_set_proto_script(struct obj_data *obj, std::vector<trig_vnum> v)
{
  obj->proto_script = std::move(v);
}

struct obj_spellbook_spell *obj_get_sbinfo(const struct obj_data *obj)
{
  return obj->sbinfo ? obj->sbinfo->data() : nullptr;
}

struct script_data *obj_get_script(const struct obj_data *obj)
{
  return obj->script;
}

void obj_set_script(struct obj_data *obj, struct script_data *v)
{
  obj->script = v;
}

void obj_set_short_description(struct obj_data *obj, std::string_view v)
{
  obj->short_description = v;
}

int64_t obj_get_unique_id(const struct obj_data *obj)
{
  return obj->unique_id;
}

void obj_set_unique_id(struct obj_data *obj, int64_t v)
{
  obj->unique_id = v;
}

struct char_data *obj_get_worn_by(const struct obj_data *obj)
{
  return obj->worn_by;
}

void obj_set_worn_by(struct obj_data *obj, struct char_data *v)
{
  obj->worn_by = v;
}

int16_t obj_get_worn_on(const struct obj_data *obj)
{
  return obj->worn_on;
}

void obj_set_worn_on(struct obj_data *obj, int16_t v)
{
  obj->worn_on = v;
}

struct obj_data *obj_proto_of(GameWorld *g, obj_vnum vnum)
{
  return g->obj_proto.find(vnum);
}

obj_index_data *obj_index_of(GameWorld *g, obj_vnum vnum)
{
  return g->obj_index.find(vnum);
}

struct obj_data *obj_proto_of(GameWorld *g, std::optional<obj_vnum> vnum)
{
  return vnum ? obj_proto_of(g, *vnum) : nullptr;
}

obj_index_data *obj_index_of(GameWorld *g, std::optional<obj_vnum> vnum)
{
  return vnum ? obj_index_of(g, *vnum) : nullptr;
}
