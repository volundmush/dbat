#pragma once
#include "dbat/consts/types.hpp"
#include "dbat/consts/assemblytypes.hpp"

typedef struct assembly_data ASSEMBLY;
typedef struct component_data COMPONENT;

/* ******************************************************************** *
 * Structure definitions.                                              *
 * ******************************************************************** */

/* Assembly structure definition. */
struct assembly_data {
  obj_vnum lVnum{};                     /* Vnum of the object assembled. */
  long lNumComponents{};                /* Number of components. */
  unsigned char uchAssemblyType{};      /* Type of assembly (ASSM_xxx).
*/
  struct component_data *pComponents{}; /* Array of component info. */
};

/* Assembly component structure definition. */
struct component_data {
  bool bExtract{};  /* Extract the object after use. */
  bool bInRoom{};   /* Component in room, not inven. */
  obj_vnum lVnum{}; /* Vnum of the component object. */
};

void assemblyBootAssemblies(GameWorld *g);
void assemblySaveAssemblies(GameWorld *g);
void assemblyListToChar(GameWorld *g, struct char_data *pCharacter);

bool assemblyAddComponent(GameWorld *g, obj_vnum lVnum, obj_vnum lComponentVnum,
                          bool bExtract, bool bInRoom);
bool assemblyCheckComponents(GameWorld *g, obj_vnum lVnum, struct char_data *pCharacter, bool extract_yes);
bool assemblyCreate(GameWorld *g, obj_vnum lVnum, int iAssembledType);
bool assemblyDestroy(GameWorld *g, obj_vnum lVnum);

int assemblyGetType(GameWorld *g, obj_vnum lVnum);

std::optional<obj_vnum> assemblyFindAssembly(GameWorld *g, std::string_view pszAssemblyName);

ASSEMBLY *assemblyGetAssemblyPtr(GameWorld *g, obj_vnum lVnum);

/* ******************************************************************** */
void free_assemblies(GameWorld *g);

