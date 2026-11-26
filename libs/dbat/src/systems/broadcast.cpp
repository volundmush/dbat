/*
 * Messages broadcast to many players at once by game systems: power-level sensing,
 * scouters, planet-wide quakes, flying characters seen across a zone, and the
 * immortal log channel. (These used to live in dg/dg_comm.c, but are not part of
 * DG Scripts.)
 */
#include "dbat/iterate.hpp"
#include "dbat/broadcast.hpp"
#include "dbat/consts/maximums.hpp"
#include "dbat/utils.hpp"
#include "dbat/act.informative.hpp"
#include "dbat/races.hpp"
#include "dbat/comm.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/graph.hpp"
#include "dbat/spells.hpp"
#include "dbat/handler.hpp"
#include "dbat/stringutils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/descriptor_utils.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/search.hpp"
#include "dbat/game_world.hpp"

void fly_zone(GameWorld *g, struct zone_data *zone, std::string_view messg, struct char_data *ch)
{

  if (messg.empty())
    return;

  for (descriptor_data *i : each_desc(g)) {
    if (!i->connected && i->character && char_is_awake(i->character) && char_is_outside(g, i->character) && (char_get_in_room(i->character).has_value()) && (room_get_zone(g, char_get_in_room(i->character)) == zone) && i->character != ch) {
      if (char_plr_flagged(i->character, player_flag::disguised)) {
        write_to_output(g, i, "A disguised figure {}", messg);
      } else {
        write_to_output(g, i, "{}{} {}", readIntro(i->character, ch) == 1 ? "" : "A ", get_i_name(i->character, ch), messg);
      }
    }
  }
}

