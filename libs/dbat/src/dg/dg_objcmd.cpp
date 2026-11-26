/**************************************************************************
*  File: dg_objcmd.c                                                      *
*  Usage: contains the command_interpreter for objects,                   *
*         object commands.                                                *
*                                                                         *
*                                                                         *
*  $Author: galion/Mark A. Heilpern/egreen/Welcor $                       *
*  $Date: 2004/10/11 12:07:00$                                            *
*  $Revision: 1.0.14 $                                                    *
**************************************************************************/
#include <array>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>

#include "dbat/args.hpp"
#include "dbat/iterate.hpp"
#include "dbat/consts/maximums.hpp"
#include "dbat/screen.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/comm.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/handler.hpp"
#include "dbat/db.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/stringutils.hpp"
#include "dbat/extract.hpp"
#include "dbat/relocate.hpp"
#include "dbat/act.wizard.hpp"
#include "dbat/game_world.hpp"

/*
 * Local functions
 */
#define OCMD(name) \
  void(name)(GameWorld * g, obj_data * obj, std::string_view argument, int cmd, int subcmd)

static void obj_log(GameWorld *g, obj_data *obj, std::string_view text);
template <class... Args>
  requires(sizeof...(Args) > 0)
static void obj_log(GameWorld *g, obj_data *obj, std::format_string<Args...> fmt, Args &&...args)
{
  obj_log(g, obj, str_format(fmt, std::forward<Args>(args)...));
}
static std::optional<room_vnum> find_obj_target_room(GameWorld *g, obj_data *obj, std::string_view rawroomstr);
static OCMD(do_oecho);
static OCMD(do_oforce);
static OCMD(do_ozoneecho);
static OCMD(do_osend);
static OCMD(do_orecho);
static OCMD(do_otimer);
static OCMD(do_otransform);
static OCMD(do_opurge);
static OCMD(do_dupe);
static OCMD(do_oteleport);
static OCMD(do_dgoload);
static OCMD(do_odamage);
static OCMD(do_oasound);
static OCMD(do_ogoto);
static OCMD(do_odoor);
static OCMD(do_osetval);
static OCMD(do_oat);

struct obj_command_info {
  std::string_view command{};
  void (*command_pointer)(GameWorld *g, obj_data *obj, std::string_view argument, int cmd, int subcmd){};
  int subcmd{};
};

/* do_osend */
constexpr int SCMD_OSEND       = 0;
constexpr int SCMD_OECHOAROUND = 1;

/* attaches object name and vnum to msg and sends it to script_log */
static void obj_log(GameWorld *g, obj_data *obj, std::string_view text)
{
  script_log(g, "Obj ({}, VNum {:d}):: {}", obj_get_short_description(obj), raw_or_none(obj_get_vnum(g, obj)), text);
}

/* returns the real room number that the object or object's carrier is in */
std::optional<room_vnum> obj_room(obj_data *obj)
{
  if (obj_get_in_room(obj).has_value())
    return obj_get_in_room(obj);
  else if (obj_get_carried_by(obj))
    return char_get_in_room(obj_get_carried_by(obj));
  else if (obj_get_worn_by(obj))
    return char_get_in_room(obj_get_worn_by(obj));
  else if (obj_get_in_obj(obj))
    return obj_room(obj_get_in_obj(obj));
  else
    return std::nullopt;
}

