/* Scenes for test_techniques: see scene_kit.hpp. These are act.item.cpp's: refuel to remove. */
#include <array>
#include "scene_kit.hpp"
#include "scene_lang.hpp"

#include "dbat/act.item.hpp"
#include "dbat/assemblies.hpp"
#include "dbat/auction.hpp"
#include "dbat/config.hpp"
#include "dbat/consts/auction.hpp"
#include "dbat/interpreter.hpp"

namespace {
  /* item70 made into something else */
  struct made {
    const char *name                                  = "pebble";
    obj_vnum vnum                                     = obj_vnum{70};
    int type                                          = -1;
    int64_t weight                                    = 1;
    std::vector<std::pair<int, int>> values = {};
    std::vector<extra_flag> flags                  = {}; /* extra flags */
    std::vector<wear_flag> wear = {}; /* wear flags */
  };

  struct obj_data *make(GameWorld *g, const made &m)
  {
    struct obj_data *obj = read_object(g, obj_vnum{70});
    if (m.vnum != obj_vnum{70})
      renumber(g, obj, m.vnum);
    obj_set_name(obj, m.name);
    obj_set_weight(obj, m.weight);
    if (m.type >= 0)
      obj_set_type_flag(obj, m.type);
    for (auto [i, v] : m.values)
      obj_set_value(obj, i, v);
    for (extra_flag flag : m.flags)
      obj_extra_set(obj, flag, true);
    for (wear_flag flag : m.wear)
      obj_wear_set(obj, flag, true);
    return obj;
  }

  /* ... carrying it */
  struct obj_data *carry(GameWorld *g, struct char_data *ch, const made &m)
  {
    struct obj_data *obj = make(g, m);
    obj_to_char(g, obj, ch);
    return obj;
  }

  /* ... by it, in the arena or the room asked */
  struct obj_data *here(GameWorld *g, const made &m, room_vnum room = ARENA)
  {
    struct obj_data *obj = make(g, m);
    obj_to_room(g, obj, room);
    return obj;
  }

  /* ... it in that container */
  struct obj_data *inside(GameWorld *g, struct obj_data *cont, const made &m)
  {
    struct obj_data *obj = make(g, m);
    obj_to_obj(g, obj, cont);
    return obj;
  }

  /* ... wearing it there */
  struct obj_data *worn(GameWorld *g, struct char_data *ch, const made &m, int where)
  {
    struct obj_data *obj = make(g, m);
    equip_char(g, ch, obj, where);
    return obj;
  }

  void pebbles(GameWorld *g, struct char_data *ch, int count, const char *name = "pebble")
  {
    for (int i = 0; i < count; i++)
      carry(g, ch, {.name = name});
  }

  /* ... in a room of so many more things, in a house */
  void stuffed(GameWorld *g, int count)
  {
    room_set_flag(g, ARENA, room_flag::house, true);
    for (int i = 0; i < count; i++)
      here(g, {.name = "clutter"});
  }

  /* ... carrying nothing, not even the souls players start with */
  void bare(GameWorld *g, struct char_data *ch)
  {
    for (obj_data *obj : char_inventory(g, ch))
      extract_obj(g, obj);
  }

  /* ... the arena's floor swept of everything */
  void swept(GameWorld *g)
  {
    for (obj_data *obj : room_contents(g, ARENA))
      extract_obj(g, obj);
  }

  /* ... the training dummy, with arms to handle things, which the setup makes do something */
  struct char_data *dummy(GameWorld *g)
  {
    for (char_data *c : room_people(g, ARENA))
      if (char_is_npc(c) && isname("dummy", char_get_alias(c))) {
        char_mob_set(c, mob_flag::larm, true);
        char_mob_set(c, mob_flag::rarm, true);
        return c;
      }
    return nullptr;
  }

  void zenni_here(GameWorld *g, int amount) { obj_to_room(g, create_money(g, amount), ARENA); }

  void armless(struct char_data *ch)
  {
    char_set_limb_condition(ch, 0, 0);
    char_set_limb_condition(ch, 1, 0);
  }

  void unarmed(GameWorld *g, struct char_data *ch)
  {
    if (char_get_equipment(ch, WEAR_WIELD1))
      extract_obj(g, unequip_char(g, ch, WEAR_WIELD1));
  }

  void conditions(GameWorld *g, struct char_data *ch, int hunger, int thirst, int drunk = 0)
  {
    char_set_conditions(g, ch, HUNGER, hunger);
    char_set_conditions(g, ch, THIRST, thirst);
    char_set_conditions(g, ch, DRUNK, drunk);
    char_set_foodr(ch, 0);
  }

