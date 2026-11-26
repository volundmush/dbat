#pragma once
#include <array>
#include <string_view>

#include "dbat/extradesc.hpp"
#include "dbat/consts/types.hpp"
#include "dbat/consts/colors.hpp"

// defines
constexpr int MAX_PORTAL_TYPES = 6;
/* For show_obj_to_char 'mode'.	/-- arbitrary */
constexpr int SHOW_OBJ_LONG   = 0;
constexpr int SHOW_OBJ_SHORT  = 1;
constexpr int SHOW_OBJ_ACTION = 2;

constexpr int HIST_LENGTH = 100;

// global variables

// functions
int readIntro(struct char_data *ch, struct char_data *vict);
void introCreate(struct char_data *ch);
void sort_commands(GameWorld *g);
/* the description of the first of list with word among its keywords (a leading . hides the keywords from lists), or null */
const std::string *find_exdesc(std::string_view word, const ex_desc_list &list);
void add_history(GameWorld *g, struct char_data *ch, std::string_view str, int type);
void look_at_room(GameWorld *g, std::optional<room_vnum> target_room, struct char_data *ch, int ignore_brief);
bool perf_skill(int skill);
std::optional<int> search_help(GameWorld *g, std::string_view argument, int level); /* the entry's index, if any */

// commands
ACMD(do_look);
ACMD(do_examine);
ACMD(do_gold);
ACMD(do_score);
ACMD(do_status);
ACMD(do_inventory);
ACMD(do_equipment);
ACMD(do_time);
ACMD(do_weather);
ACMD(do_help);
ACMD(do_who);
ACMD(do_users);
ACMD(do_gen_ps);
ACMD(do_where);
ACMD(do_levels);
ACMD(do_consider);
ACMD(do_diagnose);
ACMD(do_color);
ACMD(do_toggle);
ACMD(do_commands);
ACMD(do_exits);
ACMD(do_autoexit);
ACMD(do_history);
ACMD(do_map);
ACMD(do_rptrans);
ACMD(do_finger);
ACMD(do_perf);
ACMD(do_nickname);
ACMD(do_table);
ACMD(do_play);
ACMD(do_post);
ACMD(do_hand);
ACMD(do_shuffle);
ACMD(do_draw);
ACMD(do_kyodaika);
ACMD(do_mimic);
ACMD(do_rdisplay);
ACMD(do_evolve);
ACMD(do_showoff);
ACMD(do_intro);
ACMD(do_scan);
ACMD(do_toplist);
ACMD(do_whois);
extern const std::array<std::string_view, NUM_COLOR + 1> default_color_choices;

