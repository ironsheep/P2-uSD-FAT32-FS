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
                        instead: a run that could not start proved nothing), or the capture is
                        incomplete by the instrument's design (a late-reply init window with
                        no CMD12 frame, no command, no reply in the driver's byte log, and a
                        wait longer than the ring's surviving activity holds with the frame;
                        its reading is the byte log. A reply in that log after byte 17 is a
                        finding, not a re-capture, whether or not the frame is in the ring: it
                        is the late-reply reading itself, listed under "Findings", and it makes
                        the exit 1. With the frame absent the row is INVALID and decides the
                        row even beside a VALID attempt; with the frame present the capture is
                        a good one, the row stays VALID and is flagged a finding. A finding is
                        never on the re-capture list)
    WINDOW NOT REACHED  a REC CAPTURE with win=NOT_REACHED: the run never posted the window's
                        stamp, froze the recorder and dumped nothing. It gives no reading and is
                        not a reproduction attempt, so its window is repeated at the next run
                        (a NOT_REACHED capture that dumped anything is INVALID instead)
    WINDOW REFUSED      a REC CAPTURE with win=REFUSED: nothing was recorded, because the recorder
                        refused a call (its arm, trigger or mark), its capture cog did not report
                        done, or the recording was never started (the line under the label names
                        the status), and the run was unrecorded. It gives no
                        reading, its window is repeated, and it is graded like NOT_REACHED

A row with several captures takes the best one (VALID, then NOT RUN, then the last INVALID, then
a NOT_REACHED or REFUSED one). The FIL row differs: an attempt that read a late reply with the frame
absent, or an early reply with the frame absent, decides the row and makes it INVALID even beside a
VALID attempt (the late reply is a finding); a VALID attempt that read a late reply with the frame
present keeps the row VALID and flags it a finding; otherwise it ranks INVALID above NOT RUN. A
row's reason always counts every attempt by status and quotes each INVALID reason, so a VALID
never hides a failed attempt.

The expectations come from DOCs/Plans/V1.8.0-BUS-AUDIT-SCENARIOS.md and from the one-shot arm
list below, never from the captures. A row the table expects with no capture is MISSING; it is
never dropped. A capture no row expects is listed as unmatched and is not graded. With
--expect-arms, a capture of a group the list does not name has no row in the grade and is listed
as "not graded (group not named)"; the exit code does not read it.

THE WIRE-ITEM ARMS (table sections 6.5 to 6.9)
----------------------------------------------
The first-init arms (FI, FIL), the read-order arm (RO-A1a, RO-A1b, RO-A2, RO-C, RO-D, RO-A2H),
the format probe (FP), the suite's recording build (W0, W1, W2, W2b), the read-back (RB) and the
one-shot read-order arm (OS) are separate downloads, run in separate seatings. A row of one of
them is expected only when the transcripts hold a capture of its group (a group is the arm's
own set of rows: RO, or one id), or when --expect-arms names it. With --expect-arms the
expected set is exactly the groups named: the base table (the ordinary recorder arms, the
one-shot arms, the N/A rows) is expected only when "base" or "all" is named. Two names lie beside
those groups: FP300 (the format probe's rows at 300 MHz; "all" leaves it out, so name it to take
it: --expect-arms all,FP300) and HS (arm D's rows alone; "base" holds them too). A "REC FP NOT
RUN" line names the clock of the download that printed it (clk=) and marks that clock's row: 300
is FP300, 320 is FP, and an older line with no clock is FP. The same five checks grade a
recorder capture of these arms, with each row's own rule: the window's freezer, whether a guard
CMD13 precedes the call, which command frames the ring must hold, and which printed lines are
its answer. The rules are WIRE_RULES below; the expectations they read are the table's.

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
                 FULL is invalid, except a HEAD or MID window whose call returned before the
                 window's position plus the watcher's latency: the ring holds what FULL holds,
                 its order and answer are checked as FULL's, and when they hold the row is NOT RUN
                 BY DESIGN, with both times, window_outlived_call); the call began inside the
                 guard's segment where there is a guard; the label's half-period is the driver's
                 for its clock (4 at high speed).
  3. decode      every segment still in the ring decodes.
  4. order       the command-bearing transactions, in wire order, match the table's expected
                 wire order for the row and the window (see WIRE ORDER).
  5. answer      status, count and hook count equal the table's known answer, the bytes match
                 where the table says so, the scenario's aux value holds, and every 512-byte
                 payload on the wire has a CRC-16 the vehicle printed.

High speed declined. The high-speed arm's log shows a card that declined high speed when the
lines say so and the wire agrees (LogScan.hs_decline). The lines: at least one REC HS-ATTEMPT line,
each one readable and reading ret=0 error=0 active=0, and REC HS active=0 the arm's only state.
The wire (hs_decline_wire): one ring holds the CMD6 check (argument $00FFFFF1) with the card's
64-byte answer whole and its high-speed bit (byte 13, $02) clear, and no ring holds a CMD6 switch
or an answer that offers high speed. Then SP1 is graded on the decline's wire (HS_DECLINE_SP1_WIRE:
the guard, CMD55, ACMD51, the CMD6 check) with high speed off as its answer and the default
half-period on its label, SP2 and SP3 as the default arm's (no CMD6 with high speed off), and the
data rows at speed=default. Each ENSURE window is graded as SP1's FULL without the answer and
listed with its verdict. An SP1 FULL or ENSURE ring from an attempt that ran past the ring's span
by more than its last command, which decodes a transaction but no command frame, is NOT RUN BY
DESIGN. Lines that say decline on a wire that does not are not a decline, and the high-speed rows'
reason names why.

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
after CMD18) is not a separate transaction; the projection removes it. The table is written for
a card that refuses CMD23; when the run's REC SETUP line says cmd23=1, the driver sends CMD23 as
its own transaction ahead of each CMD18, and the projection expects it there unless the cell
names cmd(23) itself. Consecutive CMD0 and CMD55 repeats (retries, ACMD41 polls) collapse to one.
A guard CMD13 leads every row that has a guard. Then, by window:
    FULL, FULLB   a row the table says fits (no HEAD or MID window): equals the whole list;
                  otherwise a non-empty tail of it. A fitting row's capture that this check
                  refuses, whose ring wrapped and whose call ran longer than the ring's span to
                  its freeze, holds the call's tail only on this card: a tail that holds is NOT RUN
                  BY DESIGN, with both spans (fit_outlived_ring)
    HEAD          a prefix of it, the guard and the call's first command at least
    MID           any contiguous run of it, possibly empty
                  A HEAD or MID whose call returned before the window came is checked as FULL:
                  equal to the whole list when its ring did not wrap; a non-empty tail when it
                  wrapped and the call ran to within GUARD_MARGIN_US of the ring's span, and
                  INVALID when it wrapped on a shorter call
    Q1            nothing is demanded: what an idle worker sends is the question
    INIT, I15     the init windows (table 6.2): FLUSH equals [12]; NEXT1 is a prefix of its
                  commands; the L windows and FULL may hold only commands the table names for
                  the init as a whole, because the table says their positions are predictions.

Run:  python3 tools/capture_inventory.py tools/logs/SD_bus_transaction_audit_*.log tools/logs/SD_bus_capture_*.log
      python3 tools/capture_inventory.py DIR [DIR ...] --json
      python3 tools/capture_inventory.py LOG... --expect-arms FI,RO     (grade exactly these groups)
Exit: 0 when every expected row is VALID or NOT RUN BY DESIGN and no ENSURE window is INVALID, 1
otherwise (a WINDOW NOT REACHED row is not covered, so it is 1), 2 for bad usage, a scenario table this tool cannot read, or an
--expect-arms group that the other options leave with no row.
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
NOT_REACHED = "WINDOW NOT REACHED"
NOT_REACHED_WIN = "NOT_REACHED"             # the win= a capture prints when its stamp was never posted
REFUSED = "WINDOW REFUSED"
REFUSED_WIN = "REFUSED"                     # the win= a recording build prints when nothing was armed
UNRECORDED = ((NOT_REACHED_WIN, NOT_REACHED), (REFUSED_WIN, REFUSED))
ENSURE_WIN = "ENSURE"                       # the high-speed arm's attempt ahead of a data capture
# The status column is 17 wide; these two statuses are shown shorter in the text report (the
# JSON and the summary line carry the full names).
DISPLAY_STATUS = {NOT_REACHED: "NOT REACHED", REFUSED: "WIN REFUSED"}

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

# The wire-item recorder arms: letter, the arm= the capture's label prints, MHz, table section.
# FI and FIL are built with -D SD_TEST_CLK_200; every other arm runs at the vehicle's 320 MHz.
# "WIRE34" is the label arm of the crc validation suite's recording build.
WIRE_ARMS = (
    ("FI", "FI", 200, "6.5"),
    ("RO", "RO", 320, "6.6"),
    ("FP", "FP", 320, "6.7"),
    ("FP300", "FP", 300, "6.7"),
    ("W34", "WIRE34", 320, "6.8"),
)
# A wire arm whose rows form a group of their own: arm letter -> group. The group is named only
# by --expect-arms (or by a capture of it), never by "all", because it is a second clock of an arm.
ARM_OWN_GROUP = {"FP300": "FP300"}
OPTIONAL_GROUPS = tuple(sorted(ARM_OWN_GROUP.values()))
# The recorder arm whose rows --expect-arms can also name alone: letter -> group name.
RECORDER_ARM_GROUP = {"D": "HS"}
WIRE_REPS = 1                               # one capture of each wire-item row
LINES_SECTION = "6.9"                       # the rows that carry no ring: RB, and OS's description
RING_US = 1036                              # the ring's active span at 320 MHz (design 1.1)
RO_SLOW_US = 1000                           # a read longer than this is held only in its last ring
RO_MAX_READS = 48
RO_PASS_READS = {"RO-A1a": 3, "RO-A1b": 6}  # the pass's reads; A2, C and D stop at their second failure
RB_POSITIONS = (6656, 5120, 5632, 1024, 1536, 7168, 7680, 8192)
RB_CLASSES = ("pattern", "all-00", "all-FF", "other")
CMD12_FRAME = bytes((0x4C, 0, 0, 0, 0, 0x61))   # CMD12, argument 0, its CRC-7 and end bit
INIT_LATE_FIRST = 18                        # the first poll byte past the init's 17-byte wait
OS_NAME = "OS read order"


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


def project(tokens, crc_checking=None, cmd23=None):
    """The commands the decoder frames as envelope leaders: a command that continues the CS-low
    envelope of the one before it is not a transaction of its own. When the run's setup line says
    the card takes CMD23 (cmd23=1), the driver sends CMD23 as a transaction of its own ahead of
    every CMD18 (readSectorsRaw's CMD23 path); the table is written for the CMD12 path, and a
    cell that names cmd(23) itself is taken as written."""
    out = []
    prev = None
    for tok in tokens:
        if tok.cond and crc_checking == 0:
            continue
        if (cmd23 == 1 and tok.kind == "cmd" and tok.cmd == 18
                and not (prev is not None and prev.kind == "cmd" and prev.cmd == 23)):
            out.append(23)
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
    def __init__(self, sid, row, calls, answer, wire, active, windows, reading=""):
        self.sid = sid
        self.row = row
        self.calls = calls
        self.answer = answer
        self.wire = wire
        self.active = active
        self.windows = windows
        self.reading = reading              # the design's decision-table reading (8th cell, 6.5-6.9)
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
        elif section in ("6.1", "6.3", "6.4") + tuple(a[3] for a in WIRE_ARMS) + (LINES_SECTION,) \
                and len(header) >= 7 and header[0] == "id":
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
                                        cells[5], windows,
                                        cells[7] if len(cells) > 7 else ""))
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
                 payload=None, fixstamp=False, min_dummy=0, optional=False, reps=None):
        self.name = name
        self.flags = flags                  # the -D flags beyond NEIGHBOUR_56 and EXPORT_CAP
        self.tokens = frozenset(tokens)     # arm= tokens beyond the layout, export and clock
        self.clocks = clocks
        self.commands = commands            # None: one read, judged by os_read_problem()
        self.optional = optional            # expected only when a transcript holds the arm
        self.reps = reps                    # captures expected per clock; None takes the option's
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
    # The read-order arm: init, the read order, trigger() before read k, one read to the capture.
    # Two captures a run line: k = 2 (a good read) and RO's first failing index, whose number
    # reaches the build as -D OS_FAIL_TENS_<d> -D OS_FAIL_UNITS_<d>, or -D OS_FAIL_NONE.
    OneShot("OS read order", "-D OS_READ_ORDER", {"OS_READ_ORDER"}, (320,), None,
            optional=True, reps=2),
)
ONE_SHOT_BASE = {"EXPORT_CAP", "NEIGHBOUR_56"}
RE_OS_FAIL = re.compile(r"^OS_FAIL_(?:TENS_\d|UNITS_\d|NONE)$")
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
    # The read-order arm: its failing index is named by build symbols, which the header may carry,
    # and its run line has no EXPORT_CAP of its own.
    if "OS_READ_ORDER" in tokens:
        rest = {t for t in tokens if not RE_OS_FAIL.match(t)} - ONE_SHOT_BASE - {"CAPTURE"}
        spec = next(s for s in ONE_SHOT_ARMS if s.name == OS_NAME)
        if "NEIGHBOUR_56" in tokens and spec.tokens == rest and mhz in spec.clocks:
            return spec, mhz
        return None, "arm=%s is not the read-order arm at %d MHz with NEIGHBOUR_56" % (
            header.get("arm"), mhz)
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
RE_HS_ATTEMPT = re.compile(r"REC HS-ATTEMPT seq=(\d+) at=(\S+) ret=(-?\d+) error=(-?\d+) "
                           r"spi_hz=\S+ hp=\d+ active=(\d)")
