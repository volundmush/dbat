/**************************************************************************
*  File: dg_wldcmd.c                                                      *
*  Usage: contains the command_interpreter for rooms,                     *
*         room commands.                                                  *
*                                                                         *
*                                                                         *
*  $Author: galion/Mark A. Heilpern/egreen/Welcor $                       *
*  $Date: 2004/10/11 12:07:00$                                            *
*  $Revision: 1.0.14 $                                                    *
**************************************************************************/
#include <array>
#include <cstdlib>

#include "dbat/args.hpp"
#include "dbat/iterate.hpp"
#include "dbat/utils.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/comm.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/handler.hpp"
#include "dbat/db.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"

/*
 * Local functions
 */

#define WCMD(name) \
  void(name)(GameWorld * g, room_data * room, std::string_view argument, int cmd, int subcmd)

static void wld_log(GameWorld *g, room_data *room, std::string_view text);
template <class... Args>
  requires(sizeof...(Args) > 0)
static void wld_log(GameWorld *g, room_data *room, std::format_string<Args...> fmt, Args &&...args)
{
  wld_log(g, room, str_format(fmt, std::forward<Args>(args)...));
}
static void act_to_room(GameWorld *g, std::string_view str, room_data *room);
static WCMD(do_wasound);
static WCMD(do_wecho);
static WCMD(do_wsend);
static WCMD(do_wzoneecho);
static WCMD(do_wrecho);
static WCMD(do_wdoor);
static WCMD(do_wteleport);
static WCMD(do_wforce);
static WCMD(do_wpurge);
static WCMD(do_wload);
static WCMD(do_wdamage);
static WCMD(do_wat);
static WCMD(do_weffect);

struct wld_command_info {
  std::string_view command{};
  void (*command_pointer)(GameWorld *g, room_data *room, std::string_view argument, int cmd, int subcmd){};
  int subcmd{};
};

/* do_wsend */
constexpr int SCMD_WSEND       = 0;
constexpr int SCMD_WECHOAROUND = 1;

/* attaches room vnum to msg and sends it to script_log */
static void wld_log(GameWorld *g, room_data *room, std::string_view text)
{
  script_log(g, "Room {:d} :: {}", room_get_number(room), text);
}

/* sends str to room */
static void act_to_room(GameWorld *g, std::string_view str, room_data *room)
{
  /* no one is in the room */
  if (!room_get_people(room))
    return;

  /*
     * since you can't use act(..., act_to::room) for an room, send it
     * act_to::room and act_to::actor for some char in the room.
     * (just dont use $n or you might get strange results)
     */
  std::string text(str);
  act(g, text, false, first_char(g, room_get_people(room)), nullptr, nullptr, act_to::room);
  act(g, text, false, first_char(g, room_get_people(room)), nullptr, nullptr, act_to::actor);
}

/* World commands */

/* changes gravity, light, or lava levels of a room. */
static WCMD(do_weffect)
{
  std::string arg, arg2;
  int num = 0;
  room_vnum nr;
  room_vnum target;

  std::string_view rest = argument;
  arg                   = take_arg(rest);
  arg2                  = take_arg(rest);

  if (arg.empty()) {
    wld_log(g, room, "weffect called without type argument");
    return;
  }

  if (arg2.empty()) {
    wld_log(g, room, "weffect called without setting argument");
    return;
  }

  num = parse_int(arg2);

  nr     = room_vnum{num};
  target = nr;

  if (str_eq_nocase(arg, "gravity")) { /* Set gravity */
    if (num < 0 || num > 10000) {
      wld_log(g, room, "weffect setting out of bounds, 0 - 10000 only.");
      return;
    }
    room_set_gravity(g, room_get_number(room), num);
  } else if (str_eq_nocase(arg, "light")) {
    if (!room_of(g, target)) {
      wld_log(g, room, "weffect target is NOWHERE.");
      return;
    }
    if (!room_flagged(g, target, room_flag::indoors)) {
      room_set_flag(g, target, room_flag::indoors, true);
    } else {
      room_set_flag(g, target, room_flag::indoors, false);
    }
  } else if (str_eq_nocase(arg, "lava")) {
    if (!room_of(g, target)) {
      wld_log(g, room, "weffect target is NOWHERE.");
      return;
    }
    if (room_get_geffect(g, target) != 0) {
      room_set_geffect(g, target, 5);
    } else {
      wld_log(g, room, "weffect target already has lava.");
      return;
    }
  }
}

