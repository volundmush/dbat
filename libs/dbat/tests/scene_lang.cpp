/* Reads and runs the scene files: see scene_lang.hpp. */
#include "scene_lang.hpp"

#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <format>
#include <filesystem>
#include <fstream>

#include "scene_kit.hpp"

namespace scene_lang {

std::string describe(const value &v)
{
  struct {
    std::string operator()(std::monostate) const { return "nothing"; }
    std::string operator()(long long i) const { return std::format("the integer {}", i); }
    std::string operator()(double d) const { return std::format("the number {}", d); }
    std::string operator()(bool b) const { return b ? "true" : "false"; }
    std::string operator()(const std::string &s) const { return "the string \"" + s + "\""; }
    std::string operator()(const ref &r) const { return std::string("a ") + r.type.name(); }
    std::string operator()(const enum_value &e) const { return std::format("{} {}", e.type.name(), e.value); }
    std::string operator()(const record_value &r) const { return std::format("a record of {} fields", r.fields->size()); }
    std::string operator()(const list_value &l) const { return l.items ? std::format("a list of {}", l.items->size()) : "a range"; }
  } d;
  return std::visit(d, static_cast<const value::variant &>(v));
}

void fail(const std::string &what)
{
  std::fprintf(stderr, "scene_lang: %s\n", what.c_str());
  std::fflush(stderr);
  std::exit(2);
}

void apply_record(std::type_index type, void *obj, const value &record)
{
  /* {} and nothing leave every field as it is, as T{} does */
  if (std::holds_alternative<std::monostate>(record))
    return;
  if (auto *l = std::get_if<list_value>(&record); l && l->items && l->items->empty())
    return;
  auto *r = std::get_if<record_value>(&record);
  if (!r)
    fail(std::string("a record {.field = ...} was wanted for a ") + type.name() + ", not " + describe(record));
  for (const auto &[name, v] : *r->fields) {
    const field *f = scenes_registry().find_field(type, name);
    if (!f)
      fail(std::string(type.name()) + " has no field " + name);
    f->set(obj, v);
  }
}

const function *registry::find_function(std::string_view name) const
{
  auto it = functions_.find(name);
  return it == functions_.end() ? nullptr : &it->second;
}

const function *registry::find_function_from(std::string_view part, std::string_view name) const
{
  if (auto it = functions_.find(std::string(part) + "::" + std::string(name)); it != functions_.end())
    return &it->second;
  return find_function(name);
}

const value *registry::find_constant(std::string_view name) const
{
  auto it = constants_.find(name);
  return it == constants_.end() ? nullptr : &it->second;
}

const field *registry::find_field(std::type_index type, std::string_view name) const
{
  auto it = fields_.find({type, std::string(name)});
  return it == fields_.end() ? nullptr : &it->second;
}

bool registry::has_field_named(std::string_view name) const
{
  for (const auto &[key, f] : fields_)
    if (key.second == name)
      return true;
  return false;
}

namespace {

/* ---- the program ---- */

enum class role { att, victim, helper, android, chest, world };

struct expr;
using expr_ptr = std::unique_ptr<expr>;

struct expr {
  enum class kind { literal, local, role, call, binary, negate, logical_not, list, record } k;
  std::vector<std::string> names; /* record: each field's name, for args in the same order */
  value literal{};
  size_t local = 0;
  scene_lang::role who{};
  const function *fn = nullptr;
  std::string fn_name;
  std::vector<expr_ptr> args;
  std::string op; /* + - * / % == != < <= > >= && || */
};

struct statement;
using block = std::vector<statement>;

struct statement {
  enum class kind { eval, let, set_local, assign, for_each, if_, break_, continue_ } k;
  expr_ptr e;              /* what is evaluated, assigned, looped over, or tested */
  size_t local = 0;        /* let, set_local, for_each's variable */
  expr_ptr target;         /* assign: the thing whose field is set */
  std::string field_name;  /* assign: a field, or a path of them (time_info.day) */
  block body;              /* for_each, and if's first branch */
  std::vector<std::pair<expr_ptr, block>> elifs;
  block else_body;
  bool has_else = false;
  int line = 0;
};

struct program {
  block statements;
  size_t locals = 0;
  std::string where;
};

/* ---- reading ---- */

using locals_map = std::map<std::string, size_t, std::less<>>;

class parser {
public:
  parser(std::string_view text, std::string where, locals_map &locals, std::string part = {})
      : s_(text), where_(std::move(where)), locals_(locals), part_(std::move(part))
  {
  }