/* returns the real room number, or NOWHERE if not found or invalid */
static std::optional<room_vnum> find_obj_target_room(GameWorld *g, obj_data *obj, std::string_view rawroomstr)
{
  room_vnum tmp;
  std::optional<room_vnum> location;
  char_data *target_mob;
  obj_data *target_obj;
  std::string roomstr = take_arg(rawroomstr);

  if (roomstr.empty())
    return std::nullopt;

  if (isdigit(roomstr[0]) && roomstr.find('.') == std::string::npos) {
    tmp = room_vnum{parse_int(roomstr)};
    if (!room_of(g, location = tmp))
      return std::nullopt;
  }

  else if ((target_mob = get_char_by_obj(g, obj, roomstr)))
    location = char_get_in_room(target_mob);
  else if ((target_obj = get_obj_by_obj(g, obj, roomstr))) {
    if (obj_get_in_room(target_obj).has_value())
      location = obj_get_in_room(target_obj);
    else
      return std::nullopt;
  } else
    return std::nullopt;

  /* a room has been found.  Check for permission */
  if (room_flagged(g, location, room_flag::godroom) ||
#ifdef ROOM_IMPROOM
      room_flagged(g, location, ROOM_IMPROOM) ||
#endif
      room_flagged(g, location, room_flag::private_))
    return std::nullopt;

  return location;
}

/* Object commands */

static OCMD(do_oecho)
{
  std::optional<room_vnum> room;
  std::string_view text = skip_spaces(argument);

  if (text.empty())
    obj_log(g, obj, "oecho called with no args");

  else if (((room = obj_room(obj))).has_value()) {
    if (room_get_people(g, room)) {
      sub_write(g, text, first_char(g, room_get_people(g, room)), act_to::room);
      sub_write(g, text, first_char(g, room_get_people(g, room)), act_to::actor);
    }
  }

  else
    obj_log(g, obj, "oecho called by object in NOWHERE");
}

static OCMD(do_oforce)
{
  char_data *ch;
  std::optional<room_vnum> room;
  std::string_view line = argument; /* the command, as it is, spaces and all */
  std::string arg1      = take_arg(line);

  if (arg1.empty() || line.empty()) {
    obj_log(g, obj, "oforce called with too few args");
    return;
  }

  if (str_eq_nocase(arg1, "all")) {
    if (!((room = obj_room(obj))))
      obj_log(g, obj, "oforce called by object in NOWHERE");
    else {
      for (char_data *tch : room_people(g, room)) {
        if (valid_dg_target(g, tch, dg_gods::refuse)) {
          command_interpreter(g, tch, line);
        }
      }
    }
  }

  else {
    if ((ch = get_char_by_obj(g, obj, arg1))) {
      if (valid_dg_target(g, ch, dg_gods::refuse)) {
        command_interpreter(g, ch, line);
      }
    }

    else
      obj_log(g, obj, "oforce: no target found");
  }
}

static OCMD(do_ozoneecho)
{
  struct zone_data *zone;
  std::string_view msg    = argument;
  std::string room_number = take_word(msg);

  msg = skip_spaces(msg);
  if (room_number.empty() || msg.empty())
    obj_log(g, obj, "ozoneecho called with too few args");

  else if ((zone = find_zone_by_thing(g, parse_int(room_number))) == nullptr)
    obj_log(g, obj, "ozoneecho called for nonexistant zone");

  else
    send_to_zone(g, std::string(msg) + "\r\n", zone);
}

static OCMD(do_osend)
{
  char_data *ch;
  std::string_view msg = argument;
  std::string name     = take_word(msg);

  if (name.empty()) {
    obj_log(g, obj, "osend called with no args");
    return;
  }

  msg = skip_spaces(msg);
  if (msg.empty()) {
    obj_log(g, obj, "osend called without a message");
    return;
  }

  if ((ch = get_char_by_obj(g, obj, name))) {
    if (subcmd == SCMD_OSEND)
      sub_write(g, msg, ch, act_to::actor);
    else if (subcmd == SCMD_OECHOAROUND) {
      std::string text(msg);

      if (std::string_view who = char_get_name(ch); !who.empty()) /* empty for a mob with no short description */
        search_replace(text, who, "$n");
      act(g, text, true, ch, nullptr, nullptr, act_to::room);
    }
  }

  else
    obj_log(g, obj, "no target found for osend");
}

