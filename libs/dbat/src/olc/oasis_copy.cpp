/******************************************************************************/
/** OasisOLC - InGame OLC Copying                                      v2.0  **/
/** Original author: Levork                                                  **/
/** Copyright 1996 Harvey Gilpin                                             **/
/** Copyright 1997-2001 George Greer (greerga@circlemud.org)                 **/
/** Copyright 2002 Kip Potter [Mythran] (kip_potter@hotmail.com)             **/
/******************************************************************************/

#include <cstdlib>

#include "dbat/args.hpp"
#include "dbat/oasis_copy.hpp"
#include "dbat/broadcast.hpp"
#include "dbat/dg_olc.hpp"
#include "dbat/act.wizard.hpp"
#include "dbat/maputils.hpp"
#include "dbat/utils.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/comm.hpp"
#include "dbat/db.hpp"
#include "dbat/config.hpp"
#include "dbat/genolc.hpp"
#include "dbat/genwld.hpp"
#include "dbat/genshp.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"
#include "dbat/olc/commands.hpp"

/******************************************************************************/
/** Internal Functions                                                       **/
/******************************************************************************/

static std::optional<room_vnum> redit_find_new_vnum(GameWorld *g, struct zone_data *zone);

namespace {
  /*
   * dig and buildwalk make a room as redit would, for that moment in a session of their own: quirk: so leaving it,
   * the room sees the builder stop using OLC, and the log has them stop editing the zone, never having started.
   */
  struct room_maker final : olc_session {
    struct zone_data *zone;
    explicit room_maker(struct zone_data *in) : zone(in) {}
    void parse(GameWorld *, struct descriptor_data *, std::string_view) override {}
    void log_leaving(GameWorld *g, struct descriptor_data *d) const override { log_stops_editing(g, d, zone->number); }
  };
} // namespace

/* External Functions */

/***********************************************************
* This function makes use of the high level OLC functions  *
* to copy most types of mud objects. The type of data is   *
* determined by the subcmd variable and the functions are  *
* looked up in a table.                                    *
***********************************************************/
/******************************************************************************/
/** Commands                                                                 **/
/******************************************************************************/

