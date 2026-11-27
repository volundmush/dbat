/* Scenes for test_techniques: see scene_kit.hpp */
#include <array>
#include "scene_kit.hpp"
#include "scene_lang.hpp"

#include "dbat/act.misc.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/consts/fish.hpp"
#include "dbat/consts/recipes.hpp"
#include "dbat/consts/songs.hpp"

namespace {
  /* ... knowing mystic music this well, carrying an ocarina of this vnum unless it's 0 */
  void musician(GameWorld *g, struct char_data *att, int skill = 100, obj_vnum ocarina = obj_vnum{8807})
  {
    char_set_skills_base(att, SKILL_MYSTICMUSIC, skill);
    if (vnum_raw(ocarina) != 0)
      carries_as(g, att, ocarina, "ocarina");
  }

  /* ... playing this song, a verse of which the pulse plays before the command */
  void playing(GameWorld *g, struct char_data *att, int song)
  {
    char_set_powerattack(att, song);
    handle_songs(g);
  }

  /* ... the victim hurt in every limb, the right arm (whose state the left leg goes by) as asked */
  void limbs_hurt(struct char_data *victim, int right_arm = 95)
  {
    char_set_limb_condition(victim, 0, right_arm);
    char_set_limb_condition(victim, 1, 50);
    char_set_limb_condition(victim, 2, 95);
    char_set_limb_condition(victim, 3, 95);
  }

  /* ... a token of this stat, flagged as asked */
  struct obj_data *token(GameWorld *g, struct char_data *att, int stat = APPLY_STR, std::optional<extra_flag> flag = extra_flag::token)
  {
    struct obj_data *obj = holding(g, att, "token");
    if (flag)
      obj_extra_set(obj, *flag, true);
    obj_get_affected(obj)[0].location = stat;
    obj_get_affected(obj)[0].modifier = 3;
    return obj;
  }

  /* ... a ring with slots so, and its affects at these locations */
  struct obj_data *ring(GameWorld *g, struct char_data *att, std::vector<extra_flag> slots, std::vector<int> stats = {})
  {
    struct obj_data *obj = holding(g, att, "ring");
    obj_wear_set(obj, wear_flag::finger, true);
    for (extra_flag slot : slots)
      obj_extra_set(obj, slot, true);
    int i = 0;
    for (int stat : stats) {
      obj_get_affected(obj)[i].location = stat;
      obj_get_affected(obj)[i].modifier = 1;
      i++;
    }
    return obj;
  }

  /* ... sitting on the chest */
  void seated(struct char_data *att)
  {
    char_set_sits(att, cast.chest);
    obj_set_sitting(cast.chest, att);
  }

  /* ... with this much more ki than usual */
  void spirited(struct char_data *ch, int64_t ki)
  {
    char_set_baseki(ch, ki);
    restoreVitals(ch, false);
  }

  void named(struct char_data *att, const char *name) { char_set_pc_name(att, name); }

  /* ... a bundle of silk of this vnum */
  struct obj_data *silk(GameWorld *g, struct char_data *att, obj_vnum vnum = obj_vnum{16703}, bool forged = false)
  {
    struct obj_data *obj = read_object(g, vnum);
    if (forged)
      obj_extra_set(obj, extra_flag::forged, true);
    obj_to_char(g, obj, att);
    return obj;
  }

  /* ... fishing at the arena, of this water, with a pole baited so */
  struct obj_data *angler(GameWorld *g, struct char_data *att, int bait = 5, bool fresh = true, std::optional<room_flag> planet = room_flag::earth)
  {
    room_set_flag(g, ARENA, room_flag::fishing, true);
    if (fresh)
      room_set_flag(g, ARENA, room_flag::fishfresh, true);
    if (planet)
      room_set_flag(g, ARENA, *planet, true);
    struct obj_data *pole = wearing(g, att, "pole", WEAR_WIELD2, ITEM_FISHPOLE);
    obj_set_value(pole, 0, bait);
    stock(g, {obj_vnum{1000}, obj_vnum{1001}, obj_vnum{1002}, obj_vnum{1003}, obj_vnum{1004}, obj_vnum{1005}, obj_vnum{1006}, obj_vnum{1007}, obj_vnum{1008}, obj_vnum{1009}, obj_vnum{1010}, obj_vnum{1011}, obj_vnum{1012}, obj_vnum{1013}, obj_vnum{1014}, obj_vnum{1015}});
    return pole;
  }

