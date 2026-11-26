#pragma once
#include <array>
#include <string>
#include "dbat/consts/types.hpp"
#include "dbat/consts/maximums.hpp"
#include "dbat/characters.hpp"

/*
 * The game configuration structure used for configurating the game play 
 * variables.
 */
struct game_data {
  bool pk_allowed{};         /* Is player killing allowed? 	  */
  bool pt_allowed{};         /* Is player thieving allowed?	  */
  int level_can_shout{};     /* Level player must be to shout.	  */
  int holler_move_cost{};    /* Cost to holler in move points.	  */
  int tunnel_size{};         /* Number of people allowed in a tunnel.*/
  int max_exp_gain{};        /* Maximum experience gainable per kill.*/
  int max_exp_loss{};        /* Maximum experience losable per death.*/
  int max_npc_corpse_time{}; /* Num tics before NPC corpses decompose*/
  int max_pc_corpse_time{};  /* Num tics before PC corpse decomposes.*/
  int idle_void{};           /* Num tics before PC sent to void(idle)*/
  int idle_rent_time{};      /* Num tics before PC is autorented.	  */
  int idle_max_level{};      /* Level of players immune to idle.     */
  bool dts_are_dumps{};      /* Should items in dt's be junked?	  */
  bool load_into_inventory{}; /* Objects load in immortals inventory. */
  bool track_through_doors{}; /* Track through doors while closed?    */
  int level_cap{};           /* You cannot level to this level       */
  bool stack_mobs{};         /* Turn mob stacking on                 */
  bool stack_objs{};         /* Turn obj stacking on                 */
  bool mob_fighting{};       /* Allow mobs to attack other mobs.     */
  std::string OK{};          /* When player receives 'Okay.' text.	  */
  std::string NOPERSON{};    /* 'No-one by that name here.'	  */
  std::string NOEFFECT{};    /* 'Nothing seems to happen.'	          */
  bool disp_closed_doors{};  /* Display closed doors in autoexit?	  */
  bool reroll_player{};      /* Players can reroll stats on creation */
  int initial_points{};      /* Initial points pool size		  */
  bool enable_compression{}; /* Enable MCCP2 stream compression      */
  bool enable_languages{};   /* Enable spoken languages              */
  bool all_items_unique{};   /* Treat all items as unique 		  */
  float exp_multiplier{};    /* Experience gain  multiplier	  */
};

/*
 * The rent and crashsave options.
 */
struct crash_save_data {
  bool free_rent{};         /* Should the MUD allow rent for free?  */
  int max_obj_save{};       /* Max items players can rent.          */
  int min_rent_cost{};      /* surcharge on top of item costs.	  */
  bool auto_save{};         /* Does the game automatically save ppl?*/
  int autosave_time{};      /* if auto_save=TRUE, how often?        */
  int crash_file_timeout{}; /* Life of crashfiles and idlesaves.    */
  int rent_file_timeout{};  /* Lifetime of normal rent files in days*/
};

/*
 * The room numbers. 
 */
struct room_numbers {
  room_vnum mortal_start_room{}; /* vnum of room that mortals enter at.  */
  room_vnum immort_start_room{}; /* vnum of room that immorts enter at.  */
  room_vnum frozen_start_room{}; /* vnum of room that frozen ppl enter.  */
  std::optional<room_vnum> donation_room_1{room_vnum{0}}; /* vnum of donation room #1, if any */
  std::optional<room_vnum> donation_room_2{room_vnum{0}}; /* vnum of donation room #2, if any */
  std::optional<room_vnum> donation_room_3{room_vnum{0}}; /* vnum of donation room #3, if any */
};

/*
 * The game operational constants.
 */
struct game_operation {
  uint16_t DFLT_PORT{};     /* The default port to run the game.  */
  std::string DFLT_IP{};    /* Bind to all interfaces.		  */
  std::string DFLT_DIR{};   /* The default directory (lib).	  */
  std::string LOGNAME{};    /* The file to log messages to.	  */
  int max_playing{};        /* Maximum number of players allowed. */
  int max_filesize{};       /* Maximum size of misc files.	  */
  int max_bad_pws{};        /* Maximum number of pword attempts.  */
  bool siteok_everyone{};   /* Everyone from all sites are SITEOK.*/
  bool nameserver_is_slow{}; /* Is the nameserver slow or fast?	  */
  bool use_new_socials{};   /* Use new or old socials file ?      */
  bool auto_save_olc{};     /* Does OLC save to disk right away ? */
  std::string MENU{};       /* The MAIN MENU.			  */
  std::string WELC_MESSG{}; /* The welcome message.		  */
  std::string START_MESSG{}; /* The start msg for new characters.  */
  int imc_enabled{};        /**< Is connection to IMC allowed ? */
};

/*
 * The Autowizard options.
 */
struct autowiz_data {
  bool use_autowiz{};    /* Use the autowiz feature?		*/
  int min_wizlist_lev{}; /* Minimun level to show on wizlist.	*/
};

