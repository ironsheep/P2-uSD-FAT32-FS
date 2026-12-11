#!/usr/bin/env python3
"""check_bus_lib.py -- the shared reader of the driver's source for the bus-rework checkers C1-C5, and the
scans of C1 (check_bus_cs_raises.sh) and C2 (check_bus_recover_sites.sh).

WHY THIS FILE EXISTS.  The five checkers read the same text the same way, and a second copy of the reader is how two
checkers come to disagree about what a method is. check_bus_cs_raises.sh and check_bus_recover_sites.sh are thin bash
wrappers around the two scans below; check_bus_cmd_judged.py, check_bus_exit_state.py and
check_debug_results_stored.py import `load()` from here.  Not itself a gate: it has no verdict of its own.

WHAT THE READER DOES.  It takes the driver text and returns its methods, one record each, with every code line
(line number, indent, text).  It drops ' comments, '' doc lines, { } and {{ }} block comments (nested), the text of
string literals, and preprocessor lines (#ifdef/#else/#endif).  A statement that continues on the next line with `...`
is one line, numbered at its first line.  DEBUG statements are dropped, or kept and flagged when a checker asks to see
them (check_debug_results_stored.py).  Both branches of an #ifdef/#else are read, so a method declared twice (a
header under each branch, nothing between them) is one method; the checkers' "ordinal of the Nth site in a method" is
therefore an ordinal over every conditional branch, in file order.

Usage (the wrappers call this):  python3 -I check_bus_lib.py cs_raises|recover_sites [--self-test] [file]
Exit: 0 clean | 1 a hit, or a failed self-test | 2 usage.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DRIVER = os.path.join(HERE, "..", "src", "micro_sd_fat32_fs.spin2")
DRIVER_LABEL = "src/micro_sd_fat32_fs.spin2"

SECTION_RE = re.compile(r"^(PUB|PRI|CON|DAT|VAR|OBJ)(?=[ \t]|$)", re.I)
DEBUG_RE = re.compile(r"^debug\s*[\[(]", re.I)
DAT_NAME_RE = re.compile(r"^[ \t]*([A-Za-z_][A-Za-z0-9_]*)[ \t]+(?:byte|word|long)\b", re.I)


class Line(object):
    __slots__ = ("ln", "indent", "text", "debug")

    def __init__(self, ln, indent, text, debug):
        self.ln = ln
        self.indent = indent
        self.text = text
        self.debug = debug


class Method(object):
    def __init__(self, kind, name, ln, header):
        self.kind = kind
        self.name = name
        self.key = name.lower()
        self.ln = ln
        self.header = header
        self.lines = []
        self.rets = []
        m = re.search(r":\s*([^|]*)", header)
        if m:
            self.rets = [r.strip() for r in m.group(1).split(",") if r.strip()]

    def code(self):
        return [l for l in self.lines if not l.debug]


def strip_source(text):
    """[(lineno, indent, code)] for every line that has code left once comments, blocks and strings are gone."""
    out = []
    depth = 0
    for n, raw in enumerate(text.split("\n"), 1):
        indent = len(raw) - len(raw.lstrip(" \t"))
        keep = []
        i = 0
        L = len(raw)
        instr = False
        while i < L:
            c = raw[i]
            if depth > 0:
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                i += 1
                continue
            if instr:
                if c == '"':
                    instr = False
                    keep.append('"')
                i += 1
                continue
            if c == '"':
                instr = True
                keep.append('"')
                i += 1
                continue
            if c == "'":
                break
            if c == "{":
                depth += 1
                i += 1
                continue
            keep.append(c)
            i += 1
        code = "".join(keep).strip()
        if code and not code.startswith("#"):
            out.append((n, indent, code))
    return out


def join_continuations(lines):
    out = []
    i = 0
    while i < len(lines):
        n, ind, code = lines[i]
        while code.endswith("...") and i + 1 < len(lines):
            i += 1
            code = code[:-3].rstrip() + " " + lines[i][2]
        out.append((n, ind, code))
        i += 1
    return out


def load(text, keep_debug=False):
    """(methods, dat_names).  A method is a PUB/PRI section; dat_names is every name declared under DAT."""
    methods = []
    dat_names = set()
    cur = None
    section = None
    for n, ind, code in join_continuations(strip_source(text)):
        if ind == 0 and SECTION_RE.match(code):
            section = SECTION_RE.match(code).group(1).upper()
            cur = None
            if section in ("PUB", "PRI"):
                m = re.match(r"(?:PUB|PRI)[ \t]+([A-Za-z_][A-Za-z0-9_]*)", code, re.I)
                name = m.group(1) if m else "?"
                if methods and methods[-1].key == name.lower() and not methods[-1].lines:
                    cur = methods[-1]               # the header under the other branch of an #ifdef
                else:
                    cur = Method(section, name, n, code)
                    methods.append(cur)
            continue
        if section == "DAT":
            m = DAT_NAME_RE.match(" " * ind + code)
            if m:
                dat_names.add(m.group(1))
        if cur is not None:
            is_dbg = bool(DEBUG_RE.match(code))
            if is_dbg and not keep_debug:
                continue
            cur.lines.append(Line(n, ind, code, is_dbg))
    return methods, dat_names


def calls(text, name):
    """How many times `name(` is called in this code text (case-insensitive, not a member of another word)."""
    return len(re.findall(r"(?<![A-Za-z0-9_.])" + re.escape(name) + r"[ \t]*\(", text, re.I))


def has_call(text, name):
    return calls(text, name) > 0


# ------------------------------------------------------------------------------------------------ C1
# C1: every pinh(cs) is inside the end methods, or on the allowlist, keyed by method and ordinal.
C1_METHODS = ("endtransaction", "endtransactionclocked", "endcard", "recovertoidle", "sampleline")

# key: (method lowercase, ordinal of the pinh(cs) within that method, from 1) -> reason.  A key that no longer
# matches a pinh(cs) fails as stale.  Filled by the classification below.  No entry may rest on "the command
# drew no R1, so the card did not take it": a lost R1 can belong to a command the card carried out, so a data
# command's no-R1 exit ends the card with endCard() and is never a bare raise.
C1_ALLOW = {
    ("fs_worker", 1): "the worker's own pin set-up at start: CS driven high once, before any transaction exists",
    ("initspipins", 1): "pin set-up: CS made an output and driven high, before any transaction exists",
    ("initcardreset", 1): "init's start-up clocks: CS high for the 74+ power-up clocks the card needs, which this routine sends itself",
    ("initcardidentify", 1): "CS is already high after init's last end; the raise is hygiene ahead of the CID/CSD read, which selects the card itself",
    ("do_debug_raw_command", 1): "the deselect for the byte before a hand-rolled CMD12 frame: eight clocks with CS high follow at once, then CS falls and the frame is sent",
    ("sendcmd13transaction", 1): "the two clocks with CS high before the CMD13 frame (the pre-frame clocks; they are not the end of a transaction)",
    ("do_release_card", 1): "the hand-back's last step: CS raised and RELEASE_CLOCK_BYTES bytes clocked with MOSI high in the next statements, on every path",
    ("do_erase_block", 1): "hook-only erase (SD_INCLUDE_TEST_HOOKS): the test erase's own deselects, after cmd() ended or after a refusal",
    ("do_erase_block", 2): "hook-only erase (SD_INCLUDE_TEST_HOOKS): the test erase's own deselects, after cmd() ended or after a refusal",
    ("do_erase_block", 3): "hook-only erase (SD_INCLUDE_TEST_HOOKS): the test erase's own deselects, after cmd() ended or after a refusal",
    ("do_erase_block", 4): "hook-only erase (SD_INCLUDE_TEST_HOOKS): the test erase's own deselects, after cmd() ended or after a refusal",
    ("do_erase_block", 5): "hook-only erase (SD_INCLUDE_TEST_HOOKS): the test erase's own deselects, after cmd() ended or after a refusal",
}

PINH_CS = re.compile(r"(?<![A-Za-z0-9_.])pinh[ \t]*\([ \t]*cs[ \t]*\)", re.I)


def scan_cs_raises(text, label, allow=None):
    allow = C1_ALLOW if allow is None else allow
    methods, _ = load(text)
    hits = []
    used = set()
    for m in methods:
        ordn = 0
        for l in m.lines:
            for _ in PINH_CS.finditer(l.text):
                ordn += 1
                if m.key in C1_METHODS:
                    continue
                if (m.key, ordn) in allow:
                    used.add((m.key, ordn))
                    continue
                hits.append("%s:%d %s: bare pinh(cs) #%d is not in an end method and not on the allowlist" %
                            (label, l.ln, m.name, ordn))
    for key in sorted(allow):
        if key not in used:
            hits.append("%s: stale allowlist entry %s #%d: no such pinh(cs)" % (label, key[0], key[1]))
    return hits


# ------------------------------------------------------------------------------------------------ C2
C2_DATA_METHODS = ("readsectoronce", "readsectorsonce", "writesectoronce", "writesectorsonce",
                   "fetchdataregisteronce")
C2_RECOVER_TO_IDLE_FROM = ("endcard", "recovercard")
C2_RECOVER_CARD_FROM = ("readsector", "readsectors", "writesector", "writesectors", "cardgate", "catchall")
C2_HANDBACK_FORBIDDEN = ("readsector", "writesector", "readsectors", "writesectors", "recovercard", "catchall")

# (b)'s site table: (method lowercase, ordinal of the failure assignment, from 1) -> (phases, scope, reason).
#   phases: None = request-level, no data phase owed (the frame was refused and its transaction is ended; never "it
#           drew no R1", which a card that carried the command out can also show; the block was fully taken; the status check is its own request; past the card's end; the
#           metadata floor).  Otherwise a tuple of items, each of which must be found: 'READ_IDLE' is an
#           endCard(... PH_READ_IDLE ...) call, '@endAbandonedRead(' is that literal call text.
#   scope:  'block' = the item is in the assignment's own block (the lines around it, none indented less than it),
#           before or after the assignment; 'method' = anywhere in the method, for a site that quits its loop or
#           falls to the one end that follows the loop or the whole method (the reason says which).
C2_SITES = {}


def _site(phases, scope, reason):
    return (None if phases is None else tuple(phases), scope, reason)


_NO_R1_READ = "the command drew no R1, which does not say the card did not take it: the read is stopped as a card that may be sending"
_NO_R1_WRITE = "the command drew no R1, which does not say the card did not take it: the card may wait for its token, so its busy is waited and the status check confirms"
_REQ_REFUSED = "the command was refused (a refused R1, or a CRC-refused frame the card did not execute): its transaction is ended and no data phase was opened"
_REQ_RETRY = "the card refused the frame on its command CRC; the transaction is ended and clocked, and the frame was not executed"
_REQ_CMD13 = "the status check is its own request, after the transfer was ended (checkCardStatus() ends its own transaction)"
_POST_LOOP_RS = "quits the read loop; the end that follows the loop ends the card"
_END_LATER_OUTER = "the stop's failure: the end that produced or followed it runs in an enclosing block of this method"
_WS_POST_LOOP = "quits the write loop; the post-loop arm ends the card from failure_path"
_UNIFIED_END = "the one end at the method's foot ends the card from the status decided here"

C2_SITES.update({
    ("readsectoronce", 1): _site(("READ_STREAM",), "block", _NO_R1_READ),
    ("readsectoronce", 2): _site(None, "block", _REQ_REFUSED),
    ("readsectoronce", 3): _site(None, "block", _REQ_RETRY + "; the CRC retries are spent"),
    ("readsectoronce", 4): _site(None, "block", _REQ_REFUSED),
    ("readsectoronce", 5): _site(("READ_STREAM",), "block", "a receive expired in the token wait: ended as a streaming card"),
    ("readsectoronce", 6): _site(("READ_STREAM", "READ_IDLE"), "block", "a bad token byte: an error token ends the transaction, a byte that is no token stops the stream, a held line as its busy decides"),
    ("readsectoronce", 7): _site(("READ_IDLE",), "block", "the start-token wait ran out: the card sent no data"),
    ("readsectoronce", 8): _site(("READ_STREAM",), "block", "the burst did not finish"),
    ("readsectoronce", 9): _site(("READ_STREAM",), "block", "a CRC byte expired"),
    ("readsectoronce", 10): _site(None, "block", "the block and its CRC were fully taken and disagreed: the transaction was ended and clocked, the card is idle"),
    ("readsectorsonce", 1): _site(None, "block", "refused before CMD18 (past the card's end): nothing was sent"),
    ("readsectorsonce", 2): _site(("@endAbandonedRead(",), "block", _NO_R1_READ),
    ("readsectorsonce", 3): _site(None, "block", "CMD18 refused: no data phase (Figure 7-3); the transaction is ended"),
    ("readsectorsonce", 4): _site(("READ_STREAM",), "method", _POST_LOOP_RS + " (no data token)"),
    ("readsectorsonce", 5): _site(("READ_STREAM",), "method", _POST_LOOP_RS + " (burst expired)"),
    ("readsectorsonce", 6): _site(("READ_STREAM",), "method", _POST_LOOP_RS + " (a CRC byte expired)"),
    ("readsectorsonce", 7): _site(("READ_STREAM",), "method", _END_LATER_OUTER + " (the CMD23 arm's demotion)"),
    ("readsectorsonce", 8): _site(None, "block", "the CMD13 after the stop drew no R1: the state is raised UNCONFIRMED and the call's own recovery ends the card; no end is nested"),
    ("readsectorsonce", 9): _site(None, "block", _REQ_CMD13),
    ("readsectorsonce", 10): _site(("READ_STREAM",), "method", _END_LATER_OUTER + " (the CMD12 arm, all sectors received)"),
    ("readsectorsonce", 11): _site(("READ_STREAM",), "method", _END_LATER_OUTER + " (the CMD12 arm, incomplete read)"),
    ("readsectorsonce", 12): _site(None, "block", _REQ_CMD13),
    ("writesectoronce", 1): _site(("UNKNOWN",), "block", _NO_R1_WRITE),
    ("writesectoronce", 2): _site(None, "block", _REQ_REFUSED),
    ("writesectoronce", 3): _site(None, "block", _REQ_RETRY),
    ("writesectoronce", 4): _site(None, "block", _REQ_REFUSED),
    ("writesectoronce", 5): _site(("WRITE_SINGLE",), "block", "the start token's receive expired: the block is finished with a wrong CRC"),
    ("writesectoronce", 6): _site(("WRITE_SINGLE",), "block", "the burst did not finish: the block is finished with a wrong CRC"),
    ("writesectoronce", 7): _site(("WRITE_SINGLE",), "block", "a CRC byte expired: the block is finished with a wrong CRC"),
    ("writesectoronce", 8): _site(("UNKNOWN",), "block", "no data response after a whole block: the busy, then the status check"),
    ("writesectoronce", 9): _site(None, "block", "the card answered the block with a refusal: its busy is waited and the transaction ended by the statements that follow the refusal arms (the CMD24 form of the refused-block arm)"),
    ("writesectoronce", 10): _site(None, "block", "as the CRC refusal: the card answered the block, its busy is waited and the transaction ended"),
    ("writesectoronce", 11): _site(None, "block", "as the CRC refusal: the card answered the block, its busy is waited and the transaction ended"),
    ("writesectoronce", 12): _site(("NONE", "UNKNOWN"), "block", "the block's busy: a ceiling ends with the closing byte, a stream with the place not known"),
    ("writesectoronce", 13): _site(None, "block", _REQ_CMD13),
    ("writesectorsonce", 1): _site(None, "block", "refused before the session's mark: nothing was sent"),
    ("writesectorsonce", 2): _site(None, "block", "refused before CMD25 (past the card's end): nothing was sent"),
    ("writesectorsonce", 3): _site(None, "block", "the volume mark's own write failed before any block of this call was sent"),
    ("writesectorsonce", 4): _site(("UNKNOWN",), "block", _NO_R1_WRITE),
    ("writesectorsonce", 5): _site(None, "block", _REQ_REFUSED),
    ("writesectorsonce", 6): _site(("WRITE_MULTI",), "method", _WS_POST_LOOP + " (the $FC token's receive expired: path 1)"),
    ("writesectorsonce", 7): _site(("WRITE_MULTI",), "method", _WS_POST_LOOP + " (the $FC token's receive expired: path 1)"),
    ("writesectorsonce", 8): _site(("WRITE_MULTI",), "method", _WS_POST_LOOP + " (the burst did not finish)"),
    ("writesectorsonce", 9): _site(("WRITE_MULTI",), "method", _WS_POST_LOOP + " (the burst did not finish)"),
    ("writesectorsonce", 10): _site(("WRITE_MULTI",), "method", _WS_POST_LOOP + " (a CRC byte expired: path 1)"),
    ("writesectorsonce", 11): _site(("WRITE_MULTI",), "method", _WS_POST_LOOP + " (a CRC byte expired: path 1)"),
    ("writesectorsonce", 12): _site(("UNKNOWN",), "method", _WS_POST_LOOP + " (no data response after a whole block: path 5)"),
    ("writesectorsonce", 13): _site(("UNKNOWN",), "method", _WS_POST_LOOP + " (no data response after a whole block: path 5)"),
    ("writesectorsonce", 14): _site(("@stopWriteAfterError(",), "method", _WS_POST_LOOP + " (a refused block: the CMD12 stop follows its busy)"),
    ("writesectorsonce", 15): _site(("@stopWriteAfterError(",), "method", _WS_POST_LOOP + " (a refused block: the CMD12 stop follows its busy)"),
    ("writesectorsonce", 16): _site(("NONE",), "method", _WS_POST_LOOP + " (the refused block's busy reached its ceiling)"),
    ("writesectorsonce", 17): _site(("NONE", "UNKNOWN"), "method", _WS_POST_LOOP + " (the refused block's busy: a ceiling or a stream)"),
    ("writesectorsonce", 18): _site(("BUSY", "NONE"), "block", "a $0B refusal: the stop here; when it does not confirm, the busy and the status check"),
    ("writesectorsonce", 19): _site(None, "block", "the refused block's own rewrite failed: writeSectorOnce() ended its own transaction"),
    ("writesectorsonce", 20): _site(("NONE", "UNKNOWN"), "method", _WS_POST_LOOP + " (a block's busy: a ceiling or a stream)"),
    ("writesectorsonce", 21): _site(("NONE", "UNKNOWN"), "method", _WS_POST_LOOP + " (a block's busy: a ceiling or a stream)"),
    ("fetchdataregisteronce", 1): _site(None, "block", "the line is not idle: no frame went out, and the next statement ends the transaction"),
    ("fetchdataregisteronce", 2): _site(("@endAbandonedRead(",), "method", _UNIFIED_END),
    ("fetchdataregisteronce", 3): _site(("@endAbandonedRead(",), "method", _UNIFIED_END),
    ("fetchdataregisteronce", 4): _site(("@endAbandonedRead(",), "method", _UNIFIED_END),
    ("fetchdataregisteronce", 5): _site(None, "method", _UNIFIED_END + " (a data error token: the card sends no block, the transaction is ended)"),
    ("fetchdataregisteronce", 6): _site(("@endAbandonedRead(",), "method", _UNIFIED_END + " (the block did not finish)"),
    ("fetchdataregisteronce", 7): _site(None, "block", "the block and its CRC were fully taken and judged: nothing is left to stop, and the unified end deselects"),
    ("fetchdataregisteronce", 8): _site(None, "method", "the forced R1's outcome, applied after the transaction was ended as the real read ended it"),
})

FAIL_ASSIGN = re.compile(r"^(status|failure_path|last_cmd25_fail|last_cmd18_fail)[ \t]*:=[ \t]*(.+)$", re.I)
ZERO_VALUE = re.compile(r"^(SUCCESS|0|FALSE)$", re.I)


def block_extent(code, i):
    """[start, end) of the block the line i is in: the lines around it, none indented less than it."""
    ind = code[i].indent
    s = i
    while s > 0 and code[s - 1].indent >= ind:
        s -= 1
    j = i + 1
    while j < len(code) and code[j].indent >= ind:
        j += 1
    return s, j


def end_pattern(item):
    """A phase item: 'READ_IDLE' is an endCard(...PH_READ_IDLE) call; '@text' is that literal call text."""
    if item.startswith("@"):
        return re.compile(re.escape(item[1:]), re.I)
    return re.compile(r"endCard[ \t]*\(.*PH_" + re.escape(item) + r"\b", re.I)


def scan_recover_sites(text, label, sites=None):
    sites = C2_SITES if sites is None else sites
    methods, _ = load(text)
    hits = []
    # (a) the callers of recoverToIdle() and recoverCard()
    for m in methods:
        for l in m.lines:
            if has_call(l.text, "recoverToIdle") and m.key not in C2_RECOVER_TO_IDLE_FROM:
                hits.append("%s:%d %s: recoverToIdle() called outside endCard and recoverCard" % (label, l.ln, m.name))
            if has_call(l.text, "recoverCard") and m.key not in C2_RECOVER_CARD_FROM:
                hits.append("%s:%d %s: recoverCard() called outside the four wrappers, cardGate and catchAll" %
                            (label, l.ln, m.name))
    # (b) the failure sites of the data-phase methods
    used = set()
    for m in methods:
        if m.key not in C2_DATA_METHODS:
            continue
        code = m.lines
        ordn = 0
        for i, l in enumerate(code):
            a = FAIL_ASSIGN.match(l.text)
            if not a or ZERO_VALUE.match(a.group(2).strip()):
                continue
            ordn += 1
            key = (m.key, ordn)
            if key not in sites:
                hits.append("%s:%d %s: failure assignment #%d (%s) is not in the site table: classify it" %
                            (label, l.ln, m.name, ordn, l.text))
                continue
            used.add(key)
            phases, scope = sites[key][0], sites[key][1]
            if phases is None:
                continue
            if scope == "method":
                lo, hi = 0, len(code)
            else:
                lo, hi = block_extent(code, i)
            for item in phases:
                pat = end_pattern(item)
                if not any(pat.search(code[j].text) for j in range(lo, hi)):
                    hits.append("%s:%d %s: failure assignment #%d (%s) has no end for %s in its %s" %
                                (label, l.ln, m.name, ordn, l.text, item, "method" if scope == "method" else "block"))
    for key in sorted(sites):
        if key not in used:
            hits.append("%s: stale site-table entry %s #%d: no such failure assignment" % (label, key[0], key[1]))
    # (c) no command byte outside frameStart()
    for m in methods:
        if m.key == "framestart":
            continue
        for l in m.lines:
            if re.search(r"sp_transfer_8[ \t]*\([ \t]*(\$40|64|%0100_0000|%01000000)\b", l.text, re.I):
                hits.append("%s:%d %s: a command byte sp_transfer_8($40 ...) outside frameStart()" % (label, l.ln, m.name))
    # (d) catchAll() sites, and the hand-back's forbidden calls
    sites_seen = {"fs_worker_stop": 0, "fs_worker_fin": 0, "do_idle_flush": 0}
    for m in methods:
        if m.key == "catchall":
            continue
        arm_ind = None
        for l in m.lines:
            if m.key == "fs_worker":
                if arm_ind is not None and l.indent <= arm_ind:
                    arm_ind = None
                if re.match(r"CMD_STOP[ \t]*:", l.text, re.I):
                    arm_ind = l.indent
            if has_call(l.text, "catchAll"):
                if m.key == "fs_worker":
                    sites_seen["fs_worker_stop" if arm_ind is not None else "fs_worker_fin"] += 1
                elif m.key == "do_idle_flush":
                    sites_seen["do_idle_flush"] += 1
                else:
                    hits.append("%s:%d %s: catchAll() called outside the dispatcher, the idle flush and the CMD_STOP arm" %
                                (label, l.ln, m.name))
    for k, what in (("fs_worker_stop", "the CMD_STOP arm"), ("fs_worker_fin", "the dispatcher's finalisation"),
                    ("do_idle_flush", "the end of do_idle_flush")):
        if sites_seen[k] != 1:
            hits.append("%s: catchAll() is called %d times from %s, expected exactly 1" % (label, sites_seen[k], what))
    for m in methods:
        if m.key == "do_idle_flush":
            body = [l for l in m.lines if l.indent > 0]
            if body:
                last = body[-1]
                if not has_call(last.text, "catchAll"):
                    hits.append("%s:%d do_idle_flush: catchAll() is not the flush's last statement" % (label, last.ln))
        scope = None
        if m.key == "do_release_card":
            scope = m.lines
        elif m.key == "fs_worker":
            scope = []
            on = False
            for l in m.lines:
                if re.search(r"handback_active[ \t]*:=[ \t]*TRUE\b", l.text, re.I):
                    on = True
                elif re.search(r"handback_active[ \t]*:=[ \t]*FALSE\b", l.text, re.I):
                    on = False
                elif on:
                    scope.append(l)
        if scope:
            for l in scope:
                for name in C2_HANDBACK_FORBIDDEN:
                    if has_call(l.text, name):
                        hits.append("%s:%d %s: the hand-back calls %s()" % (label, l.ln, m.name, name))
    return hits


# ------------------------------------------------------------------------------------------------ self-tests
def run_cases(title, cases):
    """cases: [(name, want_hit, hits)].  Exit code 0 when every seeded miss was caught and every clean one passed."""
    ok = 0
    for name, want_hit, hits in cases:
        if bool(hits) == want_hit:
            ok += 1
        elif want_hit:
            print("  self-test: seeded miss not caught: %s" % name)
        else:
            print("  self-test: clean fixture wrongly flagged: %s\n    %s" % (name, "\n    ".join(hits)))
    if ok != len(cases):
        print("%s --self-test: FAIL (%d of %d cases passed)" % (title, ok, len(cases)))
        return 1
    print("%s --self-test: %d of %d cases passed" % (title, ok, len(cases)))
    return 0


def selftest_cs_raises():
    t = scan_cs_raises
    allow = {("bare", 2): "a reason"}
    cases = [
        ("a bare pinh(cs) in an ordinary method", True, t("PRI f()\n  pinh(cs)\n", "x", {})),
        ("upper case PINH ( CS )", True, t("PRI f()\n  PINH( CS )\n", "x", {})),
        ("the second pinh(cs) of a method whose first is allowlisted", True,
         t("PRI bare()\n  pinh(cs)\n  pinh(cs)\n", "x", {("bare", 1): "a reason"})),
        ("a stale allowlist entry", True, t("PRI bare()\n  pinh(cs)\n", "x", {("bare", 2): "a reason", ("bare", 1): "r"})),
        ("pinh(cs) in endTransaction", False, t("PRI endTransaction()\n  pinh(cs)\n  sp_transfer_8($FF)\n", "x", {})),
        ("pinh(cs) in recoverToIdle, endCard, sampleLine, endTransactionClocked", False,
         t("PRI recoverToIdle()\n  pinh(cs)\nPRI endCard(p)\n  pinh(cs)\nPRI sampleLine()\n  pinh(cs)\n"
           "PRI endTransactionClocked()\n  pinh(cs)\n", "x", {})),
        ("an allowlisted ordinal", False, t("PRI bare()\n  x := 1\n  pinh(cs)\n  pinh(cs)\n", "x", {("bare", 1): "r", ("bare", 2): "r"})),
        ("a comment, a doc line, a block comment, a string and a DEBUG", False,
         t("PRI f()\n  ' pinh(cs)\n'' pinh(cs)\n{ pinh(cs) }\n{{\n  pinh(cs)\n}}\n  s := @\"pinh(cs)\"\n"
           "  DEBUG(\"x\", pinh(cs))\n", "x", {})),
        ("pinh(mosi) is not pinh(cs)", False, t("PRI f()\n  pinh(mosi)\n  pinh(csx)\n", "x", {})),
        ("the #else twin of a header is one method", False,
         t("#ifdef A\nPRI recoverToIdle(a)\n#else\nPRI recoverToIdle()\n#endif\n  pinh(cs)\n", "x", {})),
    ]
    del allow
    return run_cases("check_bus_cs_raises", cases)


def selftest_recover_sites():
    t = scan_recover_sites
    site = {("readsectoronce", 1): (("READ_IDLE",), "block", "r")}
    none_site = {("readsectoronce", 1): (None, "block", "r")}
    method_site = {("readsectoronce", 1): (("READ_IDLE",), "method", "r")}
    lit_site = {("readsectoronce", 1): (("@endAbandonedRead(",), "block", "r")}
    good_hdr = ("PRI do_idle_flush()\n  x := 1\n  catchAll(CMD_NONE, SUCCESS)\n"
                "PRI fs_worker(a)\n  case c\n    CMD_STOP:\n      catchAll(c, s)\n  catchAll(c, s)\n")
    fx = lambda extra, hdr=good_hdr: hdr + extra
    cases = [
        ("(a) recoverToIdle called from an ordinary method", True, t(fx("PRI f()\n  recoverToIdle()\n"), "x", {})),
        ("(a) recoverCard called from an ordinary method", True, t(fx("PRI f()\n  recoverCard(FALSE)\n"), "x", {})),
        ("(a) allowed callers pass", False,
         t(fx("PRI endCard(p)\n  recoverToIdle()\nPRI recoverCard(b)\n  recoverToIdle()\nPRI readSector(a)\n  recoverCard(FALSE)\n"
              "PRI cardGate(c)\n  recoverCard(TRUE)\nPRI catchAll(c, s)\n  recoverCard(FALSE)\n"), "x", {})),
        ("(b) an unlisted failure assignment", True,
         t(fx("PRI readSectorOnce(s)\n  if x\n    status := E_TIMEOUT\n"), "x", {})),
        ("(b) a listed failure with no endCard after it", True,
         t(fx("PRI readSectorOnce(s)\n  if x\n    status := E_TIMEOUT\n    return\n"), "x", site)),
        ("(b) a listed failure whose endCard has the wrong phase", True,
         t(fx("PRI readSectorOnce(s)\n  if x\n    status := E_TIMEOUT\n    endCard(PH_BUSY)\n"), "x", site)),
        ("(b) a block-scope site whose endCard is in a sibling block only", True,
         t(fx("PRI readSectorOnce(s)\n  if x\n    status := E_TIMEOUT\n  if y\n    endCard(PH_READ_IDLE)\n"), "x", site)),
        ("(b) a method-scope site with no endCard anywhere in the method", True,
         t(fx("PRI readSectorOnce(s)\n  if x\n    status := E_TIMEOUT\n"), "x", method_site)),
        ("(b) a method-scope site whose end follows the loop", False,
         t(fx("PRI readSectorOnce(s)\n  repeat 3\n    status := E_TIMEOUT\n    quit\n  endCard(PH_READ_IDLE)\n"), "x", method_site)),
        ("(b) a literal-call end (endAbandonedRead) found", False,
         t(fx("PRI readSectorOnce(s)\n  if x\n    endAbandonedRead(FALSE)\n    status := E_IO_ERROR\n"), "x", lit_site)),
        ("(b) the end before the assignment in the same block", False,
         t(fx("PRI readSectorOnce(s)\n  if x\n    endCard(PH_READ_IDLE)\n    status := E_IO_ERROR\n"), "x", site)),
        ("(b) a stale site-table entry", True, t(fx("PRI readSectorOnce(s)\n  status := SUCCESS\n"), "x", site)),
        ("(b) a listed failure with its endCard", False,
         t(fx("PRI readSectorOnce(s)\n  if x\n    status := E_TIMEOUT\n    endCard(PH_READ_IDLE)\n    return\n"), "x", site)),
        ("(b) a request-level site, status := SUCCESS ignored", False,
         t(fx("PRI readSectorOnce(s)\n  status := SUCCESS\n  if x\n    status := E_IO_ERROR\n"), "x", none_site)),
        ("(b) a failure in a method that is not a data-phase method", False,
         t(fx("PRI f()\n  status := E_TIMEOUT\n"), "x", {})),
        ("(c) a command byte outside frameStart", True, t(fx("PRI f()\n  sp_transfer_8($40 | op)\n"), "x", {})),
        ("(c) the command byte in frameStart", False, t(fx("PRI frameStart(op)\n  echoed := sp_transfer_8($40 | op)\n"), "x", {})),
        ("(d) catchAll from an ordinary method", True, t(fx("PRI f()\n  catchAll(1, 2)\n"), "x", {})),
        ("(d) a second catchAll in the dispatcher's finalisation", True,
         t(good_hdr + "  catchAll(c, s)\n", "x", {})),
        ("(d) the idle flush does not end with catchAll", True,
         t(good_hdr.replace("  catchAll(CMD_NONE, SUCCESS)\n", "  catchAll(CMD_NONE, SUCCESS)\n  x := 2\n", 1), "x", {})),
        ("(d) the hand-back calls readSector", True, t(fx("PRI do_release_card()\n  readSector(0, 1)\n"), "x", {})),
        ("(d) the CMD_STOP arm calls writeSector between handback_active's set and clear", True,
         t(good_hdr + "  handback_active := TRUE\n  writeSector(0, 1)\n  handback_active := FALSE\n", "x", {})),
        ("(d) a writeSector outside that window in the dispatcher", False,
         t(good_hdr + "  writeSector(0, 1)\n", "x", {})),
        ("(d) the fixture's own good shape, a comment and a string", False,
         t(fx("PRI f()\n  ' recoverCard(FALSE) catchAll(1,2)\n  s := @\"recoverToIdle()\"\n"), "x", {})),
    ]
    return run_cases("check_bus_recover_sites", cases)


# ------------------------------------------------------------------------------------------------ main
def main(argv):
    if len(argv) < 2 or argv[1] not in ("cs_raises", "recover_sites"):
        sys.stderr.write("usage: check_bus_lib.py cs_raises|recover_sites [--self-test] [file]\n")
        return 2
    which = argv[1]
    rest = argv[2:]
    if rest[:1] == ["--self-test"]:
        return selftest_cs_raises() if which == "cs_raises" else selftest_recover_sites()
    target = rest[0] if rest else DRIVER
    if not os.path.isfile(target):
        print("check_bus_%s: file not found: %s" % (which, target))
        return 1
    with open(target, encoding="utf-8", errors="replace") as f:
        text = f.read()
    label = DRIVER_LABEL if not rest else target
    hits = scan_cs_raises(text, label) if which == "cs_raises" else scan_recover_sites(text, label)
    name = "check_bus_cs_raises" if which == "cs_raises" else "check_bus_recover_sites"
    if hits:
        for h in hits:
            print("  " + h)
        print("%s: FAIL -- %d hit(s)" % (name, len(hits)))
        return 1
    print("%s: clean" % name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
