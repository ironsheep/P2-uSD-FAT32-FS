#!/usr/bin/env python3
"""check_declared_counts.py -- check, from the source, that each regression suite's declared COUNTS match its tests.

WHY THIS EXISTS. A suite declares to isp_rt_utilities.spin2 what it runs: declareSuite(EXPECT_TESTS,
EXPECT_FIXED_CHECKS, @cardDependentTests), declareListedChecks(N, min, max, asserts, bare) for each
card-dependent test, and declareScores(asserts, bare). The numbers are counted by hand from the tests'
setCheckCountPerTest() calls, and an edit that moves a test or a count leaves them stale. The runtime
refuses the run, but only on the board, after a flash. check_suite_declarations.sh holds the LIST rules
(a number is on the list, once, in range); this holds the COUNTS.

WHAT IT CHECKS, PER BUILD ARM (every combination of the build-line symbols that guard something the
declarations or the tests depend on is built, each distinct source once. A symbol the file derives itself with
#define under a condition is not a choice, but the symbols that condition tests are: SD_INCLUDE_ALL, which
`#define`s SMOKE_RAW, is enumerated because SMOKE_RAW guards counts. The preprocessor runs in file order for each
combination, so a #define takes effect where it stands. The symbols of the isp_rt_* objects the walk follows are
enumerated with the suite's, and so are those that guard only a constant or a flag that a condition, a loop bound,
a case or an assignment of a method reads. More than nine such symbols is UNPARSED, never a partial enumeration
labelled "every build"):
  tests   EXPECT_TESTS equals the tests the suite body opens (startTest() and the skipTest*() family),
          in the order they are reached.
  fixed   EXPECT_FIXED_CHECKS equals the sum, over the tests NOT on the card-dependent list, of
          setCheckCountPerTest() x setCheckRecordCount() (each 1 when never set). A test with neither call
          and a sub-check call (evaluateSub*) counts 1; with neither and no sub-check call, 0.
  listed  each listed test that is opened by startTest() has a declareListedChecks() unless it records NOT RUN
          on every path; two declarations for one test that differ are UNPARSED; its min..max holds
          the test's own per-record count x records; its asserts and bare counts are inside the bounds the
          source gives.
  scores  declareScores(asserts, bare) lies inside the bounds the non-listed tests give, and equals them
          when the source fixes them. A declared suite with no declareScores() is a mismatch; two that differ
          are UNPARSED. An evaluate*() or recordPass/recordFail on the path before any test is open is scored
          by the runtime against no test (a surplus record, which fails the run): a MISMATCH when certain.
  probe   a suite that declares the driver object (micro_sd_fat32_fs) calls utils.declareCardProbe() exactly once
          on the path the body walks, before its second test opens: missing, twice or late is a MISMATCH, and a
          call that is not made on every path is UNPARSED. The call opens no test, sets no count and scores
          nothing, so the tests, fixed, listed and scores rules ignore it. A suite with no driver is exempt.

THE PATH IT FOLLOWS is the run of a card that runs everything and finds nothing wrong, which is the run the
counts are written for:
  * the body is the method named in the cogspin() of go(); methods of the suite file, and methods of the
    isp_rt_* objects beside it that open or count tests (isp_rt_clockprobe.noQueue()), are expanded where
    they are called, with literal arguments bound (setCheckCountPerTest(count) in a shared helper reads the
    caller's count); every object is read in the same build arm as the suite;
  * an arm that contains a `return` is an early-out or a failure path the run does not take, whatever it
    opens (`ifnot utils.requireSetup(...)` then `return`; `ifnot noRoom()` then startTest/NOT RUN/`return`);
    an arm that opens a test or sets a count under a condition that only asks whether something failed or found
    nothing (`x == 0`, `x == FALSE`, `NOT x`, joined by OR) and does not return is UNPARSED: SUCCESS is 0 in this
    driver, so such a condition can as well be the success path;
  * a condition the walk can settle is settled: a call answering one constant (below), or an expression of
    literals, constants, parameters bound to literals and variables the walk has seen assigned a literal on
    the run's own path (a method that opens or counts tests; an assignment inside an arm that is not taken
    is forgotten). So `ifnot bOnce` whose body sets bOnce opens its test once in a loop, and a call guarded
    by a flag its earlier call set is not made twice. A variable changed by ++, --, ~, ~~ or a compound
    assignment holds no value the walk knows, and a condition that reads one while an arm opens a test or sets
    a count is UNPARSED;
  * `if f()` / `ifnot f()` where the condition is exactly one call and f answers one constant on every path (its
    result variable is assigned only at its top level, e.g. noQueue(): FALSE, or TRUE in a user build) takes
    the arm that constant picks; `f() OR g()` is not one call;
  * an `if` with exactly one arm that opens a test or sets a count is taken; among several, the arms that
    only record NOT RUN (or only skipTest*()) are dropped when one arm remains and the dropped ones open as
    many tests as it does; arms that each open the same number of tests and set no count are taken as one;
    anything else is UNPARSED;
  * a repeat that opens a test or sets a count is unrolled when its bound is a literal or a constant, else
    UNPARSED; one that holds a quit, a next or a return of its own level is UNPARSED too (its bound no longer
    says how often it runs);
  * Spin2 is not case-sensitive: section words (PUB, pri, con), statement words (IF, repeat) and method names
    are read in any case. A call of a bare name that is neither a method of the file nor a Spin2 built-in the
    reader knows is UNPARSED (it may open or count tests);
  * assertions (single evaluate*() calls) and bare scores (recordPass/recordFail) are counted as a lower
    and an upper bound: a call outside every conditional and loop is certain, one inside is only in the
    upper bound. A declared number outside the bounds is a MISMATCH; inside them but not exact, UNPARSED.

UNPARSED, NEVER A GUESS. Anything outside that model is reported UNPARSED with its reason and line: a
non-literal count, a test opened inside a condition's call, a recursion, an expression with an operator it
does not read, an #if expression, a test opened under an unbounded loop. UNPARSED does not fail the run
unless --strict is given. A MISMATCH always fails it.

WHAT IT DOES NOT CHECK. That a number names the RIGHT test; the arithmetic in a suite's comment block; sub-checks
made inside utils.* helpers (it sees only calls to evaluateSub* in the suite file); a test whose
checks are fewer on the path than its declared count (that is the runtime's own check, it prints SHORTFALL).

Usage (from anywhere):
  check_declared_counts.py                 self-test, then every SD_RT_*_tests.spin2 under src/regression-tests
  check_declared_counts.py FILE...         self-test, then those suites
  check_declared_counts.py --selftest      self-test only
  check_declared_counts.py --strict ...    UNPARSED also fails the run
Exit: 0 no mismatch | 1 a mismatch (or, with --strict, an UNPARSED) | 2 the self-test failed, a usage error
(an unknown option, or no suite to check), or an argument that could not be read (reported as NOT READ, the
others still checked; a mismatch among them is exit 1).
"""

import glob
import itertools
import os
import re
import sys
import tempfile

MAX_MACROS = 9          # build arms: 2**9 combinations at most before the suite is reported UNPARSED
MAX_UNROLL = 400
MAX_STEPS = 400000
INF = float("inf")


class Unparsed(Exception):
    pass


# --------------------------------------------------------------------------- source reading

def strip_code(text):
    """[(lineno, code)] with comments cut and string contents blanked (the quotes stay)."""
    out = []
    depth = 0
    for no, raw in enumerate(text.split("\n"), 1):
        raw = raw.rstrip("\r")
        buf = []
        q = False
        for c in raw:
            if depth > 0:
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                continue
            if q:
                buf.append('"' if c == '"' else " ")
                if c == '"':
                    q = False
                continue
            if c == '"':
                q = True
                buf.append(c)
            elif c == "'":
                break
            elif c == "{":
                depth += 1
            else:
                buf.append(c)
        out.append((no, "".join(buf).rstrip()))
    return out


DIRECTIVE = re.compile(r"#(ifdef|ifndef|elseifdef|elseifndef|else|endif|if|elseif|define|undef)\b\s*(\w*)")


def directive_of(code):
    if not code.startswith("#"):
        return None
    return DIRECTIVE.match(code)


def active_lines(lines, defined):
    """The (lineno, code) lines active when the symbols in `defined` are defined; blank lines dropped."""
    defs = set(defined)
    stack = []                      # [parent_active, taken, active]
    out = []
    for no, code in lines:
        m = directive_of(code)
        parent = all(f[2] for f in stack)
        if m:
            d, name = m.group(1), m.group(2)
            if d in ("if", "elseif"):
                raise Unparsed("line %d: #%s expression is not read" % (no, d))
            if d in ("ifdef", "ifndef"):
                cond = (name in defs) == (d == "ifdef")
                cond = cond and parent
                stack.append([parent, cond, cond])
            elif d in ("elseifdef", "elseifndef"):
                if not stack:
                    raise Unparsed("line %d: #%s with no #if" % (no, d))
                f = stack[-1]
                cond = (name in defs) == (d == "elseifdef")
                f[2] = f[0] and (not f[1]) and cond
                f[1] = f[1] or f[2]
            elif d == "else":
                if not stack:
                    raise Unparsed("line %d: #else with no #if" % (no))
                f = stack[-1]
                f[2] = f[0] and not f[1]
                f[1] = True
            elif d == "endif":
                if not stack:
                    raise Unparsed("line %d: #endif with no #if" % no)
                stack.pop()
            elif d == "define" and parent and name:
                defs.add(name)
            elif d == "undef" and parent and name:
                defs.discard(name)
            continue
        if code.startswith("#") and re.match(r"#\s*(pragma|include|error|warn|import)\b", code):
            continue
        if parent and code.strip():
            out.append((no, code))
    return out


def join_continuations(lines):
    out = []
    pend = None
    for no, code in lines:
        if pend is not None:
            no0, acc = pend
            code = acc + " " + code.strip()
            no = no0
            pend = None
        if code.endswith("..."):
            pend = (no, code[:-3].rstrip())
            continue
        out.append((no, code))
    if pend is not None:
        out.append(pend)
    return out


def split_top(s):
    parts, d, cur = [], 0, []
    for c in s:
        if c in "([":
            d += 1
        elif c in ")]":
            d -= 1
        if c == "," and d == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
    tail = "".join(cur).strip()
    if tail or parts:
        parts.append(tail)
    return parts


def args_of(text, open_idx):
    """The text between the paren at open_idx and its match, and the index after it."""
    d = 0
    for i in range(open_idx, len(text)):
        if text[i] == "(":
            d += 1
        elif text[i] == ")":
            d -= 1
            if d == 0:
                return text[open_idx + 1:i], i + 1
    raise Unparsed("unbalanced parentheses: %s" % text.strip()[:60])