  /* garden: a ripe plant of this vnum in soil of this quality, by a gardener of this skill with clippers */
  void ripe(GameWorld *g, struct char_data *att, int skill, obj_vnum plant, int soil, bool stocked = true)
  {
    struct obj_data *p = gardening(g, att, skill, plant);
    obj_set_value(p, VAL_MATURITY, 6);
    obj_set_value(p, VAL_MAXMATURE, 6);
    obj_set_value(p, VAL_SOILQ, soil);
    obj_set_value(carries_as(g, att, obj_vnum{253}), VAL_ALL_HEALTH, 5);
    if (stocked)
      stock(g, {obj_vnum{1131}, obj_vnum{17212}, obj_vnum{17213}, obj_vnum{17215}, obj_vnum{17217}, obj_vnum{17219}, obj_vnum{17221}, obj_vnum{17223}, obj_vnum{17225}, obj_vnum{17227}, obj_vnum{3703}});
  }

  /* refuel: a ship's controls of this vnum, with this much fuel, and canisters of these weights */
  void ship(GameWorld *g, struct char_data *att, obj_vnum controls, int fuel, std::vector<int> canisters = {})
  {
    here(g, {.name = "controls", .vnum = controls, .type = ITEM_CONTROL, .values = {{2, fuel}}});
    for (int weight : canisters)
      carry(g, att, {.name = "canister", .vnum = obj_vnum{17290}, .weight = weight});
  }

  /* pack: a house of this vnum, its rooms with something in each, and its key if asked */
  struct obj_data *house(GameWorld *g, struct char_data *att, obj_vnum vnum, bool keyed, int type = ITEM_VEHICLE)
  {
    struct obj_data *home = here(g, {.name = "house", .vnum = vnum, .type = type});
    obj_vnum key          = vnum == obj_vnum{18802} ? obj_vnum{18800} : obj_vnum{vnum_raw(vnum) - 1};
    for (int n = vnum_raw(key); n < vnum_raw(key) + 4; n++) {
      const room_vnum room{n};
      room_stock(g, room);
      here(g, {.name = "furnishing"}, room);
    }
    if (keyed)
      carry(g, att, {.name = "key", .vnum = key});
    return home;
  }

  /* deploy: a capsule of this vnum, a place for a house, and the house sites from `first`, `taken` of them taken */
  void capsule(GameWorld *g, struct char_data *att, obj_vnum vnum, int rpp = 10, int sect = SECT_FIELD)
  {
    carry(g, att, {.name = "capsule", .vnum = vnum});
    char_set_rp(att, rpp);
    room_set_sector_type(g, ARENA, sect);
  }

  void sites(GameWorld *g, room_vnum first, int step, int taken)
  {
    for (int n = vnum_raw(first); n < vnum_raw(first) + 100; n += step) {
      const room_vnum room{n};
      room_stock(g, room);
      room_stock(g, room_vnum{n + 1});
      stock(g, {obj_vnum{n}});
      if (taken-- > 0)
        here(g, {.name = "door", .vnum = obj_vnum{18801}}, room);
    }
  }

  /* ... a furniture capsule of this vnum, in a house unless `where` says otherwise */
  void furniture(GameWorld *g, struct char_data *att, obj_vnum vnum, std::vector<room_flag> flags = {room_flag::house})
  {
    carry(g, att, {.name = "capsule", .vnum = vnum});
    for (room_flag flag : flags)
      room_set_flag(g, ARENA, flag, true);
    stock(g, {obj_vnum{19090}, obj_vnum{19091}, obj_vnum{19092}, obj_vnum{19093}, obj_vnum{11}});
  }

  /* auction: selling a rock for this much (said before the line, and the pulses of it played `calls` times) */
  struct obj_data *rock(GameWorld *g, struct char_data *ch, std::vector<extra_flag> flags = {})
  {
    return carry(g, ch, {.name = "rock", .flags = flags});
  }

  void auction(GameWorld *g, struct char_data *ch, const char *what) { do_auction(g, ch, what, 0, 0); }

  void calls(GameWorld *g, int times)
  {
    for (int i = 0; i < times; i++)
      check_auction(g);
  }

  /* bid: something on auction in the auction house, owned and bid on so, put up `age` seconds ago */
  struct obj_data *lot(GameWorld *g, int32_t owner, int32_t bidder, int bid, time_t age, const made &m = {.name = "lot"})
  {
    struct obj_data *obj = here(g, m, room_vnum{80});
    obj_set_aucter(obj, owner);
    obj_set_curBidder(obj, bidder);
    obj_set_bid(obj, bid);
    obj_set_aucTime(obj, game_now(g) - age);
    return obj;
  }

