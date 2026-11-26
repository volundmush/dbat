/*************************************************************************
*   File: shop.c                                        Part of CircleMUD *
*  Usage: shopkeepers: loading config files, spec procs.                  *
*                                                                         *
*  All rights reserved.  See license.doc for complete information.        *
*                                                                         *
*  Copyright (C) 1993, 94 by the Trustees of the Johns Hopkins University *
*  CircleMUD is based on DikuMUD, Copyright (C) 1990, 1991.               *
************************************************************************ */

/***
 * The entire shop rewrite for Circle 3.0 was done by Jeff Fink.  Thanks Jeff!
 ***/
#include <array>
#include <algorithm>
#include "dbat/name_table.hpp"
#include <cstdlib>
#include <memory>

#include "dbat/args.hpp"
#include "dbat/iterate.hpp"
#include "dbat/shop.hpp"
#include "dbat/genshp.hpp"
#include "dbat/comm.hpp"
#include "dbat/handler.hpp"
#include "dbat/db.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/utils.hpp"
#include "dbat/spells.hpp"
#include "dbat/feats.hpp"
#include "dbat/act.comm.hpp"
#include "dbat/act.wizard.hpp"
#include "dbat/act.social.hpp"
#include "dbat/broadcast.hpp"
#include "dbat/act.other.hpp"
#include "dbat/class.hpp"
#include "dbat/fileop.hpp"
#include "dbat/genolc.hpp"
#include "dbat/room_utils.hpp"
#include "dbat/object_utils.hpp"
#include "dbat/character_utils.hpp"
#include "dbat/game_world.hpp"

static bool shop_trade_flagged(const struct shop_data *rec, trade_flag flag);

const std::array<std::string_view, NUM_SHOP_MSGS> shop_default_msgs = std::to_array<std::string_view>({
    "%s Sorry, I don't stock that item.",  /* SHOP_MSG_NOITEM1 */
    "%s You don't seem to have that.",     /* SHOP_MSG_NOITEM2 */
    "%s I don't trade in such items.",     /* SHOP_MSG_NOBUY */
    "%s I can't afford that!",             /* SHOP_MSG_NOCASH1 */
    "%s You are too poor!",                /* SHOP_MSG_NOCASH2 */
    "%s That'll be %d zenni, thanks.",     /* SHOP_MSG_BUY */
    "%s I'll give you %d zenni for that.", /* SHOP_MSG_SELL */
});

/* Forward/External function declarations */
static void sort_keeper_objs(GameWorld *g, struct char_data *keeper, struct shop_data *shop);

/* Local variables */

/* local functions */
static void shopping_list(GameWorld *g, std::string_view arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop);
static void shopping_value(GameWorld *g, std::string_view arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop);
static void shopping_sell(GameWorld *g, std::string &arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop);
static struct obj_data *get_selling_obj(GameWorld *g, struct char_data *ch, std::string &name, struct char_data *keeper, struct shop_data *shop, bool msg);
static struct obj_data *slide_obj(GameWorld *g, struct obj_data *obj, struct char_data *keeper, struct shop_data *shop);
static void shopping_buy(GameWorld *g, std::string &arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop);
static void shopping_app(GameWorld *g, std::string_view arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop);
static struct obj_data *get_purchase_obj(GameWorld *g, struct char_data *ch, std::string_view arg, struct char_data *keeper, struct shop_data *shop, bool msg);
static struct obj_data *get_hash_obj_vis(GameWorld *g, struct char_data *ch, std::string_view name, const id_list &list);
static struct obj_data *get_slide_obj_vis(GameWorld *g, struct char_data *ch, std::string_view name, const id_list &list);
static std::string customer_string(GameWorld *g, struct shop_data *shop, bool detailed);
static void list_all_shops(GameWorld *g, struct char_data *ch);
static void list_detailed_shop(GameWorld *g, struct char_data *ch, struct shop_data *shop);
static bool is_ok_char(GameWorld *g, struct char_data *keeper, struct char_data *ch, struct shop_data *shop);
static bool is_ok_obj(GameWorld *g, struct char_data *keeper, struct char_data *ch, struct obj_data *obj, struct shop_data *shop);
static bool is_open(GameWorld *g, struct char_data *keeper, struct shop_data *shop, bool msg);
static bool is_ok(GameWorld *g, struct char_data *keeper, struct char_data *ch, struct shop_data *shop);
static void push(struct stack_data *stack, int pushval);
static int top(struct stack_data *stack);
static int pop(struct stack_data *stack);
static void evaluate_operation(struct stack_data *ops, struct stack_data *vals);
static std::optional<int> find_oper_num(char token);
static bool evaluate_expression(struct obj_data *obj, std::string_view expr);
static int trade_with(GameWorld *g, struct obj_data *item, struct shop_data *shop);
static bool same_obj(struct obj_data *obj1, struct obj_data *obj2);

static int transaction_amt(std::string &arg);
static std::string times_message(struct obj_data *obj, std::string_view name, int num);
static int buy_price(GameWorld *g, struct obj_data *obj, struct shop_data *shop, struct char_data *keeper, struct char_data *buyer);
static int sell_price(GameWorld *g, struct obj_data *obj, struct shop_data *shop, struct char_data *keeper, struct char_data *seller);
static std::string list_object(GameWorld *g, struct obj_data *obj, int cnt, int oindex, struct shop_data *shop, struct char_data *keeper, struct char_data *seller);

/* config arrays */
static constexpr auto operator_str = std::to_array<std::string_view>({
    "[({",
    "])}",
    "|+",
    "&*",
    "^'"});

/* Constant list for printing out who we sell to */
static constexpr auto trade_letters_entries = std::to_array<std::string_view>({
    "No Good", /* First, the alignment based ones */
    "No Evil",
    "No Neutral",
    "No Roshi", /* Then the class based ones */
    "No Piccolo",
    "No Krane",
    "No Nail",
    "No Human", /* And finally the race based ones */
    "No Icer",
    "No Saiyan",
    "No Konatsu",
    "No Namek",
    "No Mutant",
    "No Kanassan",
    "No Bio",
    "No Android",
    "No Demon",
    "No Majin",
    "No Kai",
    "No Truffle",
    "No Goblin",
    "No Animal",
    "No Orc",
    "No Snake",
    "No Halfbreed",
    "No Minotaur",
    "No Kobold",
    "No Lizardfolk",
    "No Bardock",
    "No Ginyu",
    "UNUSED",
    "Must be Roshi",
    "Must be Piccolo",
    "Must be Krane",
    "Must be Nail",
    "Must be Bardock",
    "Must be Ginyu",
    "No Frieza",
    "No Tapion",
    "No Android 16",
    "No Dabura",
    "No Kabito",
    "Must be Frieza",
    "Must be Tapion",
    "Must be Android 16",
    "Must be Dabura",
    "Must be Kabito",
    "Must be Jinto",
    "Must be Tsuna",
    "Must be Kurzak",
    "Must be Assassin",
    "Must be Blackguard",
    "Must be Dragon Disciple",
    "Must be Duelist",
    "Must be Dwarven Defender",
    "Must be Eldritch Knight",
    "Must be Hierophant",
    "Must be Horizon Walker",
    "Must be Loremaster",
    "Must be Mystic Theurge",
    "Must be Shadowdancer",
    "Must be Thaumaturgist",
    "No Jinto",
    "No Tsuna",
    "No Kurzak",
    "No Assassin",
    "No Blackguard",
    "No Dragon Disciple",
    "No Duelist",
    "No Dwarven Defender",
    "No Eldritch Knight",
    "No Hierophant",
    "No Horizon Walker",
    "No Loremaster",
    "No Mystic Theurge",
    "No Shadowdancer",
    "No Thaumaturgist"});
static_assert(std::size(trade_letters_entries) == NUM_TRADER_NAMES);
constinit const name_table trade_letters(trade_letters_entries);