def blank_launches(text):
    """cogspin(...) and coginit(...) spans removed: what they launch is another cog's, not this path's."""
    while True:
        m = re.search(r"\b(?:cogspin|coginit)\s*\(", text, re.I)
        if not m:
            return text
        _, end = args_of(text, m.end() - 1)
        text = text[:m.start()] + " " + text[end:]


# --------------------------------------------------------------------------- constants and expressions

class Consts:
    """CON name = expression, last definition in the build wins; read lazily."""

    def __init__(self, lines):
        self.defs = {}
        section = None
        for no, code in lines:
            if code[:1] not in (" ", "\t"):
                m = re.match(r"(CON|VAR|DAT|OBJ|PUB|PRI)\b", code, re.I)
                if m:
                    section = m.group(1).upper()
                    code = code[m.end():]
                    if not code.strip():
                        continue
            if section != "CON":
                continue
            for part in split_top(code):
                m = re.match(r"\s*([A-Za-z_]\w*)\s*=\s*(.+)$", part)
                if m:
                    self.defs[m.group(1)] = (m.group(2).strip(), no)
        self.cache = {}
        self.busy = set()

    def value(self, name):
        if name in self.cache:
            return self.cache[name]
        if name not in self.defs:
            return None
        if name in self.busy:
            raise Unparsed("constant %s refers to itself" % name)
        self.busy.add(name)
        try:
            v = evaluate(self.defs[name][0], {}, self)
        finally:
            self.busy.discard(name)
        self.cache[name] = v
        return v


TOKEN = re.compile(r"\s*(\$[0-9A-Fa-f_]+|%%?[0-9A-Za-z_]*|\d[\d_]*|[A-Za-z_]\w*(?:\.\w+)?|//|==|<>|<=|>=|[-+*/()<>?:]|\S)")


def evaluate(expr, env, consts):
    """An integer expression of literals, names, TRUE/FALSE, + - * / //, the comparisons == <> < > <= >=,
    NOT, AND, OR, ?: and parentheses, over names that are constants or parameters bound to literals;
    Unparsed otherwise. A ?: branch the condition does not pick is not read for its names."""
    toks = TOKEN.findall(expr)
    pos = [0]
    dead = [0]              # >0 while reading the branch of a ?: that is not taken

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take():
        t = peek()
        pos[0] += 1
        return t

    def word(t):
        return t.upper() if t is not None and re.match(r"[A-Za-z_]\w*$", t) else None

    def literal(t, base, digits):
        try:
            return int(digits.replace("_", ""), base)
        except ValueError:
            raise Unparsed("%r in %s is not a number it can read" % (t, expr))

    def atom():
        t = take()
        if t is None:
            raise Unparsed("expression ends early: %s" % expr)
        if t == "(":
            v = ternary()
            if take() != ")":
                raise Unparsed("expression has no closing paren: %s" % expr)
            return v
        if t == "-":
            return -atom()
        if t == "+":
            return atom()
        if t.startswith("$"):
            return literal(t, 16, t[1:])
        if t.startswith("%%"):
            return literal(t, 4, t[2:])
        if t.startswith("%"):
            return literal(t, 2, t[1:])
        if t[0].isdigit():
            return literal(t, 10, t)
        if re.match(r"[A-Za-z_]", t):
            if t.upper() == "TRUE":
                return -1
            if t.upper() == "FALSE":
                return 0
            if t in env:
                if env[t] is None:
                    if dead[0]:
                        return 0
                    raise Unparsed("%s is a parameter that is not a literal here: %s" % (t, expr))
                return env[t]
            v = consts.value(t) if "." not in t else None
            if v is None:
                if dead[0]:
                    return 0
                raise Unparsed("%s is not a constant it can read: %s" % (t, expr))
            return v
        raise Unparsed("operator %r in %s is not read" % (t, expr))

    def mul():
        v = atom()
        while peek() in ("*", "/", "//"):
            op = take()
            r = atom()
            if op == "*":
                v *= r
            else:
                if r == 0:
                    if dead[0]:
                        return 0
                    raise Unparsed("division by zero: %s" % expr)
                q = abs(v) // abs(r)
                if op == "/":
                    v = q if (v < 0) == (r < 0) else -q
                else:
                    v = v - r * (q if (v < 0) == (r < 0) else -q)
        return v

    def add():
        v = mul()
        while peek() in ("+", "-"):
            op = take()
            r = mul()
            v = v + r if op == "+" else v - r
        return v

    def cmp_():
        v = add()
        if peek() in ("==", "<>", "<", ">", "<=", ">="):
            op = take()
            r = add()
            v = -1 if {"==": v == r, "<>": v != r, "<": v < r, ">": v > r, "<=": v <= r, ">=": v >= r}[op] else 0
        return v

    def not_():
        if word(peek()) == "NOT":
            take()
            return 0 if not_() else -1
        return cmp_()

    def and_():
        v = not_()
        while word(peek()) == "AND":
            take()
            r = not_()
            v = -1 if (v and r) else 0
        return v

    def or_():
        v = and_()
        while word(peek()) == "OR":
            take()
            r = and_()
            v = -1 if (v or r) else 0
        return v

    def ternary():
        c = or_()
        if peek() != "?":
            return c
        take()
        dead[0] += 0 if c else 1
        a = ternary()
        dead[0] -= 0 if c else 1
        if take() != ":":
            raise Unparsed("?: has no ':' in %s" % expr)
        dead[0] += 1 if c else 0
        b = ternary()
        dead[0] -= 1 if c else 0
        return a if c else b

    v = ternary()
    if pos[0] < len(toks):
        raise Unparsed("trailing %r in %s" % (toks[pos[0]], expr))
    return v


# --------------------------------------------------------------------------- methods and statements

class Stmt:
    __slots__ = ("kind", "text", "no", "kids", "neg")

    def __init__(self, kind, text, no, kids, neg=False):
        self.kind, self.text, self.no, self.kids, self.neg = kind, text, no, kids, neg


class Names(dict):
    """A dict keyed by Spin2 identifiers, which are not case-sensitive."""

    def __setitem__(self, k, v):
        dict.__setitem__(self, k.lower(), v)

    def __getitem__(self, k):
        return dict.__getitem__(self, k.lower())

    def __contains__(self, k):
        return dict.__contains__(self, k.lower())

    def get(self, k, default=None):
        return dict.get(self, k.lower(), default)


def classify(text):
    for kind, pat in (("if", r"(?:if|ifnot)\b"), ("elseif", r"(?:elseif|elseifnot)\b"), ("else", r"else\b"),
                      ("repeat", r"repeat\b"), ("case", r"(?:case|case_fast)\b"),
                      ("return", r"(?:return|abort)\b"), ("loopctl", r"(?:quit|next)\b")):
        m = re.match(pat, text, re.I)
        if m:
            return kind, text[m.end():].strip(), m.group(0).lower().endswith("not")
    return "stmt", text, False


def arm_split(text):
    """('value', 'remainder') of a case arm line at the first top-level colon not part of :=."""
    d = 0
    for i, c in enumerate(text):
        if c in "([":
            d += 1
        elif c in ")]":
            d -= 1
        elif c == ":" and d == 0 and text[i + 1:i + 2] != "=":
            return text[:i].strip(), text[i + 1:].strip()
    raise Unparsed("case arm without a colon: %s" % text)


def parse_block(lines, i, indent, in_case=False):
    out = []
    while i < len(lines):
        ind, text, no = lines[i]
        if ind < indent:
            break
        if ind > indent:
            raise Unparsed("line %d: unexpected indentation" % no)
        i += 1
        if in_case:
            head, rest = arm_split(text)
            kind, body = "arm", head
            kids = []
            if i < len(lines) and lines[i][0] > indent:
                kids, i = parse_block(lines, i, lines[i][0])
            if rest:
                k2, t2, n2 = classify(rest)
                kids = [Stmt(k2, t2, no, [], n2)] + kids
            out.append(Stmt(kind, body, no, kids))
            continue
        kind, body, neg = classify(text)
        kids = []
        if i < len(lines) and lines[i][0] > indent:
            kids, i = parse_block(lines, i, lines[i][0], in_case=(kind == "case"))
        out.append(Stmt(kind, body, no, kids, neg))
    return out, i


class Method:
    def __init__(self, name, params, body, no, unit, result=None):
        self.name, self.params, self.body, self.no, self.unit, self.result = name, params, body, no, unit, result
        self.locals = set()     # parameters, result and local variables: not shared with other methods


class Unit:
    """One source file as built: its constants, its methods, the name it calls utils, the objects it declares."""

    def __init__(self, act, alias):
        self.consts = Consts(act)
        self.u = alias
        self.objs = Names()
        self.methods = parse_methods(act, self)


def parse_methods(lines, unit):
    """name -> Method, from the active code; a method defined twice in one build is Unparsed."""
    methods = Names()
    cur = None
    body = []
    for no, code in lines:
        if code[:1] not in (" ", "\t"):
            if cur is not None:
                finish_method(methods, cur, body, unit)
                cur = None
                body = []
            m = re.match(r"(?:PUB|PRI)\s+(\w+)\s*(?:\(([^)]*)\))?", code, re.I)
            if m:
                params = [p.split("=")[0].strip() for p in (m.group(2) or "").split(",") if p.strip()]
                rest = code[m.end():]
                rm = re.match(r"\s*:\s*(\w+)", rest)
                lm = re.search(r"\|(.*)$", rest)
                local = set(re.findall(r"[A-Za-z_]\w*", re.sub(r"\[[^\]]*\]", "", lm.group(1)))) if lm else set()
                local.update(params)
                if rm:
                    local.add(rm.group(1))
                cur = (m.group(1), params, no, rm.group(1) if rm else None, local)
            continue
        if cur is not None:
            body.append((len(code.expandtabs(4)) - len(code.expandtabs(4).lstrip()), code.strip(), no))
    if cur is not None:
        finish_method(methods, cur, body, unit)
    return methods


def finish_method(methods, cur, body, unit):
    name, params, no, result, local = cur
    if name in methods:
        raise Unparsed("line %d: method %s is defined twice in one build" % (no, name))
    stmts = []
    if body:
        stmts, _ = parse_block(body, 0, body[0][0])
    methods[name] = Method(name, params, stmts, no, unit, result)
    methods[name].locals = local


def ternary_depths(text):
    """For each index of text, whether it lies in a ?: branch that is still open there."""
    open_at = []            # paren depths of the ?s still open
    depth = 0
    out = []
    for c in text:
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
            open_at = [d for d in open_at if d <= depth]
        elif c == "?":
            open_at.append(depth)
        out.append(bool(open_at))
    return out


CALL = re.compile(r"\b(\w+)(?:\.(\w+))?\s*\(")