  /* a statement of one line. A for, if, elif or else takes the indented lines after it as its block. */
  statement parse_statement()
  {
    statement st;
    skip();
    if (word_ahead("let")) {
      pos_ += 3;
      std::string name = identifier();
      if (name.empty())
        error("a name after let");
      expect('=');
      st.k = statement::kind::let;
      st.e = parse_expr();
      st.local = local_named(name);
    } else if (word_ahead("for")) {
      pos_ += 3;
      std::string name = identifier();
      skip();
      if (name.empty() || !word_ahead("in"))
        error("for NAME in LIST");
      pos_ += 2;
      st.k     = statement::kind::for_each;
      st.local = local_named(name);
      st.e     = parse_expr();
    } else if (word_ahead("if") || word_ahead("elif")) {
      pos_ += word_ahead("if") ? 2 : 4;
      st.k = statement::kind::if_;
      st.e = parse_expr();
    } else if (word_ahead("else")) {
      pos_ += 4;
      st.k = statement::kind::if_; /* told apart by the reader of blocks, from the line's first word */
    } else if (word_ahead("break")) {
      pos_ += 5;
      st.k = statement::kind::break_;
    } else if (word_ahead("continue")) {
      pos_ += 8;
      st.k = statement::kind::continue_;
    } else {
      size_t start = pos_;
      std::string name = identifier();
      skip();
      if (!name.empty() && locals_.contains(name) && peek() == '=' && s_.substr(pos_, 2) != "==") {
        pos_++;
        st.k     = statement::kind::set_local;
        st.local = locals_.at(name);
        st.e     = parse_expr();
      } else {
        pos_       = start;
        expr_ptr e = parse_expr();
        skip();
        if (peek() == '.') {
          std::string path;
          while (peek() == '.') {
            pos_++;
            std::string part = identifier();
            if (part.empty())
              error("a field name after '.'");
            path += (path.empty() ? "" : ".") + part;
            skip();
          }
          if (!scenes_registry().has_field_named(path))
            error("a field that the registry knows, not \"" + path + "\"");
          expect('=');
          st.k          = statement::kind::assign;
          st.target     = std::move(e);
          st.field_name = path;
          st.e          = parse_expr();
        } else {
          st.k = statement::kind::eval;
          st.e = std::move(e);
        }
      }
    }
    skip();
    if (pos_ != s_.size())
      error("the end of the statement");
    return st;
  }

  /* the string literal at the start, for a header */
  std::string header_string()
  {
    std::string s = string_literal();
    consumed_     = pos_;
    return s;
  }
  size_t consumed() const { return consumed_; }

private:
  size_t local_named(const std::string &name)
  {
    auto [it, added] = locals_.try_emplace(name, locals_.size());
    return it->second;
  }
  char peek() const { return pos_ < s_.size() ? s_[pos_] : '\0'; }
  bool ahead(std::string_view w) const { return s_.substr(pos_, w.size()) == w; }
  void skip()
  {
    while (pos_ < s_.size() && isspace(static_cast<unsigned char>(s_[pos_])))
      pos_++;
  }
  bool word_ahead(std::string_view w) const
  {
    return s_.substr(pos_, w.size()) == w && (pos_ + w.size() == s_.size() || !is_name_char(s_[pos_ + w.size()]));
  }
  static bool is_name_char(char c) { return isalnum(static_cast<unsigned char>(c)) || c == '_'; }
  [[noreturn]] void error(const std::string &wanted) const
  {
    fail(std::format("{}: wanted {} at \"{}\"", where_, wanted, std::string(s_.substr(pos_))));
  }
  void expect(char c)
  {
    skip();
    if (peek() != c)
      error(std::string("'") + c + "'");
    pos_++;
  }

