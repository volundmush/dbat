#include <cstdlib>
#include <cstring>

#include "dbat/iterate.hpp"
#include "dbat/rooms.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"

static bool room_is_valid(GameWorld *g, std::optional<room_vnum> rnum);

int num_pc_in_room(GameWorld *g, struct room_data *room)
{
  int i = 0;

  for (char_data *ch : room_people(g, room))
    if (!char_is_npc(ch))
      i++;

  return (i);
}

/* Is there a campfire in the room? */
int cook_element(GameWorld *g, std::optional<room_vnum> room)
{
  int found = false;

  for (obj_data *obj : room_contents(g, room)) {
    if (obj_get_type_flag(obj) == ITEM_CAMPFIRE) {
      found = 1;
    } else if (obj_get_vnum(g, obj) == obj_vnum{19093}) {
      found = 2;
    }
  }
  return (found);
}

/* Rules (unless overridden by room_flag::dark):
 *
 * Inside and City rooms are always lit.
 * Outside rooms are dark at sunset and night.  */
bool room_is_dark(GameWorld *g, std::optional<room_vnum> room)
{
  if (!room_is_valid(g, room)) {
    mud_log("room_is_dark: Invalid room {:d}.", raw_or_none(room));
    return (false);
  }

  if (room_of(g, room)->light)
    return (false);

  if (cook_element(g, room))
    return (false);

  if (room_flagged(g, room, room_flag::noinstant) && room_flagged(g, room, room_flag::dark)) {
    return (true);
  }
  if (room_flagged(g, room, room_flag::noinstant) && !room_flagged(g, room, room_flag::dark)) {
    return (false);
  }

  if (room_flagged(g, room, room_flag::dark))
    return (true);

  if (room_flagged(g, room, room_flag::indoors))
    return (false);

  if (room_sect(g, room) == SECT_INSIDE || room_sect(g, room) == SECT_CITY || room_sect(g, room) == SECT_IMPORTANT || room_sect(g, room) == SECT_SHOP)
    return (false);

  if (room_sect(g, room) == SECT_SPACE)
    return (false);

  if (g->weather_info.sunlight == SUN_SET)
    return (true);

  if (g->weather_info.sunlight == SUN_DARK)
    return (true);

  return (false);
}

/* Formerly macros in room_utils.hpp. */

int room_sect(GameWorld *g, std::optional<room_vnum> room)
{
  return (room_is_valid(g, room) ? room_of(g, (room))->sector_type : SECT_INSIDE);
}

bool room_sunken(GameWorld *g, std::optional<room_vnum> room)
{
  return (room_get_geffect(g, room) < 0 || room_sect(g, room) == SECT_UNDERWATER);
}

bool room_is_light(GameWorld *g, std::optional<room_vnum> room)
{
  return (!room_is_dark(g, room));
}

static bool room_is_valid(GameWorld *g, std::optional<room_vnum> rnum)
{
  return room_of(g, rnum) != nullptr;
}

spec_proc_func room_get_spec(GameWorld *g, std::optional<room_vnum> room)
{
  return (room_is_valid(g, room) ? room_of(g, (room))->func : nullptr);
}

bool room_planet_zenith(GameWorld *g, std::optional<room_vnum> room)
{
  return ((room >= room_vnum{3400} && room <= room_vnum{3599}) || (room >= room_vnum{62900} && room <= room_vnum{62999}) || (room == room_vnum{19600}));
}

bool room_flagged(GameWorld *g, std::optional<room_vnum> loc, room_flag flag)
{
  struct room_data *r = room_of(g, loc);
  return r && room_flagged(r, flag);
}

bool room_exit_flagged(const struct room_direction_data *ex, exit_flag flag)
{
  return ((ex)->exit_info.test((flag)));
}

/* Field accessors (formerly accessor macros). */

int room_get_dmg(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return r->dmg;
  return {};
}

void room_set_dmg(GameWorld *g, std::optional<room_vnum> room, int v)
{
  if (struct room_data *r = room_of(g, room))
    r->dmg = v;
}

int room_get_geffect(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return r->geffect;
  return {};
}

void room_set_geffect(GameWorld *g, std::optional<room_vnum> room, int v)
{
  if (struct room_data *r = room_of(g, room))
    r->geffect = v;
}