static constexpr auto shop_bits_entries = std::to_array<std::string_view>({
    "WILL_FIGHT",
    "USES_BANK",
    "ALLOW_STEAL"});
static_assert(std::size(shop_bits_entries) == NUM_SHOP_FLAGS);
constinit const name_table shop_bits(shop_bits_entries);

static bool is_ok_char(GameWorld *g, struct char_data *keeper, struct char_data *ch, struct shop_data *shop)
{
  std::string buf;

  if (!char_can_see(g, keeper, ch)) {
    do_say(g, keeper, MSG_NO_SEE_CHAR, g->cmd_say, 0);
    return (false);
  }
  if (char_adm_flagged(ch, admin_flag::allshops))
    return (true);

  if ((char_get_alignment(ch) > 0 && shop_trade_flagged(shop, trade_flag::nogood)) ||
      (char_get_alignment(ch) < 0 && shop_trade_flagged(shop, trade_flag::noevil)) ||
      (char_get_alignment(ch) == 0 && shop_trade_flagged(shop, trade_flag::noneutral))) {
    buf = str_format("{} {}", char_get_name(ch), MSG_NO_SELL_ALIGN);
    do_tell(g, keeper, buf, g->cmd_tell, 0);
    return (false);
  }
  if (char_is_npc(ch))
    return (true);

  if ((char_is_roshi(ch) && shop_trade_flagged(shop, trade_flag::nowizard)) ||
      (char_is_piccolo(ch) && shop_trade_flagged(shop, trade_flag::nocleric)) ||
      (char_is_krane(ch) && shop_trade_flagged(shop, trade_flag::norogue)) ||
      (char_is_bardock(ch) && shop_trade_flagged(shop, trade_flag::nomonk)) ||
      (char_is_ginyu(ch) && shop_trade_flagged(shop, trade_flag::nopaladin)) ||
      (char_is_nail(ch) && shop_trade_flagged(shop, trade_flag::nofighter)) ||
      (char_is_kabito(ch) && shop_trade_flagged(shop, trade_flag::nobarbarian)) ||
      (char_is_frieza(ch) && shop_trade_flagged(shop, trade_flag::nosorcerer)) ||
      (char_is_andsix(ch) && shop_trade_flagged(shop, trade_flag::nobard)) ||
      (char_is_dabura(ch) && shop_trade_flagged(shop, trade_flag::noranger)) ||
      (char_is_tapion(ch) && shop_trade_flagged(shop, trade_flag::nodruid)) ||
      (char_is_nail(ch) && shop_trade_flagged(shop, trade_flag::nofighter)) ||
      (char_is_jinto(ch) && shop_trade_flagged(shop, trade_flag::noarcane_archer)) ||
      (char_is_tsuna(ch) && shop_trade_flagged(shop, trade_flag::noarcane_trickster)) ||
      (char_is_kurzak(ch) && shop_trade_flagged(shop, trade_flag::noarchmage)) ||
      (char_is_assassin(ch) && shop_trade_flagged(shop, trade_flag::noassassin)) ||
      (char_is_blackguard(ch) && shop_trade_flagged(shop, trade_flag::noblackguard)) ||
      (char_is_dragon_disciple(ch) && shop_trade_flagged(shop, trade_flag::nodragon_disciple)) ||
      (char_is_duelist(ch) && shop_trade_flagged(shop, trade_flag::noduelist)) ||
      (char_is_dwarven_defender(ch) && shop_trade_flagged(shop, trade_flag::nodwarven_defender)) ||
      (char_is_eldritch_knight(ch) && shop_trade_flagged(shop, trade_flag::noeldritch_knight)) ||
      (char_is_hierophant(ch) && shop_trade_flagged(shop, trade_flag::nohierophant)) ||
      (char_is_horizon_walker(ch) && shop_trade_flagged(shop, trade_flag::nohorizon_walker)) ||
      (char_is_loremaster(ch) && shop_trade_flagged(shop, trade_flag::noloremaster)) ||
      (char_is_mystic_theurge(ch) && shop_trade_flagged(shop, trade_flag::nomystic_theurge)) ||
      (char_is_shadowdancer(ch) && shop_trade_flagged(shop, trade_flag::noshadowdancer)) ||
      (char_is_thaumaturgist(ch) && shop_trade_flagged(shop, trade_flag::nothaumaturgist))) {

    buf = str_format("{} {}", char_get_name(ch), MSG_NO_SELL_CLASS);
    do_tell(g, keeper, buf, g->cmd_tell, 0);
    return (false);
  }
  if ((char_is_human(ch) && shop_trade_flagged(shop, trade_flag::nohuman)) ||
      (char_is_icer(ch) && shop_trade_flagged(shop, trade_flag::noicer)) ||
      (char_is_saiyan(ch) && shop_trade_flagged(shop, trade_flag::nosaiyan)) ||
      (char_is_konatsu(ch) && shop_trade_flagged(shop, trade_flag::nokonatsu))) {
    buf = str_format("{} {}", char_get_name(ch), MSG_NO_SELL_RACE);
    do_tell(g, keeper, buf, g->cmd_tell, 0);
    return (false);
  }

  return (true);
}

static bool is_ok_obj(GameWorld *g, struct char_data *keeper, struct char_data *ch, struct obj_data *obj, struct shop_data *shop)
{
  std::string buf;

  if (obj_extra_flagged(obj, extra_flag::broken) && shop_trade_flagged(shop, trade_flag::nobroken)) {
    buf = str_format("{} {}", char_get_name(ch), MSG_NO_BUY_BROKEN);
    do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
    return (false);
  }
  if (obj_extra_flagged(obj, extra_flag::forged)) {
    buf = str_format("{} that piece of junk is an obvious forgery!", char_get_name(ch));
    do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
    return (false);
  }

  return (true);
}

static bool is_open(GameWorld *g, struct char_data *keeper, struct shop_data *shop, bool msg)
{
  std::string buf;
  if (shop_get_open1(shop) > g->time_info.hours)
    buf = MSG_NOT_OPEN_YET;
  else if (shop_get_close1(shop) < g->time_info.hours) {
    if (shop_get_open2(shop) > g->time_info.hours)
      buf = MSG_NOT_REOPEN_YET;
    else if (shop_get_close2(shop) < g->time_info.hours)
      buf = MSG_CLOSED_FOR_DAY;
  }
  if (buf.empty())
    return (true);
  if (msg)
    do_say(g, keeper, buf, g->cmd_tell, 0);
  return (false);
}

static bool is_ok(GameWorld *g, struct char_data *keeper, struct char_data *ch, struct shop_data *shop)
{
  if (is_open(g, keeper, shop, true))
    return (is_ok_char(g, keeper, ch, shop));
  else
    return (false);
}

static void push(struct stack_data *stack, int pushval)
{
  stack->data[stack->len++] = pushval;
}

static int top(struct stack_data *stack)
{
  if (stack->len > 0)
    return (stack->data[stack->len - 1]);
  else
    return (-1);
}

static int pop(struct stack_data *stack)
{
  if (stack->len > 0)
    return (stack->data[--stack->len]);
  else {
    mud_log("SYSERR: Illegal expression {:d} in shop keyword list.", stack->len);
    return (0);
  }
}

static void evaluate_operation(struct stack_data *ops, struct stack_data *vals)
{
  int oper;

  if ((oper = pop(ops)) == OPER_NOT)
    push(vals, !pop(vals));
  else {
    int val1 = pop(vals),
        val2 = pop(vals);

    /* Compiler would previously short-circuit these. */
    if (oper == OPER_AND)
      push(vals, val1 && val2);
    else if (oper == OPER_OR)
      push(vals, val1 || val2);
  }
}

