/* Scenes for test_techniques: see scene_kit.hpp. These are act.movement.cpp's. */
#include <array>
#include "scene_kit.hpp"
#include "scene_lang.hpp"

#include "dbat/act.movement.hpp"
#include "dbat/config.hpp"
#include "dbat/consts/exitflags.hpp"
#include "dbat/consts/zoneflags.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/zone_utils.hpp"

namespace {
  /* ... the way south, to room 300, a door of these flags (and the way back too), named so, opened by this key */
  struct room_direction_data *door_south(GameWorld *g, flag_set<exit_flag> flags, const char *keyword = "door", int key = -1, bool back = true)
  {
    struct room_direction_data *exit = room_get_dir_option(g, ARENA, SOUTH);
    exit->exit_info                  = flags;
    exit->keyword                    = keyword;
    set_vnum_or_none(exit->key, key);
    if (back) {
      auto *other    = new room_direction_data();
      other->to_room = ARENA;
      other->exit_info = flags;
      other->keyword = "gate";
      room_set_dir_option(g, room_vnum{300}, NORTH, other);
    }
    return exit;
  }

  /* ... a room this way, of its own, stocked if it isn't there */
  struct room_data *room_to(GameWorld *g, int dir, room_vnum to, int sect = -1)
  {
    room_stock(g, to);
    exit_to(g, dir, to);
    if (sect >= 0)
      room_set_sector_type(g, to, sect);
    return room_of(g, to);
  }

  void orbiting(GameWorld *g, struct char_data *att, room_vnum above, std::vector<int> landings)
  {
    for (int landing : landings)
      room_stock(g, room_vnum{landing});
    moved(g, att, above);
  }

  void asleep(struct char_data *ch) { char_set_position(ch, POS_SLEEPING); }

  void carrying(GameWorld *g, struct char_data *att, struct char_data *victim)
  {
    asleep(victim);
    char_set_carrying(g, att, victim);
    char_set_carried_by(g, victim, att);
  }

  void dragging(struct char_data *att, struct char_data *victim)
  {
    char_set_drag(att, victim);
    char_set_dragged(victim, att);
  }

  struct obj_data *thing_named(GameWorld *g, const char *name, int type, std::vector<std::pair<int, int>> values = {}, obj_vnum vnum = obj_vnum{70})
  {
    struct obj_data *obj = thing_here(g, name, type, values);
    if (vnum != obj_vnum{70})
      renumber(g, obj, vnum);
    return obj;
  }

  /* ... sitting on a seat of this type */
  struct obj_data *seated_on(GameWorld *g, struct char_data *ch, int type, int position = POS_SITTING, const char *name = "seat")
  {
    struct obj_data *seat = thing_named(g, name, type);
    char_set_sits(ch, seat);
    obj_set_sitting(seat, ch);
    char_set_position(ch, position);
    return seat;
  }

  void focused(struct char_data *ch, int focus = 50) { char_set_skills_base(ch, SKILL_FOCUS, focus); }

  void flying(struct char_data *ch, int altitude = 1)
  {
    char_aff_set(ch, aff_flag::flying, true);
    char_set_altitude(ch, altitude);
  }

  void picker(GameWorld *g, struct char_data *att, int skill = 100)
  {
    char_set_skills_base(att, SKILL_OPEN_LOCK, skill);
    carries_as(g, att, obj_vnum{18}, "kit");
  }

  /* ... carrying the key of this vnum */
  void keyed(GameWorld *g, struct char_data *att, obj_vnum key) { carries_as(g, att, key, "key"); }

  /* ... a ship of this vnum by the arena (in space if asked), with a hatch inside it in room 81, closed and locked
     as asked; att aboard by the hatch, or by the ship */
  void ship_at(GameWorld *g, struct char_data *att, obj_vnum vnum, bool aboard, bool in_space = false, bool closed = true, bool locked = false)
  {
    int flags = cont_value(container_flag::closeable) | (closed ? cont_value(container_flag::closed) : 0) | (locked ? cont_value(container_flag::locked) : 0);
    room_stock(g, room_vnum{81});
    struct obj_data *ship = thing_named(g, "ship", ITEM_VEHICLE, {{VAL_PORTAL_DEST, 81}, {VAL_CONTAINER_FLAGS, flags}, {VAL_KEY_KEYCODE, 1}}, vnum);
    struct obj_data *hatch = read_object(g, obj_vnum{70});
    obj_set_name(hatch, "hatch");
    obj_set_type_flag(hatch, ITEM_HATCH);
    obj_set_value(hatch, VAL_HATCH_DEST, vnum_raw(vnum));
    obj_set_value(hatch, VAL_HATCH_FLAGS, flags);
    obj_set_value(hatch, VAL_KEY_KEYCODE, 1);
    if (vnum_raw(vnum) > 19199) /* a ship's hatch is numbered as ships are */
      renumber(g, hatch, obj_vnum{vnum_raw(vnum) + 1});
    obj_to_room(g, hatch, room_vnum{81});
    if (in_space) {
      room_set_flag(g, ARENA, room_flag::space, true);
      (void)ship;
    }
    if (aboard)
      moved(g, att, room_vnum{81});
  }

  void limbs(struct char_data *ch, int ra, int la, int rl, int ll)
  {
    char_set_limb_condition(ch, 0, ra);
    char_set_limb_condition(ch, 1, la);
    char_set_limb_condition(ch, 2, rl);
    char_set_limb_condition(ch, 3, ll);
  }

} // namespace

/* The scenes themselves are in scenes/movement.scenes; these are the helpers they call. */
void scene_lang::register_movement(registry &r)
{
  r.bind<asleep>("asleep");
  r.bind<carrying>("carrying");
  r.bind<door_south>("door_south", "door", -1, true);
  r.bind<dragging>("dragging");
  r.bind<flying>("flying", 1);
  r.bind<focused>("focused", 50);
  r.bind<keyed>("keyed");
  r.bind<limbs>("limbs");
  r.bind<orbiting>("orbiting");
  r.bind<picker>("picker", 100);
  r.bind<room_to>("room_to", -1);
  r.bind<seated_on>("seated_on", POS_SITTING, "seat");
  r.bind<ship_at>("ship_at", false, true, false);
  r.bind<thing_named>("thing_named", value{}, obj_vnum{70});
}