# Words that stand before a paren and are not calls of a method of the file: Spin2 operators and statement words, its
# built-in methods, and the debug() format words. A bare name followed by a paren that is none of them and no method of
# the file or its objects is a call the reader cannot follow, and the walk says UNPARSED.
SPIN_WORDS = frozenset("""
and or not xor if ifnot elseif elseifnot case case_fast other repeat while until from to step return abort quit next
then cogspin coginit cogstop cogid cogchk cogatn pollatn waitatn locknew lockret locktry lockrel lockchk
getct pollct waitct waitus waitms getms getsec pinw pinwrite pinl pinlow pinh pinhigh pint pintoggle pinf pinfloat
pinr pinread pinstart pinclear wrpin wxpin wypin rdpin rqpin akpin string lstring constant strsize strcomp strcopy
bytemove wordmove longmove bytefill wordfill longfill getregs setregs regexec regload abs sqrt rotxy polxy xypol
qsin qcos muldiv64 getrnd rnd nan float round trunc clkset hubset send recv call lookup lookupz lookdown lookdownz
ones encod decod bmask rev signx zerox sca scas fvar fvars taskspin taskstop tasknext taskhalt taskcont taskchk taskid
debug
""".split())
DEBUG_FORMAT = re.compile(r"(?:[us](?:dec|hex|bin)|zstr|lstr|dly|pc_\w+|\w+_)$", re.I)


def known_word(name):
    n = name.lower()
    return n in SPIN_WORDS or bool(DEBUG_FORMAT.match(n))
ASSIGN = re.compile(r"(:=|(?:\+|-|\*|//|/|&|\||\^|<<|>>)=)")

# What changes a variable without being a plain `:=`: ++ and -- (either side), ~ and ~~ (either side), and a compound
# assignment (`+=`, `AND=`, `<#=`, ...). A name any of them touches is a variable whose value the walk no longer knows.
_COMPOUND_OPS = (r"(?:\+//|\+/|//|\*\*|\*/|<<|>>|&&|\|\||\^\^|#>|<#|[-+*/&|^]|"
                 r"\b(?:AND|OR|XOR|ROL|ROR|SAR|SHL|SHR|REV|SIGNX|ZEROX|POW|SCA|SCAS|FRAC)\b)")
MUTATORS = (
    re.compile(r"(?:\+\+|--)\s*([A-Za-z_]\w*)"),
    re.compile(r"\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)?(?:\+\+|--|~~?)"),
    re.compile(r"~~?\s*([A-Za-z_]\w*)"),
    re.compile(r"\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)?" + _COMPOUND_OPS + r"=(?!=)", re.I),
)
MUT = object()              # in Walker.flags: a variable changed by one of those, so its value is not known


def mutated(text):
    """The names a statement changes with ++, --, ~, ~~ or a compound assignment."""
    out = set()
    for pat in MUTATORS:
        for m in pat.finditer(text):
            out.add(m.group(1))
    return out


class Test:
    def __init__(self, n, no, skip):
        self.n, self.no, self.skip = n, no, skip
        self.per = []           # (value or None, certain)
        self.recs = []
        self.sub_lo = self.sub_hi = 0
        self.a_lo = self.a_hi = self.b_lo = self.b_hi = 0
        self.notrun = False             # some path records NOT RUN
        self.notrun_all = False         # every path records NOT RUN

    def checks(self):
        """Declared sub-checks of the test, or Unparsed."""
        def one(events, what):
            vals = set()
            for v, cert in events:
                if v is None or not cert:
                    raise Unparsed("test #%d (line %d): %s is not a literal on every path" % (self.n, self.no, what))
                vals.add(v)
            if len(vals) > 1:
                raise Unparsed("test #%d (line %d): %s is set to %s in one test" % (self.n, self.no, what, sorted(vals)))
            return vals.pop() if vals else None
        per = one(self.per, "setCheckCountPerTest")
        recs = one(self.recs, "setCheckRecordCount")
        if per is None and recs is None:
            if self.sub_hi == 0:
                return 0
            if self.sub_lo >= 1:
                return 1
            raise Unparsed("test #%d (line %d): sub-checks only on some paths and no declared count" % (self.n, self.no))
        return (per if per is not None else 1) * (recs if recs is not None else 1)


