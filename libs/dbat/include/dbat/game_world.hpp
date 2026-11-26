#pragma once
#include <array>
#include <deque>
#include <string>
#include <vector>
#include <ctime>

#include "dbat/consts/types.hpp"
#include "dbat/help.hpp"
#include "dbat/registry.hpp"
#include "dbat/rooms.hpp"
#include "dbat/guild.hpp"
#include "dbat/characters.hpp"
#include "dbat/index.hpp"
#include "dbat/objects.hpp"
#include "dbat/shop.hpp"
#include "dbat/ban.hpp"
#include "dbat/config.hpp"
#include "dbat/dg_scripts.hpp"
#include "dbat/feats.hpp"
#include "dbat/house.hpp"
#include "dbat/mail.hpp"
#include "dbat/maputils.hpp"
#include "dbat/net/platform.hpp"
#include "dbat/context_help.hpp"
#include "dbat/spells.hpp"
#include "dbat/weather.hpp"
#include "dbat/zones.hpp"

/* The state of one running game. */
/* A zone's files of one kind (SL_*, genolc.hpp) that OLC changed and hasn't saved yet */
struct save_list_data {
  zone_vnum zone{};
  int type{};
};

struct GameWorld {
  /* Entities and their prototypes */
  vnum_table<room_data, room_vnum> rooms; /* all rooms, by vnum */
  id_table<char_data> characters;         /* every NPC and PC in the game, by id */
  id_table<obj_data> objects;             /* every object in the game, by id */
  std::vector<struct obj_data *> extracted_objects; /* out of the game, waiting for finish_extractions() */
  id_table<char_data> affect_list;                  /* everyone with an affect to wear off, newest first */
  id_table<char_data> combat_list;                  /* everyone fighting, newest first */
  vnum_table<mob_index_data, mob_vnum> mob_index; /* mob prototypes, by vnum */
  vnum_table<char_data, mob_vnum> mob_proto;
  long max_mob_id{};
  vnum_table<obj_index_data, obj_vnum> obj_index; /* object prototypes, by vnum */
  vnum_table<obj_data, obj_vnum> obj_proto;
  long max_obj_id{};
  struct obj_unique_hash_elem **obj_unique_hash_pools{};
  int mob_specials_used{};
  int number_of_assassins{};
  bool xap_objs{};

  /* Zones */
  vnum_table<zone_data, zone_vnum> zones; /* in vnum order */
  std::deque<zone_vnum> reset_q;          /* zones waiting to reset, first come first served */

  /* Shops and guilds */
  vnum_table<shop_data, shop_vnum> shops;    /* in vnum order */
  vnum_table<guild_data, guild_vnum> guilds; /* in vnum order */
  int cmd_say{}, cmd_tell{}, cmd_emote{}, cmd_slap{}, cmd_puke{};

  /* Scripts */
  vnum_table<trig_index_data, trig_vnum> trig_index; /* each entry holds its trigger as proto */
  id_table<trig_data> triggers;                 /* every trigger attached to something */
  long max_trig_id{};                           /* the last id given to a trigger */
  std::vector<struct trig_data *> extracted_triggers; /* waiting for free_extracted_triggers() */
  struct dg_run_ctx dg_ctx{};
  bool dg_owner_purged{};
  int dg_eval_depth{}; /* how deeply nested the expression being evaluated is */
  int dg_act_check{};
  int script_depth{}; /* How many scripts are running inside each other */
  bool warned_mob_lookup{};
  bool warned_obj_lookup{};
  struct queue *event_q{};

  /* Players */
  struct player_index_element *player_table{};
  int top_of_p_table{};
  int top_of_p_file{};
  long top_idnum{};

  /* Connections and the server */
  id_table<descriptor_data> descriptors; /* every connection, by desc_num */
  int buf_large_in_use{};                                  /* connections with a large output buffer */
  int buf_largecount{}, buf_overflows{}, buf_switches{}; /* the most at once, texts cut short, and growths */
  int max_players{};
  net::socket listener; /* where new connections come in */
  uint16_t port{};
  bool fCopyOver{};
  std::vector<std::string> launch_args; /* how and where this process started, for a copyover to do the same */
  std::string launch_dir;
  int last_desc{};
  int circle_shutdown{}, circle_reboot{}, circle_restrict{};
  int copyover_timer{};
  time_t boot_time{};
  unsigned long pulse{};
  int mins_since_crashsave{};
  std::string last_act_message;

  /* Run modes */
  int mini_mud{}, no_mail{}, no_rent_check{}, no_specials{}, scheck{};

  /* Time, weather and randomness */
  struct time_info_data time_info{};
  struct weather_data weather_info{};
  unsigned long rng_seed{};
  time_t pinned_time{}; /* When non-zero, what game_now() returns. Only tests set it. */

