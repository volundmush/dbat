/* ************************************************************************
*   File: modify.c                                      Part of CircleMUD *
*  Usage: Run-time modification of game variables                         *
*                                                                         *
*  All rights reserved.  See license.doc for complete information.        *
*                                                                         *
*  Copyright (C) 1993, 94 by the Trustees of the Johns Hopkins University *
*  CircleMUD is based on DikuMUD, Copyright (C) 1990, 1991.               *
************************************************************************ */

#include <array>
#include <algorithm>
#include <cstdlib>

#include "dbat/args.hpp"
#include "dbat/modify.hpp"
#include "dbat/utils.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/handler.hpp"
#include "dbat/db.hpp"
#include "dbat/comm.hpp"
#include "dbat/spells.hpp"
#include "dbat/mail.hpp"
#include "dbat/boards.hpp"
#include "dbat/improved-edit.hpp"
#include "dbat/olc/session.hpp"
#include "dbat/tedit.hpp"
#include "dbat/shop.hpp"
#include "dbat/guild.hpp"
#include "dbat/spell_parser.hpp"
#include "dbat/dg_olc.hpp"
#include "dbat/config.hpp"
#include "dbat/hedit.hpp"
#include "dbat/game_world.hpp"

/* Every ~ in s made a space: the world files end their texts with one */
void smash_tilde(std::string &s) { std::ranges::replace(s, '~', ' '); }

static void playing_string_cleanup(GameWorld *g, struct descriptor_data *d, int action);
static void exdesc_string_cleanup(GameWorld *g, struct descriptor_data *d, int action);

/* Starts the editor on target, with the text there now, which is also kept to put back if the edit is aborted. */
void string_edit_begin(struct descriptor_data *d, std::string *target, size_t len)
{
  d->str       = target;
  d->edit_text = *target;
  d->backstr   = *target;
  d->max_str   = len;
}

/* Starts writing to writeto: string_edit_begin(), as a player who is writing (mailto is the letter's recipient). */
void string_write(struct descriptor_data *d, std::string *writeto, size_t len, long mailto)
{
  if (d->character && !char_is_npc(d->character))
    char_plr_set(d->character, player_flag::writing, true);

  string_edit_begin(d, writeto, len);
  d->mail_to = mailto;
}

/* A line typed into the text editor (d->str): text to add, an editor command, or "@" alone to end it */
void string_add(GameWorld *g, struct descriptor_data *d, std::string_view typed)
{
  std::string line(typed);
  delete_doubledollar(line);
  smash_tilde(line);
  std::ranges::replace(line, '#', ' '); /* a world file's records start with one */

  int action = line == "@" ? STRINGADD_SAVE : improved_editor_execute(g, d, line);
  if (action == STRINGADD_ACTION)
    return;

  std::string &text = d->edit_text;
  if (action != STRINGADD_OK)
    /* nothing to add */;
  else if (text.empty()) {
    if (line.size() + 3 > d->max_str) { /* \r\n\0 */
      send_to_char(g, d->character, "String too long - Truncated.\r\n");
      text = line.substr(0, d->max_str - 3) + "\r\n";
    } else
      text = line;
  } else if (line.size() + text.size() + 3 > d->max_str) { /* \r\n\0 */
    send_to_char(g, d->character, "String too long.  Last line skipped.\r\n");
    action = STRINGADD_ACTION; /* No appending \r\n\0, but still let them save. */
  } else
    text += line;

  /*
   * Common cleanup code.
   */
  switch (action) {
    case STRINGADD_ABORT:
      switch (desc_get_connected(d)) {
        case CON_CEDIT:
        case CON_TEDIT:
        case CON_NEWSEDIT:
        case CON_REDIT:
        case CON_MEDIT:
        case CON_OEDIT:
        case CON_IEDIT:
        case CON_EXDESC:
        case CON_TRIGEDIT:
        case CON_HEDIT:
          *d->str = d->backstr; /* what was there before */
          d->backstr.clear();
          d->str = nullptr;
          break;
        case CON_PLAYING:
          /* all CON_PLAYING are handled below in playing_string_cleanup */
          break;

        default:
          mud_log("SYSERR: string_add: Aborting write from unknown origin.");
          break;
      }
      break;
    case STRINGADD_SAVE:
      if (text.empty())
        text = "Nothing.\r\n";
      *d->str = text; /* the cleanup below may read it from there */
      d->backstr.clear();
      break;
    case STRINGADD_ACTION:
      break;
  }

  /* Ok, now final cleanup. */

  if (action == STRINGADD_SAVE || action == STRINGADD_ABORT) {
    /* the editor that opened the text editor goes on from it; so does whatever opened it outside an editor */
    struct not_editors_entry {
      int state{};
      void (*done)(GameWorld *g, struct descriptor_data *dsc, int todo){};
    };
    static constexpr auto NOT_EDITORS = std::to_array<not_editors_entry>({
        {CON_EXDESC,   exdesc_string_cleanup },
        {CON_PLAYING,  playing_string_cleanup},
        {CON_NEWSEDIT, news_string_cleanup   },
    });

    if (d->olc)
      d->olc->text_done(g, d, action);
    for (const auto &row : NOT_EDITORS)
      if (desc_get_connected(d) == row.state)
        row.done(g, d, action);

    /* Common post cleanup code. */
    d->str = nullptr;
    d->edit_text.clear();
    d->mail_to = 0;
    d->max_str = 0;
    if (d->character && !char_is_npc(d->character)) {
      char_plr_set(d->character, player_flag::mailing, false);
      char_plr_set(d->character, player_flag::writing, false);
    }
  } else if (action != STRINGADD_ACTION && text.size() + 3 <= d->max_str) /* 3 = \r\n\0 */
    text += "\r\n";
}