/* prints the argument to all the rooms aroud the room */
static WCMD(do_wasound)
{
  int door;
  std::string_view text = skip_spaces(argument);

  if (text.empty()) {
    wld_log(g, room, "wasound called with no argument");
    return;
  }

  for (door = 0; door < NUM_OF_DIRS; door++) {
    struct room_direction_data *newexit;

    if ((newexit = room_get_dir_option(room, door)) && (newexit->to_room.has_value()) &&
        room != room_of(g, newexit->to_room))
      act_to_room(g, text, room_of(g, newexit->to_room));
  }
}

static WCMD(do_wecho)
{
  std::string_view text = skip_spaces(argument);

  if (text.empty())
    wld_log(g, room, "wecho called with no args");

  else
    act_to_room(g, text, room);
}

static WCMD(do_wsend)
{
  char_data *ch;
  std::string_view msg = argument;
  std::string name     = take_word(msg);

  if (name.empty()) {
    wld_log(g, room, "wsend called with no args");
    return;
  }

  msg = skip_spaces(msg);
  if (msg.empty()) {
    wld_log(g, room, "wsend called without a message");
    return;
  }

  if ((ch = get_char_by_room(g, room, name))) {
    if (subcmd == SCMD_WSEND)
      sub_write(g, msg, ch, act_to::actor);
    else if (subcmd == SCMD_WECHOAROUND)
      sub_write(g, msg, ch, act_to::room);
  }

  else
    wld_log(g, room, "no target found for wsend");
}

static WCMD(do_wzoneecho)
{
  struct zone_data *zone;
  std::string_view msg = argument;
  std::string room_num = take_word(msg);

  msg = skip_spaces(msg);
  if (room_num.empty() || msg.empty())
    wld_log(g, room, "wzoneecho called with too few args");

  else if ((zone = find_zone_by_thing(g, parse_int(room_num))) == nullptr)
    wld_log(g, room, "wzoneecho called for nonexistant zone");

  else
    send_to_zone(g, std::string(msg) + "\r\n", zone);
}

/* prints the message to everyone in the range of numbers */
/* prints the message to everyone in the range of numbers */
/* Thx to Jamie Nelson of 4D for this contribution */
static WCMD(do_wrecho)
{
  std::string_view msg = argument;
  std::string start    = take_arg(msg);
  std::string finish   = take_arg(msg);

  msg = skip_spaces(msg);
  if (msg.empty() || start.empty() || finish.empty() || !is_number(start) || !is_number(finish))
    wld_log(g, room, "wrecho: too few args");
  else
    send_to_range(g, room_vnum{parse_int(start)}, room_vnum{parse_int(finish)}, "{}\r\n", msg);
}

static WCMD(do_wdoor)
{
  room_data *rm;
  int dir, fd;
  std::string_view value = argument;
  std::string target     = take_arg(value);
  std::string direction  = take_arg(value);
  std::string field      = take_arg(value);

  value = skip_spaces(value);
  if (target.empty() || direction.empty() || field.empty()) {
    wld_log(g, room, "wdoor called with too few args");
    return;
  }
  if ((rm = get_room(g, target)) == nullptr) {
    wld_log(g, room, "wdoor: invalid target");
    return;
  }
  if (parse_int(direction) >= 0 && parse_int(direction) <= 11) {
    dir = parse_int(direction);
  } else {
    wld_log(g, room, "wdoor: invalid direction");
    return;
  }

  if ((fd = search_block(field, dg_door_fields, false)) == -1) {
    wld_log(g, room, "wdoor: invalid field");
    return;
  }

  if (!dg_door_apply(g, rm, dir, fd, value))
    wld_log(g, room, "wdoor: invalid door target");
}