  /* Configuration, loaded at boot and edited with cedit */
  struct config_data config_info{};
  float exp_multiplier{};
  room_vnum r_mortal_start_room{}, r_immort_start_room{}, r_frozen_start_room{};
  std::string level_version; /* up to READ_SIZE - 1 */
  int level_vernum{};
  std::array<std::array<int, NUM_CLASSES>, SAVING_WILL + 1> save_classes{};
  std::array<int, NUM_CLASSES> basehit_classes{};

  /* Commands, skills and feats */
  struct command_info *complete_cmd_info{};
  int *cmd_sort_info{};
  std::array<spell_info_type, SKILL_TABLE_SIZE> spell_info{};
  std::array<int, SKILL_TABLE_SIZE> spell_sort_info{};
  std::array<feat_info, NUM_FEATS_DEFINED> feat_list{};
  std::array<int, MAX_FEATS> feat_sort_info{};
  struct disabled_data *disabled_first{};
  struct social_messg *soc_mess_list{};
  int top_of_socialt{};

  /* Text loaded at boot */
  /* The text files shown as they are: empty if one couldn't be read */
  std::string background, credits, handbook, help, ihelp, immlist, imotd, info;
  std::string motd, news, policies, wizlist, GREETANSI, GREETINGS;
  std::vector<help_index_element> help_table; /* in keyword order */
  std::array<std::string, NUM_CONTEXTS> context_help_list; /* "" for none */

  /* Boards, mail, houses and bans */
  struct board_info *bboards{};
  time_t BOARDNEWBUI{}, BOARDNEWCOD{}, BOARDNEWDUO{}, BOARDNEWIMM{}, BOARDNEWMORT{};
  std::vector<mail_letter> mail; /* the letters waiting, in the order they were sent */
  std::array<house_control_rec, MAX_HOUSES> house_control{};
  int num_of_houses{};
  struct ban_list_element *ban_list{};
  std::vector<std::string> invalid_list; /* at most MAX_INVALID_NAMES - 1 */
  struct assembly_data *g_pAssemblyTable{};
  long g_lNumAssemblies{};

  /* Dragon balls and wishes */
  int SHENRON{}, DRAGONC{}, dballtime{}, WISHTIME{};
  std::optional<room_vnum> DRAGONR{room_vnum{0}}; /* where Shenron was summoned */
  zone_vnum DRAGONZ{};
  std::array<int, 2> WISH{};
  int32_t EDRAGON_uid{}; /* the summoned Shenron, by id */
  std::optional<room_vnum> SHADOW_DRAGON1{room_vnum{0}}, SHADOW_DRAGON2{room_vnum{0}}, SHADOW_DRAGON3{room_vnum{0}}, SHADOW_DRAGON4{room_vnum{0}},
      SHADOW_DRAGON5{room_vnum{0}}, SHADOW_DRAGON6{room_vnum{0}}, SHADOW_DRAGON7{room_vnum{0}}; /* where each is, none when not loaded */

  /* Other game events and counters */
  int ERAPLAYERS{}, HEDITS{}, HIGHPCOUNT{}, LASTNEWS{}, LASTPAYTYPE{}, MAJIN_ALLOWED{}, MOON_UP{}, PCOUNT{};
  int SAIYAN_ALLOWED{}, SELFISHMETER{}, TOPCOUNTDOWN{}, TOPLOADED{}, TOP_OF_NEWS{};
  time_t INTERESTTIME{}, LASTINTEREST{}, LASTPAYOUT{}, NEWSUPDATE{}, PCOUNTDATE{}, PCOUNTDAY{};
  std::array<std::string, 25> topname;
  std::array<int64_t, 25> toppoint{};

  /* Auctions */
  int32_t ch_selling_uid{}, ch_buying_uid{}; /* by id, as entities refer to each other */
  int32_t obj_selling_uid{};
  int aucstat{}, curbid{};

  /* Pathfinding and map display */
  struct bfs_queue_struct *bfs_queue_head{}, *bfs_queue_tail{};
  std::array<std::array<std::optional<room_vnum>, MAP_COLS + 1>, MAP_ROWS + 1> mapnums{}; /* none where the map has no room */

  /* OLC and bookkeeping */
  std::vector<save_list_data> save_list; /* what OLC changed and hasn't saved, oldest first */
  int extractions_pending{};

  /* The zone clock */
  int zone_update_timer{};
};

GameWorld *game_world_create(void);

/* Frees only the GameWorld. Its contents belong to destroy_db() or whoever else built them. */
void game_world_destroy(GameWorld *g);

/* Frees everything a booted game owns, except the GameWorld itself. */
void game_world_free_contents(GameWorld *g);

/* The current wall-clock time, as the game sees it. */
time_t game_now(const GameWorld *g);