static std::optional<int> find_oper_num(char token) /* the operator token is, if it is one */
{
  int oindex;

  for (oindex = 0; oindex <= MAX_OPER; oindex++)
    if (operator_str[oindex].contains(token))
      return (oindex);
  return std::nullopt;
}

static bool evaluate_expression(struct obj_data *obj, std::string_view expr)
{
  struct stack_data ops, vals;
  int temp, eindex;

  expr = expr.substr(0, expr.find('\0')); /* where the C string it was ended */
  if (expr.empty()) /* Allows opening ( first. */
    return (true);

  ops.len = vals.len = 0;
  size_t at          = 0;
  while (at < expr.size()) {
    if (isspace(expr[at]))
      at++;
    else {
      if (const std::optional<int> oper = find_oper_num(expr[at]); !oper) {
        size_t start = at;
        while (at < expr.size() && !isspace(expr[at]) && !find_oper_num(expr[at]))
          at++;
        std::string_view name = expr.substr(start, at - start);
        for (eindex = 0; std::cmp_less(eindex, flag_count<extra_flag>); eindex++)
          if (str_eq_nocase(name, extra_bits[eindex])) {
            push(&vals, obj_extra_flagged(obj, *flag_from_index<extra_flag>(eindex)));
            break;
          }
        if (std::cmp_equal(eindex, flag_count<extra_flag>))
          push(&vals, isname(name, obj_get_name(obj)));
      } else {
        temp = *oper;
        if (temp != OPER_OPEN_PAREN)
          while (top(&ops) > temp)
            evaluate_operation(&ops, &vals);

        if (temp == OPER_CLOSE_PAREN) {
          if ((temp = pop(&ops)) != OPER_OPEN_PAREN) {
            mud_log("SYSERR: Illegal parenthesis in shop keyword expression.");
            return (false);
          }
        } else
          push(&ops, temp);
        at++;
      }
    }
  }
  while (top(&ops) != -1)
    evaluate_operation(&ops, &vals);
  temp = pop(&vals);
  if (top(&vals) != -1) {
    mud_log("SYSERR: Extra operands left on shop keyword expression stack.");
    return (false);
  }
  return temp != 0;
}

static int trade_with(GameWorld *g, struct obj_data *item, struct shop_data *shop)
{
  if (obj_get_cost(item) < 1)
    return (OBJECT_NOVAL);

  if (obj_extra_flagged(item, extra_flag::nosell))
    return (OBJECT_NOTOK);

  for (const shop_buy_data &buy : shop_buy_types(shop))
    if (buy.type == obj_get_type_flag(item)) {
      if (obj_get_value(item, VAL_WAND_CHARGES) == 0 &&
          (obj_get_type_flag(item) == ITEM_WAND ||
           obj_get_type_flag(item) == ITEM_STAFF))
        return (OBJECT_DEAD);
      else if (evaluate_expression(item, buy.keywords))
        return (OBJECT_OK);
    }
  return (OBJECT_NOTOK);
}

static bool same_obj(struct obj_data *obj1, struct obj_data *obj2)
{
  int aindex;

  if (!obj1 || !obj2)
    return (obj1 == obj2);

  if (obj_get_item_number(obj1) != obj_get_item_number(obj2))
    return (false);

  if (obj_get_cost(obj1) != obj_get_cost(obj2))
    return (false);

  flag_set<extra_flag> ef1 = obj_get_extra_flags(obj1), ef2 = obj_get_extra_flags(obj2);
  ef1.reset(extra_flag::unique_save);
  ef2.reset(extra_flag::unique_save);
  if (ef1 != ef2)
    return (false);

  for (aindex = 0; aindex < MAX_OBJ_AFFECT; aindex++)
    if ((obj_get_affected(obj1)[aindex].location != obj_get_affected(obj2)[aindex].location) ||
        (obj_get_affected(obj1)[aindex].modifier != obj_get_affected(obj2)[aindex].modifier))
      return (false);

  return (true);
}

bool shop_producing(GameWorld *g, struct obj_data *item, struct shop_data *shop)
{
  if (!obj_get_item_number(item))
    return (false);

  for (obj_vnum product : shop_products(shop))
    if (same_obj(item, obj_proto_of(g, product)))
      return (true);
  return (false);
}

static int transaction_amt(std::string &arg)
{
  /*
   * If we have two arguments, it means 'buy 5 3', or buy 5 of #3.
   * We don't do that if we only have one argument, like 'buy 5', buy #5.
   * Code from Andrey Fidrya <andrey@ALEX-UA.COM>
   */
  std::string_view rest = arg;
  std::string amount    = take_arg(rest);
  if (!rest.empty() && !amount.empty() && is_number(amount)) {
    arg.erase(0, amount.size() + 1); /* quirk: that many from the start of the line, whatever came before the number */
    return parse_int(amount);
  }
  return (1);
}

static std::string times_message(struct obj_data *obj, std::string_view name, int num)
{
  std::string buf;

  if (obj)
    buf = str_format("{}", obj_get_short_description(obj));
  else {
    std::string_view what = name.substr(name.find('.') + 1); /* after a "2.", if there is one */
    buf                   = str_format("{} {}", AN(what), what);
  }

  if (num > 1)
    buf += str_format(" (x {:d})", num);
  return buf;
}

static struct obj_data *get_slide_obj_vis(GameWorld *g, struct char_data *ch, std::string_view name,
                                          const id_list &list)
{
  struct obj_data *last_match = nullptr;
  int j, number;
  std::string tmp(name);

  if (!(number = get_number(tmp)))
    return (nullptr);

  j = 1;
  for (obj_data *i : obj_list(g, list)) {
    if (j > number)
      break;
    if (isname(tmp, obj_get_name(i)))
      if (char_can_see_obj(g, ch, i) && !same_obj(last_match, i)) {
        if (j == number)
          return (i);
        last_match = i;
        j++;
      }
  }
  return (nullptr);
}

static struct obj_data *get_hash_obj_vis(GameWorld *g, struct char_data *ch, std::string_view name,
                                         const id_list &list)
{
  struct obj_data *last_obj = nullptr;
  int qindex;

  if (is_number(name))
    qindex = parse_int(name);
  else if (is_number(name.substr(1))) /* "#3" */
    qindex = parse_int(name.substr(1));
  else
    return (nullptr);

  for (obj_data *loop : obj_list(g, list))
    if (char_can_see_obj(g, ch, loop) && obj_get_cost(loop) > 0)
      if (!same_obj(last_obj, loop)) {
        if (--qindex == 0)
          return (loop);
        last_obj = loop;
      }
  return (nullptr);
}

static struct obj_data *get_purchase_obj(GameWorld *g, struct char_data *ch, std::string_view arg,
                                         struct char_data *keeper, struct shop_data *shop, bool msg)
{
  struct obj_data *obj;
  std::string name = take_arg(arg);

  do {
    if (name.starts_with('#') || is_number(name))
      obj = get_hash_obj_vis(g, ch, name, char_get_inventory(keeper));
    else
      obj = get_slide_obj_vis(g, ch, name, char_get_inventory(keeper));
    if (!obj) {
      if (msg) {
        std::string buf = npc_message(shop->no_such_item1, char_get_name(ch));
        do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
      }
      return (nullptr);
    }
    if (obj_get_cost(obj) <= 0) {
      extract_obj(g, obj);
      obj = nullptr;
    }
  } while (!obj);
  return (obj);
}

