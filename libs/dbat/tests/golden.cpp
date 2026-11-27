/*
 * dbat_golden DIR: writes golden fixtures for the Python port (PYTHON_PORT.md, milestone P1): what the C++ gives for a
 * fixed list of inputs to its foundations, one JSON Lines file per area, for the Python to match exactly.
 *
 *   rng.jsonl      circle_random() sequences, rand_number(), large_rand(), dice(), axion_dice(), roll_aff_duration()
 *   cint.jsonl     C integer semantics: / and % on int and int64, narrowing and float-to-integer conversions
 *   strings.jsonl  stringutils.hpp and c_atol()/c_atoll()
 *   args.jsonl     args.hpp: take_arg(), take_word(), take_quoted(), skip_spaces(), the fill and reserved words
 *   format.jsonl   every std::format spec the code uses, on values of each type, plus the printf_* helpers
 *   colour.jsonl   colourize(): @ codes to ANSI, or stripped
 *   io.jsonl       io/reader.hpp and io/paths.hpp: sscanf()-style numbers, ranges and floats, flag letters, fields,
 *                  text_reader and line_cursor over sample files, index files and player file paths
 *   dg.jsonl       dg/program.hpp and dg/expr.hpp: each script's lines, errors and tree, for edge cases and every
 *                  trigger in tests/scripts
 *   commands.jsonl the command table: each entry's name, sort, minimum position, whether it has a function, minimum
 *                  levels and subcommand
 *   flags.jsonl    flag_set.hpp on every flag family: names, lookups and the name lists of word patterns, and
 *                  name_table.hpp's reads past the end
 *
 * Each line is one case: {"f": what was called, "a": its arguments, "r": the result, ...}. Strings are byte strings:
 * each byte is written as the code point of the same number (bytes from 0x80 as \u0080..ÿ), so Python reads a
 * byte b back as chr(b). Needs no data/ files and no world. The C++ is frozen, so the fixtures only change if this
 * file does.
 */
#include <algorithm>
#include <cfloat>
#include <cmath>
#include <climits>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <filesystem>
#include <format>
#include <fstream>
#include <initializer_list>
#include <span>
#include <string>
#include <string_view>
#include <tuple>
#include <utility>
#include <variant>
#include <memory>
#include <vector>

#include "dbat/args.hpp"
#include "dbat/consts/colors.hpp"
#include "dbat/format.hpp"
#include "dbat/game_world.hpp"
#include "dbat/io/reader.hpp"
#include "dbat/interpreter.hpp"
#include "dbat/command.hpp"
#include "dbat/dg/program.hpp"
#include "dbat/io/paths.hpp"
#include "dbat/fileop.hpp"
#include "dbat/random.hpp"
#include "dbat/stringutils.hpp"
#include "dbat/consts/adminflags.hpp"
#include "dbat/consts/affflags.hpp"
#include "dbat/consts/directions.hpp"
#include "dbat/consts/exitflags.hpp"
#include "dbat/consts/itemdata.hpp"
#include "dbat/consts/mobflags.hpp"
#include "dbat/consts/playerflags.hpp"
#include "dbat/consts/prefflags.hpp"
#include "dbat/consts/roomflags.hpp"
#include "dbat/consts/sectortypes.hpp"
#include "dbat/consts/shopflags.hpp"
#include "dbat/consts/tradeflags.hpp"
#include "dbat/consts/triggers.hpp"
#include "dbat/consts/zoneflags.hpp"
#include "dbat/db.hpp"
#include "dbat/house.hpp"
#include "dbat/search.hpp"
#include "dbat/spells.hpp"

#include "../src/net/comm_internal.hpp"