/* This is for the tick system.
 *
 */

struct tick_data {
  int pulse_violence{};
  int pulse_mobile{};
  int pulse_zone{};
  int pulse_autosave{};
  int pulse_idlepwd{};
  int pulse_sanity{};
  int pulse_usage{};
  int pulse_timesave{};
  int pulse_current{};
};

/*
 * The character advancement (leveling) options.
 */
struct advance_data {
  bool allow_multiclass{}; /* Allow advancement in multiple classes     */
  bool allow_prestige{};  /* Allow advancement in prestige classes     */
};

/*
 * The new character creation method options.
 */
struct creation_data {
  int method{}; /* What method to use for new character creation */
};

/*
 * The main configuration structure;
 */
struct config_data {
  std::string CONFFILE{};            /* config file path	 */
  struct game_data play{};           /* play related config   */
  struct crash_save_data csd{};      /* rent and save related */
  struct room_numbers room_nums{};   /* room numbers          */
  struct game_operation operation{}; /* basic operation       */
  struct autowiz_data autowiz{};     /* autowiz related stuff */
  struct advance_data advance{};     /* char advancement stuff */
  struct tick_data ticks{};          /* game tick stuff 	 */
  struct creation_data creation{};   /* char creation method	 */
};

/*******************  Config macros *********************/

#define CONFIG_CONFFILE g->config_info.CONFFILE

#define CONFIG_PK_ALLOWED             g->config_info.play.pk_allowed
#define CONFIG_PT_ALLOWED             g->config_info.play.pt_allowed
#define CONFIG_LEVEL_CAN_SHOUT        g->config_info.play.level_can_shout
#define CONFIG_HOLLER_MOVE_COST       g->config_info.play.holler_move_cost
#define CONFIG_TUNNEL_SIZE            g->config_info.play.tunnel_size
#define CONFIG_MAX_EXP_GAIN           g->config_info.play.max_exp_gain
#define CONFIG_MAX_EXP_LOSS           g->config_info.play.max_exp_loss
#define CONFIG_MAX_NPC_CORPSE_TIME    g->config_info.play.max_npc_corpse_time
#define CONFIG_MAX_PC_CORPSE_TIME     g->config_info.play.max_pc_corpse_time
#define CONFIG_IDLE_VOID              g->config_info.play.idle_void
#define CONFIG_IDLE_RENT_TIME         g->config_info.play.idle_rent_time
#define CONFIG_IDLE_MAX_LEVEL         g->config_info.play.idle_max_level
#define CONFIG_DTS_ARE_DUMPS          g->config_info.play.dts_are_dumps
#define CONFIG_LOAD_INVENTORY         g->config_info.play.load_into_inventory
#define CONFIG_TRACK_T_DOORS          g->config_info.play.track_through_doors
#define CONFIG_LEVEL_CAP              g->config_info.play.level_cap
#define CONFIG_STACK_MOBS             g->config_info.play.stack_mobs
#define CONFIG_STACK_OBJS             g->config_info.play.stack_objs
#define CONFIG_MOB_FIGHTING           g->config_info.play.mob_fighting
#define CONFIG_OK                     g->config_info.play.OK
#define CONFIG_NOPERSON               g->config_info.play.NOPERSON
#define CONFIG_NOEFFECT               g->config_info.play.NOEFFECT
#define CONFIG_DISP_CLOSED_DOORS      g->config_info.play.disp_closed_doors
#define CONFIG_REROLL_PLAYER_CREATION g->config_info.play.reroll_player
#define CONFIG_INITIAL_POINTS_POOL    g->config_info.play.initial_points
#define CONFIG_ENABLE_COMPRESSION     g->config_info.play.enable_compression
#define CONFIG_ENABLE_LANGUAGES       g->config_info.play.enable_languages
#define CONFIG_ALL_ITEMS_UNIQUE       g->config_info.play.all_items_unique
#define CONFIG_EXP_MULTIPLIER         g->config_info.play.exp_multiplier

/** Crash Saves **/
#define CONFIG_FREE_RENT     g->config_info.csd.free_rent
#define CONFIG_MAX_OBJ_SAVE  g->config_info.csd.max_obj_save
#define CONFIG_MIN_RENT_COST g->config_info.csd.min_rent_cost
#define CONFIG_AUTO_SAVE     g->config_info.csd.auto_save
#define CONFIG_AUTOSAVE_TIME g->config_info.csd.autosave_time
#define CONFIG_CRASH_TIMEOUT g->config_info.csd.crash_file_timeout
#define CONFIG_RENT_TIMEOUT  g->config_info.csd.rent_file_timeout