/*
 * Shop purchase adjustment, based on charisma-difference from buyer to keeper.
 *
 * for i in `seq 15 -15`; do printf " * %3d: %6.4f\n" $i \
 * `echo "scale=4; 1+$i/70" | bc`; done
 *
 *  Shopkeeper higher charisma (markup)
 *  ^  15: 1.2142  14: 1.2000  13: 1.1857  12: 1.1714  11: 1.1571
 *  |  10: 1.1428   9: 1.1285   8: 1.1142   7: 1.1000   6: 1.0857
 *  |   5: 1.0714   4: 1.0571   3: 1.0428   2: 1.0285   1: 1.0142
 *  +   0: 1.0000
 *  |  -1: 0.9858  -2: 0.9715  -3: 0.9572  -4: 0.9429  -5: 0.9286
 *  |  -6: 0.9143  -7: 0.9000  -8: 0.8858  -9: 0.8715 -10: 0.8572
 *  v -11: 0.8429 -12: 0.8286 -13: 0.8143 -14: 0.8000 -15: 0.7858
 *  Player higher charisma (discount)
 *
 * Most mobiles have 11 charisma so an 18 charisma player would get a 10%
 * discount beyond the basic price.  That assumes they put a lot of points
 * into charisma, because on the flip side they'd get 11% inflation by
 * having a 3.
 */
static int buy_price(GameWorld *g, struct obj_data *obj, struct shop_data *shop, struct char_data *keeper, struct char_data *buyer)
{
  int cost = (obj_get_cost(obj) * shop_get_profit_buy(shop));

  /*
  double adjust = 1.0;
  struct obj_data *k;

  for (k = g->objects; k; k = k->next) {
   if (GET_OBJ_VNUM(k) == GET_OBJ_VNUM(obj)) {
    adjust -= 0.00025;
   }
  }
  if (adjust < 0.015) {
   adjust = 0.5;
  }

  cost = cost * adjust;
  */

  if (!char_is_npc(buyer)) {
    if (char_get_bonuses(buyer, BONUS_THRIFTY) > 0) {
      if (char_is_arlian(buyer)) {
        cost += cost * 0.2;
      } else {
        cost -= cost * 0.1;
      }
    } else if (char_get_bonuses(buyer, BONUS_IMPULSE)) {
      cost += cost * 0.25;
    } else if (char_is_arlian(buyer)) {
      cost += cost * 0.20;
    }
  }

  return cost;
}

/*
 * When the shopkeeper is buying, we reverse the discount. Also make sure
 * we don't buy for more than we sell for, to prevent infinite money-making.
 */
static int sell_price(GameWorld *g, struct obj_data *obj, struct shop_data *shop, struct char_data *keeper, struct char_data *seller)
{
  float sell_cost_modifier = shop_get_profit_sell(shop);
  float buy_cost_modifier  = shop_get_profit_buy(shop);

  if (sell_cost_modifier > buy_cost_modifier)
    sell_cost_modifier = buy_cost_modifier;

  double adjust = 1.0;

  for (obj_data *k : each_obj(g)) {
    if (obj_get_vnum(g, k) == obj_get_vnum(g, obj)) {
      adjust -= 0.00025;
    }
  }
  if (adjust < 0.15) {
    adjust = 0.15;
  }

  if (!char_is_npc(seller) && char_get_bonuses(seller, BONUS_THRIFTY) > 0) {
    int haggle = (obj_get_cost(obj) * (sell_cost_modifier / 2));
    if (char_is_arlian(seller)) {
      haggle -= haggle * 0.2;
    }
    haggle += haggle * 0.1;
    haggle = haggle * adjust;
    return (haggle);
  }
  if (!char_is_npc(seller) && char_is_arlian(seller)) {
    int haggle = (obj_get_cost(obj) * (sell_cost_modifier / 2));
    haggle -= haggle * 0.2;
    haggle = haggle * adjust;
    return (haggle);
  }
  return (int)((obj_get_cost(obj) * (sell_cost_modifier / 2)) * adjust);
}

static void shopping_app(GameWorld *g, std::string_view arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop)
{
  struct obj_data *obj;
  int i, found = false;
  std::string buf;

  if (!is_ok(g, keeper, ch, shop))
    return;

  if (shop_get_lastsort(shop) < char_get_carry_items(keeper))
    sort_keeper_objs(g, keeper, shop);

  if (arg.empty()) {
    buf = str_format("{} What do you want to appraise?", char_get_name(ch));
    do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
    return;
  }
  if (!(obj = get_purchase_obj(g, ch, arg, keeper, shop, true))) {
    do_appraise(g, ch, arg, 0, 0);
    return;
  }

  act(g, "@C$N@W hands you @G$p@W for a moment and let's you examine it before taking it back.@n", true, ch, obj, keeper, act_to::actor);
  act(g, "@c$N@W hands @C$n@W @G$p@W for a moment and let's $m examine it before taking it back.@n", true, ch, obj, keeper, act_to::room);

  if (!char_get_skill(ch, SKILL_APPRAISE)) {
    send_to_char(g, ch, "You are unskilled at appraising.\r\n");
    return;
  }
  improve_skill(g, ch, SKILL_APPRAISE, 1);
  if (char_get_skill(ch, SKILL_APPRAISE) < rand_number(g, 1, 101)) {
    send_to_char(g, ch, "@wYou were completely stumped about the worth of {}@n\r\n", obj_get_short_description(obj));
    char_set_wait(ch, PULSE_2SEC);
    return;
  }
  int displevel = obj_get_level(obj);

  if (obj_get_type_flag(obj) == ITEM_WEAPON && obj_extra_flagged(obj, extra_flag::custom))
    displevel = 20;

  send_to_char(g, ch, "@c---------------------------------------------------------------@n\n");
  send_to_char(g, ch, "@GItem Name   @W: @w{}@n\n", obj_get_short_description(obj));
  send_to_char(g, ch, "@GTrue Value  @W: @Y{}@n\n", add_commas(obj_get_cost(obj)));
  send_to_char(g, ch, "@GItem Min LVL@W: @w{:d}@n\n", displevel);
  if (obj_get_value(obj, VAL_ALL_HEALTH) >= 100) {
    send_to_char(g, ch, "@GCondition   @W: @C{:d}{}@n\n", obj_get_value(obj, VAL_ALL_HEALTH), "%");
  } else if (obj_get_value(obj, VAL_ALL_HEALTH) >= 50) {
    send_to_char(g, ch, "@GCondition   @W: @y{:d}{}@n\n", obj_get_value(obj, VAL_ALL_HEALTH), "%");
  } else if (obj_get_value(obj, VAL_ALL_HEALTH) >= 1) {
    send_to_char(g, ch, "@GCondition   @W: @r{:d}{}@n\n", obj_get_value(obj, VAL_ALL_HEALTH), "%");
  } else {
    send_to_char(g, ch, "@GCondition   @W: @D{:d}{}@n\n", obj_get_value(obj, VAL_ALL_HEALTH), "%");
  }
  send_to_char(g, ch, "@GItem Size   @W:@w {}@n\n", size_names[obj_get_size(obj)]);
  send_to_char(g, ch, "@GItem Weight @W: @w{}@n\n", add_commas(obj_get_weight(obj)));
  if (obj_extra_flagged(obj, extra_flag::slot1) && !obj_extra_flagged(obj, extra_flag::slots_filled)) {
    send_to_char(g, ch, "GToken Slots  @W: @m0/1@n\n");
  } else if (obj_extra_flagged(obj, extra_flag::slot1) && obj_extra_flagged(obj, extra_flag::slots_filled)) {
    send_to_char(g, ch, "GToken Slots  @W: @m1/1@n\n");
  } else if (obj_extra_flagged(obj, extra_flag::slot2) && !obj_extra_flagged(obj, extra_flag::slot_one) && !obj_extra_flagged(obj, extra_flag::slots_filled)) {
    send_to_char(g, ch, "GToken Slots  @W: @m0/2@n\n");
  } else if (obj_extra_flagged(obj, extra_flag::slot2) && obj_extra_flagged(obj, extra_flag::slot_one) && !obj_extra_flagged(obj, extra_flag::slots_filled)) {
    send_to_char(g, ch, "GToken Slots  @W: @m1/2@n\n");
  } else if (obj_extra_flagged(obj, extra_flag::slot2) && !obj_extra_flagged(obj, extra_flag::slots_filled)) {
    send_to_char(g, ch, "GToken Slots  @W: @m2/2@n\n");
  }
  std::string bits = flag_names(obj_get_wear_flags(obj));
  search_replace(bits, "TAKE", "");
  send_to_char(g, ch, "@GWear Loc.   @W:@w{}\n", bits);
  if (obj_get_type_flag(obj) == ITEM_WEAPON) {
    if (obj_extra_flagged(obj, extra_flag::weaplvl1)) {
      send_to_char(g, ch, "@GWeapon Level@W: @D[@C1@D]\n@GDamage Bonus@W: @D[@w5{}@D]@n\r\n", "%");
    } else if (obj_extra_flagged(obj, extra_flag::weaplvl2)) {
      send_to_char(g, ch, "@GWeapon Level@W: @D[@C2@D]\n@GDamage Bonus@W: @D[@w10{}@D]@n\r\n", "%");
    } else if (obj_extra_flagged(obj, extra_flag::weaplvl3)) {
      send_to_char(g, ch, "@GWeapon Level@W: @D[@C3@D]\n@GDamage Bonus@W: @D[@w20{}@D]@n\r\n", "%");
    } else if (obj_extra_flagged(obj, extra_flag::weaplvl4)) {
      send_to_char(g, ch, "@GWeapon Level@W: @D[@C4@D]\n@GDamage Bonus@W: @D[@w30{}@D]@n\r\n", "%");
    } else if (obj_extra_flagged(obj, extra_flag::weaplvl5)) {
      send_to_char(g, ch, "@GWeapon Level@W: @D[@C5@D]\n@GDamage Bonus@W: @D[@w50{}@D]@n\r\n", "%");
    }
  }
  send_to_char(g, ch, "@GItem Bonuses@W:@w");
  for (i = 0; i < MAX_OBJ_AFFECT; i++) {
    if (obj_get_affected(obj)[i].modifier) {
      buf = type_name(apply_types, obj_get_affected(obj)[i].location);
      send_to_char(g, ch, "{} {:+d} to {}", found++ ? "," : "", obj_get_affected(obj)[i].modifier, buf);
      switch (obj_get_affected(obj)[i].location) {
        case APPLY_FEAT:
          send_to_char(g, ch, " ({})", g->feat_list[obj_get_affected(obj)[i].specific].name);
          break;
        case APPLY_SKILL:
          send_to_char(g, ch, " ({})", g->spell_info[obj_get_affected(obj)[i].specific].name);
          break;
      }
    }
  }
  if (!found)
    send_to_char(g, ch, " None@n");
  else
    send_to_char(g, ch, "@n");
  std::string buf2 = flag_names(obj_get_bitvector(obj));
  send_to_char(g, ch, "\n@GSpecial     @W:@w {}", buf2);
  send_to_char(g, ch, "\n@c---------------------------------------------------------------@n\n");
}

