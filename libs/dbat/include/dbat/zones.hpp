#pragma once
#include <string>
#include <vector>

#include "dbat/consts/types.hpp"
#include "dbat/consts/zoneflags.hpp"

/* structure for the reset commands */
/* A zone command's argument that names nothing, as the zone file writes it */
constexpr int NO_ARG = -1;

struct reset_com {
  char command{}; /* current command                      */

  bool if_flag{}; /* if TRUE: exe only if preceding exe'd */
  int arg1{}; /*                                      */
  int arg2{}; /* Arguments to the command: numbers of whatever family the command names */
  int arg3{}; /*                                      */
  int arg4{};     /* room_max  default 0			*/
  int arg5{};     /* percentages variable                 */
  int line{};     /* line number this command appears on  */
  std::string sarg1; /* V: the global's name             */
  std::string sarg2; /* V: the global's value            */

  /* 
	*  Commands:              *
	*  'M': Read a mobile     *
	*  'O': Read an object    *
	*  'G': Give obj to mob   *
	*  'P': Put obj in obj    *
	*  'G': Obj to char       *
	*  'E': Obj to char equip *
	*  'D': Set state of door *
	*  'T': Trigger command   *
        *  'V': Assign a variable *
   */
};

/* zone definition structure. for the 'zone-table'   */
constexpr int CUR_WORLD_VERSION = 1;
constexpr int CUR_ZONE_VERSION  = 2;

struct zone_data {
  zone_vnum number{};                     /* virtual number of this zone	  */
  std::string name;                       /* name of this zone                  */
  std::string builders;                   /* namelist of builders allowed to modify this zone.		  */
  int lifespan{};                         /* how long between resets (minutes)  */
  int age{};                              /* current age of this zone (minutes) */
  int bot{};                              /* starting number for this zone: of its rooms, objects, mobs and the rest */
  int top{};                              /* upper limit for the zone's numbers, of every family */
  int reset_mode{};                       /* conditions for reset (see below)   */
  int min_level{};                        /* Minimum level to enter zone        */
  int max_level{};                        /* Max Mortal level to enter zone     */
  flag_set<zone_flag> zone_flags;     /* Flags for the zone.                */
  std::vector<reset_com> cmd;             /* the reset commands, ending with an 'S' */

  /*
    * Reset mode:
    *   0: Don't reset, and don't update age.
    *   1: Reset if no PC's are located in zone.
    *   2: Just reset.
    */
};


