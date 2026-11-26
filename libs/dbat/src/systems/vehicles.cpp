/*************************************************************************
*  File: vehicles.c                                    Part of CircleMUD *
*  Usage: Vechicle related code						 *
*									 *
*  All rights reserved.  See license.doc for complete information.	 *
*									 *
*  Copyright (C) 1993, 94 by the Trustees of the Johns Hopkins University*
*  CircleMUD is based on DikuMUD, Copyright (C) 1990, 1991.              *
*  Vehicle.c written by Chris Jacobson <fear@athenet.net>		 *
*************************************************************************/
#include "dbat/args.hpp"
#include "dbat/iterate.hpp"
#include "dbat/vehicles.hpp"
#include "dbat/utils.hpp"
#include "dbat/comm.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/handler.hpp"
#include "dbat/db.hpp"
#include "dbat/class.hpp"
#include "dbat/races.hpp"
#include "dbat/act.informative.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"

static std::optional<room_vnum> ship_land_location(GameWorld *g, struct char_data *ch, struct obj_data *vehicle, std::string_view arg);
static void disp_ship_locations(GameWorld *g, struct char_data *ch, struct obj_data *vehicle);

/* This shows the player what locations the planet has to land at. */
static void disp_ship_locations(GameWorld *g, struct char_data *ch, struct obj_data *vehicle)
{
  if (obj_get_in_room(vehicle) == room_vnum{50}) { // Above Earth
    send_to_char(g, ch, "@D------------------[ @GEarth@D ]------------------@c\n");
    send_to_char(g, ch, "Nexus City, South Ocean, Nexus field, Cherry Blossom Mountain,\n");
    send_to_char(g, ch, "Sandy Desert, Northern Plains, Korin's Tower, Kami's Lookout,\n");
    send_to_char(g, ch, "Shadow Forest, Decrepit Area, West City, Hercule Beach, Satan City.\n");
    send_to_char(g, ch, "@D---------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{51}) { // Above Frigid
    send_to_char(g, ch, "@D------------------[ @CFrigid@D ]------------------@c\n");
    send_to_char(g, ch, "Ice Crown City, Ice Highway, Topica Snowfield, Glug's Volcano,\n");
    send_to_char(g, ch, "Platonic Sea, Slave City, Acturian Woods, Desolate Demesne,\n");
    send_to_char(g, ch, "Chateau Ishran, Wyrm Spine Mountain, Cloud Ruler Temple, Koltoan mine.\n");
    send_to_char(g, ch, "@D---------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{52}) { // Above Konack
    send_to_char(g, ch, "@D------------------[ @MKonack@D ]------------------@c\n");
    send_to_char(g, ch, "Great Oroist Temple, Elzthuan Forest, Mazori Farm, Dres,\n");
    send_to_char(g, ch, "Colvian Farm, St Alucia, Meridius Memorial, Desert of Illusion,\n");
    send_to_char(g, ch, "Plains of Confusion, Turlon Fair, Wetlands, Kerberos,\n");
    send_to_char(g, ch, "Shaeras Mansion, Slavinus Ravine, Furian Citadel.\n");
    send_to_char(g, ch, "@D---------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{53}) { // Above Vegeta
    send_to_char(g, ch, "@D------------------[ @YVegeta@D ]------------------@c\n");
    send_to_char(g, ch, "Vegetos City, Blood Dunes, Ancestral Mountains, Destopa Swamp,\n");
    send_to_char(g, ch, "Pride Forest, Pride tower, Ruby Cave.\n");
    send_to_char(g, ch, "@D---------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{198}) { // Above Cerria
    send_to_char(g, ch, "@D------------------[ @MCerria@D ]------------------@c\n");
    send_to_char(g, ch, "Cerria Colony, Fistarl Volcano, Crystalline Forest.\n");
    send_to_char(g, ch, "@D---------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{54}) { // Above Namek
    send_to_char(g, ch, "@D------------------[ @gNamek@D ]------------------@c\n");
    send_to_char(g, ch, "Senzu Village, Guru's House, Crystalline Cave, Elder Village,\n");
    send_to_char(g, ch, "Frieza's Ship, Kakureta Village.\n");
    send_to_char(g, ch, "@D---------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{55}) { // Above Aether
    send_to_char(g, ch, "@D------------------[ @BAether@D ]-----------------@c\n");
    send_to_char(g, ch, "Haven City, Serenity Lake, Kaiju Forest, Ortusian Temple,\n");
    send_to_char(g, ch, "Silent Glade.\n");
    send_to_char(g, ch, "@D--------------------------------------------@n\n");
    send_to_char(g, ch, "@D------------------[ @BAether@D ]-----------------@c\n");
    send_to_char(g, ch, "Haven City, Serenity Lake, Kaiju Forest, Ortusian Temple,\n");
    send_to_char(g, ch, "Silent Glade.\n");
    send_to_char(g, ch, "@D--------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{56}) { // Above Yardrat
    send_to_char(g, ch, "@D-----------------[ @mYardrat@D ]-----------------@c\n");
    send_to_char(g, ch, "Yardra City, Jade Forest, Jade Cliffs, Mount Valaria.\n");
    send_to_char(g, ch, "@D-------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{57}) { // Above Zennith
    send_to_char(g, ch, "@D-----------------[ @CZennith@D ]-----------------@c\n");
    send_to_char(g, ch, "Utatlan City, Zenith Jungle, Ancient Castle.\n");
    send_to_char(g, ch, "@D-------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{58}) { // Above Kanassa
    send_to_char(g, ch, "@D-----------------[ @CKanassa@D ]-----------------@c\n");
    send_to_char(g, ch, "Aquis City, Yunkai Pirate Base.\n");
    send_to_char(g, ch, "@D-------------------------------------------@n\n");
  } else if (obj_get_in_room(vehicle) == room_vnum{59}) { // Above Arlia
    send_to_char(g, ch, "@D------------------[ @MArlia@D ]------------------@c\n");
    send_to_char(g, ch, "Janacre, Arlian Wasteland, Arlia Mine, Kemabra Wastes.\n");
    send_to_char(g, ch, "@D---------------------------------------------@n\n");
  } else {
    send_to_char(g, ch, "You are not above a planet!\r\n");
  }
}

static std::optional<room_vnum> ship_land_location(GameWorld *g, struct char_data *ch, struct obj_data *vehicle, std::string_view arg)
{
  room_vnum landspot{50};
  if (obj_get_in_room(vehicle) == room_vnum{50}) { // Above Earth
    if (str_eq_nocase(arg, "Nexus City")) {
      landspot = room_vnum{300};
      landspot.value += rand_number(g, 0, 63);
      return (landspot);
    }
    if (str_eq_nocase(arg, "South Ocean")) {
      landspot = room_vnum{800};
      landspot.value += rand_number(g, 0, 99);
      return (landspot);
    }
    if (str_eq_nocase(arg, "Nexus Field")) {
      landspot = room_vnum{1150};
      landspot.value += rand_number(g, -16, 28);
      return (landspot);
    }
    if (str_eq_nocase(arg, "Cherry Blossom Mountain")) {
      landspot = room_vnum{1180};
      landspot.value += rand_number(g, 0, 19);
      return (landspot);
    }
    if (str_eq_nocase(arg, "Sandy Desert")) {
      landspot = room_vnum{1287};
      landspot.value += rand_number(g, 0, 64);
      return (landspot);
    }
    if (str_eq_nocase(arg, "Northern Plains")) {
      landspot = room_vnum{1428};
      landspot.value += rand_number(g, 0, 55);
      return (landspot);
    }
    if (str_eq_nocase(arg, "Korin's Tower")) {
      return (room_vnum{1456});
    }
    if (str_eq_nocase(arg, "Kami's Lookout")) {
      landspot = room_vnum{1506};
      landspot.value += rand_number(g, 0, 30);
      return (landspot);
    }
    if (str_eq_nocase(arg, "Shadow Forest")) {
      landspot = room_vnum{1600};
      landspot.value += rand_number(g, 0, 66);
      return (landspot);
    }
    if (str_eq_nocase(arg, "Decrepit Area")) {
      return (room_vnum{1710});
    }
    if (str_eq_nocase(arg, "West City")) {
      return (room_vnum{19510});
    }
    if (str_eq_nocase(arg, "Hercule Beach")) {
      landspot = room_vnum{2141};
      landspot.value += rand_number(g, 0, 53);
      return (landspot);
    }
    if (str_eq_nocase(arg, "Satan City")) {
      landspot = room_vnum{1150};
      landspot.value += rand_number(g, -16, 28);
      return (landspot);
      return (room_vnum{13020});
    }
    send_to_char(g, ch, "You don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{300});
  } else if (obj_get_in_room(vehicle) == room_vnum{51}) { // Above Frigid
    if (str_eq_nocase(arg, "Ice Crown City")) {
      return (room_vnum{4264});
    }
    if (str_eq_nocase(arg, "Ice Highway")) {
      return (room_vnum{4300});
    }
    if (str_eq_nocase(arg, "Topica Snowfield")) {
      return (room_vnum{4351});
    }
    if (str_eq_nocase(arg, "Glug's Volcano")) {
      return (room_vnum{4400});
    }
    if (str_eq_nocase(arg, "Platonic Sea")) {
      return (room_vnum{4600});
    }
    if (str_eq_nocase(arg, "Slave City")) {
      return (room_vnum{4800});
    }
    if (str_eq_nocase(arg, "Acturian Woods")) {
      return (room_vnum{5100});
    }
    if (str_eq_nocase(arg, "Desolate Demesne")) {
      return (room_vnum{5150});
    }
    if (str_eq_nocase(arg, "Chateau Ishran")) {
      return (room_vnum{5165});
    }
    if (str_eq_nocase(arg, "Wyrm Spine Mountain")) {
      return (room_vnum{5200});
    }
    if (str_eq_nocase(arg, "Cloud Ruler Temple")) {
      return (room_vnum{5500});
    }
    if (str_eq_nocase(arg, "Koltoan Mine")) {
      return (room_vnum{4944});
    }
    send_to_char(g, ch, "You don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{4264});
  } else if (obj_get_in_room(vehicle) == room_vnum{52}) { // Above Konack
    if (str_eq_nocase(arg, "Tiranoc City")) {
      return (room_vnum{8006});
    }
    if (str_eq_nocase(arg, "Great Oroist Temple")) {
      return (room_vnum{8300});
    }
    if (str_eq_nocase(arg, "Elzthuan Forest")) {
      return (room_vnum{8400});
    }
    if (str_eq_nocase(arg, "Mazori Farm")) {
      return (room_vnum{8447});
    }
    if (str_eq_nocase(arg, "Dres")) {
      return (room_vnum{8500});
    }
    if (str_eq_nocase(arg, "Colvian Farm")) {
      return (room_vnum{8600});
    }
    if (str_eq_nocase(arg, "St Alucia")) {
      return (room_vnum{8700});
    }
    if (str_eq_nocase(arg, "Meridius Memorial")) {
      return (room_vnum{8800});
    }
    if (str_eq_nocase(arg, "Desert of Illusion")) {
      return (room_vnum{8900});
    }
    if (str_eq_nocase(arg, "Plains of Confusion")) {
      return (room_vnum{8954});
    }
    if (str_eq_nocase(arg, "Turlon Fair")) {
      return (room_vnum{9200});
    }
    if (str_eq_nocase(arg, "Wetlands")) {
      return (room_vnum{9700});
    }
    if (str_eq_nocase(arg, "Kerberos")) {
      return (room_vnum{9855});
    }
    if (str_eq_nocase(arg, "Shaeras Mansion")) {
      return (room_vnum{9864});
    }
    if (str_eq_nocase(arg, "Slavinus Ravine")) {
      return (room_vnum{9900});
    }
    if (str_eq_nocase(arg, "Furian Citadel")) {
      return (room_vnum{9949});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{8006});
  } else if (obj_get_in_room(vehicle) == room_vnum{53}) { // Above Vegeta
    if (str_eq_nocase(arg, "Vegetos City")) {
      return (room_vnum{2226});
    }
    if (str_eq_nocase(arg, "Blood Dunes")) {
      return (room_vnum{2600});
    }
    if (str_eq_nocase(arg, "Ancestral Mountains")) {
      return (room_vnum{2616});
    }
    if (str_eq_nocase(arg, "Destopa Swamp")) {
      return (room_vnum{2709});
    }
    if (str_eq_nocase(arg, "Pride forest")) {
      return (room_vnum{2800});
    }
    if (str_eq_nocase(arg, "Pride Tower")) {
      return (room_vnum{2899});
    }
    if (str_eq_nocase(arg, "Ruby Cave")) {
      return (room_vnum{2615});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{2226});
  } else if (obj_get_in_room(vehicle) == room_vnum{54}) { // Above Namek
    if (str_eq_nocase(arg, "Senzu Village")) {
      return (room_vnum{11600});
    }
    if (str_eq_nocase(arg, "Guru's House")) {
      return (room_vnum{10182});
    }
    if (str_eq_nocase(arg, "Crystalline Cave")) {
      return (room_vnum{10474});
    }
    if (str_eq_nocase(arg, "Elder Village")) {
      return (room_vnum{13300});
    }
    if (str_eq_nocase(arg, "Frieza's Ship")) {
      return (room_vnum{10203});
    }
    if (str_eq_nocase(arg, "Kakureta Village")) {
      return (room_vnum{10922});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{11600});
  } else if (obj_get_in_room(vehicle) == room_vnum{55}) { // Above Aether
    if (str_eq_nocase(arg, "Haven City")) {
      return (room_vnum{12010});
    }
    if (str_eq_nocase(arg, "Serenity Lake")) {
      return (room_vnum{12103});
    }
    if (str_eq_nocase(arg, "Kaiju Forest")) {
      return (room_vnum{12300});
    }
    if (str_eq_nocase(arg, "Ortusian Temple")) {
      return (room_vnum{12400});
    }
    if (str_eq_nocase(arg, "Silent Glade")) {
      return (room_vnum{12480});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{12010});
  } else if (obj_get_in_room(vehicle) == room_vnum{56}) { // Above Yardrat
    if (str_eq_nocase(arg, "Yardra City")) {
      return (room_vnum{14008});
    }
    if (str_eq_nocase(arg, "Jade Forest")) {
      return (room_vnum{14100});
    }
    if (str_eq_nocase(arg, "Jade Cliffs")) {
      return (room_vnum{14200});
    }
    if (str_eq_nocase(arg, "Mount Valaria")) {
      return (room_vnum{14300});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{14008});
  } else if (obj_get_in_room(vehicle) == room_vnum{198}) { // Above Cerria
    if (str_eq_nocase(arg, "Cerria Colony")) {
      return (room_vnum{17531});
    }
    if (str_eq_nocase(arg, "Crystalline Forest")) {
      return (room_vnum{7950});
    }
    if (str_eq_nocase(arg, "Fistarl Volcano")) {
      return (room_vnum{17420});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{17531});
  } else if (obj_get_in_room(vehicle) == room_vnum{57}) { // Above Zennith
    if (str_eq_nocase(arg, "Utatlan City")) {
      return (room_vnum{3412});
    }
    if (str_eq_nocase(arg, "Zenith Jungle")) {
      return (room_vnum{3520});
    }
    if (str_eq_nocase(arg, "Ancient Castle")) {
      return (room_vnum{19600});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{3412});
  } else if (obj_get_in_room(vehicle) == room_vnum{58}) { // Above Kanassa
    if (str_eq_nocase(arg, "Aquis City")) {
      return (room_vnum{14904});
    }
    if (str_eq_nocase(arg, "Yunkai Pirate Base")) {
      return (room_vnum{15655});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{14904});
  } else if (obj_get_in_room(vehicle) == room_vnum{59}) { // Above Arlia
    if (str_eq_nocase(arg, "Janacre")) {
      return (room_vnum{16009});
    }
    if (str_eq_nocase(arg, "Arlian Wasteland")) {
      return (room_vnum{16544});
    }
    if (str_eq_nocase(arg, "Arlia Mine")) {
      return (room_vnum{16600});
    }
    if (str_eq_nocase(arg, "Kemabra Wastes")) {
      return (room_vnum{16816});
    }
    send_to_char(g, ch, "you don't know where that made up place is, but decided to land anyway.");
    return (room_vnum{16009});
  }
  send_to_char(g, ch, "You are not above a planet!\r\n");
  return std::nullopt;
}

struct obj_data *find_vehicle_by_vnum(GameWorld *g, obj_vnum vnum)
{

  for (obj_data *i : each_obj(g))
    if (obj_get_type_flag(i) == ITEM_VEHICLE && obj_get_in_room(i).has_value())
      if (obj_get_vnum(g, i) == vnum)
        return i;

  return nullptr;
}

/* Search the given list for an object type, and return a ptr to that obj*/
static struct obj_data *get_obj_in_list_type(GameWorld *g, int type, const id_list &list)
{

  for (obj_data *i : obj_list(g, list))
    if (obj_get_type_flag(i) == type)
      return i;

  return nullptr;
}

/* Search the player's room, inventory and equipment for a control */
struct obj_data *find_control(GameWorld *g, struct char_data *ch)
{
  struct obj_data *controls;
  int j;

  controls = get_obj_in_list_type(g, ITEM_CONTROL, room_get_contents(g, char_get_in_room(ch)));
  if (!controls)
    for (obj_data *item : char_inventory(g, ch)) {
      if (controls)
        break;
      if (char_can_see_obj(g, ch, item) && obj_get_type_flag(item) == ITEM_CONTROL)
        controls = item;
    }
  if (!controls)
    for (j = 0; j < NUM_WEARS && !controls; j++)
      if (char_get_equipment(ch, j) && char_can_see_obj(g, ch, char_get_equipment(ch, j)) &&
          obj_get_type_flag(char_get_equipment(ch, j)) == ITEM_CONTROL)
        controls = char_get_equipment(ch, j);
  return controls;
}

/* Drive our vehicle into another vehicle */
static void drive_into_vehicle(GameWorld *g, struct char_data *ch, struct obj_data *vehicle, std::string arg)
{
  struct obj_data *vehicle_in_out;
  std::optional<room_vnum> is_in, is_going_to;
  std::string buf;

  if (arg.empty()) {
    send_to_char(g, ch, "@wDrive into what?\r\n");
  } else if (!(vehicle_in_out = get_obj_in_list_vis(g, ch, arg, nullptr, room_get_contents(g, obj_get_in_room(vehicle))))) {
    send_to_char(g, ch, "@wNothing here by that name!\r\n");
  } else if (obj_get_type_flag(vehicle_in_out) != ITEM_VEHICLE) {
    send_to_char(g, ch, "@wThat's not a ship.\r\n");
  } else if (vehicle == vehicle_in_out) {
    send_to_char(g, ch, "@wMy, we are in a clever mood today, aren't we.\r\n");
  } else {
    is_going_to = room_vnum{obj_get_value(vehicle_in_out, 0)};
    if (!room_flagged(g, is_going_to, room_flag::vehicle)) {
      send_to_char(g, ch, "@wThat ship can't carry other ships.");
    } else {
      buf = str_format("{} @wenters {}.\n\r", obj_get_short_description(vehicle),
                       obj_get_short_description(vehicle_in_out));
      send_to_room(g, obj_get_in_room(vehicle), buf);

      obj_from_room(g, vehicle);
      obj_to_room(g, vehicle, is_going_to);
      is_in = obj_get_in_room(vehicle);
      if (char_get_desc(ch) != nullptr)
        act(g, "", true, ch, nullptr, nullptr, act_to::room);
      send_to_char(g, ch, "@wThe ship flies onward:\r\n");
      look_at_room(g, obj_get_in_room(vehicle), ch, 0);
      buf = str_format("{} @wenters.\r\n", obj_get_short_description(vehicle));
      send_to_room(g, is_in, buf);
    }
  }
}

/* Drive our vehicle out of another vehicle */
static void drive_outof_vehicle(GameWorld *g, struct char_data *ch, struct obj_data *vehicle)
{
  struct obj_data *hatch, *vehicle_in_out;
  std::string buf;

  if (!(hatch = get_obj_in_list_type(g, ITEM_HATCH, room_get_contents(g, obj_get_in_room(vehicle))))) {
    send_to_char(g, ch, "@wNowhere to pilot out of.\r\n");
  } else if (!(vehicle_in_out = find_vehicle_by_vnum(g, obj_vnum{obj_get_value(hatch, 0)}))) {
    send_to_char(g, ch, "@wYou can't pilot out anywhere!\r\n");
  } else {
    buf = str_format("{} @wexits {}.\r\n", obj_get_short_description(vehicle),
                     obj_get_short_description(vehicle_in_out));
    send_to_room(g, obj_get_in_room(vehicle), buf);

    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, obj_get_in_room(vehicle_in_out));

    if (char_get_desc(ch) != nullptr)
      act(g, "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.", true, ch, nullptr, nullptr, act_to::room);
    send_to_char(g, ch, "@wThe ship flies onward:\r\n");
    look_at_room(g, obj_get_in_room(vehicle), ch, 0);
    int door;
    for (door = 0; door < NUM_OF_DIRS; door++) {
      if (char_can_go(g, ch, door)) {
        send_to_room(g, room_get_dir_option(g, char_get_in_room(ch), door)->to_room, "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.\r\n");
      }
    }
    buf = str_format("{} @wflies out of {}.\r\n", obj_get_short_description(vehicle),
                     obj_get_short_description(vehicle_in_out));
    send_to_room(g, obj_get_in_room(vehicle), buf);
  }
}

/* Drive out vehicle in a certain direction */
void drive_in_direction(GameWorld *g, struct char_data *ch, struct obj_data *vehicle, int dir)
{
  std::string buf;

  if (!obj_get_exit(g, vehicle, dir) || !(obj_get_exit(g, vehicle, dir)->to_room)) {
    send_to_char(g, ch, "@wApparently {} doesn't exist there.\r\n", dirs[dir]);
  } else if (obj_get_exit(g, vehicle, dir)->exit_info.test(exit_flag::closed)) {
    /* But the door is closed */
    if (!exit_keyword(obj_get_exit(g, vehicle, dir)).empty())
      send_to_char(g, ch, "@wThe {} seems to be closed.\r\n", fname(exit_keyword(obj_get_exit(g, vehicle, dir))));
    else
      send_to_char(g, ch, "@wIt seems to be closed.\r\n");

  } else if (!room_flagged(g, obj_get_exit(g, vehicle, dir)->to_room, room_flag::vehicle) && !room_flagged(g, obj_get_exit(g, vehicle, dir)->to_room, room_flag::space)) {
    /* But the vehicle can't go that way*/
    send_to_char(g, ch, "@wThe ship can't fit there!\r\n");
  } else {
    /* But nothing!  Let's go that way! */
    std::optional<room_vnum> was_in, is_in;

    buf = str_format("{} @wflies {}.\n\r", obj_get_short_description(vehicle), dirs[dir]);
    send_to_room(g, obj_get_in_room(vehicle), buf);

    was_in = obj_get_in_room(vehicle);
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, room_get_dir_option(g, was_in, dir)->to_room);
    struct obj_data *controls;
    if ((controls = find_control(g, ch))) {
      if (obj_get_value(controls, 3) < 5) {
        obj_set_value(controls, 3, obj_get_value(controls, 3) + (1));
      } else {
        obj_set_value(controls, 3, 0);
        obj_set_value(controls, 2, obj_get_value(controls, 2) - (1));
        if (obj_get_value(controls, 2) < 0) {
          obj_set_value(controls, 2, 0);
        }
      }
    }

    for (obj_data *hatch : room_contents(g, room_vnum{obj_get_value(vehicle, 0)})) {
      if (obj_get_type_flag(hatch) == ITEM_HATCH) {
        obj_set_value(hatch, 3, raw_or_none(obj_get_in_room(vehicle)));
      }
    }

    is_in = obj_get_in_room(vehicle);

    if (char_get_desc(ch) != nullptr)
      act(g, "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.", true, ch, nullptr, nullptr, act_to::room);
    send_to_char(g, ch, "@wThe ship flies onward:\r\n");
    look_at_room(g, is_in, ch, 0);
    if (controls) {
      send_to_char(g, ch, "@RFUEL@D: {}{}@n\r\n", obj_get_value(controls, 2) >= 200 ? "@G" : obj_get_value(controls, 2) >= 100 ? "@Y"
                                                                                                                               : "@r",
                   add_commas(obj_get_value(controls, 2)));
    }
    int door;
    for (door = 0; door < NUM_OF_DIRS; door++) {
      if (char_can_go(g, ch, door)) {
        send_to_room(g, room_get_dir_option(g, char_get_in_room(ch), door)->to_room, "@wThe @De@Wn@wg@Di@wn@We@Ds@w of the ship @rr@Ro@ra@Rr@w as it moves.\r\n");
      }
    }
    buf = str_format("{} @wflies in from the {}.\r\n",
                     obj_get_short_description(vehicle), dirs[rev_dir[dir]]);

    send_to_room(g, is_in, buf);
  }
}

ACMD(do_warp)
{
  struct obj_data *vehicle, *controls;
  std::string arg;

  std::string_view rest = argument;
  arg                   = take_arg(rest);

  if (char_is_npc(ch))
    return;

  if (!char_has_arms(g, ch)) {
    send_to_char(g, ch, "You have no arms!\r\n");
    return;
  }
  if (!char_plr_flagged(ch, player_flag::piloting)) {
    send_to_char(g, ch, "@wYou need to be seated in the pilot's seat.\r\n[Enter: Pilot ready/unready]\r\n");
    return;
  }

  if (!(controls = find_control(g, ch))) {
    send_to_char(g, ch, "@wYou have nothing to control here!\r\n");
    return;
  }
  if (!(vehicle = find_vehicle_by_vnum(g, obj_vnum{obj_get_value(controls, 0)}))) {
    send_to_char(g, ch, "@wYou can't find anything to pilot.\r\n");
    return;
  }
  if (arg.empty()) {
    send_to_char(g, ch, "Syntax: shipwarp [ earth | vegeta | namek | konack | aether | frigid | buoy1 | buoy2 | buoy3 ]\r\n");
    return;
  }
  if (!str_eq_nocase(arg, "earth") && !str_eq_nocase(arg, "vegeta") && !str_eq_nocase(arg, "namek") && !str_eq_nocase(arg, "konack") && !str_eq_nocase(arg, "frigid") && !str_eq_nocase(arg, "aether") && !str_eq_nocase(arg, "buoy1") && !str_eq_nocase(arg, "buoy2") && !str_eq_nocase(arg, "buoy3")) {
    send_to_char(g, ch, "Syntax: shipwarp [ earth | vegeta | namek | konack | aether | frigid | buoy1 | buoy2 | buoy3 ]\r\n");
    return;
  }
  if (room_flagged(g, room_vnum{obj_get_in_room(vehicle) == room_vnum{0} ? 1 : 0}, room_flag::space)) { /* quirk: asks of room 1 or room 0, the negation of where the ship is */
    send_to_char(g, ch, "Your ship needs to be in space to utilize its Instant Travel Warp Accelerator.\r\n");
    return;
  }
  if (obj_get_vnum(g, vehicle) != obj_vnum{18400}) {
    send_to_char(g, ch, "Your ship is not outfitted with an Instant Travel Warp Accelerator.\r\n");
    return;
  }
  if (str_eq_nocase(arg, "earth")) {
    if (obj_get_in_room(vehicle) == room_vnum{40979} || obj_get_in_room(vehicle) == room_vnum{50}) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, room_vnum{40979});
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else if (str_eq_nocase(arg, "namek")) {
    if (obj_get_in_room(vehicle) == room_vnum{42880} || obj_get_in_room(vehicle) == room_vnum{54}) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, room_vnum{42880});
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else if (str_eq_nocase(arg, "frigid")) {
    if (obj_get_in_room(vehicle) == room_vnum{30889} || obj_get_in_room(vehicle) == room_vnum{51}) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, room_vnum{30889});
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else if (str_eq_nocase(arg, "konack")) {
    if (obj_get_in_room(vehicle) == room_vnum{27065} || obj_get_in_room(vehicle) == room_vnum{52}) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, room_vnum{27065});
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else if (str_eq_nocase(arg, "vegeta")) {
    if (obj_get_in_room(vehicle) == room_vnum{32365} || obj_get_in_room(vehicle) == room_vnum{53}) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, room_vnum{32365});
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else if (str_eq_nocase(arg, "aether")) {
    if (obj_get_in_room(vehicle) == room_vnum{41959} || obj_get_in_room(vehicle) == room_vnum{55}) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, room_vnum{41959});
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else if (str_eq_nocase(arg, "buoy1")) {
    if (char_get_radar1(ch) <= room_vnum{0}) {
      send_to_char(g, ch, "You have not launched that buoy!\r\n");
      return;
    }
    if (obj_get_in_room(vehicle) == char_get_radar1(ch)) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, char_get_radar1(ch));
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else if (str_eq_nocase(arg, "buoy2")) {
    if (char_get_radar2(ch) <= room_vnum{0}) {
      send_to_char(g, ch, "You have not launched that buoy!\r\n");
      return;
    }
    if (obj_get_in_room(vehicle) == char_get_radar2(ch)) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, char_get_radar2(ch));
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else if (str_eq_nocase(arg, "buoy3")) {
    if (char_get_radar3(ch) <= room_vnum{0}) {
      send_to_char(g, ch, "You have not launched that buoy!\r\n");
      return;
    }
    if (obj_get_in_room(vehicle) == char_get_radar3(ch)) {
      send_to_char(g, ch, "Your ship is already there!\r\n");
      return;
    }
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find your ship in a new location!@n", true, ch, nullptr, nullptr, act_to::actor);
    act(g, "@BA glow of blue light floods in through the window for an instant. You feel a strange shift as the light disappears and you find the ship in a new location!@n", true, ch, nullptr, nullptr, act_to::room);
    send_to_room(g, obj_get_in_room(vehicle), "{} @Bbegins to glow bright blue before disappearing in a flash of light!@n\r\n", obj_get_short_description(vehicle));
    obj_from_room(g, vehicle);
    obj_to_room(g, vehicle, char_get_radar3(ch));
    send_to_room(g, obj_get_in_room(vehicle), "@BSuddenly in a flash of blue light @n{} @B appears instantly!@n\r\n", obj_get_short_description(vehicle));
  } else {
    mud_log("ERROR: Ship Instant Warp Failure! Unknown argument!");
    send_to_char(g, ch, "ERROR\r\n");
    return;
  }
}

ACMD(do_drive)
{
  int dir; bool confirmed = false, count = false;
  struct obj_data *vehicle, *controls;
  std::string arg3;

  std::string_view rest = argument;
  arg3                  = take_arg(rest);

  if (!char_has_arms(g, ch)) {
    send_to_char(g, ch, "You have no arms!\r\n");
    return;
  }

  if (str_eq_nocase(arg3, "unready") && !char_is_npc(ch)) {
    if (!char_plr_flagged(ch, player_flag::piloting)) {
      send_to_char(g, ch, "You are already not flying the ship!\r\n");
      return;
    }
    if (char_plr_flagged(ch, player_flag::piloting)) {
      act(g, "@w$n stands up and stops piloting the ship.", true, ch, nullptr, nullptr, act_to::room);
      send_to_char(g, ch, "@wYou stand up from the pilot's seat.\r\n");
      char_set_position(ch, POS_STANDING);
      char_plr_set(ch, player_flag::piloting, false);
      return;
    }
  }
  if (str_eq_nocase(arg3, "ready") && !char_is_npc(ch)) {
    if (!(controls = find_control(g, ch))) {
      send_to_char(g, ch, "@wYou have nothing to control here!\r\n");
      return;
    }
    if (char_plr_flagged(ch, player_flag::piloting)) {
      send_to_char(g, ch, "@wYou are already piloting the ship, try [pilot unready].\r\n");
      return;
    }
    if (char_get_carrying(g, ch)) {
      send_to_char(g, ch, "@wYou are busy carrying someone.\r\n");
      return;
    }
    if (char_get_drag(g, ch)) {
      send_to_char(g, ch, "@wYou are busy dragging someone.\r\n");
      return;
    }
    for (descriptor_data *d : each_desc(g)) {
      if (!desc_is_playing(d)) {
        continue;
      }
      if (d->character == ch) {
        continue;
      }
      if (char_plr_flagged(d->character, player_flag::piloting) && char_get_in_room(d->character) == char_get_in_room(ch)) {
        send_to_char(g, ch, "@w{} is already piloting the ship!\r\n", char_get_name(d->character));
        count = true;
        return;
      }
    }
    if (!count) {
      confirmed = true;
    }
  }
  if (confirmed) {
    char_plr_set(ch, player_flag::piloting, true);
    act(g, "@w$n sits down and begins piloting the ship.", true, ch, nullptr, nullptr, act_to::room);
    char_set_position(ch, POS_SITTING);
    send_to_char(g, ch, "@wYou take a seat in the pilot's chair.\r\n");
    return;
  }
  if (!char_plr_flagged(ch, player_flag::piloting)) {
    send_to_char(g, ch, "@wYou need to be seated in the pilot's seat.\r\n[Enter: Pilot ready/unready]\r\n");
  } else if (char_get_position(ch) < POS_SLEEPING) {
    send_to_char(g, ch, "@wYou can't see anything but stars!\r\n");
  } else if (char_aff_flagged(ch, aff_flag::blind)) {
    send_to_char(g, ch, "@wYou can't see a damned thing, you're blind!\r\n");
  } else if (room_is_dark(g, char_get_in_room(ch)) && !char_can_see_in_dark(g, ch)) {
    send_to_char(g, ch, "@wIt is pitch black...\r\n");
  } else if (!(controls = find_control(g, ch))) {
    send_to_char(g, ch, "@wYou have nothing to control here!\r\n");
  } else if (invalid_align(ch, controls) ||
             invalid_class(ch, controls) ||
             invalid_race(ch, controls)) {
    act(g, "@wYou are zapped by $p@w and instantly step away from it.", false, ch, controls, nullptr, act_to::actor);
    act(g, "@w$n@w is zapped by $p@w and instantly steps away from it.", false, ch, controls, nullptr, act_to::room);
  } else if (!(vehicle = find_vehicle_by_vnum(g, obj_vnum{obj_get_value(controls, 0)}))) {
    send_to_char(g, ch, "@wYou can't find anything to pilot.\r\n");
  } else {

    std::string arg, arg2;

    /*argument = any_one_arg(argument, arg);*/
    rest = argument;
    arg  = take_word(rest);
    arg2 = skip_spaces(rest);

    if (obj_get_value(controls, 2) <= 0) {
      send_to_char(g, ch, "Your ship doesn't have enough fuel to move.\r\n");
      return;
    }

    if (arg.empty()) {
      send_to_char(g, ch, "@wPilot, yes, but where?\r\n");
    } else if (is_abbrev(arg, "into") ||
               is_abbrev(arg, "onto")) {
      /* Driving into another vehicle */
      drive_into_vehicle(g, ch, vehicle, arg2);
    } else if (is_abbrev(arg, "out") && !obj_get_exit(g, vehicle, OUTDIR)) {
      drive_outof_vehicle(g, ch, vehicle);
    } else {
      if (!obj_val_flagged(vehicle, container_flag::closed)) {
        send_to_char(g, ch, "@wThe hatch is open, are you insane!?\r\n");
        return;
      }

      if (str_eq_nocase(arg, "north") || str_eq_nocase(arg, "n")) {
        dir = 0;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "east") || str_eq_nocase(arg, "e")) {
        dir = 1;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "south") || str_eq_nocase(arg, "s")) {
        dir = 2;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "west") || str_eq_nocase(arg, "w")) {
        dir = 3;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "up") || str_eq_nocase(arg, "u")) {
        dir = 4;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "down") || str_eq_nocase(arg, "d")) {
        dir = 5;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "northwest") || str_eq_nocase(arg, "nw") || str_eq_nocase(arg, "northw")) {
        dir = 6;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "northeast") || str_eq_nocase(arg, "ne") || str_eq_nocase(arg, "northe")) {
        dir = 7;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "southeast") || str_eq_nocase(arg, "se") || str_eq_nocase(arg, "southe")) {
        dir = 8;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "southwest") || str_eq_nocase(arg, "sw") || str_eq_nocase(arg, "southw")) {
        dir = 9;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "inside")) {
        dir = 10;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      } else if (str_eq_nocase(arg, "outside")) {
        dir = 11;
        drive_in_direction(g, ch, vehicle, dir);
        if (obj_get_value(controls, 1) == 1) {
          char_set_wait(ch, PULSE_2SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 2) {
          char_set_wait(ch, PULSE_2SEC);
        } else if (obj_get_value(controls, 1) == 3) {
          char_set_wait(ch, PULSE_1SEC * 1.5);
        } else if (obj_get_value(controls, 1) == 4) {
          char_set_wait(ch, PULSE_1SEC);
        } else if (obj_get_value(controls, 1) == 5) {
          char_set_wait(ch, PULSE_1SEC * 0.5);
        }
      }
      /*else if (dir = search_block(arg, dirs, FALSE) >= 0) {*/
      /* Drive in a direction... */
      /*}*/
      else if (str_eq_nocase(arg, "land")) {

        if (arg2.empty()) {
          if (obj_get_vnum(g, vehicle) >= obj_vnum{46000} && obj_get_vnum(g, vehicle) <= obj_vnum{46099}) {
            send_to_char(g, ch, "@wLand on which pad? 1, 2, 3 or 4?\r\n");
            send_to_char(g, ch, "@CSpecial Ship Ability@D: @wpilot land (area name)\n@GExample@D: @wpilot land Nexus City\r\n");
            disp_ship_locations(g, ch, vehicle);
          } else {
            send_to_char(g, ch, "@wLand on which pad? 1, 2, 3 or 4?\r\n");
          }
          return;
        }
        std::optional<room_vnum> land_location{room_vnum{50}};
        if (obj_get_vnum(g, vehicle) > obj_vnum{46099}) {
          if (!str_eq_nocase(arg2, "1") && !str_eq_nocase(arg2, "2") && !str_eq_nocase(arg2, "3") && !str_eq_nocase(arg2, "4")) {
            send_to_char(g, ch, "@wLand on which pad? 1, 2, 3 or 4?\r\n");
            return;
          }
        } else if (!str_eq_nocase(arg2, "1") && !str_eq_nocase(arg2, "2") && !str_eq_nocase(arg2, "3") && !str_eq_nocase(arg2, "4")) {
          land_location = ship_land_location(g, ch, vehicle, arg2);
        }
        std::string buf3;

        /* For Earth */
        act(g, "@wYou set the controls to descend.@n", false, ch, nullptr, nullptr, act_to::actor);
        act(g, "@C$n @wmanipulates the ship controls.@n", false, ch, nullptr, nullptr, act_to::room);
        act(g, "@RThe ship rocks and shakes as it descends through the atmosphere!@n", false, ch, nullptr, nullptr, act_to::actor);
        act(g, "@RThe ship rocks and shakes as it descends through the atmosphere!@n", false, ch, nullptr, nullptr, act_to::room);
        if (land_location <= room_vnum{50}) {
          act(g, "@wThe ship has landed.@n", false, ch, nullptr, nullptr, act_to::actor);
          act(g, "@wThe ship has landed.@n", false, ch, nullptr, nullptr, act_to::room);
        }
        if (land_location > room_vnum{50}) {
          act(g, "@wThe ship slams into the ground and forms a small crater!@n", false, ch, nullptr, nullptr, act_to::actor);
          act(g, "@wThe ship slams into the ground and forms a small crater!@n", false, ch, nullptr, nullptr, act_to::room);
          obj_from_room(g, vehicle);
          obj_to_room(g, vehicle, *land_location);
        } else if (obj_get_in_room(vehicle) == room_vnum{50}) {
          if (str_eq_nocase(arg2, "1")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{409});
          } else if (str_eq_nocase(arg2, "2")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{411});
          } else if (str_eq_nocase(arg2, "3")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{412});
          } else if (str_eq_nocase(arg2, "4")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{410});
          } else if (str_eq_nocase(arg2, "4365")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{18904});
          } else if (str_eq_nocase(arg2, "6329")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{18925});
          } else if (str_eq_nocase(arg2, "1983")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{18995});
          } else {
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::actor);
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::room);
          }
        }
        /* For Zenith */
        else if (obj_get_in_room(vehicle) == room_vnum{57}) {
          obj_from_room(g, vehicle);
          obj_to_room(g, vehicle, room_vnum{3508});
        }
        /* For Cerria*/
        else if (obj_get_in_room(vehicle) == room_vnum{198}) {
          obj_from_room(g, vehicle);
          obj_to_room(g, vehicle, room_vnum{17420});
        }
        /* For Kanassa */
        else if (obj_get_in_room(vehicle) == room_vnum{58}) {
          obj_from_room(g, vehicle);
          obj_to_room(g, vehicle, room_vnum{14904});
        }
        /* For Vegeta */
        else if (obj_get_in_room(vehicle) == room_vnum{53}) {
          if (str_eq_nocase(arg2, "1")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{2319});
          } else if (str_eq_nocase(arg2, "2")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{2318});
          } else if (str_eq_nocase(arg2, "3")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{2320});
          } else if (str_eq_nocase(arg2, "4")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{2322});
          } else if (str_eq_nocase(arg2, "4126")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{18212});
          } else {
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::actor);
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::room);
          }
        }

        /* For Yardrat */
        else if (obj_get_in_room(vehicle) == room_vnum{56}) {
          if (str_eq_nocase(arg2, "1")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{14003});
          } else if (str_eq_nocase(arg2, "2")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{14004});
          } else if (str_eq_nocase(arg2, "3")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{14005});
          } else if (str_eq_nocase(arg2, "4")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{14006});
          } else {
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::actor);
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::room);
          }
        }

        /* For Aether */
        else if (obj_get_in_room(vehicle) == room_vnum{55}) {
          if (str_eq_nocase(arg2, "1")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{12003});
          } else if (str_eq_nocase(arg2, "2")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{12004});
          } else if (str_eq_nocase(arg2, "3")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{12006});
          } else if (str_eq_nocase(arg2, "4")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{12005});
          } else {
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::actor);
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::room);
          }
        }

        /* For Arlia */
        else if (obj_get_in_room(vehicle) == room_vnum{59}) {
          if (str_eq_nocase(arg2, "1")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{16065});
          } else if (str_eq_nocase(arg2, "2")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{16066});
          } else if (str_eq_nocase(arg2, "3")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{16067});
          } else if (str_eq_nocase(arg2, "4")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{16068});
          } else {
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::actor);
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::room);
          }
        }

        /* For Frigid */
        else if (obj_get_in_room(vehicle) == room_vnum{51}) {
          if (str_eq_nocase(arg2, "1")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{4264});
          } else if (str_eq_nocase(arg2, "2")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{4263});
          } else if (str_eq_nocase(arg2, "3")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{4261});
          } else if (str_eq_nocase(arg2, "4")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{4262});
          } else {
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::actor);
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::room);
          }
        }
        /* For Namek */
        else if (obj_get_in_room(vehicle) == room_vnum{54}) {
          if (str_eq_nocase(arg2, "1")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{11628});
          } else if (str_eq_nocase(arg2, "2")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{11629});
          } else if (str_eq_nocase(arg2, "3")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{11630});
          } else if (str_eq_nocase(arg2, "4")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{11627});
          } else {
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::actor);
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::room);
          }
        }
        /* For Konack */
        else if (obj_get_in_room(vehicle) == room_vnum{52}) {
          if (str_eq_nocase(arg2, "1")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{8195});
          } else if (str_eq_nocase(arg2, "2")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{8196});
          } else if (str_eq_nocase(arg2, "3")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{8197});
          } else if (str_eq_nocase(arg2, "4")) {
            obj_from_room(g, vehicle);
            obj_to_room(g, vehicle, room_vnum{8198});
          } else {
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::actor);
            act(g, "@wLanding sequence aborted, improper coordinates.@n", false, ch, nullptr, nullptr, act_to::room);
          }
        } else {
          send_to_char(g, ch, "@wYou are not where you can land, you need to be in a planet's low orbit.@n\r\n");
        }
        if (land_location <= room_vnum{50}) {
          buf3 = str_format("{} @wcomes in from above and slowly settles on the launch-pad.@n\r\n", obj_get_short_description(vehicle));
          look_at_room(g, obj_get_in_room(vehicle), ch, 0);
          send_to_room(g, obj_get_in_room(vehicle), buf3);
        } else {
          buf3 = str_format("{} @wcomes in from above and slams into the ground!@n\r\n", obj_get_short_description(vehicle));
          room_set_dmg(g, obj_get_in_room(vehicle), room_get_dmg(g, obj_get_in_room(vehicle)) + (1));
          if (room_get_dmg(g, obj_get_in_room(vehicle)) >= 10) {
            room_set_dmg(g, obj_get_in_room(vehicle), 10);
          }
          look_at_room(g, obj_get_in_room(vehicle), ch, 0);
          send_to_room(g, obj_get_in_room(vehicle), buf3);
        }
      } else if (str_eq_nocase(arg, "launch")) {
        int lnum       = 0;
        room_vnum rnum{0};
        if (room_flagged(g, obj_get_in_room(vehicle), room_flag::earth)) {
          lnum = 1;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::frigid)) {
          lnum = 2;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::konack)) {
          lnum = 3;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::vegeta)) {
          lnum = 4;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::namek)) {
          lnum = 5;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::aether)) {
          lnum = 6;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::yardrat)) {
          lnum = 7;
        } else if (room_planet_zenith(g, obj_get_in_room(vehicle))) {
          lnum = 8;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::cerria)) {
          lnum = 11;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::kanassa)) {
          lnum = 9;
        } else if (room_flagged(g, obj_get_in_room(vehicle), room_flag::arlia)) {
          lnum = 10;
        } else {
          send_to_char(g, ch, "@wYou are not on a planet.@n\r\n");
          return;
        }
        act(g, "@wYou set the controls to launch.@n", false, ch, nullptr, nullptr, act_to::actor);
        act(g, "@C$n @wmanipulates the ship controls.@n", false, ch, nullptr, nullptr, act_to::room);
        act(g, "@RThe ship shudders as it launches up into the sky!@n", false, ch, nullptr, nullptr, act_to::actor);
        act(g, "@RThe ship shudders as it launches up into the sky!@n", false, ch, nullptr, nullptr, act_to::room);
        act(g, "@wThe ship has reached low orbit.@n", false, ch, nullptr, nullptr, act_to::actor);
        act(g, "@wThe ship has reached low orbit.@n", false, ch, nullptr, nullptr, act_to::room);
        send_to_room(g, obj_get_in_room(vehicle), "@R{} @Rshudders before blasting off into the sky!@n", obj_get_short_description(vehicle));
        if (lnum == 1) {
          rnum = room_vnum{50};
        }
        if (lnum == 2) {
          rnum = room_vnum{51};
        }
        if (lnum == 3) {
          rnum = room_vnum{52};
        }
        if (lnum == 4) {
          rnum = room_vnum{53};
        }
        if (lnum == 5) {
          rnum = room_vnum{54};
        }
        if (lnum == 6) {
          rnum = room_vnum{55};
        }
        if (lnum == 7) {
          rnum = room_vnum{56};
        }
        if (lnum == 8) {
          rnum = room_vnum{57};
        }
        if (lnum == 9) {
          rnum = room_vnum{58};
        }
        if (lnum == 10) {
          rnum = room_vnum{59};
        }
        if (lnum == 11) {
          rnum = room_vnum{198};
        }
        if (obj_get_value(controls, 3) < 5) {
          obj_set_value(controls, 3, obj_get_value(controls, 3) + (1));
        } else {
          obj_set_value(controls, 3, 0);
          obj_set_value(controls, 2, obj_get_value(controls, 2) - (1));
          if (obj_get_value(controls, 2) < 0) {
            obj_set_value(controls, 2, 0);
          }
        }
        obj_from_room(g, vehicle);
        obj_to_room(g, vehicle, rnum);
        look_at_room(g, obj_get_in_room(vehicle), ch, 0);
        send_to_char(g, ch, "@RFUEL@D: {}{}@n\r\n", obj_get_value(controls, 2) >= 200 ? "@G" : obj_get_value(controls, 2) >= 100 ? "@Y"
                                                                                                                                 : "@r",
                     add_commas(obj_get_value(controls, 2)));
      } else if (str_eq_nocase(arg, "mark")) {
        if (arg2.empty()) {
          send_to_char(g, ch, "@wWhich marker are you wanting to launch? 1, 2, or 3?\r\n");
          return;
        }
        if (!str_eq_nocase(arg2, "1") && !str_eq_nocase(arg2, "2") && !str_eq_nocase(arg2, "3")) {
          send_to_char(g, ch, "@wWhich marker are you wanting to launch? 1, 2, or 3?\r\n");
          return;
        }

        if (!room_flagged(g, obj_get_in_room(vehicle), room_flag::space)) {
          send_to_char(g, ch, "@wYou need to be in space to launch a marker buoy.\r\n");
          return;
        }

        if (char_get_radar1(ch) > room_vnum{0} && str_eq_nocase(arg2, "1")) {
          send_to_char(g, ch, "@wYou need to 'deactivate' that marker.\r\n");
          return;
        }
        if (char_get_radar1(ch) <= room_vnum{0} && str_eq_nocase(arg2, "1")) {
          act(g, "@wYou enter a unique code and launch a marker buoy.@n\r\n", false, ch, nullptr, nullptr, act_to::actor);
          act(g, "@C$n@w manipulates the ship controls.@n\r\n", false, ch, nullptr, nullptr, act_to::room);
          char_set_radar1(ch, obj_get_in_room(vehicle));
        }
        if (char_get_radar2(ch) > room_vnum{0} && str_eq_nocase(arg2, "2")) {
          send_to_char(g, ch, "@wYou need to 'deactivate' that marker.\r\n");
          return;
        }
        if (char_get_radar2(ch) <= room_vnum{0} && str_eq_nocase(arg2, "2")) {
          act(g, "@wYou enter a unique code and launch a marker buoy.@n\r\n", false, ch, nullptr, nullptr, act_to::actor);
          act(g, "@C$n@w manipulates the ship controls.@n\r\n", false, ch, nullptr, nullptr, act_to::room);
          char_set_radar2(ch, obj_get_in_room(vehicle));
        }
        if (char_get_radar3(ch) > room_vnum{0} && str_eq_nocase(arg2, "3")) {
          send_to_char(g, ch, "@wYou need to 'deactivate' that marker.\r\n");
          return;
        }
        if (char_get_radar3(ch) <= room_vnum{0} && str_eq_nocase(arg2, "3")) {
          act(g, "@wYou enter a unique code and launch a marker buoy.@n\r\n", false, ch, nullptr, nullptr, act_to::actor);
          act(g, "@C$n@w manipulates the ship controls.@n\r\n", false, ch, nullptr, nullptr, act_to::room);
          char_set_radar3(ch, obj_get_in_room(vehicle));
        }
      } else if (str_eq_nocase(arg, "deactivate")) {
        if (arg2.empty()) {
          send_to_char(g, ch, "@wWhich marker are you wanting to launch? 1, 2, or 3?\r\n");
          return;
        }
        if (!str_eq_nocase(arg2, "1") && !str_eq_nocase(arg2, "2") && !str_eq_nocase(arg2, "3")) {
          send_to_char(g, ch, "@wWhich marker are you wanting to deactivate? 1, 2, or 3?\r\n");
          return;
        }

        if (char_get_radar1(ch) <= room_vnum{0} && str_eq_nocase(arg2, "1")) {
          send_to_char(g, ch, "@wYou haven't launched that buoy yet.\r\n");
          return;
        }
        if (char_get_radar1(ch) > room_vnum{0} && str_eq_nocase(arg2, "1")) {
          act(g, "@wYou enter buoy one's code and command it to deactivate.@n\r\n", false, ch, nullptr, nullptr, act_to::actor);
          act(g, "@C$n@w manipulates the ship controls.@n\r\n", false, ch, nullptr, nullptr, act_to::room);
          char_set_radar1(ch, room_vnum{0});
        }
        if (char_get_radar2(ch) <= room_vnum{0} && str_eq_nocase(arg2, "2")) {
          send_to_char(g, ch, "@wYou haven't launched that buoy yet.\r\n");
          return;
        }
        if (char_get_radar2(ch) > room_vnum{0} && str_eq_nocase(arg2, "2")) {
          act(g, "@wYou enter buoy two's code and command it to deactivate.@n\r\n", false, ch, nullptr, nullptr, act_to::actor);
          act(g, "@C$n@w manipulates the ship controls.@n\r\n", false, ch, nullptr, nullptr, act_to::room);
          char_set_radar2(ch, room_vnum{0});
        }
        if (char_get_radar3(ch) <= room_vnum{0} && str_eq_nocase(arg2, "3")) {
          send_to_char(g, ch, "@wYou haven't launched that buoy yet.\r\n");
          return;
        }
        if (char_get_radar3(ch) > room_vnum{0} && str_eq_nocase(arg2, "3")) {
          act(g, "@wYou enter buoy three's code and command it to deactivate.@n\r\n", false, ch, nullptr, nullptr, act_to::actor);
          act(g, "@C$n@w manipulates the ship controls.@n\r\n", false, ch, nullptr, nullptr, act_to::room);
          char_set_radar3(ch, room_vnum{0});
        }
      } else {
        send_to_char(g, ch, "@wThats not a valid direction.\r\n");
        send_to_char(g, ch, "Try one of these.\r\n");
        send_to_char(g, ch, "[ north/n  | south/s  | east/e  |  west/w  ]\r\n");
        send_to_char(g, ch, "[ up/u | down/d | northeast/ne/northe | northwest/nw/northw]\r\n");
        send_to_char(g, ch, "[  southeast/se/southe  |  southwest/sw/southw]\r\n");
        send_to_char(g, ch, "[  into  |  onto  |  inside  |  outside  ]@n\r\n");
        send_to_char(g, ch, "[ land | launch ]@n\r\n");
      }
    }
  }
}