/* prints the message to everyone in the range of numbers */
/* prints the message to everyone in the range of numbers */
/* Thx to Jamie Nelson of 4D for this contribution */
static OCMD(do_orecho)
{
  std::string_view msg = argument;
  std::string start    = take_arg(msg);
  std::string finish   = take_arg(msg);

  msg = skip_spaces(msg);
  if (msg.empty() || start.empty() || finish.empty() || !is_number(start) || !is_number(finish))
    obj_log(g, obj, "orecho: too few args");
  else
    send_to_range(g, room_vnum{parse_int(start)}, room_vnum{parse_int(finish)}, "{}\r\n", msg);
}

/* set the object's timer value */
static OCMD(do_otimer)
{
  std::string arg;

  std::string_view rest = argument;
  arg                   = take_arg(rest);

  if (arg.empty())
    obj_log(g, obj, "otimer: missing argument");
  else if (!isdigit(arg[0]))
    obj_log(g, obj, "otimer: bad argument");
  else
    obj_set_timer(obj, parse_int(arg));
}

/* transform into a different object */
/* note: this shouldn't be used with containers unless both objects */
/* are containers! */
static OCMD(do_otransform)
{
  std::string arg;
  obj_data *o, tmpobj;
  struct char_data *wearer = nullptr;
  int pos                  = 0;

  std::string_view rest = argument;
  arg                   = take_arg(rest);

  if (arg.empty())
    obj_log(g, obj, "otransform: missing argument");
  else if (!isdigit(arg[0]))
    obj_log(g, obj, "otransform: bad argument");
  else {
    o = read_object(g, obj_vnum{parse_int(arg)});
    if (o == nullptr) {
      obj_log(g, obj, "otransform: bad object vnum");
      return;
    }

    if (obj_get_worn_by(obj)) {
      pos    = obj_get_worn_on(obj);
      wearer = obj_get_worn_by(obj);
      unequip_char(g, obj_get_worn_by(obj), pos);
    }

    /* move new obj info over to old object and delete new obj */
    tmpobj = *o;
    obj_set_in_room(&tmpobj, obj_get_in_room(obj));
    obj_set_carried_by(&tmpobj, obj_get_carried_by(obj));
    obj_set_worn_by(&tmpobj, obj_get_worn_by(obj));
    obj_set_worn_on(&tmpobj, obj_get_worn_on(obj));
    obj_set_in_obj(&tmpobj, obj_get_in_obj(obj));
    *obj_contains_slot(&tmpobj) = obj_get_contains(obj);
    obj_set_id(&tmpobj, obj_get_id(obj));
    obj_set_proto_script(&tmpobj, obj_get_proto_script(obj));
    obj_set_script(&tmpobj, obj_get_script(obj));
    *obj = tmpobj;

    if (wearer) {
      equip_char(g, wearer, obj, pos);
    }

    extract_obj(g, o);
  }
}

static OCMD(do_dupe)
{

  obj_extra_set(obj, extra_flag::duplicate, true);
}

/* purge all objects an npcs in room, or specified object or mob */
static OCMD(do_opurge)
{
  std::string arg;
  char_data *ch;
  obj_data *o;
  std::optional<room_vnum> rm;

  std::string_view rest = argument;
  arg                   = take_arg(rest);

  if (arg.empty()) {
    /* purge all */
    if (((rm = obj_room(obj))).has_value()) {
      for (char_data *tch : room_people(g, rm)) {
        if (char_is_npc(tch))
          extract_char(g, tch);
      }

      for (obj_data *item : room_contents(g, rm)) {
        if (item != obj)
          extract_obj(g, item);
      }
    }

    return;
  } /* no arg */

  ch = get_char_by_obj(g, obj, arg);
  if (!ch) {
    o = get_obj_by_obj(g, obj, arg);
    if (o) {
      if (o == obj)
        g->dg_owner_purged = true;
      extract_obj(g, o);
    } else
      obj_log(g, obj, "opurge: bad argument");

    return;
  }

  if (!char_is_npc(ch)) {
    obj_log(g, obj, "opurge: purging a PC");
    return;
  }

  extract_char(g, ch);
}

