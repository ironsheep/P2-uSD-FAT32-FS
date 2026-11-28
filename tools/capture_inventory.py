#!/usr/bin/env python3
"""The gate between acquiring bus captures and analysing them: is the set complete and valid?

WHAT IT DECIDES
---------------
Given the transcripts of a bench run and the scenario table, it lists one row per capture the
audit expects and gives each a status and the reason for it:

    VALID               the capture exists and every check below holds
    INVALID             the capture exists; the reason names the FIRST check that failed
    MISSING             no capture for the row in any transcript
    NOT RUN BY DESIGN   the table marks the catalog row N/A, or the vehicle scored the capture
                        NOT RUN (a vehicle NOT RUN whose reason is a failed setup is INVALID
                        instead: a run that could not start proved nothing)

The expectations come from DOCs/Plans/V1.8.0-BUS-AUDIT-SCENARIOS.md and from the one-shot arm
list below, never from the captures. A row the table expects with no capture is MISSING; it is
never dropped. A capture no row expects is listed as unmatched and is not graded.

THE CHECKS, IN ORDER (the first failure is the reason)
------------------------------------------------------
Recorder captures (diagnostic-tests/SD_bus_transaction_audit.spin2, one per REC CAPTURE label):
  1. integrity   the REC META and REC RING blocks arrived with every row (rec_extract reports
                 holes and out-of-order rows), the REC1 magic is there, no segment was lost to a
                 hole, and a wrapped ring was dumped whole. The recorder transmits no digest of
                 its own, so row completeness is its integrity.
  2. health      REC READING / REC HEALTH / REC ANSWER lines exist for the label's seq; the
                 recorder finished (stage 10, done 1); nothing outside the ring changed; the
                 window froze by the party the window names (a watcher window that degraded to
                 FULL is invalid); the call began inside the guard's segment where there is a
                 guard; the label's half-period is the driver's for its clock (4 at high speed).
  3. decode      every segment still in the ring decodes.
  4. order       the command-bearing transactions, in wire order, match the table's expected
                 wire order for the row and the window (see WIRE ORDER).
  5. answer      status, count and hook count equal the table's known answer, the bytes match
                 where the table says so, the scenario's aux value holds, and every 512-byte
                 payload on the wire has a CRC-16 the vehicle printed.

One-shot captures (diagnostic-tests/SD_bus_capture.spin2 with -D NEIGHBOUR_56 -D EXPORT_CAP,
one [[CAP-BEGIN]] block each):
  1. digest      cap_extract.verify_block: sequence, per-line CRC-16, trailer, CRC-32, and the
                 header's sample count equals the payload.
  2. health      the guard is intact; a patterned arm's fixture stamp is 0; the high-speed arm
                 did not print DECLINED; no gate FAIL; the gates the arm defines (G1 and G5 on
                 the read and write seams) read PASS.
  3. decode      cap_decode accepts it.
  4. order       the command-bearing transactions equal the arm's list.
  5. answer      read and write seams: the decoded payload equals the position stamp
                 (cap_measure.STAMPS["v2"], the PATTERN_LBA sector) and its data CRC is OK; the
                 write seam's data response is accepted. The init-clocks arm needs its 80
                 dummy clocks.

WIRE ORDER
----------
The table's "Expected wire order" cell is prose. shape_tokens() reads it left to right for the
commands it names (cmd(N), REG(N, n), APP = CMD55, R1 body = CMD17, W1 body = CMD24, S1 =
CMD13, CMDN) and drops a "no CMD13" clause. The decoder frames one command per CS-low
envelope, so a command that continues an envelope (ACMD41 after CMD55, a mid-stream CMD12
after CMD18) is not a separate transaction; the projection removes it. Consecutive CMD0 and
CMD55 repeats (retries, ACMD41 polls) collapse to one. A guard CMD13 leads every row that has
a guard. Then, by window:
    FULL, FULLB   a row the table says fits (no HEAD or MID window): equals the whole list;
                  otherwise a non-empty tail of it
    HEAD          a prefix of it, the guard and the call's first command at least
    MID           any contiguous run of it, possibly empty
    Q1            nothing is demanded: what an idle worker sends is the question
    INIT, I15     the init windows (table 6.2): FLUSH equals [12]; NEXT1 is a prefix of its
                  commands; the L windows and FULL may hold only commands the table names for
                  the init as a whole, because the table says their positions are predictions.

Run:  python3 tools/capture_inventory.py tools/logs/SD_bus_transaction_audit_*.log tools/logs/SD_bus_capture_*.log
      python3 tools/capture_inventory.py DIR [DIR ...] --json
Exit: 0 when every expected row is VALID or NOT RUN BY DESIGN, 1 otherwise, 2 for bad usage or
a scenario table this tool cannot read.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cap_decode  # noqa: E402
import cap_extract  # noqa: E402
import cap_measure  # noqa: E402
import cap_synth  # noqa: E402
import rec_extract  # noqa: E402

VALID = "VALID"
INVALID = "INVALID"
MISSING = "MISSING"
NOT_RUN = "NOT RUN BY DESIGN"

DEFAULT_TABLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "DOCs", "Plans", "V1.8.0-BUS-AUDIT-SCENARIOS.md")

# The scenarios that run with no guard CMD13 before the call (the table, section 2 step 4).
NO_GUARD = ("Q1", "INIT", "I15")
# Windows frozen by this cog when the call returns; every other window is the watcher's.
CALLER_WINDOWS = ("FULL", "FULLB")
# The ring's active-bus length is in the label's reading; a wrapped ring is dumped whole.
HS_HP = 4
SPI_HAS_TAIL = (55, 0)                      # commands whose consecutive repeats collapse
SETUP_FAILED_PREFIX = "SETUP failed"

# The recorder arms of the run table (section 1): letter, label arm, MHz, table section,
# whether the rows are the AUDIT_EXTRA_PATHS table.
RECORDER_ARMS = (
    ("A", "DEFAULT", 320, "6.1", False),
    ("B", "DEFAULT", 250, "6.1", False),
    ("C", "HOOKS", 320, "6.3", False),
    ("C+", "HOOKS", 320, "6.3", True),
    ("D", "HS", 320, "6.4", False),
)


class TableError(Exception):
    """The scenario table cannot be read as the inventory's source of expectations."""