  /* ... one of every kind the list shows */
  void lots(GameWorld *g, struct char_data *att, struct char_data *victim)
  {
    lot(g, char_get_id(victim), -1, 100, 60);
    lot(g, char_get_id(victim), char_get_id(att), 200, 60);
    lot(g, 99999, char_get_id(victim), 300, 90000);
    lot(g, char_get_id(victim), -1, 400, 90000);
    here(g, {.name = "lot"}, room_vnum{80}); /* not auctioned */
    lot(g, char_get_id(victim), char_get_id(att), 500, 86400);
  }

  void bidder(GameWorld *g, struct char_data *att, int gold = 1000)
  {
    scouter_on(g, att);
    char_set_gold(att, gold);
  }

  void appraiser(GameWorld *g, struct char_data *att, int skill = 100)
  {
    scouter_on(g, att);
    char_set_skills_base(att, SKILL_APPRAISE, skill);
  }

  /* build: a toolkit of this health; the chest's parts; a campfire, and a beacon, to make */
  void toolkit(GameWorld *g, struct char_data *att, int health = 100)
  {
    carry(g, att, {.name = "toolkit", .vnum = obj_vnum{386}, .values = {{VAL_ALL_HEALTH, health}}});
  }

  void parts(GameWorld *g, struct char_data *att, int build = 100)
  {
    obj_to_char(g, read_object(g, obj_vnum{301}), att);
    obj_to_char(g, read_object(g, obj_vnum{302}), att);
    char_set_skills_base(att, SKILL_BUILD, build);
  }

  void named_proto(GameWorld *g, obj_vnum vnum, const char *name)
  {
    stock(g, {obj_vnum{vnum}});
    obj_set_name(obj_proto_of(g, vnum), name);
    obj_set_short_description(obj_proto_of(g, vnum), name);
  }

  void campfire(GameWorld *g, struct char_data *att, int survival = 50)
  {
    named_proto(g, obj_vnum{1611}, "campfire");
    assemblyCreate(g, obj_vnum{1611}, SCMD_BREW);
    assemblyAddComponent(g, obj_vnum{1611}, obj_vnum{302}, true, false);
    obj_to_char(g, read_object(g, obj_vnum{302}), att);
    char_set_skills_base(att, SKILL_SURVIVAL, survival);
  }

  void beacon(GameWorld *g, struct char_data *att, int build)
  {
    named_proto(g, obj_vnum{5001}, "signal beacon");
    assemblyCreate(g, obj_vnum{5001}, SCMD_BREW);
    assemblyAddComponent(g, obj_vnum{5001}, obj_vnum{301}, true, false);
    obj_to_char(g, read_object(g, obj_vnum{301}), att);
    char_set_skills_base(att, SKILL_BUILD, build);
  }

  /* ... a truffle, the chest worth this much, with bonuses at so many of its places */
  void truffle(GameWorld *g, struct char_data *att, int cost, int bonuses)
  {
    char_set_race(att, RACE_TRUFFLE);
    struct obj_data *proto = obj_proto_of(g, obj_vnum{300});
    obj_set_cost(proto, cost);
    for (int i = 0; i < bonuses; i++) {
      obj_get_affected(proto)[i].location = APPLY_STR;
      obj_get_affected(proto)[i].modifier = 1;
    }
  }

  /* put and get: a bag, of this capacity, flagged so */
  struct obj_data *bag(GameWorld *g, struct char_data *att, int capacity = 100, std::vector<extra_flag> flags = {}, int closed = 0)
  {
    return carry(g, att, {.name = "bag", .type = ITEM_CONTAINER, .values = {{0, capacity}, {1, closed}}, .flags = flags});
  }

  struct obj_data *sheath(GameWorld *g, struct char_data *att, int holds, int swords)
  {
    struct obj_data *obj = make(g, {.name = "sheath", .type = ITEM_CONTAINER, .weight = holds, .values = {{0, 100}}, .flags = {extra_flag::sheath}});
    for (int i = 0; i < swords; i++)
      obj_to_obj(g, read_object(g, obj_vnum{301}), obj);
    obj_to_char(g, obj, att);
    return obj;
  }

  /* drink: a flask of this liquid, so full of so much */
  struct obj_data *flask(GameWorld *g, struct char_data *att, int liquid = LIQ_WATER, int full = 10, int capacity = 10,
                         std::vector<extra_flag> flags = {}, int poison = 0, const char *name = "flask")
  {
    return carry(g, att, {.name = name, .type = ITEM_DRINKCON, .weight = 12, .values = {{0, capacity}, {1, full}, {2, liquid}, {3, poison}}, .flags = flags});
  }