static void playing_string_cleanup(GameWorld *g, struct descriptor_data *d, int action)
{
  if (char_plr_flagged(d->character, player_flag::mailing)) {
    if (action == STRINGADD_SAVE && !d->edit_text.empty()) {
      store_mail(g, d->mail_to, char_get_idnum(d->character), d->edit_text);
      write_to_output(g, d, "Message sent!\r\n");
      notify_if_playing(g, d->character, d->mail_to);
    } else {
      write_to_output(g, d, "Mail aborted.\r\n");
    }
    d->draft.clear(); /* store_mail() keeps its own copy */
  }

  if (char_plr_flagged(d->character, player_flag::writing)) {
    if (d->mail_to >= BOARD_MAGIC) {
      struct board_info *board = locate_board(g, obj_vnum{d->mail_to - BOARD_MAGIC});

      if (action == STRINGADD_ABORT) {
        if (board_discard_message(board, d->str))
          write_to_output(g, d, "Post aborted.\r\n");
        else
          write_to_output(g, d, "Unable to find your message to delete it!\r\n");
      } else {
        write_to_output(g, d, "\r\nPost saved.\r\n");
        save_board(g, board);
      }
    }

    /* hm... I wonder what happens when you can't finish writing a note */
  }
}

static void exdesc_string_cleanup(GameWorld *g, struct descriptor_data *d, int action)
{
  if (action == STRINGADD_ABORT)
    write_to_output(g, d, "Description aborted.\r\n");

  write_to_output(g, d, CONFIG_MENU);
  desc_set_connected(d, CON_MENU);
}

/* *********************************************************************
   *  Modification of character skills                                 *
   ********************************************************************* */

ACMD(do_skillset)
{
  struct char_data *vict;
  int skill, value, i = 0, qend;

  std::string_view rest = argument;
  std::string name      = take_arg(rest);

  if (name.empty()) { /* no arguments. print an informative text */
    send_to_char(g, ch, "Syntax: skillset <name> '<skill>' <value>\r\nSkill being one of the following:\r\n");
    for (qend = 0, i = 0; i < SKILL_TABLE_SIZE; i++) {
      if (g->spell_info[i].name == unused_spellname) /* This is valid. */
        continue;
      send_to_char(g, ch, "{:>18}", g->spell_info[i].name);
      if (qend++ % 4 == 3)
        send_to_char(g, ch, "\r\n");
    }
    if (qend % 4 != 0)
      send_to_char(g, ch, "\r\n");
    return;
  }

  if (!(vict = get_char_vis(g, ch, name, nullptr, find_flag::char_world))) {
    send_to_char(g, ch, CONFIG_NOPERSON);
    return;
  }
  if (char_is_npc(vict)) {
    send_to_char(g, ch, "NPCs don't have skills.\r\n");
    return;
  }
  rest = skip_spaces(rest);

  /* If there is no chars in argument */
  if (rest.empty()) {
    std::string text = "\r\nSkills:\r\n";

    text += print_skills_by_type(g, vict, skill_kind::skill, "");
    text += "\r\nSpells:\r\n";
    text += print_skills_by_type(g, vict, skill_kind::spell, "");
    if (CONFIG_ENABLE_LANGUAGES) {
      text += "\r\nLanguages:\r\n";
      text += print_skills_by_type(g, vict, skill_kind::skill | skill_kind::lang, "");
    }
    send_to_char(g, ch, text);
    return;
  }

  if (rest[0] != '\'') {
    send_to_char(g, ch, "Skill must be enclosed in: ''\r\n");
    return;
  }
  /* Locate the closing quote; the magic words between are lowercased */
  size_t close = rest.find('\'', 1);
  if (close == std::string_view::npos) {
    send_to_char(g, ch, "Skill must be enclosed in: ''\r\n");
    return;
  }
  std::string skillname(rest.substr(1, close - 1));
  for (char &c : skillname)
    c = tolower(c);
  if ((skill = find_skill_num(g, skillname, skill_kind::skill)) <= 0) {
    send_to_char(g, ch, "Unrecognized skill.\r\n");
    return;
  }
  rest.remove_prefix(close + 1); /* skip to next parameter */
  std::string buf = take_arg(rest);

  if (buf.empty()) {
    send_to_char(g, ch, "Learned value expected.\r\n");
    return;
  }
  value = parse_int(buf);
  if (value < 0) {
    send_to_char(g, ch, "Minimum value for learned is 0.\r\n");
    return;
  }

  /*
   * find_skill_num() guarantees a valid spell_info[] index, or -1, and we
   * checked for the -1 above so we are safe here.
   */
  char_set_skills_base(vict, skill, value);
  mudlog(g, LOG_BRF, ADMLVL_IMMORT, true, "skillset: {} changed {}'s '{}' to {:d}.", char_get_name(ch), char_get_name(vict), g->spell_info[skill].name, value);
  send_to_char(g, ch, "You change {}'s {} to {:d}.\r\n", char_get_name(vict), g->spell_info[skill].name, value);
}