# ---------------------------------------------------------------------------
# The scenario table
# ---------------------------------------------------------------------------
def split_cells(line):
    """The cells of one markdown table row; a pipe escaped with a backslash stays in its cell."""
    parts = re.split(r"(?<!\\)\|", line.strip())
    if parts and parts[0].strip() == "":
        parts = parts[1:]
    if parts and parts[-1].strip() == "":
        parts = parts[:-1]
    return [p.strip().replace("\\|", "|") for p in parts]


def clean_id(cell):
    return re.sub(r"[`*]", "", cell).strip()


RE_RETIRED = re.compile(r"\((DISABLED|REMOVED)\b[^)]*\)")


class Tok(object):
    """One command named by an expected-wire-order cell."""

    def __init__(self, cmd, kind, cond=False):
        self.cmd = cmd
        self.kind = kind                    # cmd | app | body | s1 | x
        self.cond = cond                    # "if CRC checking is on"


TOKEN_RE = re.compile(r"@(\d+)(c?)@|\bAPP\b|\bR1 body\b|\bW1\b|\bS1\b|\bCMD(\d+)\b")


def shape_tokens(text):
    """The commands an expected-wire-order cell names, in order (see WIRE ORDER)."""
    t = re.sub(r"\*\*|`", "", text)
    if re.match(r"\s*none", t):
        return []
    t = re.sub(r"no CMD13", " ", t)
    t = re.sub(r"cmd\((\d+)[^)]*\)( if CRC checking)?",
               lambda m: " @%s%s@ " % (m.group(1), "c" if m.group(2) else ""), t)
    t = re.sub(r"REG\((\d+),[^)]*\)", r" @\1@ ", t)
    t = re.sub(r"\([^()]*\)", " ", t)
    out = []
    for m in TOKEN_RE.finditer(t):
        word = m.group(0)
        if m.group(1):
            out.append(Tok(int(m.group(1)), "cmd", bool(m.group(2))))
        elif word == "APP":
            out.append(Tok(55, "app"))
        elif word == "R1 body":
            out.append(Tok(17, "body"))
        elif word == "W1":
            out.append(Tok(24, "body"))
        elif word == "S1":
            out.append(Tok(13, "s1"))
        else:
            out.append(Tok(int(m.group(3)), "x"))
    return out


def project(tokens, crc_checking=None):
    """The commands the decoder frames as envelope leaders: a command that continues the CS-low
    envelope of the one before it is not a transaction of its own."""
    out = []
    prev = None
    for tok in tokens:
        if tok.cond and crc_checking == 0:
            continue
        continues = prev is not None and (
            (prev.kind == "cmd" and prev.cmd == 55 and tok.kind == "cmd" and tok.cmd == 41)
            or (prev.kind == "cmd" and prev.cmd == 18 and tok.kind == "x" and tok.cmd == 12))
        if not continues:
            out.append(tok.cmd)
        prev = tok
    return out


def collapse(seq):
    out = []
    for cmd in seq:
        if out and out[-1] == cmd and cmd in SPI_HAS_TAIL:
            continue
        out.append(cmd)
    return out


class ScenarioDef(object):
    def __init__(self, sid, row, calls, answer, wire, active, windows):
        self.sid = sid
        self.row = row
        self.calls = calls
        self.answer = answer
        self.wire = wire
        self.active = active
        self.windows = windows
        self.tokens = shape_tokens(wire)
        # A scenario that needs a HEAD or MID window is one the ring cannot hold whole.
        self.fits = not any(w in ("HEAD", "MID") for w in windows)


class Table(object):
    def __init__(self):
        self.reps = None
        self.arms = {}                      # (section, extra) -> [ScenarioDef]
        self.init_windows = {}              # window name -> wire cell text
        self.na_rows = []                   # (id, reason)
        self.retired = []                   # (id, mark): rows the vehicle no longer captures
        self.run_counts = {}                # arm letter -> captures the run table promises
        self.warnings = []


def read_tables(lines):
    """[(section, extra, header, rows)] for every markdown table; section is the number in the
    nearest heading, extra is set under the 'Extra captures' paragraph."""
    tables = []
    section = ""
    extra = False
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^#{2,4}\s+(\d+(?:\.\d+)?)\.?\s", line)
        if m:
            section = m.group(1)
            extra = False
        elif "Extra captures" in line:
            extra = True
        if line.lstrip().startswith("|") and i + 1 < len(lines) and \
                re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            header = split_cells(line)
            rows = []
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(split_cells(lines[i]))
                i += 1
            tables.append((section, extra, header, rows))
            continue
        i += 1
    return tables