class Walker:
    def __init__(self, unit):
        self.unit = unit
        self.tests = []
        self.cur = None
        self.decl_suite = []
        self.decl_scores = []
        self.decl_listed = []
        self.decl_probe = []    # (line, tests open at the call, certain, multiplicity) of each declareCardProbe()
        self.stack = []
        self.steps = 0
        self.tmemo = {}
        self.stray = []         # (line, call, certain) scores made before any test was opened
        self.flags = {}         # (unit, variable) -> the literal it holds at this point of the walk, None when not known

    @property
    def methods(self):
        return self.unit.methods

    @property
    def consts(self):
        return self.unit.consts

    @property
    def u(self):
        return self.unit.u

    def resolve(self, m):
        """('util', name) | ('method', Method) | None for a CALL match in the current unit."""
        if m.group(2):
            if m.group(1).lower() == self.u.lower():
                return ("util", m.group(2))
            other = self.unit.objs.get(m.group(1))
            if other is not None and m.group(2) in other.methods:
                return ("method", other.methods[m.group(2)])
            return None
        mm = self.methods.get(m.group(1))
        return ("method", mm) if mm else None

    # ---- which statements hold test-structural content
    def calls(self, text):
        text = blank_launches(text)
        for m in CALL.finditer(text):
            yield m, text

    def has_t_text(self, text):
        for m, _ in self.calls(text):
            r = self.resolve(m)
            if r is None:
                continue
            if r[0] == "util":
                if re.match(r"(startTest|skipTest\w*|setCheck\w+|declare\w+)$", r[1], re.I):
                    return True
            elif self.has_t_method(r[1]):
                return True
        return False

    def has_t_method(self, meth):
        if id(meth) in self.tmemo:
            return self.tmemo[id(meth)]
        self.tmemo[id(meth)] = False    # a recursive edge adds nothing the method does not already hold
        saved, self.unit = self.unit, meth.unit
        try:
            r = self.has_t_stmts(meth.body)
        finally:
            self.unit = saved
        self.tmemo[id(meth)] = r
        return r

    def has_t_stmts(self, stmts):
        for st in stmts:
            if self.has_t_text(st.text) or self.has_t_stmts(st.kids):
                return True
        return False

    # ---- walking
    def tick(self):
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise Unparsed("the walk exceeded its step budget (a loop unrolled too far or a call graph too wide)")

    def walk_method(self, m, args_text, env, cert, mult, no):
        name = m.name
        if m in self.stack:
            raise Unparsed("line %d: %s is called recursively" % (no, name))
        if len(self.stack) > 40:
            raise Unparsed("call depth over 40 at line %d" % no)
        args = split_top(args_text) if args_text.strip() else []
        newenv = {}
        for p, a in zip(m.params, args):
            try:
                newenv[p] = evaluate(a, env, self.consts)
            except Unparsed:
                newenv[p] = None
        for p in m.params[len(args):]:
            newenv[p] = None
        self.stack.append(m)
        saved, self.unit = self.unit, m.unit
        # the callee's own variables are not the caller's variables of the same name
        shadow = {}
        for v in m.locals:
            k = (id(m.unit), v)
            if k in self.flags:
                shadow[k] = self.flags.pop(k)
        try:
            self.walk_block(m.body, newenv, cert, mult)
        finally:
            for v in m.locals:
                self.flags.pop((id(m.unit), v), None)
            self.flags.update(shadow)
            self.unit = saved
            self.stack.pop()

    def walk_block(self, stmts, env, cert, mult):
        i = 0
        while i < len(stmts):
            self.tick()
            st = stmts[i]
            if st.kind == "if":
                chain = [st]
                j = i + 1
                while j < len(stmts) and stmts[j].kind in ("elseif", "else"):
                    chain.append(stmts[j])
                    j += 1
                if self.walk_chain(chain, env, cert, mult):
                    return True
                i = j
                continue
            if st.kind == "case":
                self.scan(st.text, env, cert, mult, st.no)
                self.walk_arms(st.kids, env, cert, mult, st.no)
            elif st.kind == "repeat":
                self.walk_repeat(st, env, cert, mult)
            elif st.kind in ("return",):
                self.scan(st.text, env, cert, mult, st.no)
                return True
            elif st.kind in ("elseif", "else"):
                raise Unparsed("line %d: %s with no if" % (st.no, st.kind))
            else:
                self.scan(st.text, env, cert, mult, st.no)
            i += 1
        return False

    def arm_class(self, st):
        """'skip' for an early-out or a failure path (it returns), 'T' for test structure, else 'plain'."""
        if any(k.kind == "return" for k in st.kids):
            return "skip"
        return "T" if self.has_t_stmts(st.kids) else "plain"

    def const_result(self, meth):
        """The one value a method answers on every path, when its result variable is only ever set at its top level."""
        res = meth.result
        if res is None:
            return None
        val = 0
        for st in meth.body:
            if st.kind == "return":
                return None
            if res in mutated(st.text):
                return None
            for k in flatten(st.kids):
                if k.kind == "return" or re.search(r"\b%s\s*:?=" % re.escape(res), k.text) or res in mutated(k.text):
                    return None
            m = re.match(r"%s\s*:=\s*(.+)$" % re.escape(res), st.text)
            if m:
                v = m.group(1).strip().lower()
                if v == "true":
                    val = -1
                elif v == "false":
                    val = 0
                elif re.fullmatch(r"-?\d+", v):
                    val = int(v)
                else:
                    return None
            elif re.search(r"\b%s\s*:?=" % re.escape(res), st.text):
                return None
        return val

    def cond_const(self, st):
        """True/False when the `if` condition is one call whose answer is the same on every path, else None."""
        text = st.text.strip()
        m = re.match(r"(\w+)(?:\.(\w+))?\s*\(", text)
        if not m:
            return None
        _, end = args_of(text, m.end() - 1)
        if text[end:].strip():
            return None             # one call and more (`f() OR g()`, `f() + 1`): not one call's answer
        r = self.resolve(CALL.match(text))
        if r is None or r[0] != "method":
            return None
        v = self.const_result(r[1])
        if v is None:
            return None
        return (v != 0) != st.neg

    def flag_env(self, env):
        """Names a condition may read: the variables whose value this walk knows, then the parameters."""
        e = {v: (None if val is MUT else val) for (uid, v), val in self.flags.items() if uid == id(self.unit)}
        e.update(env)
        return e

    def cond_decide(self, st, env):
        """True/False when the condition of an `if`/`elseif` is settled by what the walk knows, else None: one call
        answering one constant, or an expression of literals, constants, parameters bound to literals and variables
        the walk has seen assigned a literal on its own path."""
        if st.kind not in ("if", "elseif"):
            return None
        cv = self.cond_const(st)
        if cv is not None:
            return cv
        text = st.text.strip()
        if not text or "(" in text and CALL.search(text):
            return None
        try:
            v = evaluate(text, self.flag_env(env), self.consts)
        except Unparsed:
            return None
        return (v != 0) != st.neg

    def note_assign(self, text, env, cert, mult):
        """Record what an assignment statement leaves in the variable it sets."""
        m = ASSIGN.search(text)
        if m and re.match(r"[A-Za-z_]", text):
            names = [re.match(r"\w+", p.strip()).group(0) for p in split_top(text[:m.start()]) if re.match(r"\w+", p.strip())]
            val = None
            # only a method that opens or counts tests is read as the run's own path; a helper's early `return` may be
            # its success path, so what it sets after one is not known to be set
            if (m.group(1) == ":=" and len(names) == 1 and cert and mult == 1 and "[" not in text[:m.start()]
                    and self.stack and self.has_t_method(self.stack[-1])):
                try:
                    val = evaluate(text[m.end():], self.flag_env(env), self.consts)
                except Unparsed:
                    val = None
            for n in names:
                self.flags[(id(self.unit), n)] = val
        # a name changed by ++, --, ~, ~~ or a compound assignment holds no value the walk knows
        for n in mutated(text):
            self.flags[(id(self.unit), n)] = MUT

    def kill_assigned(self, stmts):
        """Forget the variables an arm the walk did not take would have set."""
        for s in flatten(stmts):
            m = ASSIGN.search(s.text)
            if m and re.match(r"[A-Za-z_]", s.text):
                for p in split_top(s.text[:m.start()]):
                    mm = re.match(r"\w+", p.strip())
                    if mm:
                        self.flags[(id(self.unit), mm.group(0))] = None
            for n in mutated(s.text):
                self.flags[(id(self.unit), n)] = MUT

    def reads_mutated(self, text):
        """Whether the text names a variable the walk has seen changed by ++, --, ~, ~~ or a compound assignment."""
        uid = id(self.unit)
        return any(self.flags.get((uid, n)) is MUT for n in re.findall(r"[A-Za-z_]\w*", text))

    def failure_cond(self, st):
        """An `if` whose condition only asks whether something failed: terms `x == 0`, `x == FALSE`, `NOT x`, joined by OR."""
        if st.kind != "if" or st.neg:
            return False
        terms = re.split(r"\bOR\b", st.text.strip(), flags=re.I)
        return all(re.fullmatch(r"\(?\s*(?:NOT\s+[\w.]+(?:\([^()]*\))?|[\w.]+(?:\([^()]*\))?\s*==\s*(?:0|FALSE))\s*\)?", t.strip(), re.I)
                   for t in terms)

    def walk_chain(self, chain, env, cert, mult):
        if (any(a.kind in ("if", "elseif") and self.reads_mutated(a.text) for a in chain)
                and any(self.has_t_stmts(a.kids) for a in chain)):
            raise Unparsed("line %d: a condition reads a variable the walk saw changed by ++, --, ~, ~~ or a compound "
                           "assignment, and an arm opens a test or sets a count: what it holds there is not known" % chain[0].no)
        k = 0
        while k < len(chain):
            st = chain[k]
            if st.kind == "else":
                return self.walk_block(st.kids, env, cert, mult)
            v = self.cond_decide(st, env)
            if v is None:
                break
            self.scan(st.text, env, cert, mult, st.no)
            if v:
                return self.walk_block(st.kids, env, cert, mult)
            k += 1
        else:
            return False
        if k:
            head = chain[k]
            chain = [Stmt("if", head.text, head.no, head.kids, head.neg)] + chain[k + 1:]
        first = chain[0]
        classes = [self.arm_class(a) for a in chain]
        if len(chain) == 1 and classes[0] == "T" and self.failure_cond(first):
            # `x == 0`, `NOT x` and the like can as well be the success path (SUCCESS is 0 in this driver, a count of
            # nothing found is 0, a flag may be a "has none"): an arm that opens a test or sets a count under one is
            # not skipped on a guess
            raise Unparsed("line %d: an arm opens a test or sets a count under a condition that asks whether something "
                           "failed or found nothing (%s); whether the run takes it is not decided by the source" % (first.no, first.text.strip()[:50]))
        # the condition's call runs whatever it decides; when it opens a test, the path stays certain only
        # for an early-out chain (`ifnot oracleReady()` then `return`) or when no arm opens anything
        cond_ok = all(c in ("skip", "plain") for c in classes)
        for k, st in enumerate(chain):
            if st.kind in ("if", "elseif") and self.has_t_text(st.text) and not (k == 0 and cond_ok):
                raise Unparsed("line %d: a test is opened in a condition's call" % st.no)
            if st.kind != "else":
                self.scan(st.text, env, cert and k == 0, mult, st.no)
        self.walk_arms(chain, env, cert, mult, first.no, classes, taken_first=self.has_t_text(first.text))
        return False

    def summary(self, stmts):
        """What an arm holds, every branch added: opens, skips, NOT RUN records, set-counts, assertions, branches."""
        saved = self.unit
        try:
            return self._summary(stmts, ())
        finally:
            self.unit = saved

    def _summary(self, stmts, seen):
        acc = dict(starts=0, skips=0, nr=0, sets=0, scores=0, nested=False)
        saved = self.unit
        for st in stmts:
            if st.kind in ("if", "elseif", "else", "repeat", "case", "arm") and self.has_t_stmts(st.kids):
                acc["nested"] = True
            for m, text in self.calls(st.text):
                r = self.resolve(m)
                if r is None:
                    continue
                if r[0] == "util":
                    u = r[1].lower()
                    if u == "starttest":
                        acc["starts"] += 1
                    elif u.startswith("skiptest"):
                        acc["skips"] += 1
                    elif u.startswith("recordnotrun") and not seen:
                        acc["nr"] += 1
                    elif u.startswith("setcheck"):
                        acc["sets"] += 1
                    elif (u.startswith("evaluate") and not u.startswith("evaluatesub")) or u in ("recordpass", "recordfail"):
                        acc["scores"] += 1
                elif id(r[1]) not in seen:
                    self.unit = r[1].unit
                    sub = self._summary(r[1].body, seen + (id(r[1]),))
                    self.unit = saved
                    for k in acc:
                        acc[k] = (acc[k] or sub[k]) if k == "nested" else acc[k] + sub[k]
            sub = self._summary(st.kids, seen)
            for k in acc:
                acc[k] = (acc[k] or sub[k]) if k == "nested" else acc[k] + sub[k]
        return acc

    def walk_arms(self, arms, env, cert, mult, no, classes=None, taken_first=False):
        classes = classes or [self.arm_class(a) for a in arms]
        tarms = [a for a, c in zip(arms, classes) if c == "T"]
        chosen = None
        chosen_cert = cert
        if len(tarms) == 1:
            chosen = tarms[0]
        elif len(tarms) > 1:
            info = [(a, self.summary(a.kids)) for a in tarms]
            for a, sm in info:
                if sm["nested"]:
                    raise Unparsed("line %d: an arm of this branch holds a further branch that opens tests" % no)
            real = [x for x in info if not (x[1]["nr"] > 0 or (x[1]["starts"] == 0 and x[1]["skips"] > 0))]
            norun = [x for x in info if x not in real]
            if not real:
                raise Unparsed("line %d: every arm of this branch records NOT RUN, so no arm is the full run" % no)
            total = lambda sm: sm["starts"] + sm["skips"]
            for a, sm in norun:
                if sm["sets"] or total(sm) != total(real[0][1]):
                    raise Unparsed("line %d: the NOT RUN arm does not open as many tests as the arm that runs" % no)
            if len(real) > 1:
                for a, sm in real:
                    if total(sm) != total(real[0][1]) or sm["sets"] or sm["scores"]:
                        raise Unparsed("line %d: more than one arm opens a test or sets a count and the path is not decided by the source" % no)
                chosen_cert = False
            chosen = real[0][0]
        for a, c in zip(arms, classes):
            if c == "skip" or (c == "T" and a is not chosen):
                if not any(k.kind == "return" for k in a.kids):
                    self.kill_assigned(a.kids)
                continue
            if a is chosen:
                self.walk_block(a.kids, env, chosen_cert, mult)
            else:
                self.walk_block(a.kids, env, cert if (taken_first and a is arms[0]) else False, mult)

    def walk_repeat(self, st, env, cert, mult):
        h = st.text
        n = None
        var = None
        rng = None
        if h == "":
            n = None
        elif re.match(r"(while|until)\b", h, re.I):
            self.scan(h, env, False, mult, st.no)
        else:
            m = re.match(r"(\w+)\s+from\s+(.+?)\s+to\s+(.+?)(?:\s+step\s+(.+))?$", h, re.I)
            if m:
                try:
                    a = evaluate(m.group(2), env, self.consts)
                    b = evaluate(m.group(3), env, self.consts)
                    s = evaluate(m.group(4), env, self.consts) if m.group(4) else (1 if b >= a else -1)
                    if s == 0:
                        raise Unparsed("step 0")
                    rng = range(a, b + (1 if s > 0 else -1), s)
                    n = len(rng)
                    var = m.group(1)
                except Unparsed:
                    n = None
            else:
                try:
                    n = max(evaluate(h, env, self.consts), 0)
                    rng = range(n)
                    n = len(rng)
                except Unparsed:
                    n = None
        # quit and next change how many times, and with what, the body runs; a return of the loop's own level ends
        # the method inside it
        ctl = [k for k in flatten(st.kids) if k.kind == "loopctl"]
        own_return = any(k.kind == "return" for k in st.kids)
        if self.has_t_stmts(st.kids):
            if n is None or n > MAX_UNROLL:
                raise Unparsed("line %d: a loop that opens a test or sets a count has no literal bound" % st.no)
            if ctl or own_return:
                raise Unparsed("line %d: a loop that opens a test or sets a count holds %s, so how many times it runs "
                               "is not decided by its bound" % (st.no, "a quit or next" if ctl else "a return"))
            for v in (rng if var else [None] * n):
                e2 = dict(env)
                if var:
                    e2[var] = v
                self.walk_block(st.kids, e2, cert, mult)
            return
        if n is None:
            self.walk_block(st.kids, env, False, INF)
        else:
            self.walk_block(st.kids, env, cert and n >= 1 and not ctl, mult * n)

    # ---- one statement's calls, left to right
    def scan(self, text, env, cert, mult, no):
        text = blank_launches(text)
        tern = ternary_depths(text) if "?" in text else None
        for m in CALL.finditer(text):
            self.tick()
            argtxt, _ = args_of(text, m.end() - 1)
            r = self.resolve(m)
            if r is None:
                if m.group(2) is None and not known_word(m.group(1)):
                    raise Unparsed("line %d: %s() is not a method of this file and not a Spin2 built-in this reader knows; "
                                   "it may open or count tests" % (no, m.group(1)))
                continue
            c = cert
            if tern is not None and tern[m.start()]:
                c = False
                if (r[0] == "util" and re.match(r"(startTest|skipTest|setCheck|declare)", r[1], re.I)) or (r[0] == "method" and self.has_t_method(r[1])):
                    raise Unparsed("line %d: a test is opened or counted inside a ?: branch" % no)
            if r[0] == "util":
                self.util_call(r[1], argtxt, env, c, mult, no)
            elif r[1].unit is self.unit or self.has_t_method(r[1]):
                self.walk_method(r[1], argtxt, env, c, mult, no)
        self.note_assign(text, env, cert, mult)

    def need_test(self, what, no):
        if self.cur is None:
            raise Unparsed("line %d: %s with no test open" % (no, what))
        return self.cur

    def ev(self, a, env):
        try:
            return evaluate(a, env, self.consts)
        except Unparsed:
            return None

    def util_call(self, meth, argtxt, env, cert, mult, no):
        args = split_top(argtxt) if argtxt.strip() else []
        lm = meth.lower()
        if lm == "starttest" or lm.startswith("skiptest"):
            t = Test(len(self.tests) + 1, no, lm != "starttest")
            self.tests.append(t)
            self.cur = t
        elif lm == "setcheckcountpertest":
            self.need_test(meth, no).per.append((self.ev(args[0], env) if args else None, cert and mult == 1))
        elif lm == "setcheckrecordcount":
            self.need_test(meth, no).recs.append((self.ev(args[0], env) if args else None, cert and mult == 1))
        elif lm.startswith("evaluatesub"):
            if self.cur is not None:
                self.cur.sub_hi += mult
                self.cur.sub_lo += mult if cert else 0
        elif lm.startswith("evaluate"):
            if self.cur is not None:
                self.cur.a_hi += mult
                self.cur.a_lo += mult if cert else 0
            else:
                self.stray.append((no, meth, cert and mult == 1))
        elif lm in ("recordpass", "recordfail"):
            if self.cur is not None:
                self.cur.b_hi += mult
                self.cur.b_lo += mult if cert else 0
            else:
                self.stray.append((no, meth, cert and mult == 1))
        elif lm.startswith("recordnotrun"):
            if self.cur is not None:
                self.cur.notrun = True
                if cert and mult == 1:
                    self.cur.notrun_all = True
        elif lm == "declaresuite":
            self.decl_suite.append((no, [self.ev(a, env) for a in args[:2]], args[2] if len(args) > 2 else None, len(args)))
        elif lm == "declarescores":
            self.decl_scores.append((no, [self.ev(a, env) for a in args], len(args)))
        elif lm == "declarelistedchecks":
            self.decl_listed.append((no, [self.ev(a, env) for a in args], len(args)))
        elif lm == "declarecardprobe":
            # the call is no test and no check: only where it stands is kept (the tests open when it ran)
            self.decl_probe.append((no, len(self.tests), cert, mult))