/** Room Numbers **/
#define CONFIG_MORTAL_START   g->config_info.room_nums.mortal_start_room
#define CONFIG_IMMORTAL_START g->config_info.room_nums.immort_start_room
#define CONFIG_FROZEN_START   g->config_info.room_nums.frozen_start_room
#define CONFIG_DON_ROOM_1     g->config_info.room_nums.donation_room_1
#define CONFIG_DON_ROOM_2     g->config_info.room_nums.donation_room_2
#define CONFIG_DON_ROOM_3     g->config_info.room_nums.donation_room_3
#define CONFIG_DEATH_START    g->config_info.room_nums.death_start_room

/** Game Operation **/
#define CONFIG_DFLT_PORT    g->config_info.operation.DFLT_PORT
#define CONFIG_DFLT_IP      g->config_info.operation.DFLT_IP
#define CONFIG_MAX_PLAYING  g->config_info.operation.max_playing
#define CONFIG_MAX_FILESIZE g->config_info.operation.max_filesize
#define CONFIG_MAX_BAD_PWS  g->config_info.operation.max_bad_pws
#define CONFIG_SITEOK_ALL   g->config_info.operation.siteok_everyone
#define CONFIG_OLC_SAVE     g->config_info.operation.auto_save_olc
#define CONFIG_NEW_SOCIALS  g->config_info.operation.use_new_socials
#define CONFIG_NS_IS_SLOW   g->config_info.operation.nameserver_is_slow
#define CONFIG_DFLT_DIR     g->config_info.operation.DFLT_DIR
#define CONFIG_LOGNAME      g->config_info.operation.LOGNAME
#define CONFIG_MENU         g->config_info.operation.MENU
#define CONFIG_WELC_MESSG   g->config_info.operation.WELC_MESSG
#define CONFIG_START_MESSG  g->config_info.operation.START_MESSG

/** Autowiz **/
#define CONFIG_USE_AUTOWIZ     g->config_info.autowiz.use_autowiz
#define CONFIG_MIN_WIZLIST_LEV g->config_info.autowiz.min_wizlist_lev

/** Character Advancement **/
#define CONFIG_ALLOW_MULTICLASS g->config_info.advance.allow_multiclass
#define CONFIG_ALLOW_PRESTIGE   g->config_info.advance.allow_prestige

/** For tick system **/
#define CONFIG_PULSE_VIOLENCE g->config_info.ticks.pulse_violence
#define CONFIG_PULSE_MOBILE   g->config_info.ticks.pulse_mobile
#define CONFIG_PULSE_ZONE     g->config_info.ticks.pulse_zone
#define CONFIG_PULSE_AUTOSAVE g->config_info.ticks.pulse_autosave
#define CONFIG_PULSE_IDLEPWD  g->config_info.ticks.pulse_idlepwd
#define CONFIG_PULSE_SANITY   g->config_info.ticks.pulse_sanity
#define CONFIG_PULSE_USAGE    g->config_info.ticks.pulse_usage
#define CONFIG_PULSE_TIMESAVE g->config_info.ticks.pulse_timesave
#define CONFIG_PULSE_CURRENT  g->config_info.ticks.pulse_current

/** Character Creation Method **/
#define CONFIG_CREATION_METHOD g->config_info.creation.method

/* GAME PLAY OPTIONS */

// global variables
extern const int level_can_shout, holler_move_cost, CURRENT_ERA;
extern const bool pk_allowed, pt_allowed;

extern const int tunnel_size, max_exp_gain, max_exp_loss, max_npc_corpse_time, max_pc_corpse_time;

extern const int idle_void, idle_rent_time, idle_max_level, pulse_violence;
extern const bool dts_are_dumps;

extern const int pulse_zone, pulse_mobile, pulse_autosave, pulse_idlepwd, pulse_sanity, pulse_usage;
extern const int pulse_timesave, pulse_current;
extern const bool load_into_inventory;

extern const std::string_view OK, NOPERSON, NOEFFECT;

extern const int level_cap;
extern const bool track_through_doors, show_obj_stacking, show_mob_stacking, mob_fighting;

extern const int max_obj_save, min_rent_cost, autosave_time;
extern const bool free_rent, auto_save;

extern const bool auto_pwipe, selfdelete_fastwipe;

extern const std::array<pclean_criteria_data, 7> pclean_criteria;

extern const room_vnum mortal_start_room, immort_start_room, frozen_start_room;

extern const std::optional<room_vnum> donation_room_1, donation_room_2, donation_room_3;

extern const uint16_t DFLT_PORT;

extern const std::string_view DFLT_IP, DFLT_DIR, LOGNAME, MENU, WELC_MESSG, START_MESSG; /* DFLT_IP and LOGNAME: empty for none */

extern const int max_playing, max_filesize, max_bad_pws;
extern const bool siteok_everyone, nameserver_is_slow;

extern const int min_wizlist_lev, initial_points;
extern const bool auto_save_olc, use_new_socials, use_autowiz;

extern const obj_vnum portal_object;

extern const bool disp_closed_doors, reroll_status, allow_multiclass, allow_prestige;

extern const int method;
extern const bool enable_compression, enable_languages, all_items_unique;

extern const int crash_file_timeout, rent_file_timeout;

