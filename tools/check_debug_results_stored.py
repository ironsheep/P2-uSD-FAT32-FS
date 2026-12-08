#!/usr/bin/env python3
"""check_debug_results_stored.py -- C5 of the bus rework: a card result that DEBUG prints is a result the driver kept.

WHY THIS EXISTS.  A value that appears only in a DEBUG line exists only in a build that compiles that channel in, and
nothing a test or a caller can read afterwards. A card's reply or a step's status that the driver decides something
on, and shows only in a debug line, cannot be checked by the suites that run in the shipping build, and a reader of
the log sees a value the code never stored. So where a wire method (or the worker's dispatcher, which prints card
results without touching the wire) prints one of the result variables
  resp  r1  status  cmd_status  busy_status  stop_status  rw_status  post_status  crc_status  release_status
the same method must also assign that variable's value to a DAT field (a name declared under DAT: it outlives the
call and is readable by a getter or a test), or return it (the variable is the method's return variable, or a `return`
names it).

WHAT IT CHECKS: every DEBUG statement in every method that touches the wire (the same set check_bus_exit_state.py
classifies: a call of sp_transfer*, sp_read_ff, sp_poll_ff, frameStart(, cmd(, cmdWithCRC(, a streamer xinit) and in
fs_worker. A variable counts as printed when it appears as a bare name in the statement's arguments (a name followed
by `(`, a member after `.` and the text of strings do not count).

WHAT IT EXEMPTS, by method name and variable name, each with its reason (C5_EXEMPT below); an exemption that matches
no printed variable fails as STALE.

WHAT IT IGNORES: ' comments, '' doc lines, { } and {{ }} block comments, the text of string literals, and
preprocessor lines (check_bus_lib.py reads the source; both branches of an #ifdef are read). DEBUG statements are
what this checker reads, not what it skips.

Known limit: a text checker; "assigns to a DAT field" is an assignment whose target is a DAT name and whose right-hand
side names the variable, in the same method.
Usage: python3 -I check_debug_results_stored.py [file]   (default: the driver)
       python3 -I check_debug_results_stored.py --selftest
Exit: 0 clean | 1 a hit | 2 usage, or a failed self-test.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_bus_lib as lib  # noqa: E402
import check_bus_exit_state as c4  # noqa: E402

RESULT_VARS = ("resp", "r1", "status", "cmd_status", "busy_status", "stop_status", "rw_status", "post_status",
               "crc_status", "release_status")
EXTRA_METHODS = ("fs_worker",)

# (method lowercase, variable) -> reason.  Filled by the classification below.
_CMD_R1 = ("a cmd() reply: cmdWithCRC() stores every R1 in cmd_r1_byte (a DAT field) and its arrival in cmd_r1_ms "
           "before it returns, so the value printed is kept, in the callee")
C5_EXEMPT = {
    ("readsectoronce", "resp"): _CMD_R1 + " (CMD17's R1)",
    ("probecmd23", "resp"): _CMD_R1 + " (CMD23's R1; the probe's verdict is cmd23_supported)",
    ("do_set_cmd_crc", "resp"): _CMD_R1 + " (CMD59's R1; the verdict is returned as status and cmd_crc_on / crc_mode_known)",
    ("probespiceiling", "status"): "a failed sample read only rejects the rate being tried; the probe's verdict is stored "
                                  "(operating_hp's rate, CW_SPI_UNVALIDATED), and the read records its own failure (noteIoFailure)",
}

ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)[ \t]*(?:\[[^\]]*\])?[ \t]*(?:[-+*/|&^]|<<|>>)?=[ \t]*(.*)$|"
                    r"^([A-Za-z_][A-Za-z0-9_]*)[ \t]*(?:\[[^\]]*\])?[ \t]*:=[ \t]*(.*)$")
TOKEN = re.compile(r"(?<![A-Za-z0-9_.@])([A-Za-z_][A-Za-z0-9_]*)(?![A-Za-z0-9_])[ \t]*(\()?")


def printed(text):
    """The result variables a DEBUG statement prints, lowercase."""
    out = set()
    for m in TOKEN.finditer(text):
        if m.group(2):
            continue                                    # a call (udec_(...), uhex_byte_(...)), not a variable
        if m.group(1).lower() in RESULT_VARS:
            out.add(m.group(1).lower())
    return out


def names_var(text, var):
    return any(m.group(1).lower() == var and not m.group(2) for m in TOKEN.finditer(text))


def kept(m, var, dat):
    if var in [r.lower() for r in m.rets]:
        return True
    for l in m.lines:
        if l.debug:
            continue
        if re.match(r"^return\b", l.text, re.I) and names_var(l.text[6:], var):
            return True
        a = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)[ \t]*(?:\[[^\]]*\])?[ \t]*(?:[-+*/|&^]|<<|>>)?:?=[ \t]*(.*)$", l.text)
        if a and a.group(1) in dat and is_the_value(a.group(2), var):
            return True
    return False


def is_the_value(rhs, var):
    """The right-hand side is the variable's own value: the name alone, masked (& x), or one branch of a ternary.
    A value built from it (a shifted, summed or compared form) is not the value that was printed."""
    r = rhs.strip()
    while r.startswith("(") and r.endswith(")") and balanced(r[1:-1]):
        r = r[1:-1].strip()
    v = re.escape(var)
    if re.match(r"^" + v + r"$", r, re.I):
        return True
    if re.match(r"^\(?" + v + r"\)?[ \t]*&[ \t]*[^|^+*/<>=&]+$", r, re.I):
        return True
    return bool(re.search(r"\?[ \t]*[^:?]+:[ \t]*\(?" + v + r"\)?$", r, re.I) or
                re.search(r"\?[ \t]*\(?" + v + r"\)?[ \t]*:[ \t]*[^:?]+$", r, re.I))


def balanced(s):
    d = 0
    for c in s:
        d += (c == "(") - (c == ")")
        if d < 0:
            return False
    return d == 0


def scan(text, label, exempt=None):
    exempt = C5_EXEMPT if exempt is None else exempt
    methods, dat = lib.load(text, keep_debug=True)
    hits = []
    used = set()
    for m in methods:
        if m.key not in EXTRA_METHODS and not any(c4.WIRE.search(l.text) for l in m.lines if not l.debug):
            continue
        seen = set()
        for l in m.lines:
            if not l.debug:
                continue
            for var in sorted(printed(l.text)):
                if (m.key, var) in exempt:
                    used.add((m.key, var))
                    continue
                if (m.key, var) in seen:
                    continue
                if not kept(m, var, dat):
                    seen.add((m.key, var))
                    hits.append("%s:%d %s: DEBUG prints %s, which this method neither assigns to a DAT field nor returns" %
                                (label, l.ln, m.name, var))
    for k in sorted(exempt):
        if k not in used:
            hits.append("%s: stale exemption %s %s: no DEBUG there prints it" % (label, k[0], k[1]))
    return hits


def selftest():
    dat = "DAT\n  last_r1                 LONG    0\n  other_field             BYTE    0\n"
    wire = "PRI f() : status | resp\n  resp := cmd(CMD0, 0)\n"
    cases = [
        ("a printed resp that is stored to a DAT field", False,
         scan(dat + "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  last_r1 := resp\n  DEBUG(\"r\", uhex_(resp))\n", "x", {})),
        ("a printed resp that is neither stored nor returned", True,
         scan(dat + "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  DEBUG(\"r\", uhex_(resp))\n", "x", {})),
        ("a printed status that is the return variable", False,
         scan(dat + "PRI f() : status\n  sp_transfer_8($FF)\n  DEBUG(\"s\", sdec_(status))\n", "x", {})),
        ("a printed busy_status that a return names", False,
         scan(dat + "PRI f() : s | busy_status\n  busy_status := waitBusyLine(1)\n  DEBUG(\"s\", sdec_(busy_status))\n  return busy_status\n", "x", {})),
        ("a printed busy_status stored to a local only", True,
         scan(dat + "PRI f() | busy_status, x\n  busy_status := waitBusyLine(1)\n  x := busy_status\n  sp_transfer_8($FF)\n  DEBUG(\"s\", sdec_(busy_status))\n", "x", {})),
        ("an assignment to a name that is not under DAT", True,
         scan(dat + "PRI f() | resp, loc\n  resp := cmd(CMD0, 0)\n  loc := resp\n  DEBUG(\"r\", uhex_(resp))\n", "x", {})),
        ("an exempt method and variable", False,
         scan(dat + "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  DEBUG(\"r\", uhex_(resp))\n", "x", {("f", "resp"): "r"})),
        ("a stale exemption", True,
         scan(dat + "PRI f() | resp\n  resp := cmd(CMD0, 0)\n", "x", {("f", "resp"): "r"})),
        ("fs_worker is read though it touches no wire", True,
         scan(dat + "PRI fs_worker() | wk_status\n  DEBUG(\"s\", sdec_(status))\n", "x", {})),
        ("a method that touches no wire is not read", False,
         scan(dat + "PRI g() | resp\n  DEBUG(\"r\", uhex_(resp))\n", "x", {})),
        ("a variable named only in the text of a string is not printed", False,
         scan(dat + "PRI f() | loc\n  loc := cmd(CMD0, 0)\n  DEBUG(\"resp status r1\")\n", "x", {})),
        ("a similar name (resp2) is not resp", False,
         scan(dat + "PRI f() | resp2\n  resp2 := cmd(CMD0, 0)\n  DEBUG(\"r\", uhex_(resp2))\n", "x", {})),
        ("a stored status through a compound assignment to a DAT field", False,
         scan(dat + "PRI f() | status\n  status := cmd(CMD0, 0)\n  other_field |= status\n  DEBUG(\"s\", sdec_(status))\n", "x", {})),
        ("a DAT field built from the value (shifted) is not the value", True,
         scan(dat + "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  last_r1 := (resp << 8) | 1\n  DEBUG(\"r\", uhex_(resp))\n", "x", {})),
        ("a DAT field holding the masked value", False,
         scan(dat + "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  last_r1 := resp & $FF\n  DEBUG(\"r\", uhex_(resp))\n", "x", {})),
        ("a DAT field holding a ternary with the value as one branch", False,
         scan(dat + "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  last_r1 := (cmd_r1_ms < 0) ? -1 : resp\n  DEBUG(\"r\", uhex_(resp))\n", "x", {})),
    ]
    del wire
    return lib.run_cases("check_debug_results_stored", cases)


def main(argv):
    rest = argv[1:]
    if rest[:1] == ["--selftest"]:
        return selftest()
    if len(rest) > 1 or (rest and rest[0].startswith("-")):
        sys.stderr.write("usage: check_debug_results_stored.py [file] | --selftest\n")
        return 2
    target = rest[0] if rest else lib.DRIVER
    if not os.path.isfile(target):
        print("check_debug_results_stored: file not found: %s" % target)
        return 1
    with open(target, encoding="utf-8", errors="replace") as f:
        text = f.read()
    hits = scan(text, lib.DRIVER_LABEL if not rest else target)
    if hits:
        for h in hits:
            print("  " + h)
        print("check_debug_results_stored: FAIL -- %d hit(s)" % len(hits))
        return 1
    print("check_debug_results_stored: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