int room_get_gravity(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return r->gravity;
  return {};
}

void room_set_gravity(GameWorld *g, std::optional<room_vnum> room, int v)
{
  if (struct room_data *r = room_of(g, room))
    r->gravity = v;
}

flag_set<room_flag> *room_get_room_flags(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return &r->room_flags;
  return {};
}

struct room_direction_data *room_get_dir_option(GameWorld *g, std::optional<room_vnum> room, int i)
{
  if (struct room_data *r = room_of(g, room))
    return r->dir_option[i].get();
  return {};
}

void room_set_dir_option(GameWorld *g, std::optional<room_vnum> room, int i, struct room_direction_data *v)
{
  if (struct room_data *r = room_of(g, room))
    r->dir_option[i].adopt(v);
}

struct room_direction_data *room_get_dir_option(const struct room_data *room, int i)
{
  return room->dir_option[i].get();
}

void room_set_dir_option(struct room_data *room, int i, struct room_direction_data *v)
{
  room->dir_option[i].adopt(v);
}

std::string_view exit_keyword(const struct room_direction_data *exit)
{
  return exit->keyword;
}

std::string_view exit_description(const struct room_direction_data *exit)
{
  return exit->general_description;
}

/* Room flag setters and toggles, on the room or on its vnum. */

bool room_flagged(const struct room_data *room, room_flag flag)
{
  return room->room_flags.test(flag);
}

void room_set_flag(struct room_data *room, room_flag flag, bool on)
{
  room->room_flags.set(flag, on);
}

bool room_toggle_flag(struct room_data *room, room_flag flag)
{
  room->room_flags.toggle(flag);
  return room->room_flags.test(flag);
}

void room_set_flag(GameWorld *g, std::optional<room_vnum> room, room_flag flag, bool on)
{
  if (struct room_data *r = room_of(g, room))
    room_set_flag(r, flag, on);
}

std::optional<room_vnum> room_get_exit_to_room(GameWorld *g, std::optional<room_vnum> room, int dir)
{
  struct room_data *r = room_of(g, room);
  return r && r->dir_option[dir] ? r->dir_option[dir]->to_room : std::nullopt;
}

const id_list &room_get_contents(const struct room_data *room)
{
  return room->contents;
}

/* A room that doesn't exist has nothing in it. */
const id_list &room_get_contents(GameWorld *g, std::optional<room_vnum> room)
{
  static const id_list none;
  if (struct room_data *r = room_of(g, room))
    return r->contents;
  return none;
}

std::string_view room_get_description(const struct room_data *room)
{
  return room->description; /* empty for none, as the files have it */
}

void room_set_description(struct room_data *room, std::string_view v)
{
  room->description = v;
}

std::string_view room_get_description(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return room_get_description(r);
  return {}; /* no such room reads as no description */
}

void room_set_description(GameWorld *g, std::optional<room_vnum> room, std::string_view v)
{
  if (struct room_data *r = room_of(g, room))
    r->description = v;
}

int room_get_dmg(const struct room_data *room)
{
  return room->dmg;
}

const ex_desc_list &room_get_ex_description(const struct room_data *room)
{
  return room->ex_description;
}

const ex_desc_list &room_get_ex_description(GameWorld *g, std::optional<room_vnum> room)
{
  static const ex_desc_list none;
  if (struct room_data *r = room_of(g, room))
    return r->ex_description;
  return none;
}

spec_proc_func room_get_func(const struct room_data *room)
{
  return room->func;
}

void room_set_func(GameWorld *g, std::optional<room_vnum> room, spec_proc_func v)
{
  if (struct room_data *r = room_of(g, room))
    r->func = v;
}

int room_get_geffect(const struct room_data *room)
{
  return room->geffect;
}

int room_get_gravity(const struct room_data *room)
{
  return room->gravity;
}

int8_t room_get_light(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return r->light;
  return {};
}

void room_set_light(GameWorld *g, std::optional<room_vnum> room, int8_t v)
{
  if (struct room_data *r = room_of(g, room))
    r->light = v;
}

std::string_view room_get_name(const struct room_data *room)
{
  return room->name; /* empty for none, as the files have it */
}

void room_set_name(struct room_data *room, std::string_view v)
{
  room->name = v;
}

std::string_view room_get_name(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return room_get_name(r);
  return {}; /* no such room reads as no name */
}