/* (ogoto) Written by Iovan -- 4/5/10 
   Allows objects to move into specific rooms
   on their own.                             */
static OCMD(do_ogoto)
{
  std::optional<room_vnum> target;
  std::string arg1;

  std::string_view rest = argument;
  arg1                  = take_arg(rest);

  if (arg1.empty()) {
    obj_log(g, obj, "ogoto called with too few args");
    return;
  }

  target = find_obj_target_room(g, obj, arg1);

  if (!target) {
    obj_log(g, obj, "ogoto target is an invalid room");
  } else if (!obj_get_in_room(obj)) {
    obj_log(g, obj, "ogoto tried to leave nowhere");
  } else {
    obj_from_room(g, obj);
    obj_to_room(g, obj, target);
  }
}

static OCMD(do_oteleport)
{
  char_data *ch;
  std::optional<room_vnum> target, rm;
  std::string arg1, arg2;

  std::string_view rest = argument;
  arg1                  = take_arg(rest);
  arg2                  = take_arg(rest);

  if (arg1.empty() || arg2.empty()) {
    obj_log(g, obj, "oteleport called with too few args");
    return;
  }

  target = find_obj_target_room(g, obj, arg2);

  if (!target)
    obj_log(g, obj, "oteleport target is an invalid room");

  else if (str_eq_nocase(arg1, "all")) {
    rm = obj_room(obj);
    if (target == rm)
      obj_log(g, obj, "oteleport target is itself");

    for (char_data *tch : room_people(g, rm)) {
      if (!valid_dg_target(g, tch, dg_gods::allow))
        continue;
      char_from_room(g, tch);
      char_to_room(g, tch, target);
      enter_wtrigger(g, room_of(g, char_get_in_room(tch)), tch, -1);
    }
  }

  else {
    if ((ch = get_char_by_obj(g, obj, arg1))) {
      if (valid_dg_target(g, ch, dg_gods::allow)) {
        char_from_room(g, ch);
        char_to_room(g, ch, target);
        enter_wtrigger(g, room_of(g, char_get_in_room(ch)), ch, -1);
      }
    }

    else
      obj_log(g, obj, "oteleport: no target found");
  }
}

static OCMD(do_dgoload)
{
  IDXTYPE number = 0;
  std::optional<room_vnum> room;
  char_data *mob;
  obj_data *object;
  char_data *tch;
  obj_data *cnt;
  int pos;
  std::string_view target = argument; /* what follows the type and number, as it is */
  std::string type        = take_arg(target);
  std::string vnum        = take_arg(target);

  if (type.empty() || vnum.empty() || !is_number(vnum) || ((number = parse_int(vnum)) < 0)) {
    obj_log(g, obj, "oload: bad syntax");
    return;
  }

  if (!((room = obj_room(obj)))) {
    obj_log(g, obj, "oload: object in NOWHERE trying to load");
    return;
  }

  /* load mob to target room - Jamie Nelson, April 13 2004 */
  if (is_abbrev(type, "mob")) {
    std::optional<room_vnum> rnum;
    if (target.empty()) {
      rnum = room;
    } else {
      if (!isdigit((unsigned char)target[0]) || !room_of(g, rnum = room_vnum{parse_int(target)})) {
        obj_log(g, obj, "oload: room target vnum doesn't exist (loading mob vnum {:d} to room {})",
                number, target);
        return;
      }
    }
    if ((mob = read_mobile(g, mob_vnum{number})) == nullptr) {
      obj_log(g, obj, "oload: bad mob vnum");
      return;
    }
    char_to_room(g, mob, rnum);

    if (obj_get_script(obj)) { /* It _should_ have, but it might be detached. */
      std::string buf = str_format("{:c}{:d}", as_char(UID_CHAR), char_get_id(mob));
      add_var(obj_get_script(obj)->global_vars, "lastloaded", buf, 0);
    }

    load_mtrigger(g, mob);
  }

  else if (is_abbrev(type, "obj")) {
    if ((object = read_object(g, obj_vnum{number})) == nullptr) {
      obj_log(g, obj, "oload: bad object vnum");
      return;
    }

    if (obj_get_script(obj)) { /* It _should_ have, but it might be detached. */
      std::string buf = str_format("{:c}{:d}", as_char(UID_CHAR), obj_get_id(object));
      add_var(obj_get_script(obj)->global_vars, "lastloaded", buf, 0);
    }

    /* special handling to make objects able to load on a person/in a container/worn etc. */
    if (target.empty()) {
      add_unique_id(g, object);
      obj_to_room(g, object, room);
      load_otrigger(g, object);
      return;
    }
    std::string who   = take_arg(target);
    std::string where = take_arg(target);
    tch               = get_char_near_obj(g, obj, who);
    if (tch) {
      if (!where.empty() &&
          (pos = find_eq_pos_script(where)) >= 0 &&
          !char_get_equipment(tch, pos) &&
          can_wear_on_pos(object, pos)) {
        equip_char(g, tch, object, pos);
        load_otrigger(g, object);
        return;
      }
      obj_to_char(g, object, tch);
      load_otrigger(g, object);
      return;
    }
    cnt = get_obj_near_obj(g, obj, who);
    if (cnt && obj_get_type_flag(cnt) == ITEM_CONTAINER) {
      obj_to_obj(g, object, cnt);
      load_otrigger(g, object);
      return;
    }
    /* neither char nor container found - just dump it in room */
    add_unique_id(g, object);
    obj_to_room(g, object, room);
    load_otrigger(g, object);
    return;
  }

  else
    obj_log(g, obj, "oload: bad type");
}