void send_to_sense(GameWorld *g, int type, std::string_view messg, struct char_data *ch)
{
  struct char_data *tch;
  struct obj_data *obj;

  if (messg.empty())
    return;

  for (descriptor_data *i : each_desc(g)) {
    if (desc_get_connected(i) != CON_PLAYING) {
      continue;
    }
    tch = i->character;
    obj = char_get_equipment(tch, WEAR_EYE);
    if (tch == ch) {
      continue;
    }
    if (!char_get_skill(tch, SKILL_SENSE)) {
      continue;
    }
    if (((room_get_zone(g, char_get_in_room(ch)) != room_get_zone(g, char_get_in_room(tch)) && type == 0) || !char_is_awake(tch))) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::ship)) {
      continue;
    }
    if (obj && type == 0) {
      continue;
    }
    if (char_is_android(ch)) {
      continue;
    }
    if (char_get_in_room(ch) == char_get_in_room(tch)) {
      continue;
    }
    if (getCurPL(g, ch) < (getCurPL(g, tch) * 0.001) + 1) {
      continue;
    }
    if (type == 0) {
      if (getEffMaxPL(g, ch) > getEffMaxPL(g, tch)) {
        write_to_output(g, i, "{} who is stronger than you. They are nearby.\r\n", messg);
      } else if (getEffMaxPL(g, ch) >= getEffMaxPL(g, tch) * .9) {
        write_to_output(g, i, "{} who is near your strength. They are nearby.\r\n", messg);
      } else if (getEffMaxPL(g, ch) >= getEffMaxPL(g, tch) * .6) {
        write_to_output(g, i, "{} who is a good bit weaker than you. They are nearby.\r\n", messg);
      } else if (getEffMaxPL(g, ch) >= getEffMaxPL(g, tch) * .4) {
        write_to_output(g, i, "{} who is a lot weaker than you. They are nearby.\r\n", messg);
      } else {
        continue;
      }
      if (readIntro(tch, ch) == 1) {
        write_to_output(g, i, "@YYou recognise this signal as @y{}@Y!@n\r\n", get_i_name(tch, ch));
      } else if (read_sense_memory(g, ch, tch)) {
        write_to_output(g, i, "@YYou recognise this signal, but don't seem to know their name.@n\r\n");
      }
    } else if (planet_check(g, ch, tch)) {
      std::string_view blah = sense_location(g, ch);
      std::string power;
      std::string align;
      if (getCurPL(g, ch) > getCurPL(g, tch) * 10) {
        power = ", who is @Runbelievably stronger@Y than you";
      } else if (getCurPL(g, ch) > getCurPL(g, tch) * 5) {
        power = ", who is much @Rstronger@Y than you";
      } else if (getCurPL(g, ch) > getCurPL(g, tch) * 2) {
        power = ", who is more than twice as @Rstrong@Y as you";
      } else if (getCurPL(g, ch) > getCurPL(g, tch)) {
        power = ", who is somewhat @mstronger@Y than you";
      } else if (getCurPL(g, ch) * 10 < getCurPL(g, tch)) {
        power = ", who is @Munbelievably weaker@Y than you";
      } else if (getCurPL(g, ch) * 5 < getCurPL(g, tch)) {
        power = ", who is much @Mweaker@Y than you";
      } else if (getCurPL(g, ch) * 2 < getCurPL(g, tch)) {
        power = ", who is more than twice as @Mweak@Y as you";
      } else if (getCurPL(g, ch) < getCurPL(g, tch)) {
        power = ", who is somewhat @Wweaker@Y than you";
      } else {
        power = ", who is close to @Cequal@Y with you";
      }
      if (char_get_alignment(ch) >= 1000) {
        align = ", with a @wsaintly@Y aura,";
      } else if (char_get_alignment(ch) >= 500) {
        align = ", with a very @Cgood@Y aura,";
      } else if (char_get_alignment(ch) >= 200) {
        align = ", with a @cgood@Y aura,";
      } else if (char_get_alignment(ch) > -100) {
        align = ", with a near @Wneutral@Y aura,";
      } else if (char_get_alignment(ch) > -200) {
        align = ", with a sorta @revil@Y aura,";
      } else if (char_get_alignment(ch) > -500) {
        align = ", with an @revil@Y aura,";
      } else if (char_get_alignment(ch) > -900) {
        align = ", with a @rvery evil@Y aura,";
      } else {
        align = ", with a @rd@De@Wv@wil@Wi@Ds@rh@Y aura,";
      }
      if (messg.contains("land"))
        write_to_output(g, i, "@YYou sense {}{}{} {}! They appear to have landed at...@G{}@n\r\n", readIntro(tch, ch) == 1 ? get_i_name(tch, ch) : "someone", power, align, messg, blah);
      else
        write_to_output(g, i, "@YYou sense {}{}{} {}!@n\r\n", readIntro(tch, ch) == 1 ? get_i_name(tch, ch) : "someone", power, align, messg);
    }
  }
}