void room_set_name(GameWorld *g, std::optional<room_vnum> room, std::string_view v)
{
  if (struct room_data *r = room_of(g, room))
    r->name = v;
}

room_vnum room_get_number(const struct room_data *room)
{
  return room->number;
}

void room_set_number(struct room_data *room, room_vnum v)
{
  room->number = v;
}

void room_set_number(GameWorld *g, std::optional<room_vnum> room, room_vnum v)
{
  if (struct room_data *r = room_of(g, room))
    r->number = v;
}

const id_list &room_get_people(const struct room_data *room)
{
  return room->people;
}

/* A room that doesn't exist has nothing in it. */
const id_list &room_get_people(GameWorld *g, std::optional<room_vnum> room)
{
  static const id_list none;
  if (struct room_data *r = room_of(g, room))
    return r->people;
  return none;
}

const std::vector<trig_vnum> &room_get_proto_script(const struct room_data *room)
{
  return room->proto_script;
}

std::vector<trig_vnum> &room_proto_script(struct room_data *room)
{
  return room->proto_script;
}

void room_set_proto_script(struct room_data *room, std::vector<trig_vnum> v)
{
  room->proto_script = std::move(v);
}

const std::vector<trig_vnum> &room_get_proto_script(GameWorld *g, std::optional<room_vnum> room)
{
  static const std::vector<trig_vnum> none;
  if (struct room_data *r = room_of(g, room))
    return r->proto_script;
  return none;
}

void room_set_proto_script(GameWorld *g, std::optional<room_vnum> room, std::vector<trig_vnum> v)
{
  if (struct room_data *r = room_of(g, room))
    r->proto_script = std::move(v);
}

flag_set<room_flag> &room_get_room_flags(struct room_data *room)
{
  return room->room_flags;
}

const flag_set<room_flag> &room_get_room_flags(const struct room_data *room)
{
  return room->room_flags;
}

struct script_data *room_get_script(const struct room_data *room)
{
  return room->script;
}

void room_set_script(struct room_data *room, struct script_data *v)
{
  room->script = v;
}

struct script_data *room_get_script(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return r->script;
  return {};
}

int room_get_sector_type(const struct room_data *room)
{
  return room->sector_type;
}

void room_set_sector_type(struct room_data *room, int v)
{
  room->sector_type = v;
}

void room_set_sector_type(GameWorld *g, std::optional<room_vnum> room, int v)
{
  if (struct room_data *r = room_of(g, room))
    r->sector_type = v;
}

int room_get_timed(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return r->timed;
  return {};
}

void room_set_timed(GameWorld *g, std::optional<room_vnum> room, int v)
{
  if (struct room_data *r = room_of(g, room))
    r->timed = v;
}

struct zone_data *room_get_zone(const struct room_data *room)
{
  return room->zone;
}

void room_set_zone(struct room_data *room, struct zone_data *v)
{
  room->zone = v;
}

struct zone_data *room_get_zone(GameWorld *g, std::optional<room_vnum> room)
{
  if (struct room_data *r = room_of(g, room))
    return r->zone;
  return {};
}

void room_set_zone(GameWorld *g, std::optional<room_vnum> room, struct zone_data *v)
{
  if (struct room_data *r = room_of(g, room))
    r->zone = v;
}

struct script_data **room_script_slot(struct room_data *room)
{
  return &room->script;
}

struct script_data **room_script_slot(GameWorld *g, std::optional<room_vnum> room)
{
  struct room_data *r = room_of(g, room);
  return r ? &r->script : nullptr;
}

ex_desc_list *room_ex_description_slot(struct room_data *room)
{
  return &room->ex_description;
}

std::string *room_description_slot(struct room_data *room)
{
  return &room->description;
}

id_list *room_contents_slot(GameWorld *g, std::optional<room_vnum> room)
{
  struct room_data *r = room_of(g, room);
  return r ? &r->contents : nullptr;
}

id_list *room_people_slot(GameWorld *g, std::optional<room_vnum> room)
{
  struct room_data *r = room_of(g, room);
  return r ? &r->people : nullptr;
}

struct room_data *room_of(GameWorld *g, std::optional<room_vnum> vnum)
{
  return vnum ? g->rooms.find(*vnum) : nullptr;
}