namespace {

/* ---- JSON ---- */

std::string js(std::string_view s)
{
  std::string out = "\"";
  for (char ch : s) {
    const auto c = static_cast<unsigned char>(ch);
    if (c == '"')
      out += "\\\"";
    else if (c == '\\')
      out += "\\\\";
    else if (c < 0x20 || c >= 0x7f)
      out += std::format("\\u{:04x}", c);
    else
      out += static_cast<char>(c);
  }
  return out + "\"";
}
std::string js(const std::string &s) { return js(std::string_view(s)); }
std::string js(const char *s) { return js(std::string_view(s)); }
std::string js(bool b) { return b ? "true" : "false"; }
std::string js(char c) { return js(std::string_view(&c, 1)); }
std::string js(int v) { return std::format("{}", v); }
std::string js(long v) { return std::format("{}", v); }
std::string js(long long v) { return std::format("{}", v); }
std::string js(unsigned v) { return std::format("{}", v); }
std::string js(unsigned long v) { return std::format("{}", v); }
std::string js(unsigned long long v) { return std::format("{}", v); }
/* shortest round trip: Python's float() reads back the same double; infinity and NaN, which JSON has no numbers for,
   as the strings "inf", "-inf", "nan" and "-nan" */
std::string js(double v) { return std::isfinite(v) ? std::format("{}", v) : "\"" + std::format("{}", v) + "\""; }

template <class T> std::string js_list(const std::vector<T> &v)
{
  std::string out = "[";
  for (size_t i = 0; i < v.size(); i++)
    out += (i ? "," : "") + js(v[i]);
  return out + "]";
}

/* one fixture file: a line per case */
class fixture_file {
public:
  fixture_file(const std::filesystem::path &dir, std::string_view name) : out_(dir / name, std::ios::binary)
  {
    if (!out_) {
      std::fprintf(stderr, "can't write %s\n", (dir / name).c_str());
      std::exit(1);
    }
  }
  /* {"f": f, "a": [args], "r": result, extra...}; args and result already JSON */
  void line(std::string_view f, std::initializer_list<std::string> args, const std::string &result, const std::string &extra = "")
  {
    std::string a = "[";
    size_t i      = 0;
    for (const std::string &s : args)
      a += (i++ ? "," : "") + s;
    a += "]";
    out_ << "{\"f\":" << js(f) << ",\"a\":" << a << ",\"r\":" << result << extra << "}\n";
    cases_++;
  }
  size_t cases() const { return cases_; }

private:
  std::ofstream out_;
  size_t cases_ = 0;
};

/* ---- rng.jsonl ---- */

void rng(const std::filesystem::path &dir)
{
  fixture_file f(dir, "rng.jsonl");
  GameWorld *g = game_world_create();

  /* raw sequences, including the seeds that misbehave: 0 sticks, and seeds past int's range go through int on the
     first step */
  for (unsigned long seed : {1UL, 2UL, 42UL, 12345UL, 1700000000UL, 2147483646UL, 2147483647UL, 0UL, 2147483648UL,
                             4294967295UL, 4294967301UL, 9223372036854775807UL, 18446744073709551615UL}) {
    circle_srandom(g, seed);
    std::vector<unsigned long> seq;
    for (int i = 0; i < 25; i++)
      seq.push_back(circle_random(g));
    f.line("circle_random", {js(seed), js(25)}, js_list(seq));
  }

  /* calls in a row from one seed, each with the seed after it, so a Python generator can follow along. The result
     is made before the line, since C++ doesn't fix the order a call's arguments are worked out in. */
  auto line = [&](std::string_view fn, std::initializer_list<std::string> args, const std::string &result) {
    f.line(fn, args, result, ",\"seed\":" + js(g->rng_seed));
  };
  circle_srandom(g, 42);
  for (auto [from, to] : std::initializer_list<std::pair<int, int>>{
           {1, 10}, {10, 1}, {0, 0}, {-5, 5}, {5, -5}, {-100, -1}, {0, 13}, {1, 100}, {1, 101}, {0, 1},
           {INT_MIN, INT_MAX}, {INT_MAX, INT_MIN}, {INT_MIN, INT_MIN}, {INT_MAX - 1, INT_MAX}, {-1, 0}, {1, 60}})
    for (int rep = 0; rep < 3; rep++)
      line("rand_number", {js(from), js(to)}, js(rand_number(g, from, to)));

  for (auto [from, to] : std::initializer_list<std::pair<int64_t, int64_t>>{
           {1, 10}, {-5, 5}, {0, 1000000000000LL}, {-1000000000000LL, 0}, {1000000000000LL, 1},
           {-(1LL << 61), 1LL << 61}, {LLONG_MIN / 4, LLONG_MAX / 4}, {7, 7}})  /* wider ranges overflow to - from + 1 */
    for (int rep = 0; rep < 3; rep++)
      line("large_rand", {js(static_cast<long long>(from)), js(static_cast<long long>(to))},
           js(static_cast<long long>(large_rand(g, from, to))));

  for (auto [num, size] : std::initializer_list<std::pair<int, int>>{{1, 6}, {3, 6}, {2, 20}, {10, 1}, {0, 6}, {3, 0}, {-1, 6}, {3, -6}, {100, 100}})
    line("dice", {js(num), js(size)}, js(dice(g, num, size)));

  for (int adjust : {0, 10, -10, -50, -200, 200, INT_MIN / 2})
    for (int rep = 0; rep < 3; rep++)
      line("axion_dice", {js(adjust)}, js(axion_dice(g, adjust)));

  for (auto [num, add] : std::initializer_list<std::pair<int, int>>{{100, 0}, {100, 5}, {0, 0}, {19, 0}, {20, 3}, {-25, 0}, {-100, 10}, {1000, -1}})
    line("roll_aff_duration", {js(num), js(add)}, js(roll_aff_duration(g, num, add)));

  game_world_destroy(g);
  std::printf("rng.jsonl: %zu cases\n", f.cases());
}

/* ---- cint.jsonl ---- */

void cint(const std::filesystem::path &dir)
{
  fixture_file f(dir, "cint.jsonl");

  for (int a : {-7, -6, -1, 0, 1, 6, 7, 100, -100, INT_MAX, INT_MIN, INT_MIN + 1})
    for (int b : {-7, -3, -2, -1, 1, 2, 3, 7, 10, 100}) {
      if (a == INT_MIN && b == -1)
        continue; /* undefined in C: the processor traps */
      f.line("div_int", {js(a), js(b)}, js(a / b));
      f.line("mod_int", {js(a), js(b)}, js(a % b));
    }
  for (long long a : {-7LL, 7LL, -1000000000000LL, 1000000000000LL, LLONG_MAX, LLONG_MIN + 1})
    for (long long b : {-3LL, 3LL, -1000LL, 1000LL, 7LL}) {
      f.line("div_int64", {js(a), js(b)}, js(a / b));
      f.line("mod_int64", {js(a), js(b)}, js(a % b));
    }

  /* narrowing: int64 to int keeps the low 32 bits, as two's complement */
  for (long long v : {0LL, 1LL, -1LL, 2147483647LL, 2147483648LL, 4294967295LL, 4294967296LL, 4294967301LL, -2147483649LL,
                      1099511627899LL, -1099511627899LL, LLONG_MAX, LLONG_MIN})
    f.line("int64_to_int", {js(v)}, js(static_cast<int>(v)));
  for (int v : {0, 1, -1, -2, INT_MIN, INT_MAX})
    f.line("int_to_unsigned", {js(v)}, js(static_cast<unsigned>(v)));
  for (long long v : {0LL, -1LL, LLONG_MIN, 4294967296LL})
    f.line("int64_to_uint64", {js(v)}, js(static_cast<unsigned long long>(v)));
  for (int v : {65, 321, -1, 255, 256, -129, 0})
    f.line("int_to_char", {js(v)}, js(static_cast<int>(static_cast<signed char>(v))));

  /* unsigned 32-bit arithmetic wraps */
  for (unsigned a : {0U, 1U, 4294967295U, 2147483648U, 123456789U})
    for (unsigned b : {0U, 1U, 4294967295U, 1000U}) {
      f.line("add_u32", {js(a), js(b)}, js(a + b));
      f.line("sub_u32", {js(a), js(b)}, js(a - b));
      f.line("mul_u32", {js(a), js(b)}, js(a * b));
    }

  /* float to integer truncates toward zero (only values in range: the rest are undefined) */
  for (double v : {0.0, 0.5, -0.5, 0.9999999, -0.9999999, 2.5, -2.5, 2.9, -2.9, 1e9, -1e9, 2147483647.9, -2147483648.9, 123.456})
    f.line("double_to_int", {js(v)}, js(static_cast<int>(v)));
  for (double v : {0.5, -0.5, 1e15 + 0.5, -1e15 - 0.5, 9007199254740993.0, 1e18, -1e18})
    f.line("double_to_int64", {js(v)}, js(static_cast<long long>(v)));
  /* int64 through double loses precision past 2^53 */
  for (long long v : {9007199254740992LL, 9007199254740993LL, 9007199254740995LL, 123456789012345678LL, -123456789012345678LL})
    f.line("int64_via_double", {js(v)}, js(static_cast<long long>(static_cast<double>(v))));
  /* int * double, as the game scales stats: computed in double, truncated when stored */
  for (long long a : {7LL, 1000LL, 123456789LL, -77LL, 1000000000000LL})
    for (double m : {0.5, 0.25, 0.1, 1.1, 0.333, 2.5, -0.75})
      f.line("int64_times_double_to_int64", {js(a), js(m)}, js(static_cast<long long>(static_cast<double>(a) * m)));

  std::printf("cint.jsonl: %zu cases\n", f.cases());
}

/* ---- strings.jsonl ---- */

/* inputs that catch the differences from Python: C-locale ctype (no byte from 0x80 is a space or a letter), atoi's
   rules, colour codes, $ signs, CRLF */
const std::vector<std::string> STRINGS = {
    "", " ", "a", "A", "hello", "Hello", "HELLO", "  hello  ", "Hello World", "\thello\r\n", "hello\r\n\r\n", "\r\n",
    "hello\n", "hello\r", "@RRed@n text", "@@", "@", "@[3]x@[12]", "@xrandom", "a$$b", "$$", "$n says $$hi$$", "12abc",
    "-5", "+5", "+", "-", " 42", "\t\n 42 x", "  -17  ", "00012", "2147483647", "2147483648", "-2147483649",
    "99999999999999999999", "-99999999999999999999", "1,000", "3.14", "0x1f", "x1", "\xa0x", "\x85hello", "\xc3\xbc" "ber",
    "MiXeD CaSe", "multiple   spaces\tand\ttabs", "trailing ", " leading", "kame house", "Goku Kakarot", "the sword",
    "\"quoted words\" rest", "\"unclosed quote", "!negated", "1.sword", "2.goku"};

void strings(const std::filesystem::path &dir)
{
  fixture_file f(dir, "strings.jsonl");

  for (const std::string &s : STRINGS) {
    std::string t = s;
    trim(t);
    f.line("trim", {js(s)}, js(t));
    t = s;
    f.line("CAP", {js(s)}, js(CAP(t)));
    t = s;
    prune_crlf(t);
    f.line("prune_crlf", {js(s)}, js(t));
    f.line("count_color_chars", {js(s)}, js(count_color_chars(s)));
    f.line("upper_first", {js(s)}, js(upper_first(s)));
    f.line("to_lower", {js(s)}, js(to_lower(s)));
    f.line("parse_int", {js(s)}, js(parse_int(s)));
    f.line("is_number", {js(s)}, js(is_number(s)));
    f.line("c_atol", {js(s)}, js(io::c_atol(s)));
    f.line("c_atoll", {js(s)}, js(io::c_atoll(s)));
    f.line("fname", {js(s)}, js(std::string(fname(s))));
    t = s;
    delete_doubledollar(t);
    f.line("delete_doubledollar", {js(s)}, js(t));
  }

  for (long long v : {0LL, 1LL, -1LL, 999LL, 1000LL, -1000LL, 12345LL, 999999LL, 1000000LL, -1234567LL,
                      LLONG_MAX, LLONG_MIN + 1, LLONG_MIN})
    f.line("add_commas", {js(v)}, js(add_commas(v)));

  const std::vector<std::pair<std::string, std::string>> pairs = {
      {"", ""}, {"", "a"}, {"a", ""}, {"g", "goku"}, {"GO", "goku"}, {"goku", "goku"}, {"gokus", "goku"},
      {"kitten", "sitting"}, {"flaw", "lawn"}, {"abc", "ABC"}, {"a", "b"}, {"north", "nort"}, {"\xc3\xbc", "\xc3\x9c"},
      {"\xe9", "\xc9"}, {"sword", "swords"}, {"b", "a"}, {"Apple", "apple"}, {"apple", "Banana"}};
  for (const auto &[a, b] : pairs) {
    f.line("is_abbrev", {js(a), js(b)}, js(is_abbrev(a, b)));
    f.line("str_eq_nocase", {js(a), js(b)}, js(str_eq_nocase(a, b)));
    f.line("str_less_nocase", {js(a), js(b)}, js(str_less_nocase(a, b)));
    f.line("compare_nocase", {js(a), js(b)}, js(compare_nocase(a, b)));
    for (size_t n : {0UL, 1UL, 3UL, 100UL})
      f.line("compare_nocase_n", {js(a), js(b), js(n)}, js(compare_nocase_n(a, b, n)));
    f.line("levenshtein_distance", {js(a), js(b)}, js(levenshtein_distance(a, b)));
  }

  static constexpr std::string_view LIST[] = {"north", "east", "south", "west", "up", "down", "northwest", "", "Inside"};
  for (std::string_view arg : {"north", "n", "no", "NORTH", "northw", "s", "inside", "in", "", "x", "!north", "down", "d", "nw"})
    for (bool exact : {false, true})
      f.line("search_block", {js(arg), js_list(std::vector<std::string>(std::begin(LIST), std::end(LIST))), js(exact)},
             js(search_block(arg, LIST, exact)));

  const std::vector<std::tuple<std::string, std::string, std::string>> replaces = {
      {"hello world", "o", "0"}, {"aaaa", "aa", "b"}, {"abc", "", "x"}, {"abc", "abc", ""}, {"$n hits $N", "$n", "Goku"},
      {"aaa", "b", "bb"}, {"no match", "zz", "y"}, {"", "a", "b"}};
  /* Not {"aaa", "a", "aa"}: a replacement that contains find loops for ever (PYTHON_PORT.md §10) */
  for (const auto &[s, find, rep] : replaces) {
    std::string t = s;
    search_replace(t, find, rep);
    f.line("search_replace", {js(s), js(find), js(rep)}, js(t));
  }

  /* in UTC: the printer sets TZ */
  for (long long when : {0LL, 86399LL, 1000000000LL, 1700000000LL, 951782400LL, 2147483647LL})
    f.line("asctime_text", {js(when)}, js(asctime_text(static_cast<time_t>(when))));

  std::printf("strings.jsonl: %zu cases\n", f.cases());
}

/* ---- args.jsonl ---- */

void args(const std::filesystem::path &dir)
{
  fixture_file f(dir, "args.jsonl");
  const std::vector<std::string> inputs = {
      "", "   ", "look", "get sword", "get the sword from the bag", "put sword in bag", "GIVE 10 Gold TO goku",
      "  kill   goku  ", "say hello there", "\"two words\" next", "\"unclosed", "\"\" empty", "into into into x",
      "at the to on", "tell goku \"hi\"", "\tget\tall.sword\r", "\xa0spaced", "get\xa0sword", "1.sword 2.goku", "a an self me all"};

  /* each function applied until the input runs out (or 10 times), with the words and what was left after each */
  using taker = std::string (*)(std::string_view &);
  for (auto [name, fn] : std::initializer_list<std::pair<const char *, taker>>{{"take_arg", take_arg}, {"take_word", take_word}, {"take_quoted", take_quoted}})
    for (const std::string &in : inputs) {
      std::string_view rest = in;
      std::vector<std::string> words, rests;
      for (int i = 0; i < 10; i++) {
        words.push_back(fn(rest));
        rests.push_back(std::string(rest));
        if (rest.empty())
          break;
      }
      f.line(name, {js(in)}, js_list(words), ",\"rest\":" + js_list(rests));
    }

  for (const std::string &in : inputs)
    f.line("skip_spaces", {js(in)}, js(std::string(skip_spaces(in))));
  for (std::string_view w : {"in", "IN", "into", "from", "with", "the", "on", "at", "to", "", "a", "an", "self", "me", "all",
                             "room", "someone", "something", "Someone", "sword", "int", "th"}) {
    f.line("is_fill_word", {js(w)}, js(is_fill_word(w)));
    f.line("is_reserved_word", {js(w)}, js(is_reserved_word(w)));
  }
  std::printf("args.jsonl: %zu cases\n", f.cases());
}

/* ---- format.jsonl ---- */

/* Every std::format replacement field in libs/dbat/src and include, found with
     grep -rhoE '\{(:[^{}"]*)?\}' libs/dbat/src libs/dbat/include | sort -u
   on 2026-11-27 (the C++ is frozen) */
constexpr std::string_view SPECS[] = {
    "{}", "{:d}", "{:>2d}", "{:>5d}", "{:>3d}", "{:c}", "{:<3}", "{:<15}", "{:<20.20}", "{:>4d}", "{:>12}", "{:<20}",
    "{:<30}", "{:>15}", "{:>7d}", "{:>6d}", "{:<16}", "{:<10}", "{:>11d}", "{:<3d}", "{:<12}", "{:+d}", "{:>10}", "{:<9}",
    "{:<5d}", "{:<15.15}", "{:02d}", "{:>1.2f}", "{:<8.8}", "{:<4d}", "{:<40}", "{:.1f}", "{:>9d}", "{:<3.3}", "{:<25}",
    "{:>4}", "{:>21}", "{:<70}", "{:<60}", "{:<30d}", "{:<17}", "{:<10.10}", "{:>8}", "{:>8d}", "{:>6}", "{:>6.10}",
    "{:>5}", "{:>5.2f}", "{:>4.2f}", "{:>3.2f}", "{:>26.26}", "{:>18}", "{:>16}", "{:>13}", "{:<8}", "{:<8d}", "{:<5}",
    "{:<50}", "{:<2d}", "{:<27}", "{:<27d}", "{:<23}", "{:<21}", "{:<20.16}", "{:<15d}", "{:<14}", "{:<11}", "{:.4f}",
    "{:.2f}", "{:f}", "{:>9}", "{:>6.6}", "{:>4.1f}", "{:>33}", "{:>3.1f}", "{:>20}", "{:>2.1f}", "{:>1}", "{:>1d}",
    "{:>10d}", "{:<7.7}", "{:<6}", "{:<6d}", "{:<45}", "{:<45.45}", "{:<40.40}", "{:<38}", "{:<30.30}", "{:<1}", "{:<19d}",
    "{:<18}", "{:<16.16}", "{:<13}", "{:<11.11}", "{:5d}", "{:3d}"};

template <class T> std::string try_format(std::string_view spec, T v)
{
  try {
    return js(std::vformat(spec, std::make_format_args(v)));
  } catch (const std::format_error &) {
    return "null";
  }
}

void format(const std::filesystem::path &dir)
{
  fixture_file f(dir, "format.jsonl");
  /* "r" is the text, or null where std::format refuses the spec for that type */
  for (std::string_view spec : SPECS) {
    for (int v : {0, 7, -7, 42, 123456, -123456, INT_MAX, INT_MIN})
      f.line("format", {js(spec), js("int"), js(v)}, try_format(spec, v));
    for (long long v : {9000000000000000LL, -9000000000000000LL, LLONG_MAX})
      f.line("format", {js(spec), js("int64"), js(v)}, try_format(spec, v));
    for (unsigned v : {0U, 4294967295U})
      f.line("format", {js(spec), js("unsigned"), js(v)}, try_format(spec, v));
    for (double v : {0.0, -0.0, 1.5, -2.25, 100.0, 0.1, 1e16, 1e15, 123456789.125, 1e-7, 3.14159, 0.125, 2.675, 1e21, 12345678.0})
      f.line("format", {js(spec), js("double"), js(v)}, try_format(spec, v));
    for (std::string_view v : {std::string_view(""), std::string_view("abc"), std::string_view("Hello, World"),
                               std::string_view("a much longer string than twenty characters"), std::string_view("@Rred@n"),
                               std::string_view("\xc3\xbc" "ber"), std::string_view("\xe9t\xe9")})
      f.line("format", {js(spec), js("string"), js(v)}, try_format(spec, v));
    for (char v : {'x', '@', ' '})
      f.line("format", {js(spec), js("char"), js(v)}, try_format(spec, v));
    for (bool v : {true, false})
      f.line("format", {js(spec), js("bool"), js(v)}, try_format(spec, v));
  }

  for (std::string_view s : {"", "abc", "hello world"})
    for (int width : {0, 2, 5, 12, -5, -12})
      for (bool left : {false, true})
        f.line("printf_width_string", {js(s), js(width), js(left)}, js(printf_width(s, width, left)));
  for (int v : {0, 42, -42, 123456})
    for (int width : {0, 3, 8, -8})
      for (bool left : {false, true})
        f.line("printf_width_int", {js(v), js(width), js(left)}, js(printf_width(v, width, left)));
  for (std::string_view s : {"", "abc", "hello world"})
    for (int precision : {-1, 0, 2, 5, 50})
      f.line("printf_precision", {js(s), js(precision)}, js(std::string(printf_precision(s, precision))));
  for (long long v : {0LL, 5LL, -5LL, 123LL, -123LL, 123456LL})
    for (int digits : {0, 1, 3, 6})
      f.line("printf_digits", {js(v), js(digits)}, js(printf_digits(v, digits)));
  for (int v : {65, 97, 321, -1, 0, 255, 256})
    f.line("as_char", {js(v)}, js(as_char(v)));
  for (int v : {0, 1, -1, INT_MIN})
    f.line("as_unsigned", {js(v)}, js(as_unsigned(v)));

  std::printf("format.jsonl: %zu cases\n", f.cases());
}

/* ---- colour.jsonl ---- */

void colour(const std::filesystem::path &dir)
{
  fixture_file f(dir, "colour.jsonl");
  GameWorld *g = game_world_create();

  const std::vector<std::string> inputs = {
      "", "plain text", "@", "@@", "@@@", "@Rred@n", "@rdark @Rbright @Dgray @Wwhite@n", "@0@1@2@3@4@5@6@7bg",
      "@l@u@o@eattrs@n", "@n", "trailing @", "@zunknown", "@[0]a@[1]b@[15]c@[16]d@[-1]e", "@[", "@[3", "@[ 7]x",
      "@[+2]y", "@[99999999999]z", "@[3]", "@xrand @xom @xcolours", "@x", "multi\r\nline @Ytext@n\r\n", "@@R not a code",
      "100% @Gdone@n", "@b@g@c@r@m@y@w@d@B@G@C@R@M@Y@W@D", "\xc3\xbc @Rber@n"};

  std::vector<std::string> custom(NUM_COLOR);
  custom[0] = "0;37"; /* COLOR_NORMAL */
  custom[1] = "1;35";
  custom[3] = "4;32";
  custom[15] = "7";

  for (const std::string &in : inputs)
    for (bool parse : {true, false})
      for (int which : {0, 1}) /* no choices, or custom ones */
        for (size_t maxlen : {size_t(4096), size_t(1), size_t(2), size_t(8), size_t(16)}) {
          circle_srandom(g, 7);
          std::span<const std::string> choices = which ? std::span<const std::string>(custom) : std::span<const std::string>();
          colourized c = colourize(g, in, parse, choices, maxlen);
          f.line("colourize", {js(in), js(parse), which ? js_list(custom) : std::string("[]"), js(maxlen)}, js(c.text),
                 ",\"wanted\":" + js(c.wanted) + ",\"seed\":" + js(g->rng_seed));
        }

  game_world_destroy(g);
  std::printf("colour.jsonl: %zu cases\n", f.cases());
}

/* ---- flags.jsonl ---- */

/* Patterns of the four words a flag set is saved as: none, the first bit, word 0 full, bits in each word, every bit,
   and bits past most families' flags */
constexpr std::array<std::array<bitvector_t, FLAG_WORDS>, 7> PATTERNS = {{
    {0, 0, 0, 0},
    {1, 0, 0, 0},
    {0xffffffffU, 0, 0, 0},
    {0x5, 0x80000000U, 1, 0},
    {0xffffffffU, 0xffffffffU, 0xffffffffU, 0xffffffffU},
    {0, 0, 0, 0x80000000U},
    {0x80000000U, 0x10, 0, 0},
}};

template <flag_family E> void family(fixture_file &f, std::string_view name)
{
  const std::string fam = js(name);
  const name_table &names = flag_traits<E>::names;
  f.line("flag_count", {fam}, js(flag_count<E>));
  for (std::size_t i = 0; i < flag_count<E>; i++)
    f.line("flag_name", {fam, js(i)}, js(flag_name(static_cast<E>(i))));
  for (const auto &words : PATTERNS) {
    flag_set<E> set = flag_set<E>::from_words(words);
    std::vector<bitvector_t> w(words.begin(), words.end());
    std::vector<int> set_flags;
    for (E e : set.flags())
      set_flags.push_back(static_cast<int>(std::to_underlying(e)));
    f.line("flag_names", {fam, js_list(w)}, js(flag_names(set)));
    f.line("flag_mask_names", {fam, js_list(w)}, js(flag_mask_names(set)));
    f.line("flags", {fam, js_list(w)}, js_list(set_flags));
  }
  std::vector<std::string> lookups = {"", "nonexistent", std::string(names[0]), to_lower(names[0]),
                                      std::string(names[flag_count<E> - 1])};
  for (const std::string &n : lookups) {
    std::optional<E> e = flag_by_name<E>(n);
    f.line("flag_by_name", {fam, js(n)}, e ? js(static_cast<int>(std::to_underlying(*e))) : "null");
  }
  for (long long i : {-1LL, 0LL, static_cast<long long>(flag_count<E>) - 1, static_cast<long long>(flag_count<E>), 200LL}) {
    std::optional<E> e = flag_from_index<E>(i);
    f.line("flag_from_index", {fam, js(i)}, e ? js(static_cast<int>(std::to_underlying(*e))) : "null");
  }
}

void flags(const std::filesystem::path &dir)
{
  fixture_file f(dir, "flags.jsonl");
  family<player_flag>(f, "player_flag");
  family<zone_flag>(f, "zone_flag");
  family<shop_flag>(f, "shop_flag");
  family<admin_flag>(f, "admin_flag");
  family<body_part>(f, "body_part");
  family<wear_flag>(f, "wear_flag");
  family<extra_flag>(f, "extra_flag");
  family<container_flag>(f, "container_flag");
  family<mob_trig>(f, "mob_trig");
  family<obj_trig>(f, "obj_trig");
  family<wld_trig>(f, "wld_trig");
  family<ocmd_where>(f, "ocmd_where");
  family<mob_flag>(f, "mob_flag");
  family<aff_flag>(f, "aff_flag");
  family<exit_flag>(f, "exit_flag");
  family<mag_routine>(f, "mag_routine");
  family<mag_save>(f, "mag_save");
  family<mag_component>(f, "mag_component");
  family<spell_target>(f, "spell_target");
  family<skill_kind>(f, "skill_kind");
  family<skill_flag>(f, "skill_flag");
  family<house_flag>(f, "house_flag");
  family<pref_flag>(f, "pref_flag");
  family<pindex_flag>(f, "pindex_flag");
  family<room_flag>(f, "room_flag");
  family<find_flag>(f, "find_flag");
  family<trade_flag>(f, "trade_flag");
  /* name_table past its end, and type_name() on either side of it */
  for (auto [name, table] : std::initializer_list<std::pair<const char *, const name_table *>>{
           {"dirs", &dirs}, {"sector_types", &sector_types}, {"equipment_types", &equipment_types}, {"room_bits", &room_bits}}) {
    const long long size = static_cast<long long>(table->size());
    for (long long i : {-1LL, 0LL, size - 1, size, size + 1, 1000LL}) {
      f.line("name_table", {js(name), js(i)}, js((*table)[static_cast<std::size_t>(i)]));
      f.line("type_name", {js(name), js(i)}, js(type_name(*table, static_cast<int>(i))));
    }
  }
  std::printf("flags.jsonl: %zu cases\n", f.cases());
}

/* ---- io.jsonl ---- */

const std::vector<std::string> NUMBER_TEXTS = {
    "", " ", "0", "42", "-42", "+7", "  12 34", "1 2 3 4 5", "12abc", "abc", "-", "+", "- 5", "3-7", "-3--7", "3 - 7",
    "99999999999999999999 1", "2147483648", "-2147483649", "\t9\r\n", "5,6", "0x1f", "1.5 2", "7-", "-1-", "\xa0" "5"};
const std::vector<std::string> FLOAT_TEXTS = {
    "", "  ", "1.5", "-2.25", "+.5", ".", "1e3", "1e", "1e+", "1e+2x", "1E-2", "0x", "0x1p3", "0x1.8", "0xg", "inf",
    "-Infinity", "nan", "NAN(abc)", "1.1", "0.1", "3.4028235e38", "3.5e38", "1e-46", "1.17549435e-38", "abc", "12abc",
    "  7", "16777217", "0.30000000000000004", "1.00000005960464477539", "0X1P-149"};
const std::vector<std::string> FLAG_WORDS_TEXTS = {"", "0", "abc", "aA", "zF", "G", "abGc", "123", "-1", "12a", "4294967296",
                                                   "a-b", "--", "ABCDEF", "abcdefghijklmnopqrstuvwxyz"};

/* A field sequence, as a format string: d (int), l (long long), s (word), w3 (word of up to 3), u (until ' ~', up to
   8), '.' then a character (a literal) */
std::string run_fields(std::string_view text, std::string_view plan)
{
  io::fields f(text);
  std::string out = "[";
  bool first      = true;
  auto add        = [&](const std::string &v) { out += (first ? "" : ",") + v; first = false; };
  for (size_t i = 0; i < plan.size(); i++) {
    char c = plan[i];
    if (c == 'd') {
      int n = -999;
      add(f.number(n) ? js(n) : "null");
    } else if (c == 'l') {
      long long n = -999;
      add(f.number(n) ? js(n) : "null");
    } else if (c == 's') {
      std::string w = "?";
      add(f.word(w) ? js(w) : "null");
    } else if (c == 'w') {
      std::string w = "?";
      add(f.word(w, 3) ? js(w) : "null");
    } else if (c == 'u') {
      std::string w = "?";
      add(f.until(w, " ~", 8) ? js(w) : "null");
    } else if (c == '.') {
      add(js(f.literal(plan[++i])));
    }
  }
  return out + "]" + ",\"count\":" + js(f.count()) + ",\"rest\":" + js(f.rest());
}

/* Sample files for text_reader: every way of reading them, step by step */
const std::vector<std::string> FILES = {
    "", "one line", "one line\n", "a\nb\n", "* comment\n\nreal\n", "#3001\nname~\ndesc\nmore~\n", "string\r\n~\r\n",
    "no end", "x~ y~\nz~\n", "\r\n\r\n", "tab\there\n", "word ~\n", "~\n", std::string("a\0b\nc\n", 7),
    std::string(300, 'x') + "\nshort\n", "  S 12\n$\n", "line\nunterminated~"};

void io_cases(const std::filesystem::path &dir)
{
  fixture_file f(dir, "io.jsonl");
  for (const std::string &t : NUMBER_TEXTS) {
    std::array<int, 3> out{-1, -1, -1};
    int read = io::scan_ints(t, out);
    f.line("scan_ints", {js(t), js(3)}, js(read), ",\"out\":" + js_list(std::vector<int>(out.begin(), out.end())));
    int low = -99, high = -99;
    read = io::scan_range(t, low, high);
    f.line("scan_range", {js(t)}, js(read), ",\"low\":" + js(low) + ",\"high\":" + js(high));
    for (const char *plan : {"ddd", "dsd", "lls", "w.-d", "d.-d", "uu", "sss"})
      f.line("fields", {js(t), js(plan)}, run_fields(t, plan));
  }
  for (const std::string &t : FLOAT_TEXTS) {
    float x  = -99.0f;
    int read = io::scan_float(t, x);
    f.line("scan_float", {js(t)}, js(read), ",\"x\":" + js(static_cast<double>(x)));
  }
  for (const std::string &t : FLAG_WORDS_TEXTS)
    for (int first : {0, 1})
      f.line("ascii_flags", {js(t), js(first)}, js(io::ascii_flags(t, first, "golden")));

  for (const std::string &t : FILES) {
    /* raw_line() to the end */
    {
      io::text_reader in("f", t);
      std::vector<std::string> got;
      std::vector<int> lines;
      while (auto raw = in.raw_line()) {
        got.push_back(std::string(*raw));
        lines.push_back(in.line_number());
      }
      f.line("raw_lines", {js(t)}, js_list(got), ",\"lines\":" + js_list(lines));
    }
    /* line() to the end */
    {
      io::text_reader in("f", t);
      std::vector<std::string> got;
      std::vector<int> lines;
      while (auto l = in.line()) {
        got.push_back(std::string(*l));
        lines.push_back(in.line_number());
      }
      f.line("lines", {js(t)}, js_list(got), ",\"lines\":" + js_list(lines));
    }
    /* tilde_string() to the end, or the first error */
    {
      io::text_reader in("f", t);
      std::vector<std::string> got;
      std::string error = "null";
      while (!in.at_end()) {
        io::loaded<std::string> s = in.tilde_string("here");
        if (!s) {
          error = js(s.error().text());
          break;
        }
        got.push_back(*s);
      }
      f.line("tilde_strings", {js(t)}, js_list(got), ",\"error\":" + error + ",\"line\":" + js(in.line_number()));
    }
    /* peek_letter(), then a line, then bytes(3) */
    {
      io::text_reader in("f", t);
      int c = in.peek_letter();
      auto l = in.line();
      auto b = in.bytes(3);
      f.line("peek_line_bytes", {js(t)},
             "[" + js(c) + "," + (l ? js(*l) : std::string("null")) + "," + (b ? js(*b) : std::string("null")) + "]",
             ",\"pos\":" + js(in.position()) + ",\"line\":" + js(in.line_number()));
    }
    /* line_cursor: next() until it fails (at most 10), with eof() after each */
    {
      io::text_reader in("f", t);
      io::line_cursor cur(in);
      std::vector<std::string> got;
      std::vector<bool> eofs;
      for (int i = 0; i < 10; i++) {
        bool ok = cur.next();
        got.push_back(ok ? cur.line() : "<fail:" + cur.line() + ">");
        eofs.push_back(cur.eof());
        if (!ok)
          break;
      }
      f.line("cursor", {js(t)}, js_list(got), ",\"eof\":" + js_list(eofs));
    }
    for (size_t buffer : {size_t(4), size_t(256)}) {
      std::string_view rest = t;
      std::vector<std::string> pieces, chopped;
      for (int i = 0; i < 20 && !rest.empty(); i++) {
        std::string_view p = io::fgets_piece(rest, buffer);
        pieces.push_back(std::string(p));
        chopped.push_back(std::string(io::chopped_piece(p)));
      }
      f.line("fgets_pieces", {js(t), js(buffer)}, js_list(pieces), ",\"chopped\":" + js_list(chopped));
    }
  }

  /* index files, written to a scratch file */
  std::filesystem::path index = dir / "index.tmp";
  for (std::string_view t : {"1.zon\n2.zon\n$\n", "a b\tc\n$", "x\n", "", "  $\nafter\n", "1\n$tail\n2\n"}) {
    { std::ofstream(index, std::ios::binary) << t; }
    io::loaded<std::vector<std::string>> got = io::read_index(index);
    f.line("read_index", {js(t)}, got ? js_list(*got) : "null");
  }
  std::filesystem::remove(index);

  for (int mode : {CRASH_FILE, ALIAS_FILE, ETEXT_FILE, SCRIPT_VARS_FILE, NEW_OBJ_FILES, PLR_FILE, PET_FILE, USER_FILE,
                   INTRO_FILE, SENSE_FILE, CUSTOME_FILE, 99})
    for (std::string_view name : {"Kelvarin", "goku", "Zed", "", "1abc", "Fable", "Mira", "{x}"}) {
      std::optional<std::string> p = io::player_file(mode, name);
      f.line("player_file", {js(mode), js(name)}, p ? js(*p) : "null");
    }
  std::printf("io.jsonl: %zu cases\n", f.cases());
}

/* ---- dg.jsonl ---- */

std::string dg_template(const dg::text_template &t);

std::string dg_var(const dg::var_ref &r)
{
  std::string chain = "[";
  for (size_t i = 0; i < r.chain.size(); i++)
    chain += (i ? "," : "") + std::string("[") + js(r.chain[i].subfield_so_far) + "," + js(r.chain[i].next_field) + "]";
  return "{\"v\":" + js(r.name) + ",\"f\":" + js(r.field) + ",\"c\":" + chain + "],\"s\":" + dg_template(r.subfield) + "}";
}

std::string dg_template(const dg::text_template &t)
{
  std::string out = "[";
  for (size_t i = 0; i < t.pieces.size(); i++) {
    out += i ? "," : "";
    if (const std::string *text = std::get_if<std::string>(&t.pieces[i].what))
      out += js(*text);
    else
      out += dg_var(std::get<dg::var_ref>(t.pieces[i].what));
  }
  return out + "]";
}

std::string dg_expr(const dg::expression &e)
{
  using k = dg::expression::kind;
  std::string ops = "[";
  for (size_t i = 0; i < e.operands.size(); i++)
    ops += (i ? "," : "") + dg_expr(e.operands[i]);
  ops += "]";
  if (e.what == k::text)
    return "{\"k\":\"text\",\"t\":" + dg_template(e.text) + "}";
  if (e.what == k::group)
    return "{\"k\":\"group\",\"o\":" + ops + "}";
  return "{\"k\":\"op\",\"op\":" + js(e.op) + ",\"o\":" + ops + "}";
}

std::string dg_block(const dg::block &b)
{
  std::string out = "[";
  for (size_t i = 0; i < b.size(); i++) {
    out += i ? "," : "";
    std::visit(
        [&](const auto &n) {
          using T = std::decay_t<decltype(n)>;
          if constexpr (std::is_same_v<T, dg::command_node>)
            out += std::format(R"({{"n":"cmd","l":{},"t":)", n.line) + dg_template(n.command) + "}";
          else if constexpr (std::is_same_v<T, dg::if_node>) {
            std::string br = "[";
            for (size_t j = 0; j < n.branches.size(); j++) {
              const auto &x = n.branches[j];
              br += (j ? "," : "") + std::format(R"({{"l":{},"tests":{},"c":)", x.line, x.tests) + dg_expr(x.condition) +
                    ",\"b\":" + dg_block(x.body) + "}";
            }
            out += "{\"n\":\"if\",\"br\":" + br + "],\"end\":" + std::to_string(n.end) + "}";
          } else if constexpr (std::is_same_v<T, dg::while_node>)
            out += std::format(R"({{"n":"while","l":{},"c":)", n.line) + dg_expr(n.condition) + ",\"b\":" + dg_block(n.body) +
                   ",\"done\":" + std::to_string(n.done) + "}";
          else if constexpr (std::is_same_v<T, dg::switch_node>) {
            std::string labels = "[";
            for (size_t j = 0; j < n.labels.size(); j++)
              labels += (j ? "," : "") + std::format(R"([{},{},{},{}])", n.labels[j].line, n.labels[j].is_default,
                                                     js(n.labels[j].value), n.labels[j].at);
            out += std::format(R"({{"n":"switch","l":{},"c":)", n.line) + dg_expr(n.subject) + ",\"b\":" + dg_block(n.body) +
                   ",\"labels\":" + labels + "],\"done\":" + std::to_string(n.done) + "}";
          } else
            out += std::format(R"({{"n":"break","l":{}}})", n.line);
        },
        b[i].what);
  }
  return out + "]";
}

void dg_case(fixture_file &f, std::string_view script, std::string_view if_empty)
{
  std::shared_ptr<const dg::program> p = dg::lex(script, if_empty);
  std::string lines = "[";
  for (size_t i = 0; i < p->lines.size(); i++) {
    const dg::line &l = p->lines[i];
    lines += (i ? "," : "") + std::format("[{},{},{},{},{},{},{}]", l.number, js(l.text), l.indent, static_cast<int>(l.kw),
                                          l.arg, js(l.argument()), js(dg::keyword_name(l.kw)));
  }
  std::string errors = "[";
  for (size_t i = 0; i < p->errors.size(); i++)
    errors += (i ? "," : "") + std::format("[{},{}]", p->errors[i].line, js(p->errors[i].message));
  f.line("lex", {js(script), js(if_empty)}, dg_block(p->body),
         ",\"lines\":" + lines + "],\"errors\":" + errors + "],\"script\":" + js(p->script()));
}

void dg_cases(const std::filesystem::path &dir)
{
  fixture_file f(dir, "dg.jsonl");
  for (std::string_view script :
       {"", "\r\n\r\n", "say hi", "  say hi  \r\n\tsay there\r\n", "* comment\nsay x", "if %x% == 1\n say y\nend",
        "If(%x%)\nelse\nEND", "if\nend", "else\n", "end", "done", "break", "while 1\nbreak\ndone", "while %a% < 3\n eval a %a% + 1\n done",
        "switch %x%\ncase 1\n say one\n break\ndefault\n say other\ndone", "case 2", "switch %y%\n if 1\n case 3\n end\ndone",
        "if 1\nelseif\nelse x\nend y", "if 1", "while 1", "switch 1", "ending", "if%x%", "iffy 1", "wait 5 s", "wait until 14:30",
        "wait UNTIL 14:30", "wait -5", "wait +5 s", "wait until -3", "wait   7", "wait soon", "wait %t%", "wait", "WAIT 3", "%echo% %actor.name% says %self.room.vnum%",
        "%a.b.c.d%", "%x.y(1,2)%", "%x.y(%z.w(3)%)%", "%%literal%%", "trailing %", "%unclosed", "%a.b(c%", "%a(.b%",
        "eval x (1 + 2) * 3", "if (%a% && (%b% || %c%)) == 1\nend", "if \"a || b\" == %x%\nend", "if !%x%\nend",
        "if %x% /= foo\nend", "if (unclosed\nend", "if (\nend", "if a \\\" b\nend", "if 1 - - 2\nend", "if   \nend",
        "set x 1\r\nset y 2\n\n\nsay %x%%y%", "\tif 1\t\n\tend\t", "else if 1\nend", "if 1\nelse\nelse\nend"})
    dg_case(f, script, "* Empty script");
  dg_case(f, "", "* No script");

  /* every trigger in tests/scripts, as the trigger loader reads it */
  std::vector<std::filesystem::path> files;
  for (const auto &entry : std::filesystem::directory_iterator(DBAT_GOLDEN_SCRIPTS))
    if (entry.path().extension() == ".trg")
      files.push_back(entry.path());
  std::ranges::sort(files); /* the directory's own order isn't fixed */
  for (const std::filesystem::path &file : files) {
    io::loaded<io::text_reader> in = io::text_reader::open(file);
    while (in) {
      std::optional<std::string_view> head = in->line();
      if (!head || head->starts_with('$'))
        break;
      std::string what = std::string(*head);
      if (!in->tilde_string(what) || !in->line() || !in->tilde_string(what))
        break;
      io::loaded<std::string> script = in->tilde_string(what);
      if (!script)
        break;
      dg_case(f, *script, "* Empty script");
    }
  }
  std::printf("dg.jsonl: %zu cases\n", f.cases());
}

/* ---- commands.jsonl ---- */

void commands(const std::filesystem::path &dir)
{
  fixture_file f(dir, "commands.jsonl");
  for (std::size_t i = 0; i < cmd_info.size(); i++) {
    const command_info &c = cmd_info[i];
    f.line("cmd_info", {js(i)},
           "[" + js(c.command) + "," + js(c.sort_as) + "," + js(static_cast<int>(c.minimum_position)) + "," +
               js(c.command_pointer != nullptr) + "," + js(static_cast<int>(c.minimum_level)) + "," +
               js(static_cast<int>(c.minimum_admlevel)) + "," + js(c.subcmd) + "]");
  }
  std::printf("commands.jsonl: %zu cases\n", f.cases());
}

} // namespace

int main(int argc, char **argv)
{
  if (argc != 2) {
    std::fprintf(stderr, "usage: %s DIR\n", argv[0]);
    return 2;
  }
  setenv("TZ", "UTC", 1);
  tzset();
  std::filesystem::path dir = argv[1];
  std::filesystem::create_directories(dir);
  rng(dir);
  cint(dir);
  strings(dir);
  args(dir);
  format(dir);
  colour(dir);
  flags(dir);
  io_cases(dir);
  dg_cases(dir);
  commands(dir);
  return 0;
}
