#pragma once
#include <array>
#include <vector>
#include <string>
#include <optional>
#include "dbat/registry.hpp"
#include "dbat/consts/types.hpp"
#include "dbat/consts/roomflags.hpp"
#include "dbat/consts/directions.hpp"
#include "dbat/consts/sectortypes.hpp"
#include "dbat/consts/exitflags.hpp"
#include "dbat/extradesc.hpp"

struct room_direction_data {
  std::string general_description; /* When look DIR; empty for none */
  std::string keyword;             /* for open/close; empty for none */

  flag_set<exit_flag> exit_info; /* Exit info			*/
  std::optional<obj_vnum> key{obj_vnum{0}}; /* the key's vnum, or none for no key */
  std::optional<room_vnum> to_room{room_vnum{0}}; /* Where direction leads, if anywhere */
  int dclock{};              /* DC to pick the lock			*/
  int dchide{};              /* DC to find hidden			*/
  int dcskill{};             /* Skill req. to move through exit	*/
  int dcmove{};              /* DC for skill to move through exit	*/
  int failsavetype{};        /* Saving Throw type on skill fail	*/
  int dcfailsave{};          /* DC to save against on fail		*/
  std::optional<room_vnum> failroom{room_vnum{0}};      /* Room # to put char in when fail > 5, if any */
  std::optional<room_vnum> totalfailroom{room_vnum{0}}; /* Room # if char fails save < 5, if any */
};

/* ================== Memory Structure for room ======================= */
struct room_data {
  room_vnum number{};                                    /* Rooms number	(vnum)		      */
  struct zone_data *zone{};                              /* Room zone (for resetting)          */
  int sector_type{};                                     /* sector type (move/hide)            */
  std::string name;                                      /* Rooms name 'You are ...'; empty for none */
  std::string description;                               /* Shown when entered; empty for none */
  ex_desc_list ex_description;                           /* for examine/look */
  std::array<owned<room_direction_data>, NUM_OF_DIRS> dir_option;    /* Directions: the room owns its exits */
  flag_set<room_flag> room_flags;                         /* DEATH,DARK ... etc */

  std::vector<trig_vnum> proto_script{}; /* the triggers it starts with */
  struct script_data *script{};           /* script info for the object         */

  int8_t light{}; /* Number of lightsources in room     */
  SPECIAL(*func){};

  id_list contents; /* the objects lying here, newest first */
  id_list people;   /* the characters here, newest first */

  int timed{};   /* For timed Dt's                     */
  int dmg{};     /* How damaged the room is            */
  int gravity{}; /* What is the level of gravity?      */
  int geffect{}; /* Effect of ground destruction       */
};
/* ====================================================================== */