  /* ... cast already, the fish so, and a pulse of fishing played */
  void fishing(GameWorld *g, struct char_data *att, int state, int distance, int accuracy = 50)
  {
    char_plr_set(att, player_flag::fishing, true);
    char_set_fishstate(att, state);
    char_set_accuracy_mod(att, distance);
    char_set_accuracy(att, accuracy);
    fish_update(g);
  }

  /* ... a runic writer with a brush and a bottle of this much ink */
  void runic(GameWorld *g, struct char_data *att, int ink = 24, int skill = 100)
  {
    char_set_skills_base(att, SKILL_RUNIC, skill);
    carries_as(g, att, obj_vnum{3427}, "brush");
    if (ink >= 0)
      obj_set_value(holding_as(g, att, "bottle", obj_vnum{3424}), 6, ink);
  }

  /* ... a cook by a campfire, or a stove, with the ingredients of these vnums and the meals in stock */
  void cook(GameWorld *g, struct char_data *att, std::vector<obj_vnum> ingredients, bool stove = false, int skill = 100)
  {
    char_set_skills_base(att, SKILL_COOKING, skill);
    if (stove) {
      struct obj_data *fire = read_object(g, obj_vnum{70});
      renumber(g, fire, obj_vnum{19093});
      obj_to_room(g, fire, ARENA);
    } else {
      thing_here(g, "campfire", ITEM_CAMPFIRE);
    }
    for (obj_vnum vnum : ingredients)
      carries_as(g, att, vnum, "ingredient");
    stock(g, {obj_vnum{1220}, obj_vnum{1221}, obj_vnum{1222}, obj_vnum{1223}, obj_vnum{1224}, obj_vnum{1225}, obj_vnum{1226}, obj_vnum{1227}, obj_vnum{1228}, obj_vnum{1229}, obj_vnum{1230}, obj_vnum{1231}, obj_vnum{1232}, obj_vnum{1233}, obj_vnum{1234}, obj_vnum{1235}, obj_vnum{1236}, obj_vnum{1237}});
  }

  /* ... dressed as a demon, at a lava flow, with a blood ruby */
  void ruby_ready(GameWorld *g, struct char_data *att, bool hot = false)
  {
    char_set_race(att, RACE_DEMON);
    char_set_skills_base(att, SKILL_STYLE, 100);
    room_set_geffect(g, ARENA, 3);
    struct obj_data *ruby = holding_as(g, att, "ruby", obj_vnum{6600});
    if (hot)
      obj_extra_set(ruby, extra_flag::hot, true);
  }

  void tsuna(GameWorld *g, struct char_data *att, int style = 100)
  {
    char_set_class(att, CLASS_TSUNA);
    char_set_skills_base(att, SKILL_STYLE, style);
    room_set_sector_type(g, ARENA, SECT_WATER_SWIM);
    stock(g, {obj_vnum{19056}, obj_vnum{19057}, obj_vnum{19058}});
  }

  void at_sea(GameWorld *g, struct char_data *att, room_vnum where = room_vnum{4600})
  {
    char_set_skills_base(att, SKILL_WARP, 100);
    moved(g, att, where);
  }

  void ashes(GameWorld *g, struct char_data *att)
  {
    char_set_race(att, RACE_DEMON);
    char_set_aff_abils_intel(att, 100);
    spirited(att, 10000000);
    holding_as(g, att, "ash", obj_vnum{1305});
  }

} // namespace

/* The scenes themselves are in scenes/misc.scenes; these are the helpers they call. */
void scene_lang::register_misc(registry &r)
{
  r.bind<angler>("angler", 5, true, room_flag::earth);
  r.bind<ashes>("ashes");
  r.bind<at_sea>("at_sea", room_vnum{4600});
  r.bind<cook>("cook", false, 100);
  r.bind<fishing>("fishing", 50);
  r.bind<limbs_hurt>("limbs_hurt", 95);
  r.bind<musician>("musician", 100, obj_vnum{8807});
  r.bind<named>("named");
  r.bind<playing>("playing");
  r.bind<ring>("ring", value{});
  r.bind<ruby_ready>("ruby_ready", false);
  r.bind<runic>("runic", 24, 100);
  r.bind<seated>("seated");
  r.bind<silk>("silk", obj_vnum{16703}, false);
  r.bind<spirited>("spirited");
  r.bind<token>("token", APPLY_STR, extra_flag::token);
  r.bind<tsuna>("tsuna", 100);
}