# --------------------------------------------------------------------------- one build

def parse_list(lines, label, consts):
    """The test numbers of the card-dependent list named label, from its DAT LONG lines."""
    text = None
    for no, code in lines:
        m = re.match(r"(\w+)\s+LONG\b(.*)$", code, re.I)
        if m and not code[:1].isspace():
            text = m.group(2) if m.group(1) == label else None
            if m.group(1) == label:
                continue
        elif text is not None:
            m2 = re.match(r"\s+LONG\b(.*)$", code, re.I)
            if m2:
                text += "," + m2.group(1)
                continue
            break
    if text is None:
        raise Unparsed("the list %s was not found as a DAT LONG" % label)
    nums = []
    for e in split_top(text):
        if e == "0":
            return nums
        head = re.split(r"\+?\s*\w*\.?NEEDS_", e)[0].strip().rstrip("+").strip()
        if not head:
            raise Unparsed("list entry %r has no test number" % e)
        nums.append(evaluate(head, {}, consts))
    raise Unparsed("the list %s has no 0 terminator" % label)


_OBJ_CACHE = {}


def followed_objects(text, srcdir):
    """[(name, file, stripped lines, text, utils alias)] of the objects a file declares that sit beside it and use
    isp_rt_utilities too: the objects the walk follows."""
    out = []
    if not srcdir:
        return out
    for m in re.finditer(r'^\s*(\w+)\s*:\s*"(\w+)"', text, re.M):
        name, fname = m.groups()
        path = os.path.join(srcdir, fname + ".spin2")
        if fname == "isp_rt_utilities" or not os.path.isfile(path):
            continue
        if path not in _OBJ_CACHE:
            with open(path, encoding="utf-8", errors="replace") as fh:
                t2 = fh.read()
            _OBJ_CACHE[path] = (strip_code(t2), t2, re.search(r'^\s*(\w+)\s*:\s*"isp_rt_utilities"', t2, re.M))
        l2, t2, am = _OBJ_CACHE[path]
        if am:
            out.append((name, fname, l2, t2, am.group(1)))
    return out


def load_unit(lines, defined, alias, text, srcdir, depth=0):
    """A Unit for the file, with the objects it declares that sit beside it and use isp_rt_utilities too."""
    unit = Unit(join_continuations(active_lines(lines, defined)), alias)
    if depth == 0:
        for name, fname, l2, t2, alias2 in followed_objects(text, srcdir):
            try:
                unit.objs[name] = load_unit(l2, defined, alias2, t2, srcdir, depth + 1)
            except Unparsed as e:
                raise Unparsed("object %s (%s.spin2): %s" % (name, fname, e))
    return unit


def verify_build(lines, defined, obj, text, srcdir):
    """The findings for one build, each ('MISMATCH'|'UNPARSED', message); obj is the name utils is declared as."""
    unit = load_unit(lines, defined, obj, text, srcdir)
    methods = unit.methods
    consts = unit.consts
    if "go" not in methods:
        raise Unparsed("no go() method")
    # declarations
    wd = Walker(unit)
    wd.walk_method(methods["go"], "", {}, True, 1, methods["go"].no)
    # the body, found as the target of go()'s cogspin()
    gotext = " ".join(s.text for s in flatten(methods["go"].body))
    mb = re.search(r"\bcogspin\s*\([^,]*,\s*(\w+)\s*\(", gotext, re.I)
    if not mb or mb.group(1) not in methods:
        raise Unparsed("go() does not launch a suite body with cogspin()")
    wb = Walker(unit)
    wb.walk_method(methods[mb.group(1)], "", {}, True, 1, methods[mb.group(1)].no)
    findings = []
    if not wd.decl_suite:
        raise Unparsed("no declareSuite() in go() on this build")
    ds = wd.decl_suite[0]
    if len({(tuple(x[1]), x[2]) for x in wd.decl_suite}) > 1:
        raise Unparsed("declareSuite() is called twice with different arguments")
    if ds[3] != 3 or None in ds[1]:
        raise Unparsed("line %d: declareSuite() arguments are not readable constants" % ds[0])
    exp_tests, exp_fixed = ds[1]
    label = ds[2].lstrip("@").strip() if ds[2] else "0"
    listed = [] if label == "0" else parse_list(join_continuations(active_lines(lines, defined)), label, consts)
    tests = wb.tests
    for no, call, certain in wb.stray:
        # the runtime scores such a result against no test and counts it a surplus record, which fails the run
        findings.append(("MISMATCH" if certain else "UNPARSED",
                         "line %d: %s() scores before any test is open: the runtime counts it a surplus record" % (no, call)))
    if exp_tests != len(tests):
        findings.append(("MISMATCH", "tests: declareSuite() says %d, the body opens %d" % (exp_tests, len(tests))))
    try:
        fixed = 0
        for t in tests:
            if t.n in listed:
                continue
            if t.skip:
                findings.append(("MISMATCH", "test #%d (line %d) is opened by skipTest*() and is not on the card-dependent list: a NOT RUN test off the list fails the suite" % (t.n, t.no)))
                continue
            fixed += t.checks()
        for t in tests:
            if t.n not in listed and not t.skip and t.notrun_all:
                findings.append(("MISMATCH", "test #%d (line %d) records NOT RUN and is not on the card-dependent list" % (t.n, t.no)))
        if exp_fixed != fixed:
            findings.append(("MISMATCH", "fixed checks: declareSuite() says %d, the tests not on the list sum to %d" % (exp_fixed, fixed)))
    except Unparsed as e:
        findings.append(("UNPARSED", "fixed checks: %s" % e))
    # listed
    decls = {}
    for no, vals, nargs in wd.decl_listed:
        if nargs != 5 or None in vals:
            findings.append(("UNPARSED", "line %d: declareListedChecks() arguments are not readable constants" % no))
            continue
        decls.setdefault(vals[0], []).append((no, vals))
    for t in tests:
        if t.n not in listed:
            continue
        if t.skip:
            continue
        got = decls.get(t.n)
        if not got:
            # a test that records NOT RUN on only some paths still runs on the others, and a run that runs it
            # has to have declared what it makes
            if not t.notrun_all:
                findings.append(("MISMATCH", "listed test #%d (line %d) has no declareListedChecks() and does not record NOT RUN on every path" % (t.n, t.no)))
            continue
        if len({tuple(v) for _, v in got}) > 1:
            findings.append(("UNPARSED", "listed test #%d: declareListedChecks() is called with different arguments (lines %s)" % (t.n, ", ".join(str(g[0]) for g in got))))
            continue
        no, (n, lo, hi, ea, eb) = got[0]
        if t.notrun_all:
            continue
        try:
            c = t.checks()
            if not lo <= c <= hi:
                findings.append(("MISMATCH", "listed test #%d: its own count is %d sub-checks, declareListedChecks() at line %d says %d..%d" % (t.n, c, no, lo, hi)))
        except Unparsed as e:
            findings.append(("UNPARSED", "listed test #%d range: %s" % (t.n, e)))
        for what, want, lob, hib in (("asserts", ea, t.a_lo, t.a_hi), ("bare", eb, t.b_lo, t.b_hi)):
            if want < lob or want > hib:
                findings.append(("MISMATCH", "listed test #%d: declareListedChecks() line %d says %d %s, the body makes %s" % (t.n, no, want, what, bounds(lob, hib))))
            elif lob != hib:
                findings.append(("UNPARSED", "listed test #%d %s: declared %d, the source gives only %s" % (t.n, what, want, bounds(lob, hib))))
    # scores
    if not wd.decl_scores:
        findings.append(("MISMATCH", "no declareScores(): a declared suite that does not call it fails"))
    elif len({tuple(v[1]) for v in wd.decl_scores}) > 1:
        findings.append(("UNPARSED", "declareScores() is called with different arguments (lines %s)" % ", ".join(str(v[0]) for v in wd.decl_scores)))
    else:
        no, vals, nargs = wd.decl_scores[0]
        if nargs != 2 or None in vals:
            findings.append(("UNPARSED", "line %d: declareScores() arguments are not readable constants" % no))
        else:
            for what, want, lo_attr, hi_attr in (("asserts", vals[0], "a_lo", "a_hi"), ("bare", vals[1], "b_lo", "b_hi")):
                lob = sum(getattr(t, lo_attr) for t in tests if t.n not in listed)
                hib = sum(getattr(t, hi_attr) for t in tests if t.n not in listed)
                if want < lob or want > hib:
                    findings.append(("MISMATCH", "scores: declareScores() line %d says %d %s, the tests not on the list make %s" % (no, want, what, bounds(lob, hib))))
                elif lob != hib:
                    findings.append(("UNPARSED", "scores %s: declared %d, the source gives only %s" % (what, want, bounds(lob, hib))))
    # the card probe: a suite that declares the driver declares the end-of-test card check once, before its
    # second test opens (utils.declareCardProbe(); the call opens no test and sets no count)
    if re.search(r'^\s*\w+\s*:\s*"micro_sd_fat32_fs"', text, re.M):
        probes = wb.decl_probe
        if not probes:
            findings.append(("MISMATCH", "probe: the suite declares the driver and never calls utils.declareCardProbe()"))
        elif any(not cert for _, _, cert, _ in probes):
            findings.append(("UNPARSED", "probe: utils.declareCardProbe() at line %d is not called on every path" % probes[0][0]))
        elif sum(m for _, _, _, m in probes) != 1:
            findings.append(("MISMATCH", "probe: utils.declareCardProbe() is called %s times (lines %s): once" % (
                "many" if any(m == INF for _, _, _, m in probes) else sum(m for _, _, _, m in probes), ", ".join(str(p[0]) for p in probes))))
        elif probes[0][1] > 1:
            findings.append(("MISMATCH", "probe: utils.declareCardProbe() at line %d runs after test #%d opened: it is called before the second test opens" % (probes[0][0], probes[0][1])))
    return findings