  /* a name, with C++'s :: in it (aff_flag::zanzoken) */
  std::string identifier()
  {
    skip();
    size_t start = pos_;
    if (start < s_.size() && isdigit(static_cast<unsigned char>(s_[start])))
      return {};
    while (pos_ < s_.size() && (is_name_char(s_[pos_]) || (s_[pos_] == ':' && pos_ + 1 < s_.size() && s_[pos_ + 1] == ':'))) {
      if (s_[pos_] == ':')
        pos_++;
      pos_++;
    }
    return std::string(s_.substr(start, pos_ - start));
  }

  static expr_ptr binary(std::string op, expr_ptr l, expr_ptr r)
  {
    auto e = std::make_unique<expr>(expr{expr::kind::binary});
    e->op  = std::move(op);
    e->args.push_back(std::move(l));
    e->args.push_back(std::move(r));
    return e;
  }

  /* lowest first: || && comparisons + - * / % unary */
  expr_ptr parse_expr()
  {
    expr_ptr left = parse_and();
    for (;;) {
      skip();
      if (!ahead("||"))
        return left;
      pos_ += 2;
      left = binary("||", std::move(left), parse_and());
    }
  }
  expr_ptr parse_and()
  {
    expr_ptr left = parse_bitor();
    for (;;) {
      skip();
      if (!ahead("&&"))
        return left;
      pos_ += 2;
      left = binary("&&", std::move(left), parse_bitor());
    }
  }
  /* flags joined: exit_flag::isdoor | exit_flag::closed, a list of them for a flag_set */
  expr_ptr parse_bitor()
  {
    expr_ptr left = parse_comparison();
    for (;;) {
      skip();
      if (peek() != '|' || ahead("||"))
        return left;
      pos_++;
      left = binary("|", std::move(left), parse_comparison());
    }
  }
  expr_ptr parse_comparison()
  {
    expr_ptr left = parse_sum();
    skip();
    for (std::string_view op : {"==", "!=", "<=", ">=", "<", ">"})
      if (ahead(op)) {
        pos_ += op.size();
        return binary(std::string(op), std::move(left), parse_sum());
      }
    return left;
  }
  expr_ptr parse_sum()
  {
    expr_ptr left = parse_term();
    for (;;) {
      skip();
      char c = peek();
      if (c != '+' && c != '-')
        return left;
      pos_++;
      left = binary(std::string(1, c), std::move(left), parse_term());
    }
  }
  expr_ptr parse_term()
  {
    expr_ptr left = parse_unary();
    for (;;) {
      skip();
      char c = peek();
      if (c != '*' && c != '/' && c != '%')
        return left;
      pos_++;
      left = binary(std::string(1, c), std::move(left), parse_unary());
    }
  }
  expr_ptr parse_unary()
  {
    skip();
    if (peek() == '-' || (peek() == '!' && !ahead("!="))) {
      auto e = std::make_unique<expr>(expr{peek() == '-' ? expr::kind::negate : expr::kind::logical_not});
      pos_++;
      e->args.push_back(parse_unary());
      return e;
    }
    return parse_primary();
  }
  expr_ptr literal(value v)
  {
    auto e     = std::make_unique<expr>(expr{expr::kind::literal});
    e->literal = std::move(v);
    return e;
  }
  std::vector<expr_ptr> parse_list(char close)
  {
    std::vector<expr_ptr> items;
    skip();
    if (peek() != close)
      for (;;) {
        items.push_back(parse_expr());
        skip();
        if (peek() == ',') {
          pos_++;
          continue;
        }
        break;
      }
    expect(close);
    return items;
  }
  expr_ptr parse_primary()
  {
    skip();
    char c = peek();
    if (c == '(') {
      pos_++;
      expr_ptr e = parse_expr();
      expect(')');
      return e;
    }
    if (c == '"')
      return literal(string_literal());
    if (c == '{') {
      pos_++;
      skip();
      if (peek() == '.') { /* a record */
        auto e = std::make_unique<expr>(expr{expr::kind::record});
        for (;;) {
          expect('.');
          std::string name = identifier();
          if (name.empty() || !scenes_registry().has_field_named(name))
            error("a field that the registry knows, not \"" + name + "\"");
          expect('=');
          e->names.push_back(name);
          e->args.push_back(parse_expr());
          skip();
          if (peek() == ',') {
            pos_++;
            continue;
          }
          break;
        }
        expect('}');
        return e;
      }
      auto e  = std::make_unique<expr>(expr{expr::kind::list});
      e->args = parse_list('}');
      return e;
    }
    if (isdigit(static_cast<unsigned char>(c)))
      return number();
    std::string name = identifier();
    if (name.empty())
      error("a value");
    skip();
    if (peek() == '(') {
      pos_++;
      auto e     = std::make_unique<expr>(expr{expr::kind::call});
      e->fn_name = name;
      e->fn      = scenes_registry().find_function_from(part_, name);
      if (!e->fn)
        error("a function the registry knows, not \"" + name + "\"");
      e->args = parse_list(')');
      if (e->args.size() < e->fn->min_args || e->args.size() > e->fn->max_args)
        error(std::format("{} to {} arguments to {}, not {}", e->fn->min_args, e->fn->max_args, name, e->args.size()));
      return e;
    }
    if (name == "true" || name == "false")
      return literal(name == "true");
    if (name == "nullptr")
      return literal(std::monostate{});
    static const std::map<std::string, scene_lang::role, std::less<>> roles = {
        {"att", role::att},         {"victim", role::victim}, {"helper", role::helper},
        {"android", role::android}, {"chest", role::chest},   {"world", role::world}};
    if (auto it = locals_.find(name); it != locals_.end()) {
      auto e   = std::make_unique<expr>(expr{expr::kind::local});
      e->local = it->second;
      return e;
    }
    if (auto it = roles.find(name); it != roles.end()) {
      auto e = std::make_unique<expr>(expr{expr::kind::role});
      e->who = it->second;
      return e;
    }
    if (const value *v = scenes_registry().find_constant(name))
      return literal(*v);
    error("a local, a role or a constant, not \"" + name + "\"");
  }