static WCMD(do_wteleport)
{
  char_data *ch;
  room_vnum target, nr;
  std::string arg1, arg2;

  std::string_view rest = argument;
  arg1                  = take_arg(rest);
  arg2                  = take_arg(rest);

  if (arg1.empty() || arg2.empty()) {
    wld_log(g, room, "wteleport called with too few args");
    return;
  }

  nr     = room_vnum{parse_int(arg2)};
  target = nr;

  if (!room_of(g, target))
    wld_log(g, room, "wteleport target is an invalid room");

  else if (str_eq_nocase(arg1, "all")) {
    if (nr == room_get_number(room)) {
      wld_log(g, room, "wteleport all target is itself");
      return;
    }

    for (char_data *tch : room_people(g, room)) {
      if (!valid_dg_target(g, tch, dg_gods::allow))
        continue;
      char_from_room(g, tch);
      char_to_room(g, tch, target);
      enter_wtrigger(g, room_of(g, char_get_in_room(tch)), tch, -1);
    }
  }

  else {
    if ((ch = get_char_by_room(g, room, arg1))) {
      if (valid_dg_target(g, ch, dg_gods::allow)) {
        char_from_room(g, ch);
        char_to_room(g, ch, target);
        enter_wtrigger(g, room_of(g, char_get_in_room(ch)), ch, -1);
      }
    }

    else
      wld_log(g, room, "wteleport: no target found");
  }
}

static WCMD(do_wforce)
{
  char_data *ch;
  std::string_view line = argument; /* the command, as it is, spaces and all */
  std::string arg1      = take_arg(line);

  if (arg1.empty() || line.empty()) {
    wld_log(g, room, "wforce called with too few args");
    return;
  }

  if (str_eq_nocase(arg1, "all")) {
    for (char_data *tch : room_people(g, room)) {

      if (valid_dg_target(g, tch, dg_gods::refuse)) {
        command_interpreter(g, tch, line);
      }
    }
  }

  else {
    if ((ch = get_char_by_room(g, room, arg1))) {
      if (valid_dg_target(g, ch, dg_gods::refuse)) {
        command_interpreter(g, ch, line);
      }
    }

    else
      wld_log(g, room, "wforce: no target found");
  }
}

/* purge all objects an npcs in room, or specified object or mob */
static WCMD(do_wpurge)
{
  std::string arg;
  char_data *ch;
  obj_data *obj;

  std::string_view rest = argument;
  arg                   = take_arg(rest);

  if (arg.empty()) {
    /* purge all */
    for (char_data *tch : room_people(g, room)) {
      if (char_is_npc(tch))
        extract_char(g, tch);
    }

    for (obj_data *item : obj_list(g, room_get_contents(room))) {
      extract_obj(g, item);
    }

    return;
  }

  if (arg[0] == UID_CHAR)
    ch = get_char(g, arg);
  else
    ch = get_char_in_room(g, room, arg);

  if (!ch) {
    if (arg[0] == UID_CHAR)
      obj = get_obj(g, arg);
    else
      obj = get_obj_in_room(g, room, arg);

    if (obj) {
      extract_obj(g, obj);
    } else
      wld_log(g, room, "wpurge: bad argument");

    return;
  }

  if (!char_is_npc(ch)) {
    wld_log(g, room, "wpurge: purging a PC");
    return;
  }

  extract_char(g, ch);
}

/* loads a mobile or object into the room */
static WCMD(do_wload)
{
  IDXTYPE number = 0;
  char_data *mob;
  obj_data *object;
  char_data *tch;
  obj_data *cnt;
  int pos;
  std::string_view target = argument; /* what follows the type and number, as it is */
  std::string type        = take_arg(target);
  std::string vnum        = take_arg(target);

  if (type.empty() || vnum.empty() || !is_number(vnum) || ((number = parse_int(vnum)) < 0)) {
    wld_log(g, room, "wload: bad syntax");
    return;
  }

  /* load mob to target room - Jamie Nelson, April 13 2004 */
  if (is_abbrev(type, "mob")) {
    room_vnum rnum;
    if (target.empty()) {
      rnum = room_get_number(room);
    } else {
      if (!isdigit((unsigned char)target[0]) || !room_of(g, rnum = room_vnum{parse_int(target)})) {
        wld_log(g, room, "wload: room target vnum doesn't exist (loading mob vnum {:d} to room {})", number, target);
        return;
      }
    }
    if ((mob = read_mobile(g, mob_vnum{number})) == nullptr) {
      wld_log(g, room, "mload: bad mob vnum");
      return;
    }
    char_to_room(g, mob, rnum);
    if (room_get_script(room)) { /* It _should_ have, but it might be detached. */
      std::string buf = str_format("{:c}{:d}", as_char(UID_CHAR), char_get_id(mob));
      add_var(room_get_script(room)->global_vars, "lastloaded", buf, 0);
    }
    load_mtrigger(g, mob);
  }

  else if (is_abbrev(type, "obj")) {
    if ((object = read_object(g, obj_vnum{number})) == nullptr) {
      wld_log(g, room, "wload: bad object vnum");
      return;
    }
    /* special handling to make objects able to load on a person/in a container/worn etc. */
    if (target.empty()) {
      add_unique_id(g, object);
      obj_to_room(g, object, room_get_number(room));
      if (room_get_script(room)) { /* It _should_ have, but it might be detached. */
        std::string buf = str_format("{:c}{:d}", as_char(UID_CHAR), obj_get_id(object));
        add_var(room_get_script(room)->global_vars, "lastloaded", buf, 0);
      }
      load_otrigger(g, object);
      return;
    }

    std::string who   = take_arg(target);
    std::string where = take_arg(target);
    tch               = get_char_in_room(g, room, who);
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
    cnt = get_obj_in_room(g, room, who);
    if (cnt && obj_get_type_flag(cnt) == ITEM_CONTAINER) {
      obj_to_obj(g, object, cnt);
      load_otrigger(g, object);
      return;
    }
    /* neither char nor container found - just dump it in room */
    add_unique_id(g, object);
    obj_to_room(g, object, room_get_number(room));
    load_otrigger(g, object);
    return;
  }

  else
    wld_log(g, room, "wload: bad type");
}