static OCMD(do_odamage)
{
  std::string name, amount;
  int dam = 0;
  char_data *ch;

  std::string_view rest = argument;
  name                  = take_arg(rest);
  amount                = take_arg(rest);

  /* who cares if it's a number ? if not it'll just be 0 */
  if (name.empty() || amount.empty()) {
    obj_log(g, obj, "odamage: bad syntax");
    return;
  }

  dam = parse_int(amount);
  ch  = get_char_by_obj(g, obj, name);

  if (!ch) {
    obj_log(g, obj, "odamage: target not found");
    return;
  }
  script_damage(g, ch, dam);
}

static OCMD(do_oasound)
{
  std::optional<room_vnum> room;
  int door;
  std::string_view text = skip_spaces(argument);

  if (text.empty()) {
    obj_log(g, obj, "oasound called with no args");
    return;
  }

  if (!((room = obj_room(obj)))) {
    obj_log(g, obj, "oecho called by object in NOWHERE");
    return;
  }

  for (door = 0; door < NUM_OF_DIRS; door++) {
    const room_direction_data *exit = room_get_dir_option(g, room, door);
    if (exit != nullptr && exit->to_room.has_value() && exit->to_room != room && room_get_people(g, exit->to_room)) {
      sub_write(g, text, first_char(g, room_get_people(g, exit->to_room)), act_to::room);
      sub_write(g, text, first_char(g, room_get_people(g, exit->to_room)), act_to::actor);
    }
  }
}

static OCMD(do_odoor)
{
  room_data *rm;
  int dir, fd;
  std::string_view value = argument;
  std::string target     = take_arg(value);
  std::string direction  = take_arg(value);
  std::string field      = take_arg(value);

  value = skip_spaces(value);
  if (target.empty() || direction.empty() || field.empty()) {
    obj_log(g, obj, "odoor called with too few args");
    return;
  }

  if ((rm = get_room(g, target)) == nullptr) {
    obj_log(g, obj, "odoor: invalid target");
    return;
  }

  if ((dir = search_block(direction, dirs, false)) == -1) {
    obj_log(g, obj, "odoor: invalid direction");
    return;
  }

  if ((fd = search_block(field, dg_door_fields, false)) == -1) {
    obj_log(g, obj, "odoor: invalid field");
    return;
  }

  if (!dg_door_apply(g, rm, dir, fd, value))
    obj_log(g, obj, "odoor: invalid door target");
}