  expr_ptr number()
  {
    size_t start = pos_;
    bool decimal = false;
    while (pos_ < s_.size() && (isdigit(static_cast<unsigned char>(s_[pos_])) || s_[pos_] == '.')) {
      decimal |= s_[pos_] == '.';
      pos_++;
    }
    std::string text(s_.substr(start, pos_ - start));
    if (decimal)
      return literal(std::strtod(text.c_str(), nullptr));
    return literal(std::strtoll(text.c_str(), nullptr, 10));
  }

  std::string string_literal()
  {
    pos_++; /* the opening quote */
    std::string out;
    while (pos_ < s_.size() && s_[pos_] != '"') {
      char c = s_[pos_++];
      if (c != '\\') {
        out += c;
        continue;
      }
      if (pos_ >= s_.size())
        error("an escape");
      char e = s_[pos_++];
      switch (e) {
      case 'n': out += '\n'; break;
      case 'r': out += '\r'; break;
      case 't': out += '\t'; break;
      case '0': out += '\0'; break;
      case '\\': out += '\\'; break;
      case '"': out += '"'; break;
      case 'x': {
        if (pos_ + 2 > s_.size())
          error("two hex digits after \\x");
        out += static_cast<char>(std::strtol(std::string(s_.substr(pos_, 2)).c_str(), nullptr, 16));
        pos_ += 2;
        break;
      }
      default: error("a known escape");
      }
    }
    if (pos_ >= s_.size())
      error("the closing quote");
    pos_++;
    return out;
  }