def bounds(lo, hi):
    return str(lo) if lo == hi else "%s..%s" % (lo, "many" if hi == INF else hi)


def flatten(stmts):
    for s in stmts:
        yield s
        for k in flatten(s.kids):
            yield k


# --------------------------------------------------------------------------- one suite, every build arm

REL_BASE = re.compile(r"startTest\s*\(|skipTest\w*\s*\(|setCheck\w+\s*\(|declare(?:Suite|ListedChecks|Scores)\s*\(|"
                      r"evaluate\w*\s*\(|record(?:Pass|Fail)\s*\(|\bLONG\b|\bcogspin\s*\(|\brepeat\b|^\s*(?:PUB|PRI)\b", re.I)
# a statement of a method body that decides which way the walk goes (a condition, a loop bound, a case) or sets a variable
CTRL_LINE = re.compile(r"\s*(?:if|ifnot|elseif|elseifnot|case|case_fast|repeat)\b", re.I)
ASSIGN_LINE = re.compile(r":=|\+\+|--|~|(?<![<>=!])=(?!=)")
SECTION = re.compile(r"(CON|VAR|DAT|OBJ|PUB|PRI)\b", re.I)


def relevant_macros(lines):
    """The preprocessor symbols whose arms enclose something the counts depend on: a test, a count, a call that opens
    one, a constant a count is written with, and a constant or flag that a condition, a loop bound, a case or an
    assignment of a method reads or sets."""
    names = set(re.findall(r"^(?:PUB|PRI)\s+(\w+)", "\n".join(c for _, c in lines), re.M | re.I))
    call_re = re.compile(r"\b(?:%s)\s*\(" % "|".join(sorted(names)), re.I) if names else None
    # identifiers a count may be written with, closed through CON definitions
    cons = {}
    for no, code in lines:
        for part in split_top(code):
            m = re.match(r"\s*([A-Za-z_]\w*)\s*=\s*(.+)$", part)
            if m and not directive_of(code):
                cons.setdefault(m.group(1).lower(), []).append(m.group(2))
    want = set()
    section = None
    for no, code in lines:
        if directive_of(code):
            continue
        if code[:1] not in (" ", "\t"):
            sm = SECTION.match(code)
            if sm:
                section = sm.group(1).upper()
        body = section in ("PUB", "PRI") and code[:1] in (" ", "\t")
        if REL_BASE.search(code) or (call_re and call_re.search(code)) or (body and CTRL_LINE.match(code)):
            want.update(w.lower() for w in re.findall(r"\b[A-Za-z_]\w*\b", code))
        elif body and ASSIGN_LINE.search(code):
            # an assignment reads what stands right of it; what stands left of it is only wanted if something else reads it
            parts = re.split(r":=|(?<![<>=!])=(?!=)", code, maxsplit=1)
            if len(parts) == 2:
                want.update(w.lower() for w in re.findall(r"\b[A-Za-z_]\w*\b", parts[1]))
    changed = True
    while changed:
        changed = False
        for k in list(want):
            for expr in cons.get(k, []):
                for w in re.findall(r"\b[A-Za-z_]\w*\b", expr):
                    if w.lower() not in want:
                        want.add(w.lower())
                        changed = True
    macros = set()
    stack = []
    defs_in = []            # (symbol a #define/#undef sets, the symbols of the conditions enclosing it)
    section = None
    for no, code in lines:
        m = directive_of(code)
        if m:
            d, name = m.group(1), m.group(2)
            if d in ("ifdef", "ifndef"):
                stack.append([name])
            elif d in ("elseifdef", "elseifndef") and stack:
                stack[-1].append(name)
            elif d == "endif" and stack:
                stack.pop()
            elif d in ("define", "undef") and name:
                defs_in.append((name, {s for fr in stack for s in fr}))
            continue
        if code[:1] not in (" ", "\t"):
            sm = SECTION.match(code)
            if sm:
                section = sm.group(1).upper()
        hit = False
        if REL_BASE.search(code) or (call_re and call_re.search(code)):
            hit = True
        else:
            mm = re.match(r"\s*([A-Za-z_]\w*)\s*=", code)
            if mm and mm.group(1).lower() in want:
                hit = True
            elif section in ("PUB", "PRI") and code[:1] in (" ", "\t") and ASSIGN_LINE.search(code):
                mm = re.match(r"\s*([A-Za-z_]\w*)\b", code)
                if mm and mm.group(1).lower() in want:
                    hit = True
        if hit:
            for fr in stack:
                macros.update(fr)
    # a symbol the file derives with #define/#undef under a condition: the symbols that condition tests decide
    # whether the derived one is set, so they are relevant whenever the derived one is
    changed = True
    while changed:
        changed = False
        for name, conds in defs_in:
            if name in macros and not conds <= macros:
                macros |= conds
                changed = True
    return macros


def file_defines(lines):
    """Symbols #define'd anywhere in the file: derived by the preprocessor pass, not build-line choices."""
    return {m.group(2) for _, c in lines for m in [directive_of(c)] if m and m.group(1) == "define"}


def analyze(text, srcdir=None):
    """('OK'|'MISMATCH'|'UNPARSED', [message lines]) for one suite's source."""
    lines = strip_code(text)
    am = re.search(r'^\s*(\w+)\s*:\s*"isp_rt_utilities"', text, re.M)
    if not am:
        return "UNPARSED", ["no object declared as isp_rt_utilities"]
    alias = am.group(1)
    try:
        rel, derived = relevant_macros(lines), file_defines(lines)
        # the objects the walk follows are built in the same arm, so the symbols guarding what they count are choices too
        for _, _, l2, _, _ in followed_objects(text, srcdir):
            rel |= relevant_macros(l2)
            derived |= file_defines(l2)
        macros = sorted(rel - derived)
        if len(macros) > MAX_MACROS:
            raise Unparsed("%d build symbols guard the counts (%s): over the %d it enumerates" % (len(macros), ", ".join(macros), MAX_MACROS))
    except Unparsed as e:
        return "UNPARSED", [str(e)]
    seen = {}
    results = []        # (defined, findings or Unparsed message)
    for combo in itertools.product((False, True), repeat=len(macros)):
        defined = [m for m, on in zip(macros, combo) if on]
        try:
            fp = hash(tuple(active_lines(lines, defined)))
        except Unparsed as e:
            results.append((defined, [("UNPARSED", str(e))]))
            continue
        if fp in seen:
            seen[fp][0].append(defined)
            continue
        try:
            fnd = verify_build(lines, defined, alias, text, srcdir)
        except Unparsed as e:
            fnd = [("UNPARSED", str(e))]
        except (ValueError, IndexError, RecursionError) as e:
            fnd = [("UNPARSED", "the source has a shape the reader cannot take (%s: %s)" % (type(e).__name__, e))]
        seen[fp] = ([defined], fnd)
        results.append((defined, fnd))
    groups = [(b, f) for b, f in seen.values()]
    nbuild = sum(len(b) for b, _ in groups) or 1
    agg = {}
    for builds, fnd in groups:
        for kind, msg in fnd:
            agg.setdefault((kind, msg), []).extend(builds)
    for defined, fnd in results:
        if fnd and fnd[0][0] == "UNPARSED" and not any(defined in b for b, _ in groups):
            for kind, msg in fnd:
                agg.setdefault((kind, msg), []).append(defined)
    msgs = []
    verdict = "OK"
    for (kind, msg), builds in sorted(agg.items(), key=lambda kv: (kv[0][0] != "MISMATCH", kv[0][1])):
        label = "every build" if len(builds) >= nbuild else "build " + " | ".join("-D " + "+".join(b) if b else "no symbols" for b in builds[:4])
        msgs.append("%s [%s] %s" % (kind, label, msg))
        if kind == "MISMATCH":
            verdict = "MISMATCH"
        elif verdict == "OK":
            verdict = "UNPARSED"
    return verdict, msgs


# --------------------------------------------------------------------------- self-test

HEAD = """\
OBJ
    utils : "isp_rt_utilities"

CON
  EXPECT_TESTS         = %(tests)s
%(consts)s
DAT
                ALIGNL
cardDependentTests LONG %(list)s

PUB go() | suiteCog
    utils.declareSuite(EXPECT_TESTS, EXPECT_FIXED_CHECKS, @cardDependentTests)
%(scores)s
%(listed)s
    suiteCog := cogspin(1, runSuiteBody(), @stack)

PRI runSuiteBody()
    runTests()
    utils.startTest(@"closing")
    utils.setCheckCountPerTest(2)
    utils.evaluateSubValue(1, @"a", 1)
    utils.evaluateSubValue(1, @"b", 1)

PRI runTests()
%(body)s
"""

GOOD_BODY = """\
    utils.startTest(@"one")
    utils.setCheckCountPerTest(3)
    utils.evaluateSubValue(1, @"a", 1)
    utils.startTest(@"two")
    utils.evaluateSingleValue(1, @"b", 1)
    utils.startTest(@"three, card-dependent")
    utils.setCheckCountPerTest(4)
"""