static OCMD(do_osetval)
{
  std::string arg1, arg2;
  int position, new_value;

  std::string_view rest = argument;
  arg1                  = take_arg(rest);
  arg2                  = take_arg(rest);
  if (arg1.empty() || arg2.empty() ||
      !is_number(arg1) || !is_number(arg2)) {
    obj_log(g, obj, "osetval: bad syntax");
    return;
  }

  position  = parse_int(arg1);
  new_value = parse_int(arg2);
  if (position >= 0 && position < NUM_OBJ_VAL_POSITIONS)
    obj_set_value(obj, position, new_value);
  else
    obj_log(g, obj, "osetval: position out of bounds!");
}

/* submitted by PurpleOnyx - tkhasi@shadowglen.com*/
static OCMD(do_oat)
{
  std::optional<room_vnum> loc = std::nullopt;
  struct char_data *ch;
  struct obj_data *object;
  std::string_view command = argument;
  std::string where        = take_word(command);

  if (where.empty()) {
    obj_log(g, obj, "oat called with no args");
    return;
  }

  command = skip_spaces(command);
  if (command.empty()) {
    obj_log(g, obj, "oat called without a command");
    return;
  }

  if (isdigit((unsigned char)where[0]))
    loc = room_vnum{parse_int(where)};
  else if ((ch = get_char_by_obj(g, obj, where)))
    loc = char_get_in_room(ch);

  if (!room_of(g, loc)) {
    obj_log(g, obj, "oat: location not found ({})", where);
    return;
  }

  if (!(object = read_object(g, obj_get_vnum(g, obj).value_or(obj_vnum{-1})))) /* none reads no object, as -1 did */
    return;

  add_unique_id(g, object);
  obj_to_room(g, object, loc);
  obj_command_interpreter(g, object, command);

  if (obj_get_in_room(object) == loc)
    extract_obj(g, object);
}

static const auto obj_cmd_info = std::to_array<obj_command_info>({
    {"RESERVED",     nullptr,       0               }, /* this must be first -- for specprocs */

    {"oasound ",     do_oasound,    0               },
    {"oat ",         do_oat,        0               },
    {"odoor ",       do_odoor,      0               },
    {"odupe ",       do_dupe,       0               },
    {"odamage ",     do_odamage,    0               },
    {"oecho ",       do_oecho,      0               },
    {"oechoaround ", do_osend,      SCMD_OECHOAROUND},
    {"oforce ",      do_oforce,     0               },
    {"ogoto ",       do_ogoto,      0               },
    {"oload ",       do_dgoload,    0               },
    {"opurge ",      do_opurge,     0               },
    {"orecho ",      do_orecho,     0               },
    {"osend ",       do_osend,      SCMD_OSEND      },
    {"osetval ",     do_osetval,    0               },
    {"oteleport ",   do_oteleport,  0               },
    {"otimer ",      do_otimer,     0               },
    {"otransform ",  do_otransform, 0               },
    {"ozoneecho ",   do_ozoneecho,  0               }, /* fix by Rumble */

});

/*
 *  This is the command interpreter used by objects, called by script_driver.
 */
void obj_command_interpreter(GameWorld *g, obj_data *obj, std::string_view argument)
{

  argument = skip_spaces(argument);

  /* just drop to next line for hitting CR */
  if (argument.empty())
    return;

  std::string_view line = argument;
  std::string arg       = take_word(line);

  /* find the command: the first whose name begins with the word */
  auto found = std::ranges::find_if(obj_cmd_info, [&](const auto &c) { return c.command.starts_with(arg); });
  if (found == std::end(obj_cmd_info))
    obj_log(g, obj, "Unknown object cmd: '{}'", argument);
  else
    found->command_pointer(g, obj, line, static_cast<int>(found - std::begin(obj_cmd_info)), found->subcmd);
}