void send_to_scouter(GameWorld *g, std::string_view messg, struct char_data *ch, int num, int type)
{
  struct char_data *tch;
  struct obj_data *obj;

  if (messg.empty())
    return;

  for (descriptor_data *i : each_desc(g)) {
    if (desc_get_connected(i) != CON_PLAYING) {
      continue;
    }
    tch = i->character;
    obj = char_get_equipment(tch, WEAR_EYE);
    if (tch == ch) {
      continue;
    }
    if ((((room_get_zone(g, char_get_in_room(ch)) != room_get_zone(g, char_get_in_room(tch))) && type == 0) || !char_is_awake(tch))) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::ship)) {
      continue;
    }
    if (char_get_invis_level(g, ch) > char_get_admlevel(tch)) {
      continue;
    }
    if (char_is_android(ch)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::earth) && !room_flagged(g, char_get_in_room(tch), room_flag::earth)) {
      continue;
    }
    if (room_planet_zenith(g, char_get_in_room(ch)) && !room_planet_zenith(g, char_get_in_room(tch))) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::frigid) && !room_flagged(g, char_get_in_room(tch), room_flag::frigid)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::namek) && !room_flagged(g, char_get_in_room(tch), room_flag::namek)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::al) && !room_flagged(g, char_get_in_room(tch), room_flag::al)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::vegeta) && !room_flagged(g, char_get_in_room(tch), room_flag::vegeta)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::konack) && !room_flagged(g, char_get_in_room(tch), room_flag::konack)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::neo) && !room_flagged(g, char_get_in_room(tch), room_flag::neo)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::yardrat) && !room_flagged(g, char_get_in_room(tch), room_flag::yardrat)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::kanassa) && !room_flagged(g, char_get_in_room(tch), room_flag::kanassa)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::arlia) && !room_flagged(g, char_get_in_room(tch), room_flag::arlia)) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(ch), room_flag::aether) && !room_flagged(g, char_get_in_room(tch), room_flag::aether)) {
      continue;
    }
    if (!obj) {
      continue;
    }
    if (char_get_in_room(ch) == char_get_in_room(tch)) {
      continue;
    }
    if (type == 0) {
      if (num == 1) {
        if (obj_extra_flagged(obj, extra_flag::bscouter) && getCurPL(g, ch) >= 150000) {
          write_to_output(g, i, "@D[@GBlip@D]@r Rising Powerlevel Detected@D:@Y ??????????\r\n");
        } else if (obj_extra_flagged(obj, extra_flag::mscouter) && getCurPL(g, ch) >= 5000000) {
          write_to_output(g, i, "@D[@GBlip@D]@r Rising Powerlevel Detected@D:@Y ??????????\r\n");
        } else if (obj_extra_flagged(obj, extra_flag::ascouter) && getCurPL(g, ch) >= 15000000) {
          write_to_output(g, i, "@D[@GBlip@D]@r Rising Powerlevel Detected@D:@Y ??????????\r\n");
        } else {
          write_to_output(g, i, "{}@n", messg);
        }
      } else {
        if (obj_extra_flagged(obj, extra_flag::bscouter) && getCurPL(g, ch) >= 150000) {
          write_to_output(g, i, "@D[@GBlip@D]@r Nearby Powerlevel Detected@D:@Y ??????????\r\n");
        } else if (obj_extra_flagged(obj, extra_flag::mscouter) && getCurPL(g, ch) >= 5000000) {
          write_to_output(g, i, "@D[@GBlip@D]@r Nearby Powerlevel Detected@D:@Y ??????????\r\n");
        } else if (obj_extra_flagged(obj, extra_flag::ascouter) && getCurPL(g, ch) >= 15000000) {
          write_to_output(g, i, "@D[@GBlip@D]@r Nearby Powerlevel Detected@D:@Y ??????????\r\n");
        } else {
          write_to_output(g, i, "{}\r\n", messg);
        }
      }
    } else if (type == 1 && char_get_skill(tch, SKILL_SENSE) < 20) {
      if (obj_extra_flagged(obj, extra_flag::bscouter) && getCurPL(g, ch) >= 150000) {
        write_to_output(g, i, "@D[@GBlip@D]@w {}. @RPL@D:@Y ??????????\r\n", messg);
      } else if (obj_extra_flagged(obj, extra_flag::mscouter) && getCurPL(g, ch) >= 5000000) {
        write_to_output(g, i, "@D[@GBlip@D]@w {}. @RPL@D:@Y ??????????\r\n", messg);
      } else if (obj_extra_flagged(obj, extra_flag::ascouter) && getCurPL(g, ch) >= 15000000) {
        write_to_output(g, i, "@D[@GBlip@D]@w {}. @RPL@D:@Y ??????????\r\n", messg);
      } else {
        write_to_output(g, i, "@D[Blip@D]@w {}. @RPL@D:@Y {}@n\r\n\r\n", messg, add_commas(getCurPL(g, ch)));
      }
    } else if (type == 2 && char_get_skill(tch, SKILL_SENSE) < 20) {
      std::string_view blah = sense_location(g, ch);
      if (obj_extra_flagged(obj, extra_flag::bscouter) && getCurPL(g, ch) >= 150000) {
        write_to_output(g, i, "@D[@GBlip@D]@w {} at... @G{}. @RPL@D:@Y ??????????\r\n", messg, blah);
      } else if (obj_extra_flagged(obj, extra_flag::mscouter) && getCurPL(g, ch) >= 5000000) {
        write_to_output(g, i, "@D[@GBlip@D]@w {} at... @G{}. @RPL@D:@Y ??????????\r\n", messg, blah);
      } else if (obj_extra_flagged(obj, extra_flag::ascouter) && getCurPL(g, ch) >= 15000000) {
        write_to_output(g, i, "@D[@GBlip@D]@w {} at... @G{}. @RPL@D:@Y ??????????\r\n", messg, blah);
      } else {
        write_to_output(g, i, "@D[Blip@D]@w {} at... @G{}. @RPL@D:@Y {}@n\r\n\r\n", messg, blah, add_commas(getCurPL(g, ch)));
      }
    }
  }
}