ACMD(do_dig)
{
  std::string sdir, sroom, new_room_name;
  std::optional<room_vnum> rvnum = std::nullopt;
  std::optional<room_vnum> rrnum = std::nullopt;
  struct zone_data *zone;
  int dir                   = 0, rawvnum;
  struct descriptor_data *d = char_get_desc(ch); /* will save us some typing */

  /* Grab the room's name (if available). */
  std::string_view rest = argument;
  sdir                  = take_arg(rest);
  sroom                 = take_arg(rest);
  new_room_name         = skip_spaces(rest);

  /* Can't dig if we don't know where to go. */
  if (sdir.empty() || sroom.empty()) {
    send_to_char(g, ch, "Format: tunnel <direction> <room> - to create an exit\r\n        tunnel <direction> -1     - to delete an exit\r\n");
    return;
  }

  rawvnum = parse_int(sroom);
  if (rawvnum == -1)
    rvnum = std::nullopt;
  else
    rvnum = (room_vnum)rawvnum;
  rrnum = rvnum;
  if ((dir = search_block(sdir, abbr_dirs, false)) < 0)
    dir = search_block(sdir, dirs, false);
  zone = room_get_zone(g, char_get_in_room(ch));

  if (dir < 0) {
    send_to_char(g, ch, "Cannot create an exit to the '{}'.\r\n", sdir);
    return;
  }
  /* Make sure that the builder has access to the zone he's in. */
  if ((zone == nullptr) || !can_edit_zone(g, ch, zone)) {
    send_cannot_edit(g, ch, zone ? std::optional{zone->number} : std::nullopt);
    return;
  }
  /*
   * Lets not allow digging to limbo. 
   * After all, it'd just get us more errors on 'show errors'
   */
  if (rvnum == room_vnum{0}) {
    send_to_char(g, ch, "The target exists, but you can't dig to limbo!\r\n");
    return;
  }
  /*
   * target room == -1 removes the exit 
   */
  if (!rvnum) {
    if (room_get_dir_option(g, char_get_in_room(ch), dir)) {
      room_set_dir_option(g, char_get_in_room(ch), dir, nullptr);
      add_to_save_list(g, room_get_zone(g, char_get_in_room(ch))->number, SL_WLD);
      send_to_char(g, ch, "You remove the exit to the {}.\r\n", dirs[dir]);
      return;
    }
    send_to_char(g, ch, "There is no exit to the {}.\r\nNo exit removed.\r\n",
                 dirs[dir]);
    return;
  }
  /*
   * Can't dig in a direction, if it's already a door. 
   */
  if (room_get_dir_option(g, char_get_in_room(ch), dir)) {
    send_to_char(g, ch, "There already is an exit to the {}.\r\n", dirs[dir]);
    return;
  }

  /* Make sure that the builder has access to the zone he's linking to. */
  zone = find_zone_by_thing(g, rvnum);
  if (zone == nullptr) {
    send_to_char(g, ch, "You cannot link to a non-existing zone!\r\n");
    return;
  }
  if (!can_edit_zone(g, ch, zone)) {
    send_cannot_edit(g, ch, zone ? std::optional{zone->number} : std::nullopt);
    return;
  }
  /*
   * Now we know the builder is allowed to make the link 
   */
  /* If the room doesn't exist, create it.*/
  if (!room_of(g, rrnum)) {
    open_session(g, d, std::make_unique<room_maker>(zone), "do_dig");

    struct room_data room;
    room.name        = !new_room_name.empty() ? new_room_name : "An unfinished room";
    room.description = "You are in an unfinished room.\r\n";
    redit_save_internally(g, room, *rvnum, zone, {}); /* a number was given */

    send_to_char(g, ch, "New room ({:d}) created.\r\n", raw_or_none(rvnum));
    leave_olc(g, d);
    update_space(g);
    /* 
     * update rrnum to the correct room rnum after adding the room 
     */
    rrnum = rvnum;
  }

  /*
   * Now dig.
   */
  {
    struct room_direction_data *new_exit;
    new_exit = new room_direction_data();
    room_set_dir_option(g, char_get_in_room(ch), dir, new_exit);
  }
  room_get_dir_option(g, char_get_in_room(ch), dir)->general_description.clear();
  room_get_dir_option(g, char_get_in_room(ch), dir)->keyword.clear();
  room_get_dir_option(g, char_get_in_room(ch), dir)->to_room             = rrnum;
  add_to_save_list(g, room_get_zone(g, char_get_in_room(ch))->number, SL_WLD);
  save_rooms(g, room_get_zone(g, rrnum));
  send_to_char(g, ch, "You make an exit {} to room {:d} ({}).\r\n",
               dirs[dir], raw_or_none(rvnum), room_get_name(g, rrnum));

  /* 
   * check if we can dig from there to here. 
   */
  if (room_get_dir_option(g, rrnum, rev_dir[dir]))
    send_to_char(g, ch, "You cannot dig from {:d} to here. The target room already has an exit to the {}.\r\n",
                 raw_or_none(rvnum), dirs[rev_dir[dir]]);
  else {
    {
      struct room_direction_data *new_exit;
      new_exit = new room_direction_data();
      room_set_dir_option(g, rrnum, rev_dir[dir], new_exit);
    }
    room_get_dir_option(g, rrnum, rev_dir[dir])->general_description.clear();
    room_get_dir_option(g, rrnum, rev_dir[dir])->keyword.clear();
    room_get_dir_option(g, rrnum, rev_dir[dir])->to_room             = char_get_in_room(ch);
    add_to_save_list(g, room_get_zone(g, rrnum)->number, SL_WLD);
    save_rooms(g, room_get_zone(g, rrnum));
  }
}

