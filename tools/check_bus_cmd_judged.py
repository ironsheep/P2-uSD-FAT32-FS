#!/usr/bin/env python3
"""check_bus_cmd_judged.py -- C3 of the bus rework: every command's reply is judged, and judged exactly.

WHY THIS EXISTS.  cmd() and cmdWithCRC() return 0 both for a clean R1 of $00 and for no R1 at all; only cmd_r1_ms
(-1 when no R1 arrived) tells them apart. A caller that never reads it takes a card that did not answer for one that
accepted the command, and a caller that tests a bit of the R1 (`resp & R1_FATAL_MASK`) lets every other byte through
as a clean reply. So each call is followed by a read of cmd_r1_ms and by an exact judgement of the reply.

WHAT IT CHECKS, per method (the driver, PRI by PRI): every call of cmd( or cmdWithCRC(
  (1) is followed, in the same method and before the next wire call, by a read of cmd_r1_ms, and
  (2) has its result (the variable it is assigned to) reach, in that same window, either r1Is(<var>, ...) or an
      == / <> comparison of <var> with a constant.
A bare call (the result thrown away) fails (2). A "wire call" is any call of sp_transfer*, sp_read_ff, sp_poll_ff,
frameStart(, cmd(, cmdWithCRC(, or a streamer xinit.

WHAT IT EXEMPTS, by method name, each with its reason (C3_EXEMPT below): readR3R7, probeCommandCrc and
cmdCrcControlAccepted split R1 bits on purpose; cmd is the primitive whose caller judges. An exemption whose method
no longer calls cmd( or cmdWithCRC( fails as STALE.

WHAT IT IGNORES: ' comments, '' doc lines, { } and {{ }} block comments, the text of string literals, DEBUG
statements and preprocessor lines (check_bus_lib.py reads the source).

TWO READINGS TO SEE.  (a) The spec's judge r1Is(resp, expected) does not exist in the driver; the rule's own wording
accepts the == / <> comparison, and a numeric literal ($00) is accepted here as a constant of the comparison
(ACCEPT_LITERAL); set it False to require a named constant. (b) The window ends at the next wire call, not at the end
of the method, so a judgement that comes after the next command is not credited to the earlier one.

Known limit: a text checker. Usage: python3 -I check_bus_cmd_judged.py [file]   (default: the driver)
                                    python3 -I check_bus_cmd_judged.py --selftest
Exit: 0 clean | 1 a hit | 2 usage, or a failed self-test.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_bus_lib as lib  # noqa: E402

ACCEPT_LITERAL = True

C3_EXEMPT = {
    "readr3r7": "reads an R3/R7 after the R1 and splits the R1's bits on purpose (idle, illegal command)",
    "probecommandcrc": "probes whether the card checks the command CRC: it reads the R1's CRC-error bit on purpose",
    "cmdcrccontrolaccepted": "judges a control command's R1 by its reject mask on purpose: a card that sets other bits still took it",
    "cmd": "the primitive: it returns cmdWithCRC()'s reply to its caller, which judges it and reads cmd_r1_ms",
    "recovercard": "its one cmd is the CMD0 that leaves a card idle after the recovery has already failed (bFail is set): the reply changes nothing",
    "sendappcmdprefix": "CMD55 is taken on $00 or $01 (the card may be idle) and refused above $01; it reads cmd_r1_ms in the same test, and the caller judges the ACMD",
    "do_debug_raw_frame": "the debug raw frame (SD_INCLUDE_INSTRUMENT): the caller reads the reply from diag_cmd_last_r1, which holds the R1 or -1 when none arrived",
}

CALL = re.compile(r"(?<![A-Za-z0-9_.])(cmd|cmdWithCRC)[ \t]*\(", re.I)
WIRE = re.compile(r"(?<![A-Za-z0-9_.])(sp_transfer\w*|sp_read_ff|sp_poll_ff|frameStart|cmd|cmdWithCRC)[ \t]*\(|"
                  r"(?<![A-Za-z0-9_])xinit(?![A-Za-z0-9_])", re.I)
ASSIGN = re.compile(r"^(?:ifnot[ \t]+|if[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*:=[ \t]*$|^([A-Za-z_][A-Za-z0-9_, \t]*?)[ \t]*:=[ \t]*$")
CONST = re.compile(r"^(?:[A-Z][A-Z0-9_]*|\$[0-9A-Fa-f_]+|%[01_]+|[0-9][0-9_]*)$")
NAMED = re.compile(r"^[A-Z][A-Z0-9_]*$")


def assigned_var(text):
    """The variable (first of a multiple assignment) a call statement assigns to, or None for a bare call."""
    head = text[:CALL.search(text).start()]
    m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?:,[^:=]*)?:=\s*$", head)
    return m.group(1) if m else None


def judged(var, text):
    if re.search(r"(?<![A-Za-z0-9_.])r1Is[ \t]*\([ \t]*" + re.escape(var) + r"\b", text, re.I):
        return True
    for m in re.finditer(r"(?<![A-Za-z0-9_.])" + re.escape(var) + r"[ \t]*(==|<>)[ \t]*(\(?[-]?[A-Za-z0-9_$%]+)", text):
        rhs = m.group(2).lstrip("(")
        if NAMED.match(rhs) or (ACCEPT_LITERAL and CONST.match(rhs)):
            return True
    for m in re.finditer(r"(\(?[-]?[A-Za-z0-9_$%]+)[ \t]*(==|<>)[ \t]*" + re.escape(var) + r"(?![A-Za-z0-9_])", text):
        lhs = m.group(1).lstrip("(")
        if NAMED.match(lhs) or (ACCEPT_LITERAL and CONST.match(lhs)):
            return True
    return False


def scan(text, label, exempt=None):
    exempt = C3_EXEMPT if exempt is None else exempt
    methods, _ = lib.load(text)
    hits = []
    used = set()
    for m in methods:
        code = m.lines
        has_call = False
        for i, l in enumerate(code):
            cm = CALL.search(l.text)
            if not cm:
                continue
            has_call = True
            if m.key in exempt:
                continue
            # the window: the rest of this statement's line, and the lines up to the next wire call
            # A wire call nested deeper than this one (inside an if that re-sends the command, say) does not
            # end the window: the judgement below the nested block still follows this call on the other path.
            j = i + 1
            while j < len(code) and not (WIRE.search(code[j].text) and code[j].indent <= l.indent):
                j += 1
            window = [code[k].text for k in range(i + 1, j)]
            rest = l.text[cm.end():]
            var = assigned_var(l.text)
            if not any("cmd_r1_ms" in w.lower() for w in window + [rest]):
                hits.append("%s:%d %s: %s() reply is not followed by a read of cmd_r1_ms before the next wire call" %
                            (label, l.ln, m.name, cm.group(1)))
            if var is None:
                hits.append("%s:%d %s: %s() result is thrown away, never judged" % (label, l.ln, m.name, cm.group(1)))
            elif not any(judged(var, w) for w in window):
                hits.append("%s:%d %s: %s() result '%s' reaches neither r1Is() nor an ==/<> comparison with a constant "
                            "before the next wire call" % (label, l.ln, m.name, cm.group(1), var))
        if has_call and m.key in exempt:
            used.add(m.key)
    for k in sorted(exempt):
        if k not in used:
            hits.append("%s: stale exemption %s: the method no longer calls cmd( or cmdWithCRC(" % (label, k))
    return hits


def selftest():
    t = lambda src, ex=None: scan(src, "x", {} if ex is None else ex)
    ok_cases = {
        "judged with a comparison against a named constant":
            "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  if cmd_r1_ms < 0\n    return 1\n  if resp <> R1_IN_IDLE\n    return 2\n",
        "judged with r1Is":
            "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  if cmd_r1_ms < 0\n    return 1\n  ifnot r1Is(resp, R1_IN_IDLE)\n    return 2\n",
        "judged by a named constant on the left":
            "PRI f() | resp\n  resp := cmdWithCRC(CMD16, 512, 0)\n  if cmd_r1_ms < 0\n    return 1\n  if R1_OK == resp\n    return 2\n",
        "an exempt method":
            "PRI readR3R7(op) | v\n  v := cmd(op, 0)\n  v &= R1_MASK\n",
        "a comment, a doc line and a DEBUG are not calls":
            "PRI f()\n  ' x := cmd(CMD0, 0)\n  DEBUG(\"cmd(CMD0)\")\n  s := @\"cmd(1)\"\n",
        "a nested re-send, the judgement below the nested block":
            "PRI f() | resp\n  resp := cmd(CMD25, 0)\n  if resp & R1_CRC_ERROR\n    resp := cmd(CMD25, 0)\n"
            "  if cmd_r1_ms < 0\n    return\n  elseif resp <> R1_OK\n    return\n",
        "two calls each judged before the next":
            "PRI f() | resp\n  resp := cmd(CMD55, 0)\n  if cmd_r1_ms < 0\n    return\n  if resp <> R1_IN_IDLE\n    return\n"
            "  resp := cmd(ACMD41, 0)\n  if cmd_r1_ms < 0\n    return\n  if resp == R1_READY\n    return\n",
    }
    ex_ok = {"readr3r7": "r"}
    miss_cases = {
        "no read of cmd_r1_ms":
            "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  if resp <> R1_IN_IDLE\n    return 2\n",
        "a bit test is no exact judgement":
            "PRI f() | resp\n  resp := cmd(CMD17, 0)\n  if cmd_r1_ms < 0\n    return 1\n  if resp & R1_FATAL_MASK\n    return 2\n",
        "a bare call":
            "PRI f()\n  cmd(CMD17, 0)\n",
        "the judgement comes only after the next wire call":
            "PRI f() | resp\n  resp := cmd(CMD0, 0)\n  if cmd_r1_ms < 0\n    return\n  sp_transfer_8($FF)\n  if resp <> R1_IN_IDLE\n    return\n",
        "a nested re-send does not hide a missing judgement":
            "PRI f() | resp\n  resp := cmd(CMD25, 0)\n  if cmd_r1_ms < 0\n    return\n  if resp & R1_CRC_ERROR\n"
            "    resp := cmd(CMD25, 0)\n",
        "a lowercase cmdwithcrc call is a call":
            "PRI f() | resp\n  resp := cmdwithcrc(CMD16, 512, 0)\n  if resp <> R1_OK\n    return\n",
        "a stale exemption":
            "PRI readR3R7(op) | v\n  v := 1\n",
    }
    cases = []
    for name, src in sorted(ok_cases.items()):
        cases.append((name, False, t(src, ex_ok if "exempt" in name else None)))
    for name, src in sorted(miss_cases.items()):
        cases.append((name, True, t(src, ex_ok if "stale" in name else None)))
    return lib.run_cases("check_bus_cmd_judged", cases)


def main(argv):
    rest = argv[1:]
    if rest[:1] == ["--selftest"]:
        return selftest()
    if len(rest) > 1 or (rest and rest[0].startswith("-")):
        sys.stderr.write("usage: check_bus_cmd_judged.py [file] | --selftest\n")
        return 2
    target = rest[0] if rest else lib.DRIVER
    if not os.path.isfile(target):
        print("check_bus_cmd_judged: file not found: %s" % target)
        return 1
    with open(target, encoding="utf-8", errors="replace") as f:
        text = f.read()
    hits = scan(text, lib.DRIVER_LABEL if not rest else target)
    if hits:
        for h in hits:
            print("  " + h)
        print("check_bus_cmd_judged: FAIL -- %d hit(s)" % len(hits))
        return 1
    print("check_bus_cmd_judged: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