def fixture(**kw):
    d = dict(tests="4", consts="  EXPECT_FIXED_CHECKS  = 5", list="3 + utils.NEEDS_VOLUME, 0",
             scores="    utils.declareScores(1, 0)", listed="    utils.declareListedChecks(3, 4, 4, 0, 0)", body=GOOD_BODY)
    d.update(kw)
    return HEAD % d


def selftest():
    bad = []

    def expect(name, text, want, frag=None):
        got, msgs = analyze(text)
        if got != want or (frag and not any(frag in m for m in msgs)):
            bad.append("%s: wanted %s%s, got %s %s" % (name, want, " with %r" % frag if frag else "", got, msgs))

    expect("good", fixture(), "OK")
    # the card probe: only a suite that declares the driver is held to it
    withsd = lambda t: t.replace('    utils : "isp_rt_utilities"\n', '    utils : "isp_rt_utilities"\n    sd : "micro_sd_fat32_fs"\n')
    probe = '    utils.declareCardProbe(@sd.probeCardIdle)\n'
    first = '    utils.startTest(@"one")\n'
    expect("probe clean", withsd(fixture(body=GOOD_BODY.replace(first, first + probe))), "OK")
    expect("probe missing", withsd(fixture()), "MISMATCH", "probe:")
    expect("probe twice", withsd(fixture(body=GOOD_BODY.replace(first, first + probe + probe))), "MISMATCH", "probe:")
    expect("probe late", withsd(fixture(body=GOOD_BODY.replace('    utils.startTest(@"three, card-dependent")\n', probe + '    utils.startTest(@"three, card-dependent")\n'))), "MISMATCH", "second test")
    expect("probe on a suite with no driver is not asked for", fixture(), "OK")
    expect("fixed sum off by one", fixture(consts="  EXPECT_FIXED_CHECKS  = 6"), "MISMATCH", "fixed checks")
    expect("test count off", fixture(tests="5"), "MISMATCH", "tests:")
    expect("list range excludes the count", fixture(listed="    utils.declareListedChecks(3, 5, 6, 0, 0)"), "MISMATCH", "listed test #3")
    expect("listed asserts wrong", fixture(listed="    utils.declareListedChecks(3, 4, 4, 1, 0)"), "MISMATCH", "asserts")
    expect("scores above the source", fixture(scores="    utils.declareScores(2, 0)"), "MISMATCH", "scores")
    expect("scores missing", fixture(scores=""), "MISMATCH", "declareScores")
    expect("listed test undeclared", fixture(listed=""), "MISMATCH", "no declareListedChecks")
    expect("count is a variable", fixture(body=GOOD_BODY.replace("setCheckCountPerTest(3)", "setCheckCountPerTest(n)")), "UNPARSED", "literal")
    expect("count is a helper's parameter", fixture(body="""\
    utils.startTest(@"one")
    utils.setCheckCountPerTest(3)
    utils.evaluateSubValue(1, @"a", 1)
    utils.startTest(@"two")
    utils.evaluateSingleValue(1, @"b", 1)
    helper(4)
PRI helper(count)
    utils.startTest(@"three, card-dependent")
    utils.setCheckCountPerTest(count)
"""), "OK")
    expect("test under an unbounded loop", fixture(body=GOOD_BODY + "    repeat until done\n        utils.startTest(@\"x\")\n"), "UNPARSED", "no literal bound")
    expect("test under a literal loop", fixture(tests="5", body=GOOD_BODY + "    repeat 1\n        utils.startTest(@\"x\")\n"), "OK")
    expect("test under a literal loop, count wrong", fixture(tests="4", body=GOOD_BODY + "    repeat 1\n        utils.startTest(@\"x\")\n"), "MISMATCH", "tests:")
    expect("constant arithmetic", fixture(consts="  K = 2\n  EXPECT_FIXED_CHECKS  = K + 3"), "OK")
    # a build arm: the user build's declaration is wrong, the other is right
    arm = fixture(consts="#ifdef RT_USER_BUILD\n  EXPECT_FIXED_CHECKS  = 4\n#else\n  EXPECT_FIXED_CHECKS  = 5\n#endif")
    expect("build arm declared wrong", arm, "MISMATCH", "-D RT_USER_BUILD")
    arm2 = fixture(consts="  EXPECT_FIXED_CHECKS  = 5",
                   body=GOOD_BODY.replace('    utils.startTest(@"two")\n', '#ifdef RT_USER_BUILD\n    utils.startTest(@"two")\n#endif\n'))
    expect("test only in one arm", arm2, "MISMATCH", "tests:")
    # branch: one arm runs, the other is a skip that keeps the number
    br = GOOD_BODY.replace('    utils.startTest(@"two")\n    utils.evaluateSingleValue(1, @"b", 1)\n',
                           '    if hasIt\n        utils.startTest(@"two")\n        utils.evaluateSingleValue(1, @"b", 1)\n'
                           '    else\n        utils.skipTest(@"two", @"no", FALSE)\n')
    expect("a skip arm is dropped", fixture(body=br), "OK")
    br2 = br.replace('utils.skipTest(@"two", @"no", FALSE)', 'utils.startTest(@"other")\n        utils.setCheckCountPerTest(2)\n        utils.evaluateSubValue(1, @"a", 1)\n        utils.evaluateSubValue(1, @"a", 1)')
    expect("two real arms", fixture(body=br2), "UNPARSED", "more than one arm")
    expect("an if that only returns is not taken", fixture(body="    ifnot ready\n        return\n" + GOOD_BODY), "OK")
    expect("a test opened in an arm that returns is a failure path", fixture(body="    if x\n        utils.startTest(@\"x\")\n        return\n" + GOOD_BODY), "OK")
    expect("two arms that each open a test", fixture(body=GOOD_BODY.replace('    utils.startTest(@"two")\n', '    if x\n        utils.startTest(@"two")\n    else\n        utils.startTest(@"two b")\n')), "OK")
    expect("a condition that opens a test and a body that opens another", fixture(tests="5", body=GOOD_BODY + "    if opens()\n        utils.startTest(@\"x\")\nPRI opens()\n    utils.startTest(@\"y\")\n"), "UNPARSED", "condition's call")
    expect("a call that answers the same on every path decides the branch", fixture(tests="5", body=GOOD_BODY + "    ifnot opens()\n        utils.startTest(@\"x\")\nPRI opens() : b\n    b := FALSE\n    utils.startTest(@\"y\")\n    utils.recordNotRunFor(utils.NEEDS_VOLUME, @\"r\")\n    b := TRUE\n"), "MISMATCH", "NOT RUN and is not on")
    expect("an #if expression", fixture(consts="#if 1\n  EXPECT_FIXED_CHECKS  = 5\n#endif"), "UNPARSED", "#if")
    expect("assertion in a branch is bounded", fixture(scores="    utils.declareScores(1, 0)",
           body=GOOD_BODY.replace("    utils.evaluateSingleValue(1, @\"b\", 1)\n", "    if c\n        utils.evaluateSingleValue(1, @\"b\", 1)\n")), "UNPARSED", "scores asserts")
    expect("assertion in a branch, declared above its bound", fixture(scores="    utils.declareScores(3, 0)",
           body=GOOD_BODY.replace("    utils.evaluateSingleValue(1, @\"b\", 1)\n", "    if c\n        utils.evaluateSingleValue(1, @\"b\", 1)\n")), "MISMATCH", "scores")
    expect("a skipTest off the list", fixture(body=GOOD_BODY.replace('utils.startTest(@"one")', 'utils.skipTest(@"one", @"r", FALSE)')), "MISMATCH", "skipTest")
    expect("recursion", fixture(body=GOOD_BODY + "    again()\nPRI again()\n    again()\n"), "UNPARSED", "recursively")
    expect("two records", fixture(consts="  EXPECT_FIXED_CHECKS  = 8",
                                  body=GOOD_BODY.replace("    utils.setCheckCountPerTest(3)\n", "    utils.setCheckCountPerTest(3)\n    utils.setCheckRecordCount(2)\n")), "OK")
    # A1: a build arm reached only through an in-file #define of a build-line symbol
    xtest = '#ifdef HAS_X\n    utils.startTest(@"x")\n    utils.setCheckCountPerTest(2)\n    utils.evaluateSubValue(1, @"a", 1)\n    utils.evaluateSubValue(1, @"b", 1)\n#endif\n'
    xcons = ("#ifdef BUILD_X\n#define HAS_X\n#endif\n#ifdef HAS_X\n  N_TESTS = 5\n  FIXED = %d\n#else\n  N_TESTS = 4\n  FIXED = 5\n#endif\n"
             "  EXPECT_FIXED_CHECKS  = FIXED")
    expect("derived #define arm, declared right", fixture(tests="N_TESTS", consts=xcons % 7, body=GOOD_BODY + xtest), "OK")
    expect("derived #define arm, declared wrong", fixture(tests="N_TESTS", consts=xcons % 8, body=GOOD_BODY + xtest), "MISMATCH", "BUILD_X")
    # A2: once-only idioms are not unrolled into a test the run opens once
    once = GOOD_BODY + ('    repeat 3\n        ifnot bOnce\n            bOnce := TRUE\n            utils.startTest(@"once")\n'
                        '            utils.setCheckCountPerTest(1)\n            utils.evaluateSubValue(1, @"a", 1)\n')
    expect("a test under ifnot flag that sets the flag, in a loop", fixture(tests="5", consts="  EXPECT_FIXED_CHECKS  = 6", body=once), "OK")
    expect("the same, declared as three tests", fixture(tests="7", consts="  EXPECT_FIXED_CHECKS  = 8", body=once), "MISMATCH", "tests:")
    helper = ('    runOnce()\n    if bAny\n        ifnot bRan\n            runOnce()\nPRI runOnce()\n    bRan := TRUE\n'
              '    utils.startTest(@"once")\n    utils.setCheckCountPerTest(1)\n    utils.evaluateSubValue(1, @"a", 1)\n')
    expect("a call guarded by a flag its first call set", fixture(tests="5", consts="  EXPECT_FIXED_CHECKS  = 6", body=GOOD_BODY + helper), "OK")
    expect("a callee's own variable is not the caller's", fixture(tests="6", consts="  EXPECT_FIXED_CHECKS  = 7", body=GOOD_BODY +
           "    runOnce()\n    ifnot bRan\n        runOnce()\nPRI runOnce() | bRan\n    bRan := TRUE\n    utils.startTest(@\"once\")\n"
           "    utils.setCheckCountPerTest(1)\n    utils.evaluateSubValue(1, @\"a\", 1)\n"), "OK")
    recover = ('    if bStarted == 0 OR bDone == 0\n        recover()\nPRI recover()\n    utils.startTest(@"clean-up")\n'
               '    utils.setCheckCountPerTest(2)\n    utils.evaluateSubValue(1, @"a", 1)\n')
    expect("a failure-only branch that does not return is not skipped on a guess", fixture(body=GOOD_BODY + recover), "UNPARSED", "asks whether something failed")
    expect("a branch on a condition that is not a failure test is still taken", fixture(tests="5", consts="  EXPECT_FIXED_CHECKS  = 7",
           body=GOOD_BODY + recover.replace("bStarted == 0 OR bDone == 0", "bStarted > 1")), "OK")
    # evaluate() reads comparisons and ?: over literals and constants, and says UNPARSED for the rest
    expect("?: over a constant", fixture(consts="  K = 2\n  EXPECT_FIXED_CHECKS  = (K == 2) ? 5 : 9"), "OK")
    expect("?: takes the other branch", fixture(consts="  K = 2\n  EXPECT_FIXED_CHECKS  = (K <> 2) ? 5 : 9"), "MISMATCH", "fixed checks")
    expect("a literal that is not a number", fixture(consts="  EXPECT_FIXED_CHECKS  = $"), "UNPARSED")
    expect("a quaternary literal that is not a number", fixture(consts="  EXPECT_FIXED_CHECKS  = %%9"), "UNPARSED")
    expect("a quaternary literal", fixture(consts="  EXPECT_FIXED_CHECKS  = %%11"), "OK")
    # A3: a listed test that records NOT RUN on only some paths still declares what it makes
    part = GOOD_BODY + "    if hasMore\n        utils.recordNotRunFor(utils.NEEDS_VOLUME, @\"r\")\n"
    expect("listed test, NOT RUN on one path, undeclared", fixture(listed="", body=part), "MISMATCH", "every path")
    # A4: a second, different declaration is not ignored
    expect("two different declareScores", fixture(scores="    utils.declareScores(1, 0)\n    utils.declareScores(2, 0)"), "UNPARSED", "declareScores() is called with different")
    expect("two different declareListedChecks", fixture(listed="    utils.declareListedChecks(3, 4, 4, 0, 0)\n    utils.declareListedChecks(3, 4, 5, 0, 0)"),
           "UNPARSED", "declareListedChecks() is called with different")
    # A6: the runtime counts a result scored before any test as a surplus record, which fails the run
    expect("a score before any test", fixture(body="    utils.evaluateSingleValue(1, @\"early\", 1)\n" + GOOD_BODY), "MISMATCH", "before any test")
    # a condition that asks whether something failed or found nothing can as well be the success path
    for what, cond in (("a status of 0", "status == 0"), ("a count of 0", "nFound == 0"), ("a negated flag", "NOT bHasLabel")):
        expect("an arm under %s that opens a test is not skipped" % what,
               fixture(body=GOOD_BODY + "    if %s\n        utils.startTest(@\"x\")\n        utils.setCheckCountPerTest(1)\n" % cond),
               "UNPARSED", "asks whether something failed")
    # a variable changed by ++, --, ~, ~~ or a compound assignment is not a flag the walk knows
    for what, mut in (("++", "nTimes++"), ("--", "nTimes--"), ("~", "nTimes~"), ("a compound assignment", "nTimes += 1")):
        expect("a flag changed by %s is not known" % what,
               fixture(body=GOOD_BODY + "    nTimes := 0\n    repeat 3\n        if nTimes == 0\n            utils.startTest(@\"x\")\n"
                       "            utils.setCheckCountPerTest(1)\n        %s\n" % mut), "UNPARSED", "changed by")
    expect("a once-flag set by ~~ is not known", fixture(body=GOOD_BODY + "    repeat 3\n        ifnot bOnce\n            bOnce~~\n"
                                                         "            utils.startTest(@\"x\")\n            utils.setCheckCountPerTest(1)\n"), "UNPARSED", "changed by")
    # a build symbol that guards only a constant, or a flag, that a condition reads
    expect("a constant guarded by a symbol, read by an if",
           fixture(consts="  EXPECT_FIXED_CHECKS  = 5\n#ifdef ZZ_BIG\n  K_N = 2\n#else\n  K_N = 0\n#endif",
                   body=GOOD_BODY + "    if K_N > 1\n        utils.startTest(@\"x\")\n"), "MISMATCH", "-D ZZ_BIG")
    expect("a flag set under a symbol, read by an if",
           fixture(body=GOOD_BODY + "#ifdef ZZ_FAST\n    bFast := TRUE\n#else\n    bFast := FALSE\n#endif\n    if bFast\n        utils.startTest(@\"x\")\n"),
           "MISMATCH", "-D ZZ_FAST")
    # one call is one call: `f() OR g()` is not f's answer
    orcall = "    if neverTrue() OR hasMore()\n        utils.startTest(@\"x\")\nPRI neverTrue() : b\n    b := FALSE\nPRI hasMore() : b\n    b := TRUE\n"
    expect("an OR of two calls is not the first call's answer", fixture(body=GOOD_BODY + orcall), "MISMATCH", "tests:")
    expect("one call that answers one constant decides the branch", fixture(body=GOOD_BODY + orcall.replace("neverTrue() OR hasMore()", "neverTrue()")), "OK")
    # quit, next and a return of the loop's own level in a loop that opens a test
    for what, ctl in (("quit", "quit"), ("next", "next"), ("return", "return")):
        expect("a %s in an unrolled loop that opens a test" % what,
               fixture(body=GOOD_BODY + "    repeat 3\n        utils.startTest(@\"x\")\n        utils.setCheckCountPerTest(1)\n        %s\n" % ctl),
               "UNPARSED", "decided by its bound" if ctl != "return" else "holds a return")
    # keywords and section words are not case-sensitive, and a call that resolves to nothing is not followed on a guess
    expect("a method declared with lower-case pri", fixture(body=GOOD_BODY + "    helperLow()\npri helperLow()\n    utils.startTest(@\"x\")\n"), "MISMATCH", "tests:")
    expect("an IF in capitals", fixture(body=GOOD_BODY + "    IF x\n        utils.startTest(@\"x\")\n"), "MISMATCH", "tests:")
    expect("a call that resolves to nothing", fixture(body=GOOD_BODY + "    mystery()\n"), "UNPARSED", "mystery()")
    expect("a Spin2 built-in is not a call to follow", fixture(body=GOOD_BODY + "    waitms(1)\n"), "OK")
    # a loop with no test in it is not unrolled into a list
    expect("a huge loop with no test in it", fixture(scores="    utils.declareScores(1, 0)", body=GOOD_BODY + "    repeat 60_000_000\n        nSpin++\n"), "OK")
    # an argument that cannot be read is reported and the rest are still checked
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        with tempfile.TemporaryDirectory() as td:
            good = os.path.join(td, "SD_RT_good_tests.spin2")
            with open(good, "w", encoding="utf-8") as fh:
                fh.write(fixture())
            got_n, got_bad = run_files([os.path.join(td, "missing.spin2"), td, good])
    if got_bad != 2 or got_n["OK"] != 1:
        bad.append("an unreadable argument must be reported and the next one still checked (not read %d, OK %d)" % (got_bad, got_n["OK"]))
    # A5: arguments
    if parse_args(["--bogus"])[3] is None or parse_args(["--strict", "a.spin2"])[3] is not None:
        bad.append("arguments: an unknown option must be a usage error and --strict must not be")
    return bad


