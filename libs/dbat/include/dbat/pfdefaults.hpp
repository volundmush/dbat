#pragma once
#include "dbat/consts/types.hpp"

/*
  ascii pfile variable defaults

  WARNING:  Do not change the values below if you've got existing ascii
  player files you don't want to screw up.  See the documentation
  included in the ascii pfiles distribution for more information.
*/

constexpr int PFDEF_SEX             = 0;
constexpr int PFDEF_SIZE            = -1;
constexpr int PFDEF_CLASS           = 0;
constexpr int PFDEF_LEVEL           = 0;
constexpr room_vnum PFDEF_HOMETOWN  {room_vnum{0}};
constexpr int PFDEF_HEIGHT          = 0;
constexpr int PFDEF_WEIGHT          = 0;
constexpr int PFDEF_ALIGNMENT       = 0;
constexpr int PFDEF_PLRFLAGS        = 0;
constexpr int PFDEF_AFFFLAGS        = 0;
constexpr int PFDEF_SAVETHROW       = 0;
constexpr room_vnum PFDEF_LOADROOM  {room_vnum{300}};
constexpr int PFDEF_INVISLEV        = 0;
constexpr int PFDEF_FREEZELEV       = 0;
constexpr int PFDEF_WIMPLEV         = 0;
constexpr int PFDEF_POWERATT        = 0;
constexpr int PFDEF_COMBATEXP       = 0;
constexpr int PFDEF_CONDITION       = 0;
constexpr int PFDEF_BADPWS          = 0;
constexpr int PFDEF_PREFFLAGS       = 0;
constexpr int PFDEF_PRACTICES       = 0;
constexpr int PFDEF_GOLD            = 0;
constexpr int PFDEF_BANK            = 0;
constexpr int PFDEF_EXP             = 0;
constexpr int PFDEF_ACCURACY        = 0;
constexpr int PFDEF_DAMAGE          = 0;
constexpr int PFDEF_AC              = 0;
constexpr int PFDEF_STR             = 0;
constexpr int PFDEF_DEX             = 0;
constexpr int PFDEF_INT             = 0;
constexpr int PFDEF_WIS             = 0;
constexpr int PFDEF_CON             = 0;
constexpr int PFDEF_CHA             = 0;
constexpr int PFDEF_HIT             = 0;
constexpr int PFDEF_MAXHIT          = 0;
constexpr int PFDEF_MANA            = 0;
constexpr int PFDEF_MAXMANA         = 0;
constexpr int PFDEF_KI              = 0;
constexpr int PFDEF_MAXKI           = 0;
constexpr int PFDEF_MOVE            = 0;
constexpr int PFDEF_MAXMOVE         = 0;
constexpr int PFDEF_BASEPL          = 0;
constexpr int PFDEF_BASEKI          = 0;
constexpr int PFDEF_BASEST          = 0;
constexpr int PFDEF_INTRO           = 0;
constexpr room_vnum PFDEF_DROOM     {room_vnum{0}};
constexpr int PFDEF_HUNGER          = 0;
constexpr int PFDEF_THIRST          = 0;
constexpr int PFDEF_DRUNK           = 0;
constexpr int PFDEF_RACE            = 0;
constexpr int PFDEF_HAIRL           = 0;
constexpr int PFDEF_HAIRC           = 0;
constexpr int PFDEF_HAIRS           = 0;
constexpr int PFDEF_SKIN            = 0;
constexpr int PFDEF_EYE             = 0;
constexpr int PFDEF_DISTFEA         = 0;
constexpr room_vnum PFDEF_RADAR1    {room_vnum{0}};
constexpr room_vnum PFDEF_RADAR2    {room_vnum{0}};
constexpr room_vnum PFDEF_RADAR3    {room_vnum{0}};
constexpr int PFDEF_SHIP            = 0;
constexpr int PFDEF_SHIPROOM        = 0;
constexpr int PFDEF_LPLAY           = 0;
constexpr int PFDEF_BOARD           = 0;
constexpr int PFDEF_SPEAKING        = 0;
constexpr std::optional<zone_vnum> PFDEF_OLC = std::nullopt;
constexpr int PFDEF_FEAT_POINTS     = 0;
constexpr int PFDEF_CRANK           = 0;
constexpr int PFDEF_ETHIC_ALIGNMENT = 0;
constexpr int PFDEF_MURDER          = 0;
constexpr int PFDEF_GAUNTLET        = 0;