def parse_scenarios(path):
    with open(path, "r", errors="replace") as handle:
        lines = handle.read().splitlines()
    table = Table()
    text = "\n".join(lines)
    m = re.search(r"\*\*Repeat count:\*\*\s*(\d+)", text)
    if not m:
        raise TableError("no '**Repeat count:** N' statement in %s" % path)
    table.reps = int(m.group(1))

    raw = {}
    for section, extra, header, rows in read_tables(lines):
        if section == "1" and header[:1] == ["Arm"]:
            for cells in rows:
                lm = re.match(r"^(C\+|[A-D])(?=[,\s])", clean_id(cells[0]))
                if lm and len(cells) > 2 and cells[2].strip().isdigit():
                    table.run_counts[lm.group(1)] = int(cells[2])
        elif section in ("6.1", "6.3", "6.4") and len(header) >= 7 and header[0] == "id":
            raw[(section, extra)] = rows
        elif section == "6.2" and header[:1] == ["Window"]:
            for cells in rows:
                for name in re.split(r"[,\s]+", clean_id(cells[0])):
                    if name:
                        table.init_windows[name] = cells[2]
        elif section == "7" and header[:2] == ["Row", "Status"]:
            for cells in rows:
                if clean_id(cells[1]).startswith("N/A"):
                    for rid in re.split(r"[,\s]+", clean_id(cells[0])):
                        if rid:
                            table.na_rows.append((rid, cells[2] if len(cells) > 2 else ""))

    base = {}
    for key, rows in raw.items():
        defs = []
        for cells in rows:
            if len(cells) < 7:
                raise TableError("a scenario row has %d cells, not 7: %r" % (len(cells), cells[:1]))
            # "RV6 (DISABLED in the vehicle)" or "RV7-R (REMOVED from the vehicle)": the vehicle
            # no longer captures the row, so no log is expected for it and none is MISSING.
            rm = RE_RETIRED.search(cells[0])
            if rm:
                table.retired.append((clean_id(cells[0][:rm.start()]), rm.group(1)))
                continue
            windows = [w for w in re.split(r"[,\s]+", clean_id(cells[6])) if w]
            ids = [i for i in re.split(r"[,\s]+", clean_id(cells[0])) if i]
            for sid in ids:
                defs.append(ScenarioDef(sid, clean_id(cells[1]), cells[2], cells[3], cells[4],
                                        cells[5], windows))
            if len(ids) > 1:
                defs[-len(ids):] = [("expand", i) for i in ids]
        table.arms[key] = defs
        if key == ("6.1", False):
            base = {d.sid: d for d in defs if isinstance(d, ScenarioDef)}
    # A row naming several scenarios ("R1, W1" as arm A) takes each one's definition from arm A.
    for key, defs in table.arms.items():
        out = []
        for item in defs:
            if isinstance(item, tuple):
                if item[1] not in base:
                    raise TableError("%s names %s, which arm A does not define" % (key, item[1]))
                out.append(base[item[1]])
            else:
                out.append(item)
        table.arms[key] = out
    if not table.arms:
        raise TableError("no scenario tables (sections 6.1, 6.3, 6.4) in %s" % path)
    return table


# ---------------------------------------------------------------------------
# The one-shot arms
# ---------------------------------------------------------------------------
class OneShot(object):
    def __init__(self, name, flags, tokens, clocks, commands, gates=(), hs=False,
                 payload=None, fixstamp=False, min_dummy=0):
        self.name = name
        self.flags = flags                  # the -D flags beyond NEIGHBOUR_56 and EXPORT_CAP
        self.tokens = frozenset(tokens)     # arm= tokens beyond the layout, export and clock
        self.clocks = clocks
        self.commands = commands
        self.gates = gates                  # gates that must read PASS
        self.hs = hs
        self.payload = payload              # "read" | "write" | None
        self.fixstamp = fixstamp
        self.min_dummy = min_dummy


# The read seams are PROBE_STAMPED: they read LBA 100_000 with no write before it. A PATTERN_LBA
# read follows its own stamp write, so the card is still programming and the window ends before
# the data phase (at 320 MHz no token arrives inside it; at 250 the data phase is cut), and the vehicle
# gives G1 no known answer. PROBE_STAMPED emits no fixstamp= field. The answer check (the decoded
# payload equals the position stamp) proves the fixture from the wire, so it needs a write-seam
# arm to have stamped the sector earlier in the visit.
ONE_SHOT_ARMS = (
    OneShot("read seam", "-D PROBE_STAMPED", {"PROBE_STAMPED"}, (320, 250), [17, 13],
            gates=("G1", "G5"), payload="read"),
    OneShot("read seam, high speed", "-D PROBE_STAMPED -D FSPI_HS", {"PROBE_STAMPED"}, (320,),
            [17, 13], gates=("G1", "G5"), hs=True, payload="read"),
    OneShot("write seam", "-D PATTERN_LBA -D WRITE_CAPTURE", {"PATTERN_LBA", "WRITE_CAPTURE"},
            (320, 250), [24], gates=("G1", "G5"), payload="write", fixstamp=True),
    OneShot("write end", "-D PATTERN_LBA -D WRITE_CAPTURE -D ARM_AT_BUSY_RELEASE",
            {"PATTERN_LBA", "WRITE_CAPTURE", "ARM_AT_BUSY_RELEASE"}, (320, 250), [13],
            fixstamp=True),
    # The window opens on the first dummy-clock rise, so the decoder counts 79 of the 80.
    OneShot("init clocks", "-D ARM_AT_INIT_CLOCKS", {"ARM_AT_INIT_CLOCKS"}, (320, 250), [12],
            min_dummy=79),
)
ONE_SHOT_BASE = {"EXPORT_CAP", "NEIGHBOUR_56"}
CLOCK_250_TOKENS = {"SD_TEST_CLK_250", "SYSCLK_250"}
RE_HS_LINE = re.compile(r"high-speed arm:\s*(ACTIVE|DECLINED)")


def oneshot_arm_for(header, hs_state):
    """(OneShot, MHz) for a block's header, or (None, reason)."""
    tokens = set((header.get("arm") or "").split("+"))
    try:
        mhz = int(header.get("sysclk", "0")) // 1_000_000
    except ValueError:
        return None, "sysclk %r is not a number" % header.get("sysclk")
    # The 250 MHz build names its clock symbol in arm=: SD_TEST_CLK_250, the family every program
    # takes its clock from, or SYSCLK_250, the name the vehicle printed before that family.
    if mhz == 250:
        if not tokens & CLOCK_250_TOKENS:
            return None, "sysclk 250 MHz without the SD_TEST_CLK_250 token in arm="
        tokens -= CLOCK_250_TOKENS
    if not ONE_SHOT_BASE <= tokens:
        return None, "arm=%s lacks EXPORT_CAP and NEIGHBOUR_56" % header.get("arm")
    rest = tokens - ONE_SHOT_BASE - {"CAPTURE"}
    for spec in ONE_SHOT_ARMS:
        if spec.tokens == rest and (spec.hs == (hs_state is not None)) and mhz in spec.clocks:
            return spec, mhz
    return None, "no expected one-shot arm has arm=%s at %d MHz%s" % (
        header.get("arm"), mhz, " with the high-speed line" if hs_state else "")