void send_to_worlds(GameWorld *g, struct char_data *ch)
{
  std::string message;

  if (getEffMaxPL(g, ch) > 2000000000) {
    message = "@RThe whole planet begins to quake violently as if the world is ending!@n\r\n";
  } else if (getEffMaxPL(g, ch) > 1000000000) {
    message = "@RThe whole planet begins to quake violently with a thunderous roar!@n\r\n";
  } else if (getEffMaxPL(g, ch) > 500000000) {
    message = "@RThe whole planet begins to quake violently!@n\r\n";
  } else if (getEffMaxPL(g, ch) > 100000000) {
    message = "@RThe whole planet rumbles and shakes!@n\r\n";
  } else if (getEffMaxPL(g, ch) > 50000000) {
    message = "@RThe whole planet rumbles faintly!@n\r\n";
  } else {
    return;
  }

  for (descriptor_data *i : each_desc(g)) {
    if (desc_get_connected(i) != CON_PLAYING) {
      continue;
    }
    if (room_flagged(g, char_get_in_room(i->character), room_flag::earth) && room_flagged(g, char_get_in_room(ch), room_flag::earth)) {
      send_to_char(g, i->character, message);
    } else if (room_flagged(g, char_get_in_room(i->character), room_flag::vegeta) && room_flagged(g, char_get_in_room(ch), room_flag::vegeta)) {
      send_to_char(g, i->character, message);
    } else if (room_planet_zenith(g, char_get_in_room(i->character)) && room_planet_zenith(g, char_get_in_room(ch))) {
      send_to_char(g, i->character, message);
    } else if (room_flagged(g, char_get_in_room(i->character), room_flag::namek) && room_flagged(g, char_get_in_room(ch), room_flag::namek)) {
      send_to_char(g, i->character, message);
    } else if (room_flagged(g, char_get_in_room(i->character), room_flag::konack) && room_flagged(g, char_get_in_room(ch), room_flag::konack)) {
      send_to_char(g, i->character, message);
    } else if (room_flagged(g, char_get_in_room(i->character), room_flag::yardrat) && room_flagged(g, char_get_in_room(ch), room_flag::yardrat)) {
      send_to_char(g, i->character, message);
    } else if (room_flagged(g, char_get_in_room(i->character), room_flag::frigid) && room_flagged(g, char_get_in_room(ch), room_flag::frigid)) {
      send_to_char(g, i->character, message);
    } else if (room_flagged(g, char_get_in_room(i->character), room_flag::kanassa) && room_flagged(g, char_get_in_room(ch), room_flag::kanassa)) {
      send_to_char(g, i->character, message);
    } else if (room_flagged(g, char_get_in_room(i->character), room_flag::arlia) && room_flagged(g, char_get_in_room(ch), room_flag::arlia)) {
      send_to_char(g, i->character, message);
    } else if (room_flagged(g, char_get_in_room(i->character), room_flag::aether) && room_flagged(g, char_get_in_room(ch), room_flag::aether)) {
      send_to_char(g, i->character, message);
    }
  }
}

void send_to_imm(GameWorld *g, std::string_view text)
{
  if (text.empty())
    return;

  for (descriptor_data *i : each_desc(g)) {
    if (desc_get_connected(i) != CON_PLAYING) {
      continue;
    }
    if (char_get_admlevel(i->character) == 0) {
      continue;
    }
    if (!char_prf_flagged(g, i->character, pref_flag::log2)) {
      continue;
    }
    if (char_plr_flagged(i->character, player_flag::writing)) {
      continue;
    }
    write_to_output(g, i, "@g[ Log: ");
    write_to_output(g, i, text);
    write_to_output(g, i, " ]@n\n");
  }
  mud_log(text);
}

