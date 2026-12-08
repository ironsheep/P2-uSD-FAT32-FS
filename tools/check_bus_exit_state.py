#!/usr/bin/env python3
"""check_bus_exit_state.py -- C4 of the bus rework: every method that touches the wire says how it leaves it.

WHY THIS EXISTS.  A method that puts bytes on the wire and returns with CS low, or with CS high and no byte clocked,
leaves the card selected or still driving the line under whatever runs next: the next command's frame is then read
as data or as a reply. Every wire method therefore has a class in the table below (C4_TABLE), and the class is a rule
the method's own text is held to:
  ends   every textual exit (each `return`, and the fall-through end) is preceded on its block path by a call that
         leaves CS high with a byte clocked: endTransaction(), endTransactionClocked(), endCard(), sampleLine(), a
         call of another method classified ends, or a cmd(CMDn, ...) / cmdWithCRC(CMDn, ...) whose command ends its own
         transaction (every command but CMD17, CMD18, CMD24, CMD25, CMD38 and CMD55: cmdWithCRC() raises CS and
         clocks a byte after the reply of the others). An assignment to card_state, or a raiseState() call, is NOT
         an end and does not satisfy the rule.
  inner  a step inside a transaction: it leaves CS low or as its caller left it. Every caller found in the driver
         (a caller that touches no wire itself is followed to its own callers) must be classified ends, inner or
         gate; a caller outside the table is a hit.
  gate   not held to the exit rule: sampleLine and the three primitives whose own body is the end (endTransaction,
         endTransactionClocked, recoverToIdle).
A wire method is any PRI/PUB that calls sp_transfer*, sp_read_ff, sp_poll_ff, frameStart(, cmd(, cmdWithCRC(, or holds
a streamer xinit. A wire method that is not in the table fails as UNCLASSIFIED; a table entry for a method that does
not exist, or that touches no wire (and is not one of the non-wire ends in C4_WRAPPERS), fails as STALE.

HOW THE PATH IS READ.  By indentation, not by control flow. An exit is preceded by an end when, walking up from it, a
line in its own block or in an enclosing block's chain (the header line included) calls one. The sibling branches of
an if/elseif/else and the bodies of loops do not dominate what follows them, with three credits: the fall-through of
an if-chain whose every branch (else included) ends; a branch that touches no wire at all (no wire call, no
pinl(cs), no call of a wire method), which leaves CS as the caller had it; and a `repeat` whose body calls an end,
which is read as ending (its `quit`s leave an iteration that ran the end; the failure sites inside the data-phase
methods are held by check_bus_recover_sites.sh (b)). An exit before the method's first touch of the wire (a gate
check at the top) is not held to the rule. A method with no code lines is UNPARSED and fails, never passes quietly.
C4_EXTRA_ENDS names, per method, a statement that is an end for that method with its reason.

WHAT IT IGNORES: ' comments, '' doc lines, { } and {{ }} block comments, the text of string literals, DEBUG
statements and preprocessor lines (check_bus_lib.py reads the source; both branches of an #ifdef are read).

Usage: python3 -I check_bus_exit_state.py [file]   (default: the driver)
       python3 -I check_bus_exit_state.py --selftest
Exit: 0 clean | 1 a hit | 2 usage, or a failed self-test.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_bus_lib as lib  # noqa: E402

WIRE = re.compile(r"(?<![A-Za-z0-9_.])(sp_transfer\w*|sp_read_ff|sp_poll_ff|frameStart|cmd|cmdWithCRC)[ \t]*\(|"
                  r"(?<![A-Za-z0-9_])xinit(?![A-Za-z0-9_])", re.I)
BASE_ENDS = ("endTransaction", "endTransactionClocked", "endCard", "sampleLine")
PINL_CS = re.compile(r"(?<![A-Za-z0-9_.])pinl[ \t]*\([ \t]*cs[ \t]*\)", re.I)
CMD_CALL = re.compile(r"(?<![A-Za-z0-9_.])(?:cmd|cmdWithCRC)[ \t]*\([ \t]*([A-Za-z0-9_]+)", re.I)
STAYS_LOW_OPS = ("CMD17", "CMD18", "CMD24", "CMD25", "CMD38", "CMD55")
R1_NONE = re.compile(r"(?<![A-Za-z0-9_])cmd_r1_ms[ \t]*<[ \t]*0\b", re.I)

# method (lowercase) -> (class, reason).  Filled by the classification below.
C4_TABLE = {}
# non-wire methods that end the card (they call an end and nothing else): held to the `ends` rule, may be called as ends
C4_WRAPPERS = {}
# method (lowercase) -> [(regex, reason)]: a statement that is an end for that method
C4_EXTRA_ENDS = {}


def _t(cls, names, reason):
    for n in names.split():
        C4_TABLE[n.lower()] = (cls, reason)


_t("ends", "endCard", "the end of every phase: CS high, one byte clocked on every path")
_t("ends", "readSectorOnce readSectorsOnce writeSectorOnce writeSectorsOnce fetchDataRegisterOnce readSectorSlow",
   "a data transaction: it owns its CS-low span and ends it on every path")
_t("ends", "sendCmd13Transaction", "the CMD13 transaction: ended on every path that sends")
_t("ends", "recoverCard", "the recovery: every path ends its own transactions")
_t("ends", "do_debug_raw_command do_debug_raw_frame do_erase_block do_probe_idle do_set_cmd_crc do_release_card",
   "a worker-side command or probe that owns its transaction")
_t("ends", "initCardReset initCardStartup initCardIdentify initBusyWait probeCmd23 probeCommandCrc "
           "cmdCrcControlAccepted probeDataCrc probeSpiCeiling readR3R7",
   "an init step or probe that owns its transaction")
_t("gate", "sampleLine", "the line sample: it clocks a byte selected and ends it")
_t("gate", "endTransaction endTransactionClocked recoverToIdle",
   "the primitive whose own body is the end (CS high, then the clocks)")
_t("inner", "cmd cmdWithCRC sendAppCmdPrefix sendStopTransmission stopWriteAfterError drainWriteBlock",
   "a step inside a transaction: it leaves CS low for its caller, which owns the end")
_t("inner", "waitBusyLine waitIfHeld waitDataResponse waitDataToken sendStartToken sendTokenGap frameStart sp_transfer",
   "a wire primitive or wait: its caller owns CS")
C4_WRAPPERS.update({"endabandonedread": "calls endCard on its one path", "endtokenlessread": "ends on every path through endTransaction or endAbandonedRead"})
C4_EXTRA_ENDS["readr3r7"] = [(r"(?<![A-Za-z0-9_.])cmd[ \t]*\([ \t]*op\b",
                              "its callers pass CMD8 or CMD58, and cmdWithCRC() ends the transaction after the tail of both")]
C4_EXTRA_ENDS["sendcmd13transaction"] = [(r"sp_read_ff[ \t]*\([ \t]*0[ \t]*,[ \t]*2[ \t]*\)",
                                          "the two clocks with CS high before the frame: a return after them leaves CS high with bytes clocked")]
C4_EXTRA_ENDS["initcardreset"] = [(r"repeat[ \t]+INIT_DUMMY_BYTES\b",
                                   "the start-up clocks: CS is high and INIT_DUMMY_BYTES bytes are clocked, which is its end")]
C4_EXTRA_ENDS["initcardidentify"] = [(r"repeat[ \t]+POST_INIT_DUMMY_REPS\b",
                                      "CS high and POST_INIT_DUMMY_REPS bytes clocked at the new rate, which is its end")]
C4_EXTRA_ENDS["do_release_card"] = [(r"repeat[ \t]+RELEASE_CLOCK_BYTES\b",
                                     "the hand-back's last step raises CS and clocks RELEASE_CLOCK_BYTES bytes, which is its end")]


class Ctx(object):
    def __init__(self, ends, extras, touch):
        self.ends = set(n.lower() for n in ends)
        self.extras = extras
        self.touch = set(n.lower() for n in touch)


def first_word(text):
    m = re.match(r"([A-Za-z_]+)", text)
    return m.group(1).lower() if m else ""


def has_end(text, ctx):
    if any(lib.has_call(text, n) for n in ctx.ends):
        return True
    for m in CMD_CALL.finditer(text):
        if m.group(1).upper() not in STAYS_LOW_OPS and re.match(r"^A?CMD[0-9A-Z_]*$|^[0-9]+$", m.group(1), re.I):
            return True
    if first_word(text) in ("if", "ifnot", "elseif", "elseifnot") and R1_NONE.search(text):
        return True                                     # no R1: cmdWithCRC() has already ended the transaction
    return any(re.search(p, text, re.I) for p, _ in ctx.extras)


def touches(text, ctx):
    return bool(WIRE.search(text) or PINL_CS.search(text) or any(lib.has_call(text, n) for n in ctx.touch))


def exit_ok(code, i, ctx):
    """The return at code[i] is preceded on its block path by an end."""
    t = code[i].indent
    k = i - 1
    while k >= 0:
        c = code[k]
        if c.indent == t:
            if has_end(c.text, ctx):
                return True
        elif c.indent < t:
            t = c.indent
            if has_end(c.text, ctx):
                return True
        k -= 1
    return False


def statements(code, lo, hi):
    base = code[lo].indent
    out = []
    i = lo
    while i < hi:
        j = i + 1
        while j < hi and code[j].indent > base:
            j += 1
        out.append((i, j))
        i = j
    return out


def fall_ok(code, lo, hi, ended, ctx):
    """Falling out of the end of the block code[lo:hi] leaves CS high with a byte clocked (or the block never touched it)."""
    if lo >= hi:
        return True
    if not any(touches(code[k].text, ctx) for k in range(lo, hi)):
        return True                                     # a block that touches no wire leaves CS as its caller had it
    groups = []
    for (s, e) in statements(code, lo, hi):
        if first_word(code[s].text) in ("elseif", "elseifnot", "else") and groups:
            groups[-1].append((s, e))
        else:
            groups.append([(s, e)])
    for gi, g in enumerate(groups):
        last = gi == len(groups) - 1
        s0, e0 = g[0]
        head = first_word(code[s0].text)
        if head == "return":
            return True                                 # not reached: the return is judged as an exit
        if head in ("if", "ifnot"):
            cond_end = has_end(code[s0].text, ctx)
            has_else = any(first_word(code[s].text) == "else" for (s, e) in g)
            branches = [fall_ok(code, s + 1, e, ended or has_end(code[s].text, ctx), ctx) for (s, e) in g]
            # the path where no branch runs leaves CS as the lines above left it: fine when none of them touched the
            # wire without ending it
            clean = not any(touches(code[k].text, ctx) and not has_end(code[k].text, ctx) for k in range(lo, s0 + 1))
            if last:
                return all(branches) and (has_else or ended or cond_end or clean)
            if cond_end or (all(branches) and (has_else or clean)):
                ended = True
            continue
        if head == "case":
            arms = statements(code, s0 + 1, e0) if s0 + 1 < e0 else []
            other = False
            oks = []
            for (a, b) in arms:
                if re.match(r"^other[ \t]*:", code[a].text, re.I):
                    other = True
                inline = re.match(r"^[^:]*:[ \t]*\S", code[a].text)
                oks.append(has_end(code[a].text, ctx) if inline else fall_ok(code, a + 1, b, ended, ctx))
            if last:
                return all(oks) and (other or ended)
            if arms and all(oks) and other:
                ended = True
            continue
        if head == "repeat":
            if any(has_end(code[k].text, ctx) for k in range(s0, e0)):
                ended = True
        elif has_end(code[s0].text, ctx):
            ended = True
        if last:
            return ended
    return ended


def callers_ok(name, methods, table, wire, depth=0, seen=None):
    """Callers (following non-wire pass-throughs) of `name` that are not classified ends, inner or gate: [(line, method)]."""
    seen = set() if seen is None else seen
    bad = []
    for o in methods:
        if o.key == name.lower() or (o.key, name) in seen:
            continue
        for l in o.lines:
            if not lib.has_call(l.text, name):
                continue
            if o.key in table or o.key in C4_WRAPPERS:
                if o.key in table and table[o.key][0] not in ("ends", "inner", "gate"):
                    bad.append((l.ln, o.name))
            elif o.key in wire:
                bad.append((l.ln, o.name))              # a wire method outside the table: reported as UNCLASSIFIED too
            elif depth < 8:
                seen.add((o.key, name))
                bad.extend(callers_ok(o.name, methods, table, wire, depth + 1, seen))   # a pass-through: its callers decide
            break
    return bad


def scan(text, label, table=None, wrappers=None, extras=None):
    table = C4_TABLE if table is None else table
    wrappers = C4_WRAPPERS if wrappers is None else wrappers
    extras = C4_EXTRA_ENDS if extras is None else extras
    methods, _ = lib.load(text)
    byname = dict((m.key, m) for m in methods)
    hits = []
    wire = {}
    for m in methods:
        if any(WIRE.search(l.text) for l in m.lines):
            wire[m.key] = m
    for k in sorted(wire):
        if k not in table:
            hits.append("%s:%d %s: UNCLASSIFIED wire method: add it to C4_TABLE as ends, inner or gate" %
                        (label, wire[k].ln, wire[k].name))
    for k in sorted(table):
        if k not in wire:
            hits.append("%s: stale table entry %s: no such method touches the wire" % (label, k))
    for k in sorted(wrappers):
        if k not in byname:
            hits.append("%s: stale wrapper entry %s: no such method" % (label, k))
    ends_names = list(BASE_ENDS) + [n for n, v in table.items() if v[0] == "ends"] + list(wrappers)
    touch_names = list(wire)
    subjects = [(k, wire[k], table[k][0]) for k in sorted(wire) if k in table]
    subjects += [(k, byname[k], "ends") for k in sorted(wrappers) if k in byname]
    for k, m, cls in subjects:
        if cls not in ("ends", "inner", "gate"):
            hits.append("%s:%d %s: unknown class %r" % (label, m.ln, m.name, cls))
            continue
        if not m.lines:
            hits.append("%s:%d %s: UNPARSED (no code lines)" % (label, m.ln, m.name))
            continue
        if cls == "inner":
            for ln, who in callers_ok(m.name, methods, table, wire):
                hits.append("%s:%d %s: inner method %s is called here, and %s is not classified ends, inner or gate" %
                            (label, ln, who, m.name, who))
        if cls != "ends":
            continue
        ctx = Ctx(ends_names, [(re.compile(p).pattern, r) for p, r in extras.get(k, [])], touch_names)
        code = m.lines
        start = len(code)
        for i, l in enumerate(code):
            if touches(l.text, ctx):
                start = i
                break
        for i, l in enumerate(code):
            if first_word(l.text) != "return" or i < start:
                continue
            if not exit_ok(code, i, ctx):
                hits.append("%s:%d %s: this return is not preceded on its path by an end "
                            "(endTransaction*, endCard, sampleLine or an ends method)" % (label, l.ln, m.name))
        if first_word(code[-1].text) != "return" and not fall_ok(code, 0, len(code), False, ctx):
            hits.append("%s:%d %s: the fall-through end is not preceded on every path by an end" %
                        (label, code[-1].ln, m.name))
    return hits


def selftest():
    def T(src, tbl, wr=None, ex=None):
        return scan(src, "x", tbl, wr or {}, ex or {})
    ends = {"f": ("ends", "r")}
    cases = [
        ("a clean ends method", False,
         T("PRI f()\n  sp_transfer_8($FF)\n  endTransaction()\n", ends)),
        ("a return before the end", True,
         T("PRI f() : s\n  sp_transfer_8($FF)\n  if x\n    return 1\n  endTransaction()\n", ends)),
        ("a return after an end in its own block", False,
         T("PRI f() : s\n  sp_transfer_8($FF)\n  if x\n    endTransaction()\n    return 1\n  endTransaction()\n", ends)),
        ("a return after an end in an enclosing block", False,
         T("PRI f() : s\n  sp_transfer_8($FF)\n  endTransaction()\n  if x\n    return 1\n  endTransaction()\n", ends)),
        ("an end in a sibling branch does not dominate the return", True,
         T("PRI f() : s\n  sp_transfer_8($FF)\n  if x\n    endTransaction()\n  else\n    return 1\n  endTransaction()\n", ends)),
        ("the fall-through with no end", True,
         T("PRI f()\n  sp_transfer_8($FF)\n  card_state := 2\n", ends)),
        ("raiseState is not an end", True,
         T("PRI f()\n  sp_transfer_8($FF)\n  raiseState(CST_UNCONFIRMED, 1)\n", ends)),
        ("a return before the first wire call (a gate check at the top)", False,
         T("PRI f() : s\n  if gateClosed()\n    return 1\n  sp_transfer_8($FF)\n  endTransaction()\n", ends)),
        ("a fall-through where every branch ends", False,
         T("PRI f()\n  sp_transfer_8($FF)\n  if a\n    endTransaction()\n  elseif b\n    endCard(1)\n  else\n    sampleLine()\n", ends)),
        ("a fall-through where one branch does not", True,
         T("PRI f()\n  sp_transfer_8($FF)\n  if a\n    endTransaction()\n  else\n    sp_transfer_8($FF)\n", ends)),
        ("a branch that touches no wire is not held to the rule", False,
         T("PRI f()\n  sp_transfer_8($FF)\n  endTransaction()\n  if a\n    x := 1\n  else\n    sp_transfer_8($FF)\n    endTransaction()\n", ends)),
        ("an if with no else and no earlier end", True,
         T("PRI f()\n  sp_transfer_8($FF)\n  if a\n    endTransaction()\n", ends)),
        ("a call of another ends method is an end", False,
         T("PRI f()\n  sp_transfer_8($FF)\n  g()\nPRI g()\n  sp_transfer_8($FF)\n  endTransaction()\n",
           {"f": ("ends", "r"), "g": ("ends", "r")})),
        ("an unclassified wire method", True,
         T("PRI h()\n  sp_transfer_8($FF)\n", {})),
        ("a stale table entry", True,
         T("PRI h()\n  x := 1\n", {"h": ("ends", "r")})),
        ("an inner method called only by ends methods", False,
         T("PRI f()\n  sp_transfer_8($FF)\n  i()\n  endTransaction()\nPRI i()\n  sp_transfer_8($FF)\n",
           {"f": ("ends", "r"), "i": ("inner", "r")})),
        ("an inner method called by a method outside the table", True,
         T("PRI f()\n  sp_transfer_8($FF)\n  i()\nPRI i()\n  sp_transfer_8($FF)\n",
           {"i": ("inner", "r")})),
        ("an inner method called through a pass-through of an ends method", False,
         T("PRI f()\n  sp_transfer_8($FF)\n  w()\n  endTransaction()\nPRI w()\n  i()\nPRI i()\n  sp_transfer_8($FF)\n",
           {"f": ("ends", "r"), "i": ("inner", "r")})),
        ("a gate method is not held to the exit rule", False,
         T("PRI cardGate(c)\n  sp_transfer_8($FF)\n  return 1\n", {"cardgate": ("gate", "r")})),
        ("a comment, a string and a DEBUG are not wire calls", False,
         T("PRI f()\n  ' sp_transfer_8($FF)\n  s := @\"cmd(1)\"\n  DEBUG(\"sp_read_ff\")\n", {})),
        ("a case whose every arm ends and has an other", False,
         T("PRI f()\n  sp_transfer_8($FF)\n  case c\n    1:\n      endTransaction()\n    other:\n      endTransaction()\n", ends)),
        ("a case with no other and no earlier end", True,
         T("PRI f()\n  sp_transfer_8($FF)\n  case c\n    1:\n      endTransaction()\n", ends)),
        ("an if with no else, nothing touched above it, every branch ending, then plain statements", False,
         T("PRI f()\n  x := 1\n  if a\n    sp_transfer_8($FF)\n    endTransaction()\n  y := 2\n", ends)),
        ("the same, but a wire touch above the if left CS low", True,
         T("PRI f()\n  sp_transfer_8($FF)\n  if a\n    sp_transfer_8($FF)\n    endTransaction()\n  y := 2\n", ends)),
        ("a branch under cmd_r1_ms < 0 is an end (cmdWithCRC ended it)", False,
         T("PRI f() : r\n  r := cmd(CMD17, 0)\n  if cmd_r1_ms < 0\n    return 1\n  endTransaction()\n", ends)),
        ("cmd_r1_ms < 0 inside an assignment is not an end", True,
         T("PRI f() : r\n  r := cmd(CMD17, 0)\n  x := (cmd_r1_ms < 0) ? 1 : 2\n  return x\n", ends)),
        ("a repeat whose body ends", False,
         T("PRI f()\n  repeat 3\n    cmd(CMD0, 0)\n    sp_transfer_8($FF)\n    endTransaction()\n    quit\n", ends)),
        ("a repeat whose body never ends", True,
         T("PRI f()\n  repeat 3\n    sp_transfer_8($FF)\n    quit\n", ends)),
        ("cmd(CMD59) ends its own transaction", False,
         T("PRI f()\n  cmd(CMD59, 1)\n", ends)),
        ("cmd(CMD17) leaves CS low", True,
         T("PRI f()\n  cmd(CMD17, 1)\n", ends)),
        ("cmd(CMD55) leaves CS low", True,
         T("PRI f()\n  cmd(CMD55, 0)\n", ends)),
        ("an extra end named for a method", False,
         T("PRI f()\n  sp_transfer_8($FF)\n  repeat 4\n    sp_read_ff(0, 2)\n", ends, None,
           {"f": [(r"repeat[ \t]+4", "r")]})),
        ("a wrapper that ends", False,
         T("PRI w(a)\n  endCard(a)\n", {}, {"w": "r"})),
        ("a wrapper that does not end", True,
         T("PRI w(a)\n  x := a\n  sp_transfer_8(1)\n", {}, {"w": "r"})),
        ("a stale wrapper entry", True,
         T("PRI h()\n  x := 1\n", {}, {"w": "r"})),
    ]
    return lib.run_cases("check_bus_exit_state", cases)


def main(argv):
    rest = argv[1:]
    if rest[:1] == ["--selftest"]:
        return selftest()
    if len(rest) > 1 or (rest and rest[0].startswith("-")):
        sys.stderr.write("usage: check_bus_exit_state.py [file] | --selftest\n")
        return 2
    target = rest[0] if rest else lib.DRIVER
    if not os.path.isfile(target):
        print("check_bus_exit_state: file not found: %s" % target)
        return 1
    with open(target, encoding="utf-8", errors="replace") as f:
        text = f.read()
    hits = scan(text, lib.DRIVER_LABEL if not rest else target)
    if hits:
        for h in hits:
            print("  " + h)
        print("check_bus_exit_state: FAIL -- %d hit(s)" % len(hits))
        return 1
    print("check_bus_exit_state: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