  void thirsty(GameWorld *g, struct char_data *att, int thirst = 10, int hunger = 20, int drunk = 0)
  {
    conditions(g, att, hunger, thirst, drunk);
  }

  /* ... a wellspring, with a deep well of ki if asked, spent or nearly so */
  void wellspring(GameWorld *g, struct char_data *att, bool drained_all = true, bool deep = false)
  {
    char_set_skills_base(att, SKILL_WELLSPRING, 50);
    if (deep) {
      char_set_baseki(att, 1000000000);
      restoreVitals(att, false);
    }
    if (drained_all)
      drained(g, att);
    else
      decCurKI(g, att, 1, 0);
  }

  /* eat: food, so nourishing */
  struct obj_data *bread(GameWorld *g, struct char_data *att, int food = 10, std::vector<extra_flag> flags = {}, int poison = 0,
                         int type = ITEM_FOOD, int64_t weight = 2)
  {
    return carry(g, att, {.name = "bread", .type = type, .weight = weight, .values = {{0, food}, {1, 10}, {2, 5}, {3, poison}, {6, 10}}, .flags = flags});
  }

  /* wear: something that goes there */
  struct obj_data *wearable(GameWorld *g, struct char_data *att, const char *name, wear_flag wear, std::vector<extra_flag> flags = {},
                            int level = 0, int type = -1)
  {
    struct obj_data *obj = make(g, {.name = name, .type = type, .flags = flags, .wear = {wear}});
    obj_set_level(obj, level);
    obj_to_char(g, obj, att);
    return obj;
  }

  /* ... one of everything */
  void wardrobe(GameWorld *g, struct char_data *att)
  {
    for (wear_flag wear : {wear_flag::finger, wear_flag::neck, wear_flag::body, wear_flag::head, wear_flag::legs, wear_flag::feet,
                     wear_flag::hands, wear_flag::arms, wear_flag::shield, wear_flag::about, wear_flag::waist, wear_flag::wrist,
                     wear_flag::hold, wear_flag::pack, wear_flag::ear, wear_flag::sh, wear_flag::eye})
      wearable(g, att, "garment", wear);
  }

} // namespace

/* The scenes themselves are in scenes/items.scenes; these are the helpers they call. */
void scene_lang::register_items(registry &r)
{
  r.bind<appraiser>("appraiser", 100);
  r.bind<armless>("armless");
  r.bind<auction>("auction");
  r.bind<bag>("bag", 100, value{}, 0);
  r.bind<bare>("bare");
  r.bind<beacon>("beacon");
  r.bind<bidder>("bidder", 1000);
  r.bind<bread>("bread", 10, value{}, 0, ITEM_FOOD, 2);
  r.bind<calls>("calls");
  r.bind<campfire>("campfire", 50);
  r.bind<capsule>("capsule", 10, SECT_FIELD);
  r.bind<carry>("carry");   // OVERLOADED: 5 declarations
  r.bind<conditions>("conditions", 0);
  r.bind<dummy>("dummy");
  r.bind<flask>("flask", LIQ_WATER, 10, 10, value{}, 0, "flask");
  r.bind<furniture>("furniture", std::vector<room_flag>{room_flag::house});
  r.bind<here>("here", ARENA);
  r.bind<house>("house", ITEM_VEHICLE);
  r.bind<inside>("inside");
  r.bind<lot>("lot", value(record_value{std::make_shared<std::vector<std::pair<std::string, value>>>(std::vector<std::pair<std::string, value>>{{"name", value(std::string("lot"))}})}));
  r.bind<lots>("lots");
  r.bind<make>("make");
  r.bind<named_proto>("named_proto");
  r.bind<parts>("parts", 100);
  r.bind<pebbles>("pebbles", "pebble");
  r.bind<ripe>("ripe", true);
  r.bind<rock>("rock", value{});
  r.bind<sheath>("sheath");
  r.bind<ship>("ship", value{});
  r.bind<sites>("sites");
  r.bind<stuffed>("stuffed");
  r.bind<swept>("swept");
  r.bind<thirsty>("thirsty", 10, 20, 0);
  r.bind<toolkit>("toolkit", 100);
  r.bind<truffle>("truffle");
  r.bind<unarmed>("unarmed");
  r.bind<wardrobe>("wardrobe");
  r.bind<wearable>("wearable", value{}, 0, -1);
  r.bind<wellspring>("wellspring", true, false);
  r.bind<worn>("worn");
  r.bind<zenni_here>("zenni_here");
  r.field("flags", &made::flags);
  r.field("name", &made::name);
  r.field("type", &made::type);
  r.field("values", &made::values);
  r.field("vnum", &made::vnum);
  r.field("wear", &made::wear);
  r.field("weight", &made::weight);
}