ACMD(do_rcopy)
{
  std::optional<room_vnum> rvnum;
  std::optional<room_vnum> rrnum;
  room_vnum trnum;
  room_vnum tvnum;
  struct zone_data *zone;

  std::string arg;
  std::string arg2;

  std::string_view rest = argument;
  arg                   = take_arg(rest);
  arg2                  = take_arg(rest);

  if (arg.empty()) {
    send_to_char(g, ch, "Syntax: rclone <base rnum> <target rnum>\r\nOr be in the room you wish to be the target and provide base vnum.\r\n");
    return;
  }

  if (arg2.empty()) {
    tvnum = room_vnum{parse_int(arg)};
    rvnum = char_get_in_room(ch);
  } else {
    rvnum = room_vnum{parse_int(arg2)};
    tvnum = room_vnum{parse_int(arg)};
  }

  if (rvnum == room_vnum{0} || tvnum == room_vnum{0}) {
    send_to_char(g, ch, "The void is fine as it is, try again.\r\n");
    return;
  }
  if (rvnum == tvnum) {
    send_to_char(g, ch, "Don't copy a room to its self!\r\n");
    return;
  }

  trnum = tvnum;
  rrnum = rvnum;

  if (!room_of(g, trnum)) {
    send_to_char(g, ch, "Could not find base room: {:d}\r\n", tvnum);
    return;
  }
  if (!room_of(g, rrnum)) {
    send_to_char(g, ch, "Could not find target room: {:d}\r\n", raw_or_none(rvnum));
    return;
  }

  zone = room_get_zone(g, rrnum);
  if ((zone == nullptr) || !can_edit_zone(g, ch, zone)) {
    send_to_char(g, ch, "\r\n");
    send_cannot_edit(g, ch, zone ? std::optional{zone->number} : std::nullopt);
    return;
  }

  /* Free descriptions. */
  room_set_sector_type(g, rrnum, room_sect(g, trnum));

  /* Copy over description name and extra descriptions */
  room_set_description(g, rrnum, text_or_undefined(room_get_description(g, trnum)));
  room_set_name(g, rrnum, text_or_undefined(room_get_name(g, trnum)));

  /* Copy over any existings extra descriptions */
  *room_ex_description_slot(room_of(g, rrnum)) = room_get_ex_description(g, trnum);

  /* Finally copy over room flags */
  *room_get_room_flags(g, rrnum) = *room_get_room_flags(g, trnum);
  send_to_imm(g, "Log: {} has copied room [{:d}] to room [{:d}].", char_get_name(ch), tvnum, raw_or_none(rvnum));
  add_to_save_list(g, room_get_zone(g, rrnum)->number, SL_WLD);
  save_rooms(g, room_get_zone(g, rrnum));
  send_to_char(g, ch, "Room [{:d}] copied to room [{:d}].\r\n", tvnum, raw_or_none(rvnum));
}

/****************************************************************************
* BuildWalk - OasisOLC Extension by D. Tyler Barnes                         *
****************************************************************************/

/* For buildwalk. Finds the next free vnum in the zone */
static std::optional<room_vnum> redit_find_new_vnum(GameWorld *g, struct zone_data *zone)
{
  room_vnum vnum{genolc_zone_bottom(g, zone)};

  if (!room_of(g, vnum))
    return std::nullopt;

  while (room_of(g, vnum))
    vnum.value++;
  return vnum.value > zone->top ? std::nullopt : std::optional{vnum};
}

bool buildwalk(GameWorld *g, struct char_data *ch, int dir)
{
  std::optional<room_vnum> vnum;
  std::optional<room_vnum> rnum;

  if (!char_is_npc(ch) && char_prf_flagged(g, ch, pref_flag::buildwalk) &&
      char_get_admlevel(ch) >= ADMLVL_IMMORT) {

    if (!can_edit_zone(g, ch, room_get_zone(g, char_get_in_room(ch)))) {
      send_cannot_edit(g, ch, room_get_zone(g, char_get_in_room(ch))->number);
    } else if (!((vnum = redit_find_new_vnum(g, room_get_zone(g, char_get_in_room(ch))))))
      send_to_char(g, ch, "No free vnums are available in this zone!\r\n");
    else {
      struct descriptor_data *d = char_get_desc(ch);
      struct zone_data *zone    = room_get_zone(g, char_get_in_room(ch));
      open_session(g, d, std::make_unique<room_maker>(zone), "buildwalk()");

      struct room_data room;
      room.name        = "New BuildWalk Room";
      room.description = str_format("This unfinished room was created by {}.\r\n", char_get_name(ch));
      redit_save_internally(g, room, *vnum, zone, {}); /* a free one was found */

      /* Link rooms */
      rnum = vnum;
      {
        struct room_direction_data *new_exit;
        new_exit = new room_direction_data();
        char_set_exit(g, ch, dir, new_exit);
      }
      char_get_exit(g, ch, dir)->to_room = rnum;
      struct room_direction_data *back_exit;
      back_exit = new room_direction_data();
      room_set_dir_option(g, rnum, rev_dir[dir], back_exit);
      room_get_dir_option(g, rnum, rev_dir[dir])->to_room = char_get_in_room(ch);

      /* Report room creation to user */
      send_to_char(g, ch, "@yRoom #{:d} created by BuildWalk.@n\r\n", raw_or_none(vnum));
      leave_olc(g, d);
      update_space(g);
      return true;
    }
  }

  return false;
}