static WCMD(do_wdamage)
{
  std::string name, amount;
  int dam = 0;
  char_data *ch;

  std::string_view rest = argument;
  name                  = take_arg(rest);
  amount                = take_arg(rest);

  /* who cares if it's a number ? if not it'll just be 0 */
  if (name.empty() || amount.empty()) {
    wld_log(g, room, "wdamage: bad syntax");
    return;
  }

  dam = parse_int(amount);
  ch  = get_char_by_room(g, room, name);

  if (!ch) {
    wld_log(g, room, "wdamage: target not found");
    return;
  }

  script_damage(g, ch, dam);
}

static WCMD(do_wat)
{
  std::optional<room_vnum> loc = std::nullopt;
  struct char_data *ch;
  std::string_view command = argument;
  std::string where        = take_word(command);

  if (where.empty()) {
    wld_log(g, room, "wat called with no args");
    return;
  }

  command = skip_spaces(command);
  if (command.empty()) {
    wld_log(g, room, "wat called without a command");
    return;
  }

  if (isdigit((unsigned char)where[0])) {
    loc = room_vnum{parse_int(where)};
  } else if ((ch = get_char_by_room(g, room, where))) {
    loc = char_get_in_room(ch);
  }

  if (!room_of(g, loc)) {
    wld_log(g, room, "wat: location not found ({})", where);
    return;
  }

  wld_command_interpreter(g, room_of(g, loc), command);
}

static const auto wld_cmd_info = std::to_array<wld_command_info>({
    {"RESERVED",     nullptr,      0               }, /* this must be first -- for specprocs */

    {"wasound ",     do_wasound,   0               },
    {"wdoor ",       do_wdoor,     0               },
    {"wecho ",       do_wecho,     0               },
    {"wechoaround ", do_wsend,     SCMD_WECHOAROUND},
    {"wforce ",      do_wforce,    0               },
    {"wload ",       do_wload,     0               },
    {"wpurge ",      do_wpurge,    0               },
    {"wrecho ",      do_wrecho,    0               },
    {"wsend ",       do_wsend,     SCMD_WSEND      },
    {"wteleport ",   do_wteleport, 0               },
    {"wzoneecho ",   do_wzoneecho, 0               },
    {"wdamage ",     do_wdamage,   0               },
    {"wat ",         do_wat,       0               },
    {"weffect ",     do_weffect,   0               },
});

/*
 *  This is the command interpreter used by rooms, called by script_driver.
 */
void wld_command_interpreter(GameWorld *g, room_data *room, std::string_view argument)
{

  argument = skip_spaces(argument);

  /* just drop to next line for hitting CR */
  if (argument.empty())
    return;

  std::string_view line = argument;
  std::string arg       = take_word(line);

  /* find the command: the first whose name begins with the word */
  auto found = std::ranges::find_if(wld_cmd_info, [&](const auto &c) { return c.command.starts_with(arg); });
  if (found == std::end(wld_cmd_info))
    wld_log(g, room, "Unknown world cmd: '{}'", argument);
  else
    found->command_pointer(g, room, line, static_cast<int>(found - std::begin(wld_cmd_info)), found->subcmd);
}