# ---------------------------------------------------------------------------
# Reading a transcript
# ---------------------------------------------------------------------------
def parse_fields(text):
    """key=value words; digits and underscores are a number, $hex is a number, else text."""
    out = {}
    for word in text.split():
        if "=" not in word:
            continue
        key, value = word.split("=", 1)
        if re.match(r"^-?[0-9][0-9_]*$", value):
            out[key] = int(value.replace("_", ""))
        elif re.match(r"^\$[0-9A-Fa-f_]+$", value):
            out[key] = int(value[1:].replace("_", ""), 16)
        else:
            out[key] = value
    return out


RE_REC_LINE = re.compile(r"REC (READING|HEALTH|ANSWER)\s+(.*?)\s*$")
RE_SETUP = re.compile(r"REC SETUP arm=(\S+)\s+(.*?)\s*$")
RE_TEST = re.compile(r"\* Test #\d+: (\S+) rep (\d+) (\S+?):")
RE_NOT_RUN = re.compile(r"-> NOT RUN: (.*?)\s*$")


class LogScan(object):
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        with open(path, "r", errors="replace") as handle:
            self.lines = handle.readlines()
        self.setup = None
        self.hs_state = None
        self.recorder = []                  # (label, chunk lines)
        self.blocks = []
        self.truncated = []
        self.not_run = []                   # (id, rep, win, reason)
        for raw in self.lines:
            m = RE_SETUP.search(raw)
            if m and self.setup is None:
                self.setup = parse_fields("arm=" + m.group(1) + " " + m.group(2))
            m = RE_HS_LINE.search(raw)
            if m:
                self.hs_state = m.group(1)
        pending = None
        for raw in self.lines:
            m = RE_TEST.search(raw)
            if m:
                pending = (m.group(1), int(m.group(2)), m.group(3))
                continue
            m = RE_NOT_RUN.search(raw)
            if m and pending:
                self.not_run.append(pending + (m.group(1),))
                pending = None
        if any("REC CAPTURE" in line for line in self.lines):
            self.recorder = [(lab, chunk) for lab, chunk in
                             rec_extract.split_captures(self.lines) if lab is not None]
        self.blocks, self.truncated = cap_extract.scan(self.lines)


# ---------------------------------------------------------------------------
# Checking a recorder capture
# ---------------------------------------------------------------------------
def is_prefix(small, big):
    return big[:len(small)] == small


def is_suffix(small, big):
    return len(small) <= len(big) and big[len(big) - len(small):] == small


def is_slice(small, big):
    if not small:
        return True
    return any(big[i:i + len(small)] == small for i in range(len(big) - len(small) + 1))


def commands_of(segments, w_target=-1):
    """The command indices of every command-bearing transaction, segment by segment.

    A watcher window's expectation is about the segment the watcher froze in and those after
    it (w_target is that segment's index); the ring also holds earlier segments, such as the
    tail of a CMD12 quiesce, which are not part of the window. A FULL or caller window has
    w_target -1 and reads the whole ring."""
    out = []
    for seg in segments:
        if isinstance(w_target, int) and w_target >= 0 and seg.index < w_target:
            continue
        if seg.decoded is None:
            continue
        for txn in seg.decoded.transactions:
            if txn.command is not None:
                out.append(txn.command)
    return out


def union_commands(texts):
    out = set()
    for text in texts:
        out.update(t.cmd for t in shape_tokens(text))
    return out


def init_order_problem(table, sid, win, got):
    names = table.init_windows
    for need in ("FLUSH", "NEXT1"):
        if need not in names:
            raise TableError("section 6.2 has no %s row" % need)
    l_texts = [text for name, text in names.items() if name.startswith("L")]
    all_texts = list(names.values())
    if sid == "I15":
        allowed = union_commands(all_texts) | {17}
        what = "the init sequence and the SPI ceiling probe"
    elif win == "FLUSH":
        want = project(shape_tokens(names["FLUSH"]))
        return None if got == want else "FLUSH window holds commands %s, the table gives %s" % (
            got, want)
    elif win == "NEXT1":
        want = collapse(project(shape_tokens(names["NEXT1"])))
        if got and is_prefix(collapse(got), want):
            return None
        return "NEXT1 window holds commands %s, not a non-empty prefix of %s" % (got, want)
    elif win.startswith("L"):
        allowed = union_commands(l_texts)
        what = "the long init segment"
    else:
        allowed = union_commands(all_texts)
        what = "the init sequence"
    extra = [c for c in got if c not in allowed]
    if extra:
        return "%s window holds CMD%s, which the table does not name for %s" % (
            win, extra[0], what)
    return None


def order_problem(table, sdef, win, got, crc_checking):
    sid = sdef.sid
    if sid == "Q1":
        return None
    if sid in ("INIT", "I15"):
        return init_order_problem(table, sid, win, got)
    want = ([] if sid in NO_GUARD else [13]) + project(sdef.tokens, crc_checking)
    want = collapse(want)
    got = collapse(got)
    if win in CALLER_WINDOWS:
        if sdef.fits:
            ok = got == want
            how = "equal"
        else:
            ok = (bool(got) or not want) and is_suffix(got, want)
            how = "a non-empty tail of"
    elif win == "HEAD":
        ok = is_prefix(got, want) and len(got) >= min(2, len(want))
        how = "a prefix, guard and first command at least, of"
    else:
        ok = is_slice(got, want)
        how = "a contiguous run of"
    if ok:
        return None
    return "decoded commands %s are not %s the expected %s" % (got, how, want)