# --------------------------------------------------------------------------- main

USAGE = ("usage: check_declared_counts.py [--strict] [FILE...]   self-test, then the suites\n"
         "       check_declared_counts.py --selftest            self-test only\n")


def parse_args(argv):
    """(strict, only_self, files, error): an option that is not --strict or --selftest is an error, not a file."""
    unknown = [a for a in argv if a.startswith("-") and a not in ("--strict", "--selftest")]
    if unknown:
        return False, False, [], "unknown option %s" % " ".join(unknown)
    return "--strict" in argv, "--selftest" in argv, [a for a in argv if not a.startswith("-")], None


def default_files():
    here = os.path.dirname(os.path.abspath(__file__))
    return sorted(glob.glob(os.path.join(here, "..", "src", "regression-tests", "SD_RT_*_tests.spin2")))


def main(argv):
    strict, only_self, files, err = parse_args(argv)
    if err:
        sys.stderr.write("usage error: %s\n%s" % (err, USAGE))
        return 2
    bad = selftest()
    if bad:
        for b in bad:
            sys.stderr.write("SELFTEST: " + b + "\n")
        sys.stderr.write("VERDICT: NO VERDICT -- the self-test failed, so this check cannot be trusted to fail.\n")
        return 2
    print("self-test: good suite, off-by-one fixed sum, test count, list range, listed asserts, scores, missing "
          "declarations, build arm (also one reached through an in-file #define), unbounded and literal loops, branch "
          "arms, early-outs, once-only flags, changed flags, failure-only branches, quit and next in loops, one call "
          "against two, symbol-guarded constants and flags, case, unresolved calls, ?: and comparisons, conflicting "
          "declarations, an unreadable argument and recursion each read right")
    if only_self:
        return 0
    if not files:
        files = default_files()
    if not files:
        sys.stderr.write("usage error: no suite found to check (no SD_RT_*_tests.spin2 under src/regression-tests)\n%s" % USAGE)
        return 2
    n, unreadable = run_files(files)
    print()
    print("SUMMARY: %d suites: %d OK, %d MISMATCH, %d UNPARSED, %d NOT READ" % (len(files), n["OK"], n["MISMATCH"], n["UNPARSED"], unreadable))
    if n["MISMATCH"]:
        print("VERDICT: %d suite(s) declare counts their tests do not make." % n["MISMATCH"])
        return 1
    if unreadable:
        print("VERDICT: NO VERDICT for %d argument(s) that could not be read." % unreadable)
        return 2
    if strict and n["UNPARSED"]:
        print("VERDICT: --strict: %d suite(s) could not be read with certainty." % n["UNPARSED"])
        return 1
    print("VERDICT: no suite declares a count its tests contradict (%d could not be read with certainty)." % n["UNPARSED"])
    return 0


def run_files(files):
    """Analyze each file and print its verdict; an argument that cannot be read is reported and the rest are still
    checked. Returns ({'OK'|'MISMATCH'|'UNPARSED': count}, the number of arguments not read)."""
    n = {"OK": 0, "MISMATCH": 0, "UNPARSED": 0}
    unreadable = 0
    print()
    for f in files:
        name = os.path.basename(f)
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            verdict, msgs = analyze(text, os.path.dirname(os.path.abspath(f)))
        except OSError as e:
            sys.stderr.write("cannot read %s: %s\n" % (f, e))
            print("%-9s %s" % ("NOT READ", name))
            unreadable += 1
            continue
        n[verdict] += 1
        print("%-9s %s" % (verdict, name))
        for m in msgs:
            print("            " + m)
    return n, unreadable


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