RE_HS_ARM_STATE = re.compile(r"REC HS active=([01])\b")
RE_SETUP = re.compile(r"REC SETUP arm=(\S+)\s+(.*?)\s*$")
RE_TEST = re.compile(r"\* Test #\d+: (\S+) rep (\d+) (\S+?):")
RE_NOT_RUN = re.compile(r"-> NOT RUN: (.*?)\s*$")
RE_WIRE_REC = re.compile(r"REC (INIT WAIT|INIT LOG|INIT|RO|FP)\s+(.*?)\s*$")
RE_FIRST_FAIL = re.compile(r"RO FIRST-FAIL index=(\d+|none)")
RE_RB_SUMMARY = re.compile(r"REC READBACK sector=")
RE_RB_POSITION = re.compile(r"REC READBACK if-position=(\S+) nonce=(\S+)")
RE_RB_BYTES = re.compile(r"REC READBACK bytes (0-7|8-15):")
RE_RB_NOT_LOCATED = re.compile(r"READBACK not located: status (-?\d+)")
RE_CID_BYTES = re.compile(r"REC CID bytes (0-7|8-15):")
# The suite prints this before its dump, so it carries the seq of the capture it belongs to.
RE_W34_SOFTWARE = re.compile(
    r"\[wire34\] seq=(\d+) read after (-?\d+), no-answer (\d+), CMD12 stops (\d+)")
W2_PARTIAL = "partial: CMD12's frame is not held"   # a W2 reason that owes a W2b run
RE_OS_DIGITS = re.compile(r"^OS_FAIL_(TENS|UNITS)_(\d)$")


def raw_fields(text):
    """key=value words with the values left as the vehicle printed them."""
    return dict(word.split("=", 1) for word in text.split() if "=" in word)


def to_int(text):
    """A printed number (digits with underscore grouping, optionally signed, or $hex), or None."""
    if text is None:
        return None
    text = str(text)
    if re.match(r"^-?[0-9][0-9_]*$", text):
        return int(text.replace("_", ""))
    if re.match(r"^\$[0-9A-Fa-f_]+$", text):
        return int(text[1:].replace("_", ""), 16)
    return None


def parse_readbacks(lines):
    """The read-back arm's records in a transcript: [{summary words, positions, bytes, located}],
    and whether the CID's two lines were printed. A record opens at its summary line."""
    records = []
    cid_parts = set()
    cid_failed = False
    not_located = None
    for raw in lines:
        if "REC CID" in raw:
            m = RE_CID_BYTES.search(raw)
            if m:
                cid_parts.add(m.group(1))
            elif "the CID read failed" in raw:
                cid_failed = True
        if "READBACK" not in raw:
            continue
        m = RE_RB_NOT_LOCATED.search(raw)
        if m:
            not_located = int(m.group(1))
            continue
        m = RE_RB_SUMMARY.search(raw)
        if m:
            words = raw_fields(raw[m.start():])
            records.append({"words": words, "positions": [], "bytes": set()})
            continue
        if not records:
            continue
        m = RE_RB_POSITION.search(raw)
        if m:
            records[-1]["positions"].append((to_int(m.group(1)), m.group(2)))
            continue
        m = RE_RB_BYTES.search(raw)
        if m:
            records[-1]["bytes"].add(m.group(1))
    return records, cid_parts, cid_failed, not_located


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
        self.readbacks = []                 # the read-back arm's records
        self.cid_parts = set()
        self.cid_failed = False
        self.not_located = None
        self.test_ids = set()               # the id of every "* Test #n: <id> rep .." title
        self.fp_not_run = None              # the text of a "REC FP NOT RUN:" line
        self.fp_not_run_mhz = None          # its clk=, in MHz; None for a line that carries none
        # The high-speed arm's lines on a card that declines high speed: the arm says high speed is
        # not active and says nothing else, and every attemptHighSpeed() it made returned 0 with
        # ERROR() 0 and high speed off, every attempt line read as one. The wire must say so too
        # (hs_decline_wire(), at the end).
        self.hs_attempts = []               # (seq, at, ret, error, active)
        raw_attempts = 0
        arm_states = set()
        for raw in self.lines:
            if "REC HS-ATTEMPT" in raw:
                raw_attempts += 1
            m = RE_HS_ATTEMPT.search(raw)
            if m:
                self.hs_attempts.append((int(m.group(1)), m.group(2), int(m.group(3)),
                                         int(m.group(4)), int(m.group(5))))
            m = RE_HS_ARM_STATE.search(raw)
            if m:
                arm_states.add(m.group(1))
        lines_say_decline = bool(self.hs_attempts) and len(self.hs_attempts) == raw_attempts \
            and arm_states == {"0"} and all(ret == 0 and err == 0 and active == 0
                                            for _, _, ret, err, active in self.hs_attempts)
        self.hs_decline = False
        self.hs_decline_refused = None      # why lines that say decline were not taken as one
        for raw in self.lines:
            if "REC FP NOT RUN" in raw:
                rest = raw.split("REC FP NOT RUN", 1)[1]
                m = re.match(r"\s+clk=([0-9][0-9_]*)", rest)
                if m:
                    self.fp_not_run_mhz = int(m.group(1).replace("_", "")) // 1_000_000
                    rest = rest[m.end():]
                self.fp_not_run = rest.strip(" :\r\n")
            m = RE_SETUP.search(raw)
            if m and self.setup is None:
                self.setup = parse_fields("arm=" + m.group(1) + " " + m.group(2))
            m = RE_HS_LINE.search(raw)
            if m:
                self.hs_state = m.group(1)
        if any("REC READBACK" in line or "READBACK not located" in line for line in self.lines):
            self.readbacks, self.cid_parts, self.cid_failed, self.not_located = \
                parse_readbacks(self.lines)
        pending = None
        for raw in self.lines:
            m = RE_TEST.search(raw)
            if m:
                pending = (m.group(1), int(m.group(2)), m.group(3))
                self.test_ids.add(m.group(1))
                continue
            m = RE_NOT_RUN.search(raw)
            if m and pending:
                self.not_run.append(pending + (m.group(1),))
                pending = None
        if any("REC CAPTURE" in line for line in self.lines):
            self.recorder = [(lab, chunk) for lab, chunk in
                             rec_extract.split_captures(self.lines) if lab is not None]
        self.blocks, self.truncated = cap_extract.scan(self.lines)
        if lines_say_decline:
            self.hs_decline, self.hs_decline_refused = hs_decline_wire(self.recorder)
        if self.setup is not None:
            # Carried in the setup fields, so every grader of this log's captures reads it.
            self.setup["hs_decline"] = self.hs_decline
            self.setup["hs_decline_refused"] = self.hs_decline_refused


CMD6_FRAME = 0x40 | 6                       # the first byte of a CMD6 frame on MOSI
CMD6_QUERY_ARG = 0x00FFFFF1                 # probeHighSpeed()'s check: function group 1, function 1
HS_FUNCTION_BIT = 0x02                      # byte 13 of the 64-byte answer: high speed is offered


def cmd6_frames(label, chunk):
    """(argument, byte 13 of the card's 64-byte answer) for every CMD6 a capture's ring decodes
    whole: its frame on MOSI, and its answer block after the $FE token on MISO when the block is
    there whole (None when it is not). A CMD6 whose frame the ring cut is left out."""
    out = []
    try:
        dumps = rec_extract.parse_dumps(chunk)
        meta, _, segs, _ = rec_extract.build(dumps, label.get("hp"))
        rec_extract.decode_segments(meta, segs, rec_extract.layout_for(meta))
    except (rec_extract.RecError, KeyError, ValueError):
        return out
    for seg in segs:
        if seg.decoded is None:
            continue
        for txn in seg.decoded.transactions:
            if txn.command != 6:
                continue
            mosi = [b.mosi for b in txn.bytes]
            miso = [b.miso for b in txn.bytes]
            if CMD6_FRAME not in mosi:
                continue
            at = mosi.index(CMD6_FRAME)
            if at + 5 > len(mosi):
                continue
            arg = (mosi[at + 1] << 24) | (mosi[at + 2] << 16) | (mosi[at + 3] << 8) | mosi[at + 4]
            byte13 = None
            if 0xFE in miso[at + 6:]:
                token = miso.index(0xFE, at + 6)
                if token + 64 < len(miso):
                    byte13 = miso[token + 1 + 13]
            out.append((arg, byte13))
    return out


def hs_decline_wire(recorder):
    """(True, None) when the high-speed arm's rings show a card declining high speed, else
    (False, why). A decline needs one ring that holds the CMD6 check (CMD6_QUERY_ARG) with the
    card's answer whole and its high-speed bit clear; any ring that holds a CMD6 switch (bit 31
    of the argument), or an answer offering high speed, refuses it."""
    seen_query = False
    for label, chunk in recorder:
        if label.get("arm") != "HS":
            continue
        for arg, byte13 in cmd6_frames(label, chunk):
            if arg & 0x80000000:
                return False, "seq %s's ring holds a CMD6 switch (argument $%08X)" % (
                    label.get("seq"), arg)
            if byte13 is not None and byte13 & HS_FUNCTION_BIT:
                return False, "seq %s's ring holds a CMD6 answer that offers high speed (byte 13 " \
                    "$%02X)" % (label.get("seq"), byte13)
            if arg == CMD6_QUERY_ARG and byte13 is not None:
                seen_query = True
    if not seen_query:
        return False, "no ring holds the CMD6 check with the card's whole answer"
    return True, None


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


GUARD_MARGIN_US = 100       # a fixed allowance for the time between the guard and the call's start
# How far past a long window's position its watcher may stop the ring. Measured on the INIT
# windows' rings, as the ring's stop stamp less the target segment's start, less the position:
# 11-16 us under the capture engine, 18-23 us under the bus instrument, at 320 MHz. Twice the
# largest, so a segment that closes inside it is a window that could not exist, not a failure.
WATCHER_LATENCY_US = 50

# What attemptHighSpeed() puts on the wire for a card that declines high speed (probeHighSpeed():
# the SCR by ACMD51, then the CMD6 query; no switch follows and the clock is not touched), in the
# scenario table's wire notation so it is read as the table's own cells are. Graded in place of
# SP1's cell when the high-speed arm's log shows a clean decline (LogScan.hs_decline).
HS_DECLINE_SP1_WIRE = "APP + REG(51, 8); REG(6, 64) arg $00FFFFF1"