static void shopping_buy(GameWorld *g, std::string &arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop)
{
  std::string tempstr;
  std::string tempbuf;
  struct obj_data *obj, *last_obj = nullptr;
  int goldamt = 0, buynum, bought = 0;

  if (!is_ok(g, keeper, ch, shop))
    return;

  if (shop_get_lastsort(shop) < char_get_carry_items(keeper))
    sort_keeper_objs(g, keeper, shop);

  if ((buynum = transaction_amt(arg)) < 0) {
    std::string buf = str_format("{} A negative amount?  Try selling me something.",
                                 char_get_name(ch));
    do_tell(g, keeper, buf, g->cmd_tell, 0);
    return;
  }
  if (arg.empty() || !buynum) {
    std::string buf = str_format("{} What do you want to buy?", char_get_name(ch));
    do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
    return;
  }
  if (!(obj = get_purchase_obj(g, ch, arg, keeper, shop, true)))
    return;

  if (buy_price(g, obj, shop, keeper, ch) > char_get_gold(ch) && !char_adm_flagged(ch, admin_flag::money)) {
    do_tell(g, keeper, npc_message(shop->missing_cash2, char_get_name(ch)), g->cmd_tell, 0);

    switch (shop_get_temper(shop)) {
      case 0:
        do_action(g, keeper, char_get_name(ch), g->cmd_puke, 0);
        return;
      case 1:
        do_echo(g, keeper, "smokes on his joint.", g->cmd_emote, SCMD_EMOTE);
        return;
      default:
        return;
    }
  }
  if (char_get_carry_items(ch) + 1 > char_can_carry_n(ch)) {
    send_to_char(g, ch, "{}: You can't carry any more items.\r\n", fname(obj_get_name(obj)));
    return;
  }
  if (char_get_carry_weight(ch) + obj_get_weight(obj) > getMaxCarryWeight(g, ch)) {
    send_to_char(g, ch, "{}: You can't carry that much weight.\r\n", fname(obj_get_name(obj)));
    return;
  }
  while (obj && (char_get_gold(ch) >= buy_price(g, obj, shop, keeper, ch) || char_adm_flagged(ch, admin_flag::money)) && char_get_carry_items(ch) < char_can_carry_n(ch) && bought < buynum && char_get_carry_weight(ch) + obj_get_weight(obj) <= getMaxCarryWeight(g, ch)) {
    int charged;

    bought++;
    /* Test if producing shop ! */
    if (shop_producing(g, obj, shop)) {
      obj = read_object(g, *obj_get_item_number(obj)); /* a product has a prototype */
      add_unique_id(g, obj);
    } else {
      obj_from_char(g, obj);
      shop_set_lastsort(shop, shop_get_lastsort(shop) - 1);
    }
    obj_to_char(g, obj, ch);
    if (obj_extra_flagged(obj, extra_flag::mature)) {
      obj_set_value(obj, VAL_MAXMATURE, 6);
    }

    charged = buy_price(g, obj, shop, keeper, ch);
    goldamt += charged;
    if (!char_adm_flagged(ch, admin_flag::money))
      char_set_gold(ch, char_get_gold(ch) - (charged));
    else {
      send_to_imm(g, "IMM PURCHASE: {} has purchased {} for free.", char_get_name(ch), obj_get_short_description(obj));
      log_imm_action(g, "IMM PURCHASE: {} has purchased {} for free.", char_get_name(ch), obj_get_short_description(obj));
    }

    last_obj = obj;
    obj      = get_purchase_obj(g, ch, arg, keeper, shop, false);
    if (!same_obj(obj, last_obj))
      break;
  }

  if (bought < buynum) {
    std::string buf;

    if (!obj || !same_obj(last_obj, obj))
      buf = str_format("{} I only have {:d} to sell you.", char_get_name(ch), bought);
    else if (char_get_gold(ch) < buy_price(g, obj, shop, keeper, ch))
      buf = str_format("{} You can only afford {:d}.", char_get_name(ch), bought);
    else if (char_get_carry_items(ch) >= char_can_carry_n(ch))
      buf = str_format("{} You can only hold {:d}.", char_get_name(ch), bought);
    else if (char_get_carry_weight(ch) + obj_get_weight(obj) > getMaxCarryWeight(g, ch))
      buf = str_format("{} You can only carry {:d}.", char_get_name(ch), bought);
    else
      buf = str_format("{} Something screwy only gave you {:d}.", char_get_name(ch), bought);
    do_tell(g, keeper, buf, g->cmd_tell, 0);
  }
  if (!char_adm_flagged(ch, admin_flag::money))
    char_set_gold(keeper, char_get_gold(keeper) + (goldamt));

  tempstr = times_message(first_obj(g, char_get_inventory(ch)), {}, bought);

  tempbuf = str_format("$n buys {}.", tempstr);
  act(g, tempbuf, false, ch, obj, nullptr, act_to::room);

  tempbuf = npc_message(shop->message_buy, char_get_name(ch), goldamt);
  do_tell(g, keeper, tempbuf.c_str(), g->cmd_tell, 0);

  send_to_char(g, ch, "You now have {}.\r\n", tempstr);

  if (shop_uses_bank(shop))
    if (char_get_gold(keeper) > MAX_OUTSIDE_BANK) {
      shop_set_bank(shop, shop_get_bank(shop) + (char_get_gold(keeper) - MAX_OUTSIDE_BANK));
      char_set_gold(keeper, MAX_OUTSIDE_BANK);
    }
}