def answer_problem(sdef, ans, segments):
    sid = sdef.sid
    if sid == "Q1":
        return None
    if ans is None:
        return "no REC ANSWER line"
    text = sdef.answer
    status, expect = ans.get("status"), ans.get("expect")
    m = re.search(r"status (-?\d+)", text) or re.search(r"\((-\d+)\)", text)
    if m and expect != int(m.group(1)):
        return "the vehicle expects status %s, the table says %s" % (expect, m.group(1))
    if "status < 0" in text:
        if not (isinstance(status, int) and status < 0):
            return "status %s, the table wants < 0" % status
    elif status != expect:
        return "status %s, expected %s" % (status, expect)
    m = re.search(r"count (\d+)", text)
    if m and ans.get("count") != int(m.group(1)):
        return "count %s, the table says %s" % (ans.get("count"), m.group(1))
    m = re.search(r"errs (\d+)", text)
    if m and ans.get("errs") != int(m.group(1)):
        return "errs %s, the table says %s" % (ans.get("errs"), m.group(1))
    if "reference" in text and ans.get("match") != 1:
        return "match=%s: the bytes do not equal the reference" % ans.get("match")
    aux = ans.get("aux")
    aux_rule = {"SP1": (aux == 1, "aux %s: high speed is not active after SP1" % aux),
                "SP2": (aux == 0, "aux %s: high speed is still active after SP2" % aux),
                "SP3": (aux == 0, "aux %s: the re-init after SP3 did not return 0" % aux),
                "LC1": (aux == 0, "aux %s: the re-init after LC1 did not return 0" % aux),
                "I15": (isinstance(aux, int) and aux & 0x20,
                        "aux %s: CW_SPI_UNVALIDATED ($20) is not set" % aux)}
    if sid in aux_rule and not aux_rule[sid][0]:
        return aux_rule[sid][1]
    if "crc16" in text:
        known = {ans.get(k) for k in ("crc16", "crc16_2", "crc16_3") if ans.get(k)}
        for seg in segments:
            if seg.decoded is None:
                continue
            for txn in seg.decoded.transactions:
                if txn.payload is not None and len(txn.payload) == 512 and known:
                    got = cap_synth.crc16_ccitt_zero(txn.payload)
                    if got not in known:
                        return "wire payload CRC-16 $%04X is none of the vehicle's %s" % (
                            got, sorted("$%04X" % k for k in known))
    return None