  std::string_view s_;
  size_t pos_      = 0;
  size_t consumed_ = 0;
  std::string where_;
  locals_map &locals_;
  std::string part_; /* the scene file's name, whose own helpers come first */
};

/* ---- running ---- */

struct frame {
  GameWorld *g;
  char_data *att, *victim;
  std::vector<value> locals;
};

value eval(const expr &e, frame &f, const program &p);

std::optional<long long> integer(const value &v)
{
  if (auto *i = std::get_if<long long>(&v))
    return *i;
  if (auto *b = std::get_if<bool>(&v))
    return *b ? 1 : 0;
  return std::nullopt;
}

std::optional<double> number(const value &v)
{
  if (auto *d = std::get_if<double>(&v))
    return *d;
  if (auto i = integer(v))
    return static_cast<double>(*i);
  return std::nullopt;
}

/* as C reads a condition: null and zero are false */
bool truth(const value &v, const program &p)
{
  if (std::holds_alternative<std::monostate>(v))
    return false;
  if (auto *r = std::get_if<ref>(&v))
    return r->ptr != nullptr;
  if (auto n = number(v))
    return *n != 0;
  fail(p.where + ": " + describe(v) + " is neither true nor false");
}

/* a ref and nothing compare as a pointer and null do */
bool equal(const value &l, const value &r, const program &p)
{
  auto pointer = [](const value &v) -> std::optional<void *> {
    if (std::holds_alternative<std::monostate>(v))
      return nullptr;
    if (auto *x = std::get_if<ref>(&v))
      return x->ptr;
    return std::nullopt;
  };
  if (auto a = pointer(l), b = pointer(r); a && b)
    return *a == *b;
  if (auto a = integer(l), b = integer(r); a && b)
    return *a == *b;
  if (auto a = number(l), b = number(r); a && b)
    return *a == *b;
  auto *sa = std::get_if<std::string>(&l), *sb = std::get_if<std::string>(&r);
  if (sa && sb)
    return *sa == *sb;
  auto *ea = std::get_if<enum_value>(&l), *eb = std::get_if<enum_value>(&r);
  if (ea && eb && ea->type == eb->type)
    return ea->value == eb->value;
  fail(std::format("{}: can't compare {} and {}", p.where, describe(l), describe(r)));
}

value binary_op(const std::string &op, const expr &e, frame &f, const program &p)
{
  if (op == "&&")
    return truth(eval(*e.args[0], f, p), p) && truth(eval(*e.args[1], f, p), p);
  if (op == "||")
    return truth(eval(*e.args[0], f, p), p) || truth(eval(*e.args[1], f, p), p);
  value l = eval(*e.args[0], f, p), r = eval(*e.args[1], f, p);
  if (op == "|") {
    auto flags = [&](const value &v) {
      if (std::holds_alternative<enum_value>(v))
        return std::vector<value>{v};
      if (std::holds_alternative<list_value>(v))
        return as_list(v);
      fail(std::format("{}: | joins flags, not {}", p.where, describe(v)));
    };
    auto items = std::make_shared<std::vector<value>>(flags(l));
    for (const value &x : flags(r))
      items->push_back(x);
    return list_value{std::move(items)};
  }
  if (op == "==")
    return equal(l, r, p);
  if (op == "!=")
    return !equal(l, r, p);
  if (op == "<" || op == "<=" || op == ">" || op == ">=") {
    auto a = number(l), b = number(r);
    if (!a || !b)
      fail(std::format("{}: can't compare {} and {}", p.where, describe(l), describe(r)));
    auto ia = integer(l), ib = integer(r);
    if (ia && ib) {
      if (op == "<")
        return *ia < *ib;
      if (op == "<=")
        return *ia <= *ib;
      if (op == ">")
        return *ia > *ib;
      return *ia >= *ib;
    }
    if (op == "<")
      return *a < *b;
    if (op == "<=")
      return *a <= *b;
    if (op == ">")
      return *a > *b;
    return *a >= *b;
  }
  char c = op[0];
  if (auto a = integer(l), b = integer(r); a && b) {
    switch (c) {
    case '+': return *a + *b;
    case '-': return *a - *b;
    case '*': return *a * *b;
    case '/':
      if (!*b)
        fail(p.where + ": division by zero");
      return *a / *b;
    case '%':
      if (!*b)
        fail(p.where + ": division by zero");
      return *a % *b;
    }
  }
  auto a = number(l), b = number(r);
  if (!a || !b || c == '%')
    fail(std::format("{}: can't {} {} and {}", p.where, op, describe(l), describe(r)));
  switch (c) {
  case '+': return *a + *b;
  case '-': return *a - *b;
  case '*': return *a * *b;
  default: return *a / *b;
  }
}

value eval(const expr &e, frame &f, const program &p)
{
  switch (e.k) {
  case expr::kind::literal: return e.literal;
  case expr::kind::local: return f.locals[e.local];
  case expr::kind::role:
    switch (e.who) {
    case role::att: return to_value(f.att);
    case role::victim: return to_value(f.victim);
    case role::helper: return to_value(cast.helper);
    case role::android: return to_value(cast.android);
    case role::chest: return to_value(cast.chest);
    case role::world: return to_value(f.g);
    }
    return std::monostate{};
  case expr::kind::call: {
    std::vector<value> args;
    args.reserve(e.args.size());
    for (const expr_ptr &a : e.args)
      args.push_back(eval(*a, f, p));
    return e.fn->call(f.g, args);
  }
  case expr::kind::binary: return binary_op(e.op, e, f, p);
  case expr::kind::list: {
    auto items = std::make_shared<std::vector<value>>();
    for (const expr_ptr &a : e.args)
      items->push_back(eval(*a, f, p));
    return list_value{std::move(items)};
  }
  case expr::kind::record: {
    auto fields = std::make_shared<std::vector<std::pair<std::string, value>>>();
    for (size_t i = 0; i < e.args.size(); i++)
      fields->emplace_back(e.names[i], eval(*e.args[i], f, p));
    return record_value{std::move(fields)};
  }
  case expr::kind::negate: {
    value v = eval(*e.args[0], f, p);
    if (auto *i = std::get_if<long long>(&v))
      return -*i;
    if (auto *d = std::get_if<double>(&v))
      return -*d;
    fail(p.where + ": can't negate " + describe(v));
  }
  case expr::kind::logical_not: return !truth(eval(*e.args[0], f, p), p);
  }
  return std::monostate{};
}

enum class flow { next, broke, continued };

flow run_block(const block &b, frame &f, const program &p)
{
  for (const statement &st : b) {
    switch (st.k) {
    case statement::kind::eval: eval(*st.e, f, p); break;
    case statement::kind::let:
    case statement::kind::set_local: f.locals[st.local] = eval(*st.e, f, p); break;
    case statement::kind::assign: {
      value target = eval(*st.target, f, p);
      auto *r      = std::get_if<ref>(&target);
      if (!r || !r->ptr)
        fail(std::format("{}:{}: .{} of {}", p.where, st.line, st.field_name, describe(target)));
      const field *fd = scenes_registry().find_field(r->type, st.field_name);
      if (!fd)
        fail(std::format("{}:{}: {} has no field {}", p.where, st.line, r->type.name(), st.field_name));
      fd->set(r->ptr, eval(*st.e, f, p));
      break;
    }
    case statement::kind::for_each: {
      value list = eval(*st.e, f, p);
      auto visit = [&](const value &item) {
        f.locals[st.local] = item;
        return run_block(st.body, f, p) != flow::broke;
      };
      if (auto *l = std::get_if<list_value>(&list); l && l->each)
        l->each(visit); /* the game's range, by its rules */
      else
        for (const value &item : as_list(list))
          if (!visit(item))
            break;
      break;
    }
    case statement::kind::if_: {
      const block *chosen = nullptr;
      if (truth(eval(*st.e, f, p), p))
        chosen = &st.body;
      else {
        for (const auto &[cond, body] : st.elifs)
          if (truth(eval(*cond, f, p), p)) {
            chosen = &body;
            break;
          }
        if (!chosen && st.has_else)
          chosen = &st.else_body;
      }
      if (chosen)
        if (flow fl = run_block(*chosen, f, p); fl != flow::next)
          return fl;
      break;
    }
    case statement::kind::break_: return flow::broke;
    case statement::kind::continue_: return flow::continued;
    }
  }
  return flow::next;
}

/* the quoted strings and words of a header line */
std::vector<std::string> header_words(std::string_view text, const std::string &where)
{
  std::vector<std::string> out;
  size_t i = 0;
  while (i < text.size()) {
    if (isspace(static_cast<unsigned char>(text[i]))) {
      i++;
      continue;
    }
    if (text[i] == '"') {
      locals_map none;
      parser p(text.substr(i), where, none);
      out.push_back(p.header_string());
      i += p.consumed();
    } else {
      size_t j = i;
      while (j < text.size() && !isspace(static_cast<unsigned char>(text[j])))
        j++;
      out.emplace_back(text.substr(i, j - i));
      i = j;
    }
  }
  return out;
}

struct setup_line {
  size_t indent;
  std::string text;
  int line;
  std::string where;
};

std::string first_word(std::string_view text)
{
  size_t end = 0;
  while (end < text.size() && (isalnum(static_cast<unsigned char>(text[end])) || text[end] == '_'))
    end++;
  return std::string(text.substr(0, end));
}

/* the lines from i at this indent, each with the more indented lines after it as its block */
block read_block(const std::vector<setup_line> &lines, size_t &i, size_t indent, locals_map &locals, const std::string &part)
{
  block out;
  while (i < lines.size() && lines[i].indent >= indent) {
    const setup_line &ln = lines[i];
    if (ln.indent > indent)
      fail(ln.where + ": indented more than the line before allows");
    std::string word = first_word(ln.text);
    statement st     = parser(ln.text, ln.where, locals, part).parse_statement();
    st.line          = ln.line;
    i++;
    auto nested = [&] {
      if (i >= lines.size() || lines[i].indent <= indent)
        fail(ln.where + ": a block was wanted after this line");
      return read_block(lines, i, lines[i].indent, locals, part);
    };
    if (word == "elif" || word == "else") {
      if (out.empty() || out.back().k != statement::kind::if_ || out.back().has_else)
        fail(ln.where + ": " + word + " without an if before it");
      if (word == "elif")
        out.back().elifs.emplace_back(std::move(st.e), nested());
      else {
        out.back().has_else  = true;
        out.back().else_body = nested();
      }
      continue;
    }
    if (st.k == statement::kind::for_each || st.k == statement::kind::if_)
      st.body = nested();
    out.push_back(std::move(st));
  }
  return out;
}

} // namespace

std::vector<scene> load_scenes(const std::string &path)
{
  std::ifstream in(path, std::ios::binary);
  if (!in)
    fail("can't read " + path);
  std::vector<scene> out;
  std::vector<setup_line> lines;
  const std::string part = std::filesystem::path(path).stem().string();
  std::string where_scene;
  auto finish = [&] {
    if (lines.empty())
      return;
    auto prog   = std::make_shared<program>();
    prog->where = where_scene;
    locals_map locals;
    size_t i         = 0;
    prog->statements = read_block(lines, i, lines[0].indent, locals, part);
    prog->locals     = locals.size();
    out.back().setup = [prog](GameWorld *g, char_data *att, char_data *victim) {
      frame f{g, att, victim, std::vector<value>(prog->locals)};
      run_block(prog->statements, f, *prog);
    };
    lines.clear();
  };
  std::string text;
  int n = 0;
  while (std::getline(in, text)) {
    n++;
    std::string where = std::format("{}:{}", path, n);
    size_t first      = text.find_first_not_of(" \t");
    if (first == std::string::npos || text[first] == '#')
      continue;
    if (first == 0) {
      finish();
      std::vector<std::string> words = header_words(text, where);
      if (words.size() < 3 || words[0] != "scene")
        fail(where + ": wanted scene \"name\" \"line\" [fighting] [by_mob] [seeds=N]");
      scene sc{words[1], words[2], false, [](GameWorld *, char_data *, char_data *) {}, false, 0};
      for (size_t i = 3; i < words.size(); i++) {
        if (words[i] == "fighting")
          sc.fighting = true;
        else if (words[i] == "by_mob")
          sc.by_mob = true;
        else if (words[i].starts_with("seeds="))
          sc.seeds = std::atoi(words[i].c_str() + 6);
        else
          fail(where + ": unknown flag " + words[i]);
      }
      out.push_back(std::move(sc));
      where_scene = path + ": scene \"" + words[1] + "\" \"" + words[2] + "\"";
      continue;
    }
    if (out.empty())
      fail(where + ": a setup line before any scene");
    lines.push_back({first, text.substr(first), n, where});
  }
  finish();
  return out;
}

} // namespace scene_lang