static struct obj_data *get_selling_obj(GameWorld *g, struct char_data *ch, std::string &name, struct char_data *keeper, struct shop_data *shop, bool msg)
{
  std::string buf;
  struct obj_data *obj;
  int result;

  if (!(obj = get_obj_in_list_vis(g, ch, name, nullptr, char_get_inventory(ch)))) {
    if (msg) {
      std::string tbuf = npc_message(shop->no_such_item2, char_get_name(ch));
      do_tell(g, keeper, tbuf.c_str(), g->cmd_tell, 0);
    }
    return (nullptr);
  }
  if ((result = trade_with(g, obj, shop)) == OBJECT_OK)
    return (obj);

  if (!msg)
    return (nullptr);

  switch (result) {
    case OBJECT_NOVAL:
      buf = str_format("{} You've got to be kidding, that thing is worthless!", char_get_name(ch));
      break;
    case OBJECT_NOTOK:
      buf = npc_message(shop->do_not_buy, char_get_name(ch));
      break;
    case OBJECT_DEAD:
      buf = str_format("{} {}", char_get_name(ch), MSG_NO_USED_WANDSTAFF);
      break;
    default:
      mud_log("SYSERR: Illegal return value of {:d} from trade_with() ({})", result, __FILE__); /* Someone might rename it... */
      buf = str_format("{} An error has occurred.", char_get_name(ch));
      break;
  }
  do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
  return (nullptr);
}

static struct obj_data *slide_obj(GameWorld *g, struct obj_data *obj, struct char_data *keeper,
                                  struct shop_data *shop)
/*
   This function is a slight hack!  To make sure that duplicate items are
   only listed once on the "list", this function groups "identical"
   objects together on the shopkeeper's inventory list.  The hack involves
   knowing how the list is put together, and manipulating the order of
   the objects on the list.  (But since most of DIKU is not encapsulated,
   and information hiding is almost never used, it isn't that big a deal) -JF
*/
{

  if (shop_get_lastsort(shop) < char_get_carry_items(keeper))
    sort_keeper_objs(g, keeper, shop);

  /* Extract the object if it is identical to one produced */
  if (shop_producing(g, obj, shop)) {
    const obj_vnum produced = *obj_get_item_number(obj); /* a product has a prototype */
    extract_obj(g, obj);
    return (obj_proto_of(g, produced));
  }
  shop_set_lastsort(shop, shop_get_lastsort(shop) + 1);
  /* it goes just after the first copy of it, to keep them together, or first if there is none */
  struct obj_data *copy = find_first(char_inventory(g, keeper), [&](struct obj_data *o) { return same_obj(obj, o); });
  obj_to_char(g, obj, keeper);
  if (copy)
    char_inventory_slot(keeper)->place_after(obj_get_id(obj), obj_get_id(copy));
  return (obj);
}

static void sort_keeper_objs(GameWorld *g, struct char_data *keeper, struct shop_data *shop)
{
  std::vector<struct obj_data *> taken;
  struct obj_data *temp;

  while (shop_get_lastsort(shop) < char_get_carry_items(keeper)) {
    temp = first_obj(g, char_get_inventory(keeper));
    obj_from_char(g, temp);
    taken.push_back(temp);
  }

  /* the last one taken first */
  while (!taken.empty()) {
    temp = taken.back();
    taken.pop_back();
    if (shop_producing(g, temp, shop) &&
        !get_obj_in_list_num(g, *obj_get_item_number(temp), char_get_inventory(keeper))) {
      obj_to_char(g, temp, keeper);
      shop_set_lastsort(shop, shop_get_lastsort(shop) + 1);
    } else
      slide_obj(g, temp, keeper, shop);
  }
}

static void shopping_sell(GameWorld *g, std::string &arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop)
{
  std::string tempstr;
  std::string tempbuf;
  struct obj_data *obj;
  int sellnum, sold = 0, goldamt = 0;

  if (!(is_ok(g, keeper, ch, shop)))
    return;

  if ((sellnum = transaction_amt(arg)) < 0) {
    std::string buf = str_format("{} A negative amount?  Try buying something.", char_get_name(ch));
    do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
    return;
  }
  if (arg.empty() || !sellnum) {
    std::string buf = str_format("{} What do you want to sell??", char_get_name(ch));
    do_tell(g, keeper, buf, g->cmd_tell, 0);
    return;
  }
  std::string_view rest = arg;
  std::string name      = take_arg(rest);
  if (!(obj = get_selling_obj(g, ch, name, keeper, shop, true)))
    return;

  if (obj_get_type_flag(obj) == ITEM_PLANT && obj_get_value(obj, VAL_WATERLEVEL) <= -10) {
    std::string buf = str_format("{} That thing is dead!", char_get_name(ch));
    do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
    return;
  }

  if (!(is_ok_obj(g, keeper, ch, obj, shop)))
    return;

  if (char_get_gold(keeper) + shop_get_bank(shop) < sell_price(g, obj, shop, keeper, ch)) {
    std::string buf = npc_message(shop->missing_cash1, char_get_name(ch));
    do_tell(g, keeper, buf.c_str(), g->cmd_tell, 0);
    return;
  }
  while (obj && char_get_gold(keeper) + shop_get_bank(shop) >= sell_price(g, obj, shop, keeper, ch) && sold < sellnum) {
    int charged = sell_price(g, obj, shop, keeper, ch);

    goldamt += charged;
    char_set_gold(keeper, char_get_gold(keeper) - (charged));

    sold++;
    obj_from_char(g, obj);
    slide_obj(g, obj, keeper, shop); /* Seems we don't use return value. */
    obj = get_selling_obj(g, ch, name, keeper, shop, false);
  }

  if (sold < sellnum) {
    std::string buf;

    if (!obj)
      buf = str_format("{} You only have {:d} of those.", char_get_name(ch), sold);
    else if (char_get_gold(keeper) + shop_get_bank(shop) < sell_price(g, obj, shop, keeper, ch))
      buf = str_format("{} I can only afford to buy {:d} of those.", char_get_name(ch), sold);
    else
      buf = str_format("{} Something really screwy made me buy {:d}.", char_get_name(ch), sold);

    do_tell(g, keeper, buf, g->cmd_tell, 0);
  }
  tempstr = times_message(nullptr, name, sold);
  tempbuf = str_format("$n sells something to {}.\r\n", char_get_name(keeper));
  act(g, tempbuf, false, ch, obj, nullptr, act_to::room);

  tempbuf = npc_message(shop->message_sell, char_get_name(ch), goldamt);
  do_tell(g, keeper, tempbuf.c_str(), g->cmd_tell, 0);

  send_to_char(g, ch, "The shopkeeper gives you {} zenni.\r\n", add_commas(goldamt));
  if (char_get_gold(ch) + goldamt > char_gold_carry(ch)) {
    goldamt = (char_get_gold(ch) + goldamt) - char_gold_carry(ch);
    char_set_gold(ch, char_gold_carry(ch));
    char_set_bank_gold(ch, char_get_bank_gold(ch) + (goldamt));
    send_to_char(g, ch, "You couldn't hold all of the money. The rest was deposited for you.\r\n");
  } else {
    char_set_gold(ch, char_get_gold(ch) + (goldamt));
  }

  if (char_get_gold(keeper) < MIN_OUTSIDE_BANK) {
    goldamt = MIN(MAX_OUTSIDE_BANK - char_get_gold(keeper), shop_get_bank(shop));
    shop_set_bank(shop, shop_get_bank(shop) - (goldamt));
    char_set_gold(keeper, char_get_gold(keeper) + (goldamt));
  }
}