def hp_problem(sdef, label):
    sid = sdef.sid
    if sid in ("INIT", "I15", "SP1"):
        return None
    clk, hp, speed = label.get("clk"), label.get("hp"), label.get("speed")
    if not isinstance(clk, int) or not isinstance(hp, int):
        return "the label has no numeric clk and hp"
    want = HS_HP if speed == "high" else rec_extract.driver_hp(clk)
    if hp != want:
        return "label hp=%s, the driver's half-period for speed=%s at %d MHz is %d" % (
            hp, speed, clk // 1_000_000, want)
    return None


def window_outlives_segment(win, label, segs, reading):
    """The reason a long watcher window could not exist, or None.

    A window Lnnnn freezes nnnn us after the segment it watches opened. If that segment closes
    first, the call returns and the caller freezes the ring, which then holds what FULL holds
    (scenario table 6.2). That is NOT RUN BY DESIGN only when the capture proves it: the caller
    froze it, and the last segment's whole span, from its start to its last edge, is shorter
    than the window's position. Any other caller freeze of a watcher window is a watcher that
    failed, and stays INVALID."""
    m = re.match(r"^L(\d+)$", win or "")
    if not m or reading.get("frozen_by") != "caller" or not segs:
        return None
    try:
        clk = int(str(label.get("clk", "0")).replace("_", ""))
    except ValueError:
        return None
    last = segs[-1]
    if not clk or last.start_ct is None or last.last_ct is None:
        return None
    span_us = ((last.last_ct - last.start_ct) & 0xFFFFFFFF) / (clk / 1_000_000.0)
    want_us = int(m.group(1))
    if span_us >= want_us:
        return None
    return ("window %s: the segment it watches lasted %.0f us at %d MHz and closed before %d us, "
            "so the call returned first and FULL holds the tail" % (
                win, span_us, clk // 1_000_000, want_us))


def check_recorder(table, row, label, chunk, setup):
    """(status, reason) for one recorder capture against its row."""
    sdef, win = row.sdef, row.win
    dumps = rec_extract.parse_dumps(chunk)
    fields = {}
    for raw in chunk:
        m = RE_REC_LINE.search(raw)
        if m:
            f = parse_fields(m.group(2))
            if f.get("seq") == label.get("seq"):
                fields[m.group(1)] = f
    # 1. integrity
    for head in (rec_extract.HEAD_META, rec_extract.HEAD_RING):
        if head not in dumps:
            return INVALID, "integrity: the %s block is missing from the transcript" % head
        dump = dumps[head]
        if dump.holes():
            return INVALID, "integrity: %s has lost rows at %s" % (
                head, ", ".join("$%05X+%d" % h for h in dump.holes()[:4]))
        if dump.disorder:
            return INVALID, "integrity: %s has %d rows out of order" % (head, len(dump.disorder))
    reading = fields.get("READING")
    if reading is None:
        return INVALID, "health: no REC READING line for seq %s" % label.get("seq")
    health = fields.get("HEALTH")
    if health is None:
        return INVALID, "health: no REC HEALTH line for seq %s" % label.get("seq")
    try:
        meta, ring, segs, _ = rec_extract.build(dumps, label.get("hp"))
        layout = rec_extract.layout_for(meta)
    except rec_extract.RecError as exc:
        return INVALID, "integrity: %s" % exc
    for seg in segs:
        if seg.status in ("table row lost", "ring rows lost", "beyond the dumped range"):
            return INVALID, "integrity: segment %d is %s" % (seg.index, seg.status)
    if reading.get("wrapped") == 1 and reading.get("ring_dump") != meta.ring_bytes:
        return INVALID, "integrity: the ring wrapped but %s of %d bytes were dumped" % (
            reading.get("ring_dump"), meta.ring_bytes)
    declared = dumps[rec_extract.HEAD_RING].declared
    if declared is not None and declared != reading.get("ring_dump"):
        return INVALID, "integrity: the RING heading declares %d bytes, the reading says %s" % (
            declared, reading.get("ring_dump"))
    if meta.segs_closed != reading.get("segs"):
        return INVALID, "integrity: META holds %d closed segments, the reading says %s" % (
            meta.segs_closed, reading.get("segs"))
    # 2. health
    if reading.get("stage") != 10 or reading.get("done") != 1:
        return INVALID, "health: recorder stage=%s done=%s, not frozen and finished" % (
            reading.get("stage"), reading.get("done"))
    if health.get("guard_changed") or health.get("table_changed") or \
            health.get("cog7_stack") != 1:
        return INVALID, "health: guard_changed=%s table_changed=%s cog7_stack=%s" % (
            health.get("guard_changed"), health.get("table_changed"), health.get("cog7_stack"))
    wanted_by = "caller" if win in CALLER_WINDOWS else "watcher"
    if reading.get("frozen_by") != wanted_by:
        short = window_outlives_segment(win, label, segs, reading)
        if short:
            return NOT_RUN, short
        return INVALID, "health: window %s was frozen by %s, not the %s (it degraded to FULL)" % (
            win, reading.get("frozen_by"), wanted_by)
    if sdef.sid not in NO_GUARD and reading.get("guard_joined") != 1:
        return INVALID, "health: the call did not begin inside the guard's segment"
    problem = hp_problem(sdef, label)
    if problem:
        return INVALID, "health: " + problem
    if row.vlabel == "HS" and sdef.sid != "SP1" and label.get("speed") != "high":
        return INVALID, "health: high speed not active (speed=%s)" % label.get("speed")
    # 3. decode
    rec_extract.decode_segments(meta, segs, layout)
    for seg in segs:
        if seg.samples is not None and seg.decode_error:
            return INVALID, "decode: segment %d: %s" % (seg.index, seg.decode_error)
    # 4. order
    crc_on = setup.get("crc_checking") if setup else None
    w_target = reading.get("w_target", -1) if wanted_by == "watcher" else -1
    problem = order_problem(table, sdef, win, commands_of(segs, w_target), crc_on)
    if problem:
        return INVALID, "order: " + problem
    # 5. answer
    problem = answer_problem(sdef, fields.get("ANSWER"), segs)
    if problem:
        return INVALID, "answer: " + problem
    return VALID, "all checks hold"


# ---------------------------------------------------------------------------
# Checking a one-shot capture
# ---------------------------------------------------------------------------
def parse_gates(text):
    out = {}
    for item in (text or "").split(","):
        if ":" in item:
            k, v = item.split(":", 1)
            out[k] = v
    return out


def check_oneshot(spec, block, hs_state, truncated=False):
    """(status, reason) for one [[CAP-BEGIN]] block."""
    header = block["header"]
    if truncated:
        return INVALID, "digest: the block opened and never reached [[CAP-END]]"
    try:
        payload = cap_extract.verify_block(block)
    except cap_extract.CapError as exc:
        return INVALID, "digest: %s" % exc
    if header.get("samples", "").isdigit() and int(header["samples"]) != len(payload):
        kind = header.get("payload", "samples")
        if kind == "samples":
            return INVALID, "digest: the header declares %s samples, the payload is %d bytes" % (
                header["samples"], len(payload))
    if header.get("guard", "intact") != "intact":
        return INVALID, "health: guard=%s" % header.get("guard")
    if spec.fixstamp and header.get("fixstamp") != "0":
        return INVALID, "health: fixstamp=%s, the card does not hold the position stamp" % (
            header.get("fixstamp"))
    if spec.hs and hs_state != "ACTIVE":
        return INVALID, "health: high speed not active (the arm printed %s)" % (
            hs_state or "no high-speed line")
    gates = parse_gates(header.get("gates"))
    for name, verdict in sorted(gates.items()):
        if verdict == "FAIL":
            return INVALID, "health: gate %s FAIL" % name
    for name in spec.gates:
        if gates.get(name) != "PASS":
            return INVALID, "health: gate %s is %s, wanted PASS" % (name, gates.get(name))
    try:
        if header.get("payload") == cap_extract.CAP_PAYLOAD_EVENTS:
            payload = cap_decode.Capture.expand_events(payload, int(header["samples"]))
        capture = cap_decode.Capture(block.get("name", "capture"), header, payload)
        result = cap_decode.decode(capture)
    except (cap_decode.DecodeError, KeyError, ValueError) as exc:
        return INVALID, "decode: %s" % exc
    got = [t.command for t in result.transactions if t.command is not None]
    if got != spec.commands:
        return INVALID, "order: decoded commands %s, the arm expects %s" % (got, spec.commands)
    if spec.min_dummy:
        dummy = sum(len(r) for r in result.deselected_runs)
        if dummy < spec.min_dummy:
            return INVALID, "answer: %d CS-high dummy clocks decoded, at least %d expected" % (
                dummy, spec.min_dummy)
    if spec.payload:
        wire = result.read_transactions() if spec.payload == "read" else \
            result.write_transactions()
        wire = [t for t in wire if t.payload is not None]
        if not wire:
            return INVALID, "answer: no %s payload decoded" % spec.payload
        txn = wire[0]
        if txn.payload != cap_measure.STAMPS["v2"]:
            return INVALID, "answer: the decoded payload is not the position stamp"
        if not txn.phase("data-crc").detail["crc_ok"]:
            return INVALID, "answer: the data CRC-16 on the wire is bad"
        if spec.payload == "write":
            resp = txn.phase("data-response")
            if resp is None or not resp.detail["accepted"]:
                return INVALID, "answer: the card did not accept the block"
    return VALID, "all checks hold"


# ---------------------------------------------------------------------------
# Expected rows and the inventory
# ---------------------------------------------------------------------------
class Row(object):
    def __init__(self, kind, arm, sid, win, clk, rep, sdef=None, vlabel=None, spec=None,
                 reason=""):
        self.kind = kind                    # rec | oneshot | na
        self.arm = arm
        self.sid = sid
        self.win = win
        self.clk = clk
        self.rep = rep
        self.sdef = sdef
        self.vlabel = vlabel
        self.spec = spec
        self.status = MISSING
        self.reason = reason or "no capture in any transcript"
        self.source = ""

    def key(self):
        return (self.vlabel, self.clk, self.sid, self.win, self.rep)

    def as_dict(self):
        return {"status": self.status, "arm": self.arm, "scenario": self.sid,
                "window": self.win, "clock_mhz": self.clk, "repeat": self.rep,
                "reason": self.reason, "source": self.source}


def expected_rows(table, include_extra=True, oneshot_reps=2, recorder=True, oneshot=True):
    rows = []
    if recorder:
        for letter, vlabel, clk, section, extra in RECORDER_ARMS:
            if extra and not include_extra:
                continue
            defs = table.arms.get((section, extra))
            if defs is None:
                continue
            for sdef in defs:
                for win in sdef.windows:
                    for rep in range(1, table.reps + 1):
                        rows.append(Row("rec", letter, sdef.sid, win, clk, rep, sdef, vlabel))
    if oneshot:
        for spec in ONE_SHOT_ARMS:
            for clk in spec.clocks:
                for rep in range(1, oneshot_reps + 1):
                    rows.append(Row("oneshot", "one-shot", spec.name, "-", clk, rep,
                                    vlabel="ONE-SHOT", spec=spec))
    if recorder:
        for rid, why in table.na_rows:
            rows.append(Row("na", "table", rid, "-", None, None, reason="N/A in the table: " + why))
            rows[-1].status = NOT_RUN
    return rows


def check_counts(table, rows):
    """The run table (section 1) promises a capture count per arm; the expanded rows must agree."""
    problems = []
    count = {}
    for r in rows:
        if r.kind == "rec":
            count[r.arm] = count.get(r.arm, 0) + 1
    count["C+"] = count.get("C+", 0) + count.get("C", 0)
    for letter, promised in sorted(table.run_counts.items()):
        if letter in count and count[letter] != promised:
            problems.append("arm %s: the run table promises %d captures, the scenario rows give %d"
                            % (letter, promised, count[letter]))
    return problems


def gather_files(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted(os.path.join(p, f) for f in os.listdir(p) if f.endswith(".log"))
        else:
            files.append(p)
    return files


class Outcome(object):
    def __init__(self, status, reason, source):
        self.status, self.reason, self.source = status, reason, source


def inventory(table, files, include_extra=True, oneshot_reps=2, recorder=True, oneshot=True):
    rows = expected_rows(table, include_extra, oneshot_reps, recorder, oneshot)
    problems = check_counts(table, rows) if recorder else []
    unmatched = []
    rec_pool = {}
    one_pool = {}
    row_by_key = {r.key(): r for r in rows if r.kind == "rec"}

    for path in files:
        scan = LogScan(path)
        arm_setup = scan.setup
        for label, chunk in scan.recorder:
            mhz = label["clk"] // 1_000_000 if isinstance(label.get("clk"), int) else None
            key = (label.get("arm"), mhz, label.get("id"), label.get("win"), label.get("rep"))
            row = row_by_key.get(key)
            if row is None:
                unmatched.append({"source": scan.name, "what": "recorder seq=%s %s" % (
                    label.get("seq"), " ".join("%s=%s" % kv for kv in sorted(label.items())
                                              if kv[0] in ("id", "arm", "clk", "win", "rep"))),
                    "why": "no expected row has this arm, clock, id, window and repeat"})
                continue
            status, reason = check_recorder(table, row, label, chunk, arm_setup)
            rec_pool.setdefault(key, []).append(Outcome(status, reason, scan.name))
        for sid, rep, win, reason in scan.not_run:
            mhz = arm_setup["clk"] // 1_000_000 if arm_setup and \
                isinstance(arm_setup.get("clk"), int) else None
            key = (arm_setup.get("arm") if arm_setup else None, mhz, sid, win, rep)
            row = row_by_key.get(key)
            if row is None:
                unmatched.append({"source": scan.name, "what": "NOT RUN %s rep %s %s" % (
                    sid, rep, win), "why": "no expected row, or the log has no REC SETUP line"})
                continue
            if reason.startswith(SETUP_FAILED_PREFIX):
                out = Outcome(INVALID, "vehicle: " + reason, scan.name)
            else:
                out = Outcome(NOT_RUN, "vehicle marked it NOT RUN: " + reason, scan.name)
            rec_pool.setdefault(key, []).append(out)
        blocks = [(b, False) for b in scan.blocks] + [(b, True) for b in scan.truncated]
        for block, truncated in blocks:
            spec, mhz = oneshot_arm_for(block["header"], scan.hs_state)
            if spec is None:
                unmatched.append({"source": scan.name, "what": "one-shot arm=%s sysclk=%s" % (
                    block["header"].get("arm"), block["header"].get("sysclk")), "why": mhz})
                continue
            status, reason = check_oneshot(spec, block, scan.hs_state, truncated)
            one_pool.setdefault((spec.name, mhz), []).append(Outcome(status, reason, scan.name))

    for key, row in row_by_key.items():
        pool = rec_pool.get(key)
        if not pool:
            continue
        chosen = next((o for o in pool if o.status == VALID), None) \
            or next((o for o in pool if o.status == NOT_RUN), None) or pool[-1]
        row.status, row.reason, row.source = chosen.status, chosen.reason, chosen.source
        if len(pool) > 1:
            row.reason += " (%d attempts in the transcripts)" % len(pool)
    for pool_key, pool in one_pool.items():
        slots = sorted((r for r in rows if r.kind == "oneshot" and
                        (r.sid, r.clk) == pool_key), key=lambda r: r.rep)
        ordered = [o for o in pool if o.status == VALID] + [o for o in pool if o.status != VALID]
        for row, out in zip(slots, ordered):
            row.status, row.reason, row.source = out.status, out.reason, out.source
        for out in ordered[len(slots):]:
            unmatched.append({"source": out.source, "what": "one-shot %s %d MHz" % pool_key,
                              "why": "more captures than the %d repeats expected" % len(slots)})
    return rows, unmatched, problems


def recapture_list(rows):
    """What to run again, grouped as arm x scenario x clock."""
    groups = {}
    for r in rows:
        if r.status in (INVALID, MISSING):
            key = (r.arm, r.sid, r.clk)
            g = groups.setdefault(key, {"arm": r.arm, "scenario": r.sid, "clock_mhz": r.clk,
                                        "windows": [], "repeats": [], "reasons": []})
            if r.win not in g["windows"]:
                g["windows"].append(r.win)
            if r.rep not in g["repeats"]:
                g["repeats"].append(r.rep)
            if r.reason not in g["reasons"]:
                g["reasons"].append(r.reason)
    for g in groups.values():
        spec = next((r.spec for r in rows if r.kind == "oneshot" and r.sid == g["scenario"]), None)
        if spec is not None and g["arm"] == "one-shot":
            g["build"] = "-D NEIGHBOUR_56 -D EXPORT_CAP %s%s" % (
                spec.flags, " -D SD_TEST_CLK_250" if g["clock_mhz"] == 250 else "")
    return list(groups.values())


def counts(rows):
    out = {VALID: 0, INVALID: 0, MISSING: 0, NOT_RUN: 0}
    for r in rows:
        out[r.status] += 1
    return out


def render(rows, unmatched, problems, redo):
    lines = []
    lines.append("%-17s %-8s %-28s %-6s %5s %3s  %s" % (
        "STATUS", "ARM", "SCENARIO", "WINDOW", "MHz", "REP", "REASON"))
    for r in rows:
        lines.append("%-17s %-8s %-28s %-6s %5s %3s  %s%s" % (
            r.status, r.arm, r.sid, r.win, r.clk if r.clk else "-", r.rep if r.rep else "-",
            r.reason, ("  [%s]" % r.source) if r.source and r.status != VALID else ""))
    if unmatched:
        lines.append("")
        lines.append("unmatched captures (not graded):")
        for u in unmatched:
            lines.append("  %s: %s -- %s" % (u["source"], u["what"], u["why"]))
    if problems:
        lines.append("")
        lines.append("TABLE PROBLEMS:")
        lines += ["  " + p for p in problems]
    if redo:
        lines.append("")
        lines.append("re-capture (arm x scenario x clock):")
        for g in redo:
            lines.append("  %-8s %-28s %s MHz  windows %s  repeats %s%s" % (
                g["arm"], g["scenario"], g["clock_mhz"], ",".join(g["windows"]),
                ",".join(str(x) for x in g["repeats"]),
                ("  build: " + g["build"]) if "build" in g else ""))
    c = counts(rows)
    lines.append("")
    lines.append("%d expected: %d VALID, %d INVALID, %d MISSING, %d NOT RUN BY DESIGN"
                 % (len(rows), c[VALID], c[INVALID], c[MISSING], c[NOT_RUN]))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Decide whether a bench run produced a complete, valid set of bus captures.")
    parser.add_argument("inputs", nargs="+", help="transcript logs, or directories of *.log")
    parser.add_argument("--scenarios", default=DEFAULT_TABLE, help="the scenario table (markdown)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--no-extra-paths", action="store_true",
                        help="do not expect the AUDIT_EXTRA_PATHS captures (RV1, RV9)")
    parser.add_argument("--oneshot-repeats", type=int, default=2,
                        help="captures expected per one-shot arm and clock (default 2)")
    parser.add_argument("--recorder-only", action="store_true", help="expect no one-shot arms")
    parser.add_argument("--oneshot-only", action="store_true", help="expect no recorder rows")
    args = parser.parse_args(argv)

    try:
        table = parse_scenarios(args.scenarios)
    except (TableError, OSError) as exc:
        print("capture_inventory: cannot read the scenario table: %s" % exc, file=sys.stderr)
        return 2
    files = gather_files(args.inputs)
    missing = [f for f in files if not os.path.isfile(f)]
    if missing or not files:
        print("capture_inventory: no such transcript: %s" % (missing or args.inputs),
              file=sys.stderr)
        return 2
    try:
        rows, unmatched, problems = inventory(
            table, files, not args.no_extra_paths, args.oneshot_repeats,
            recorder=not args.oneshot_only, oneshot=not args.recorder_only)
    except TableError as exc:
        print("capture_inventory: %s" % exc, file=sys.stderr)
        return 2
    redo = recapture_list(rows)
    c = counts(rows)
    ok = c[INVALID] == 0 and c[MISSING] == 0 and not problems
    if args.json:
        print(json.dumps({"summary": {"expected": len(rows), "valid": c[VALID],
                                      "invalid": c[INVALID], "missing": c[MISSING],
                                      "not_run_by_design": c[NOT_RUN], "ok": ok},
                          "rows": [r.as_dict() for r in rows], "recapture": redo,
                          "unmatched": unmatched, "table_problems": problems}, indent=2))
    else:
        print(render(rows, unmatched, problems, redo))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