def guard_in_doubt(sid, win, reading, meta, label):
    """The reason text when the ring may not hold the guard CMD13 that precedes a call, or None.

    Only the W2-1 row is judged so, the one row whose call outgrows the ring at a high clock. A
    caller-frozen window freezes when the call returns, so the ring's oldest sample lies
    freeze_us - ring_us after the call began; the guard, sent before the call, is overwritten once
    that is later than the call's start. The time between the guard and the call's start is not
    measured: GUARD_MARGIN_US is a fixed allowance for it, so a freeze time within that allowance
    of the ring's span, or past it, leaves the guard in doubt and the row accepts the call with the
    guard or without it. A call shorter than the span by more than the allowance keeps its guard.
    Only a wrapped ring can have lost it. The clock is the recorder's own (meta.clkfreq) when the
    meta has it, else the label's. Every other row, and a capture that does not say its clock or
    its freeze time, keeps the guard requirement."""
    if sid != "W2-1" or win not in CALLER_WINDOWS or reading.get("wrapped") != 1:
        return None
    clk, freeze_us = getattr(meta, "clkfreq", None), reading.get("freeze_us")
    if not isinstance(clk, int) or not clk:
        clk = label.get("clk")
    if not isinstance(clk, int) or not clk or not isinstance(freeze_us, int):
        return None
    ring_us = meta.ring_bytes * meta.sample_sysclks / (clk / 1_000_000.0)
    if freeze_us < ring_us - GUARD_MARGIN_US:
        return None
    return ("the call lasted %d us and the ring holds %.0f us at %d MHz (the guard is in doubt "
            "within %d us of the ring's span)" % (freeze_us, ring_us, clk // 1_000_000, GUARD_MARGIN_US))


def order_with_guard(table, sdef, win, got, crc_checking, doubt, cmd23=None):
    """(problem or None, note or None): the order check with the guard CMD13 demanded, or, when
    doubt (guard_in_doubt's text) says the ring may have lost it, accepted either way with the note
    saying which one held. A capture that fits neither is the problem of the guarded reading."""
    problem = order_problem(table, sdef, win, got, crc_checking, cmd23=cmd23)
    if not doubt:
        return problem, None
    if problem is None:
        return None, "%s; the guard CMD13 held" % doubt
    if order_problem(table, sdef, win, got, crc_checking, drop_guard=True, cmd23=cmd23) is None:
        return None, "%s; the guard CMD13 was overwritten and is not expected" % doubt
    return problem, None


def fit_outlived_ring(sdef, win, reading, meta, label):
    """The reason a row the table says fits did not fit on this card, or None.

    A row with no HEAD or MID window is declared to fit the ring whole (WIRE ORDER, FULL). A card
    whose busy time is longer than the card the table was written on can make the call outlast
    the ring: the READING says wrapped=1 and the time from the call's start to the freeze is longer
    than the ring's span (the clock as guard_in_doubt takes it), so the ring holds the call's tail
    only. It is asked only when the ordinary order check (with the guard's
    doubt, guard_in_doubt) has refused the capture: the capture is then judged as a tail
    (order_problem's as_tail), and a tail that holds is NOT RUN BY DESIGN: the whole-call capture
    the row asks for cannot exist on this card. Any other wrapped capture of a fitting row is left
    to the ordinary checks, and so
    are the scenarios with an order rule of their own (Q1, INIT, I15: init_order_problem is written
    for an initialisation that always outlasts the ring)."""
    if sdef.sid in ("Q1", "INIT", "I15"):
        return None
    if not sdef.fits or win not in CALLER_WINDOWS or reading.get("wrapped") != 1:
        return None
    freeze_us = reading.get("freeze_us")
    ring_us = ring_span_us(meta, label)
    if not ring_us or not isinstance(freeze_us, int):
        return None
    if freeze_us <= ring_us:
        return None
    return ("the call ran %d us to its freeze and the ring holds %.0f us at %d MHz, so on this card "
            "the ring holds the call's tail only" % (freeze_us, ring_us, ring_clock(meta, label)
                                                     // 1_000_000))


def ring_clock(meta, label):
    """The sysclk the ring was recorded at: META's, else the label's; None when neither has one."""
    clk = getattr(meta, "clkfreq", None)
    if not isinstance(clk, int) or not clk:
        clk = label.get("clk")
    return clk if isinstance(clk, int) and clk else None


def ring_span_us(meta, label):
    """How many microseconds the ring holds at its clock, or None when the clock is unknown."""
    clk = ring_clock(meta, label)
    if clk is None:
        return None
    return meta.ring_bytes * meta.sample_sysclks / (clk / 1_000_000.0)


def expected_commands(sdef, crc_checking, cmd23, drop_guard=False):
    """The command list a generic row's capture is checked against (WIRE ORDER).

    S2 stops its three-block read short on purpose. On the CMD23 path the driver then sends CMD12
    in the CMD18 envelope and raises CS, with no CMD13 (readSectorsRaw: an early abort on the
    CMD23 path infers nothing and leaves the recorded failure untouched), so the cell's closing
    S1, written for the CMD12 path, is not expected there."""
    want = ([] if sdef.sid in NO_GUARD or drop_guard else [13]) + project(
        sdef.tokens, crc_checking, cmd23)
    if sdef.sid == "S2" and cmd23 == 1 and want and want[-1] == 13:
        want = want[:-1]
    return collapse(want)


def order_problem(table, sdef, win, got, crc_checking, drop_guard=False, cmd23=None, as_tail=False,
                  whole=False):
    """A caller window is held to equality when its row fits the ring, or when whole says this
    capture holds its call whole (window_outlived_call); otherwise to a non-empty tail."""
    sid = sdef.sid
    if sid == "Q1":
        return None
    if sid in ("INIT", "I15"):
        return init_order_problem(table, sid, win, got)
    want = expected_commands(sdef, crc_checking, cmd23, drop_guard)
    got = collapse(got)
    if win in CALLER_WINDOWS:
        if (sdef.fits or whole) and not as_tail:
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


def answer_problem(sdef, ans, segments, hs_decline=False):
    """The answer's problem text, or None. With hs_decline (the card declined high speed), SP1's
    answer is high speed off after the call, not on."""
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
    sp1_rule = (aux == 0, "aux %s: high speed is active after SP1 on a card that declined it" % aux) \
        if hs_decline else (aux == 1, "aux %s: high speed is not active after SP1" % aux)
    aux_rule = {"SP1": sp1_rule,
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


def hp_problem(sdef, label, hs_decline=False):
    """The label's half-period problem, or None. SP1 sets the clock, so its label is not held to
    one, except on a card that declined high speed, where the attempt leaves the clock as it was."""
    sid = sdef.sid
    if sid in ("INIT", "I15") or (sid == "SP1" and not hs_decline):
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
    than the window's position plus the watcher's latency (WATCHER_LATENCY_US): a watcher stops
    the ring some microseconds past its position, so a segment whose last edge falls in that
    interval closes before the watcher can act. Any other caller freeze of a watcher window is a
    watcher that failed, and stays INVALID."""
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
    if span_us >= want_us + WATCHER_LATENCY_US:
        return None
    if span_us < want_us:
        return ("window %s: the segment it watches lasted %.0f us at %d MHz and closed before %d us, "
                "so the call returned first and FULL holds the tail" % (
                    win, span_us, clk // 1_000_000, want_us))
    return ("window %s: the segment it watches lasted %.0f us at %d MHz, within the watcher's %d us "
            "latency past %d us, so it closed before the watcher could freeze and FULL holds the "
            "tail" % (win, span_us, clk // 1_000_000, WATCHER_LATENCY_US, want_us))


def window_outlived_call(win, label, reading):
    """(reason, whole) for a HEAD or MID window whose call returned before the window came, or None.

    HEAD and MID freeze the ring dt_us after the call's start, for a call too long for the ring
    to hold whole on the card the table was written on. On a faster card the call can return
    first, and the caller then freezes the ring. That is a window the card's own timing cannot
    give only when the capture shows it: the caller froze it, and the call ran less than the
    window's position plus the watcher's latency (WATCHER_LATENCY_US). The ring then holds the
    call whole when it did not wrap (whole is True), else its tail. Any other caller freeze of a
    HEAD or MID window is a watcher that failed, and stays INVALID."""
    if win not in ("HEAD", "MID") or reading.get("frozen_by") != "caller" or \
            reading.get("wrapped") not in (0, 1):
        return None
    dt_us, call_us = label.get("dt_us"), reading.get("call_us")
    if not isinstance(dt_us, int) or dt_us <= 0 or not isinstance(call_us, int) or call_us < 0:
        return None
    if call_us >= dt_us + WATCHER_LATENCY_US:
        return None
    where = "before" if call_us < dt_us else "within the watcher's %d us latency past" % (
        WATCHER_LATENCY_US)
    return ("window %s: the call ran %d us and returned %s the window's %d us, so the caller froze "
            "the ring" % (win, call_us, where, dt_us), reading.get("wrapped") == 0)


def hs_decline_def(table, sdef):
    """The scenario a high-speed-arm capture is graded on when the card declined high speed.

    SP1 is graded on the decline's wire (HS_DECLINE_SP1_WIRE). SP2 and SP3 send their CMD6 back to
    the default speed only from high speed, so with it off they are the default arm's SP2 and SP3
    (section 6.1), on this arm's windows. Every other row is unchanged: the data captures run at
    the default speed, on the same commands."""
    if sdef.sid == "SP1":
        return ScenarioDef(sdef.sid, sdef.row, sdef.calls, sdef.answer, HS_DECLINE_SP1_WIRE,
                           sdef.active, sdef.windows, sdef.reading)
    if sdef.sid in ("SP2", "SP3"):
        for base in table.arms.get(("6.1", False)) or []:
            if base.sid == sdef.sid:
                return ScenarioDef(base.sid, base.row, base.calls, base.answer, base.wire,
                                   base.active, sdef.windows, base.reading)
    return sdef


# ---------------------------------------------------------------------------
# The wire-item rules
# ---------------------------------------------------------------------------
class WireRule(object):
    """How one wire-item row is graded, beyond what every recorder capture must show.

    group   the set of rows one download produces (the row's id, or RO for the read-order passes)
    by      who freezes the window: "caller", "watcher", or "either" (a watcher window whose time
            had not come when the call returned is frozen by the caller, and the ring then holds
            the whole call)
    guard   a guard CMD13 precedes the call, so the call must begin inside its segment
    hp      the label's half-period is the driver's for its clock; off for an arm whose call sets
            the clock, as for INIT
    order   the command frames the ring must hold: order(ctx) is a problem text or None
    answer  the printed lines that are the answer: answer(ctx) is a problem text or None
    """

    def __init__(self, group, by="watcher", guard=False, hp=True, order=None, answer=None):
        self.group = group
        self.by = by
        self.guard = guard
        self.hp = hp
        self.order = order
        self.answer = answer

    def in_group(self, group):
        """The same rule for another group's rows."""
        other = WireRule(group, self.by, self.guard, self.hp, self.order, self.answer)
        return other


class WireCtx(object):
    """What a wire rule reads: the decoded ring, the label's READING, the lines the capture
    printed after its label, and the whole transcript. A rule adds what it learned to notes."""

    def __init__(self, table, row, label, reading, segs, w_target, chunk, lines):
        self.table = table
        self.row = row
        self.sid = row.sdef.sid
        self.label = label
        self.reading = reading
        self.segs = segs
        self.w_target = w_target
        self.chunk = chunk
        self.lines = lines if lines is not None else chunk
        self.seq = to_int(str(label.get("seq")))
        self.notes = []
        self.partial = None                 # set by a rule whose capture is incomplete by design
        self.finding = False                # set by a rule whose capture is the reading itself
        self.meta = None                    # the ring's META (rec_extract), set by the caller

    def records(self, kind):
        """The raw fields of every REC <kind> line this capture printed."""
        out = []
        for raw in self.chunk:
            m = RE_WIRE_REC.search(raw)
            if m and m.group(1) == kind:
                fields = raw_fields(m.group(2))
                if to_int(fields.get("seq")) == self.seq:
                    out.append(fields)
        return out

    def one(self, kind):
        found = self.records(kind)
        return found[0] if found else None

    def software_line(self):
        """(match, None) for the nearest [wire34] line before this capture's label, or (None, why).
        The suite prints it ahead of the dump, so it is looked for from the label back to the
        previous capture's label and nowhere else in the transcript; it must carry this seq."""
        at = None
        for i, raw in enumerate(self.lines):
            m = rec_extract.RE_LABEL.search(raw)
            if m:
                lab = rec_extract.parse_label(m.group("fields"))
                if lab.get("seq") == self.label.get("seq") and lab.get("id") == self.label.get("id"):
                    at = i
                    break
        if at is None:
            return None, "the capture's own label is not in the transcript"
        for j in range(at - 1, -1, -1):
            raw = self.lines[j]
            if rec_extract.RE_LABEL.search(raw):
                break
            if "[wire34]" in raw:
                m = RE_W34_SOFTWARE.search(raw)
                if m is None:
                    return None, "the nearest [wire34] line before the label is not the software line"
                if to_int(m.group(1)) != self.seq:
                    return None, "the nearest [wire34] line before the label carries seq=%s, not seq=%s" % (
                        m.group(1), self.seq)
                return m, None
        return None, "no [wire34] line between the previous capture and this label"


def transactions_of(segments, w_target=-1):
    """Every decoded transaction of the ring in wire order; a watcher window reads the target
    segment onward, as commands_of() does."""
    out = []
    for seg in segments:
        if isinstance(w_target, int) and w_target >= 0 and seg.index < w_target:
            continue
        if seg.decoded is None:
            continue
        out.extend(seg.decoded.transactions)
    return out


def command_arg(txn):
    phase = txn.phase("command")
    return phase.detail.get("arg") if phase is not None else None


def holds_frame(txn, frame):
    """Whether a command frame is among the bytes the host sent in this envelope. The decoder
    names one command an envelope, so a command sent inside another's (the stop after a read
    that timed out) is found here and not in txn.command."""
    return frame in bytes(b.mosi for b in txn.bytes)


def last_frame_index(txns, frame):
    found = [i for i, t in enumerate(txns) if holds_frame(t, frame)]
    return found[-1] if found else -1


def cmd12_frame(txns):
    """(index of the last transaction holding the whole CMD12 frame, None); or (-1, text) when the
    ring holds the frame's first five bytes with a CRC byte that is not CMD12's; or (-1, None)."""
    i12 = last_frame_index(txns, CMD12_FRAME)
    if i12 >= 0:
        return i12, None
    for t in txns:
        mosi = bytes(b.mosi for b in t.bytes)
        at = mosi.find(CMD12_FRAME[:5])
        if at >= 0 and at + 5 < len(mosi):
            return -1, "frame CRC bad: the CMD12 frame carries $%02X where CMD12's is $%02X" % (
                mosi[at + 5], CMD12_FRAME[5])
    return -1, None


def order_fi(ctx):
    txns = transactions_of(ctx.segs)
    i12, bad = cmd12_frame(txns)
    if bad:
        return bad
    if i12 < 0:
        return ("the CMD12 frame $4C 00 00 00 00 xx is not in the ring: the capture is incomplete and "
                "gives no reading, and the next sample uses a FLUSH window plus a separate NTH one")
    after = collapse([t.command for t in txns[i12 + 1:] if t.command is not None])
    names = ctx.table.init_windows
    if "NEXT1" not in names:
        raise TableError("section 6.2 has no NEXT1 row")
    want = collapse(project(shape_tokens(names["NEXT1"])))
    if not after or not is_prefix(after, want):
        return ("after the CMD12 frame the ring holds commands %s, not a non-empty prefix of %s: "
                "CMD0's frame is missing, so the capture is incomplete" % (after, want))
    return None


def order_fil(ctx):
    txns = transactions_of(ctx.segs, ctx.w_target)
    i12, bad = cmd12_frame(txns)
    if bad:
        return bad
    got = [t.command for t in txns if t.command is not None]
    if i12 < 0:
        return fil_frame_absent(ctx, txns, got)
    if got != [12]:
        return "the flush segment holds commands %s, the table gives [12]" % got
    return None


FIL_FRAME_BYTES = 6                         # the CMD12 frame: command, four argument bytes, CRC
FIL_AFTER_BYTES = 1                         # the byte the window holds after the last poll
FIL_NOTE_BYTES = 8                          # non-$FF bytes listed in a note before "and N more"


def fil_byte_log(ctx):
    """(problem, armed, read, polls) from the REC INIT WAIT and REC INIT LOG lines: the driver's
    own byte log of the init's CMD12 wait. problem names the line that is missing or malformed."""
    wait, log = ctx.one("INIT WAIT"), ctx.one("INIT LOG")
    if wait is None:
        return "no REC INIT WAIT line for seq %s" % ctx.seq, None, None, None
    if log is None:
        return "no REC INIT LOG line for seq %s" % ctx.seq, None, None, None
    armed, ran, read = (to_int(wait.get(k)) for k in ("armed", "ran", "read"))
    if None in (armed, ran, read):
        return ("the REC INIT WAIT line is malformed (armed=%s ran=%s read=%s)" % (
            wait.get("armed"), wait.get("ran"), wait.get("read"))), None, None, None
    if armed not in (64, 48):
        return ("the REC INIT WAIT line says the wait was armed for %s bytes, the build arms 64 or "
                "48" % armed), None, None, None
    if ran != 1 or read is None or not 1 <= read <= armed:
        return ("the armed wait did not run in the first init: ran=%s read=%s of %s" % (
            ran, read, armed)), None, None, None
    n, hexed = to_int(log.get("n")), log.get("bytes", "")
    if n != read or len(hexed) != 2 * read or not re.match(r"^[0-9A-Fa-f]*$", hexed):
        return ("the byte log (REC INIT LOG: n=%s, %d hex digits) does not hold the %d bytes the "
                "wait read" % (n, len(hexed), read)), None, None, None
    return None, armed, read, [int(hexed[i:i + 2], 16) for i in range(0, len(hexed), 2)]


def listed_bytes(pairs):
    """'#2=$01, #3=$02 ...' of (position, byte) pairs, the first FIL_NOTE_BYTES then 'and N more'."""
    shown = ", ".join("#%d=$%02X" % p for p in pairs[:FIL_NOTE_BYTES])
    if len(pairs) > FIL_NOTE_BYTES:
        shown += " and %d more" % (len(pairs) - FIL_NOTE_BYTES)
    return shown


def poll_byte_samples(txns):
    """The median spacing, in samples, of the clocked bytes within the ring's transactions, or None
    when no transaction holds two bytes. It is the byte time as the capture itself shows it."""
    gaps = []
    for t in txns:
        firsts = [b.rises[0] for b in t.bytes if b.rises]
        gaps.extend(b - a for a, b in zip(firsts, firsts[1:]) if b > a)
    if not gaps:
        return None
    gaps.sort()
    return gaps[len(gaps) // 2]


def flush_segments(ctx):
    """The segments of the ring from the watcher's target on (all of them when no target is named)."""
    return [s for s in ctx.segs
            if not (isinstance(ctx.w_target, int) and ctx.w_target >= 0 and s.index < ctx.w_target)]


def fil_overwrite_problem(ctx):
    """None when the ring proves the flush segment's head was overwritten: the reading says the
    ring wrapped and the oldest flush segment starts later than it began (rec_extract's valid_from
    past abs_start). Otherwise the text of what the ring does not show."""
    wrapped = ctx.reading.get("wrapped")
    if wrapped != 1:
        return "the reading says the ring did not wrap (wrapped=%s)" % wrapped
    live = [s for s in flush_segments(ctx) if s.abs_start is not None and s.valid_from is not None]
    if not live:
        return "the ring holds no flush segment"
    first = min(live, key=lambda s: s.index)
    if first.valid_from <= first.abs_start:
        return "the flush segment (segment %d) keeps its head: no byte of it was overwritten" % (
            first.index)
    return None


FIL_EARLY_MARK = "holds an early reply"                  # in a FIL reason that is a real fault
FIL_LATE_MARK = "the late-reply reading itself"            # what a late reply is, in its reason


def fil_frame_absent(ctx, txns, got):
    """The grade of a FIL capture whose ring does not hold the CMD12 frame: a problem text (INVALID),
    or None with ctx.partial set (NOT RUN BY DESIGN) when the ring provably could not hold it.

    Any command in the flush segment is a wrong segment or a real fault. Otherwise the driver's byte
    log is read: a reply before byte INIT_LATE_FIRST is a real fault, and a reply at that byte or
    later is the reading FIL exists to make, graded INVALID so that the row is not passed as a
    frame proof and the reading is the byte log. With no reply the absence is excused only on
    positive evidence from the ring: the reading says it wrapped and the flush segment's head was
    overwritten (fil_overwrite_problem), and the wait read more bytes than the ring's surviving
    activity holds together with the frame and the byte after the last poll. A ring with no
    measurable byte time is excused by the wait's full length on that same evidence."""
    head = "the CMD12 frame $4C 00 00 00 00 xx is not in the ring"
    if got:
        return "%s and the flush segment holds commands %s: the wrong segment or a real fault" % (
            head, got)
    problem, armed, read, polls = fil_byte_log(ctx)
    if problem:
        return "%s and %s" % (head, problem)
    overwrite = fil_overwrite_problem(ctx)
    replies = [(i + 1, b) for i, b in enumerate(polls) if not b & 0x80]
    early = [r for r in replies if r[0] < INIT_LATE_FIRST]
    late = [r for r in replies if r[0] >= INIT_LATE_FIRST]
    if early:
        return ("%s and the byte log (REC INIT LOG) %s, byte #%d = $%02X: a real "
                "fault, the frame was in the ring's reach" % (
                    head, FIL_EARLY_MARK, early[0][0], early[0][1]))
    if late:
        ctx.finding = True
        holds = ("the window cannot hold the frame" if overwrite is None else
                 "the window cannot be shown to have held the frame: %s" % overwrite)
        return ("%s: %s; the driver's byte log (REC INIT LOG) shows a reply at byte #%d = $%02X "
                "(bit 7 clear, after byte %d): this is %s, a finding, "
                "not a re-capture" % (head, holds, late[0][0], late[0][1], INIT_LATE_FIRST - 1,
                                      FIL_LATE_MARK))
    if overwrite is not None:
        return ("%s and the ring did not overwrite it: %s, so the missing frame is not explained "
                "by the window's length" % (head, overwrite))
    period = poll_byte_samples(txns)
    meta = getattr(ctx, "meta", None)
    segs = [s for s in flush_segments(ctx) if s.samples is not None]
    if period is not None and meta is not None and segs:
        have = sum(len(s.samples) for s in segs)
        need = (FIL_FRAME_BYTES + read + FIL_AFTER_BYTES) * period
        cannot = need > have
        basis = ("the flush segment's head was overwritten; the wait read %d bytes, and with the "
                 "frame and the byte after them that is %d samples at the %d samples a byte takes "
                 "in this capture, and the ring's surviving activity is %d" % (
                     read, need, period, have))
    else:
        cannot = read == armed
        basis = ("the flush segment's head was overwritten and the wait read its full %d bytes; "
                 "no byte time could be measured in this capture, so the rule that decided is the "
                 "full-length wait on a proven overwrite (a measurable byte time is compared with "
                 "the ring's surviving activity instead, and a wait that ended early is INVALID)"
                 % armed)
    if not cannot:
        return ("%s although the window could have held it (%s): the capture is incomplete" % (
            head, basis))
    ctx.partial = ("%s: %s, more than the window holds; the driver's byte log (REC INIT LOG) "
                   "is the reading" % (head, basis))
    return None


def read_lines(ctx):
    """[(read number, sector, status, call_us)] of the pass, from its REC RO read lines."""
    out = []
    for f in ctx.records("RO"):
        if "read" in f:
            out.append((to_int(f.get("read")), to_int(f.get("sector")), to_int(f.get("status")),
                        to_int(f.get("call_us"))))
    return sorted(out)


def order_ro(ctx):
    txns = transactions_of(ctx.segs)
    n17 = sum(1 for t in txns if t.command == 17)
    if ctx.sid == "RO-A2H":
        need = 1
    else:
        # The window is the pass's last three reads; the ring holds RING_US of them, and a read
        # longer than RO_SLOW_US is held only in its last ring, so its own CMD17 may be out.
        need, spent = 0, 0
        for _, _, _, us in reversed(read_lines(ctx)[-3:]):
            if us is None or us > RO_SLOW_US or spent + us > RING_US:
                break
            spent += us
            need += 1
    if n17 < max(need, 1):
        # A read too slow for the ring may have lost its own CMD17, but the ring still holds the
        # reads before it, and a ring with no decoded CMD17 at all proves nothing.
        return ("the ring holds %d decoded CMD17 transactions, the window's last reads need %d "
                "(at least 1; the ring holds %d us of them)" % (n17, need, RING_US))
    return None


def answer_ro(ctx):
    summary = [f for f in ctx.records("RO") if "reads" in f]
    if not summary:
        return "no REC RO summary line for seq %s" % ctx.seq
    s = summary[0]
    reads, fails = to_int(s.get("reads")), to_int(s.get("fails"))
    first, second = to_int(s.get("first_fail")), to_int(s.get("second_fail"))
    geometry = [f for f in ctx.records("RO") if "partition" in f]
    if not geometry or not all(to_int(geometry[0].get(k)) for k in ("partition", "reserved", "data")):
        return "the pass has no partition geometry: the read order could not be taken"
    if None in (reads, fails, first, second):
        return "the REC RO summary line is unreadable: %s" % s
    rows = read_lines(ctx)
    if len(rows) != reads:
        return "the summary says %d reads, the pass printed %d read lines" % (reads, len(rows))
    if ctx.sid in RO_PASS_READS:
        want = RO_PASS_READS[ctx.sid]
        if reads != want:
            return "the pass made %d reads, not its %d" % (reads, want)
    elif ctx.sid != "RO-A2H":
        want = second if fails >= 2 else RO_MAX_READS
        if reads != want:
            return "the pass made %d reads, not %d (to its second failing read, or %d)" % (
                reads, want, RO_MAX_READS)
    elif reads < 1:
        return "the pass made no read"
    if ctx.sid == "RO-A2":
        found = None
        for raw in ctx.chunk:
            m = RE_FIRST_FAIL.search(raw)
            if m:
                found = m.group(1)
        if found is None:
            return "no 'RO FIRST-FAIL index=' line after the pass"
        if found != (str(first) if first else "none"):
            return "RO FIRST-FAIL says %s, the pass's first failing read is %s" % (found, first)
    ctx.notes.append("reads %d, fails %d, first failing read %s, second %s" % (
        reads, fails, first or "none", second or "none"))
    return None


def order_fp(ctx):
    fp = ctx.one("FP")
    if fp is None or to_int(fp.get("probe1_sector")) is None:
        return None                                 # answer_fp names the missing line
    sector = to_int(fp.get("probe1_sector"))
    txns = transactions_of(ctx.segs)
    args = [command_arg(t) for t in txns if t.command == 24]
    # The window closes 400 us into probe 1's write, so the last write the ring holds is probe 1's.
    # SDHC and SDXC address by sector, SDSC by byte.
    if not args or args[-1] not in (sector, sector * 512):
        return ("the last CMD24 frame in the ring does not carry argument %d (or %d on a "
                "byte-addressed card): the CMD24 arguments held are %s" % (sector, sector * 512, args))
    return None


def answer_fp(ctx):
    fp = ctx.one("FP")
    if fp is None:
        return "no REC FP line for seq %s" % ctx.seq
    if to_int(fp.get("stamped")) != 1:
        return "stamped=%s: the watcher never saw the write diagnostic name probe 1's sector" % (
            fp.get("stamped"))
    stamp = to_int(fp.get("stamp_us"))
    if stamp is None or stamp < 0 or to_int(fp.get("probe1_sector")) is None:
        return "the REC FP line carries no stamp time or probe sector: %s" % fp
    ctx.notes.append("format_ok %s, probes proven %s, frozen %d us after probe 1's write began" % (
        fp.get("format_ok"), fp.get("probes_proven"), stamp))
    return None


def answer_fi(ctx):
    init = ctx.one("INIT")
    if init is None:
        return "no REC INIT line for seq %s" % ctx.seq
    missing = [k for k in ("cmd12_r1", "cmd0_tries", "cmd0_r1s", "cmd0_last", "cmd12_us", "probe")
               if k not in init]
    if missing:
        return "the REC INIT line lacks %s" % ", ".join(missing)
    ctx.notes.append("CMD12 reply %s, CMD0 tries %s, CMD0 replies %s, probe %s" % (
        init["cmd12_r1"], init["cmd0_tries"], init["cmd0_r1s"], init["probe"]))
    return None


def answer_fil(ctx):
    problem = answer_fi(ctx)
    if problem:
        return problem
    problem, armed, read, polls = fil_byte_log(ctx)
    if problem:
        return problem
    reply = next(((i + 1, b) for i, b in enumerate(polls) if not b & 0x80), None)
    late = next(((i + 1, b) for i, b in enumerate(polls)
                 if i + 1 >= INIT_LATE_FIRST and not b & 0x80), None)
    if late is not None:
        # the capture is good, and it is also the reading FIL exists to make: a finding
        ctx.finding = True
        ctx.notes.append("a reply at poll %d ($%02X): the late-R1 risk is real; this is %s, a "
                         "finding, not a re-capture" % (late[0], late[1], FIL_LATE_MARK))
    elif reply is not None:
        ctx.notes.append("a reply at byte %d ($%02X), before byte %d" % (
            reply[0], reply[1], INIT_LATE_FIRST))
    else:
        ctx.notes.append("no reply in the %d bytes the wait read (armed for %d)" % (read, armed))
    other = [(i + 1, b) for i, b in enumerate(polls) if b != 0xFF]
    ctx.notes.append("the byte log holds %s" % (
        "non-$FF byte(s) " + listed_bytes(other) if other else "no non-$FF byte"))
    return None


def order_w(ctx):
    txns = transactions_of(ctx.segs)
    if ctx.sid == "W0":
        if not any(t.command == 24 for t in txns):
            return "no CMD24 frame is in the ring: the capture is incomplete"
        return None
    if ctx.sid == "W1":
        args = [command_arg(t) for t in txns if t.command == 17]
        if len(args) < 2 or args[-1] != args[-2]:
            return ("the ring does not hold two CMD17 frames with one argument (it holds %s): "
                    "the capture is incomplete" % args)
        return None
    i12, bad = cmd12_frame(txns)
    if bad:
        return bad
    if ctx.sid == "W2b":
        if i12 < 0:
            return "the CMD12 frame $4C 00 00 00 00 xx is not in the ring: the capture is incomplete"
        return None
    # W2
    if i12 < 0:
        if any(t.command == 17 for t in txns):
            ctx.notes.append(W2_PARTIAL + " (its busy outlasted the span), so the read after's part "
                             "is read and the next reproduction runs W2b, which is now owed")
            return None
        return "neither the CMD12 frame nor a CMD17 is in the ring: the capture is incomplete"
    if not any(t.command == 17 for t in txns[i12 + 1:]):
        return "the CMD12 frame is held but no CMD17 follows it: the capture is incomplete"
    return None


def answer_w(ctx):
    if ctx.sid != "W2":
        return None
    m, why = ctx.software_line()
    if m is not None:
        ctx.notes.append("software line: read after %s, no-answer %s, CMD12 stops %s" %
                         m.groups()[1:])
        return None
    return ("no '[wire34] seq=%s read after .., no-answer .., CMD12 stops ..' line (%s): without it "
            "a silent read after cannot be told from a read that timed out" % (ctx.seq, why))


# One rule for each id of the table's sections 6.5 to 6.8.
WIRE_RULES = {
    "FI": WireRule("FI", by="watcher", guard=False, hp=False, order=order_fi, answer=answer_fi),
    "FIL": WireRule("FIL", by="watcher", guard=False, hp=False, order=order_fil, answer=answer_fil),
    "RO-A1a": WireRule("RO", by="caller", guard=True, order=order_ro, answer=answer_ro),
    "RO-A1b": WireRule("RO", by="caller", guard=True, order=order_ro, answer=answer_ro),
    "RO-A2": WireRule("RO", by="caller", guard=True, order=order_ro, answer=answer_ro),
    "RO-C": WireRule("RO", by="caller", guard=False, order=order_ro, answer=answer_ro),
    "RO-D": WireRule("RO", by="caller", guard=True, order=order_ro, answer=answer_ro),
    "RO-A2H": WireRule("RO", by="watcher", guard=True, order=order_ro, answer=answer_ro),
    "FP": WireRule("FP", by="watcher", guard=False, hp=False, order=order_fp, answer=answer_fp),
    "W0": WireRule("W0", by="either", guard=False, order=order_w, answer=answer_w),
    "W1": WireRule("W1", by="caller", guard=False, order=order_w, answer=answer_w),
    "W2": WireRule("W2", by="either", guard=False, order=order_w, answer=answer_w),
    "W2b": WireRule("W2b", by="caller", guard=False, order=order_w, answer=answer_w),
}
LINE_GROUPS = ("RB", "OS")                  # the groups that carry no ring
ALL_GROUPS = tuple(sorted({r.group for r in WIRE_RULES.values()})) + LINE_GROUPS
BASE_GROUP = "base"                         # the ordinary recorder arms, the one-shot arms and the N/A rows
# every name --expect-arms takes besides "all" and BASE_GROUP; "all" covers ALL_GROUPS only
NAMED_GROUPS = ALL_GROUPS + OPTIONAL_GROUPS + tuple(RECORDER_ARM_GROUP.values())


def grade_unrecorded(label, chunk, source):
    """The grade of a REC CAPTURE with win=NOT_REACHED or win=REFUSED. Neither dumps anything (the
    first froze the recorder with nothing to read, the second armed nothing); a capture that dumped
    anything contradicts its own window and is INVALID."""
    win = label.get("win")
    dumps = rec_extract.parse_dumps(chunk)
    if rec_extract.HEAD_META in dumps or rec_extract.HEAD_RING in dumps:
        return Outcome(INVALID, "integrity: a %s capture dumps nothing, but the transcript "
                       "holds a REC META or REC RING block after it" % win, source)
    for raw in chunk:
        m = RE_REC_LINE.search(raw)
        if m and m.group(1) == "READING":
            f = parse_fields(m.group(2))
            if f.get("seq") == label.get("seq") and f.get("ring_dump") not in (0, None):
                return Outcome(INVALID, "health: a %s capture reports ring_dump=%s, not 0" % (
                    win, f.get("ring_dump")), source)
    if win == REFUSED_WIN:
        return Outcome(REFUSED, "nothing was recorded: the recorder refused a call (its arm, trigger "
                       "or mark), its capture cog did not report done, or the recording was never "
                       "started (the line under the label names the status), and the run was "
                       "unrecorded. It gives no reading; its window is repeated", source)
    return Outcome(NOT_REACHED, "the window's stamp was never posted: the recorder was frozen and "
                   "nothing was dumped. The run gives no reading and is not a reproduction attempt; "
                   "its window is repeated at the next run", source)


def check_readback(record, cid_parts, cid_failed, not_located):
    """(status, reason) for one read-back record: the sector located, read once, classified."""
    if not_located is not None and not record:
        return INVALID, "answer: the scratch sector was not located (status %d)" % not_located
    words = record["words"]
    status = to_int(words.get("status"))
    if status != 0:
        return INVALID, "answer: the scratch sector's read returned status %s, the arm reads it once" \
            % words.get("status")
    cls = words.get("class")
    if cls not in RB_CLASSES:
        return INVALID, "answer: class %r is none of %s" % (cls, ", ".join(RB_CLASSES))
    if to_int(words.get("sector")) is None or not words.get("crc16"):
        return INVALID, "answer: the summary line has no sector or CRC-16: %s" % words
    positions = [p for p, _ in record["positions"]]
    if cls == "pattern" and positions != list(RB_POSITIONS):
        return INVALID, ("answer: a pattern block prints the nonce each of the eight positions %s "
                         "implies, in that order; the record holds %s" % (list(RB_POSITIONS), positions))
    if cls != "pattern" and positions:
        return INVALID, "answer: class %s prints no position nonces, but %d were printed" % (
            cls, len(positions))
    if record["bytes"] != {"0-7", "8-15"}:
        return INVALID, "answer: the block's first 16 bytes were not both printed"
    if cid_parts != {"0-7", "8-15"}:
        return INVALID, "answer: the card's CID was not printed" + (
            " (the CID read failed)" if cid_failed else "")
    note = "class %s, sector %s" % (cls, words.get("sector"))
    if cls == "pattern":
        note += "; nonce by position: " + ", ".join("%d=%s" % (p, n) for p, n in record["positions"])
    return VALID, "all checks hold; " + note


def os_read_problem(got):
    """The read-order one-shot holds one read: it opens on that read's CMD17."""
    if not got or got[0] != 17 or got.count(17) != 1:
        return "decoded commands %s: the capture must open on one read's CMD17 and hold one read" % got
    return None


def check_recorder(table, row, label, chunk, setup, lines=None, ensure=False):
    """(status, reason) for one recorder capture against its row.

    setup is the log's REC SETUP fields, with hs_decline added (LogScan.hs_decline): on a card
    that declined high speed the high-speed arm's rows are graded as hs_decline_def() gives them,
    at the default speed. ensure grades an ENSURE window, which scores nothing in the vehicle and
    prints no answer: every check but the answer's."""
    sdef, win = row.sdef, row.win
    rule = row.rule
    hs_decline = row.vlabel == "HS" and bool(setup) and bool(setup.get("hs_decline"))
    if hs_decline:
        sdef = hs_decline_def(table, sdef)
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
    notes = []
    early = None                            # window_outlived_call(): the call returned first
    if rule is not None:
        accepted = ("caller", "watcher") if rule.by == "either" else (rule.by,)
        if reading.get("frozen_by") not in accepted:
            return INVALID, "health: window %s was frozen by %s, not the %s" % (
                win, reading.get("frozen_by"), " or ".join(accepted))
        wanted_by = reading.get("frozen_by")
        if rule.by == "either" and wanted_by == "caller":
            notes.append("frozen by the suite cog: the window had not come when the call returned, "
                         "so the ring holds the whole call")
        needs_guard = rule.guard
    else:
        wanted_by = "caller" if win in CALLER_WINDOWS else "watcher"
        if reading.get("frozen_by") != wanted_by:
            short = window_outlives_segment(win, label, segs, reading)
            if short:
                return NOT_RUN, short
            early = window_outlived_call(win, label, reading)
            if early is None:
                return INVALID, "health: window %s was frozen by %s, not the %s (it degraded to " \
                    "FULL)" % (win, reading.get("frozen_by"), wanted_by)
            wanted_by = "caller"
        needs_guard = sdef.sid not in NO_GUARD
    if needs_guard and reading.get("guard_joined") != 1:
        return INVALID, "health: the call did not begin inside the guard's segment"
    if hs_decline and label.get("speed") != "default":
        return INVALID, "health: the card declined high speed but the label says speed=%s" % (
            label.get("speed"))
    problem = hp_problem(sdef, label, hs_decline) if rule is None or rule.hp else None
    if problem:
        return INVALID, "health: " + problem
    if not hs_decline and row.vlabel == "HS" and sdef.sid != "SP1" and \
            label.get("speed") != "high":
        refused = setup.get("hs_decline_refused") if setup else None
        return INVALID, "health: high speed not active (speed=%s)%s" % (
            label.get("speed"), "; not graded as a decline: " + refused if refused else "")
    # 3. decode
    rec_extract.decode_segments(meta, segs, layout)
    for seg in segs:
        if seg.samples is not None and seg.decode_error:
            return INVALID, "decode: segment %d: %s" % (seg.index, seg.decode_error)
    # 4. order
    crc_on = setup.get("crc_checking") if setup else None
    cmd23_on = setup.get("cmd23") if setup else None
    w_target = reading.get("w_target", -1) if wanted_by == "watcher" else -1
    if rule is not None:
        ctx = WireCtx(table, row, label, reading, segs, w_target, chunk, lines)
        ctx.meta = meta
        problem = rule.order(ctx)
        if problem:
            return Graded(INVALID, "order: " + problem, ctx.finding)
        problem = rule.answer(ctx)
        if problem:
            return Graded(INVALID, "answer: " + problem, ctx.finding)
        notes += ctx.notes
        if ctx.partial:
            return Graded(NOT_RUN, ctx.partial + "; " + "; ".join(notes), ctx.finding)
        return Graded(VALID, "all checks hold" + ("; " + "; ".join(notes) if notes else ""),
                      ctx.finding)
    got_cmds = commands_of(segs, w_target)
    if early is not None:
        # The ring holds what a FULL capture of the call holds: the whole call when it did not
        # wrap, else its tail. Its order and answer are checked as FULL's; when both hold, the
        # window the row asks for is one this card's timing cannot give.
        reason, whole = early
        if not whole:
            # A wrapped ring is a tail only when the call outran it: a call shorter than the ring
            # (less the guard's allowance) cannot fill it, so its wrap is the recorder's fault.
            span = ring_span_us(meta, label)
            freeze_us = reading.get("freeze_us")
            if not span or not isinstance(freeze_us, int) or freeze_us < span - GUARD_MARGIN_US:
                return INVALID, "health: window %s was frozen by the caller with its ring " \
                    "wrapped, but the call ran %s us to its freeze, short of the ring's %s us" % (
                        win, freeze_us, "%.0f" % span if span else "unknown")
        problem = order_problem(table, sdef, "FULL", got_cmds, crc_on, cmd23=cmd23_on,
                                as_tail=not whole, whole=whole)
        if problem:
            return INVALID, "order: " + problem
        if not ensure:
            problem = answer_problem(sdef, fields.get("ANSWER"), segs, hs_decline)
            if problem:
                return INVALID, "answer: " + problem
        if whole:
            return NOT_RUN, "%s, which holds the whole call, %s, as expected" % (
                reason, collapse(got_cmds))
        return NOT_RUN, "%s, which holds %s, a tail of the expected %s" % (
            reason, collapse(got_cmds), expected_commands(sdef, crc_on, cmd23_on))
    doubt = guard_in_doubt(sdef.sid, win, reading, meta, label) if needs_guard else None
    problem, guard_note = order_with_guard(table, sdef, win, got_cmds, crc_on, doubt, cmd23_on)
    if problem:
        outlived = fit_outlived_ring(sdef, win, reading, meta, label)
        if outlived and order_problem(table, sdef, win, got_cmds, crc_on, cmd23=cmd23_on,
                                      as_tail=True) is None:
            # The answer does not depend on the ring: a wrong status, count or read-back is
            # INVALID whatever the ring held.
            answer = None if ensure else answer_problem(sdef, fields.get("ANSWER"), segs,
                                                        hs_decline)
            if answer:
                return INVALID, "answer: " + answer
            return NOT_RUN, "%s, which held %s, a tail of the expected %s" % (
                outlived, collapse(got_cmds), expected_commands(sdef, crc_on, cmd23_on))
        if (ensure or (hs_decline and sdef.sid == "SP1" and win in CALLER_WINDOWS)) and \
                not got_cmds:
            # On a card that declined, an attempt that outran the ring by more than its last
            # command leaves a ring that holds only that command's data phase: a decoded
            # transaction whose frame the ring cut. The decline itself is proven on the log's
            # other rings (hs_decline_wire). A ring that decodes no transaction at all is not this.
            span = ring_span_us(meta, label)
            freeze_us = reading.get("freeze_us")
            held = any(seg.decoded is not None and seg.decoded.transactions for seg in segs)
            if held and span and reading.get("wrapped") == 1 and isinstance(freeze_us, int) and \
                    freeze_us > span:
                answer = None if ensure else answer_problem(sdef, fields.get("ANSWER"), segs,
                                                            hs_decline)
                if answer:
                    return INVALID, "answer: " + answer
                return NOT_RUN, ("the attempt ran %d us to its freeze and the ring holds %.0f us, "
                                 "its last part, which holds no command frame" % (freeze_us, span))
        return INVALID, "order: " + problem
    # 5. answer
    problem = None if ensure else answer_problem(sdef, fields.get("ANSWER"), segs, hs_decline)
    if problem:
        return INVALID, "answer: " + problem
    return VALID, "all checks hold" + ("; " + guard_note if guard_note else "")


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
    if spec.commands is None:
        problem = os_read_problem(got)
        if problem:
            return INVALID, "order: " + problem
    elif got != spec.commands:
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
                 reason="", rule=None):
        self.kind = kind                    # rec | oneshot | lines | na
        self.rule = rule                    # a wire-item row's WireRule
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
        self.finding = False                # the capture is the reading, not a fault (INVALID or VALID)

    def key(self):
        return (self.vlabel, self.clk, self.sid, self.win, self.rep)

    def as_dict(self):
        return {"status": self.status, "arm": self.arm, "scenario": self.sid,
                "window": self.win, "clock_mhz": self.clk, "repeat": self.rep,
                "reason": self.reason, "source": self.source, "finding": self.finding}


def expected_rows(table, include_extra=True, oneshot_reps=2, recorder=True, oneshot=True,
                  wire=False):
    """Every row the table expects. The wire-item rows (and the read-order one-shot's, which the
    one-shot list carries) are the optional groups: a caller that wants them takes them with
    wire=True and keeps only the groups it holds, as keep_wire_rows() does."""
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
    if recorder and wire:
        for letter, vlabel, clk, section in WIRE_ARMS:
            for sdef in table.arms.get((section, False)) or []:
                rule = WIRE_RULES.get(sdef.sid)
                if rule is None:
                    raise TableError("section %s names %s, which has no grading rule" % (
                        section, sdef.sid))
                if letter in ARM_OWN_GROUP:
                    rule = rule.in_group(ARM_OWN_GROUP[letter])
                for win in sdef.windows:
                    for rep in range(1, WIRE_REPS + 1):
                        rows.append(Row("rec", letter, sdef.sid, win, clk, rep, sdef, vlabel,
                                        rule=rule))
        for sdef in table.arms.get((LINES_SECTION, False)) or []:
            if sdef.sid == "RB":
                rows.append(Row("lines", "READBACK", "RB", "-", None, 1, sdef, "READBACK"))
    if oneshot:
        for spec in ONE_SHOT_ARMS:
            if spec.optional and not wire:
                continue
            for clk in spec.clocks:
                for rep in range(1, (spec.reps or oneshot_reps) + 1):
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


class Graded(tuple):
    """A recorder capture's (status, reason) with `finding` beside it: True when the capture is the
    reading itself (a late reply in the init's byte log), whatever its status. It unpacks as the
    pair."""

    def __new__(cls, status, reason, finding=False):
        obj = tuple.__new__(cls, (status, reason))
        obj.finding = finding
        return obj


class Outcome(object):
    def __init__(self, status, reason, source, finding=False):
        self.status, self.reason, self.source = status, reason, source
        self.finding = finding


def row_names(row):
    """The group names --expect-arms can call a row by: its wire-item group, or BASE_GROUP for an
    ordinary row (the recorder arms in RECORDER_ARM_GROUP are also called by their own name)."""
    g = row_group(row)
    if g is not None:
        return {g}
    names = {BASE_GROUP}
    if row.kind == "rec" and row.arm in RECORDER_ARM_GROUP:
        names.add(RECORDER_ARM_GROUP[row.arm])
    return names


def row_group(row):
    """The wire-item group a row belongs to, or None for a row every inventory expects."""
    if row.kind == "rec" and row.rule is not None:
        return row.rule.group
    if row.kind == "lines":
        return "RB"
    if row.kind == "oneshot" and row.spec.optional:
        return "OS"
    return None


def inventory(table, files, include_extra=True, oneshot_reps=2, recorder=True, oneshot=True,
              wire=True, expect_groups=()):
    """Match every capture in the transcripts to its row and grade it.

    A wire-item row (row_group) is expected only when a transcript holds a capture of its group,
    or when expect_groups names the group ("all" names every one)."""
    rows = expected_rows(table, include_extra, oneshot_reps, recorder, oneshot, wire)
    problems = check_counts(table, rows) if recorder else []
    unmatched = []
    rec_pool = {}
    one_pool = {}
    lines_pool = []
    os_pool = {}                            # (MHz, rep) -> attempts at the read-order captures
    os_evidence = []                        # what each read-order build's header says it owes
    seen_groups = set()                     # groups a capture shows though it matched no row
    run_notes = {}                          # group -> what the vehicle printed when it did not record
    ro_slow = [False]
    row_by_key = {r.key(): r for r in rows if r.kind == "rec"}

    for path in files:
        scan = LogScan(path)
        arm_setup = scan.setup
        for label, chunk in scan.recorder:
            mhz = label["clk"] // 1_000_000 if isinstance(label.get("clk"), int) else None
            if label.get("win") in (NOT_REACHED_WIN, REFUSED_WIN):
                # No window of its own: the capture says the stamp was never posted, or that the
                # build did not fit, so it is matched on the arm, clock, id and repeat.
                cands = [r for r in rows if r.kind == "rec" and (r.vlabel, r.clk, r.sid, r.rep) ==
                         (label.get("arm"), mhz, label.get("id"), label.get("rep"))]
                if not cands:
                    unmatched.append({"source": scan.name, "what": "recorder seq=%s %s" % (
                        label.get("seq"), " ".join("%s=%s" % kv for kv in sorted(label.items())
                                                  if kv[0] in ("id", "arm", "clk", "win", "rep"))),
                        "why": "no expected row has this arm, clock, id and repeat "
                           "(the capture's clock is %s MHz)" % mhz})
                    seen_groups |= groups_for(label.get("arm"), label.get("id"), mhz)
                elif len(cands) > 1:
                    # An ordinary scenario has a row for each of its windows, and the label names
                    # none, so there is no one row to grade; it stays unmatched.
                    unmatched.append({"source": scan.name, "what": "recorder seq=%s %s" % (
                        label.get("seq"), " ".join("%s=%s" % kv for kv in sorted(label.items())
                                                  if kv[0] in ("id", "arm", "clk", "win", "rep"))),
                        "why": "win=%s is ambiguous: %s has rows for the windows %s" % (
                            label.get("win"), label.get("id"), ", ".join(c.win for c in cands))})
                    seen_groups |= groups_for(label.get("arm"), label.get("id"), mhz)
                else:
                    rec_pool.setdefault(cands[0].key(), []).append(
                        grade_unrecorded(label, chunk, scan.name))
                continue
            key = (label.get("arm"), mhz, label.get("id"), label.get("win"), label.get("rep"))
            row = row_by_key.get(key)
            if row is None and scan.hs_decline and label.get("win") == ENSURE_WIN:
                # An ENSURE window is no row: the vehicle tries high speed again ahead of a data
                # capture and scores nothing. On a card that declined, each is graded as SP1's
                # decline, FULL's checks without the answer, and is listed with its verdict.
                sp1 = [r for r in rows if r.kind == "rec" and r.vlabel == "HS" and r.clk == mhz
                       and r.sid == "SP1" and r.win == "FULL"]
                if sp1:
                    status, reason = check_recorder(table, sp1[0], label, chunk, arm_setup,
                                                    scan.lines, ensure=True)
                    unmatched.append({"source": scan.name, "checked": status,
                                      "what": "recorder seq=%s id=%s win=%s rep=%s" % (
                                          label.get("seq"), label.get("id"), label.get("win"),
                                          label.get("rep")),
                                      "why": "%s: %s" % (DISPLAY_STATUS.get(status, status),
                                                         reason)})
                    continue
            if row is None:
                unmatched.append({"source": scan.name, "what": "recorder seq=%s %s" % (
                    label.get("seq"), " ".join("%s=%s" % kv for kv in sorted(label.items())
                                              if kv[0] in ("id", "arm", "clk", "win", "rep"))),
                    "why": "no expected row has this arm, clock, id, window and repeat "
                           "(the capture's clock is %s MHz)" % mhz})
                seen_groups |= groups_for(label.get("arm"), label.get("id"), mhz)
                continue
            graded = check_recorder(table, row, label, chunk, arm_setup, scan.lines)
            status, reason = graded
            rec_pool.setdefault(key, []).append(
                Outcome(status, reason, scan.name, getattr(graded, "finding", False)))
            if label.get("id") == "RO-A2":
                ro_slow[0] = ro_slow[0] or a2_second_read_slow(chunk, label)
        # A run that printed its setup line, or the formatter probe's NOT RUN line, but no label
        # still shows its group ran.
        if scan.setup and scan.setup.get("arm") in SETUP_ARMS:
            seen_groups |= setup_groups(scan.setup.get("arm"), scan.test_ids)
        if scan.fp_not_run is not None:
            # The line's own clock says which download printed it; a line without a clock is
            # read as the 320 MHz row's.
            fp_clocks = fp_clock_groups()
            note_mhz = scan.fp_not_run_mhz if scan.fp_not_run_mhz is not None else 320
            note_group = fp_clocks.get(note_mhz)
            if note_group is None:
                unmatched.append({"source": scan.name, "what": "REC FP NOT RUN at %s MHz" % note_mhz,
                                  "why": "no expected row is the format probe at this clock "
                                         "(%s MHz)" % ", ".join(str(c) for c in sorted(fp_clocks))})
            else:
                seen_groups.add(note_group)
                run_notes[note_group] = "the vehicle printed 'REC FP NOT RUN: %s'" % scan.fp_not_run
        if scan.readbacks or scan.not_located is not None:
            seen_groups.add("RB")
            rb_rows = [r for r in rows if r.kind == "lines"]
            if not rb_rows and recorder and wire:
                unmatched.append({"source": scan.name, "what": "read-back record",
                                  "why": "the scenario table has no RB row"})
            for record in scan.readbacks or [None]:
                if rb_rows:
                    status, reason = check_readback(record, scan.cid_parts, scan.cid_failed,
                                                    scan.not_located)
                    lines_pool.append(Outcome(status, reason, scan.name))
        for sid, rep, win, reason in scan.not_run:
            mhz = arm_setup["clk"] // 1_000_000 if arm_setup and \
                isinstance(arm_setup.get("clk"), int) else None
            key = (arm_setup.get("arm") if arm_setup else None, mhz, sid, win, rep)
            row = row_by_key.get(key)
            if row is None:
                unmatched.append({"source": scan.name, "what": "NOT RUN %s rep %s %s" % (
                    sid, rep, win), "why": "no expected row, or the log has no REC SETUP line"})
                seen_groups |= groups_for(arm_setup.get("arm") if arm_setup else None, sid)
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
                if "OS_READ_ORDER" in (block["header"].get("arm") or "").split("+"):
                    seen_groups.add("OS")
                continue
            if spec.name == OS_NAME:
                # The two captures of a run line are told apart by the k= the capture carries:
                # k = 2 is the good read, any other k is the build's failing index.
                seen_groups.add("OS")
                k = to_int(block["header"].get("k"))
                owed = os_fail_index(block["header"].get("arm"))
                if owed is not None:
                    os_evidence.append(owed)
                if k is None:
                    unmatched.append({"source": scan.name, "what": "one-shot arm=%s sysclk=%s" % (
                        block["header"].get("arm"), block["header"].get("sysclk")),
                        "why": "the read-order capture carries no k= field, so its row cannot be told"})
                    continue
                status, reason = check_oneshot(spec, block, scan.hs_state, truncated)
                rep = 1 if k == 2 else 2
                if status == VALID and rep == 2 and isinstance(owed, int) and k != owed:
                    status, reason = INVALID, ("answer: k=%d is not the failing index %d the build "
                                               "names" % (k, owed))
                if status == VALID:
                    status, reason = os_outcome(block["header"], k, rep, owed, reason)
                os_pool.setdefault((mhz, rep), []).append(Outcome(status, reason, scan.name))
                continue
            status, reason = check_oneshot(spec, block, scan.hs_state, truncated)
            one_pool.setdefault((spec.name, mhz), []).append(Outcome(status, reason, scan.name))

    for key, row in row_by_key.items():
        pool = rec_pool.get(key)
        if pool:
            settle_row(row, pool)
    for pool_key, pool in one_pool.items():
        slots = sorted((r for r in rows if r.kind == "oneshot" and
                        (r.sid, r.clk) == pool_key), key=lambda r: r.rep)
        ordered = [o for o in pool if o.status == VALID] + [o for o in pool if o.status != VALID]
        for row, out in zip(slots, ordered):
            row.status, row.reason, row.source = out.status, out.reason, out.source
        if slots and len(ordered) > len(slots):
            # the captures past the last repeat are further attempts of it, never unmatched
            settle_row(slots[-1], [ordered[len(slots) - 1]] + ordered[len(slots):])
        elif not slots:
            # no row at all (the run expects no one-shot arm): as before, each one is unmatched
            for out in ordered:
                unmatched.append({"source": out.source, "what": "one-shot %s %d MHz" % pool_key,
                                  "why": "more captures than the 0 repeats expected"})
    for (mhz, rep), pool in os_pool.items():
        if not any(r.kind == "oneshot" and r.spec.optional and (r.clk, r.rep) == (mhz, rep)
                   for r in rows):
            for out in pool:
                unmatched.append({"source": out.source, "what": "one-shot %s %d MHz" % (OS_NAME, mhz),
                                  "why": "more captures than the 0 repeats expected"})
    for row in rows:
        if row.kind == "oneshot" and row.spec.optional:
            pool = os_pool.get((row.clk, row.rep))
            if pool:
                settle_row(row, pool)
        if row.kind == "lines" and lines_pool:
            settle_row(row, lines_pool)
    kept = settle_wire_rows(rows, rec_pool, ro_slow[0], os_evidence, expect_groups,
                            seen_groups, run_notes)
    for r in rows:
        if r not in kept and r.kind != "na" and r.status != MISSING:
            # --expect-arms left this row out of the grade, but a transcript holds its capture
            unmatched.append({"source": r.source, "what": "%s %s %s %s%s" % (
                r.arm, r.sid, r.win, ("%s MHz" % r.clk) if r.clk else "-",
                (" rep %s" % r.rep) if r.rep else ""),
                "group": row_group(r) or BASE_GROUP, "why": "not graded (group not named)"})
    return kept, unmatched, problems


ARM_GROUPS = {"FI": ("FI", "FIL"), "RO": ("RO",), "FP": ("FP",), "READBACK": ("RB",),
              "WIRE34": ("W0", "W1", "W2", "W2b")}


GROUP_ARM = {g: arm for arm, groups in ARM_GROUPS.items() for g in groups}
SETUP_ARMS = ("FI", "RO", "READBACK")       # the arms whose vehicle prints a REC SETUP line


def fp_clock_groups():
    """The format probe's group at each clock it has a row for: {MHz: group}."""
    return {clk: ARM_OWN_GROUP.get(letter, "FP")
            for letter, vlabel, clk, _ in WIRE_ARMS if vlabel == "FP"}


def groups_for(arm, cid, mhz=None):
    """The wire-item groups a capture that matched no row still shows the run held. A wire id is
    the id of its own arm only (the suite's W1 and W2 are also arm A to D's ordinary ids), so the
    group is keyed by (arm, id): the id's group when both agree, else every group of the arm. The
    format probe has a group per clock: a capture at a clock with a row marks that clock's group,
    and one at any other clock marks every clock's group, so no row of it passes unexamined."""
    if arm == "FP":
        by_clock = fp_clock_groups()
        return {by_clock[mhz]} if mhz in by_clock else set(by_clock.values())
    rule = WIRE_RULES.get(cid)
    if rule is not None and GROUP_ARM.get(rule.group) == arm:
        return {rule.group}
    return set(ARM_GROUPS.get(arm, ()))


def setup_groups(arm, test_ids):
    """The groups a REC SETUP line of a wire arm shows the run held: those whose test titles the
    transcript printed, else every group of the arm."""
    named = {WIRE_RULES[i].group for i in test_ids
             if i in WIRE_RULES and GROUP_ARM.get(WIRE_RULES[i].group) == arm}
    return named or set(ARM_GROUPS.get(arm, ()))


def os_fail_index(arm):
    """What the read-order build's own header says of its second capture: "none" for
    OS_FAIL_NONE, the failing index for OS_FAIL_TENS_<d> with OS_FAIL_UNITS_<d>, else None."""
    tokens = (arm or "").split("+")
    if "OS_FAIL_NONE" in tokens:
        return "none"
    digits = dict(m.groups() for m in (RE_OS_DIGITS.match(t) for t in tokens) if m)
    if "TENS" in digits and "UNITS" in digits:
        return 10 * int(digits["TENS"]) + int(digits["UNITS"])
    return None


def os_outcome(header, k, rep, owed, reason):
    """The read-order capture's grade once the outcome its header carries is read: kstatus= (the
    signed status read k returned) and first_fail= (the first read from 1 to k that returned an
    error, or "none"). A capture without kstatus= is graded as it was. The failing-index capture
    (rep 2) of a read that succeeded did not reproduce the failure: INVALID. An earlier first
    failure j < k is named in the reason. The k = 2 capture of a build with no failing index (rep 1,
    OS_FAIL_NONE) whose read 2 failed stays VALID, and its reason says read 2 is then the failing
    read; in a build that names a failing index, its reason says it is not a good read. Returns
    (status, reason)."""
    kstatus = to_int(header.get("kstatus"))
    if kstatus is None:
        return VALID, reason
    first = to_int(header.get("first_fail"))
    earlier = " (first failing read: %d, before k=%d)" % (first, k) \
        if first is not None and first < k else ""
    if rep == 2:
        if kstatus == 0:
            return INVALID, "not reproduced: read k=%d succeeded%s" % (k, earlier)
        return VALID, reason + earlier
    if owed == "none" and kstatus < 0:
        return VALID, reason + "; read 2 failed (status %d), so it is the failing read" % kstatus + earlier
    if kstatus < 0:
        return VALID, reason + "; read 2 failed (status %d): this capture is not a good read" % kstatus \
            + earlier
    return VALID, reason + earlier


def attempts_note(pool):
    """Every attempt at one row, by status, quoting the INVALID one, or each of them when several."""
    n = {}
    for o in pool:
        n[o.status] = n.get(o.status, 0) + 1
    parts = ["%d %s" % (n.get(VALID, 0), VALID), "%d %s" % (n.get(INVALID, 0), INVALID)]
    bad = [o for o in pool if o.status == INVALID]
    if len(bad) == 1:
        parts[1] += " (first INVALID: %s [%s])" % (bad[0].reason, bad[0].source)
    elif bad:
        parts[1] += " (each INVALID: %s)" % "; ".join(
            "attempt %d: %s [%s]" % (i + 1, o.reason, o.source) for i, o in enumerate(bad))
    parts += ["%d %s" % (n[s], s) for s in (NOT_RUN, NOT_REACHED, REFUSED) if n.get(s)]
    return "%d attempts: %s" % (len(pool), ", ".join(parts))


def settle_row(row, pool):
    """The row takes its best attempt: VALID, then NOT RUN, then the last INVALID, then a window
    that was not reached or refused. The FIL row differs in three ways. An INVALID attempt that
    read a late reply with the frame absent (the reading, a finding) or an early reply with the
    frame absent (a real fault) decides the row even beside a VALID one: the row is INVALID, its
    reason names every such attempt, and it is a finding only when no real fault is among them. A
    VALID attempt that read a late reply with the frame present is a good capture and is also a
    finding: with no deciding attempt the row takes it, stays VALID, and is flagged a finding.
    Without such an attempt the row ranks INVALID above NOT RUN, since its NOT RUN attempt is a
    capture that proved nothing. The reason counts every attempt, so a VALID never hides one that
    failed."""
    if row.sid == "FIL":
        late = [o for o in pool if o.status == INVALID and o.finding]
        early = [o for o in pool if o.status == INVALID and FIL_EARLY_MARK in o.reason]
        deciding = [o for o in pool if o in late or o in early]
        if deciding:
            row.status, row.source = INVALID, deciding[-1].source
            row.reason = deciding[0].reason if len(deciding) == 1 else "; ".join(
                "attempt %d: %s [%s]" % (i + 1, o.reason, o.source) for i, o in enumerate(deciding))
            row.finding = not early
            if len(pool) > 1:
                row.reason += " (%s)" % attempts_note(pool)
            return
    valid = next((o for o in pool if o.status == VALID and o.finding), None) \
        if row.sid == "FIL" else None
    if valid is not None:
        row.status, row.reason, row.source = valid.status, valid.reason, valid.source
        row.finding = True
        if len(pool) > 1:
            row.reason += " (%s)" % attempts_note(pool)
        return
    valid = next((o for o in pool if o.status == VALID), None)
    not_run = next((o for o in pool if o.status == NOT_RUN), None)
    invalid = next((o for o in reversed(pool) if o.status == INVALID), None)
    ranked = (valid, invalid, not_run) if row.sid == "FIL" else (valid, not_run, invalid)
    chosen = next((o for o in ranked if o is not None), None) \
        or next((o for o in pool if o.status in (NOT_REACHED, REFUSED)), None) or pool[-1]
    row.status, row.reason, row.source = chosen.status, chosen.reason, chosen.source
    if len(pool) > 1:
        row.reason += " (%s)" % attempts_note(pool)


def a2_second_read_slow(chunk, label):
    """Whether pass A2's second failing read ran longer than RO_SLOW_US, which is what makes the
    further pass A2H part of the run."""
    seq = to_int(str(label.get("seq")))
    second, calls = 0, {}
    for raw in chunk:
        m = RE_WIRE_REC.search(raw)
        if not m or m.group(1) != "RO":
            continue
        f = raw_fields(m.group(2))
        if to_int(f.get("seq")) != seq:
            continue
        if "second_fail" in f:
            second = to_int(f.get("second_fail")) or 0
        if "read" in f:
            calls[to_int(f.get("read"))] = to_int(f.get("call_us"))
    return second > 0 and (calls.get(second) or 0) > RO_SLOW_US


def parse_expect_arms(text):
    """(the canonical group names, the names that are none) of a comma list: group names are
    matched without regard to case and blanks around a name are ignored."""
    canon = {g.lower(): g for g in NAMED_GROUPS}
    canon.update({"all": "all", BASE_GROUP.lower(): BASE_GROUP})
    groups, bad = [], []
    for item in text.split(","):
        item = item.strip()
        if not item:
            continue
        if item.lower() in canon:
            groups.append(canon[item.lower()])
        else:
            bad.append(item)
    return groups, bad


def groups_without_rows(groups, rows):
    """The named --expect-arms groups (not "all") that no graded row belongs to."""
    have = set()
    for r in rows:
        have |= row_names(r)
    return [g for g in groups if g != "all" and g not in have]


def keep_wire_rows(rows, present, forced=()):
    """The rows an inventory expects. With no forced groups: every ordinary (base) row, and a
    wire-item row only when its group is in present (the groups the transcripts hold). With forced
    groups (--expect-arms): exactly the groups named; the base rows only when BASE_GROUP or "all"
    is named; "all" adds the base rows and ALL_GROUPS to the other names, never the optional
    groups (FP300), which it takes only when they are named beside it."""
    if not forced:
        return [r for r in rows if row_group(r) is None or row_group(r) in present]
    named = set(forced) - {"all"}
    if "all" in forced:
        named |= set(ALL_GROUPS) | {BASE_GROUP}
    return [r for r in rows if row_names(r) & named]


def settle_wire_rows(rows, rec_pool, ro_slow, os_evidence, expect_groups, seen_groups=(),
                     run_notes=None):
    """Keep the wire-item rows of the groups the transcripts hold (or the caller named), and
    settle the rows whose existence depends on a capture's own result.

    A group is held when one of its rows has a capture, or a capture of its arm matched no row
    (seen_groups), so a label that matches nothing leaves its group's rows MISSING, not silent.
    RO-A2H is part of the run only when A2's second failing read was slow. W2b is owed when every
    VALID W2 was partial. OS's second capture (the failing index) is owed when a read-order
    build's header names an index, and is NOT RUN BY DESIGN when it says OS_FAIL_NONE."""
    present = set(seen_groups)
    owed_w2b = False
    for r in rows:
        g = row_group(r)
        if g is None:
            continue
        if (r.kind == "rec" and rec_pool.get(r.key())) or \
                (r.kind != "rec" and r.status != MISSING):
            present.add(g)
        if r.kind == "rec" and r.sid == "W2":
            valid = [o for o in rec_pool.get(r.key(), []) if o.status == VALID]
            if valid and all(W2_PARTIAL in o.reason for o in valid):
                present.add("W2b")
                owed_w2b = True
    forced = list(expect_groups)
    if owed_w2b and ("W2" in forced or "all" in forced):
        forced.append("W2b")                # a named W2 that was partial owes W2b as part of it
    kept = keep_wire_rows(rows, present, forced)
    for r in kept:
        if r.kind == "rec" and r.sid == "RO-A2H" and r.status == MISSING and not ro_slow:
            r.status = NOT_RUN
            r.reason = ("A2's second failing read did not run longer than %d us (or there was none), "
                        "so the pass that takes its front is not part of the run" % RO_SLOW_US)
        # The vehicle marks A2H NOT RUN itself when it judges A2 was not slow; the inventory
        # judges that again from the same transcript, so a skip made in error is not taken on
        # the vehicle's word.
        if r.kind == "rec" and r.sid == "RO-A2H" and r.status == NOT_RUN and ro_slow:
            r.status = INVALID
            r.reason = ("the vehicle marked A2H NOT RUN, but A2's second failing read ran longer "
                        "than %d us, so the pass is part of the run (%s)" % (RO_SLOW_US, r.reason))
        if r.kind == "rec" and r.sid == "W2b" and r.status == MISSING and \
                any(W2_PARTIAL in o.reason for x in kept if x.rule is not None and x.sid == "W2"
                    for o in rec_pool.get(x.key(), []) if o.status == VALID):
            r.reason = "owed: the W2 capture was partial (CMD12's frame not held), so W2b is run next"
        # The design lets no arm be skipped, so a vehicle that says it did not record leaves the
        # row MISSING, with its own words as the reason.
        if r.status == MISSING and r.rule is not None and r.rule.group in (run_notes or {}):
            r.reason = run_notes[r.rule.group]
        if r.kind == "oneshot" and r.spec.optional and r.rep == 2 and r.status == MISSING:
            owed = [e for e in os_evidence if isinstance(e, int)]
            if owed:
                r.reason = ("owed: the build names failing index %d, and no capture with k=%d came"
                            % (owed[0], owed[0]))
            elif "none" in os_evidence:
                r.status = NOT_RUN
                r.reason = ("the build says OS_FAIL_NONE: there is no failing index, so no "
                            "failing-read capture")
    return kept


def recapture_list(rows):
    """What to run again, grouped as arm x scenario x clock. A row that is INVALID because its
    capture is the reading (a finding) is not run again: findings_list has it."""
    groups = {}
    for r in rows:
        if r.status in (INVALID, MISSING, NOT_REACHED, REFUSED) and not r.finding:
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
            g["build"] = "-D NEIGHBOUR_56 %s%s%s" % (
                "" if spec.commands is None else "-D EXPORT_CAP ", spec.flags,
                " -D SD_TEST_CLK_250" if g["clock_mhz"] == 250 else "")
        elif g["arm"] == "FP300":
            g["build"] = ("-D NEIGHBOUR_56 -D AUDIT_FORMAT_PROBE -D SD_TEST_CLK_300 "
                          "(and the card's -D FORMAT_* flags)")
    return list(groups.values())


def findings_list(rows):
    """The rows whose capture is the reading itself, INVALID (the frame absent) or VALID (the frame
    present): [{arm, scenario, clock_mhz, window, repeat, status, reason}]. They fail the verdict
    and are not re-captures."""
    return [{"arm": r.arm, "scenario": r.sid, "clock_mhz": r.clk, "window": r.win,
             "repeat": r.rep, "status": r.status, "reason": r.reason}
            for r in rows if r.finding and r.status in (INVALID, VALID)]


def counts(rows):
    out = {VALID: 0, INVALID: 0, MISSING: 0, NOT_RUN: 0, NOT_REACHED: 0, REFUSED: 0}
    for r in rows:
        out[r.status] += 1
    return out


def render(rows, unmatched, problems, redo, findings=()):
    ungraded = [u for u in unmatched if "group" in u]
    checked = [u for u in unmatched if "checked" in u]
    unmatched = [u for u in unmatched if "group" not in u and "checked" not in u]
    lines = []
    lines.append("%-17s %-8s %-28s %-6s %5s %3s  %s" % (
        "STATUS", "ARM", "SCENARIO", "WINDOW", "MHz", "REP", "REASON"))
    for r in rows:
        lines.append("%-17s %-8s %-28s %-6s %5s %3s  %s%s" % (
            DISPLAY_STATUS.get(r.status, r.status), r.arm, r.sid, r.win,
            r.clk if r.clk else "-", r.rep if r.rep else "-",
            r.reason, ("  [%s]" % r.source) if r.source and r.status != VALID else ""))
    if unmatched:
        lines.append("")
        lines.append("unmatched captures (not graded):")
        for u in unmatched:
            lines.append("  %s: %s -- %s" % (u["source"], u["what"], u["why"]))
    if checked:
        lines.append("")
        lines.append("ENSURE windows on a card that declined high speed (no row; each graded as a decline):")
        for u in checked:
            lines.append("  %s: %s -- %s" % (u["source"], u["what"], u["why"]))
    if ungraded:
        lines.append("")
        lines.append("not graded (group not named):")
        for u in ungraded:
            lines.append("  %s: %s -- group %s, %s" % (u["source"], u["what"], u["group"], u["why"]))
    if findings:
        lines.append("")
        lines.append("Findings (not re-captures):")
        for f in findings:
            lines.append("  %-8s %-28s %s MHz  window %s  repeat %s  %s" % (
                f["arm"], f["scenario"], f["clock_mhz"], f["window"], f["repeat"], f["reason"]))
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
    lines.append("%d expected: %d VALID, %d INVALID, %d MISSING, %d NOT RUN BY DESIGN%s"
                 % (len(rows), c[VALID], c[INVALID], c[MISSING], c[NOT_RUN],
                    "".join(", %d %s" % (c[st], st) for st in (NOT_REACHED, REFUSED) if c[st])))
    if checked:
        bad = sum(1 for u in checked if u["checked"] == INVALID)
        lines.append("%d ENSURE windows (no row): %d INVALID%s" % (
            len(checked), bad, ", which fails the run" if bad else ""))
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
    parser.add_argument("--expect-arms", default="",
                        help="expect exactly the named groups, with or without a capture (comma list "
                             "of %s, %s for the ordinary recorder arms, the one-shot arms and the "
                             "N/A rows, or all for every one of them except FP300, the format "
                             "probe at 300 MHz, which all leaves out until it is named beside it, "
                             "as in all,FP300; HS is arm D's rows alone, which base also holds); "
                             "the exit code is then that set's verdict. Without it the base table is expected and a wire-item "
                             "group is expected when a transcript holds one of its captures"
                             % (", ".join(NAMED_GROUPS), BASE_GROUP))
    args = parser.parse_args(argv)
    groups, bad = parse_expect_arms(args.expect_arms)
    if bad:
        print("capture_inventory: no such wire-item group: %s" % ", ".join(bad), file=sys.stderr)
        return 2
    if args.expect_arms.strip() and not groups:
        print("capture_inventory: --expect-arms names no group", file=sys.stderr)
        return 2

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
            recorder=not args.oneshot_only, oneshot=not args.recorder_only,
            expect_groups=groups)
    except TableError as exc:
        print("capture_inventory: %s" % exc, file=sys.stderr)
        return 2
    if groups and not rows:
        print("capture_inventory: --expect-arms %s expects no row (a group the other options "
              "leave out of the grade is not one); nothing to grade" % ",".join(groups),
              file=sys.stderr)
        return 2
    redo = recapture_list(rows)
    findings = findings_list(rows)
    c = counts(rows)
    ensure_invalid = sum(1 for u in unmatched if u.get("checked") == INVALID)
    ok = c[INVALID] == 0 and c[MISSING] == 0 and c[NOT_REACHED] == 0 \
        and c[REFUSED] == 0 and not problems and not findings and not ensure_invalid
    if args.json:
        print(json.dumps({"summary": {"expected": len(rows), "valid": c[VALID],
                                      "invalid": c[INVALID], "missing": c[MISSING],
                                      "ensure_invalid": ensure_invalid,
                                      "not_run_by_design": c[NOT_RUN],
                                      "window_not_reached": c[NOT_REACHED],
                                      "window_refused": c[REFUSED], "ok": ok},
                          "rows": [r.as_dict() for r in rows], "recapture": redo,
                          "findings": findings, "unmatched": unmatched,
                          "table_problems": problems}, indent=2))
    else:
        print(render(rows, unmatched, problems, redo, findings))
    absent = groups_without_rows(groups, rows)
    if absent:
        print("capture_inventory: --expect-arms names %s, which the other options leave with no "
              "row: that group was not graded, so the verdict is not the one asked for" % (
                  ", ".join(absent)), file=sys.stderr)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