static void shopping_value(GameWorld *g, std::string_view arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop)
{
  std::string buf;
  struct obj_data *obj;

  if (!is_ok(g, keeper, ch, shop))
    return;

  if (arg.empty()) {
    buf = str_format("{} What do you want me to evaluate??", char_get_name(ch));
    do_tell(g, keeper, buf, g->cmd_tell, 0);
    return;
  }
  std::string name = take_arg(arg);
  if (!(obj = get_selling_obj(g, ch, name, keeper, shop, true)))
    return;

  if (!is_ok_obj(g, keeper, ch, obj, shop))
    return;

  buf = str_format("{} I'll give you {:d} zenni for that!", char_get_name(ch), sell_price(g, obj, shop, keeper, ch));
  do_tell(g, keeper, buf, g->cmd_tell, 0);
}

static std::string list_object(GameWorld *g, struct obj_data *obj, int cnt, int aindex, struct shop_data *shop, struct char_data *keeper, struct char_data *ch)
{
  std::string itemname;
  std::string quantity; /* "Unlimited" or "%d" */

  if (shop_producing(g, obj, shop))
    quantity = "Unlimited";
  else
    quantity = str_format("{:d}", cnt);

  if (obj_get_type_flag(obj) == ITEM_WAND || obj_get_type_flag(obj) == ITEM_STAFF)
    itemname = str_format("{}{}", obj_get_short_description(obj),
                          obj_get_value(obj, VAL_WAND_CHARGES) < obj_get_value(obj, VAL_WAND_MAXCHARGES) ? " (partially used)" : "");
  else
    itemname = str_format("{}", obj_get_short_description(obj));
  if (obj_extra_flagged(obj, extra_flag::broken))
    itemname += " [broken]";

  CAP(itemname);

  int displevel = obj_get_level(obj);

  if (obj_get_type_flag(obj) == ITEM_WEAPON && obj_extra_flagged(obj, extra_flag::custom))
    displevel = 20;

  return str_format(" {:>2d})  {:>9} {} {:>3d} {:>13}\r\n", aindex, quantity,
                    printf_width(itemname, count_color_chars(itemname.c_str()) + 36, true), displevel,
                    add_commas(buy_price(g, obj, shop, keeper, ch)));
}

static void shopping_list(GameWorld *g, std::string_view arg, struct char_data *ch, struct char_data *keeper, struct shop_data *shop)
{
  std::string buf;
  struct obj_data *last_obj = nullptr;
  int cnt = 0, lindex = 0; bool found = false;
  /* cnt is the number of that particular object available */

  if (!is_ok(g, keeper, ch, shop))
    return;

  if (shop_get_lastsort(shop) < char_get_carry_items(keeper))
    sort_keeper_objs(g, keeper, shop);

  std::string name = take_arg(arg);

  buf = " ##   Available   Item                             Min. Lvl       Cost\r\n"
        "----------------------------------------------------------------------\r\n";
  if (char_get_inventory(keeper))
    for (obj_data *obj : char_inventory(g, keeper))
      if (char_can_see_obj(g, ch, obj) && obj_get_cost(obj) > 0) {
        if (!last_obj) {
          last_obj = obj;
          cnt      = 1;
        } else if (same_obj(last_obj, obj))
          cnt++;
        else {
          lindex++;
          if (name.empty() || isname(name, obj_get_name(last_obj))) {
            buf += list_object(g, last_obj, cnt, lindex, shop, keeper, ch);
            found = true;
          }
          cnt      = 1;
          last_obj = obj;
        }
      }
  lindex++;
  if (!last_obj) /* we actually have nothing in our list for sale, period */
    send_to_char(g, ch, "Currently, there is nothing for sale.\r\n");
  else if (!name.empty() && !found) /* nothing the char was looking for was found */
    send_to_char(g, ch, "Presently, none of those are for sale.\r\n");
  else {
    if (name.empty() || isname(name, obj_get_name(last_obj))) /* show last obj */
      buf += list_object(g, last_obj, cnt, lindex, shop, keeper, ch);
    buf += str_format("@W[@wYour Zenni@D: @Y{}@W]", add_commas(char_get_gold(ch)));
    send_to_char(g, ch, buf);
  }
}

bool ok_shop_room(GameWorld *g, struct shop_data *shop, std::optional<room_vnum> room)
{
  return std::ranges::contains(shop_rooms(shop), room);
}

SPECIAL(shop_keeper)
{
  struct char_data *keeper = (struct char_data *)me;
  struct shop_data *shop;

  shop = find_first(g->shops.all(), [&](shop_data *s) { return shop_get_keeper(s) == char_get_nr(keeper); });
  if (!shop)
    return false;

  if (shop_get_func(shop)) /* Check secondary function */
    if ((shop_get_func(shop))(g, ch, me, cmd, argument))
      return true;

  if (keeper == ch) {
    if (cmd)
      shop_set_lastsort(shop, 0); /* Safety in case "drop all" */
    return false;
  }
  if (!ok_shop_room(g, shop, char_get_in_room(ch)))
    return false;

  if (!char_is_awake(keeper))
    return false;

  if (CMD_IS(g, "steal")) {
    std::string argm;

    if (!shop_allows_steal(shop)) {
      argm = str_format("$N shouts '{}'", MSG_NO_STEAL_HERE);
      act(g, argm, false, ch, nullptr, keeper, act_to::actor);
      act(g, argm, false, ch, nullptr, keeper, act_to::room);
      do_action(g, keeper, char_get_name(ch), g->cmd_slap, 0);

      return true;
    }
    return false;
  }

  std::string line(argument); /* buying and selling take the amount off its front */
  if (CMD_IS(g, "buy")) {
    shopping_buy(g, line, ch, keeper, shop);
    return true;
  }
  if (CMD_IS(g, "sell")) {
    shopping_sell(g, line, ch, keeper, shop);
    return true;
  }
  if (CMD_IS(g, "value")) {
    shopping_value(g, line, ch, keeper, shop);
    return true;
  }
  if (CMD_IS(g, "list")) {
    shopping_list(g, line, ch, keeper, shop);
    return true;
  }
  if (CMD_IS(g, "appraise")) {
    shopping_app(g, line, ch, keeper, shop);
    return true;
  }
  return false;
}

void assign_the_shopkeepers(GameWorld *g)
{

  g->cmd_say   = find_command(g, "say");
  g->cmd_tell  = find_command(g, "tell");
  g->cmd_emote = find_command(g, "emote");
  g->cmd_slap  = find_command(g, "slap");
  g->cmd_puke  = find_command(g, "puke");

  for (struct shop_data *cindex : g->shops.all()) {
    if (!shop_get_keeper(cindex))
      continue;

    /* Having rshop_get_func() as 'shop_keeper' will cause infinite recursion. */
    if (mob_index_of(g, shop_get_keeper(cindex))->func && mob_index_of(g, shop_get_keeper(cindex))->func != shop_keeper)
      shop_set_func(cindex, mob_index_of(g, shop_get_keeper(cindex))->func);

    mob_index_of(g, shop_get_keeper(cindex))->func = shop_keeper;
  }
}

static std::string customer_string(GameWorld *g, struct shop_data *shop, bool detailed)
{
  std::string buf;

  for (int sindex = 0; sindex < NUM_TRADER_NAMES; sindex++) {
    trade_flag flag = *flag_from_index<trade_flag>(sindex);
    if (detailed) {
      if (!shop_trade_flagged(shop, flag))
        buf += str_format(", {}", trade_letters[sindex]);
    } else
      buf += shop_trade_flagged(shop, flag) ? '_' : first_char(trade_letters[sindex]);
  }
  return buf;
}

static void list_all_shops(GameWorld *g, struct char_data *ch)
{
  std::string buf = " ##   Virtual   Where    Keeper    Buy   Sell   Customers\r\n"
                    "---------------------------------------------------------\r\n";
  std::string buf1;

  int number = 0;
  for (struct shop_data *shop : g->shops.all()) {
    number++;
    if (!shop_get_keeper(shop))
      buf1 = "<NONE>";
    else
      buf1 = str_format("{:>6d}", mob_index_of(g, shop_get_keeper(shop))->vnum);

    buf += str_format("{:>3d}   {:>6d}   {:>6d}    {}   {:>3.2f}   {:>3.2f}    {}\r\n",
                      number, shop_get_vnum(shop), shop_rooms(shop).empty() ? -1 : shop_rooms(shop)[0].value, buf1,
                      shop_get_profit_sell(shop), shop_get_profit_buy(shop),
                      customer_string(g, shop, false));
  }

  send_to_char(g, ch, buf);
}

static void list_detailed_shop(GameWorld *g, struct char_data *ch, struct shop_data *shop)
{
  struct char_data *k;
  int sindex, column;

  int place = 0; /* shown as its number, as it was when shops were kept in an array */
  for (struct shop_data *other : g->shops.all()) {
    place++;
    if (other == shop)
      break;
  }
  send_to_char(g, ch, "Vnum:       [{:>5d}], Rnum: [{:>5d}]\r\n", shop_get_vnum(shop), place);

  send_to_char(g, ch, "Rooms:      ");
  column = 12; /* ^^^ strlen ^^^ */
  for (sindex = 0; sindex < (int)shop_rooms(shop).size(); sindex++) {
    std::string buf1;
    room_vnum temp;

    if (sindex) {
      send_to_char(g, ch, ", ");
      column += 2;
    }

    if (room_of(g, temp = shop_rooms(shop)[sindex]))
      buf1 = str_format("{} (#{:d})", room_get_name(g, temp), temp);
    else
      buf1 = str_format("<UNKNOWN> (#{:d})", shop_rooms(shop)[sindex]);
    int linelen = static_cast<int>(buf1.size());

    /* Implementing word-wrapping: assumes screen-size == 80 */
    if (linelen + column >= 78 && column >= 20) {
      send_to_char(g, ch, "\r\n            ");
      /* 12 is to line up with "Rooms:" printed first, and spaces above. */
      column = 12;
    }

    if (!send_to_char(g, ch, buf1))
      return;
    column += linelen;
  }
  if (!sindex)
    send_to_char(g, ch, "Rooms:      None!");

  send_to_char(g, ch, "\r\nShopkeeper: ");
  if (shop_get_keeper(shop).has_value()) {
    send_to_char(g, ch, "{} (#{:d}), Special Function: {}\r\n",
                 char_get_name(mob_proto_of(g, shop_get_keeper(shop))),
                 mob_index_of(g, shop_get_keeper(shop))->vnum,
                 YESNO(shop_get_func(shop)));

    if ((k = get_char_num(g, *shop_get_keeper(shop))))
      send_to_char(g, ch, "Coins:      [{:>9d}], Bank: [{:>9d}] (Total: {:d})\r\n",
                   char_get_gold(k), shop_get_bank(shop), char_get_gold(k) + shop_get_bank(shop));
  } else
    send_to_char(g, ch, "<NONE>\r\n");

  std::string customers = customer_string(g, shop, true);
  send_to_char(g, ch, "Customers:  {}\r\n", customers.empty() ? "None" : customers);

  send_to_char(g, ch, "Produces:   ");
  column = 12; /* ^^^ strlen ^^^ */
  for (sindex = 0; sindex < (int)shop_products(shop).size(); sindex++) {
    if (sindex) {
      send_to_char(g, ch, ", ");
      column += 2;
    }
    std::string buf1 = str_format("{} (#{:d})",
                                  obj_get_short_description(obj_proto_of(g, shop_products(shop)[sindex])),
                                  obj_index_of(g, shop_products(shop)[sindex])->vnum);
    int linelen      = static_cast<int>(buf1.size());

    /* Implementing word-wrapping: assumes screen-size == 80 */
    if (linelen + column >= 78 && column >= 20) {
      send_to_char(g, ch, "\r\n            ");
      /* 12 is to line up with "Produces:" printed first, and spaces above. */
      column = 12;
    }

    if (!send_to_char(g, ch, buf1))
      return;
    column += linelen;
  }
  if (!sindex)
    send_to_char(g, ch, "Produces:   Nothing!");

  send_to_char(g, ch, "\r\nBuys:       ");
  column = 12; /* ^^^ strlen ^^^ */
  for (sindex = 0; sindex < (int)shop_buy_types(shop).size(); sindex++) {
    if (sindex) {
      send_to_char(g, ch, ", ");
      column += 2;
    }

    std::string buf1 = str_format("{} (#{:d}) [{}]",
                                  item_types[shop_buy_types(shop)[sindex].type],
                                  shop_buy_types(shop)[sindex].type,
                                  or_if_empty(shop_buy_get_keywords(&shop_buy_types(shop)[sindex]), "all"));
    size_t linelen   = buf1.size();

    /* Implementing word-wrapping: assumes screen-size == 80 */
    if (linelen + column >= 78 && column >= 20) {
      send_to_char(g, ch, "\r\n            ");
      /* 12 is to line up with "Buys:" printed first, and spaces above. */
      column = 12;
    }

    if (!send_to_char(g, ch, buf1))
      return;
    column += linelen;
  }
  if (!sindex)
    send_to_char(g, ch, "Buys:       Nothing!");

  send_to_char(g, ch, "\r\nBuy at:     [{:>4.2f}], Sell at: [{:>4.2f}], Open: [{:d}-{:d}, {:d}-{:d}]\r\n",
               shop_get_profit_sell(shop), shop_get_profit_buy(shop), shop_get_open1(shop),
               shop_get_close1(shop), shop_get_open2(shop), shop_get_close2(shop));

  /* Need a local buffer. */
  {
    std::string buf1 = flag_mask_names(shop_get_bitvector(shop));
    send_to_char(g, ch, "Bits:       {}\r\n", buf1);
  }
}

void show_shops(GameWorld *g, struct char_data *ch, std::string_view arg)
{
  struct shop_data *shop;

  if (arg.empty())
    list_all_shops(g, ch);
  else {
    if (arg == ".") {
      shop = find_first(g->shops.all(), [&](shop_data *s) { return ok_shop_room(g, s, char_get_in_room(ch)); });
      if (!shop) {
        send_to_char(g, ch, "This isn't a shop!\r\n");
        return;
      }
    } else if (is_number(arg)) {
      int n = parse_int(arg); /* the shop's place in the list */
      shop  = find_first(g->shops.all(), [&](shop_data *) { return --n == 0; });
    } else
      shop = nullptr;

    if (!shop) {
      send_to_char(g, ch, "Illegal shop number.\r\n");
      return;
    }
    list_detailed_shop(g, ch, shop);
  }
}

void destroy_shops(GameWorld *g)
{
  g->shops.clear();
}

int count_shops(GameWorld *g, vnum_range range)
{
  int j = 0;

  for (struct shop_data *shop : g->shops.all())
    if (range.holds(shop_get_vnum(shop)))
      j++;
  return j;
}

static bool shop_trade_flagged(const struct shop_data *rec, trade_flag flag)
{
  return rec->with_who.test(flag);
}

void shop_trade_set(struct shop_data *rec, trade_flag flag, bool on)
{
  rec->with_who.set(flag, on);
}

bool shop_trade_toggle(struct shop_data *rec, trade_flag flag)
{
  rec->with_who.toggle(flag);
  return rec->with_who.test(flag);
}
